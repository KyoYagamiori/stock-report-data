"""Carry forward the original public entry window without renewing it on a new report."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
import hashlib
import json
import math
import re
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")


def _clock(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("plan_clock_requires_timezone")
    return stamp


def _price(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def _direction(call, issued, path, digest):
    relation, price, high = call.get("relation"), call.get("price"), call.get("high")
    if relation not in ("above", "below", "between") or not _price(price):
        return None
    if relation == "between" and (not _price(high) or high < price):
        return None
    try:
        check_day = date.fromisoformat(call["check_day"])
    except ValueError:
        return None
    if issued >= datetime.combine(check_day, time(15), TZ):
        return None
    return {"code": call["code"], "check_day": call["check_day"], "relation": relation,
            "price": price, "quote_asof": call["quote_asof"], "issued_at": issued.isoformat(),
            **({"high": high} if relation == "between" else {}),
            "source_file": path, "source_sha256": digest}


def collect(root, now, target_day=None):
    events, directions = [], []
    for offset in range(14):
        folder = root / "reports/forecasts" / (now - timedelta(days=offset)).strftime("%Y/%m/%d")
        for cycle in ("early", "noon", "evening", "manual"):
            file = folder / (cycle + ".json")
            if not file.is_file():
                continue
            try:
                raw = file.read_bytes()
                if len(raw) > 16384:
                    continue
                document = json.loads(raw)
                issued = _clock(document["issued_at"])
                if (document.get("schema_version") != 1 or issued > now
                        or issued.strftime("%Y/%m/%d") != folder.relative_to(root / "reports/forecasts").as_posix()):
                    continue
                path = file.relative_to(root).as_posix()
                digest = hashlib.sha256(raw).hexdigest()
                for call in document["calls"]:
                    if (not re.fullmatch(r"\d{6}", call["code"]) or _clock(call["quote_asof"]) > issued
                            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", call["check_day"])):
                        continue
                    if isinstance(call.get("plan"), dict):
                        events.append((issued, path, digest, call))
                    if target_day is None or call["check_day"] == target_day:
                        direction = _direction(call, issued, path, digest)
                        if direction is not None:
                            directions.append(direction)
            except (OSError, ValueError, TypeError, KeyError):
                continue
    frozen, observations = {}, {}
    for issued, path, sha256, call in sorted(events, key=lambda row: row[:2]):
        code, day, plan = call["code"], call["check_day"], call["plan"]
        key = code, day
        try:
            end = _clock(plan["valid_until"])
            start = _clock(plan["valid_from"]) if plan.get("valid_from") else None
            if end < issued or (start is not None and not issued <= start < end):
                continue
            if target_day and not issued.date().isoformat() <= target_day <= end.date().isoformat():
                continue
        except (ValueError, TypeError, KeyError):
            continue
        band = (plan.get("stop"), plan.get("buy_low"), plan.get("buy_high"))
        ready = all(_price(p) for p in band) and band[0] < band[1] <= band[2]
        if ready and plan.get("action") in {"wait", "buy"} and plan.get("entry_rule"):
            existing = next((old for pair, old in frozen.items() if pair[0] == code
                             and _clock(old["original_until"]) > issued and old["status"] != "withdrawn"), None)
            if key not in frozen and existing is None:
                frozen[key] = {"code": code, "check_day": day, "roles": call.get("roles", []),
                               "first_issued_at": issued.isoformat(), "original_from": start.isoformat() if start else None,
                               "original_until": end.isoformat(), "buy_low": band[1], "buy_high": band[2],
                               "stop": band[0], "entry_rule": plan["entry_rule"], "source_file": path, "source_sha256": sha256,
                               **{field: plan[field] for field in ("entry_checks", "sector_etf", "peer_codes")
                                  if field in plan},
                               "status": ("expired" if now >= end else "original_conditional_window_active"
                                          if start else "original_start_check_required")}
        else:
            observations[key] = {"code": code, "check_day": day, "roles": call.get("roles", []), "source_file": path,
                                 "status": "observation_or_no_new_entry", "issued_at": issued.isoformat()}
            if plan.get("action") in {"avoid", "exit"}:
                for pair, old in frozen.items():
                    if pair[0] == code and issued < _clock(old["original_until"]) and old["status"] != "withdrawn":
                        old.update(status="withdrawn", withdrawal_source=path, withdrawn_at=issued.isoformat())
    plan_days = {day for _, day in frozen.keys() | observations.keys()}
    latest_day = max(plan_days | {call["check_day"] for call in directions}, default=None)
    return {"latest_forecast_day": latest_day,
            "plans": [p for key, p in sorted(frozen.items())
                      if key[1] == latest_day or p["status"] not in {"withdrawn", "expired"}],
            "observations": [p for key, p in sorted(observations.items()) if key[1] == latest_day],
            "direction_calls": sorted((call for call in directions if call["check_day"] == latest_day),
                                      key=lambda call: (call["issued_at"], call["code"])),
            "source_kind": "versioned_public_forecast_files",
            "execution_state": "requires_time_matched_price_volume_check"}
