"""Ensure a current, fully accepted daily screen before the evening report."""
from __future__ import annotations

import argparse
from datetime import date, datetime, time
import hashlib
import json
import os
from pathlib import Path

from .daily_index import daily_pointers, read_object, remember
from .history import write_json
from .runner import TZ, resolve_dates, run
from .technicals import PARAMETERS


def accepted_screen(root: Path, expected_date: str, moment: datetime, *, records_out=None, noon=False) -> dict:
    """Bind coverage and source bytes to an exact session, version and publication cutoff."""
    from .completed_source import verified_records
    root = Path(root).resolve()
    reasons = []
    manifest = read_object(root / "output/boll/latest/manifest.json")
    pointers = daily_pointers(root, expected_date, moment, manifest)
    if noon:
        # A repaired noon baseline is valid only for the separate noon audit.
        overlay = manifest.get("latest_noon_overlay") or {}
        if overlay.get("phase") == "noon" and overlay.get("screen_sha256"):
            pointers.append({"phase": "noon", "selected_file": overlay["screen_file"],
                             "sha256": overlay["screen_sha256"], "report_date": overlay["market_date"]})
        for key in ("latest_screen", "latest_complete_screen"):
            p = manifest.get(key) or {}
            if p.get("phase") == "noon" and p.get("market_date") == expected_date and p not in pointers:
                pointers.append(p)
    for pointer in pointers:
        try:
            path = (root / pointer["selected_file"]).resolve()
            if not path.is_relative_to(root / "output/boll/archive" / expected_date) or path.name != "screen.json":
                raise ValueError("screen_path_outside_immutable_archive")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != pointer.get("sha256"):
                raise ValueError("screen_sha256_mismatch")
            screen = json.loads(raw)
            if (screen.get("market_date") != expected_date or screen["run_id"] != path.parent.name
                    or screen["market_cutoff"] != expected_date + "T15:00:00+08:00"
                    or screen.get("parameters") != PARAMETERS or any(
                        pointer[k] != screen[k] for k in ("phase", "published_at", "run_id", "candidate_file",
                                                         "universe_count", "status_counts", "report_date") if k in pointer)):
                raise ValueError("screen_version_or_cutoff_mismatch")
            stamp = datetime.fromisoformat(screen["published_at"])
            if not datetime.fromisoformat(screen["market_cutoff"]) <= stamp <= moment:
                raise ValueError("invalid_or_future_publication")
            if screen.get("technical_screen_complete") is not True or screen.get("universe_current") is not True:
                raise ValueError("screen_or_official_membership_incomplete")
            counts = screen["status_counts"]
            total = screen["universe_count"]
            if (type(total) is not int or total <= 0 or screen.get("all_codes_accounted_for") is not True
                    or screen.get("unresolved_count") != 0 or counts.get("unresolved", 0) != 0
                    or counts.get("screened", 0) + counts.get("excluded", 0) != total):
                raise ValueError("coverage_accounting_incomplete")
            candidate_path = (root / screen["candidate_file"]).resolve()
            if candidate_path != path.parent / "candidates.json":
                raise ValueError("candidate_file_outside_screen_archive")
            candidate_bytes = candidate_path.read_bytes()
            if hashlib.sha256(candidate_bytes).hexdigest() != screen.get("candidate_sha256"):
                raise ValueError("candidate_sha256_mismatch")
            candidates = json.loads(candidate_bytes)
            if (candidates.get("market_date") != expected_date or candidates.get("screen_complete") is not True
                    or len(candidates["candidates"]) != screen["candidate_count"]):
                raise ValueError("candidate_date_or_coverage_mismatch")
            records = verified_records(root, screen, path, expected_date, moment)
            if any(records.get(row["code"]) != row for row in candidates["candidates"]):
                raise ValueError("candidate_record_mismatch")
            if records_out is not None:
                records_out.update(records)
            return {"accepted": True, "reasons": [], "market_date": expected_date,
                    "screen_file": pointer["selected_file"], "candidate_file": screen["candidate_file"],
                    "run_id": screen["run_id"], "published_at": screen["published_at"], "phase": screen["phase"],
                    "market_cutoff": screen["market_cutoff"], "sha256": pointer["sha256"],
                    "candidate_sha256": screen["candidate_sha256"], "record_shards_verified": len(screen["record_shards"]),
                    "universe_count": total, "status_counts": counts, "unresolved_count": 0,
                    "universe_current": True, "technical_screen_complete": True, "sha256_verified": True,
                    "daily_pointer": pointer if screen["phase"] != "noon" else None}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration) as exc:
            reasons.append(str(exc))
    return {"accepted": False, "expected_market_date": expected_date,
            "reasons": reasons or ["completed_store_missing_for_market_date:" + expected_date]}


def report_daily(root, report_date, edition, moment=None):
    """Read-only. Freeze selection to the report even if a job is late or re-run."""
    times = {"early": time(9, 45), "noon": time(12, 40), "evening": time(21)}
    cutoff = datetime.combine(date.fromisoformat(report_date), times[edition], tzinfo=TZ)
    now = moment or datetime.now(TZ)
    dates = resolve_dates(root, cutoff, "auto")
    target = dates["market_date"]
    meta = {"report_date": report_date, "edition": edition, "expected_market_date": target,
            "available_by": min(cutoff, now).isoformat(), "is_trading_day": dates["is_trading_day"]}
    if not dates["is_trading_day"] and edition != "evening":
        return {**meta, "accepted": False, "reasons": ["not_a_trading_day"]}
    return {**meta, **accepted_screen(root, target, min(cutoff, now))}


