"""Fit expanded-universe research weights with purged, chronological diagnostics."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import gzip
import json
from pathlib import Path
import statistics
import subprocess

from market_screen.early import POOLS
from .daily_model import FEATURES
from .early_model import block_interval, matrix
from .history_qlib import file_digest
from .history_source import TZ, write
from .selective_diagnostic import read_git
from .selective_evidence import COSTS_BPS, describe_returns
from .selective_profit import (CALIBRATION_DATES, PURGE_DATES, SCORE_FLOOR, STRESS_COST_PCT,
                               best_per_date, calibration_screen)

VERSION = "expanded_mainboard_t3_20261130_v1"
FIRST_TEST_INDEX = 756
TEST_DATES = 126
VALIDATION_DATES = 63
TAIL_LOSS_PCT = 3.0
TAIL_SCORE_WEIGHT = 2.0
MAX_TAIL_SCORE = 0.20
FITTED = ("pilot_512_regression", "expanded_regression", "expanded_profit", "expanded_downside")
SETTLED = "settled_price_proxy"
UNFILLED = "unfilled_price_proxy"


def fold_masks(days, ends, known, old, dates, first):
    calibration = first - CALIBRATION_DATES
    validation = calibration - VALIDATION_DATES - PURGE_DATES
    train = known & (days < dates[validation]) & (ends < dates[validation])
    valid = known & (days >= dates[validation]) & (days < dates[calibration - PURGE_DATES]) & (ends < dates[calibration])
    tune = (days >= dates[calibration]) & (days < dates[first])
    test = (days >= dates[first]) & (days <= dates[min(first + TEST_DATES, len(dates)) - 1])
    return train, valid, tune, test, train & old, valid & old


def fit(kind, x, y, train, valid=None, rounds=160):
    import lightgbm as lgb

    objective, metric = ("regression", "l2") if kind.endswith("regression") else ("binary", "binary_logloss")
    options = {"objective": objective, "metric": metric, "learning_rate": 0.03, "max_depth": 4,
               "num_leaves": 15, "min_data_in_leaf": 100, "lambda_l2": 10, "num_threads": 3,
               "seed": 20261130, "verbosity": -1, "deterministic": True, "force_col_wise": True}
    train_data = lgb.Dataset(x[train], label=y[train])
    if valid is None:
        return lgb.train(options, train_data, num_boost_round=rounds)
    validation = lgb.Dataset(x[valid], label=y[valid], reference=train_data)
    return lgb.train(options, train_data, num_boost_round=rounds, valid_sets=[validation],
                     callbacks=[lgb.early_stopping(18, verbose=False)])


def prepare(rows, coverage):
    import numpy as np

    seen = set()
    for row in rows:
        key = row["date"], row["code"]
        if key in seen or row["date"] >= coverage["cutoff_exclusive"]:
            raise ValueError("expanded_duplicate_or_out_of_cutoff_record")
        seen.add(key)
        if row["label_end_date"] and not row["date"] < row["label_end_date"] < coverage["cutoff_exclusive"]:
            raise ValueError("expanded_label_end_out_of_cutoff")
        valued = row["execution_state"] == SETTLED
        stock, index = (row["gross_stock_pct"], row["gross_index_pct"]) if valued else (0.0, 0.0)
        row["returns"] = (stock, index) if valued else None
        row["target_t3_net_excess_pct"] = stock - index - COSTS_BPS[0] / 100 if valued else 0.0
        row["profitable_after_stress"] = int(valued and stock > STRESS_COST_PCT)
        row["downside_after_stress"] = int(valued and stock - STRESS_COST_PCT <= -TAIL_LOSS_PCT)
    if Counter(row["execution_state"] for row in rows) != coverage["state_counts"]:
        raise ValueError("expanded_dataset_coverage_mismatch")
    x, regression = matrix(rows, FEATURES)
    if not np.isfinite(x).all() or not np.isfinite(regression).all():
        raise ValueError("nonfinite_expanded_training_row")
    labels = {model: regression for model in FITTED if model.endswith("regression")}
    labels.update(expanded_profit=np.asarray([row["profitable_after_stress"] for row in rows]),
                  expanded_downside=np.asarray([row["downside_after_stress"] for row in rows]))
    return x, labels


def early_control(rows):
    chosen = {}
    for row in rows:
        f = row["features"]
        key = (POOLS.index(row["setup"]), f["signal_age_sessions"], abs(f["distance_to_mid_atr"]), row["code"])
        if row["date"] not in chosen or key < chosen[row["date"]][0]:
            chosen[row["date"]] = key, row
    return {day: choice[1] for day, choice in chosen.items()}


def risk_picks(rows, scores):
    by_day = best_per_date(rows, scores["expanded_profit"] - TAIL_SCORE_WEIGHT * scores["expanded_downside"])
    chosen = {row["date"]: row for row, _ in by_day}
    score_by_code_date = {(row["date"], row["code"]): (float(profit), float(downside))
                          for row, profit, downside in zip(rows, scores["expanded_profit"],
                                                          scores["expanded_downside"], strict=True)}
    strict = {}
    for day, row in chosen.items():
        profit, downside = score_by_code_date[day, row["code"]]
        if profit >= SCORE_FLOOR and downside <= MAX_TAIL_SCORE:
            strict[day] = row
    return chosen, strict


def summarize(choices):
    values = [row["returns"] for row in choices.values() if row["returns"] is not None]
    states = Counter(row["execution_state"] for row in choices.values())
    return {"selected": len(choices), "settled": len(values), "states": dict(states),
            "costs_bps": {str(cost): {
                "absolute": describe_returns([stock - cost / 100 for stock, _ in values]),
                "excess": describe_returns([stock - index - cost / 100 for stock, index in values]),
            } for cost in COSTS_BPS}}


def return_for_pair(row):
    if row["returns"] is not None:
        return row["returns"][0] - STRESS_COST_PCT
    if row["execution_state"] == UNFILLED:
        return 0.0
    return None


def paired(left, right):
    delta = []
    intersect = sorted(left.keys() & right.keys())
    for day in intersect:
        x, y = return_for_pair(left[day]), return_for_pair(right[day])
        if x is not None and y is not None:
            delta.append(x - y)
    return {"same_choice_dates": len(intersect), "settled_pair_dates": len(delta),
            "mean_net_delta_pct_40bp": statistics.mean(delta) if delta else None,
            "5_signal_date_block_interval_95": block_interval(delta)}


def evaluate(rows, days, dates, x, labels, old, known, ends):
    import numpy as np

    picks = {name: {} for name in (*FITTED[:3], "expanded_profit_with_downside", "strict_abstention", "early_rule")}
    iterations, slices = {model: [] for model in FITTED}, []
    for first in range(FIRST_TEST_INDEX, len(dates), TEST_DATES):
        train, valid, tune, test, old_train, old_valid = fold_masks(days, ends, known, old, dates, first)
        tune_rows = [rows[i] for i in np.flatnonzero(tune)]
        test_rows = [rows[i] for i in np.flatnonzero(test)]
        tune_scores, test_scores = {}, {}
        # The control and new regression differ only in available training codes.
        for kind in FITTED:
            model = fit(kind, x, labels[kind], old_train, old_valid) if kind.startswith("pilot_") else fit(
                kind, x, labels[kind], train, valid)
            iterations[kind].append(model.best_iteration)
            test_scores[kind] = model.predict(x[test], num_threads=3)
            if kind in ("expanded_profit", "expanded_downside"):
                tune_scores[kind] = model.predict(x[tune], num_threads=3)
        for kind in FITTED[:3]:
            picks[kind].update({row["date"]: row for row, _ in best_per_date(test_rows, test_scores[kind])})
        _, tune_picks = risk_picks(tune_rows, tune_scores)
        # Only outcomes known before this test block may certify abstention.
        mature = {day: row for day, row in tune_picks.items()
                  if row["label_end_date"] and row["label_end_date"] < dates[first]}
        gate = calibration_screen([(row, SCORE_FLOOR) for row in mature.values()])
        gate["unresolved_selected"] = sum(row["execution_state"] not in {SETTLED, UNFILLED} for row in mature.values())
        gate["accepted"] = gate["accepted"] and not gate["unresolved_selected"]
        risk, strict = risk_picks(test_rows, test_scores)
        picks["expanded_profit_with_downside"].update(risk)
        picks["early_rule"].update(early_control(test_rows))
        if gate["accepted"]:
            picks["strict_abstention"].update(strict)
        slices.append({"training_label_end": str(max(ends[train])), "validation_label_end": str(max(ends[valid])),
                      "first_test_date": str(dates[first]), "last_test_date": str(max(days[test])),
                      "expanded_train": int(train.sum()), "pilot_train": int(old_train.sum()),
                      "test_rows": len(test_rows), "score_gate_candidates_without_calibration": len(strict),
                      "calibration": gate})
        print(f"fold {len(slices)} through {slices[-1]['last_test_date']}, "
              f"{int(train.sum()):,} training samples, strict {gate['accepted']}", flush=True)
    return picks, iterations, slices


def run(root, ref, data_dir, output):
    import numpy as np
    import lightgbm as lgb

    commit = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
                                     cwd=root, text=True).strip()
    config = read_git(root, commit, "config/daily_model.json")
    pilot_path = Path(config["training_dataset"]["file"]).parents[2] / "status.json"
    pilot = read_git(root, commit, pilot_path.as_posix())
    manifest = read_git(root, commit, pilot["source_manifest_file"], pilot["source_manifest_sha256"])
    old_codes = {code.split(".")[1] for code in manifest["selected_codes"]}
    coverage = json.loads((data_dir / "coverage.json").read_bytes())
    if coverage["cutoff_exclusive"] != config["exclude_reviewed_from"]:
        raise ValueError("expanded_training_cutoff_mismatch")
    path = data_dir / "dataset.jsonl.gz"
    if file_digest(path) != coverage["dataset_sha256"]:
        raise ValueError("expanded_training_dataset_hash_mismatch")
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        rows = sorted((json.loads(line) for line in stream), key=lambda row: (row["date"], row["code"]))
    days = np.asarray([row["date"] for row in rows])
    ends = np.asarray([row["label_end_date"] or "9999-12-31" for row in rows])
    dates = np.unique(days)
    known = np.asarray([row["execution_state"] in {SETTLED, UNFILLED} for row in rows])
    old = np.asarray([row["code"] in old_codes for row in rows])
    if len(dates) <= FIRST_TEST_INDEX:
        raise ValueError("expanded_training_requires_more_than_756_signal_dates")
    x, labels = prepare(rows, coverage)
    picks, iterations, slices = evaluate(rows, days, dates, x, labels, old, known, ends)
    models = {}
    for kind in FITTED[1:]:
        rounds = int(statistics.median(iterations[kind]))
        model = fit(kind, x, labels[kind], known, rounds=rounds)
        models[kind] = {"boosting_rounds": model.current_iteration(), "weights": model.model_to_string()}
    fitted_count = int(known.sum())
    fit_codes = {rows[i]["code"] for i in np.flatnonzero(known)}
    status = {"version": VERSION, "finished_at": datetime.now(TZ).isoformat(), "source_revision": commit,
              "archive_sha256": coverage["archive_sha256"], "dataset_sha256": coverage["dataset_sha256"],
              "cutoff_exclusive": coverage["cutoff_exclusive"], "dataset_rows": len(rows),
              "signal_dates": len(dates), "training_rows": fitted_count, "training_codes": len(fit_codes),
              "training_signal_dates": len(set(days[known])), "fitted_models": len(slices) * len(FITTED) + len(models),
              "fit_observations_across_folds_and_final_heads": sum(s["pilot_train"] + 3 * s["expanded_train"]
                                                                  for s in slices) + fitted_count * len(models),
              "population": {key: coverage[key] for key in ("source_codes", "codes_with_history", "codes_with_signals",
                                                            "bars", "state_counts", "basis")},
              "source_gap_count": len(coverage["source_gaps"]),
              "scope": "chronological_development_price_proxy_not_independent_forward_results",
              "costs_bps": list(COSTS_BPS), "abstention_score_floor": SCORE_FLOOR,
              "risk_filter": {"tail_loss_pct": TAIL_LOSS_PCT, "tail_score_weight": TAIL_SCORE_WEIGHT,
                              "maximum_tail_score": MAX_TAIL_SCORE},
              "calibration_accepted_folds": sum(s["calibration"]["accepted"] for s in slices),
              "folds": slices, "roles": {kind: summarize(candidates) for kind, candidates in picks.items()},
              "expanded_regression_vs_pilot": paired(picks["expanded_regression"], picks["pilot_512_regression"]),
              "profit_with_downside_vs_profit": paired(picks["expanded_profit_with_downside"], picks["expanded_profit"]),
              "qualification": "historical_st_halts_execution_corporate_actions_and_benchmark_not_fully_audited",
              "production_activation": False}
    state = {"version": VERSION, "runtime": {"lightgbm": lgb.__version__, "numpy": np.__version__},
             "feature_names": list(FEATURES), "setup_indicator_order": list(POOLS),
             "training_rows": fitted_count, "training_codes": len(fit_codes),
             "dataset_sha256": coverage["dataset_sha256"], "cutoff_exclusive": coverage["cutoff_exclusive"],
             "objectives": {"expanded_regression": "3_session_net_excess_at_20bps",
                            "expanded_profit": "3_session_positive_net_absolute_at_40bps",
                            "expanded_downside": "3_session_net_absolute_at_or_below_minus_3pct_at_40bps"},
             "scope": "frozen_historical_research_weights", "production_activation": False, "models": models}
    for kind, model in models.items():
        reloaded = lgb.Booster(model_str=model["weights"])
        if reloaded.num_feature() != x.shape[1] or not np.isfinite(reloaded.predict(x[-64:], num_threads=3)).all():
            raise ValueError("expanded_model_round_trip_failed:" + kind)
    if (output / "status.json").exists() or (output / "models.json").exists():
        raise ValueError("refuse_to_replace_expanded_research_run")
    write(output / "models.json", state)
    status["models_sha256"] = file_digest(output / "models.json")
    write(output / "status.json", status)
    print(f"frozen research weights: {fitted_count:,} samples, {len(fit_codes):,} codes", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(Path.cwd(), args.ref, args.data, args.output)
