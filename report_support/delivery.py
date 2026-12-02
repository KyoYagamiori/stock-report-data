"""Classify an automation result by exact cycle, never by archive existence.

This is a decision helper for the existing verification task. There is no
GitHub-to-ChatGPT send API here, and no inferred delivery acknowledgement.
"""
from __future__ import annotations

from datetime import datetime, time
from math import ceil
from time import sleep
from zoneinfo import ZoneInfo

from .index import CYCLES, validate_body

TZ = ZoneInfo("Asia/Shanghai")
OPENING_SCHEDULE_START = "2026-11-28"
TIMES = {"early": "09:50:00", "noon": "12:40:00", "evening": "21:00:00"}
LEGACY_TIMES = dict(TIMES, early="09:00:00")
MIDDAY_AND_EVENING_SLOTS = {
    time(11, 30): ("collect_noon", "noon"),
    time(13, 10): ("verify_delivery", "noon"),
    time(21, 30): ("verify_delivery", "evening"),
}
VERIFIER_TIMES = {time(10, 10): ("verify_delivery", "early"), **MIDDAY_AND_EVENING_SLOTS}
LEGACY_VERIFIER_TIMES = {time(9, 30): ("verify_delivery", "early"), **MIDDAY_AND_EVENING_SLOTS}


def assess_verifier_run(scheduled_for, *, moment):
    """Keep an early wake-up pending instead of consuming the scheduled scan.

    The caller waits in chunks of at most 60 seconds, then calls this again
    with the real clock. This helper neither collects data nor claims delivery.
    """
    try:
        due = datetime.fromisoformat(scheduled_for.replace("Z", "+00:00"))
        if due.tzinfo is None or moment.tzinfo is None:
            raise ValueError("timezone_required")
        due, now = due.astimezone(TZ), moment.astimezone(TZ)
        slots = LEGACY_VERIFIER_TIMES if due.date().isoformat() < OPENING_SCHEDULE_START else VERIFIER_TIMES
        role, cycle = slots[due.time()]
    except (AttributeError, KeyError, TypeError, ValueError):
        return {"action": "invalid_schedule_metadata", "reason": "unknown_or_naive_scheduled_for"}
    base = {"report_date": due.date().isoformat(), "role": role, "cycle": cycle,
            "scheduled_for": due.isoformat(), "observed_at": now.isoformat()}
    if now < due:
        seconds = ceil((due - now).total_seconds())
        return {**base, "action": "wait_until_scheduled" if seconds <= 300 else "early_schedule_anomaly",
                "wait_seconds": seconds, "reason": "scheduled_branch_not_due"}
    if now.date() != due.date():
        return {**base, "action": "do_not_backfill", "reason": "past_scheduled_date"}
    if role == "collect_noon" and now.time() >= time(12, 20):
        return {**base, "action": "inspect_existing_data_only", "reason": "noon_collection_window_closed"}
    return {**base, "action": "execute_scheduled_branch"}


def wait_for_verifier_run(scheduled_for, *, clock=lambda: datetime.now(TZ), pause=sleep):
    """Wait on the same scheduled run with a bounded, renewable clock check."""
    remaining = 300
    while True:
        decision = assess_verifier_run(scheduled_for, moment=clock())
        if decision["action"] != "wait_until_scheduled":
            return decision
        if not remaining:
            return {**decision, "action": "early_wait_budget_exhausted"}
        seconds = min(decision["wait_seconds"], 60, remaining)
        pause(seconds)
        remaining -= seconds


def assess_delivery(task, report_date, cycle, *, moment):
    slots = LEGACY_TIMES if report_date < OPENING_SCHEDULE_START else TIMES
    due = datetime.fromisoformat(report_date + "T" + slots[cycle] + "+08:00")
    if moment.astimezone(TZ) < due:
        return {"action": "not_due", "reason": "future_cycle"}
    if moment.astimezone(TZ).date().isoformat() != report_date:
        return {"action": "do_not_backfill", "reason": "past_report_date"}
    details = task.get("run_details") or {}
    last = details.get("last_run") or {}
    result = details.get("latest_result") or {}

    def same_cycle(record):
        try:
            stamp = datetime.fromisoformat(record["scheduled_for"].replace("Z", "+00:00"))
            return stamp.tzinfo is not None and stamp == due
        except (KeyError, AttributeError, TypeError, ValueError):
            return False

    def chat_identity(record):
        ref = record.get("chat_ref") or {}
        if isinstance(ref, dict) and ref.get("type") in ("chatgpt", "codex"):
            chat_id = ref.get("id")
            if isinstance(chat_id, str) and chat_id.strip():
                return ref["type"], chat_id
        return None

    current_run = same_cycle(last)
    if current_run and last.get("recorded_status") == "in_progress":
        return {"action": "wait_for_active_run", "reason": "prevent_concurrent_duplicate",
                "run_id": last.get("id")}
    result_chat = chat_identity(result)
    last_chat = chat_identity(last)
    same_run = current_run and last.get("id") == result.get("run_id")
    if (same_run and result_chat and (last.get("recorded_status") in {"failed", "no_update"}
                                    or (last_chat and last_chat != result_chat))):
        return {"action": "recover_same_cycle", "reason": "conflicting_run_or_chat_evidence",
                "run_id": last.get("id")}
    if same_cycle(result) and result.get("run_id") and not result.get("is_failure_message") and result_chat:
        stamp = result.get("completed_at") or result.get("created_at")
        if stamp is not None:
            try:
                published = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                if published.tzinfo is None or not due <= published <= moment:
                    raise ValueError("report_publication_time_invalid")
            except (AttributeError, TypeError, ValueError):
                return {"action": "recover_same_cycle", "reason": "report_publication_time_invalid",
                        "run_id": result["run_id"]}
        text = result.get("content_text", "")
        if result.get("content_truncated"):
            if (isinstance(text, str) and text.lstrip().split("\n", 1)[0].strip() == f"# {report_date} {CYCLES[cycle]}"
                    and same_run and last.get("recorded_status") == "completed"
                    and last_chat == result_chat and not result.get("requires_user_action")):
                return {"action": "recorded_result_present", "reason": "tool_excerpt_truncated",
                        "run_id": result.get("run_id"), "device_delivery": "unknown"}
        else:
            try:
                validate_body(text, report_date, cycle, require_disclaimer=False)
                return {"action": "recorded_result_present", "reason": "complete_matching_chat_result",
                        "run_id": result.get("run_id"), "device_delivery": "unknown"}
            except (ValueError, TypeError):
                pass
    return {"action": "recover_same_cycle", "reason": last.get("recorded_status", "missing_matching_result")
            if current_run else "missing_matching_run", "run_id": last.get("id")}


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Wait for a scheduled verification slot and print the due branch.")
    parser.add_argument("scheduled_for", help="Current run's timezone-aware scheduled_for value.")
    args = parser.parse_args()
    print(json.dumps(wait_for_verifier_run(args.scheduled_for), ensure_ascii=False), flush=True)
