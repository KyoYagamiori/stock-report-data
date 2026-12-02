"""Archive the first completed 15-minute bar for the morning report."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
import hashlib
import json
from pathlib import Path
import re
import subprocess
from time import sleep
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from report_support.index import sections, validate_body
from report_support.action_handoff import collect as read_trade_plans

from .completed_source import read_hashed
from .history import TZ, canonical_bytes, write_json
from .noon_repair import sina_minute_rows, sina_minute_url
from .quotes import HEADERS
from .runner import resolve_dates

OUTPUT = Path("output/opening")
MANIFEST = OUTPUT / "latest/manifest.json"
CUTOFF = time(9, 45)
PREPARE_AT = time(9, 26)
EARLY_REPORT_AT = time(9, 50)
MAX_SYMBOLS = 28
SINA_BAR_COUNT = 36  # Two complete 16-bar sessions and room for the current quote.
WIDE = ("sh000001", "sz399001", "sz399006", "sh510300")
CODE = re.compile(r"(?<![0-9])(?:60|68|00|30|15|51|56|58)[0-9]{4}(?![0-9])")
ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError)
EASTMONEY = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
BAR_FIELDS = ("day", "open", "close", "high", "low", "volume", "amount")
DIRECT_SOURCE = {
    "provider": "eastmoney",
    "endpoint": EASTMONEY,
    "query": {"klt": 15, "fqt": 0, "lmt": 64, "end": "YYYYMMDD", "fields1": "f1,f2,f3,f4,f5,f6",
              "fields2": "f51,f52,f53,f54,f55,f56,f57"},
    "secid_prefix": {"sh": "1.", "sz": "0."},
    "response_rows": "data.klines",
    "row_fields": list(BAR_FIELDS),
    "volume_lot_size": 100,
    "bar_end_local_time": "09:45:00",
    "timezone": "Asia/Shanghai",
    "fallback": {
        "provider": "sina",
        "url_template": sina_minute_url("{symbol}", scale=15, count=SINA_BAR_COUNT).replace("%7Bsymbol%7D", "{symbol}"),
        "timestamp_field": "day",
        "volume_lot_size": 1,
    },
}


def opening_plan(root, cutoff, previous_day):
    archive = root / "reports/archive"
    targets = dict.fromkeys(WIDE)
    day = cutoff.date()
    original = read_trade_plans(root, cutoff, day.isoformat())
    for plan in original["plans"]:
        if plan["status"] not in {"withdrawn", "expired"} and CODE.fullmatch(plan["code"]):
            code = plan["code"]
            targets.setdefault(("sh" if code[0] in ("5", "6") else "sz") + code)
    source = None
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
        for code in CODE.findall("\n".join((report[1], report[4], context, report[5], report[2]))):
            market = "sh" if code[0] in ("5", "6") else "sz"
            targets.setdefault(market + code)
        source = {
            "file": path.relative_to(root).as_posix(), "sha256": hashlib.sha256(raw).hexdigest(),
        }
        break
    try:
        reference = json.loads((root / "output/boll/latest/entry_plans.json").read_bytes())
        if (reference["target_trade_date"] == day.isoformat()
                and reference["market_date"] == previous_day.isoformat()
                and datetime.fromisoformat(reference["published_at"]) <= cutoff):
            plans, _ = read_hashed(root, reference, root / "output/boll/archive" / previous_day.isoformat())
            if all(plans[key] == reference[key] for key in ("market_date", "target_trade_date", "published_at")):
                for plan in plans["plans"]:
                    code = plan["code"]
                    if plan["trade_date"] == day.isoformat() and CODE.fullmatch(code):
                        targets.setdefault(("sh" if code[0] in ("5", "6") else "sz") + code)
    except ERRORS:
        pass
    targets.setdefault("sh688700")
    return list(targets)[:MAX_SYMBOLS], source


def fetch(url):
    try:
        raw = subprocess.run(
            ["curl", "-fsS", "--max-time", "8", "--max-filesize", "256000", url],
            capture_output=True, check=True, timeout=9,
        ).stdout
    except FileNotFoundError:
        headers = {**HEADERS, "Referer": "https://quote.eastmoney.com/"} if url.startswith(EASTMONEY) else HEADERS
        with urlopen(Request(url, headers=headers), timeout=5) as response:
            raw = response.read(256_001)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise OSError("opening_http_request_failed") from exc
    if len(raw) > 256_000:
        raise ValueError("opening_response_exceeds_limit")
    return raw


def eastmoney_rows(raw, symbol):
    data = json.loads(raw).get("data") or {}
    market = DIRECT_SOURCE["secid_prefix"][symbol[:2]][0]
    if str(data.get("code")) != symbol[2:] or str(data.get("market")) != market:
        raise ValueError("opening_security_identity_mismatch")
    return [dict(zip(BAR_FIELDS, item.split(","), strict=True)) for item in data["klines"]]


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
        "secid": DIRECT_SOURCE["secid_prefix"][symbol[:2]] + symbol[2:],
        **DIRECT_SOURCE["query"],
        "end": cutoff.strftime("%Y%m%d"),
    })
    urls = (
        ("eastmoney", EASTMONEY + "?" + query),
        ("sina", sina_minute_url(symbol, scale=15, count=SINA_BAR_COUNT)),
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
            lots = DIRECT_SOURCE["volume_lot_size"] if eastmoney else 1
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


def probe(root, report_day, symbols, *, clock=lambda: datetime.now(TZ), fetcher=fetch):
    """Read the report's missing symbols without waiting for or updating an archive."""
    targets = list(dict.fromkeys(symbols))
    if not 0 < len(targets) <= MAX_SYMBOLS or any(not re.fullmatch(r"(?:sh|sz)[0-9]{6}", s) for s in targets):
        raise ValueError("opening_probe_requires_bounded_shanghai_shenzhen_symbols")
    now = clock().astimezone(TZ)
    cutoff = datetime.combine(report_day, CUTOFF, TZ)
    if now.date() != report_day or now < cutoff:
        return {"status": "outside_collection_window", "report_date": report_day.isoformat()}
    calendar = resolve_dates(root, cutoff, "intraday")
    if not calendar["is_trading_day"]:
        return {"status": "market_closed", "report_date": report_day.isoformat()}
    previous_day = date.fromisoformat(calendar["market_date"])
    quotes, gaps = {}, {}
    with ThreadPoolExecutor(max_workers=min(8, len(targets))) as pool:
        requests = {symbol: pool.submit(collect, symbol, cutoff, previous_day, fetcher=fetcher, clock=clock)
                    for symbol in targets}
        for symbol, request in requests.items():
            quote, error = request.result()
            if quote:
                quotes[symbol] = quote
            else:
                gaps[symbol] = error
    return {
        "report_date": report_day.isoformat(), "bar_end": cutoff.isoformat(),
        "previous_session": previous_day.isoformat(), "calendar_source": calendar["calendar_source"],
        "verified_at": clock().astimezone(TZ).isoformat(),
        "requested": targets, "quotes": quotes, "gaps": gaps,
        "status": "complete" if not gaps else "partial" if quotes else "missing",
    }


