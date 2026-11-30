"""Build the expanded historical main-board research universe from a frozen Qlib release."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
import gzip
import json
import math
from pathlib import Path
import re
import tarfile

from market_screen import vcp
from market_screen.early import classify
from .history_dataset import causal_adjust, entry_rejection, points_for
from .history_qlib import FIELDS, file_digest, safe_member, verify_archive
from .history_source import canonical, write

MAINBOARD = re.compile(r"SH(?:600|601|603|605)\d{3}|SZ(?:000|001|002|003)\d{3}")
MINIMUM_OBSERVED_BARS = 160


def mainboard_intervals(raw, start, end):
    intervals = defaultdict(list)
    for line in raw.decode().splitlines():
        symbol, first, last = line.split("\t")
        if date.fromisoformat(first) > date.fromisoformat(last):
            raise ValueError("invalid_historical_listing_interval")
        if MAINBOARD.fullmatch(symbol) and first < end and last >= start:
            intervals[symbol].append((first, last))
    return dict(sorted(intervals.items()))


def extract(archive, config, cutoff, directory):
    release = json.loads(archive.with_name("qlib_bin.manifest.json").read_bytes())
    verify_archive(archive, release, config)
    directory.mkdir(parents=True, exist_ok=True)
    needed = {field + ".day.bin" for field in FIELDS}
    benchmark = config["benchmark_code"].replace(".", "").upper()
    seen = set()
    metadata = {}
    with tarfile.open(archive, "r|gz") as source:
        for member in source:
            name = safe_member(member, seen)
            if name in {"qlib_bin/calendars/day.txt", "qlib_bin/instruments/all.txt"}:
                metadata[name] = source.extractfile(member).read()
            parts = name.split("/")
            if (member.isfile() and len(parts) == 4 and parts[1] == "features" and parts[3] in needed
                    and (MAINBOARD.fullmatch(parts[2].upper()) or parts[2].upper() == benchmark)):
                target = directory.joinpath(parts[2].upper(), parts[3])
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(source.extractfile(member).read())
    calendar = metadata["qlib_bin/calendars/day.txt"].decode().splitlines()
    if sorted(set(calendar)) != calendar or calendar[-1] != config["history_end"]:
        raise ValueError("expanded_history_calendar_does_not_match_release")
    for day in calendar:
        date.fromisoformat(day)
    intervals = mainboard_intervals(metadata["qlib_bin/instruments/all.txt"], config["cohort_date"], cutoff)
    return calendar, intervals, benchmark


def reconstruct(symbol, directory, calendar, start, cutoff):
    import numpy as np

    left = next(i for i, day in enumerate(calendar) if day >= start)
    right = next(i for i, day in enumerate(calendar) if day >= cutoff)
    values = np.full((len(FIELDS), right - left), np.nan, dtype=float)
    for j, field in enumerate(FIELDS):
        data = np.fromfile(directory / symbol / (field + ".day.bin"), dtype="<f4")
        if len(data) < 2 or not np.isfinite(data[0]) or int(data[0]) != data[0] or data[0] < 0:
            raise ValueError("invalid_qlib_field_offset:" + field)
        offset = int(data[0])
        if offset + len(data) - 1 > len(calendar):
            raise ValueError("qlib_field_exceeds_calendar:" + field)
        first, last = max(left, offset), min(right, offset + len(data) - 1)
        if first < last:
            values[j, first - left:last - left] = data[1 + first - offset:1 + last - offset]
    valid = np.isfinite(values).all(axis=0) & (values[[0, 1, 2, 3, 6]] > 0).all(axis=0)
    previous, rows = None, []
    for i in np.flatnonzero(valid):
        op, hi, lo, cl, vol, amount, factor = values[:, i].tolist()
        op, hi, lo, cl = [round(value / factor, 2) for value in (op, hi, lo, cl)]
        if lo <= 0 or not lo <= min(op, cl) <= max(op, cl) <= hi:
            raise ValueError("invalid_reconstructed_ohlc:" + calendar[left + i])
        rows.append({"day": calendar[left + i], "open": op, "high": hi, "low": lo, "close": cl,
                     "volume": max(0., vol * factor * 100), "amount": max(0., amount * 1000),
                     "preclose": previous[0] * previous[1] / factor if previous else cl,
                     "tradestatus": "1" if vol > 0 else "0", "isST": "unknown"})
        previous = cl, factor
    return rows


def t3_outcome(day, calendar, sessions, raw, adjusted, benchmark):
    index = sessions[day]
    if index + 4 >= len(calendar):
        return {"execution_state": "not_matured_at_cutoff", "label_end_date": None}
    entry, exit_day = calendar[index + 1], calendar[index + 4]
    timing = {"entry_date": entry, "label_end_date": exit_day}
    if entry not in raw:
        return {**timing, "execution_state": "missing_entry_quote"}
    if reason := entry_rejection(raw[entry], allow_unknown_status=True):
        return {**timing, "execution_state": "unfilled_price_proxy", "reason": reason}
    if (any(d not in raw or raw[d]["volume"] <= 0 for d in calendar[index + 2:index + 5])
            or raw[exit_day]["low"] == raw[exit_day]["high"]
            or raw[exit_day]["close"] / raw[exit_day]["preclose"] <= .905):
        return {**timing, "execution_state": "unresolved_exit_price_proxy"}
    if entry not in benchmark or exit_day not in benchmark:
        return {**timing, "execution_state": "missing_benchmark_quote"}
    return {**timing, "execution_state": "settled_price_proxy",
            "gross_stock_pct": (adjusted[exit_day]["close"] / adjusted[entry]["open"] - 1) * 100,
            "gross_index_pct": (benchmark[exit_day]["close"] / benchmark[entry]["open"] - 1) * 100}


def build_code(symbol, listing_intervals, raw, calendar, benchmark, config):
    listed = [row for row in raw if any(first <= row["day"] <= last for first, last in listing_intervals)]
    if len(listed) < MINIMUM_OBSERVED_BARS:
        return [], len(listed)
    adjusted = causal_adjust(listed)
    raw_map, adjusted_map = ({r["day"]: r for r in rows} for rows in (listed, adjusted))
    sessions = {day: i for i, day in enumerate(calendar)}
    points = points_for(adjusted)
    import numpy as np
    from numpy.lib.stride_tricks import sliding_window_view
    liquidity = np.median(sliding_window_view(np.array([row["amount"] for row in listed]), 20), axis=1)
    seen, output = set(), []
    for i in range(MINIMUM_OBSERVED_BARS - 1, len(listed)):
        bar, point = listed[i], points[i]
        day = bar["day"]
        if (day < config["cohort_date"] or bar["volume"] <= 0 or bar["high"] == bar["low"]
                or liquidity[i - 19] < config["minimum_turnover_cny"]):
            continue
        setups, _, distance = classify(points[i - 15:i + 1])
        matched = next((s for s in setups if (s["pool"], s["origin"]) not in seen), None)
        seen.update((s["pool"], s["origin"]) for s in setups)
        if matched is None:
            continue
        vcp_state = vcp.analyze(adjusted[i - 120:i + 1])
        if not vcp_state["available"]:
            continue
        features = {key: point[point_key] for key, point_key in (
            ("mid_slope_5d_atr", "mid_slope_5d_atr"), ("bandwidth_percentile_120", "width_percentile"),
            ("return_5d_pct", "return_5d_pct"), ("return_20d_pct", "return_20d_pct"),
            ("volume_vs_previous20_median", "volume_ratio_complete"))}
        features.update(distance_to_mid_atr=distance, signal_age_sessions=matched["signal_age_sessions"],
                        **vcp.feature_values(vcp_state))
        if any(value is None or not math.isfinite(value) for value in features.values()):
            continue
        output.append({"code": symbol[2:], "date": day, "setup": matched["pool"], "features": features,
                       **t3_outcome(day, calendar, sessions, raw_map, adjusted_map, benchmark)})
    return output, len(listed)


_worker_inputs = None


def initialize_worker(directory, calendar, dates, benchmark, config, cutoff):
    global _worker_inputs
    _worker_inputs = directory, calendar, dates, benchmark, config, cutoff


def process_code(item):
    symbol, intervals = item
    directory, calendar, dates, benchmark, config, cutoff = _worker_inputs
    try:
        raw = reconstruct(symbol, directory, calendar, config["history_start"], cutoff)
        rows, bars = build_code(symbol, intervals, raw, dates, benchmark, config)
        return symbol, rows, bars, None
    except (OSError, ValueError) as exc:
        return symbol, [], 0, str(exc)


def run(archive, output, config, cutoff, workers):
    output.mkdir(parents=True, exist_ok=True)
    directory = output / "release-features"
    calendar, intervals, benchmark_symbol = extract(archive, config, cutoff, directory)
    dates = [day for day in calendar if config["history_start"] <= day < cutoff]
    benchmark = {row["day"]: row for row in reconstruct(benchmark_symbol, directory, calendar,
                                                       config["history_start"], cutoff)}
    coverage, failures, totals = {}, {}, Counter()
    partial = output / "dataset.part"
    with (partial.open("wb") as raw_dataset,
          gzip.GzipFile(filename="", fileobj=raw_dataset, mode="wb", mtime=0) as dataset,
          ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker,
                              initargs=(directory, calendar, dates, benchmark, config, cutoff)) as pool,
          ):
        for i, (symbol, rows, bars, error) in enumerate(pool.map(process_code, intervals.items(), chunksize=4), 1):
            if error:
                failures[symbol] = error
            if rows:
                dataset.write(b"".join(canonical(row) + b"\n" for row in rows))
            states = Counter(row["execution_state"] for row in rows)
            totals.update(states)
            coverage[symbol] = {"bars": bars, "signals": len(rows), "states": dict(states)}
            if i % 250 == 0 or i == len(intervals):
                print(f"universe {i}/{len(intervals)}, {sum(totals.values())} signals, {len(failures)} source gaps", flush=True)
    partial.replace(output / "dataset.jsonl.gz")
    write(output / "coverage.json", {"archive_sha256": config["release_archive_sha256"],
          "cutoff_exclusive": cutoff, "source_codes": len(intervals), "codes_with_history": sum(r["bars"] > 0 for r in coverage.values()),
          "codes_with_signals": sum(r["signals"] > 0 for r in coverage.values()), "bars": sum(r["bars"] for r in coverage.values()),
          "state_counts": dict(totals), "coverage": coverage, "source_gaps": failures,
          "dataset_sha256": file_digest(output / "dataset.jsonl.gz"),
          "basis": "observed_historical_mainboard_listing_intervals_price_proxy_st_unknown"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    config = json.loads(Path("config/history_training.json").read_bytes())
    cutoff = config["evaluation_policy"]["previously_reviewed_start_date"]
    run(args.archive, args.output, config, cutoff, args.workers)
