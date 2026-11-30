from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from market_screen.catalog import parse_bse
from market_screen.entry_plans import build, plan_for
from report_support.action_handoff import collect


DAY = "2026-11-30"


def official_page(i, code):
    page = {"number": i, "totalElements": 2, "totalPages": 2, "numberOfElements": 1,
            "content": [{"xxzqdm": code, "xxzqjc": "股份", "xxfcbj": 2, "xxjsrq": "20261130", "fxssrq": "20250103"}]}
    return ("null(" + json.dumps([page]) + ");").encode()


def setup(code, price):
    return {"code": code, "name": code, "band_status": "completed", "structure_eligible": True,
            "setups": [{"pool": "fresh_mid_reclaim", "origin": DAY}], "boll": {"mid": 10.0}, "price": price,
            "price_asof": DAY + "T15:00:00+08:00", "features": {"atr20": .50, "mid_slope_5d_atr": .1,
                                                              "relative_market_5d_pct": 2.5},
            "conditional_prices": {"signal_day_low": 9.85, "prior20_high": 11.30}}


class EntryAndCatalogTests(unittest.TestCase):
    def test_official_directory_checks_all_pages_and_duplicates(self):
        pages = [official_page(0, "920001"), official_page(1, "920002")]
        self.assertEqual(["920001", "920002"], [row["code"] for row in parse_bse(pages, DAY)])
        with self.assertRaisesRegex(ValueError, "bse_pages_incomplete"):
            parse_bse(pages[:1], DAY)
        with self.assertRaisesRegex(ValueError, "bse_member_identity_date_or_duplicate"):
            parse_bse([pages[0], official_page(1, "920001")], DAY)

    def test_reject_far_price_and_supply_explicit_band_for_nearby_price(self):
        broad = [setup("600001", 11.00), setup("600002", 10.12)]
        self.assertIsNone(plan_for(broad[0], "2026-12-01")[0])
        reader = build(broad, [DAY, "2026-12-01"], DAY, DAY + "T17:00:00+08:00")
        self.assertEqual(1, reader["conditional_count"])
        self.assertEqual(0, reader["confirmed_count"])
        plan = reader["plans"][0]
        self.assertEqual("600002", plan["code"])
        self.assertEqual(10., plan["buy_low"])
        self.assertGreaterEqual(plan["minimum_net_reward_to_risk"], 2)
        self.assertEqual("2026-12-01T11:15:00+08:00", plan["valid_until"])

    def test_later_report_does_not_extend_or_replace_original_window(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "reports/forecasts/2026/11/30"
            target.mkdir(parents=True)
            for cycle, issued, end, lower in (("early", "09:50", "11:15", 10), ("noon", "12:40", "15:00", 11)):
                record = {"schema_version": 1, "issued_at": f"{DAY}T{issued}:00+08:00", "calls": [{
                    "code": "600002", "quote_asof": DAY + "T09:45:00+08:00", "check_day": DAY, "roles": ["technical"],
                    "plan": {"action": "wait", "buy_low": lower, "buy_high": lower + .25, "stop": 9.69,
                             "entry_rule": "确认后在原买入带", "valid_until": f"{DAY}T{end}:00+08:00"}}]}
                (target / (cycle + ".json")).write_text(json.dumps(record))
            view = collect(root, datetime.fromisoformat(DAY + "T13:00:00+08:00"))
            self.assertEqual(1, len(view["plans"]))
            self.assertEqual("expired", view["plans"][0]["status"])
            self.assertEqual(10, view["plans"][0]["buy_low"])
