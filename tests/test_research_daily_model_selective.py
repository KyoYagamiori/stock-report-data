import unittest

from research_system.daily_model_retraining import forward_comparison
from research_system.ledger import stamp
from research_system.selective_evidence import proxy_comparison, selections
from research_system.selective_profit import best_per_date, calibration_screen


def signal(code, *, registered="2026-12-01T20:00:00+08:00", entry="2026-12-02", ranks=(1, 1, 1)):
    return {"signal_id": code, "code": code, "feature_date": registered[:10], "model_sha256": "a" * 64,
            "entry_date": entry, "cohort_id": registered, "setup": "fresh_mid_reclaim",
            "prediction_registered_at": registered, "public_available_by": registered,
            "features": {"signal_age_sessions": 1, "distance_to_mid_atr": 0.2},
            "scores": {"lightgbm": 0.5, "ridge": 0.1},
            "ranks": dict(zip(("lightgbm", "ridge", "early_rule"), ranks, strict=True)), "outcomes": {}}


class SelectiveTrialTests(unittest.TestCase):
    def test_failed_first_pick_abstains_even_if_later_batch_and_outcome_look_better(self):
        first = signal("600001", ranks=(1, 3, 2))
        rule = signal("600002", ranks=(2, 1, 1))
        later = signal("600003", registered="2026-12-01T21:00:00+08:00")
        result = selections([later, rule, first])
        self.assertEqual({}, result["selective"])
        self.assertEqual(first, result["lightgbm"][first["entry_date"]])
        self.assertEqual(rule, result["early_rule"][first["entry_date"]])

    def test_nonfinite_or_missing_input_cannot_confirm_a_pick(self):
        first = signal("600001")
        first["scores"]["ridge"] = float("nan")
        self.assertFalse(selections([first])["selective"])
        first["scores"]["ridge"] = 0.3
        del first["features"]["distance_to_mid_atr"]
        self.assertFalse(selections([first])["selective"])

    def test_proxies_use_entry_publication_and_cost_without_replacing_unfilled(self):
        first = signal("600001")
        missed = signal("600002", entry="2026-12-03")
        missed["public_available_by"] = "2026-12-03T09:30:00+08:00"
        unfilled = signal("600003", entry="2026-12-04")
        outcome = {"state": "matured_price_proxy", "entry_price_proxy": 100, "exit_price_proxy": 100.3,
                   "label_recorded_at": "2026-12-09T18:30:00+08:00"}
        for item in (first, missed):
            item["outcomes"]["3"] = {**outcome, "entry_date": item["entry_date"]}
        unfilled["outcomes"]["3"] = {**outcome, "entry_date": unfilled["entry_date"],
                                      "state": "unfilled_price_proxy"}
        arms = selections([first, missed, unfilled])
        before_label = proxy_comparison(arms, stamp("2026-12-09T18:00:00+08:00"))["arms"]["selective"]
        self.assertEqual(0, before_label["priced_count"])
        view = proxy_comparison(arms, stamp("2026-12-10T21:00:00+08:00"))["arms"]["selective"]
        self.assertEqual(3, view["selected_count"])
        self.assertEqual(1, view["priced_count"])
        self.assertEqual(1, view["states"]["publication_unverified"])
        self.assertEqual(1, view["states"]["unfilled_price_proxy"])
        self.assertEqual(1, view["costs_bps"]["20"]["positive_count"])
        self.assertEqual(0, view["costs_bps"]["40"]["positive_count"])

    def test_calibration_rejects_small_samples_and_unprofitable_high_hit_rates(self):
        gain = {"profitable_after_stress": 1, "returns": (1.0, 0.1)}
        loss = {"profitable_after_stress": 0, "returns": (-12.0, 0.1)}
        winners = [(gain, 0.70)] * 30
        self.assertFalse(calibration_screen(winners)["accepted"])
        winners += [(loss, 0.70)] * 10
        result = calibration_screen(winners)
        self.assertEqual(0.75, result["positive_fraction"])
        self.assertLess(result["mean_net_pct"], 0)
        self.assertFalse(result["accepted"])
        self.assertTrue(calibration_screen([(gain, 0.70)] * 40)["accepted"])

    def test_binary_top_selection_uses_one_code_per_date_and_fixed_tie_break(self):
        rows = [{"date": "2026-12-01", "code": code} for code in ("600003", "600001", "600002")]
        self.assertEqual([(rows[1], 0.7)], best_per_date(rows, [0.7, 0.7, 0.5]))

    def test_forward_profitability_keeps_only_complete_three_arm_pairs(self):
        new = signal("600001")
        old = signal("600002")
        for episode in (new, old):
            episode["research_candidate"] = {"sha256": "abc", "score": float(episode is new)}
            episode["scores"]["lightgbm"] = float(episode is old)
        labels = [{"signal_id": ep["signal_id"], "target_t3_net_excess_pct": 0.1,
                   "gross_adjusted_stock_return_pct": 0.3} for ep in (new, old)]
        result = forward_comparison([new, old], labels[:1], {"sha256": "abc"}, "lightgbm")
        self.assertEqual(0, result["audited_absolute_net_returns"]["denominator_per_arm"])
        self.assertEqual(1, result["awaiting_audited_labels"])
        result = forward_comparison([new, old], labels, {"sha256": "abc"}, "lightgbm")
        absolute = result["audited_absolute_net_returns"]
        self.assertEqual(1, absolute["denominator_per_arm"])
        self.assertEqual(1, absolute["costs_bps"]["20"]["candidate"]["positive_count"])
        self.assertEqual(0, absolute["costs_bps"]["40"]["candidate"]["positive_count"])
