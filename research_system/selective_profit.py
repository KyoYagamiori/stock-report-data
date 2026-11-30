"""Development-only model of positive T+3 returns after a 40 bp round trip."""
from __future__ import annotations

import math
import statistics

from .early_model import block_interval, matrix, split
from .model import eligible_train
from .selective_evidence import COSTS_BPS

CALIBRATION_DATES = 126
PURGE_DATES = 5
SCORE_FLOOR = 0.60
MIN_CALIBRATION_PICKS = 40
POSITIVE_FRACTION_TARGET = 0.75
INTERVAL_LOWER_TARGET = 0.65
STRESS_COST_PCT = max(COSTS_BPS) / 100


def fit_binary(train, valid, features):
    import lightgbm as lgb
    x, _ = matrix(train, features)
    vx, _ = matrix(valid, features)
    train_data = lgb.Dataset(x, label=[row["profitable_after_stress"] for row in train])
    valid_data = lgb.Dataset(vx, label=[row["profitable_after_stress"] for row in valid])
    return lgb.train({"objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
                      "num_leaves": 15, "max_depth": 4, "min_data_in_leaf": 50, "lambda_l2": 10,
                      "seed": 20261130, "deterministic": True, "force_col_wise": True,
                      "num_threads": 2, "verbosity": -1},
                     train_data, num_boost_round=200, valid_sets=[valid_data],
                     callbacks=[lgb.early_stopping(20, verbose=False)])


def best_per_date(rows, scores):
    winners = {}
    for row, score in zip(rows, scores, strict=True):
        if not math.isfinite(score):
            raise ValueError("selective_profit_score_not_finite")
        day = row["date"]
        key = -score, row["code"]
        if day not in winners or key < winners[day][0]:
            winners[day] = key, row
    return [(winners[day][1], -winners[day][0][0]) for day in sorted(winners)]


def calibration_screen(winners):
    entries = [row for row, score in winners if score >= SCORE_FLOOR]
    wins = [row["profitable_after_stress"] for row in entries]
    priced = [row["returns"] for row in entries if row["returns"] is not None]
    # Unfilled observations count as no profit. Unresolved historical labels were
    # already excluded by the source builder and reported separately.
    mean_net = (sum(stock - STRESS_COST_PCT for stock, _ in priced) / len(entries)) if entries else None
    mean_excess = (sum(stock - benchmark - STRESS_COST_PCT for stock, benchmark in priced) / len(entries)
                   if entries else None)
    fraction = statistics.mean(wins) if wins else None
    interval = block_interval(wins) if len(entries) >= MIN_CALIBRATION_PICKS else None
    return {"selected_count": len(entries), "net_positive_count": sum(wins), "positive_fraction": fraction,
            "5_signal_date_block_interval_95": interval, "mean_net_pct": mean_net,
            "mean_net_excess_pct": mean_excess,
            "accepted": (interval is not None and fraction >= POSITIVE_FRACTION_TARGET
                         and interval[0] >= INTERVAL_LOWER_TARGET and mean_net > 0 and mean_excess > 0)}


def rolling_binary(rows, features):
    dates = sorted({row["date"] for row in rows})
    ungated, gated, reports = {}, {}, []
    # Leave the existing chronological model's minimum warmup intact, with a
    # separate, purged calibration block between fitting and each test block.
    for start in range(451 + CALIBRATION_DATES + PURGE_DATES, len(dates), 63):
        calibration_start = start - CALIBRATION_DATES
        train, valid = split(rows, dates, calibration_start - PURGE_DATES)
        calibration = eligible_train(rows, set(dates[calibration_start:start]), dates[start])
        test_days = set(dates[start:start + 63])
        test = [row for row in rows if row["date"] in test_days]
        model = fit_binary(train, valid, features)
        x, _ = matrix(calibration, features)
        receipt = calibration_screen(best_per_date(calibration, model.predict(x, num_threads=2)))
        x, _ = matrix(test, features)
        decisions = best_per_date(test, model.predict(x, num_threads=2))
        ungated.update({row["date"]: row for row, _ in decisions})
        if receipt["accepted"]:
            gated.update({row["date"]: row for row, score in decisions if score >= SCORE_FLOOR})
        reports.append({"model_labels_through": max(row["label_end_date"] for row in train + valid),
                        "calibration_first_date": min(row["date"] for row in calibration),
                        "calibration_labels_through": max(row["label_end_date"] for row in calibration),
                        "test_first_date": min(test_days), "test_last_date": max(test_days),
                        "calibration": receipt})
    return ungated, gated, reports
