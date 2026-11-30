from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlparse

from market_screen.opening import MANIFEST, collect, run


CUTOFF = datetime.fromisoformat("2026-11-30T09:45:00+08:00")


def response(symbol):
    return json.dumps({"data": {"code": symbol, "klines": [
        "2026-11-27 09:45,9.8,10,10.1,9.7,100,99000",
        "2026-11-27 15:00,9.8,10,10.1,9.7,100,99000",
        "2026-11-30 09:45,10,11,11.1,9.8,150,152000",
        "2026-11-30 10:00,90,91,91,90,190,1700000",
    ]}}).encode()


class OpeningQuotesTest(unittest.TestCase):
    def test_uses_one_exact_bar_and_same_session_comparison(self):
        bar, error = collect("sh600988", CUTOFF, datetime(2026, 11, 27).date(),
                             fetcher=lambda _: response("600988"), clock=lambda: CUTOFF)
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