def ensure_daily(root: Path, *, max_seconds=2400, moment=None, collector=None, catch_up=False, refresh_early=False) -> dict:
    """Try twice within one shared budget, and retain a visible daily audit."""
    from time import monotonic

    root = Path(root)
    now = moment or datetime.now(TZ)
    dates = resolve_dates(root, now, "auto")
    now = now.astimezone(TZ)
    if dates["is_trading_day"] and now.time() < time(15, 10) and not catch_up:
        raise ValueError("daily_close_update_requires_completed_session")
    target = dates["market_date"]
    gate = accepted_screen(root, target, now)
    started = monotonic()
    attempts = []
    collect = collector or run
    recovery = target != dates["report_date"]
    refresh = (refresh_early and recovery and dates["is_trading_day"]
               and (gate.get("daily_pointer") or {}).get("report_date") != dates["report_date"])
    prior_run = gate.get("run_id")
    if refresh or not gate["accepted"]:
        for number in (1, 2):
            remaining = int(max_seconds - (monotonic() - started))
            if remaining <= 0:
                break
            budget = max(1, remaining // (3 - number))
            try:
                summary = collect(root, phase="early" if recovery else "close", market_date=target,
                                  prefer_session_universe=recovery and not refresh, max_seconds=budget)
                attempts.append({"attempt": number, "run_id": summary.get("run_id"),
                                 "technical_screen_complete": summary.get("technical_screen_complete"),
                                 "unresolved_count": summary.get("unresolved_count")})
            except Exception as exc:
                attempts.append({"attempt": number, "error": type(exc).__name__ + ":" + str(exc)[:500]})
            gate = accepted_screen(root, target, moment or datetime.now(TZ))
            if gate["accepted"]:
                break
    if gate["accepted"]:
        remember(root, gate["daily_pointer"])
    status = "incomplete"
    if gate["accepted"]:
        status = "updated" if gate["run_id"] != prior_run else "already_current"
    result = {"schema_version": "1.1", "report_date": dates["report_date"],
              "expected_market_date": target, "is_trading_day": dates["is_trading_day"],
              "checked_at": (moment or datetime.now(TZ)).isoformat(),
              "status": status,
              "attempts": attempts, **gate,
              "policy": "Daily acceptance is required. Non-trading days retain the last completed session; never relabel old prices as new."}
    write_json(root / "output/boll/latest/daily_update.json", result)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


def resolve_cycle(root, moment, event, schedule="", requested="auto"):
    """Only a real completed session can become the close, including delayed cron jobs."""
    dates = resolve_dates(root, moment, "auto")
    now = moment.astimezone(TZ)
    if event == "workflow_run":
        if not dates["is_trading_day"] or not time(15, 10) <= now.time() < time(21):
            return "validate_only"
        audit = read_object(Path(root) / "output/boll/latest/daily_update.json")
        if audit.get("expected_market_date") == dates["market_date"]:
            refs = daily_pointers(root, dates["market_date"], now)
            if audit.get("accepted") is True and audit.get("daily_pointer") in refs:
                return "validate_only"
            try:
                lag = (now - datetime.fromisoformat(audit["checked_at"])).total_seconds()
                if 0 <= lag < 1800:
                    return "validate_only"
            except (KeyError, TypeError, ValueError):
                pass
        return "close"
    if event == "schedule":
        if dates["market_date"] == dates["report_date"]:
            return "close"
        if schedule == "20 0 * * 1-5" and dates["is_trading_day"]:
            return "early"
        return "catch_up"
    phase = dates["phase"] if requested == "auto" else requested
    if phase not in {"early", "noon", "close", "intraday"}:
        raise ValueError("unknown_collection_phase")
    if phase == "noon" and not time(11, 30) <= now.time() < time(12, 20):
        return "validate_only"
    if phase == "close" and dates["market_date"] != dates["report_date"]:
        return "catch_up"
    return phase


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--max-seconds", type=int, default=2400)
    parser.add_argument("--catch-up", action="store_true", help="Handle a delayed close on the latest completed session")
    parser.add_argument("--refresh-early", action="store_true", help="Reconcile today's membership against completed bars")
    parser.add_argument("--report-date")
    parser.add_argument("--edition", choices=("early", "noon", "evening"))
    parser.add_argument("--resolve-cycle", action="store_true")
    args = parser.parse_args()
    if args.resolve_cycle:
        print(resolve_cycle(args.root, datetime.now(TZ), os.getenv("EVENT_NAME"), os.getenv("EVENT_SCHEDULE"),
                            os.getenv("INPUT_PHASE") or "auto"))
        return 0
    if args.edition or args.report_date:
        if not (args.edition and args.report_date) or args.catch_up or args.refresh_early:
            parser.error("report reads need --edition and --report-date only")
        result = report_daily(args.root, args.report_date, args.edition)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["accepted"] else 2
    if args.max_seconds <= 0:
        parser.error("--max-seconds must be positive")
    return 0 if ensure_daily(args.root, max_seconds=args.max_seconds, catch_up=args.catch_up,
                             refresh_early=args.refresh_early)["accepted"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
