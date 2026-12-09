"""Prepare source-backed next-session entry bands before ranking the report list."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path

from .history import TZ, write_json

VERSION = "entry_plans_20261130_v1"
LATEST = Path("output/boll/latest/entry_plans.json")
BY_DATE = LATEST.with_suffix("") / "by_date"
ARCHIVE = Path("output/boll/archive")
COST = 0.004
MIN_REWARD_RISK = 2.0
WINDOW_START = "09:50:00+08:00"
WINDOW_END = "11:15:00+08:00"
SETUPS = ("first_mid_retest", "first_expansion", "fresh_mid_reclaim")


def plan_for(row, candidate_day):
    if row.get("band_status") != "completed" or not row.get("structure_eligible"):
        return None, "no_completed_eligible_setup"
    setup = min((s for s in row["setups"] if s["pool"] in SETUPS), key=lambda s: SETUPS.index(s["pool"]), default=None)
    if setup is None:
        return None, "no_confirmed_reclaim_retest_or_first_expansion"
    f, levels = row["features"], row.get("conditional_prices", {})
    price, atr, pressure = row["price"], f["atr20"], levels.get("prior20_high")
    anchor = levels.get("previous_upper") if setup["pool"] == "first_expansion" else row["boll"]["mid"]
    bar_low = levels.get("signal_day_low")
    if not all(type(p) in (float, int) and math.isfinite(p) for p in (anchor, price, atr, bar_low, pressure)):
        return None, "missing_structure_prices"
    from .exits import POLICY
    stop = math.floor(100 * (bar_low - POLICY["initial_stop_buffer_atr"] * atr) + 1e-9) / 100
    if (not 0 < stop < anchor < pressure or price < anchor or atr <= 0 or f["mid_slope_5d_atr"] < 0
            or (f.get("relative_market_5d_pct") or 0) <= 0):
        return None, "structure_or_relative_strength_insufficient"
    lower = math.ceil(anchor * 100 - 1e-9) / 100
    # Use actual overhead high and structural stop with round-trip costs.
    reward_ceiling = (pressure + MIN_REWARD_RISK * stop) / ((1 + MIN_REWARD_RISK) * (1 + COST))
    risk_cap = POLICY["maximum_initial_risk_pct"] / 100
    upper = math.floor(100 * min(anchor + .5 * atr, reward_ceiling, stop / (1 - risk_cap)) + 1e-9) / 100
    if upper < lower or price < lower - .10 * atr or price > upper + .25 * atr:
        return None, "price_outside_nearby_viable_band"
    reward_risk = (pressure - upper * (1 + COST)) / (upper * (1 + COST) - stop)
    if reward_risk < MIN_REWARD_RISK - 1e-9:
        return None, "risk_reward_after_costs_insufficient"
    return {"code": row["code"], "name": row.get("name"), "setup": setup["pool"], "origin": setup["origin"],
            "trade_date": candidate_day, "valid_from": candidate_day + "T" + WINDOW_START,
            "valid_until": candidate_day + "T" + WINDOW_END,
            "reference_asof": row["price_asof"], "reference_price": price,
            "buy_low": lower, "buy_high": upper, "stop_below": stop,
            "stop_basis": "completed_signal_bar_low_minus_quarter_ATR", "last_completed_signal_low": bar_low,
            "pressure_and_reduce_reference": pressure, "reduce_fraction": 1 / 3,
            "minimum_net_reward_to_risk": round(reward_risk, 2),
            "atr20": round(atr, 6), "relative_market_5d_pct": f["relative_market_5d_pct"],
            "confirmation": {"completed_minutes": 15, "test_low_at_or_below": lower,
                             "bar_close_inside_band": True, "bar_close_above_open": True,
                             "minimum_same_window_volume_ratio": 1.2, "minimum_low_above_stop": True},
            "execution_status": "conditional_awaiting_tape_and_company_checks"}, None


def build(rows, source_days, today, asof):
    upcoming = next((d for d in source_days if d > today), None)
    notes = Counter()
    prepared = []
    if upcoming is None:
        return {"version": VERSION, "status": "next_trading_day_not_available"}
    for row in rows:
        card, reason = plan_for(row, upcoming)
        if card is not None:
            prepared.append(card)
        else:
            notes[reason] += 1
    def order(card):
        distance = max(card["buy_low"] - card["reference_price"], card["reference_price"] - card["buy_high"], 0)
        return (SETUPS.index(card["setup"]), distance / card["atr20"],
                -card["relative_market_5d_pct"], card["code"])
    prepared.sort(key=order)
    return {"version": VERSION, "market_date": today, "target_trade_date": upcoming, "published_at": asof,
            "evaluated_count": len(rows), "conditional_count": len(prepared), "confirmed_count": 0,
            "scope": "沪深完成日线的中轨承接及开口突破预案，人工核公告、同业、实际分钟量价与可成交性",
            "selection": "before_reader_shortlist_cutoff", "rejections": dict(notes), "plans": prepared[:8]}


def pointer_order(ref):
    return (ref.get("market_date", ""), ref.get("published_at", ""))


def publish_daily_bundle(root, directory, reader, sessions):
    """Expose already-calculated plans from an accepted immutable daily screen."""
    from .completed_source import read_hashed

    ref = {"file": reader["reader_file"], "sha256": reader["reader_sha256"]}
    queue, _ = read_hashed(root, ref, directory)
    payload = queue.get("entry_plans")
    if not payload or not payload.get("target_trade_date"):
        return
    day = queue["market_date"]
    target = next((session for session in sessions if session > day), None)
    if (payload["market_date"] != day or payload["target_trade_date"] != target
            or payload["published_at"] != queue["published_at"]):
        raise ValueError("entry_plan_daily_identity_mismatch")
    bundle = directory / "entry_plans.json"
    document = {**payload, "source_queue": ref, "vcp_watchlist": queue.get("vcp_shadow", {}).get("watchlist", [])}
    write_json(bundle, document)
    pointer = {"file": bundle.relative_to(root).as_posix(),
               "sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
               **{key: payload[key] for key in ("market_date", "target_trade_date", "published_at", "conditional_count")}}
    for relative in (BY_DATE / (target + ".json"), LATEST):
        path = root / relative
        prior = json.loads(path.read_bytes()) if path.exists() else {}
        if pointer_order(pointer) >= pointer_order(prior):
            write_json(path, pointer)


def read_day(root, target_day, baseline_day, cutoff):
    """Read a date-matched bundle even after the latest alias rolls to the next day."""
    from .completed_source import read_hashed

    for path in (BY_DATE / (target_day + ".json"), LATEST):
        try:
            ref = json.loads((root / path).read_bytes())
            published = datetime.fromisoformat(ref["published_at"])
            if (ref["target_trade_date"] != target_day or ref["market_date"] != baseline_day
                    or published.tzinfo is None or published >= datetime.fromisoformat(target_day + "T09:30:00+08:00")
                    or published > cutoff):
                continue
            payload, _ = read_hashed(root, ref, root / ARCHIVE / baseline_day)
            if any(payload[key] != ref[key] for key in ("market_date", "target_trade_date", "published_at")):
                continue
            return payload, ref
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return None, None


def from_archived_screen(root, screen_ref, now):
    """A bounded one-off supplement for historical producer files without this field."""
    from .completed_source import read_hashed
    from .runner import calendar_dates

    directory = root / "output/boll/archive"
    screen, path = read_hashed(root, {"file": screen_ref["selected_file"], "sha256": screen_ref["sha256"]}, directory)
    if (not screen["technical_screen_complete"] or screen["market_date"] != now.date().isoformat()
            or datetime.fromisoformat(screen["published_at"]) > now):
        raise ValueError("completed_same_date_screen_required_for_plan_supplement")
    early = screen["early_signals"]
    queue, _ = read_hashed(root, {"file": early["reader_file"], "sha256": early["reader_sha256"]}, path.parent)
    eligible, seen = [], set()
    for ref in queue["record_shards"]:
        data, _ = read_hashed(root, ref, path.parent / "early_records")
        if len(data["records"]) != ref["count"]:
            raise ValueError("early_plan_coverage_mismatch")
        for row in data["records"]:
            if row["code"] in seen:
                raise ValueError("early_plan_duplicate_code")
            seen.add(row["code"])
            if row.get("structure_eligible") and any(s["pool"] in SETUPS for s in row["setups"]):
                eligible.append(row)
    if len(seen) != screen["universe_count"]:
        raise ValueError("early_plan_scope_mismatch")
    by_code = {row["code"]: row for row in eligible}
    for ref in screen["record_shards"]:
        low, high = Path(ref["file"]).stem.split("-")
        if not any(low <= code <= high for code in by_code):
            continue
        data, _ = read_hashed(root, ref, path.parent / "records")
        for row in data["records"]:
            if row["code"] not in by_code:
                continue
            indi = row.get("indicators") or {}
            by_code[row["code"]]["conditional_prices"].update(
                prior20_high=(indi.get("research_features") or {}).get("prior20_high"),
                previous_upper=(indi.get("previous") or {}).get("upper"),
                signal_day_low=(indi.get("last_bar") or {}).get("low"))
    payload = build(eligible, calendar_dates(root)[0], screen["market_date"], now.isoformat())
    payload["prescreen_accounted_codes"] = len(seen)
    payload["source"] = dict(screen_ref=screen_ref, early=early)
    relative = Path("output/boll/archive") / payload["market_date"] / ("entry-plans-" + now.strftime("%H%M%S%f")) / "plans.json"
    write_json(root / relative, payload)
    return {"file": relative.as_posix(), "sha256": hashlib.sha256((root / relative).read_bytes()).hexdigest(),
            "market_date": payload["market_date"], "target_trade_date": payload["target_trade_date"],
            "published_at": payload["published_at"], "conditional_count": payload["conditional_count"]}


if __name__ == "__main__":
    base = Path.cwd()
    manifest = json.loads((base / "output/boll/latest/manifest.json").read_bytes())
    index = from_archived_screen(base, manifest["latest_completed_daily_screen"], datetime.now(TZ))
    write_json(base / "output/boll/latest/entry_plans.json", index)
    print(json.dumps(index, ensure_ascii=False))
