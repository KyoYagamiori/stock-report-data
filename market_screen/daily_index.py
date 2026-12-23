"""Small per-session references to immutable completed screens."""
from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path

from .history import write_json

INDEX = Path("output/boll/latest/daily/by_date")
DAILY_PHASES = ("close", "early")


def read_object(path):
    try:
        obj = json.loads(path.read_bytes())
        return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError):
        return {}


def index_file(root, target):
    return Path(root) / INDEX / (date.fromisoformat(target).isoformat() + ".json")


def eligible(pointer, target, asof=None):
    if not isinstance(pointer, dict) or not isinstance(target, str) or pointer.get("market_date") != target:
        return False
    if (pointer.get("phase") not in DAILY_PHASES or pointer.get("technical_screen_complete") is not True
            or pointer.get("universe_current") is not True or pointer.get("unresolved_count") != 0):
        return False
    try:
        run_id = pointer["run_id"]
        stamp = datetime.fromisoformat(pointer["published_at"])
        cutoff = datetime.fromisoformat(target + "T15:00:00+08:00")
        return (isinstance(run_id, str) and run_id not in ("", ".", "..") and "/" not in run_id
                and pointer["selected_file"] == f"output/boll/archive/{target}/{run_id}/screen.json"
                and isinstance(pointer.get("sha256"), str) and len(pointer["sha256"]) == 64
                and cutoff <= stamp and (asof is None or stamp <= asof))
    except (KeyError, ValueError, TypeError):
        return False


def merge_versions(target, *versions):
    """Union concurrent writes. One run ID must always identify the same bytes."""
    by_run = {}
    for pointer in versions:
        if not eligible(pointer, target):
            continue
        prior = by_run.get(pointer["run_id"])
        if prior and prior["sha256"] != pointer["sha256"]:
            raise ValueError("conflicting_daily_version_digest")
        by_run[pointer["run_id"]] = pointer
    ordered = sorted(by_run.values(), key=lambda p: (datetime.fromisoformat(p["published_at"]), p["run_id"]),
                     reverse=True)
    return {"schema_version": "1.0", "market_date": target, "versions": ordered}


def remember(root, pointer):
    if not isinstance(pointer, dict) or not eligible(pointer, pointer.get("market_date")):
        return
    target = pointer["market_date"]
    path = index_file(root, target)
    old = json.loads(path.read_bytes()) if path.exists() else {"market_date": target, "versions": []}
    if old["market_date"] != target:
        raise ValueError("daily_index_date_mismatch")
    merged = merge_versions(target, *old["versions"], pointer)
    if merged != old:
        write_json(path, merged)


def daily_pointers(root, target, asof, manifest=None):
    """Noon and live publications must never hide or substitute for a daily."""
    if not target:
        return []
    index = read_object(index_file(root, target))
    refs = index.get("versions", []) if index.get("market_date") == target else []
    if manifest is None:
        manifest = read_object(Path(root) / "output/boll/latest/manifest.json")
    candidates = [manifest.get(key) for key in ("latest_completed_daily_screen", "latest_complete_screen",
                                                "latest_screen")]
    if isinstance(refs, list):
        candidates.extend(refs)
    audit = read_object(Path(root) / "output/boll/latest/daily_update.json")
    if audit.get("accepted") is True and audit.get("expected_market_date") == target:
        candidates.append(audit.get("daily_pointer"))
    valid = [p for p in candidates if eligible(p, target, asof)]
    return merge_versions(target, *valid)["versions"]
