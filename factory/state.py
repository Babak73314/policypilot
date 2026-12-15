"""Local state of the factory: the stop file, the active-run marker and scratch files.

Nothing here is committed. `factory/.work/` is ignored by git and holds what one run
needs while it is in progress: the marker that says a run is active, the diff handed to
the verifier, and the records the subagent hooks write.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STOP_FILE = ROOT / "factory" / "STOP"
WORK = ROOT / "factory" / ".work"
ACTIVE = WORK / "active.json"

ROLES = {
    "spec-writer": "spec",
    "builder": "build",
    "verifier": "verify",
    "approver": "approve",
}


def now() -> str:
    """The current time, UTC, to the second, from the system clock."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def stopped() -> bool:
    """Whether the stop file exists. While it does, the factory neither starts nor continues."""
    return STOP_FILE.exists() or STOP_FILE.is_symlink()


def role_of(agent_type: object) -> str | None:
    """The factory role of an agent name, or None for the main conversation.

    A plugin prefixes its agents (`factory:builder`), so only the last part counts. An
    agent that is not one of the four roles is reported under its own name.
    """
    if not isinstance(agent_type, str) or not agent_type:
        return None
    return agent_type.rsplit(":", 1)[-1]


def active_run() -> dict[str, object] | None:
    """The marker of the run in progress, or None. An unreadable marker counts as a run."""
    if not ACTIVE.exists():
        return None
    try:
        data = json.loads(ACTIVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"run": None}
    return data if isinstance(data, dict) else {"run": None}


def write_active(marker: dict[str, object]) -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    ACTIVE.write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")


def clear_active() -> None:
    ACTIVE.unlink(missing_ok=True)


def run_work(run: str) -> Path:
    """The scratch folder of one run."""
    return WORK / run
