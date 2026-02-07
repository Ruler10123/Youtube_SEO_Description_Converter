import json
from pathlib import Path
from typing import List, Set

from config.settings import SKIP_FILE

FAILURES_FILE = SKIP_FILE.parent / "failures.json"
DEFAULT_MAX_ATTEMPTS = 3


def _read_failures() -> dict:
    """Read failure counts from JSON file."""
    if not FAILURES_FILE.exists():
        return {}
    try:
        with open(FAILURES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _write_failures(data: dict) -> None:
    """Write failure counts to JSON file."""
    with open(FAILURES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def mark_failed(filename: str, stage: str) -> int:
    """Increment failure count for a file/stage. Returns new count."""
    key = _make_key(filename, stage)
    failures = _read_failures()
    failures[key] = failures.get(key, 0) + 1
    _write_failures(failures)
    return failures[key]


def should_skip_failed(filename: str, stage: str, max_attempts: int = DEFAULT_MAX_ATTEMPTS) -> bool:
    """Return True if file has exceeded max retry attempts."""
    key = _make_key(filename, stage)
    failures = _read_failures()
    return failures.get(key, 0) >= max_attempts


def get_failure_count(filename: str, stage: str) -> int:
    """Get current failure count for a file/stage."""
    key = _make_key(filename, stage)
    return _read_failures().get(key, 0)


def clear_failure(filename: str, stage: str) -> None:
    """Clear failure count for a file/stage (on success)."""
    key = _make_key(filename, stage)
    failures = _read_failures()
    if key in failures:
        del failures[key]
        _write_failures(failures)


def _read_skip_file() -> Set[str]:
    """Read all entries from skip file."""
    if not SKIP_FILE.exists():
        return set()
    with open(SKIP_FILE, "r", encoding="utf-8", errors="ignore") as f:
        return set(line.strip() for line in f if line.strip())


def _make_key(filename: str, stage: str) -> str:
    """Create stage-prefixed key."""
    return f"{stage}:{filename}"


def is_skipped(filename: str, stage: str) -> bool:
    """Check if a file has been processed for a given stage."""
    entries = _read_skip_file()
    return _make_key(filename, stage) in entries


def mark_complete(filename: str, stage: str) -> None:
    """Mark a file as complete for a given stage."""
    key = _make_key(filename, stage)
    with open(SKIP_FILE, "a", encoding="utf-8") as f:
        f.write(f"{key}\n")


def get_pending(stage: str, source_files: List[str]) -> List[str]:
    """Get files not yet processed for a stage."""
    entries = _read_skip_file()
    return [f for f in source_files if _make_key(f, stage) not in entries]


def clear_all() -> None:
    """Clear the skip file."""
    if SKIP_FILE.exists():
        SKIP_FILE.unlink()
