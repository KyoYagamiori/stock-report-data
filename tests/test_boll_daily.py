"""Daily refresh must be complete for the latest session, not just exit zero."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from market_screen.daily import accepted_screen, ensure_daily, report_daily, resolve_cycle
from market_screen.daily_index import index_file, remember, merge_versions
from market_screen.technicals import PARAMETERS
from market_screen.history import write_json
from market_screen.runner import TZ


class DailyAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.now = datetime(2026, 10, 26, 18, tzinfo=TZ)
        write_json(self.root / "output/cache/trade_calendar.json", {
            "source": "verified_exchange_fixture",
            "trade_dates": ["2026-10-15", "2026-10-16", "2026-10-23", "2026-10-26", "2026-10-27", "2026-10-30", "2026-11-02"]})

    def publish(self, market_date="2026-10-26", run_id="test-close", bar_day=None, **changes):
        directory = self.root / "output/boll/archive" / market_date / run_id
        directory.mkdir(parents=True, exist_ok=True)
        candidate = directory / "candidates.json"
        write_json(candidate, {"market_date": market_date, "screen_complete": True, "candidates": []})
        universe = directory / "universe.json"
        write_json(universe, {"records": [{"code": "600000", "exchange": "SH", "name": "fixture", "board": "main"}]})
        shard = directory / "records/600000-600000.json"
        write_json(shard, {"market_date": market_date, "records": [{"code": "600000", "market_date": market_date,
                  "status": "screened", "indicators": {"bar_date": bar_day or market_date}}]})
        screen = {"market_date": market_date, "published_at": market_date + "T16:00:00+08:00",
                  "run_id": run_id, "technical_screen_complete": True, "universe_current": True,
                  "market_cutoff": market_date + "T15:00:00+08:00", "report_date": market_date, "phase": "close",
                  "candidate_sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(), "candidate_count": 0,
                  "universe_file": universe.relative_to(self.root).as_posix(), "parameters": PARAMETERS,
                  "universe_sha256": hashlib.sha256(universe.read_bytes()).hexdigest(),
                  "record_shards": [{"file": shard.relative_to(self.root).as_posix(), "count": 1,
                                     "sha256": hashlib.sha256(shard.read_bytes()).hexdigest()}],
                  "universe_count": 1, "status_counts": {"screened": 1},
                  "unresolved_count": 0, "all_codes_accounted_for": True,
                  "candidate_file": candidate.relative_to(self.root).as_posix(), **changes}
        path = directory / "screen.json"
        write_json(path, screen)
        pointer = {k: screen[k] for k in ("market_date", "published_at", "run_id", "report_date", "phase",
                   "candidate_file", "universe_current", "technical_screen_complete", "unresolved_count",
                   "universe_count", "status_counts")}
        pointer.update(selected_file=path.relative_to(self.root).as_posix(),
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        self.pointer = pointer
        write_json(self.root / "output/boll/latest/manifest.json", {"latest_screen": pointer, "latest_complete_screen": pointer})
        return screen

    def test_current_complete_hashed_archive_is_accepted_and_not_rerun(self):
        self.publish()
        collector = Mock()
        result = ensure_daily(self.root, moment=self.now, collector=collector)
        collector.assert_not_called()
        self.assertTrue(result["accepted"])
        self.assertEqual("already_current", result["status"])
        self.assertEqual("2026-10-26", result["market_date"])
        self.assertTrue(result["sha256_verified"])

    def test_old_complete_is_never_accepted_for_new_session(self):
        self.publish("2026-10-15")
        self.assertFalse(accepted_screen(self.root, "2026-10-26", self.now)["accepted"])

    def test_invalid_coverage_membership_and_future_time_fail_closed(self):
        for changes in ({"unresolved_count": 1}, {"universe_current": False},
                        {"technical_screen_complete": False}, {"universe_count": 5224},
                        {"all_codes_accounted_for": False},
                        {"published_at": "2026-10-27T16:00:00+08:00"}):
            with self.subTest(changes=changes):
                self.publish(**changes)
                self.assertFalse(accepted_screen(self.root, "2026-10-26", self.now)["accepted"])

    def test_tampered_archive_and_candidate_wrong_date_are_rejected(self):
        screen = self.publish()
        candidate = self.root / screen["candidate_file"]
        write_json(candidate, {"market_date": "2026-10-15", "screen_complete": True})
        self.assertFalse(accepted_screen(self.root, "2026-10-26", self.now)["accepted"])
        self.publish()
        archive = candidate.parent / "screen.json"
        archive.write_bytes(archive.read_bytes() + b" ")
        self.assertIn("screen_sha256_mismatch", accepted_screen(self.root, "2026-10-26", self.now)["reasons"])

    def test_first_failure_retries_and_only_current_complete_passes(self):
        calls = []
        def collector(root, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raise OSError("transient exchange reset")
            return self.publish()
        result = ensure_daily(self.root, moment=self.now, collector=collector)
        self.assertTrue(result["accepted"])
        self.assertEqual(2, len(result["attempts"]))
        self.assertIn("transient exchange reset", result["attempts"][0]["error"])
        self.assertEqual("updated", result["status"])

    def test_repeated_partial_run_has_visible_failure_and_keeps_old_date(self):
        self.publish("2026-10-15")
        collector = Mock(return_value={"technical_screen_complete": False, "unresolved_count": 5})
        result = ensure_daily(self.root, moment=self.now, collector=collector)
        self.assertEqual(2, collector.call_count)
        self.assertFalse(result["accepted"])
        self.assertEqual("incomplete", result["status"])
        audit = json.loads((self.root / "output/boll/latest/daily_update.json").read_text())
        self.assertEqual("2026-10-26", audit["expected_market_date"])
        self.assertFalse(audit["accepted"])

    def test_nontrading_day_checks_friday_without_inventing_new_prices(self):
        self.publish("2026-10-30")
        collector = Mock()
        result = ensure_daily(self.root, moment=datetime(2026, 10, 31, 16, tzinfo=TZ), collector=collector)
        collector.assert_not_called()
        self.assertTrue(result["accepted"])
        self.assertFalse(result["is_trading_day"])
        self.assertEqual("2026-10-30", result["market_date"])
        self.assertEqual("2026-10-31", result["report_date"])

    def test_intraday_daily_close_refresh_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "completed_session"):
            ensure_daily(self.root, moment=datetime(2026, 10, 26, 14, 59, tzinfo=TZ))

    def test_close_delayed_past_midnight_recovers_only_the_completed_session(self):
        late = datetime(2026, 10, 27, 1, 13, tzinfo=TZ)
        self.assertEqual("catch_up", resolve_cycle(self.root, late, "schedule", "45 7 * * *"))
        collector = Mock(side_effect=lambda root, **kw: self.publish(
            kw["market_date"], "late", phase=kw["phase"], report_date="2026-10-27", published_at=late.isoformat()))
        result = ensure_daily(self.root, moment=late, catch_up=True, collector=collector)
        self.assertEqual("2026-10-26", result["market_date"])
        self.assertTrue(result["accepted"])
        self.assertTrue(collector.call_args.kwargs["prefer_session_universe"])
        self.assertEqual("early", collector.call_args.kwargs["phase"])
        ensure_daily(self.root, moment=late, catch_up=True, collector=collector)
        collector.assert_called_once()
        self.assertFalse(report_daily(self.root, "2026-10-26", "evening", late)["accepted"])
        self.assertTrue(report_daily(self.root, "2026-10-27", "early", late.replace(hour=10))["accepted"])

    def test_reader_obeys_each_cutoff_after_pointers_move_to_a_later_day(self):
        self.publish("2026-10-23", "old-close")
        remember(self.root, self.pointer)
        self.publish("2026-10-23", "later-early", phase="early", report_date="2026-10-26",
                     published_at="2026-10-26T09:46:00+08:00")
        remember(self.root, self.pointer)
        self.publish("2026-10-26", "todays-close")
        remember(self.root, self.pointer)
        self.publish("2026-10-26", "too-late", published_at="2026-10-26T23:26:00+08:00")
        remember(self.root, self.pointer)
        self.publish("2026-10-27", "tomorrow")
        for edition, expected in (("early", "old-close"), ("noon", "later-early"), ("evening", "todays-close")):
            result = report_daily(self.root, "2026-10-26", edition, self.now.replace(day=27))
            self.assertEqual(expected, result["run_id"])
        self.assertFalse((self.root / "output/boll/latest/daily_update.json").exists())

    def test_overlay_cannot_become_a_daily_or_hide_the_dedicated_pointer(self):
        self.publish(phase="noon", run_id="overlay")
        self.assertFalse(accepted_screen(self.root, "2026-10-26", self.now)["accepted"])
        overlay = self.pointer
        self.publish()
        write_json(self.root / "output/boll/latest/manifest.json", {"latest_screen": overlay,
                   "latest_complete_screen": overlay, "latest_completed_daily_screen": self.pointer})
        self.assertEqual("test-close", accepted_screen(self.root, "2026-10-26", self.now)["run_id"])

    def test_correct_header_with_old_bar_wrong_cutoff_or_modified_same_date_candidates_fails(self):
        self.publish(bar_day="2026-10-23")
        self.assertIn("completed_store_wrong_bar_date", accepted_screen(self.root, "2026-10-26", self.now)["reasons"])
        self.publish(market_cutoff="2026-10-26T11:30:00+08:00")
        self.assertFalse(accepted_screen(self.root, "2026-10-26", self.now)["accepted"])
        screen = self.publish()
        path = self.root / screen["candidate_file"]
        path.write_bytes(path.read_bytes() + b" ")
        self.assertIn("candidate_sha256_mismatch", accepted_screen(self.root, "2026-10-26", self.now)["reasons"])

    def test_late_early_job_rolls_to_close_and_fallback_is_bounded(self):
        self.assertEqual("close", resolve_cycle(self.root, self.now, "schedule", "20 0 * * 1-5"))
        self.assertEqual("validate_only", resolve_cycle(self.root, self.now.replace(hour=15, minute=9), "workflow_run"))
        self.assertEqual("close", resolve_cycle(self.root, self.now.replace(hour=15, minute=10), "workflow_run"))
        self.assertEqual("validate_only", resolve_cycle(self.root, self.now.replace(hour=21), "workflow_run"))
        self.assertEqual("validate_only", resolve_cycle(self.root, self.now.replace(hour=12, minute=20), "push"))
        self.publish()
        ensure_daily(self.root, moment=self.now)
        self.assertEqual("validate_only", resolve_cycle(self.root, self.now.replace(hour=19), "workflow_run"))
        self.assertEqual("close", resolve_cycle(self.root, self.now.replace(hour=19), "schedule", "17 10 * * *"))

    def test_invalid_newer_version_does_not_hide_an_earlier_valid_one(self):
        self.publish(run_id="verified")
        remember(self.root, self.pointer)
        self.publish(run_id="bad", published_at="2026-10-26T17:00:00+08:00", bar_day="2026-10-23")
        remember(self.root, self.pointer)
        self.assertEqual("verified", accepted_screen(self.root, "2026-10-26", self.now)["run_id"])
        versions = json.loads(index_file(self.root, "2026-10-26").read_bytes())["versions"]
        self.assertEqual(versions, merge_versions("2026-10-26", *versions, *reversed(versions))["versions"])
        with self.assertRaisesRegex(ValueError, "conflicting_daily"):
            merge_versions("2026-10-26", *versions, {**versions[0], "sha256": "e" * 64})

    def test_weekend_and_invalid_calendar(self):
        self.publish("2026-10-30")
        now = self.now.replace(day=31, hour=22)
        self.assertTrue(report_daily(self.root, "2026-10-31", "evening", now)["accepted"])
        self.assertFalse(report_daily(self.root, "2026-10-31", "early", now)["accepted"])
        for source in ("", "  ", "FALLBACK"):
            write_json(self.root / "output/cache/trade_calendar.json", {"source": source,
                       "trade_dates": ["2026-10-29", "2026-10-30", "2026-11-02"]})
            with self.assertRaisesRegex(ValueError, "verified_trade_calendar_missing"):
                report_daily(self.root, "2026-10-31", "evening", now)


if __name__ == "__main__":
    unittest.main()