def run(root, *, replay=False, scheduled=False, clock=lambda: datetime.now(TZ), fetcher=fetch, pause=sleep):
    now = clock().astimezone(TZ)
    day = now.date()
    cutoff = datetime.combine(day, CUTOFF, TZ)
    ready_at = cutoff + timedelta(seconds=5)
    report_at = datetime.combine(day, EARLY_REPORT_AT, TZ)
    if (now < cutoff and not (scheduled and now.time() >= PREPARE_AT)) or (now.time() >= time(10, 20) and not replay):
        return {"status": "outside_collection_window"}
    calendar = resolve_dates(root, cutoff, "intraday")
    if not calendar["is_trading_day"]:
        return {"status": "market_closed"}
    if scheduled and now < ready_at:
        pause((ready_at - now).total_seconds())
    previous_day = datetime.fromisoformat(calendar["market_date"]).date()
    targets, source = opening_plan(root, cutoff, previous_day)
    manifest_path = root / MANIFEST
    manifest = json.loads(manifest_path.read_bytes()) if manifest_path.is_file() else {"schema_version": 1, "daily": {}}
    day_key = day.isoformat()
    primary = manifest["daily"].get(day_key)
    replays = manifest.setdefault("replays", {})
    reference = replays.get(day_key, primary) if replay or now > report_at else primary
    archived = {}
    if reference:
        archived, _ = read_hashed(root, reference, root / OUTPUT / "archive" / day_key, path_key="selected_file")
        if archived["report_date"] != day_key or archived["bar_end"] != cutoff.isoformat():
            raise ValueError("opening_archive_date_mismatch")
    quotes = dict(archived.get("quotes", {}))
    gaps = {}
    missing = [symbol for symbol in targets if symbol not in quotes]
    with ThreadPoolExecutor(max_workers=16) as pool:
        for attempt in range(2 if scheduled else 1):
            if not missing:
                break
            if attempt:
                if clock() >= cutoff + timedelta(minutes=4):
                    break
                pause(8)
            requests = {symbol: pool.submit(collect, symbol, cutoff, previous_day, fetcher=fetcher, clock=clock)
                        for symbol in missing}
            gaps = {}
            for symbol, request in requests.items():
                quote, error = request.result()
                if quote:
                    quotes[symbol] = quote
                else:
                    gaps[symbol] = error
            missing = list(gaps)
    quotes = {symbol: quotes[symbol] for symbol in targets if symbol in quotes}
    status = "complete" if not gaps else "partial" if quotes else "missing"
    if reference and quotes == archived.get("quotes") and targets == archived.get("requested"):
        return reference
    published = clock().astimezone(TZ)
    collection_mode = "replay" if replay or published > report_at else "live"
    snapshot = {
        "schema_version": 1, "report_date": day_key, "bar_start": cutoff.replace(minute=30).isoformat(),
        "bar_end": cutoff.isoformat(), "published_at": published.isoformat(),
        "collection_mode": collection_mode,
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
        "collection_mode": snapshot["collection_mode"],
        "state": status, "requested_count": len(targets), "quote_count": len(quotes),
        "selected_file": path.as_posix(), "sha256": hashlib.sha256(raw).hexdigest(),
    }
    manifest["direct_source"] = DIRECT_SOURCE
    if collection_mode == "replay":
        replays[day_key] = reference
    # Evening and verification replays must not replace the version the early
    # report could already read. Retain legacy late-only days in the daily map.
    if (collection_mode == "live" or not primary or primary.get("collection_mode") == "replay"
            or datetime.fromisoformat(primary["published_at"]) > report_at):
        manifest["daily"][day_key] = reference
    manifest["daily"] = dict(sorted(manifest["daily"].items())[-15:])
    manifest["replays"] = {k: replays[k] for k in manifest["daily"] if k in replays}
    manifest["latest"] = manifest["daily"][max(manifest["daily"])]
    write_json(manifest_path, manifest)
    return reference


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--replay", action="store_true", help="Allow late recovery of today's exact opening bar.")
    mode.add_argument("--scheduled", action="store_true", help="Wait for the first bar and retry missing symbols once before 09:49.")
    mode.add_argument("--probe", type=date.fromisoformat, metavar="YYYY-MM-DD",
                      help="Check named symbols directly with today's date and without writing files.")
    parser.add_argument("--symbols", nargs="+", metavar="SYMBOL", help="Symbols for --probe, e.g. sh510300 sz399001.")
    args = parser.parse_args()
    if bool(args.probe) != bool(args.symbols):
        parser.error("--probe and --symbols must be provided together")
    result = (probe(Path.cwd(), args.probe, args.symbols) if args.probe else
              run(Path.cwd(), replay=args.replay, scheduled=args.scheduled))
    print(json.dumps(result, ensure_ascii=False))
