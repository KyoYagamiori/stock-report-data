from collections import Counter
from http.client import IncompleteRead
from pathlib import Path
import unittest
from unittest.mock import call, patch

from research_system import relaunch_ledger as ledger

TARGET = "2026-12-23"
MISSING = ([], None, "history_unavailable")
STALE = ([], "no bar", "no_current_close")


class RelaunchFetchTests(unittest.TestCase):
    def test_retries_only_unavailable_symbols_and_preserves_order(self):
        attempts = Counter()
        symbols = ["600004", "600002", "600003", "600001"]

        def query(code, target, offline):
            self.assertEqual(target, TARGET)
            self.assertIsNone(offline)
            attempts[code] += 1
            if code == "600002":
                return STALE
            if code == "600003" or (code == "600001" and attempts[code] == 1):
                return MISSING
            return [code], code, None

        with patch.object(ledger, "fetch_bars", side_effect=query), patch.object(ledger, "sleep") as wait:
            rows = ledger.fetch_batch(symbols, TARGET)
        self.assertEqual(attempts, {"600004": 1, "600002": 1, "600003": 4, "600001": 2})
        self.assertEqual(wait.call_args_list, [call(5), call(15), call(30)])
        self.assertEqual(rows, [(["600004"], "600004", None), STALE, MISSING, (["600001"], "600001", None)])

    def test_deadline_stops_retries_without_dropping_a_gap(self):
        with patch.object(ledger, "monotonic", side_effect=[0, 1, 357]), \
             patch.object(ledger, "fetch_bars", return_value=MISSING) as fetch, \
             patch.object(ledger, "sleep") as wait:
            self.assertEqual(ledger.fetch_batch(["600007"], TARGET), [MISSING])
            wait.assert_not_called()
            fetch.assert_called_once_with("600007", TARGET, None)

    def test_offline_data_is_never_retried(self):
        with patch.object(ledger, "fetch_bars", return_value=MISSING) as fetch, \
             patch.object(ledger, "sleep") as wait:
            self.assertEqual(ledger.fetch_batch(["600007"], TARGET, Path("offline")), [MISSING])
            wait.assert_not_called()
            fetch.assert_called_once_with("600007", TARGET, Path("offline"))

    def test_interrupted_response_is_recoverable(self):
        with patch.object(ledger, "fetch_history", side_effect=IncompleteRead(b"partial")):
            self.assertEqual(ledger.fetch_bars("600007", TARGET), MISSING)
