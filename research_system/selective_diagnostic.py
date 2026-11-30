"""Reproduce the retrospective diagnostics without changing live weights or records."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import gzip
import hashlib
import json
import math
from pathlib import Path
import subprocess

from market_screen.history import TZ
from . import selective_profit
from .daily_model import FEATURES, score_rows
from .early_model import MODELS, fit, split, validate
from .selective_evidence import COSTS_BPS, VERSION, describe_returns, proxy_comparison, selections


def read_git(root, commit, path, sha256=None):
    raw = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=root)
    if sha256 is not None and hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError(f"selective_source_hash_mismatch:{path}")
    return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)


def label(row, audit):
    if (audit["signal_date"] != row["date"] or audit["code"].split(".")[1] != row["code"]
            or audit["state"] != row["execution_state"]):
        raise ValueError("selective_historical_audit_identity_mismatch")
    if audit["state"] != "filled_daily_proxy":
        return None
    outcome = audit["exits"]["3"]
    stock, index = outcome["gross_stock_return_pct"], outcome["benchmark_return_pct"]
    original_cost = row["round_trip_cost_bps_assumption"] / 100
    if not math.isclose(stock - index - original_cost, row["target_t3_net_excess_pct"], abs_tol=1e-8):
        raise ValueError("selective_historical_audit_return_mismatch")
    return stock, index


def summarize_history(samples):
    returns = [row["returns"] for row in samples if row["returns"] is not None]
    return {"selected_count": len(samples), "priced_count": len(returns),
            "states": dict(Counter(row["execution_state"] for row in samples)),
            "costs_bps": {str(bps): {
                "absolute": describe_returns([stock - bps / 100 for stock, _ in returns]),
                "excess": describe_returns([stock - index - bps / 100 for stock, index in returns]),
            } for bps in COSTS_BPS}}


def historical_evaluation(data, audit_records, cutoff):
    development = [row for row in validate(data, scope="pilot")
                   if row["date"] < cutoff and row["label_end_date"] < cutoff]
    audits = {row["sha256"]: row["evidence"] for row in audit_records}
    dates = sorted({r["date"] for r in development})
    by_date = defaultdict(list)
    for row in development:
        row["returns"] = label(row, audits[row["execution_audit_sha256"]])
        row["profitable_after_stress"] = int(row["returns"] is not None
                                            and row["returns"][0] > selective_profit.STRESS_COST_PCT)
        by_date[row["date"]].append(row)

    views, folds = [], []
    for first in range(451, len(dates), 63):
        train, valid = split(development, dates, first)
        test_dates = dates[first:first + 63]
        artifact = {"models": {kind: fit(kind, train, valid, feature_names=FEATURES) for kind in MODELS}}
        folds.append({"training_labels_through": max(row["label_end_date"] for row in train),
                      "validation_labels_through": max(row["label_end_date"] for row in valid),
                      "test_first_date": test_dates[0], "test_last_date": test_dates[-1]})
        for day in test_dates:
            matrix = [{"code": row["code"], "setup": row["setup"], "features": row["features"],
                       # Match the live scoring contract without supplying test outcomes.
                       "target_t3_net_excess_pct": 0, "cohort_id": day, "entry_date": day,
                       "prediction_registered_at": row["signal_available_at"]} for row in by_date[day]]
            views.extend(score_rows(matrix, artifact))

    audit_days = {row["entry_date"] for row in views}
    rows = {(row["date"], row["code"]): row for row in development if row["date"] in audit_days}
    excluded = Counter(audit["state"] for audit in audits.values()
                       if audit["signal_date"] in audit_days
                       and (audit["signal_date"], audit["code"].split(".")[1]) not in rows)
    choices = selections(views)
    results = {role: summarize_history([rows[day, row["code"]] for day, row in selected.items()])
               for role, selected in choices.items()}
    ungated, gated, binary_folds = selective_profit.rolling_binary(development, FEATURES)
    results["binary_no_gate"] = summarize_history(list(ungated.values()))
    results["binary_calibrated_gate"] = summarize_history(list(gated.values()))
    results["lightgbm_on_binary_test_dates"] = summarize_history([
        rows[day, choices["lightgbm"][day]["code"]] for day in ungated])
    return {"scope": "purged_rolling_development_on_already_labeled_pilot_candidates",
            "independent_holdout": False, "source_cutoff_exclusive": cutoff,
            "candidate_rows": len(views), "candidate_codes": len({row["code"] for row in views}),
            "eligible_dates": len(audit_days), "missing_from_scoring_dataset_by_audit_state": dict(excluded),
            "folds": folds, "binary_folds": binary_folds,
            "binary_calibration_policy": {"minimum_score": selective_profit.SCORE_FLOOR,
                                          "minimum_picks": selective_profit.MIN_CALIBRATION_PICKS,
                                          "positive_fraction_target": selective_profit.POSITIVE_FRACTION_TARGET,
                                          "interval_lower_target": selective_profit.INTERVAL_LOWER_TARGET},
            "arms": results}


def run(root, ref, now):
    commit = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
                                     cwd=root, text=True).strip()
    config = read_git(root, commit, "config/daily_model.json")
    dataset = config["training_dataset"]
    data = read_git(root, commit, dataset["file"], dataset["sha256"])
    base = Path(dataset["file"]).parents[2]
    receipt = read_git(root, commit, (base / "status.json").as_posix())
    audit_file, audit_sha256 = receipt["execution_audit_file"], receipt["execution_audit_sha256"]
    audits = read_git(root, commit, audit_file, audit_sha256)
    prospective_state = read_git(root, commit, "output/research/daily_model/state.json")
    model_sha = read_git(root, commit, "output/research/daily_model/active_model.json")["sha256"]
    episodes = [ep for ep in prospective_state["episodes"].values() if ep["model_sha256"] == model_sha]
    return {"version": VERSION, "reference_commit": commit, "evaluated_at": now.isoformat(),
            "historical_source": {"dataset": dataset, "execution_audit": {"file": audit_file, "sha256": audit_sha256}},
            "historical": historical_evaluation(data, audits, config["exclude_reviewed_from"]),
            "registered_episode_replay": {"source_model_sha256": model_sha, "episodes": len(episodes),
                                          **proxy_comparison(selections(episodes), now)},
            "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD", help="source-data Git revision")
    args = parser.parse_args()
    print(json.dumps(run(Path.cwd(), args.ref, datetime.now(TZ)), ensure_ascii=False, indent=2))
