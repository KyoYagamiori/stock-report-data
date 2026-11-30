"""T+3 profitability evidence and a reproducible comparison of a rejected filter."""
from __future__ import annotations

from collections import Counter, defaultdict
import math
import statistics

from market_screen.early import POOLS
from .ledger import stamp

VERSION = "daily_selective_t3_20261130_v1"
COSTS_BPS = (20, 40)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def passes_filter(episode):
    """Use only the features and full-pool ranks frozen at registration."""
    ranks, scores, features = episode["ranks"], episode["scores"], episode["features"]
    age = features.get("signal_age_sessions")
    distance = features.get("distance_to_mid_atr")
    return (ranks.get("lightgbm") == 1
            and ranks.get("ridge") in (1, 2) and ranks.get("early_rule") in (1, 2)
            and all(finite(scores.get(kind)) and scores[kind] > 0 for kind in ("lightgbm", "ridge"))
            and finite(age) and 0 <= age <= 3
            and finite(distance) and abs(distance) <= 1.5)


def selections(episodes):
    """Choose at most one candidate per entry date, before any outcome is read."""
    by_entry, rules = defaultdict(list), {}
    for episode in episodes:
        ranks = episode["ranks"]
        if ranks.get("lightgbm") == 1:
            by_entry[episode["entry_date"]].append(episode)
        if ranks.get("early_rule") == 1:
            rules[episode["entry_date"], episode["cohort_id"], episode["setup"]] = episode

    arms = {"selective": {}, "lightgbm": {}, "early_rule": {}}
    for day, candidates in sorted(by_entry.items()):
        model = min(candidates, key=lambda ep: (stamp(ep["prediction_registered_at"]),
                                               POOLS.index(ep["setup"]), ep["code"]))
        arms["lightgbm"][day] = model
        if passes_filter(model):
            arms["selective"][day] = model
        rule = rules.get((day, model["cohort_id"], model["setup"]))
        if rule is not None:
            arms["early_rule"][day] = rule
    return arms


def describe_returns(values):
    gains = [value for value in values if value > 0]
    losses = [value for value in values if value < 0]
    return {"positive_count": len(gains), "negative_count": len(losses),
            "mean_gain_pct": statistics.mean(gains) if gains else None,
            "mean_loss_pct": statistics.mean(losses) if losses else None,
            "mean_pct": statistics.mean(values) if values else None,
            "worst_pct": min(values) if values else None}


def price_proxy(episode, now):
    entry_at = stamp(episode["entry_date"] + "T09:30:00+08:00")
    available = stamp(episode["public_available_by"]) if episode.get("public_available_by") else None
    if (available is None or not stamp(episode["prediction_registered_at"]) <= available < entry_at
            or available > now):
        return ("pending_publication" if now < entry_at else "publication_unverified"), None
    outcome = episode.get("outcomes", {}).get("3", {})
    state = outcome.get("state", "pending")
    if state not in {"matured_price_proxy", "unfilled_price_proxy"}:
        return state, None
    if stamp(outcome["label_recorded_at"]) > now:
        return "pending", None
    if outcome.get("entry_date") != episode["entry_date"]:
        return "outcome_entry_date_mismatch", None
    if state == "unfilled_price_proxy":
        return state, None
    entry, exit_price = outcome.get("entry_price_proxy"), outcome.get("exit_price_proxy")
    if not (finite(entry) and entry > 0 and finite(exit_price) and exit_price > 0):
        return "invalid_price_proxy", None
    return state, (exit_price / entry - 1) * 100


def proxy_comparison(arms, now):
    comparison = {}
    for role, selected in arms.items():
        observations = [price_proxy(ep, now) for ep in selected.values()]
        gross = [value for _, value in observations if value is not None]
        comparison[role] = {"selected_count": len(selected), "priced_count": len(gross),
                            "states": dict(Counter(state for state, _ in observations)),
                            "costs_bps": {str(bps): describe_returns([value - bps / 100 for value in gross])
                                          for bps in COSTS_BPS}}
    return {"entry_dates_with_model_pick": len(arms["lightgbm"]),
            "selective_skipped_dates": len(arms["lightgbm"]) - len(arms["selective"]),
            "missing_same_cohort_rule_dates": len(arms["lightgbm"]) - len(arms["early_rule"]),
            "measurement": "absolute_fixed_horizon_price_proxy",
            "arms": comparison}
