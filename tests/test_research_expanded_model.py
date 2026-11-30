from datetime import date, timedelta
import unittest

import numpy as np

from research_system.expanded_model_training import fold_masks, paired
from research_system.expanded_universe import mainboard_intervals, t3_outcome


class ExpandedUniverseTests(unittest.TestCase):
    def test_historical_listing_range_keeps_delistings_and_later_ipos(self):
        membership = (b"SH600001\t2000-01-01\t2020-05-01\nSZ001001\t2024-01-01\t2026-11-10\n"
                      b"SZ300001\t2020-01-01\t2026-11-10\nSH600002\t2026-01-20\t2026-11-10\n")
        self.assertEqual({"SH600001", "SZ001001"},
                         set(mainboard_intervals(membership, "2018-01-02", "2026-01-20")))

    def test_fixed_horizon_does_not_turn_missing_quote_into_unfilled(self):
        dates = [f"2026-01-{day:02d}" for day in range(5, 12)]
        sessions = {day: i for i, day in enumerate(dates)}
        bars = {d: {"open": 10, "close": 11, "low": 9.9, "high": 11.2, "preclose": 10,
                    "tradestatus": "1", "isST": "unknown", "volume": 1000} for d in dates}
        benchmark = {d: {"open": 100, "close": 102} for d in dates}
        outcome = t3_outcome(dates[0], dates, sessions, bars, bars, benchmark)
        self.assertEqual(dates[1], outcome["entry_date"])
        self.assertEqual(dates[4], outcome["label_end_date"])
        self.assertAlmostEqual(10, outcome["gross_stock_pct"])
        self.assertAlmostEqual(2, outcome["gross_index_pct"])
        bar = bars.pop(dates[1])
        self.assertEqual("missing_entry_quote", t3_outcome(dates[0], dates, sessions, bars, bars,
                                                           benchmark)["execution_state"])
        bars[dates[1]] = bar
        bars[dates[4]]["low"] = bars[dates[4]]["high"]
        self.assertEqual("unresolved_exit_price_proxy", t3_outcome(dates[0], dates, sessions, bars, bars,
                                                                  benchmark)["execution_state"])

    def test_fold_purges_crossing_labels_but_preserves_unknown_on_test_dates(self):
        dates = np.array([(date(2020, 1, 1) + timedelta(days=i)).isoformat() for i in range(800)])
        known = np.ones(len(dates), dtype=bool)
        known[780] = False
        ends = np.roll(dates, -7)
        ends[-7:] = "9999-12-31"
        train, valid, calibration, test, _, _ = fold_masks(dates, ends, known, known, dates, 756)
        self.assertLess(max(ends[train]), min(dates[valid]))
        self.assertLess(max(ends[valid]), min(dates[calibration]))
        self.assertLess(max(dates[calibration]), min(dates[test]))
        self.assertTrue(test[780])

    def test_paired_return_keeps_proven_unfilled_proxy_but_not_missing_exit(self):
        arrived = {"returns": (1., 0.), "execution_state": "settled_price_proxy"}
        skipped = {"returns": None, "execution_state": "unfilled_price_proxy"}
        missing = {"returns": None, "execution_state": "unresolved_exit_price_proxy"}
        result = paired({"2026-01-06": arrived, "2026-01-07": arrived},
                        {"2026-01-06": skipped, "2026-01-07": missing})
        self.assertEqual(2, result["same_choice_dates"])
        self.assertEqual(1, result["settled_pair_dates"])
        self.assertAlmostEqual(.6, result["mean_net_delta_pct_40bp"])
