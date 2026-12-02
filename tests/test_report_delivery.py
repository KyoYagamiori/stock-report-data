from datetime import datetime, timedelta
import unittest

from report_support.delivery import assess_delivery, assess_verifier_run, wait_for_verifier_run
from tests.test_report_index import report


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.fromisoformat("2026-11-02T13:10:00+08:00")
        self.last = {"id": "noon-run", "recorded_status": "no_update", "scheduled_for": "2026-11-02T04:40:00Z"}
        self.old_result = {"run_id": "early-run", "scheduled_for": "2026-11-02T01:00:00Z",
                           "content_text": report(label="早报"), "chat_ref": {"id": "main", "type": "chatgpt"}}

    def check(self, last=None, result=None, **kwargs):
        return assess_delivery({"run_details": {"last_run": last or self.last, "latest_result": result or self.old_result}},
                               "2026-11-02", "noon", moment=kwargs.get("moment", self.now))

    def test_november2_no_update_does_not_mistake_early_report_for_noon(self):
        self.assertEqual("recover_same_cycle", self.check()["action"])

    def test_matching_complete_chat_result_is_not_resent(self):
        result = {**self.old_result, "run_id": "noon-run", "scheduled_for": self.last["scheduled_for"], "content_text": report()}
        out = self.check(last={**self.last, "recorded_status": "completed"}, result=result)
        self.assertEqual("recorded_result_present", out["action"])
        self.assertEqual("unknown", out["device_delivery"])

    def test_in_progress_does_not_start_concurrent_duplicate(self):
        self.assertEqual("wait_for_active_run", self.check(last={**self.last, "recorded_status": "in_progress"})["action"])

    def test_summary_failure_or_missing_chat_result_requires_recovery(self):
        for changes in ({"content_text": "Archive uploaded."}, {"is_failure_message": True}, {"chat_ref": None}):
            result = {**self.old_result, "scheduled_for": self.last["scheduled_for"], "content_text": report(), **changes}
            self.assertEqual("recover_same_cycle", self.check(result=result)["action"])

    def test_tool_truncation_is_not_treated_as_delivery_failure(self):
        last = {**self.last, "recorded_status": "completed", "chat_ref": self.old_result["chat_ref"]}
        result = {**self.old_result, "run_id": last["id"], "scheduled_for": last["scheduled_for"],
                  "content_text": report()[:120], "content_truncated": True}
        self.assertEqual("recorded_result_present", self.check(last=last, result=result)["action"])
        self.assertEqual("recover_same_cycle", self.check(last=last, result={**result, "run_id": "other-run"})["action"])
        self.assertEqual("recover_same_cycle", self.check(result=result)["action"])

    def test_truncated_tool_result_cannot_borrow_another_runs_chat(self):
        last = {**self.last, "recorded_status": "completed", "chat_ref": self.old_result["chat_ref"]}
        result = {**self.old_result, "run_id": last["id"], "scheduled_for": last["scheduled_for"],
                  "content_text": report(), "content_truncated": True}
        for changes in ({"chat_ref": None}, {"chat_ref": {"id": "other", "type": "chatgpt"}}):
            self.assertEqual("recover_same_cycle", self.check(last={**last, **changes}, result=result)["action"])

    def test_complete_chat_body_with_no_archive_disclaimer_is_not_resent(self):
        text = report().replace("本报告不构成投资建议。", "")
        result = {**self.old_result, "run_id": self.last["id"], "scheduled_for": self.last["scheduled_for"],
                  "content_text": text}
        last = {**self.last, "recorded_status": "completed", "chat_ref": result["chat_ref"]}
        self.assertEqual("recorded_result_present", self.check(last=last, result=result)["action"])

    def test_result_published_before_the_due_time_cannot_satisfy_the_slot(self):
        result = {**self.old_result, "run_id": self.last["id"], "scheduled_for": self.last["scheduled_for"],
                  "content_text": report(), "completed_at": "2026-11-02T04:38:39Z"}
        last = {**self.last, "recorded_status": "completed", "chat_ref": result["chat_ref"]}
        self.assertEqual("report_publication_time_invalid", self.check(last=last, result=result)["reason"])
        result["completed_at"] = "2026-11-02T04:40:05Z"
        self.assertEqual("recorded_result_present", self.check(last=last, result=result)["action"])

    def test_truncated_wrong_cycle_title_cannot_count_as_noon_delivery(self):
        result = {**self.old_result, "scheduled_for": self.last["scheduled_for"], "content_truncated": True}
        self.assertEqual("recover_same_cycle", self.check(result=result)["action"])

    def test_future_and_prior_day_are_not_backfilled(self):
        self.assertEqual("not_due", self.check(moment=self.now.replace(hour=12))["action"])
        self.assertEqual("do_not_backfill", self.check(moment=self.now.replace(day=3))["action"])


