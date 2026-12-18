"""Local state of the factory: the stop file, the active-run marker and scratch files.

Nothing here is committed. `factory/.work/` is ignored by git and holds what one run
needs while it is in progress: the marker that says a run is active, the diff handed to
the verifier, and the records the subagent hooks write.
"""

from __future__ import annotations

import contextlib
import errno
import fcntl
import json
import os
import secrets
import stat
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import IO

ROOT = Path(__file__).resolve().parents[1]
STOP_FILE = ROOT / "factory" / "STOP"
WORK = ROOT / "factory" / ".work"
ACTIVE = WORK / "active.json"
LOCK = WORK / "record.lock"

ROLES = {
    "spec-writer": "spec",
    "builder": "build",
    "verifier": "verify",
    "approver": "approve",
}
# stage -> the agent that carries it out
STAGES = {stage: agent for agent, stage in ROLES.items()}

# The orchestrator starts each agent with exactly one of these. A fixed prompt carries no
# account of what another agent said or did; the guard refuses any other wording.
PROMPTS = {
    "spec": (
        "Write the spec for factory run {run}.\n"
        "Intent: {records}{run}/intent.md\n"
        "Template: factory/templates/spec.md\n"
        "Write: {records}{run}/spec.md"
    ),
    "build": "Build factory run {run}, round {round}.\nSpec: {records}{run}/spec.md",
    "verify": (
        "Verify factory run {run}.\n"
        "Spec: {records}{run}/spec.md\n"
        "Diff: factory/.work/{run}/round-{round}.diff"
    ),
    "approve": (
        "Decide factory run {run}.\n"
        "Inputs: factory/.work/{run}/decision-input.md\n"
        "Spec: {records}{run}/spec.md\n"
        "Verification: {records}{run}/verify.md"
    ),
}
BUILD_AGAIN = (
    "\nFindings to address: {records}{run}/verify.md (round {previous}), "
    "factory/.work/{run}/round-{previous}-gates.txt and "
    "factory/.work/{run}/round-{previous}-return.md"
)
SPEC_AGAIN = "\nThe record tool refused the first spec: factory/.work/{run}/spec-refused.txt"


def prompt(stage: str, run: str, round_number: object, records: str, *, again: bool = False) -> str:
    """The one prompt a stage's agent is started with. `again` marks a second attempt
    at the spec, after the record tool refused the first."""
    fields = {"run": run, "round": round_number, "records": records}
    text = PROMPTS[stage].format(**fields)
    if stage == "build" and isinstance(round_number, int) and round_number > 1:
        text += BUILD_AGAIN.format(previous=round_number - 1, **fields)
    if stage == "spec" and again:
        text += SPEC_AGAIN.format(**fields)
    return text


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
    except (OSError, ValueError, RecursionError):
        return {"run": None}
    return data if isinstance(data, dict) else {"run": None}


def write_atomically(path: Path, text: str) -> None:
    """Write a file so that a reader sees the old text or the new, never half of it.

    The text goes into a new file of its own, created here and never through a link,
    which then takes the place of `path`: a link or a hard link that stood at `path`
    is replaced, not written through. What is read back is therefore what was written.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.{secrets.token_hex(8)}.partial")
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(partial, path)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def write_active(marker: dict[str, object]) -> None:
    write_atomically(ACTIVE, json.dumps(marker, indent=2) + "\n")


def clear_active() -> None:
    ACTIVE.unlink(missing_ok=True)


def run_work(run: str) -> Path:
    """The scratch folder of one run."""
    return WORK / run


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Hold an exclusive lock on `path`, a lock file created here if it is missing and
    never opened through a link."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o644)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def agents_lock(run: str) -> contextlib.AbstractContextManager[None]:
    """The lock of one run's hook records. The stage hook changes a record only while it
    holds this lock, and the record tool reads the records while it holds it, so an
    update is never lost to another hook writing at the same time and the tool never
    reads a record half way through a change."""
    return _locked(run_work(run) / "agents.lock")


POLL_REQUESTED = WORK / "poll-requested.json"
POLL_LOCK = WORK / "poll.lock"


def poll_lock() -> contextlib.AbstractContextManager[None]:
    """The lock that orders a request for a new poll and the recording of a decision. A
    request is noted only while it is held, and `record-decision` holds it from its look
    at the latest request until the decision is saved: a request noted before the look
    stops the decision, and one noted after it comes after the decision."""
    return _locked(POLL_LOCK)


def request_poll(poll: str, fallbacks: int | None = None) -> None:
    """Note a new poll of the checks, before the policy, the stop file or the marker of
    the active run is read: whatever stops the command after this, no earlier poll
    stands in for this one. The note names the run the marker names, or none when the
    marker cannot be read.

    The earlier note is removed first and the new one written as a whole. Where the
    folder cannot be changed, the earlier note is written over where it stands (only if
    it is an ordinary file with one name; never through a link), so that it no longer
    names an earlier poll. If neither works, this raises, and the caller records the
    request in the run's record instead. Leftovers of an interrupted note are removed
    afterwards; while one remains, no poll counts.

    `fallbacks` is how many requests the run's record says could not note themselves,
    counted before this note is written: a poll counts only while the record still
    holds that many (`records.poll_problem`)."""
    active = active_run()
    run = active.get("run") if active else None
    text = (
        json.dumps(
            {"poll": poll, "run": run if isinstance(run, str) else None, "fallbacks": fallbacks}
        )
        + "\n"
    )
    with poll_lock():
        try:
            POLL_REQUESTED.unlink(missing_ok=True)
        except OSError:
            _write_over(POLL_REQUESTED, text)
        else:
            write_atomically(POLL_REQUESTED, text)
        for partial in WORK.glob(f".{POLL_REQUESTED.name}.*.partial"):
            with contextlib.suppress(OSError):
                partial.unlink()


def _write_over(path: Path, text: str) -> None:
    """Write `text` over an ordinary file with a single name, in place."""
    descriptor = os.open(path, os.O_WRONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise OSError(errno.EPERM, f"{path.name} is not an ordinary file of its own")
        os.ftruncate(descriptor, 0)
        data = text.encode("utf-8")
        while data:
            data = data[os.write(descriptor, data) :]
    finally:
        os.close(descriptor)


def last_requested_poll() -> dict[str, object] | None:
    """The note of the poll asked for last, or None when there is none, it cannot be
    read, or a write of it was left half done: then no recorded poll is the one asked
    for last."""
    if any(WORK.glob(f".{POLL_REQUESTED.name}.*.partial")):
        return None
    if POLL_REQUESTED.is_symlink() or not POLL_REQUESTED.is_file():
        return None
    try:
        data = json.loads(POLL_REQUESTED.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("poll"), str):
        return None
    return data


class RecordLock:
    """One record tool at a time changes the factory's records.

    Every command that writes holds this lock from start to end, so two of them never
    read the same record and write back different versions. The `checks` command lets
    it go while it waits for GitHub and takes it again before it records what it read.
    """

    def __init__(self) -> None:
        self._handle: IO[str] | None = None

    def acquire(self) -> None:
        if self._handle is not None:
            return
        WORK.mkdir(parents=True, exist_ok=True)
        handle = LOCK.open("a", encoding="utf-8")
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        self._handle = handle

    def release(self) -> None:
        if self._handle is None:
            return
        fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
        self._handle.close()
        self._handle = None
