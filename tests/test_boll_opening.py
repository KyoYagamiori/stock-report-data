from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlparse

from market_screen.opening import MANIFEST, collect, opening_plan, probe, run


CUTOFF = datetime.fromisoformat("2026-11-30T09:45:00+08:00")


def response(symbol):
    market = int(symbol.startswith(("6", "5")) or symbol == "000001")
    return json.dumps({"data": {"code": symbol, "market": market, "klines": [
        "2026-11-27 09:45,9.8,10,10.1,9.7,100,99000",
        "2026-11-27 15:00,9.8,10,10.1,9.7,100,99000",
        "2026-11-30 09:45,10,11,11.1,9.8,150,152000",
        "2026-11-30 10:00,90,91,91,90,190,1700000",
    ]}}).encode()


class OpeningQuotesTest(unittest.TestCase):
    def test_report_probe_keeps_exact_date_and_leaves_archive_untouched(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cal = root / "output/cache/trade_calendar.json"
            cal.parent.mkdir(parents=True)
            cal.write_text(json.dumps({
                "source": "calendar source",
                "trade_dates": ["2026-11-26", "2026-11-27", "2026-11-30", "2026-12-01"],
            }))
            symbols = ["sh600988", "sh600988"]
            missing = probe(root, CUTOFF.date(), symbols, fetcher=self.fail,
                            clock=lambda: CUTOFF - timedelta(seconds=1))
            self.assertEqual(missing["status"], "outside_collection_window")
            verified = probe(root, CUTOFF.date(), symbols, fetcher=lambda url: response("600988"),
                             clock=lambda: CUTOFF + timedelta(seconds=30))
            self.assertEqual(verified["status"], "complete")
            self.assertEqual(verified["requested"], ["sh600988"])
            self.assertEqual(verified["quotes"]["sh600988"]["close"], 11)
            self.assertEqual(verified["bar_end"], CUTOFF.isoformat())
            self.assertFalse((root / MANIFEST).exists())

    def test_uses_one_exact_bar_and_same_session_comparison(self):
        def fetcher(url):
            self.assertIn("push2his.eastmoney.com", url)
            return response("600988")

        bar, error = collect("sh600988", CUTOFF, datetime(2026, 11, 27).date(),
                             fetcher=fetcher, clock=lambda: CUTOFF)
        self.assertIsNone(error)
        self.assertEqual(bar["close"], 11)
        self.assertEqual(bar["volume"], 15_000)
        self.assertEqual(bar["volume_vs_previous_opening"], 1.5)
        self.assertEqual(bar["close_vs_previous_close_pct"], 10.0)

    def test_fallback_requires_the_exact_date_and_end_time(self):
        def fetcher(url):
            if "sina.cn" in url:
                return b'var _data=([{"day":"2026-11-30 09:45","open":"10","high":"11","low":"10","close":"11","volume":"24"}]);'
            return response("not-the-requested-security")

        bar, error = collect("sh600988", CUTOFF, datetime(2026, 11, 27).date(),
                             fetcher=fetcher, clock=lambda: CUTOFF)
        self.assertIsNone(error)
        self.assertEqual(bar["provider"], "sina")
        self.assertIsNone(bar["volume_vs_previous_opening"])
        bar, error = collect("sh600988", CUTOFF, datetime(2026, 11, 27).date(),
                             fetcher=fetcher, clock=lambda: CUTOFF - timedelta(seconds=1))
        self.assertIsNone(bar)
        self.assertEqual(error["sina"], "opening_observed_before_bar_end")

    def test_scheduled_collection_waits_for_close_then_retries_only_the_gap(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cal = root / "output/cache/trade_calendar.json"
            cal.parent.mkdir(parents=True)
            cal.write_text(json.dumps({
                "source": "calendar source",
                "trade_dates": ["2026-11-26", "2026-11-27", "2026-11-30", "2026-12-01"],
            }))
            now = CUTOFF.replace(hour=9, minute=0)
            pauses = []
            requests = []

            def pause(seconds):
                nonlocal now
                pauses.append(seconds)
                now += timedelta(seconds=seconds)

            def fetcher(url):
                self.assertGreater(now, CUTOFF)
                query = parse_qs(urlparse(url).query)
                code = (query.get("secid") or query["symbol"])[0][-6:]
                requests.append((code, len(pauses)))
                if code == "688700" and len(pauses) == 1:
                    raise TimeoutError
                return response(code)

            reference = run(root, scheduled=True, fetcher=fetcher, clock=lambda: now, pause=pause)
            self.assertEqual(pauses, [2705.0, 8])
            self.assertEqual([code for code, attempt in requests if attempt == 2], ["688700"])
            self.assertEqual(reference["state"], "complete")
            self.assertEqual(reference["collection_mode"], "live")
            self.assertEqual(reference["bar_end"], CUTOFF.isoformat())
            self.assertEqual(reference["published_at"], now.isoformat())

    def test_opening_targets_use_previous_trading_evening(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for day, code in (("27", "688676"), ("29", "600801")):
                archive = root / f"reports/archive/2026/11/{day}/evening.md"
                archive.parent.mkdir(parents=True)
                sections = "\n".join(f"## {n}. 标题\n\n观察 {code}。" for n in range(1, 8))
                archive.write_text(f"# 2026-11-{day} 晚报\n\n{sections}\n\n本报告不构成投资建议。")

            targets, source = opening_plan(root, CUTOFF, datetime(2026, 11, 27).date())

            self.assertIn("sh688676", targets)
            self.assertNotIn("sh600801", targets)
            self.assertTrue(source["file"].endswith("/27/evening.md"))

    def test_archives_exact_bytes_and_keeps_successes_on_retry(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cal = root / "output/cache/trade_calendar.json"
            cal.parent.mkdir(parents=True)
            cal.write_text(json.dumps({
                "source": "calendar source",
                "trade_dates": ["2026-11-26", "2026-11-27", "2026-11-30", "2026-12-01"],
            }))
            failed = {"688700"}

            def fetcher(url):
                q = parse_qs(urlparse(url).query)
                code = q["secid"][0][-6:] if "secid" in q else q["symbol"][0][-6:]
                if code in failed:
                    raise TimeoutError
                return response(code)

            a = run(root, fetcher=fetcher, clock=lambda: CUTOFF)
            self.assertEqual(a["state"], "partial")
            self.assertEqual(a["quote_count"], a["requested_count"] - 1)
            self.assertEqual(hashlib.sha256((root / a["selected_file"]).read_bytes()).hexdigest(), a["sha256"])
            failed.clear()
            b = run(root, fetcher=fetcher, clock=lambda: CUTOFF + timedelta(seconds=12))
            self.assertEqual(b["state"], "complete")
            self.assertEqual(json.loads((root / MANIFEST).read_bytes())["daily"]["2026-11-30"], b)
            self.assertEqual(run(root, fetcher=self.fail, clock=lambda: CUTOFF), b)

    def test_delayed_scheduled_replay_preserves_the_on_time_archive(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cal = root / "output/cache/trade_calendar.json"
            cal.parent.mkdir(parents=True)
            cal.write_text(json.dumps({
                "source": "calendar source",
                "trade_dates": ["2026-11-26", "2026-11-27", "2026-11-30", "2026-12-01"],
            }))
            missing = {"688700"}

            def fetcher(url):
                q = parse_qs(urlparse(url).query)
                code = (q.get("secid") or q["symbol"])[0][-6:]
                if code in missing:
                    raise TimeoutError
                return response(code)

            live = run(root, fetcher=fetcher, clock=lambda: CUTOFF + timedelta(seconds=10))
            missing.clear()
            replay = run(root, scheduled=True, fetcher=fetcher, clock=lambda: CUTOFF + timedelta(minutes=8))
            m = json.loads((root / MANIFEST).read_bytes())
            day = CUTOFF.date().isoformat()
            self.assertEqual(("live", "partial"), (live["collection_mode"], live["state"]))
            self.assertEqual(("replay", "complete"), (replay["collection_mode"], replay["state"]))
            self.assertEqual(live, m["daily"][day])
            self.assertEqual(replay, m["replays"][day])
            self.assertEqual(live, m["latest"])
            self.assertEqual(replay, run(root, fetcher=self.fail, clock=lambda: CUTOFF + timedelta(minutes=9)))