class VerifierScheduleTests(unittest.TestCase):
    def check(self, stamp, now):
        return assess_verifier_run(stamp, moment=datetime.fromisoformat(now))

    def test_actual_november3_early_wakeup_waits_for_the_same_scan(self):
        due = "2026-11-03T03:30:00Z"
        early = self.check(due, "2026-11-03T03:26:11.702919+00:00")
        self.assertEqual("wait_until_scheduled", early["action"])
        self.assertEqual(229, early["wait_seconds"])
        self.assertEqual("collect_noon", early["role"])
        ready = self.check(due, "2026-11-03T11:30:00+08:00")
        self.assertEqual("execute_scheduled_branch", ready["action"])
        self.assertEqual(early["scheduled_for"], ready["scheduled_for"])

    def test_december1_verifier_survives_early_wakeup(self):
        observed = datetime.fromisoformat("2026-12-01T05:07:54.103403+00:00")
        sleeps = []

        def pause(seconds):
            nonlocal observed
            sleeps.append(seconds)
            observed += timedelta(seconds=seconds)

        result = wait_for_verifier_run("2026-12-01T05:10:00Z", clock=lambda: observed, pause=pause)
        self.assertEqual([60, 60, 6], sleeps)
        self.assertEqual(("execute_scheduled_branch", "verify_delivery", "noon"),
                         (result["action"], result["role"], result["cycle"]))

    def test_delayed_scan_does_not_become_a_delivery_check(self):
        due = "2026-11-03T03:30:00Z"
        self.assertEqual("collect_noon", self.check(due, "2026-11-03T12:12:00+08:00")["role"])
        late = self.check(due, "2026-11-03T12:20:00+08:00")
        self.assertEqual("inspect_existing_data_only", late["action"])
        self.assertEqual("noon_collection_window_closed", late["reason"])

    def test_all_delivery_slots_keep_their_planned_cycle(self):
        for slot, cycle in (("09:30", "early"), ("13:10", "noon"), ("21:30", "evening")):
            out = self.check(f"2026-11-03T{slot}:00+08:00", f"2026-11-03T{slot}:30+08:00")
            self.assertEqual(("execute_scheduled_branch", "verify_delivery", cycle),
                             (out["action"], out["role"], out["cycle"]))

    def test_missing_or_unrecognized_metadata_never_guesses_a_role(self):
        for stamp in (None, "invalid", "2026-11-03T11:30:00", "2026-11-03T12:40:00+08:00"):
            out = self.check(stamp, "2026-11-03T11:30:00+08:00")
            self.assertEqual("invalid_schedule_metadata", out["action"])
        out = self.check("2026-11-03T11:30:00+08:00", "2026-11-03T11:30:00")
        self.assertEqual("invalid_schedule_metadata", out["action"])

    def test_very_early_and_prior_day_runs_do_not_consume_a_new_scan(self):
        due = "2026-11-03T11:30:00+08:00"
        early = self.check(due, "2026-11-03T10:50:00+08:00")
        self.assertEqual("early_schedule_anomaly", early["action"])
        self.assertEqual("do_not_backfill", self.check(due, "2026-11-04T11:40:00+08:00")["action"])
