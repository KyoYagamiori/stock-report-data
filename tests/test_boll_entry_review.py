from datetime import datetime
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit
import unittest

from market_screen.completed_source import read_hashed
from market_screen.entry_plans import BY_DATE, LATEST, publish_daily_bundle, read_day
from market_screen.entry_review import run
from market_screen.history import write_json


NOW = datetime.fromisoformat("2026-12-09T11:31:00+08:00")
TIMES = ["10:15", "10:30", "10:45", "11:00", "11:15"]
SESSIONS = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]
PLAN = {
    "code": "601018", "name": "宁波港", "trade_date": "2026-12-09",
    "valid_from": "2026-12-09T09:50:00+08:00", "valid_until": "2026-12-09T11:15:00+08:00",
    "buy_low": 4, "buy_high": 4.05, "stop_below": 3.9,
    "confirmation": {"completed_minutes": 15, "bar_close_inside_band": True, "bar_close_above_open": True,
                     "minimum_low_above_stop": True, "test_low_at_or_below": 4,
                     "minimum_same_window_volume_ratio": 1.2},
}


def bundle(root, *, baseline="2026-12-08", target="2026-12-09", plan=PLAN):
    directory = root / "output/boll/archive" / baseline / "completed-fixture"
    published = baseline + "T18:30:00+08:00"
    reader = directory / "early_queue.json"
    write_json(reader, {"market_date": baseline, "published_at": published, "entry_plans": {
        "market_date": baseline, "target_trade_date": target, "published_at": published,
        "conditional_count": 1, "plans": [plan],
    }})
    publish_daily_bundle(root, directory, {"reader_file": reader.relative_to(root).as_posix(),
                                          "reader_sha256": hashlib.sha256(reader.read_bytes()).hexdigest()}, SESSIONS)


def fixture(url, *, missing_previous=None, trigger="10:15"):
    code = parse_qs(urlsplit(url).query)["secid"][0][2:]
    rows = [f"2026-12-08 {t},4,4,4.1,3.95,100,40000" for t in [*TIMES, "15:00"] if t != missing_previous]
    for t in ["10:00", *TIMES, "11:30", "13:15"]:
        o, c, low = (3.99, 4.02, 3.98) if t in {"10:00", trigger, "13:15"} else (4.04, 4.04, 4.03)
        rows.append(f"2026-12-09 {t},{o},{c},4.06,{low},150,60000")
    return json.dumps({"data": {"code": code, "market": 1, "klines": rows}}).encode()


class EntryReviewTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        write_json(self.root / "output/cache/trade_calendar.json", {"source": "calendar", "trade_dates": SESSIONS})
        bundle(self.root)

    def read_review(self, ref):
        return read_hashed(self.root, ref, self.root / "output/boll/archive/2026-12-09")[0]

    def test_publishes_current_plan_and_preserves_previous_window_when_latest_rolls(self):
        bundle(self.root, baseline="2026-12-09", target="2026-12-10", plan={**PLAN, "trade_date": "2026-12-10"})
        self.assertEqual(json.loads((self.root / LATEST).read_bytes())["target_trade_date"], "2026-12-10")
        result, ref = read_day(self.root, "2026-12-09", "2026-12-08", NOW)
        self.assertEqual(result["plans"], [PLAN])
        self.assertEqual(ref, json.loads((self.root / BY_DATE / "2026-12-09.json").read_bytes()))

    def test_noon_uses_completed_bars_wholly_in_original_window_and_later_price(self):
        self.assertEqual(run(self.root, "noon", clock=lambda: NOW.replace(hour=11, minute=29))["status"],
                         "awaiting_cutoff")
        ref = run(self.root, "noon", clock=lambda: NOW, fetcher=fixture)
        document = self.read_review(ref)
        row = document["results"][0]
        self.assertEqual(ref["market_cutoff"], "2026-12-09T11:30:00+08:00")
        self.assertEqual(row["expected_bars"], 5)
        self.assertEqual(row["state"], "technical_price_volume_met")
        self.assertEqual(row["execution_status"], "not_verified")
        self.assertEqual(row["technical_confirmation"]["bar_end"], "2026-12-09T10:15:00+08:00")
        self.assertEqual(row["technical_confirmation"]["same_time_volume_ratio"], 1.5)
        self.assertEqual(row["later_price_in_band"]["bar_end"], "2026-12-09T10:30:00+08:00")
        tape = document["evidence"]["sh601018"]
        self.assertEqual(hashlib.sha256((self.root / tape["raw_file"]).read_bytes()).hexdigest(), tape["raw_sha256"])
        self.assertEqual(run(self.root, "noon", clock=lambda: NOW, fetcher=lambda _: self.fail("duplicate refresh"))["status"],
                         "already_current")

    def test_partial_first_and_late_bar_do_not_convert_a_nontrigger(self):
        ref = run(self.root, "noon", clock=lambda: NOW, fetcher=lambda url: fixture(url, trigger=None))
        row = self.read_review(ref)["results"][0]
        self.assertEqual(row["state"], "window_expired_without_trigger")
        self.assertIsNone(row["later_price_in_band"])

    def test_missing_same_window_volume_remains_unknown(self):
        def fetcher(url):
            if "sina.cn" in url:
                raise OSError("provider unavailable")
            return fixture(url, missing_previous="10:15")

        ref = run(self.root, "noon", clock=lambda: NOW, fetcher=fetcher)
        row = self.read_review(ref)["results"][0]
        self.assertEqual(row["state"], "evidence_gap")
        self.assertEqual(row["missing_comparison_volume"], ["2026-12-09T10:15:00+08:00"])

    def test_original_public_plan_overrides_research_levels_and_stays_manual(self):
        write_json(self.root / "reports/forecasts/2026/12/08/evening.json", {
            "schema_version": 1, "issued_at": "2026-12-08T21:01:00+08:00",
            "calls": [{"code": "601018", "roles": ["comprehensive"], "check_day": "2026-12-09",
                       "quote_asof": "2026-12-08T15:00:00+08:00",
                       "plan": {"action": "wait", "valid_from": PLAN["valid_from"], "valid_until": PLAN["valid_until"],
                                "buy_low": 4.01, "buy_high": 4.02, "stop": 3.95, "entry_rule": "另有确认条件",
                                "sector_etf": "510300", "peer_codes": ["601298"]}}],
        })
        ref = run(self.root, "noon", clock=lambda: NOW, fetcher=fixture)
        row = self.read_review(ref)["results"][0]
        self.assertEqual(row["plan"]["buy_low"], 4.01)
        self.assertEqual(row["state"], "observed_conditions_need_review")
        self.assertEqual(row["subsector_symbols"], ["sh510300", "sh601298"])


if __name__ == "__main__":
    unittest.main()
