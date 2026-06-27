import json
import os
from datetime import datetime, timezone

LOG_PATH = os.path.join(os.path.dirname(__file__), "audit_log.jsonl")


def _read_all() -> list:
    """Read every audit entry in file order (oldest first)."""
    if not os.path.exists(LOG_PATH):
        return []
    with open(LOG_PATH) as f:
        return [json.loads(line) for line in f if line.strip()]


def _write_all(entries: list) -> None:
    with open(LOG_PATH, "w") as f:
        for entry in entries:
            f.write(json.dumps(entry) + "\n")


def log_entry(entry: dict) -> dict:
    """Append a structured entry to the audit log (one JSON object per line)."""
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), **entry}
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def get_log(limit: int = 50) -> list:
    """Return the most recent audit log entries, newest first."""
    entries = _read_all()
    entries.reverse()
    return entries[:limit]


def update_status(content_id: str, status: str):
    """Update the classification entry's status in storage. Returns the updated entry or None."""
    entries = _read_all()
    updated = None
    for entry in entries:
        if entry.get("content_id") == content_id and "llm_score" in entry:
            entry["status"] = status
            updated = entry
    if updated is not None:
        _write_all(entries)
    return updated
