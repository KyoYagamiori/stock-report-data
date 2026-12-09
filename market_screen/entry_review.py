"""Collect completed, time-matched bars for a bounded set of dated entry plans."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
import hashlib
import json
import math
from pathlib import Path
import re

from report_support.action_handoff import collect as public_plans

from .completed_source import read_hashed
from .entry_plans import ARCHIVE, read_day
from .history import TZ, write_json
from .opening import ERRORS, eastmoney_rows, fetch, find_bar, sina_minute_rows, tape_urls
from .runner import calendar_dates

LATEST = Path("output/boll/latest/entry_review")
BAR = timedelta(minutes=15)
MAX_PLANS = 8
MAX_REFERENCES = 5
WIDE = "sh510300"
STOCK = re.compile(r"(?:60|68|00|30)\d{4}")
ETF = re.compile(r"(?:15|51|56|58)\d{4}")
SESSION = ((time(9, 30), 8), (time(13), 8))
REQUIRED_CHECKS = {
    "completed_minutes": 15, "bar_close_inside_band": True,
    "bar_close_above_open": True, "minimum_low_above_stop": True,
}


def stamp(value):
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError("entry_review_requires_timezone")
    return moment.astimezone(TZ)


def bar_ends(day):
    return [datetime.combine(day, start, TZ) + BAR * n for start, count in SESSION for n in range(1, count + 1)]


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def normalise_plan(plan, day):
    if not STOCK.fullmatch(plan["code"]):
        raise ValueError("entry_review_unsupported_stock")
    start, end = stamp(plan["valid_from"]), stamp(plan["valid_until"])
    if not start < end or end.date() < day or start.date() > day:
        raise ValueError("entry_review_window_mismatch")
    levels = [plan.get(k) for k in ("stop_below", "buy_low", "buy_high")]
    review = {**plan, "valid_from": start.isoformat(), "valid_until": end.isoformat()}
    checks = review.get("confirmation")
    if checks is not None and (
            not all(positive(n) for n in levels) or not levels[0] < levels[1] <= levels[2]
            or not isinstance(checks, dict)
            or any(checks.get(k) != v for k, v in REQUIRED_CHECKS.items())
            or not positive(checks.get("test_low_at_or_below"))
            or not positive(checks.get("minimum_same_window_volume_ratio"))
            or checks["minimum_same_window_volume_ratio"] < 1
            or not levels[0] < checks["test_low_at_or_below"] <= levels[2]):
        review["confirmation"] = None
        review["review_note"] = "entry_rule_requires_manual_review"
    return review


def select_plans(bundle, registered, day, cutoff):
    selected = {}
    for row in registered:
        if row["status"] == "withdrawn" or not row.get("original_from") or stamp(row["first_issued_at"]) > cutoff:
            continue
        selected.setdefault(row["code"], {
            **row, "valid_from": row["original_from"], "valid_until": row["original_until"],
            "stop_below": row["stop"], "confirmation": row.get("entry_checks"),
            "evidence_origin": "original_public_plan",
        })
    for row in bundle.get("vcp_watchlist", []):
        plan, vcp = row.get("exit_plan") or {}, row.get("vcp_shadow") or {}
        if vcp.get("matched") and plan.get("entry_risk_acceptable"):
            selected.setdefault(row["code"], {
                "code": row["code"], "name": row.get("name"), "roles": ["vcp"],
                "valid_from": day.isoformat() + "T09:30:00+08:00",
                "valid_until": day.isoformat() + "T15:00:00+08:00",
                "pivot": vcp.get("pivot"), "invalidation_below": vcp.get("invalidation_below"),
                "exit_plan": plan, "confirmation": None, "evidence_origin": "completed_daily_vcp_observation",
            })
        if sum(row["evidence_origin"] == "completed_daily_vcp_observation" for row in selected.values()) == 2:
            break
    for row in bundle.get("plans", []):
        if row.get("trade_date") == day.isoformat():
            selected.setdefault(row["code"], {**row, "roles": ["technical"], "evidence_origin": "completed_daily_plan"})
    plans = []
    for row in selected.values():
        try:
            plans.append(normalise_plan(row, day))
        except (ValueError, KeyError, TypeError):
            continue
        if len(plans) == MAX_PLANS:
            break
    return plans


def symbol_for(code):
    return ("sh" if code.startswith(("5", "6")) else "sz") + code


def context_symbols(plan):
    symbols = []
    etf = plan.get("sector_etf")
    if isinstance(etf, str) and ETF.fullmatch(etf):
        symbols.append(symbol_for(etf))
    peers = plan.get("peer_codes")
    if isinstance(peers, list):
        symbols.extend(symbol_for(code) for code in peers[:2]
                       if isinstance(code, str) and STOCK.fullmatch(code) and code != plan["code"])
    return symbols


def observed_bars(rows, moments, lot_size):
    verified = {}
    for end in moments:
        try:
            verified[end] = find_bar(rows, end, lot_size)
        except (ValueError, KeyError, TypeError):
            continue
    return verified


def collect_tape(symbol, ends, baseline, cutoff, fetcher, clock):
    prior_ends = [datetime.combine(baseline, end.time(), TZ) for end in ends]
    previous_close = datetime.combine(baseline, time(15), TZ)
    best, raw_response, quality = None, None, (-1, -1)
    gaps = []
    for provider, url in tape_urls(symbol, cutoff):
        try:
            raw = fetcher(url)
            retrieved = clock()
            if retrieved < max(ends):
                raise ValueError("last_bar_has_not_completed")
            eastmoney = provider == "eastmoney"
            rows = eastmoney_rows(raw, symbol) if eastmoney else sina_minute_rows(raw)
            lots = 100 if eastmoney else 1
            current = observed_bars(rows, ends, lots)
            previous = observed_bars(rows, {*prior_ends, previous_close}, lots)
            prev_close = (previous.get(previous_close) or {}).get("close")
            bars = []
            for end, prior in zip(ends, prior_ends):
                if end not in current:
                    continue
                bar = current[end]
                prior_volume = (previous.get(prior) or {}).get("volume")
                bars.append({
                    **bar, "previous_bar_end": prior.isoformat(), "previous_volume": prior_volume,
                    "same_time_volume_ratio": bar["volume"] / prior_volume if prior_volume else None,
                    "return_vs_previous_close_pct": (bar["close"] / prev_close - 1) * 100 if prev_close else None,
                })
            coverage = (len(bars), sum(b["previous_volume"] is not None for b in bars))
            if coverage > quality and bars:
                quality, raw_response = coverage, raw
                best = {"provider": provider, "source_url": url, "retrieved_at": retrieved.isoformat(),
                        "bars": bars, "previous_close": prev_close, "raw_sha256": hashlib.sha256(raw).hexdigest(),
                        "volume_unit": "shares", "adjustment": "unadjusted"}
            if coverage == (len(ends), len(ends)) and prev_close is not None:
                break
        except ERRORS as exc:
            gaps.append({"provider": provider, "reason": str(exc)[:120]})
    if best is None:
        best = {"bars": [], "errors": gaps or [{"reason": "no_requested_completed_bars"}]}
    return best, raw_response


def review_plan(plan, bars, ends, cutoff):
    lookup = {bar["bar_end"]: bar for bar in bars}
    window = [lookup[end.isoformat()] for end in ends if end.isoformat() in lookup]
    missing = [end.isoformat() for end in ends if end.isoformat() not in lookup]
    expired = stamp(plan["valid_until"]) <= cutoff
    result = {"plan": plan, "window_expired": expired, "expected_bars": len(ends), "available_bars": len(window),
              "missing_bars": missing, "execution_status": "not_verified"}
    checks = plan.get("confirmation")
    if not ends:
        return {**result, "state": "window_expired_without_eligible_bar" if expired else "awaiting_window"}
    if not checks:
        return {**result, "state": "evidence_gap" if missing else "observed_conditions_need_review"}
    confirmation = follow_on = stop = None
    missing_volume = []
    for bar in window:
        within = plan["buy_low"] <= bar["close"] <= plan["buy_high"]
        if bar["low"] <= plan["stop_below"]:
            stop = bar["bar_end"]
            break
        if confirmation and follow_on is None and plan["buy_low"] <= bar["open"] <= plan["buy_high"]:
            follow_on = {"bar_end": bar["bar_end"], "open": bar["open"], "basis": "later_bar_price_only"}
        if not confirmation and within and bar["low"] <= checks["test_low_at_or_below"] and bar["close"] > bar["open"]:
            ratio = bar["same_time_volume_ratio"]
            if ratio is None:
                missing_volume.append(bar["bar_end"])
            elif ratio >= checks["minimum_same_window_volume_ratio"]:
                confirmation = bar
    if missing or missing_volume:
        state = "evidence_gap"
    elif stop:
        state = "risk_level_observed"
    elif confirmation:
        state = "technical_price_volume_met"
    else:
        state = "window_expired_without_trigger" if expired else "awaiting_trigger"
    return {**result, "state": state, "technical_confirmation": confirmation,
            "missing_comparison_volume": missing_volume, "later_price_in_band": follow_on, "risk_bar_end": stop}


def pointer_order(pointer):
    return (pointer.get("market_cutoff", ""), pointer.get("comparable_bars", 0),
            pointer.get("verified_bars", 0), pointer.get("published_at", ""))


def context_at(plan, confirmation, evidence):
    """Compare only returns observed at the same bar end."""
    bars = evidence.get(symbol_for(plan["code"]), {}).get("bars", [])
    subject = confirmation or (bars[-1] if bars else None)
    if not subject:
        return []
    observed = []
    primary = subject["return_vs_previous_close_pct"]
    for symbol in dict.fromkeys([WIDE, *context_symbols(plan)]):
        other = next((bar for bar in evidence.get(symbol, {}).get("bars", [])
                      if bar["bar_end"] == subject["bar_end"]), None)
        comparison = other["return_vs_previous_close_pct"] if other else None
        observed.append({"symbol": symbol, "bar_end": subject["bar_end"], "return_pct": comparison,
                         "relative_pct_points": primary - comparison
                         if primary is not None and comparison is not None else None})
    return observed


def run(root, phase="live", *, clock=lambda: datetime.now(TZ), fetcher=fetch):
    root = Path(root).resolve()
    now = clock().astimezone(TZ)
    day = now.date()
    trade_date = day.isoformat()
    days, calendar_source = calendar_dates(root)
    if not days[0] < trade_date < days[-1]:
        raise ValueError("entry_review_calendar_out_of_range")
    if trade_date not in days:
        return {"status": "market_closed", "trade_date": trade_date}
    baseline = date.fromisoformat(max(d for d in days if d < trade_date))
    fixed_time = {"noon": time(11, 30), "close": time(15)}.get(phase)
    eligible = [end for end in bar_ends(day) if end <= now and (fixed_time is None or end.time() <= fixed_time)]
    if not eligible or (fixed_time and eligible[-1].time() < fixed_time):
        return {"status": "awaiting_cutoff", "trade_date": trade_date}
    cutoff = eligible[-1]
    bundle, plan_ref = read_day(root, trade_date, baseline.isoformat(), cutoff)
    originals = public_plans(root, cutoff, trade_date)
    plans = select_plans(bundle or {}, originals["plans"], day, cutoff)
    requested = {}
    for plan in plans:
        start, end = (stamp(plan[k]) for k in ("valid_from", "valid_until"))
        requested[plan["code"]] = [t for t in eligible if start <= t - BAR and t <= end]
    if phase == "live" and not any(requested.values()):
        return {"status": "awaiting_eligible_window", "trade_date": trade_date}

    moments = {symbol_for(code): set(ends) for code, ends in requested.items() if ends}
    references = list(dict.fromkeys([WIDE, *[s for plan in plans for s in context_symbols(plan)]]))[:MAX_REFERENCES]
    for plan in plans:
        for ref in [WIDE, *context_symbols(plan)]:
            if ref in references and requested[plan["code"]]:
                moments.setdefault(ref, set()).update(requested[plan["code"]])
    pointer_path = root / LATEST / trade_date / (phase + ".json")
    try:
        prior = json.loads(pointer_path.read_bytes())
        accepted, _ = read_hashed(root, prior, root / ARCHIVE / trade_date)
        if (accepted["market_cutoff"] == cutoff.isoformat() and accepted["plan_source"] == plan_ref
                and accepted["requested_plans"] == plans and (accepted["comparison_complete"] or not moments)):
            return {**prior, "status": "already_current"}
    except (OSError, ValueError, KeyError, TypeError):
        prior = {}

    evidence, original_bytes = {}, {}
    if moments:
        with ThreadPoolExecutor(max_workers=min(8, len(moments))) as pool:
            futures = {s: pool.submit(collect_tape, s, sorted(ends), baseline, cutoff, fetcher, clock)
                       for s, ends in moments.items()}
            for symbol, job in futures.items():
                evidence[symbol], original_bytes[symbol] = job.result()
    published = clock().astimezone(TZ)
    directory = root / ARCHIVE / trade_date / ("entry-review-" + phase + "-" + published.strftime("%H%M%S%f"))
    directory.mkdir(parents=True, exist_ok=False)
    for symbol, raw in original_bytes.items():
        if raw is not None:
            path = directory / (symbol + ".raw")
            path.write_bytes(raw)
            evidence[symbol]["raw_file"] = path.relative_to(root).as_posix()
    results = []
    for plan in plans:
        symbol = symbol_for(plan["code"])
        result = review_plan(plan, evidence.get(symbol, {}).get("bars", []), requested[plan["code"]], cutoff)
        results.append({**result, "price_symbol": symbol,
                        "subsector_symbols": [s for s in context_symbols(plan) if s in moments],
                        "relative_context": context_at(plan, result.get("technical_confirmation"), evidence)})
    verified = sum(len(row["bars"]) for row in evidence.values())
    comparable = sum(b["previous_volume"] is not None for row in evidence.values() for b in row["bars"])
    complete = (bool(moments) and comparable == sum(len(ends) for ends in moments.values())
                and all(item.get("previous_close") for item in evidence.values()))
    status = "complete" if complete else ("evidence_gap" if plans or not plan_ref else "no_plans")
    document = {
        "schema_version": 1, "status": status, "trade_date": trade_date, "baseline_date": baseline.isoformat(),
        "phase": phase, "market_cutoff": cutoff.isoformat(), "published_at": published.isoformat(),
        "calendar_source": calendar_source, "plan_source": plan_ref, "requested_plans": plans,
        "plan_bundle_status": "accepted" if plan_ref else "unavailable",
        "comparison_complete": complete, "results": results, "evidence": evidence,
        "scope": "Numeric tape evidence; company checks, sector validation and actual execution are separate.",
    }
    path = directory / "review.json"
    write_json(path, document)
    pointer = {
        "trade_date": trade_date, "phase": phase, "status": status,
        "market_cutoff": cutoff.isoformat(), "published_at": published.isoformat(),
        "file": path.relative_to(root).as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "plan_count": len(plans), "verified_bars": verified, "comparable_bars": comparable,
    }
    if pointer_order(pointer) >= pointer_order(prior):
        write_json(pointer_path, pointer)
    return pointer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("live", "noon", "close"), default="live")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.phase), ensure_ascii=False))


if __name__ == "__main__":
    main()
