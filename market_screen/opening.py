"""Archive the first completed 15-minute bar for the morning report."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from report_support.index import sections, validate_body
from report_support.action_handoff import collect as read_trade_plans

from .history import TZ, canonical_bytes, write_json
from .noon_repair import sina_minute_rows, sina_minute_url
from .quotes import HEADERS
from .runner import resolve_dates

OUTPUT = Path("output/opening")
MANIFEST = OUTPUT / "latest/manifest.json"
CUTOFF = time(9, 45)
WIDE = ("sh000001", "sz399001", "sz399006", "sh510300")
CODE = re.compile(r"(?<![0-9])(?:60|68|00|30|15|51|56|58)[0-9]{4}(?![0-9])")
ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError)


def opening_plan(root, day):
    archive = root / "reports/archive"
    targets = dict.fromkeys(WIDE)
    original = read_trade_plans(root, datetime.combine(day, CUTOFF, TZ), day.isoformat())
    for plan in original["plans"]:
        if plan["status"] not in {"withdrawn", "expired"} and CODE.fullmatch(plan["code"]):
            code = plan["code"]
            targets.setdefault(("sh" if code[0] in ("5", "6") else "sz") + code)
    for offset in range(1, 11):
        prior = day - timedelta(days=offset)
        path = archive / prior.strftime("%Y/%m/%d") / "evening.md"
        if not path.is_file():
            continue
        raw = path.read_bytes()
        body = raw.decode("utf-8")
        try:
            validate_body(body, prior.isoformat(), "evening")
        except ValueError:
            continue
        report = sections(body)
        meta = re.search(r"<!-- report_metadata (.+?) -->", body)
        context = ""
        if meta:
            try:
                data = json.loads(meta[1])
                if isinstance(data.get("active_pool"), list):
                    context = " ".join(code for code in data["active_pool"] if isinstance(code, str))
            except (ValueError, AttributeError):
                pass
        for code in CODE.findall(report[1] + "\n" + report[4] + "\n" + context + "\n" + report[5]):
            market = "sh" if code[0] in ("5", "6") else "sz"
            targets.setdefault(market + code)
        targets.setdefault("sh688700")
        return list(targets)[:28], {
            "file": path.relative_to(root).as_posix(), "sha256": hashlib.sha256(raw).hexdigest(),
        }
    return list(targets) + ["sh688700"], None


def fetch(url):
    with urlopen(Request(url, headers=HEADERS), timeout=5) as response:
        raw = response.read(256_001)
    if len(raw) > 256_000:
        raise ValueError("opening_response_exceeds_limit")
    return raw


def eastmoney_rows(raw, symbol):
    data = json.loads(raw).get("data") or {}
    market = "1" if symbol.startswith("sh") else "0"
    if str(data.get("code")) != symbol[2:] or str(data.get("market", market)) != market:
        raise ValueError("opening_security_identity_mismatch")
    keys = ("day", "open", "close", "high", "low", "volume", "amount")
    return [dict(zip(keys, item.split(","), strict=True)) for item in data["klines"]]


def find_bar(rows, moment, lot_size):
    matches = []
    for row in rows:
        stamp = datetime.fromisoformat(row["day"])
        stamp = stamp.replace(tzinfo=TZ) if stamp.tzinfo is None else stamp.astimezone(TZ)
        if stamp == moment:
            matches.append(row)
    if len(matches) != 1:
        raise ValueError("opening_bar_missing_or_duplicate")
    raw = matches[0]
    bar = {key: float(raw[key]) for key in ("open", "close", "high", "low", "volume")}
    bar["volume"] *= lot_size
    if (not 0 < bar["low"] <= min(bar["open"], bar["close"])
            <= max(bar["open"], bar["close"]) <= bar["high"] < float("inf")
            or not 0 < bar["volume"] < float("inf")):
        raise ValueError("opening_bar_ohlcv_invalid")
    if raw.get("amount") not in (None, "", "-"):
        amount = float(raw["amount"])
        if not 0 <= amount < float("inf"):
            raise ValueError("opening_amount_invalid")
        bar["amount_cny"] = amount
    return {"bar_end": moment.isoformat(), **bar}


def collect(symbol, cutoff, previous_day, *, fetcher, clock):
    query = urlencode({
        "secid": ("1." if symbol.startswith("sh") else "0.") + symbol[2:],
        "klt": 15, "fqt": 0, "lmt": 64, "end": cutoff.strftime("%Y%m%d"),
        "fields1": "f1,f2,f3,f4,f5,f6", "fields2": "f51,f52,f53,f54,f55,f56,f57",
    })
    urls = (
        ("sina", sina_minute_url(symbol, scale=15, count=64)),
        ("eastmoney", "https://push2his.eastmoney.com/api/qt/stock/kline/get?" + query),
    )
    error = {}
    best = None
    best_coverage = -1
    for provider, url in urls:
        try:
            raw = fetcher(url)
            observed = clock()
            if observed < cutoff:
                raise ValueError("opening_observed_before_bar_end")
            eastmoney = provider == "eastmoney"
            rows = eastmoney_rows(raw, symbol) if eastmoney else sina_minute_rows(raw)
            lots = 100 if eastmoney else 1
            bar = find_bar(rows, cutoff, lots)
            comparisons = {}
            for key, previous_time in (("previous_opening_bar", CUTOFF), ("previous_close_bar", time(15))):
                try:
                    comparisons[key] = find_bar(rows, datetime.combine(previous_day, previous_time, TZ), lots)
                except ValueError:
                    comparisons[key] = None
            prev = comparisons["previous_opening_bar"]
            close = comparisons["previous_close_bar"]
            result = {
                "symbol": symbol, **bar, **comparisons,
                "volume_unit": "shares", "price_adjustment": "unadjusted",
                "close_vs_previous_close_pct": round(100 * (bar["close"] / close["close"] - 1), 4) if close else None,
                "volume_vs_previous_opening": round(bar["volume"] / prev["volume"], 4) if prev else None,
                "provider": provider, "source_url": url, "retrieved_at": observed.isoformat(),
                "response_sha256": hashlib.sha256(raw).hexdigest(),
            }
            coverage = int(prev is not None) + int(close is not None)
            if coverage == 2:
                return result, None
            if coverage > best_coverage:
                best, best_coverage = result, coverage
        except ERRORS as exc:
            error[provider] = type(exc).__name__ if isinstance(exc, OSError) else str(exc)[:100]
    return (best, None) if best is not None else (None, error)


def run(root, *, replay=False, clock=lambda: datetime.now(TZ), fetcher=fetch):
    now = clock().astimezone(TZ)
    day = now.date()
    cutoff = datetime.combine(day, CUTOFF, TZ)
    if now < cutoff or (now.time() >= time(10, 20) and not replay):
        return {"status": "outside_collection_window"}
    calendar = resolve_dates(root, cutoff, "intraday")
    if not calendar["is_trading_day"]:
        return {"status": "market_closed"}
    previous_day = datetime.fromisoformat(calendar["market_date"]).date()
    targets, source = opening_plan(root, day)
    manifest_path = root / MANIFEST
    manifest = json.loads(manifest_path.read_bytes()) if manifest_path.is_file() else {"schema_version": 1, "daily": {}}
    day_key = day.isoformat()
    reference = manifest["daily"].get(day_key)
    archived = {}
    if reference:
        path = root / reference["selected_file"]
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != reference["sha256"]:
            raise ValueError("opening_archive_hash_mismatch")
        archived = json.loads(raw)
        if archived["bar_end"] != cutoff.isoformat():
            raise ValueError("opening_archive_date_mismatch")
    quotes = dict(archived.get("quotes", {}))
    gaps = {}
    missing = [symbol for symbol in targets if symbol not in quotes]
    with ThreadPoolExecutor(max_workers=16) as pool:
        requests = {symbol: pool.submit(collect, symbol, cutoff, previous_day, fetcher=fetcher, clock=clock)
                    for symbol in missing}
        for symbol, request in requests.items():
            quote, error = request.result()
            if quote:
                quotes[symbol] = quote
            else:
                gaps[symbol] = error
    quotes = {symbol: quotes[symbol] for symbol in targets if symbol in quotes}
    status = "complete" if not gaps else "partial" if quotes else "missing"
    if reference and quotes == archived.get("quotes") and targets == archived.get("requested"):
        return reference
    published = clock().astimezone(TZ)
    snapshot = {
        "schema_version": 1, "report_date": day_key, "bar_start": cutoff.replace(minute=30).isoformat(),
        "bar_end": cutoff.isoformat(), "published_at": published.isoformat(),
        "previous_session": previous_day.isoformat(), "calendar_source": calendar["calendar_source"],
        "state": status, "scope": "focused_symbols_not_market_wide", "plan_source": source,
        "requested": targets, "quotes": quotes, "gaps": gaps,
    }
    path = OUTPUT / "archive" / day_key / (published.strftime("%H%M%S%f") + ".json")
    raw = canonical_bytes(snapshot) + b"\n"
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    with (root / path).open("xb") as file:
        file.write(raw)
    reference = {
        "report_date": day_key, "bar_end": snapshot["bar_end"], "published_at": snapshot["published_at"],
        "state": status, "requested_count": len(targets), "quote_count": len(quotes),
        "selected_file": path.as_posix(), "sha256": hashlib.sha256(raw).hexdigest(),
    }
    manifest["daily"][day_key] = reference
    manifest["daily"] = dict(sorted(manifest["daily"].items())[-15:])
    manifest["latest"] = manifest["daily"][max(manifest["daily"])]
    write_json(manifest_path, manifest)
    return reference


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Allow late recovery of today's exact opening bar.")
    args = parser.parse_args()
    print(json.dumps(run(Path.cwd(), replay=args.replay), ensure_ascii=False))
