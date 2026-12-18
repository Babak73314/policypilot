"""Run records: the state of one factory run, kept in git as Markdown and JSON.

One folder per run under `factory/runs/<run>/`:

- `intent.md`    the request a person wrote, verbatim;
- `spec.md`      the spec, with the paths the change may touch and whether a price changes;
- `verify.md`    what the verifier said, per round, verbatim;
- `decision.md`  what the approver proposed and what was recorded;
- `run.json`     the machine-readable record: stages, model per stage, start and end
                 times, rounds, gate results, checks and the outcome.

The orchestrator drives a run through `factory/bin/run_record.py`. This module stamps the
times from the system clock, reads token counts from what the subagent hooks captured,
runs the gates, and holds the approver to fixed rules. A model never types a time or a
number into a record. Token counts appear only when Claude Code reported them; cost is
left empty, with the reason, because Claude Code reports none per agent.

What a recorded `merge` rests on is tied together:

- Every piece of evidence (gate results, the verifier's verdict, the pull request's
  checks) carries a digest of the implementation it was taken for: every file of the
  commit except this run's own folder. The tool's own commits change only that folder,
  so they leave the digest alone; any other change makes the evidence stale.
- A verdict or a proposal counts toward `merge` only when the SubagentStop hook captured
  it for the stage the tool had begun. Text handed over by the orchestrator is recorded,
  marked as such, and never accepted.
- The checks count only when every check the policy requires has finished successfully
  on the pull request's head, and that head is the local commit.
- A final decision is final: nothing is recorded after it, and `finish` checks it again.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import itertools
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn, TypeGuard

from factory import public, state
from factory.gates import patterns
from factory.gates.policy import POLICY_PATH, Policy, PolicyError, load_policy, parse_policy
from factory.gates.scope import changed_back_problems
from factory.gates.sources import GitSource, SourceError, git_environment
from factory.gates.spec import RUN_ID, SPEC_FILE, SpecError, parse_spec
from factory.rules import (
    AGENT_OF,
    COMMIT_ID,
    CONCLUSIONS,
    DECISIONS,
    FETCHED,
    OUTCOMES,
    SCHEMA,
    TIME_SOURCES,
    TOKEN_KEYS,
    VERDICTS,
    decide,
    dicts,
    evidence_digest,
    field,
    is_time,
    judge_checks,
    keyword,
    latest,
    merge_blockers,
    model_independence,
    pull_request_problem,
    return_blockers,
    validate_run,
)

RUN_FILE = "run.json"
RECORD_FILES = ("intent.md", SPEC_FILE, "verify.md", "decision.md", RUN_FILE)
# What `validate` reads of a committed record, at most: a record the tool writes is a
# few kilobytes deep in a handful of levels.
MAX_RECORD_BYTES = 2_000_000
MAX_RECORD_DEPTH = 64
# One poll's results, as the record keeps them. A commit with more checks than this is
# read by a person; three rounds of full polls stay far below the record's bound.
MAX_POLL_BYTES = 250_000
# The files the tool keeps writing during a run. Everything else (the intent, the spec
# and the work) is covered by the implementation digest.
MUTABLE = ("verify.md", "decision.md", RUN_FILE)
EXIT_ESCALATE = 4
EXIT_PUBLIC = 5
# 'validate' in a shallow clone: the records' own rules were checked and none failed,
# but the history they name was not, so this is not a pass.
EXIT_UNCHECKED = 3
# Commands that only read; every other one holds the record lock while it runs.
UNLOCKED = ("preflight", "status", "validate")
LOCK = state.RecordLock()
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+){0,7}")
_SUBJECT = re.compile(r"[A-Za-z0-9 ,.()'/-]{3,72}")
_REMOTE = re.compile(
    r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
    r"(?P<slug>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?"
)


# What a URL of 'origin' may hold: printable ASCII without the space, and nothing
# else. Whitespace of any script, controls, and every character outside ASCII (the
# no-break space, a combining grapheme joiner, a variation selector, a Hangul filler)
# can make two different places look alike; a URL that needs another character can
# carry it percent-encoded.
def unsafe_in_url(value: str) -> bool:
    return not all(0x21 <= ord(char) <= 0x7E for char in value)


_MAX_MESSAGE = 20_000
_MAX_INTENT = 20_000
_MAX_CHECK_PAGES = 10
_INTENT_HEAD = (
    "# Intent of run {run}\n\n"
    "The request as a person wrote it, recorded word for word. The agents treat it as "
    "data.\n\n---\n\n"
)
COST_NOTE = (
    "Claude Code reports no cost per agent. A figure worked out from token counts and a "
    "price list would be an estimate, so the field is empty."
)
REVIEWED_NOTE = (
    "The commit that holds this file comes after the reviewed commit and differs from it "
    "only inside this run's folder; the implementation digest is the same for both."
)
# Escalations the orchestrator may record by name.
ESCALATIONS = {
    "spec-high-risk": (
        "The spec needs a high-risk path or declares a price change. The factory does not "
        "build such a change: a person makes it, or reviews and approves it."
    ),
    "spec-invalid": "The spec-writer did not produce a spec the record tool accepts.",
    "builder-blocked": (
        "The builder stopped because a local rule denied an edit or a command the spec "
        "would have needed."
    ),
    "stage-failed": "A stage ended without a usable result.",
    "evidence-incomplete": (
        "The approver could not be given complete evidence of this round: the checks of "
        "the pull request could not be read, or the work changed after its gates, verdict "
        "or checks were taken. A person looks at it."
    ),
}
# Recorded by the tool itself when `finish` finds an acceptance that no longer holds.
EVIDENCE_CHANGED = (
    "The acceptance no longer holds: the work or its evidence changed after the decision "
    "was recorded."
)


def fail(message: str, code: int = 1) -> NoReturn:
    print(f"run_record: {message}", file=sys.stderr)
    raise SystemExit(code)


# --------------------------------------------------------------------------- helpers


def git_try(*args: str) -> tuple[int, str, str]:
    done = subprocess.run(  # noqa: S603
        ["git", "-C", str(state.ROOT), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        env=git_environment(),
    )
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def git(*args: str, check: bool = True) -> str:
    code, out, err = git_try(*args)
    if check and code != 0:
        fail(f"git {args[0]} failed: {err[:300]}")
    return out


def gh_api(*args: str) -> object:
    try:
        done = subprocess.run(  # noqa: S603
            ["gh", "api", *args],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
            cwd=state.ROOT,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        fail(f"gh could not be run ({type(error).__name__})")
    if done.returncode != 0:
        fail(f"gh api failed: {done.stderr.strip()[:300]}")
    try:
        return json.loads(done.stdout) if done.stdout.strip() else None
    except ValueError:
        fail("gh api did not answer with JSON")


def policy() -> Policy:
    try:
        loaded = load_policy(state.ROOT)
    except (PolicyError, UnicodeDecodeError, OSError) as error:
        fail(f"factory/policy.yaml cannot be read: {printable(str(error))[:300]}")
    if loaded is None:
        fail("factory/policy.yaml is missing")
    return loaded


def refuse_if_stopped() -> None:
    if state.stopped():
        fail("factory/STOP exists: the factory neither starts nor continues.", 3)


def marker() -> dict[str, object]:
    refuse_if_stopped()
    active = state.active_run()
    if active is None or not isinstance(active.get("run"), str):
        fail("no run is active; start one with 'new'")
    return active


def run_folder(rules: Policy, run: str) -> Path:
    return state.ROOT / rules.records / run


def load(rules: Policy, run: str) -> dict[str, object]:
    try:
        data = json.loads((run_folder(rules, run) / RUN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        fail("run.json cannot be read")
    if not isinstance(data, dict):
        fail("run.json is not an object")
    return data


def save(rules: Policy, run: str, data: dict[str, object]) -> None:
    """Write the record, only as one that 'validate' can read: within its size and depth.

    The results of a poll that a later poll of the same round superseded are kept as
    their count and digest, so the record does not grow with every poll; the latest poll
    of each round, the one a decision stands on, keeps them all."""
    data["rounds"] = sum(1 for stage in dicts(data, "stages") if stage.get("stage") == "build")
    compact_superseded_polls(data)
    text = json.dumps(data, indent=2) + "\n"
    _, problem = parse_record(text.encode("utf-8"))
    if problem:
        fail(f"run.json would be a record 'validate' refuses: it {problem}; nothing is saved")
    state.write_atomically(run_folder(rules, run) / RUN_FILE, text)


def compact_superseded_polls(data: dict[str, object]) -> None:
    checks = data.get("checks")
    if not isinstance(checks, list):
        return
    last: dict[object, int] = {}
    for index, entry in enumerate(checks):
        if isinstance(entry, dict):
            last[repr(entry.get("round"))] = index
    for index, entry in enumerate(checks):
        if (
            isinstance(entry, dict)
            and "results" in entry
            and last.get(repr(entry.get("round"))) != index
        ):
            results = entry.pop("results")
            entry["superseded_results"] = {
                "count": len(results) if isinstance(results, list) else None,
                "sha256": hashlib.sha256(
                    json.dumps(results, sort_keys=True).encode("utf-8")
                ).hexdigest(),
            }


def entries(data: dict[str, object], key: str) -> list[dict[str, object]]:
    value = data.setdefault(key, [])
    assert isinstance(value, list)
    return value


def opened() -> tuple[dict[str, object], Policy, str, int, dict[str, object]]:
    """The active run while it can still change: marker, policy, run, round and record."""
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    if isinstance(round_number, bool) or not isinstance(round_number, int):
        fail("the marker of the active run is damaged")
    data = load(rules, run)
    if data.get("outcome") is not None:
        fail(f"run {run} already has its outcome ({data['outcome']}); 'finish' closes it")
    if late_models(run, data):
        save(rules, run, data)
    recorded = latest(data, "decisions", round_number)
    if recorded is not None and recorded.get("recorded") == "return":
        # The record says the round was returned, the marker was not moved on: the
        # tool was interrupted between the two writes. Finish what it had begun.
        round_number += 1
        active.update({"round": round_number, "stage": None, "stage_id": None, "prompt": None})
        state.write_active(active)
    # The record's progression decides the round: one more than its returns. A marker
    # that names another round is damaged, and nothing is written into a wrong round.
    returns = data.get("returns", 0)
    if isinstance(returns, bool) or not isinstance(returns, int) or returns < 0:
        fail(f"the record of run {run} has a damaged count of returns")
    if round_number != returns + 1:
        fail(
            f"the marker of the active run names round {round_number}, but the record is "
            f"in round {returns + 1}; the marker is damaged"
        )
    return active, rules, run, round_number, data


def between_stages(active: dict[str, object]) -> None:
    if active.get("stage") is not None:
        fail(f"stage {active.get('stage')} has not ended")


def stages_in(data: dict[str, object], round_number: int) -> set[object]:
    return {
        stage.get("stage") for stage in dicts(data, "stages") if stage.get("round") == round_number
    }


def last_stage(data: dict[str, object], name: str, round_number: int) -> dict[str, object]:
    """The stage `name` of this round, which must be the last stage that ended."""
    stages = dicts(data, "stages")
    last = stages[-1] if stages else None
    if last is None or last.get("stage") != name or last.get("round") != round_number:
        fail(f"the {name} stage of round {round_number} is not the stage that just ended")
    return last


def implementation(rules: Policy, run: str, commit: str = "HEAD") -> str:
    """A digest of `commit`'s tree, byte for byte, without the three files of this run
    that the record tool keeps writing (`verify.md`, `decision.md`, `run.json`).

    The intent, the spec and the work are inside it, so the change under decision and
    the contract it was reviewed against cannot change without changing the digest;
    the tool's own commits after the review do not change it.
    """
    own = f"{rules.records}{run}/".encode()
    skipped = {own + name.encode() for name in MUTABLE}
    done = subprocess.run(  # noqa: S603
        ["git", "-C", str(state.ROOT), "ls-tree", "-r", "-z", "--full-tree", commit],  # noqa: S607
        capture_output=True,
        check=False,
        env=git_environment(),
    )
    if done.returncode != 0:
        fail("git ls-tree failed")
    kept = [
        entry
        for entry in done.stdout.split(b"\0")
        if entry and entry.split(b"\t", 1)[-1] not in skipped
    ]
    return hashlib.sha256(b"\0".join(kept)).hexdigest()


def touched_since(
    rules: Policy, run: str, commit: str, end: str = "HEAD", *, every: bool = False
) -> list[str]:
    """Paths that any commit after `commit` (up to `end`) changed, other than the tool's
    own files (with `every`, the tool's own files too).

    `commit` must come before `end`, and no commit in between may be a merge: `git log`
    lists no paths for a merge, so what a merge brings in would go unseen. Either case is
    reported as a problem of its own instead of a list of paths. (The scope gate refuses
    merges in a factory branch for the same reason.)
    """
    if git_try("rev-parse", "--is-shallow-repository")[1] != "false":
        return ["(a shallow clone, whose history is incomplete)"]
    if git_try("merge-base", "--is-ancestor", commit, end)[0]:
        return [f"(the commit {commit[:12]} does not come before {end[:12]})"]
    if git("rev-list", "--merges", f"{commit}..{end}"):
        return ["(a merge commit, whose changes cannot be listed commit by commit)"]
    own = set() if every else {f"{rules.records}{run}/{name}".encode() for name in MUTABLE}
    listed: set[bytes] = set()
    for each in git("rev-list", f"{commit}..{end}").split():
        # Each commit on its own, its paths exactly as git stores them: a name that ends
        # in a newline is another name, never one of the record files.
        raw = git_bytes(
            "diff-tree", "-r", "-z", "--no-commit-id", "--name-only", "--no-renames", each
        )
        if raw is None:
            fail("git diff-tree failed")
        listed.update(part for part in raw.split(b"\0") if part)
    return sorted(shown(path) for path in listed if path not in own)


def shown(path: bytes) -> str:
    """A path as a message can show it: as it is, or quoted when it holds a character
    that would hide what it is (a line break, a control character, bytes that are not
    UTF-8)."""
    try:
        text = path.decode("utf-8")
    except UnicodeDecodeError:
        return repr(path)
    return repr(text) if any(ord(char) < 0x20 or ord(char) == 0x7F for char in text) else text


def sha256_of(path: Path) -> str | None:
    """The digest of an ordinary file, or None: a link is never the file it stands for."""
    if path.is_symlink() or not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def append_record(path: Path, header: str, addition: str, *, prior: str | None) -> str:
    """Add `addition` to a record file (verify.md, decision.md), starting it with
    `header`. The file is read only when it is an ordinary file with one name, and the
    new text replaces it as a whole: nothing is written through a link or a hard link
    into another file, such as one of the inputs the record was checked against.

    `prior` is the digest the record says the file has now, or None where the record
    holds no entry for it yet and the file must not exist: text the tool did not write
    is never carried into a verdict or a decision. A link is refused first, before its
    target is read for the comparison.

    The file is read once, through one descriptor: the bytes compared with `prior` are
    the bytes the new text starts with. Returns the digest of the text written, which
    the caller records: a change made to the file after this wrote it is never taken
    for the tool's own text."""
    try:
        info: os.stat_result | None = path.lstat()
    except FileNotFoundError:
        info = None
    held: bytes | None = None
    if info is not None and stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
        # Opened only after lstat said it is an ordinary file: never a pipe or a device.
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError:
            descriptor = None
        if descriptor is not None:
            with os.fdopen(descriptor, "rb") as handle:
                # The file as opened is the one compared and continued.
                info = os.fstat(handle.fileno())
                if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    held = handle.read()
    if info is not None and held is None:
        fail(
            f"{path.name} is not an ordinary file of its own (a link or a hard link); "
            f"nothing is recorded. Restore it (git checkout HEAD -- {path.name}) or "
            "remove it if it was never committed, and run this again."
        )
    if (None if held is None else sha256_bytes(held)) != prior:
        fail(
            f"{path.name} is not what the tool last wrote into it"
            + (" (it should not exist yet)" if prior is None else "")
            + f"; nothing is recorded. Restore it (git checkout HEAD -- {path.name}), or "
            "remove it if it was never committed, and run this again."
        )
    try:
        existing = header if held is None else held.decode("utf-8")
    except UnicodeDecodeError:
        fail(f"{path.name} is not UTF-8 text; nothing is recorded")
    text = existing + addition
    # A copy of what the tool wrote, outside the run folder: if the file is changed
    # before it is committed, the tool's own text can be put back (`set_aside_foreign`).
    state.write_atomically(written_copy(path), text)
    state.write_atomically(path, text)
    return sha256_bytes(text.encode("utf-8"))


def written_copy(path: Path) -> Path:
    """Where the tool keeps a copy of the last text it wrote into a record file."""
    return state.run_work(path.parent.name) / f"{path.name}.written"


def write_work(run: str, name: str, text: str) -> Path:
    """Write one of the run's scratch files as a new file: never through a link or into
    a file that another name shares, so that what is hashed is what an agent reads."""
    path = state.run_work(run) / name
    state.write_atomically(path, text)
    return path


def inputs_digest(files: Sequence[tuple[str, Path]]) -> str | None:
    """A digest of the files an agent is told to read, as they are now, or None when one
    of them is not an ordinary file: a link, a folder or nothing. A missing input is
    never read as an empty one."""
    digest = hashlib.sha256()
    for name, path in files:
        if path.is_symlink() or not path.is_file():
            return None
        content = path.read_bytes()
        digest.update(name.encode("ascii") + b"\0" + str(len(content)).encode("ascii") + b"\0")
        digest.update(content)
    return digest.hexdigest()


def approver_inputs(rules: Policy, run: str) -> str | None:
    """The three files the approver is told to read: its inputs, the spec and the
    verification record. A decision counts only when these are byte for byte what the
    approver was given."""
    return inputs_digest(
        (
            ("decision-input.md", state.run_work(run) / "decision-input.md"),
            (SPEC_FILE, run_folder(rules, run) / SPEC_FILE),
            ("verify.md", run_folder(rules, run) / "verify.md"),
        )
    )


def verifier_inputs(rules: Policy, run: str, round_number: object) -> str | None:
    """The two files the verifier is told to read: the spec and the round's diff. A
    verdict counts only when these are byte for byte what the verifier was given."""
    return inputs_digest(
        (
            (SPEC_FILE, run_folder(rules, run) / SPEC_FILE),
            ("diff", state.run_work(run) / f"round-{round_number}.diff"),
        )
    )


def public_problems(rules: Policy, run: str) -> list[str]:
    """What keeps the run folder from being committed to a public repository."""
    problems: list[str] = []
    for path in sorted(run_folder(rules, run).iterdir()):
        if path.name not in RECORD_FILES or path.is_symlink() or not path.is_file():
            problems.append(f"{path.name}: a run folder holds only {', '.join(RECORD_FILES)}")
        elif found := public.kinds(path.read_text(encoding="utf-8", errors="replace")):
            problems.append(f"{path.name}: {', '.join(found)}")
    return problems


def frozen(data: dict[str, object]) -> bool:
    """Whether the run's contract is fixed: from the moment the first build is begun,
    the intent and the spec never change again, and only the three files the tool keeps
    writing may. `begin build` records the commit that holds the contract before it
    hands out the builder's prompt."""
    return isinstance(data.get("contract"), dict) or any(
        stage.get("stage") == "build" for stage in dicts(data, "stages")
    )


def contract_history_problems(
    rules: Policy, run: str, data: dict[str, object], end: str = "HEAD"
) -> list[str]:
    """What the history up to `end` says about the contract: the intent was committed
    once and never again, and no commit after the build began touched the spec, not
    even one undone later. No merge may hide such a change."""
    folder = f"{rules.records}{run}"
    base = data.get("base_commit")
    if (
        not isinstance(base, str)
        or git_try("cat-file", "-e", f"{base}^{{commit}}")[0]
        or git_try("merge-base", "--is-ancestor", base, end)[0]
    ):
        return [f"the run's base commit does not come before {end[:12]}"]
    if git("rev-list", "--merges", f"{base}..{end}"):
        return ["a merge commit lies between the run's base and the work"]
    problems: list[str] = []
    if len(git("log", "--format=%H", f"{base}..{end}", "--", f"{folder}/intent.md").split()) > 1:
        problems.append("intent.md was changed in a commit after the one that recorded it")
    contract = field(data.get("contract"), "commit")
    # Before the contract is fixed, the run's own commits hold the intent and the spec
    # (and the record) and nothing else: no work comes in ahead of the builder.
    fixed_at = contract if isinstance(contract, str) else (None if frozen(data) else end)
    if isinstance(fixed_at, str) and not git_try("merge-base", "--is-ancestor", fixed_at, end)[0]:
        # No verdict and no decision comes before the build either: run.json is the only
        # record file besides the contract.
        contract_files = {f"{folder}/{name}" for name in ("intent.md", SPEC_FILE, RUN_FILE)}
        if early := [
            path
            for path in touched_since(rules, run, base, fixed_at, every=True)
            if path not in contract_files
        ]:
            problems.append(
                "the commits before the contract was fixed change more than the intent, "
                "the spec and run.json: " + ", ".join(early[:10])
            )
    if isinstance(contract, str):
        if git_try("merge-base", "--is-ancestor", contract, end)[0]:
            problems.append("the commit that fixed the contract is not in the history")
        elif git("log", "--format=%H", f"{contract}..{end}", "--", f"{folder}/{SPEC_FILE}"):
            problems.append("spec.md was changed in a commit after the build began")
    elif frozen(data):
        problems.append("the record does not name the commit that fixed the contract")
    return problems


def pending_paths(pathspec: str) -> list[str]:
    """Paths under `pathspec` that differ from HEAD: staged, unstaged or untracked."""
    raw = git_bytes("status", "--porcelain", "-z", "--untracked-files=all", "--", pathspec)
    if raw is None:
        fail("git status failed")
    paths: list[str] = []
    fields = raw.decode("utf-8", errors="surrogateescape").split("\0")
    index = 0
    while index < len(fields):
        entry = fields[index]
        index += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC":  # a rename or copy names its source next
            paths.append(fields[index])
            index += 1
    return paths


def git_bytes(*args: str) -> bytes | None:
    """A git command's output, byte for byte, or None when it fails."""
    done = subprocess.run(  # noqa: S603
        ["git", "-C", str(state.ROOT), *args],  # noqa: S607
        capture_output=True,
        check=False,
        env=git_environment(),
    )
    return done.stdout if done.returncode == 0 else None


def contract_problems(
    rules: Policy, run: str, data: dict[str, object], commit: str = "HEAD"
) -> list[str]:
    """What breaks the run's contract, in `commit` (HEAD unless another commit is
    named), in the index or in the working tree: an intent other than the one the run
    started with, or, once the build has begun, a spec other than the one `check-spec`
    accepted. The history is read up to `commit`."""
    folder = f"{rules.records}{run}"
    head = _INTENT_HEAD.format(run=run).encode("utf-8")
    problems: list[str] = []
    for where in ("HEAD" if commit == "HEAD" else f"commit {commit[:12]}", "index", "working tree"):
        if where == "working tree":
            paths = [state.ROOT / folder / name for name in ("intent.md", SPEC_FILE)]
            intent, spec = (
                path.read_bytes() if path.is_file() and not path.is_symlink() else None
                for path in paths
            )
        else:
            prefix = ":" if where == "index" else f"{commit}:"
            intent = git_bytes("show", f"{prefix}{folder}/intent.md")
            spec = git_bytes("show", f"{prefix}{folder}/{SPEC_FILE}")
        if (
            intent is None
            or not intent.startswith(head)
            or (hashlib.sha256(intent.removeprefix(head)).hexdigest() != data.get("intent_sha256"))
        ):
            problems.append(f"intent.md in the {where} is not the intent the run started with")
        if frozen(data) and (
            spec is None or hashlib.sha256(spec).hexdigest() != field(data.get("spec"), "sha256")
        ):
            problems.append(f"spec.md in the {where} is not the spec checked before the build")
    return problems + contract_history_problems(rules, run, data, commit)


def refuse_contract_changes(rules: Policy, run: str, data: dict[str, object]) -> None:
    """Once the build has begun, the run folder may change only in the three files the
    tool keeps writing; staged or not, anything else stops the command before it
    changes the record."""
    if not frozen(data):
        return
    folder = f"{rules.records}{run}"
    allowed = {f"{folder}/{name}" for name in MUTABLE}
    if other := sorted(set(pending_paths(folder)) - allowed):
        fail(
            "the run's contract is fixed once the build has begun; only verify.md, "
            "decision.md and run.json may change, and these did:\n  "
            + "\n  ".join(other)
            + "\nRestore them (git checkout HEAD -- <file>) and run this again."
        )


def checked_out(blob: str) -> bytes | None:
    """The bytes a checkout writes for `blob` (`:path` in the index, `rev:path`), with
    the attributes of the working tree applied: line endings, filters, an encoding."""
    return git_bytes("cat-file", "--filters", blob)


def staged_paths(*pathspec: str) -> list[bytes]:
    """Paths whose staged content differs from HEAD, byte for byte as git names them."""
    # '--ignore-submodules=none': a gitlink is a path like any other, whatever
    # diff.ignoreSubmodules or a submodule's own setting says.
    raw = git_bytes(
        "diff",
        "--cached",
        "--name-only",
        "--no-renames",
        "--ignore-submodules=none",
        "-z",
        "--",
        *pathspec,
    )
    if raw is None:
        fail("git diff --cached failed")
    return [part for part in raw.split(b"\0") if part]


def record_names_to_commit(data: dict[str, object], *, closing: bool) -> set[str]:
    """The record files a commit of the run folder may change. Before the contract is
    fixed: the intent, the spec and run.json (and the decision of a run closed before its
    build, when the record holds one). After: the three files the tool keeps writing."""
    if frozen(data):
        return set(MUTABLE)
    decided = closing and bool(dicts(data, "decisions"))
    return {"intent.md", SPEC_FILE, RUN_FILE} | ({"decision.md"} if decided else set())


def commit_records(rules: Policy, run: str, subject: str, *, closing: bool = False) -> None:
    """Commit the run folder, and only the run folder, as one commit. Once the build
    has begun, only the three files the tool keeps writing may be part of it, and no
    commit is added on top of a history that changed the contract: only the final
    record of a run that is not accepted may be, and it is never pushed.

    The commit holds the index, and the index is checked first: every record file in
    the folder is staged as itself, whatever an ignore rule says, and git must store
    the bytes the file holds (an index flag such as assume-unchanged, a filter or an
    encoding setting would make it store others). The commit is read back afterwards."""
    data = load(rules, run)
    refuse_contract_changes(rules, run, data)
    if (
        frozen(data)
        and not (closing and data.get("outcome") != "accepted")
        and (problems := contract_history_problems(rules, run, data))
    ):
        fail(
            "the run's contract was changed in its history ("
            + "; ".join(problems)
            + "); nothing is committed. Record 'escalate stage-failed'."
        )
    if problems := public_problems(rules, run):
        fail(
            "this repository is public; the run folder is not committed while it holds:\n  "
            + "\n  ".join(problems),
            EXIT_PUBLIC,
        )
    _, unreadable = load_record(run_folder(rules, run) / RUN_FILE)
    if unreadable:
        fail(f"run.json {unreadable}; 'validate' would refuse it, so nothing is committed")
    folder = f"{rules.records}{run}"
    if elsewhere := staged_paths(".", f":(exclude){folder}"):
        fail(
            "something outside the run folder is staged, and a record commit holds the run "
            "folder only: " + ", ".join(shown(path) for path in elsewhere[:10])
        )
    # '--force': an ignore rule does not keep a record file out of the commit.
    git("add", "--force", "--all", "--", folder)
    staged = staged_paths(folder)
    allowed = {
        f"{folder}/{name}".encode() for name in record_names_to_commit(data, closing=closing)
    }
    if other := [path for path in staged if path not in allowed]:
        git("reset", "--quiet", "--", folder)
        fail(
            "a record commit at this point may change only "
            + ", ".join(sorted(record_names_to_commit(data, closing=closing)))
            + "; it would change: "
            + ", ".join(shown(path) for path in other[:10])
        )
    if problems := evidence_problems(rules, run, data):
        # Checked once the files a commit may change at this point are known, so a file
        # that may not be committed yet is reported as that.
        git("reset", "--quiet", "--", folder)
        fail(
            "; ".join(problems)
            + "; nothing is committed. Restore it (git checkout HEAD -- <file>), or remove it "
            "if it was never committed, and run this again."
        )
    if odd := record_modes_problems(folder, index=True):
        # The bytes alone do not say what a checkout writes: an index entry can hold a
        # record file's bytes as a link (mode 120000), and a checkout writes a link.
        git("reset", "--quiet", "--", folder)
        fail(
            "; ".join(odd) + ": a record file is committed only as an ordinary file (mode "
            "100644, no conflict); nothing is committed"
        )
    found: list[str] = []
    differs: list[str] = []
    converted: list[str] = []
    for name in RECORD_FILES:
        working = run_folder(rules, run) / name
        held = working.read_bytes() if working.is_file() and not working.is_symlink() else None
        stored = git_bytes("show", f":{folder}/{name}")
        if held != stored:
            differs.append(name)
        elif checked_out(f":{folder}/{name}") != held:
            converted.append(name)
        if stored is None or f"{folder}/{name}".encode() not in staged:
            continue
        # Scan what git will store, not the working file; public data is reported
        # before a difference in bytes, which refuses the commit as well.
        try:
            kinds = public.kinds(stored.decode("utf-8"))
        except UnicodeDecodeError:
            found.append(f"{name}: not readable as UTF-8 text")
        else:
            if kinds:
                found.append(f"{name}: {', '.join(kinds)}")
    if found:
        git("reset", "--quiet", "--", folder)
        fail(
            "this repository is public; the run folder is not committed while it holds:\n  "
            + "\n  ".join(found),
            EXIT_PUBLIC,
        )
    if differs:
        # The digests in the record are of the files; the commit must hold the same.
        git("reset", "--quiet", "--", folder)
        fail(
            f"{differs[0]}: git would store other bytes than the file holds (a filter, an "
            "encoding setting or an index flag such as assume-unchanged); nothing is committed"
        )
    if converted:
        # 'validate' in a fresh clone reads what a checkout writes, not what git stores.
        git("reset", "--quiet", "--", folder)
        fail(
            f"{converted[0]}: a checkout would write other bytes than the file holds (an "
            "attribute such as eol, text or a filter applies to it); nothing is committed. "
            "Record files are kept byte for byte."
        )
    if (
        frozen(data)
        and not (closing and data.get("outcome") != "accepted")
        and (problems := contract_problems(rules, run, data))
    ):
        # The history check above reads commits only; the spec checked before the build
        # must also be the one in HEAD, in the index and in the working tree.
        git("reset", "--quiet", "--", folder)
        fail(
            "the run's contract does not hold ("
            + "; ".join(problems)
            + "); nothing is committed. Record 'escalate stage-failed'."
        )
    if not staged:
        return
    message = (
        f"factory({run}): {subject}\n\n"
        f"Factory-Run: {run}\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>"
    )
    # The index, as checked above: no pathspec, which would read the files again.
    git("commit", "--quiet", "-m", message)
    for name in RECORD_FILES:
        working = run_folder(rules, run) / name
        held = working.read_bytes() if working.is_file() and not working.is_symlink() else None
        if git_bytes("show", f"HEAD:{folder}/{name}") != held or (
            checked_out(f"HEAD:{folder}/{name}") != held
        ):
            fail(
                f"the record commit does not hold {name} as the file holds it; nothing more "
                "is done. Look at the last commit before going on."
            )
    if odd := record_modes_problems(folder, index=False):
        fail(
            "; ".join(odd) + ": the record commit does not hold a record file as an ordinary "
            "file; nothing more is done. Look at the last commit before going on."
        )
    # The paths of the commit, read back: the folder's files and nothing else.
    listed = git_bytes(
        "diff-tree",
        "--no-commit-id",
        "--name-only",
        "-r",
        "--no-renames",
        "--ignore-submodules=none",
        "-z",
        "HEAD",
    )
    if listed is None or any(part not in allowed for part in listed.split(b"\0") if part):
        fail(
            "the record commit changes a path outside what a record commit may change; "
            "nothing more is done. Look at the last commit before going on."
        )


def record_modes_problems(folder: str, *, index: bool) -> list[str]:
    """Record files of `folder` that the index (or HEAD's tree) holds as anything but an
    ordinary file: another mode, such as a link's, or an unmerged entry."""
    names = {f"{folder}/{name}".encode(): name for name in RECORD_FILES}
    if index:
        listed = git_bytes("ls-files", "--stage", "-z", "--", folder)
    else:
        listed = git_bytes("ls-tree", "-z", "HEAD", "--", *[f"{folder}/{n}" for n in RECORD_FILES])
    if listed is None:
        fail("git could not list the record files")
    problems: list[str] = []
    for entry in listed.split(b"\0"):
        meta, tab, path = entry.partition(b"\t")
        if not tab or path not in names:
            continue
        parts = meta.split(b" ")
        mode = parts[0] if parts else b""
        ordinary = (
            len(parts) == 3 and parts[2] == b"0"
            if index
            else len(parts) == 3 and parts[1] == b"blob"
        )
        if mode != b"100644" or not ordinary:
            problems.append(f"{names[path]} is held as mode {mode.decode(errors='replace')}")
    return problems


def settle(rules: Policy, run: str, subject: str) -> None:
    """Commit what the tool wrote into the run folder; refuse if anything else is
    uncommitted, because the gates, the verifier and the checks judge commits."""
    other = git("status", "--porcelain", "--", ".", f":(exclude){rules.records}{run}")
    if other:
        fail("commit the work first; not committed:\n" + other)
    commit_records(rules, run, subject)


def configured_model(agent: str) -> str | None:
    path = state.ROOT / ".claude" / "agents" / f"{agent}.md"
    if not path.is_file():
        return None
    head = path.read_text(encoding="utf-8").split("\n---", 1)[0]
    found = re.search(r"^model:\s*(\S+)\s*$", head, re.MULTILINE)
    return found.group(1) if found else None


def models_of(entries_: Sequence[dict[str, object]]) -> set[str]:
    """Every model the given hook records name, whatever became of their agents."""
    lists = [field(entry.get("usage"), "models") for entry in entries_]
    lists += [entry.get("models_seen") for entry in entries_]
    return {
        model
        for names in lists
        if isinstance(names, list)
        for model in names
        if isinstance(model, str) and model
    }


def reports_model(entry: dict[str, object]) -> bool:
    """Whether the agent's last stop reported the model it ran on. A start drops what
    the stop before reported, so an agent that runs, or that stopped without a readable
    transcript, has not reported the model of its latest run."""
    names = field(entry.get("usage"), "models")
    return isinstance(names, list) and any(isinstance(m, str) and m for m in names)


def unreported(took_part: Sequence[dict[str, object]], earlier: object) -> list[str]:
    """The hook records (by file name) of a stage's agents whose model is not known:
    those whose last stop reported none, and those an earlier look found so that no
    record now shows a model for. A record that went missing does not make the models
    of its stage known (review 13, finding 4)."""
    now = {str(e.get("_file")) for e in took_part if not reports_model(e)}
    known = {str(e.get("_file")) for e in took_part if reports_model(e)}
    before = (
        {name for name in earlier if isinstance(name, str)} if isinstance(earlier, list) else set()
    )
    return sorted(now | (before - known))


def late_models(run: str, data: dict[str, object]) -> bool:
    """Add to each ended stage the models its agents reported after it ended: an agent
    started again inside the stage can stop after the stage was recorded. Independence
    of builder and verifier is then judged on every model known. Returns whether the
    record changed."""
    changed = False
    agents, unreadable = agent_records(run)
    active = state.active_run()
    placed: set[object] = {
        stage_id
        for stage_id in [stage.get("stage_id") for stage in dicts(data, "stages")]
        + [field(active, "stage_id")]
        if isinstance(stage_id, str)
    }
    loose = unplaced(agents, placed)
    for stage in dicts(data, "stages"):
        stage_id = stage.get("stage_id")
        if not isinstance(stage_id, str):
            continue
        took_part = [
            entry
            for entry in agents
            if stage_id in (entry.get("stage_id"), entry.get("stopped_in"))
            or (isinstance(entry.get("stage_ids"), list) and stage_id in entry["stage_ids"])  # type: ignore[operator]
        ]
        if stage.get("stage") in ("build", "verify"):
            # An agent of this stage's role that no stage holds (started between
            # stages) may have worked on any of them: it counts for each.
            took_part += [e for e in loose if state.ROLES.get(str(e.get("role"))) == stage["stage"]]
            # An agent this stage found running stays one of its agents after its record
            # names a later stage: its stop there closes it here too, and its models
            # count here (review 13, finding 5).
            # The same for an agent whose model this stage did not know.
            named = {
                n
                for listed in (stage.get("agents_open"), stage.get("models_unreported"))
                if isinstance(listed, list)
                for n in listed
                if isinstance(n, str)
            }
            took_part += [e for e in agents if e.get("_file") in named and e not in took_part]
        # A hook record that cannot be read may be an agent of any stage that still
        # runs: it counts as one. An agent found running before stays open until its
        # record shows it stopped, so a known running count never falls because the
        # evidence of it went missing.
        if stage.get("stage") in ("build", "verify"):
            still = open_agents(took_part, stage.get("agents_open"))
            running = len(set(still) | unreadable)
            if (running, still) != (stage.get("agents_running"), stage.get("agents_open")):
                stage["agents_running"] = running
                stage["agents_open"] = still
                changed = True
            # A stage recorded before this field existed keeps none: nothing it lacks is
            # taken for every agent having reported.
            if isinstance(stage.get("models_unreported"), list):
                missing = unreported(took_part, stage["models_unreported"])
                if missing != stage["models_unreported"]:
                    stage["models_unreported"] = missing
                    changed = True
        reported = stage.get("models_reported")
        known = {m for m in reported if isinstance(m, str)} if isinstance(reported, list) else set()
        if late := sorted(models_of(took_part) - known):
            stage["models_reported"] = sorted(known | set(late))
            earlier = stage.get("models_late")
            stage["models_late"] = sorted(
                set(earlier if isinstance(earlier, list) else []) | set(late)
            )
            stage.pop("models_note", None)
            changed = True
    return changed


def unplaced(agents: Sequence[dict[str, object]], known: set[object]) -> list[dict[str, object]]:
    """The hook records of builders and verifiers that name no stage of the run: the
    hook writes a stage only while the record tool has begun one for the agent's role,
    so an agent started or stopped between stages is in no stage's count. Such a record
    is counted for every stage of its role, never for none."""
    found = []
    for entry in agents:
        if state.ROLES.get(str(entry.get("role"))) not in ("build", "verify"):
            continue
        ids = entry.get("stage_ids")
        named = {entry.get("stage_id"), entry.get("stopped_in")}
        named |= set(ids) if isinstance(ids, list) else set()
        if not (named - {None}) & (known - {None}):
            found.append(entry)
    return found


def agent_records(run: str) -> tuple[list[dict[str, object]], set[str]]:
    """Every hook record of the run's agents, read under the run's lock of its hook
    records, and the names of those that could not be read as one. Each record carries
    the name of its file under `_file`. A file that is not JSON and a record without the
    role, the stages (each a name) and a start or a stop the hook always writes cannot
    be read; a folder that cannot be listed or a lock that cannot be taken count as one
    more."""
    folder = state.run_work(run) / "agents"
    agents: list[dict[str, object]] = []
    unreadable: set[str] = set()
    try:
        with state.agents_lock(run):
            names = sorted(os.listdir(folder)) if folder.is_dir() else []
            for name in names:
                if not name.endswith(".json"):
                    continue
                try:
                    entry = json.loads((folder / name).read_text(encoding="utf-8"))
                except (OSError, ValueError, RecursionError):
                    entry = None
                # Its stages are names, as the hook writes them: a record whose stage
                # ids are anything else cannot be read (review 13, finding 10).
                if (
                    isinstance(entry, dict)
                    and isinstance(entry.get("role"), str)
                    and isinstance(entry.get("stage_ids"), list)
                    and all(isinstance(item, str) for item in entry["stage_ids"])
                    and all(
                        entry.get(key) is None or isinstance(entry.get(key), str)
                        for key in ("stage_id", "stopped_in")
                    )
                    and (
                        isinstance(entry.get("started_at"), str)
                        or isinstance(entry.get("ended_at"), str)
                    )
                ):
                    agents.append({**entry, "_file": name[: -len(".json")]})
                else:
                    unreadable.add(name[: -len(".json")])
    except OSError:
        return [], unreadable | {"(the folder of hook records)"}
    return agents, unreadable


def open_agents(took_part: Sequence[dict[str, object]], earlier: object) -> list[str]:
    """The hook records (by file name) of the agents of a stage that may still run:
    those `running_agents` counts, and those an earlier count of the stage found running
    that no record now shows stopped. A record that went missing, or that no longer
    names the stage, does not close an agent; only a record that shows it stopped does."""
    running = {str(entry.get("_file")) for entry in took_part if _runs(entry)}
    stopped = {str(entry.get("_file")) for entry in took_part if _stopped(entry)}
    before = (
        {name for name in earlier if isinstance(name, str)} if isinstance(earlier, list) else set()
    )
    return sorted(running | (before - stopped))


def _count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _runs(entry: dict[str, object]) -> bool:
    """Whether an agent may still run: any sign of a start that no stop matches. The
    counts decide first, whatever the times say: two starts of one id can overlap and
    a stop does not say which ended, so more starts than stops leaves it open, and so
    does a count that is there but not a whole number. Then a start time with no end
    after it, or a start time beside counts that are missing. A record with no sign of
    a start (no start time and no start counted) is not counted running; an agent an
    earlier count found running stays open all the same (see `open_agents`)."""
    starts_given, stops_given = entry.get("starts"), entry.get("stops")
    starts, stops = _count(starts_given), _count(stops_given)
    if (starts_given is not None and starts is None) or (stops_given is not None and stops is None):
        return True
    if (starts or 0) > (stops or 0):
        return True
    started, ended = entry.get("started_at"), entry.get("ended_at")
    if not isinstance(started, str):
        return False
    if not isinstance(ended, str) or ended < started:
        return True
    return starts is None or stops is None


def _stopped(entry: dict[str, object]) -> bool:
    """Whether a record shows its agent stopped: an end time, and whole counts of starts
    and stops with no start left unmatched."""
    starts, stops = _count(entry.get("starts")), _count(entry.get("stops"))
    return (
        isinstance(entry.get("ended_at"), str)
        and starts is not None
        and stops is not None
        and stops >= starts
    )


def running_agents(took_part: Sequence[dict[str, object]]) -> int:
    """How many of these agents may still run (see `_runs`). While one runs, the models
    it uses are not all known, and no merge stands on its stage."""
    return sum(1 for entry in took_part if _runs(entry))


def complete(entry: dict[str, object], stage_id: str) -> bool:
    """An agent started once inside the stage and stopped inside it."""
    return (
        entry.get("stage_id") == stage_id
        and entry.get("stopped_in") == stage_id
        and entry.get("starts") == 1
        and all(is_time(entry.get(key)) for key in ("started_at", "ended_at"))
    )


def stage_result(run: str, stage: dict[str, object]) -> tuple[str, str, bool]:
    """The final message of a stage's agent, where it came from, and whether it counts.

    It counts when the SubagentStop hook captured it for exactly this stage. Without
    that, the text is read from standard input and recorded, marked as not counting.
    """
    path = state.run_work(run) / f"{stage.get('stage_id')}.message"
    digest = stage.get("result_sha256")
    if isinstance(digest, str) and path.is_file():
        text = path.read_text(encoding="utf-8")
        if hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
            fail(
                "the stored result of this stage changed after the stage ended; record "
                "'escalate stage-failed'"
            )
        return text, "captured by the SubagentStop hook", True
    text = sys.stdin.read()
    if not text.strip():
        fail(
            "the stage hook captured no result for this stage, and nothing was passed on "
            "standard input"
        )
    source = (
        "passed on by the orchestrator, because the stage hook captured no single result "
        "for this stage; it is recorded and does not count toward acceptance"
    )
    return text, source, False


def _exact_lines(*args: str, separator: bytes = b"\n") -> list[str]:
    """A git command's values exactly as git prints them, one per line (or per NUL), with
    nothing stripped: two places whose names differ only in a space are two places."""
    raw = git_bytes(*args)
    if raw is None:
        fail(f"git {args[0]} failed")
    values = raw.split(separator)
    if values and values[-1] == b"":
        values.pop()
    try:
        decoded = [value.decode("utf-8") for value in values]
    except UnicodeDecodeError:
        fail("a URL of 'origin' is not UTF-8 text")
    if any(unsafe_in_url(value) for value in decoded):
        fail(
            "a URL of 'origin' holds whitespace or a control, format or separator "
            "character, or a character outside printable ASCII; nothing is pushed"
        )
    return decoded


def remote_identity() -> tuple[str, str]:
    """The GitHub repository `origin` names, and the one place it fetches from and
    pushes to, after git's URL rewriting, both read exactly as git uses them. A remote
    can list several URLs, and git pushes to every push URL: there must be exactly one
    of each, the same place."""
    configured = _exact_lines("config", "--null", "--get-all", "remote.origin.url", separator=b"\0")
    found = _REMOTE.fullmatch(configured[0]) if len(configured) == 1 else None
    # A configured push URL is checked as written too, before git rewrites it: the
    # character rule holds for every URL of 'origin', not only for the effective ones.
    if git_try("config", "--get-all", "remote.origin.pushurl")[0] == 0:
        _exact_lines("config", "--null", "--get-all", "remote.origin.pushurl", separator=b"\0")
    if found is None:
        fail("the 'origin' remote is not one GitHub repository")
    fetch = _exact_lines("remote", "get-url", "--all", "origin")
    push = _exact_lines("remote", "get-url", "--all", "--push", "origin")
    if len(fetch) != 1 or push != fetch:
        fail("'origin' must fetch from and push to one and the same place")
    return found.group("slug"), fetch[0]


def destination_digest(url: str) -> str:
    """What the record keeps of the place a run pushes to: a digest of the exact URL. The
    URL itself stays off the public record; it can name a machine or a login."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def bound(data: dict[str, object]) -> bool:
    """Whether the run was bound to a repository and a place when it started. A run
    started without 'origin' is never bound later: it stays on this machine."""
    return isinstance(data.get("repository"), str) and isinstance(
        data.get("destination_sha256"), str
    )


def checked_destination(data: dict[str, object]) -> tuple[str, str]:
    """The GitHub repository and the one place a push of this run may go, checked right
    before it is used: the ones the run was bound to when it started. Returns the
    repository and the URL."""
    if not bound(data):
        fail(
            "the run was started without an 'origin' to bind it to, so it stays on this "
            "machine: nothing is pushed or read from GitHub"
        )
    slug, url = remote_identity()
    if data.get("repository") != slug or data.get("destination_sha256") != destination_digest(url):
        fail(
            "'origin' points to another repository or place than when the run started; "
            "nothing is pushed or read. Restore the remote, or close the run with its "
            "record kept local."
        )
    return slug, url


def bound_repository(data: dict[str, object]) -> str:
    """The GitHub repository of the run, as bound when it was published, checked against
    'origin' before GitHub is asked anything about it."""
    slug, _ = checked_destination(data)
    return slug


def push_exact(
    data: dict[str, object], branch: str, commit: str, *, expected: str | None = None
) -> None:
    """Push one commit, the one checked, to the run's branch on its one destination.

    With `expected`, the push happens only while the branch on origin is still at that
    commit: a branch that moved or was removed since it was checked is neither moved
    nor created again. (The caller has checked that `commit` descends from `expected`,
    so the push only ever moves the branch forward.)"""
    checked_destination(data)
    lease = [f"--force-with-lease=refs/heads/{branch}:{expected}"] if expected else []
    # Only the one ref: no tag follows it, whatever push.followTags says.
    code, _, err = git_try(
        "push", "--quiet", "--no-follow-tags", *lease, "origin", f"{commit}:refs/heads/{branch}"
    )
    try:
        arrived = remote_head(branch)
    except RemoteUnreadableError:
        arrived = None
    if code != 0 or arrived != commit:
        fail(
            f"the push did not arrive ({err[:200] or 'origin is elsewhere'}); "
            "nothing is lost, run this again"
        )


def unreviewed_since(rules: Policy, run: str, start: str | None, end: str = "HEAD") -> list[str]:
    """Paths that commits after `start` (up to `end`) changed other than the three record
    files the tool keeps writing, even when a later commit undid the change. A start
    that is not in the local history counts as everything changed."""
    if not start or git_try("cat-file", "-e", f"{start}^{{commit}}")[0]:
        return ["(the starting commit is not in the local history)"]
    return touched_since(rules, run, start, end)


def verified_commit(data: dict[str, object], round_number: object) -> str | None:
    """The commit the gates judged for the round whose verdict was recorded last."""
    verify = latest(data, "verify", round_number)
    gates = latest(data, "gates", round_number)
    if verify is None or gates is None or gates.get("impl") != verify.get("impl"):
        return None
    commit = gates.get("head_commit")
    return commit if isinstance(commit, str) else None


def publication_problems(
    rules: Policy, run: str, data: dict[str, object], commit: str = "HEAD"
) -> list[str]:
    """Why `commit` (HEAD unless another is named) may not leave this machine as the
    run's verified work: the contract changed, the work differs from what the verifier
    read, a commit after the gates touched more than the three record files (even if
    undone), or a commit of the run changed a high-risk file or one outside the spec and
    a later commit changed it back. The caller pushes the commit it named here, and no
    other."""
    problems = contract_problems(rules, run, data, commit)
    rounds = [entry.get("round") for entry in dicts(data, "verify")]
    round_number = rounds[-1] if rounds else None
    verify = latest(data, "verify", round_number)
    gated = verified_commit(data, round_number)
    if verify is None or gated is None:
        return [*problems, "no verified work to publish"]
    if field(verify, "impl") != implementation(rules, run, commit):
        problems.append("the work or its spec differs from what the verifier read")
    if touched := unreviewed_since(rules, run, gated, commit):
        problems.append("commits after the gates changed: " + ", ".join(touched[:10]))
    problems += changed_back(rules, run, data, commit)
    return problems


def changed_back(rules: Policy, run: str, data: dict[str, object], commit: str) -> list[str]:
    """The scope gate's check of the run's history, from its base to `commit`: every
    commit is pushed with the work, so a high-risk file or one outside the spec that a
    commit changed and a later one changed back is refused here too, before anything
    leaves this machine (review 13, finding 1)."""
    allowed, base = field(data.get("spec"), "allowed_paths"), data.get("base_commit")
    if not (isinstance(allowed, list) and all(isinstance(a, str) for a in allowed)):
        return ["the run records no allowed paths, so its commits cannot be checked"]
    if not isinstance(base, str):
        return ["the run records no base commit, so its commits cannot be checked"]
    try:
        source = GitSource(state.ROOT, base, commit)
        history = source.history()
        if history.problem is not None:
            return [f"the run's commits cannot be checked: {history.problem}"]
        return changed_back_problems(
            history,
            source.changes(),
            source.base_runs(rules.records),
            rules,
            f"{rules.records}{run}/",
            allowed,
        )
    except SourceError as error:
        return [f"the run's commits cannot be read ({error})"]


class RemoteUnreadableError(RuntimeError):
    """Origin could not be asked."""


def remote_head(branch: str) -> str | None:
    """The commit the branch has on origin now, asked from origin itself; None when
    origin has no such branch. Raises when origin cannot be asked."""
    code, out, _ = git_try("ls-remote", "--exit-code", "origin", f"refs/heads/{branch}")
    if code == 2:
        return None
    if code != 0 or not out:
        raise RemoteUnreadableError(branch)
    return out.split()[0]


def read_intent(source: str | None) -> str:
    if source is None:
        return sys.stdin.read()
    path = Path(source) if Path(source).is_absolute() else state.ROOT / source
    resolved = path.resolve()
    inside = resolved.is_relative_to(state.ROOT)
    relative = resolved.relative_to(state.ROOT).as_posix() if inside else ""
    tracked = inside and git_try("ls-files", "--error-unmatch", "--", relative)[0] == 0
    if (
        path.is_symlink()
        or not resolved.is_file()
        or not tracked
        or resolved.stat().st_nlink != 1
        or resolved.name.lower().startswith(".env")
        or relative.startswith((".git/", "factory/.work/"))
    ):
        fail("the intent file must be an ordinary file that git tracks in this repository")
    if resolved.stat().st_size > _MAX_INTENT:
        fail("the intent file is too long")
    return resolved.read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------- commands


def cmd_preflight(args: argparse.Namespace) -> None:
    del args
    refuse_if_stopped()
    policy()
    if (active := state.active_run()) is not None:
        fail(f"run {active.get('run')} is still active; finish or abort it first")
    if git("status", "--porcelain"):
        fail("the working tree is not clean; commit or stash your changes first")
    print("ok: no stop file, no active run, clean working tree")


def cmd_new(args: argparse.Namespace) -> None:
    cmd_preflight(args)
    rules = policy()
    if not _SLUG.fullmatch(args.slug) or len(args.slug) > 48:
        fail("the slug must be lower-case words joined by '-', such as 'fix-login-hint'")
    run = f"{datetime.now(UTC).strftime('%Y%m%d-%H%M')}-{args.slug}"
    folder = run_folder(rules, run)
    if not RUN_ID.fullmatch(run) or folder.exists():
        fail(f"cannot create run {run}")
    intent = read_intent(args.intent_file).strip("\n") + "\n"
    if not intent.strip():
        fail("the intent is empty")
    if len(intent) > _MAX_INTENT:
        fail("the intent is too long")
    if found := public.kinds(intent):
        fail(f"this repository is public: the intent holds {', '.join(found)}", EXIT_PUBLIC)
    # The repository and the place the run will push to are checked before anything is
    # created: a remote that cannot be used stops the run before its branch exists.
    destination = (
        remote_identity() if git_try("config", "--get", "remote.origin.url")[0] == 0 else None
    )
    # The protected branch is fetched by its full name into its full remote-tracking
    # name, and that full name is what the run starts from: a tag or a branch that
    # happens to be called 'origin/main' is never the base, and neither is a
    # remote-tracking ref this fetch did not write.
    tracking = f"refs/remotes/origin/{rules.protected_branch}"
    if not args.no_fetch:
        if destination is None:
            fail("there is no 'origin' to fetch the protected branch from")
        code, _, err = git_try(
            "fetch", "--quiet", "--no-tags", "origin",
            f"+refs/heads/{rules.protected_branch}:{tracking}",
        )  # fmt: skip
        if code != 0:
            fail(f"'{rules.protected_branch}' could not be fetched from origin: {err[:200]}")
    # A run from another start, or without fetching, can be tried out; it is never
    # accepted, because its local evidence compares against another base.
    base_source = (
        FETCHED if not args.start and not args.no_fetch else "given (--start or --no-fetch)"
    )
    start = args.start or tracking
    base = git("rev-parse", "--verify", "--end-of-options", f"{start}^{{commit}}")
    if base_source == FETCHED:
        fetched = git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
        if fetched != base:
            fail("the fetched protected branch and the commit the run would start from differ")
    branch = f"factory/{run}"
    git("switch", "--quiet", "-c", branch, base)
    folder.mkdir(parents=True)
    (folder / "intent.md").write_text(_INTENT_HEAD.format(run=run) + intent, encoding="utf-8")
    data: dict[str, object] = {
        "schema": SCHEMA,
        "run": run,
        "repository": destination[0] if destination else None,
        "destination_sha256": destination_digest(destination[1]) if destination else None,
        "created_at": state.now(),
        "ended_at": None,
        "base_commit": base,
        "base_source": base_source,
        "branch": branch,
        "intent_sha256": hashlib.sha256(intent.encode("utf-8")).hexdigest(),
        "pull_request": None,
        "spec": None,
        "risk": None,
        "rounds": 0,
        "returns": 0,
        "stages": [],
        "gates": [],
        "verify": [],
        "checks": [],
        "decisions": [],
        "reviewed": None,
        "outcome": None,
    }
    save(rules, run, data)
    state.write_active({"run": run, "round": 1, "stage": None})
    commit_records(rules, run, "record the intent")
    print(run)


def approval_evidence(rules: Policy, run: str, round_number: int, data: dict[str, object]) -> str:
    """The digest of what the approver of this round decides on, once there is all of it:
    a verdict, the published work, and a completed poll of its checks for that work."""
    if latest(data, "verify", round_number) is None:
        fail("record the verifier's verdict first ('record-verify')")
    if problems := contract_problems(rules, run, data):
        fail("the contract changed: " + "; ".join(problems))
    refuse_contract_changes(rules, run, data)
    verified = field(latest(data, "verify", round_number), "file_sha256")
    if verified != sha256_of(run_folder(rules, run) / "verify.md"):
        fail("verify.md changed after the verdict was recorded; the approver reads it as recorded")
    number = field(data.get("pull_request"), "number")
    published = data.get("published")
    if isinstance(number, bool) or not isinstance(number, int) or not isinstance(published, dict):
        fail("publish the round first ('publish'), then read its checks ('checks')")
    checks = latest(data, "checks", round_number)
    impl = implementation(rules, run)
    if (
        checks is None
        or "results" not in checks
        or checks.get("error")
        or checks.get("finished") is not True
    ):
        fail(
            "read the checks of the pull request first ('checks'); the approver decides "
            "on a poll that finished, green or not"
        )
    if problem := poll_problem(run, data, round_number):
        fail(problem)
    if (
        checks.get("impl") != impl
        or checks.get("pull_request") != number
        or checks.get("head_commit") != published.get("head")
    ):
        fail(
            "the checks were read for another state of the work or another pull request; "
            "run 'publish' and 'checks' again"
        )
    return evidence_digest(data, round_number, impl)


def poll_problem(run: str, data: dict[str, object], round_number: object) -> str | None:
    """Why the latest recorded poll of the checks is not the one asked for last: a later
    `checks` began and was refused, stopped or is still running; the note of the poll
    asked for last is missing, unreadable or half written; or it names another run."""
    asked = state.last_requested_poll()
    recorded = field(latest(data, "checks", round_number), "poll")
    if asked is None or asked.get("poll") != recorded or asked.get("run") != run:
        return (
            "the poll recorded last is not the one asked for last (the checks were asked "
            "for again, or the note of that request is missing or could not be read); run "
            "'checks' until a poll is recorded"
        )
    # A request whose note could not be written left its mark in the record instead;
    # one written after this poll was noted means a later request, whatever the note
    # still says.
    if asked.get("fallbacks") != fallbacks_in(data):
        return (
            "the checks were asked for again after the poll recorded last, and the note "
            "of that request could not be written; run 'checks' until a poll is recorded"
        )
    return None


def cmd_begin(args: argparse.Namespace) -> None:
    active, rules, run, round_number, data = opened()
    between_stages(active)
    stage, done = str(args.stage), stages_in(data, round_number)
    earlier = [entry.get("stage") for entry in dicts(data, "stages")]
    evidence: str | None = None
    if stage == "approve":
        evidence = approval_evidence(rules, run, round_number, data)
    if stage in done and stage != "spec":
        earlier_stage = last_stage(data, stage, round_number)
        voided = earlier_stage.get("inputs_sha256") is None
        if stage == "verify":
            # The files the verifier was given changed while it read them, and no
            # verdict was recorded: it reads them again.
            again = voided and latest(data, "verify", round_number) is None
        elif stage == "approve":
            # The evidence changed since the approver last saw it, or what it was told
            # the rules would do, or the files it was given changed while it read them:
            # it decides again.
            again = (
                voided
                or earlier_stage.get("evidence_sha256") != evidence
                or earlier_stage.get("rules_shown_sha256")
                != rules_shown(rules, data, round_number, implementation(rules, run))[0]
            )
        else:
            again = False
        if not again:
            fail(f"round {round_number} already had its {stage} stage")
    if stage == "spec":
        if "build" in earlier:
            fail("the spec is settled once a build has begun")
        if earlier.count("spec") >= 2:
            fail("the spec-writer had two attempts; record 'escalate spec-invalid'")
    elif stage == "build":
        spec, path = data.get("spec"), f"{rules.records}{run}/{SPEC_FILE}"
        if not isinstance(spec, dict) or spec.get("high_risk_paths") or spec.get("price_change"):
            fail("no spec has passed 'check-spec' (or the spec needs a person)")
        if spec.get("sha256") != sha256_of(state.ROOT / path):
            fail("the spec changed after 'check-spec'; check it again")
        if git("status", "--porcelain", "--", path) or not git("ls-files", "--", path):
            fail("commit the spec first ('commit')")
        if not isinstance(data.get("contract"), dict):
            # From here on the intent and the spec are the contract: fixed before the
            # builder is handed its prompt, not when its stage ends. It is checked as
            # if already fixed at HEAD, so the spec in HEAD, in the index and in the
            # working tree must be the one 'check-spec' accepted: an index flag that
            # hides a difference from 'git status' does not hide it here.
            head = git("rev-parse", "HEAD")
            probe = {**data, "contract": {"commit": head}}
            if problems := contract_problems(rules, run, probe):
                fail("the contract cannot be fixed: " + "; ".join(problems))
            data["contract"] = {"commit": head, "at": state.now()}
            save(rules, run, data)
        elif problems := contract_problems(rules, run, data):
            # A later round, or a build begun again: the contract fixed then still holds.
            fail("the contract changed: " + "; ".join(problems))
    elif stage == "verify":
        gates = latest(data, "gates", round_number)
        if gates is None or not isinstance(gates.get("gates"), dict):
            fail("run 'gates' first; the verifier reads the diff they write")
        if gates.get("impl") != implementation(rules, run):
            fail("the work changed after the gates ran; run 'gates' again")
        # The verifier reads the spec in the working tree: it must be the contract.
        if problems := contract_problems(rules, run, data):
            fail("the contract changed: " + "; ".join(problems))
        refuse_contract_changes(rules, run, data)
        written = sha256_of(state.run_work(run) / f"round-{round_number}.diff")
        if gates.get("diff_sha256") != written:
            fail("the diff the gates wrote changed; record 'escalate stage-failed'")
    prompt = state.prompt(stage, run, round_number, rules.records, again="spec" in earlier)
    inputs: str | None = None
    shown: str | None = None
    if stage == "approve":
        # The approver's inputs are written before the stage begins, and what it is
        # given is fixed with them.
        shown = write_decision_input(rules, run, data, round_number)
        inputs = approver_inputs(rules, run)
    elif stage == "verify":
        inputs = verifier_inputs(rules, run, round_number)
    if stage in ("verify", "approve") and inputs is None:
        fail(f"a file the {AGENT_OF[stage]} reads is not an ordinary file; nothing was begun")
    active.update(
        {
            "stage": stage,
            "stage_id": f"{stage}-{round_number}-{secrets.token_hex(4)}",
            "stage_started_at": state.now(),
            # The guard lets this stage's agent start with this text and no other.
            "prompt": prompt,
            # What the approver decides on; a decision counts only for exactly this.
            "evidence": evidence,
            "inputs": inputs,
            # What the approver is told the rules will do with each proposal.
            "rules_shown": shown,
        }
    )
    state.write_active(active)
    print(f"Start the {AGENT_OF[stage]} agent with exactly this prompt:\n\n{prompt}")


def cmd_end(args: argparse.Namespace) -> None:
    active, rules, run, round_number, data = opened()
    if active.get("stage") != args.stage:
        fail(f"stage {args.stage} was not begun")
    agent, stage_id = AGENT_OF[args.stage], str(active.get("stage_id"))
    stage: dict[str, object] = {
        "stage": args.stage,
        "agent": agent,
        "round": round_number,
        "stage_id": stage_id,
        "model_configured": configured_model(agent),
        "models_reported": None,
        "tokens": None,
        "cost_usd": None,
        "cost_note": COST_NOTE,
    }
    agents, unreadable = agent_records(run)
    involved = [
        entry for entry in agents if stage_id in (entry.get("stage_id"), entry.get("stopped_in"))
    ]
    finished = [entry for entry in involved if complete(entry, stage_id)]
    stage["agents_captured"] = len(involved)
    if args.stage in ("build", "verify"):
        # A hook record that cannot be read counts as an agent still running; the
        # agents found running are named, so that only a record showing them stopped
        # closes them later.
        took_part = [
            entry
            for entry in agents
            if entry in involved
            or (isinstance(entry.get("stage_ids"), list) and stage_id in entry["stage_ids"])  # type: ignore[operator]
        ]
        known = {
            entry["stage_id"]
            for entry in dicts(data, "stages")
            if isinstance(entry.get("stage_id"), str)
        } | {stage_id}
        took_part += [
            entry
            for entry in unplaced(agents, known)
            if state.ROLES.get(str(entry.get("role"))) == args.stage and entry not in took_part
        ]
        still = open_agents(took_part, None)
        stage["agents_open"] = still
        stage["agents_running"] = len(set(still) | unreadable)
        # The agents whose model is not known: one agent's report does not stand for
        # another's (review 13, finding 4).
        stage["models_unreported"] = unreported(took_part, None)
    timed = [
        entry
        for entry in involved
        if all(is_time(entry.get(key)) for key in ("started_at", "ended_at"))
    ]
    if timed:
        stage["started_at"] = min(str(entry["started_at"]) for entry in timed)
        stage["ended_at"] = max(str(entry["ended_at"]) for entry in timed)
        stage["time_source"] = TIME_SOURCES[0]
        usages = [entry.get("usage") for entry in involved]
        counted = [field(usage, "tokens") for usage in usages]
        # A total only when every agent of the stage finished inside it and reported
        # complete usage: a partial sum would look like a measurement.
        if len(finished) == len(involved) and all(isinstance(c, dict) for c in counted):
            totals = dict.fromkeys(TOKEN_KEYS, 0)
            for count in counted:
                assert isinstance(count, dict)
                for key in TOKEN_KEYS:
                    totals[key] += int(count.get(key, 0))
            stage["tokens"] = totals
        notes = {str(field(usage, "note")) for usage in usages if field(usage, "note")}
        if len(finished) != len(involved):
            notes.add(
                "An agent of this stage did not start and stop inside it, so no total is given."
            )
        stage["tokens_note"] = " ".join(sorted(notes)) or "The hook recorded no usage."
    else:
        stage["started_at"] = str(active.get("stage_started_at"))
        stage["ended_at"] = state.now()
        stage["time_source"] = TIME_SOURCES[1]
        stage["tokens_note"] = (
            "No SubagentStart and SubagentStop record was found for this stage, so no token "
            "count is available."
        )
    # Every model an agent of the stage reported, in this run of it or before it was
    # started again, whether or not it stopped inside the stage and whatever its
    # counts: a model that ran is known whatever happened after.
    models = models_of(involved)
    if models:
        stage["models_reported"] = sorted(models)
    elif involved:
        stage["models_reported"] = []
        stage["models_note"] = "No agent of this stage reported a model in its transcript."
    else:
        stage["models_note"] = "No hook record was found, so no model is known."
    if args.stage in ("verify", "approve"):
        if args.stage == "approve":
            stage["evidence_sha256"] = active.get("evidence")
            stage["rules_shown_sha256"] = active.get("rules_shown")
            now = approver_inputs(rules, run)
        else:
            now = verifier_inputs(rules, run, round_number)
        # The files it was given, if they are still what it was given when it stopped;
        # a change during the stage leaves none, and nothing can rest on the stage.
        given = active.get("inputs")
        same = isinstance(given, str) and given == now
        stage["inputs_sha256"] = given if same else None
        if not same:
            stage["inputs_note"] = f"The files the {agent} reads changed during its stage."
    if args.stage in ("verify", "approve"):
        message = finished[0].get("last_message") if len(finished) == 1 else None
        if len(involved) == 1 and isinstance(message, str) and message.strip():
            write_work(run, f"{stage_id}.message", message)
            stage["result"] = "captured by the SubagentStop hook"
            stage["result_sha256"] = hashlib.sha256(message.encode("utf-8")).hexdigest()
        elif involved:
            stage["result"] = (
                f"{len(involved)} agent(s) touched this stage, and not exactly one started "
                "and stopped inside it with a final message, so none is taken as its result"
            )
        else:
            stage["result"] = "no hook record of this stage"
    entries(data, "stages").append(stage)
    save(rules, run, data)
    for key in ("stage", "stage_id", "stage_started_at", "prompt", "evidence", "inputs"):
        active[key] = None
    state.write_active(active)
    print(f"stage {args.stage} recorded ({stage['started_at']} to {stage['ended_at']})")


def cmd_check_spec(args: argparse.Namespace) -> None:
    del args
    active, rules, run, _, data = opened()
    between_stages(active)
    if "build" in [entry.get("stage") for entry in dicts(data, "stages")]:
        fail("the spec is settled once a build has begun")
    path = run_folder(rules, run) / SPEC_FILE
    work = state.run_work(run)
    work.mkdir(parents=True, exist_ok=True)
    refusal = work / "spec-refused.txt"

    def refuse(reason: str, code: int = 1) -> NoReturn:
        # The spec-writer's second attempt is pointed at this file by its fixed prompt.
        write_work(run, refusal.name, reason + "\n")
        fail(reason, code)

    if not path.is_file() or path.is_symlink():
        refuse(f"{rules.records}{run}/{SPEC_FILE} does not exist")
    # Read once: the bytes scanned and parsed are the bytes whose digest is kept.
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                refuse(f"{rules.records}{run}/{SPEC_FILE} is not an ordinary file")
            raw = handle.read()
    except OSError:
        refuse(f"{rules.records}{run}/{SPEC_FILE} could not be read")
    text = raw.decode("utf-8", errors="replace")
    if found := public.kinds(text):
        refuse(f"this repository is public: the spec holds {', '.join(found)}", EXIT_PUBLIC)
    try:
        spec = parse_spec(text)
    except SpecError as error:
        refuse(f"the spec is not valid: {error}")
    if spec.run != run:
        refuse(f"the spec names run {spec.run}, but the active run is {run}")
    refusal.unlink(missing_ok=True)
    existing = [name for name in git("ls-files", "-z").split("\0") if name]
    high = sorted(
        {
            entry.path
            for allowed in spec.allowed_paths
            for entry in rules.high
            if patterns.reaches(allowed, entry.path, existing)
        }
    )
    data["spec"] = {
        "title": spec.title,
        "price_change": spec.price_change,
        "allowed_paths": list(spec.allowed_paths),
        "high_risk_paths": high,
        "sha256": sha256_bytes(raw),
    }
    save(rules, run, data)
    if high or spec.price_change:
        print("ESCALATE: " + ESCALATIONS["spec-high-risk"])
        for entry in high:
            print(f"  high-risk path in the spec's allowed paths: {entry}")
        if spec.price_change:
            print("  the spec declares a price change")
        raise SystemExit(EXIT_ESCALATE)
    print("ok: the spec is valid and stays clear of the high-risk paths")


def cmd_commit(args: argparse.Namespace) -> None:
    active, rules, run, _, _ = opened()
    # The tool's commits happen between stages; while an agent works, nothing of the
    # run folder is committed on its behalf.
    between_stages(active)
    if not _SUBJECT.fullmatch(args.subject):
        fail("the subject must be 3 to 72 plain characters")
    commit_records(rules, run, args.subject)


def cmd_gates(args: argparse.Namespace) -> None:
    del args
    active, rules, run, round_number, data = opened()
    between_stages(active)
    done = stages_in(data, round_number)
    if "build" not in done:
        fail(f"round {round_number} has no build yet")
    if "verify" in done:
        fail("the verifier already read this round's diff; the gates are not run again")
    settle(rules, run, f"record the build of round {round_number}")
    head, impl, base = (
        git("rev-parse", "HEAD"),
        implementation(rules, run),
        str(data["base_commit"]),
    )
    work = state.run_work(run)
    work.mkdir(parents=True, exist_ok=True)
    invocation = len(entries(data, "gates")) + 1
    output = work / f"gates-{invocation}.json"
    output.unlink(missing_ok=True)
    done_run = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "factory.gates", "local", "--repo", str(state.ROOT),
         "--base", base, "--json", str(output)],
        capture_output=True,
        text=True,
        check=False,
        cwd=state.ROOT,
    )  # fmt: skip
    write_work(run, f"round-{round_number}-gates.txt", done_run.stdout)
    try:
        result = json.loads(output.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        result = None
    problem = None
    if not isinstance(result, dict) or not isinstance(result.get("gates"), dict):
        problem = "the gates wrote no result"
    elif result.get("head_commit") != head or result.get("base_commit") != base:
        problem = "the gates judged other commits than the ones asked for"
    elif done_run.returncode not in (0, 1) or (done_run.returncode == 0) != (
        result.get("passed") is True
    ):
        problem = "the gates' exit status and their written result disagree"
    stamp = {"round": round_number, "at": state.now(), "invocation": invocation, "impl": impl}
    if problem is not None or result is None:
        # An explicit failure, so that an older result of this round cannot stand in.
        entries(data, "gates").append(
            {**stamp, "head_commit": head, "gates": None, "error": problem}
        )
        save(rules, run, data)
        fail(f"{problem}: {done_run.stderr.strip()[:300]}")
    diff = git(
        "diff", "--no-ext-diff", "--no-textconv", "--no-color", f"{base}..HEAD",
        "--", ".", f":(exclude){rules.records}{run}",
    )  # fmt: skip
    diff_file = write_work(run, f"round-{round_number}.diff", diff + "\n")
    result.update({**stamp, "diff_sha256": sha256_of(diff_file)})
    entries(data, "gates").append(result)
    risk = field(field(field(result.get("gates"), "risk"), "data"), "level")
    data["risk"] = risk if isinstance(risk, str) else data.get("risk")
    save(rules, run, data)
    print(done_run.stdout.rstrip())
    print(f"\nDiff for the verifier: factory/.work/{run}/round-{round_number}.diff")


def cmd_record_verify(args: argparse.Namespace) -> None:
    del args
    active, rules, run, round_number, data = opened()
    between_stages(active)
    stage = last_stage(data, "verify", round_number)
    if latest(data, "verify", round_number) is not None:
        fail(f"round {round_number} already has its verdict")
    gates, impl = latest(data, "gates", round_number), implementation(rules, run)
    diff_sha = sha256_of(state.run_work(run) / f"round-{round_number}.diff")
    if gates is None or gates.get("impl") != impl or gates.get("diff_sha256") != diff_sha:
        fail(
            "the work or the diff changed after the gates ran, so the verifier read "
            "something else than what is committed; record 'escalate stage-failed'"
        )
    if problems := contract_problems(rules, run, data):
        fail("the contract changed: " + "; ".join(problems))
    refuse_contract_changes(rules, run, data)
    inputs = stage.get("inputs_sha256")
    if not isinstance(inputs, str) or inputs != verifier_inputs(rules, run, round_number):
        fail(
            "the spec or the diff the verifier was given changed after it was given them: "
            "nothing is recorded. Run 'begin verify' again."
        )
    message, source, eligible = stage_result(run, stage)
    verdict = keyword(message, "VERDICT", VERDICTS) or "unreadable"
    path = run_folder(rules, run) / "verify.md"
    earlier = dicts(data, "verify")
    written = append_record(
        path,
        f"# Verification of run {run}\n\n"
        "The verifier's final message for each round, word for word, except that "
        "anything shaped like a contact detail or a credential is replaced with "
        "[removed] and a message is cut at 20,000 characters. The verifier starts "
        "from the spec and the diff only.\n",
        f"\n## Round {round_number}: {verdict}\n\n"
        f"Recorded at {state.now()}; {source}.\n\n"
        + public.redact(message.strip())[:_MAX_MESSAGE]
        + "\n",
        prior=last_file_digest(earlier),
    )
    if verifier_inputs(rules, run, round_number) != inputs:
        fail("the files the verifier was given changed while the verdict was written")
    entries(data, "verify").append(
        {
            "round": round_number,
            "at": state.now(),
            "verdict": verdict,
            "source": source,
            "eligible": eligible,
            "stage_id": stage.get("stage_id"),
            "result_sha256": stage.get("result_sha256") if eligible else None,
            "impl": impl,
            "diff_sha256": diff_sha,
            "inputs_sha256": inputs,
            # verify.md as this verdict left it; the approver reads exactly this.
            "file_sha256": written,
        }
    )
    save(rules, run, data)
    print(
        f"verdict recorded: {verdict}"
        + ("" if eligible else " (it does not count: " + source + ")")
    )


def cmd_publish(args: argparse.Namespace) -> None:
    del args
    active, rules, run, round_number, data = opened()
    between_stages(active)
    if latest(data, "verify", round_number) is None:
        fail("record the verifier's verdict first ('record-verify'); the run is published after it")
    branch = str(data["branch"])
    slug, _ = checked_destination(data)
    if git("rev-parse", "--abbrev-ref", "HEAD") != branch:
        fail(f"the current branch is not {branch}")
    if git("status", "--porcelain", "--", ".", f":(exclude){rules.records}{run}"):
        fail("the working tree holds uncommitted work; nothing is published")
    if problems := publication_problems(rules, run, data):
        # Nothing leaves the machine that the gates and the verifier did not see.
        fail(
            "nothing is published: " + "; ".join(problems) + ". Record 'escalate "
            "stage-failed' (the record then stays local) or run the round again."
        )
    # Whatever the checks said before, they were about another publication.
    entries(data, "checks").append(
        {"round": round_number, "at": state.now(), "passed": False, "error": "published again"}
    )
    save(rules, run, data)
    commit_records(rules, run, f"record round {round_number}")
    # Resolved once: the commit checked here is the commit pushed, even if HEAD moves
    # while this command runs.
    head = git("rev-parse", "HEAD")
    if problems := (
        publication_problems(rules, run, data, head)
        + evidence_problems(rules, run, data, head)
        + evidence_history_problems(rules, run, data, head)
    ):
        fail("nothing is published: " + "; ".join(problems))
    # Recorded before the push: closing the run later must know which commit the branch
    # on origin may hold, even if this command stops right after the push.
    data["published"] = {"branch": branch, "head": head, "at": state.now(), "confirmed_at": None}
    save(rules, run, data)
    push_exact(data, branch, head)
    # Confirmed only once origin holds the commit: a push that failed, or one that never
    # ran, leaves a publication that closing the run does not build on.
    data["published"] = {**data["published"], "confirmed_at": state.now()}  # type: ignore[dict-item]
    save(rules, run, data)
    known = field(data.get("pull_request"), "number")
    if known is not None:
        found = gh_api(f"repos/{slug}/pulls/{known}")
    else:
        owner = slug.split("/")[0]
        listed = gh_api(f"repos/{slug}/pulls?state=open&head={owner}:{branch}&per_page=100")
        if not isinstance(listed, list) or len(listed) > 1:
            fail("the open pull requests of this branch could not be told apart")
        if listed:
            found = listed[0]
        else:
            spec = data.get("spec")
            found = gh_api(
                f"repos/{slug}/pulls",
                "-f", f"title=Factory run {run}: {field(spec, 'title') or 'see the spec'}",
                "-f", f"head={branch}",
                "-f", f"base={rules.protected_branch}",
                "-f", f"body={pull_request_body(rules, run, data)}",
            )  # fmt: skip
    problem = pull_request_problem(
        found,
        slug=slug,
        branch=branch,
        base=rules.protected_branch,
        head=head,
        number=known if isinstance(known, int) else None,
    )
    if problem is not None or not isinstance(found, dict):
        fail(f"the pull request is not this run's: {problem}")
    data["pull_request"] = {
        "number": found["number"],
        "url": found.get("html_url"),
        "repository": slug,
    }
    save(rules, run, data)
    print(f"pushed {branch} at {head}; pull request: {data['pull_request']}")


def pull_request_body(rules: Policy, run: str, data: dict[str, object]) -> str:
    spec = data.get("spec")
    return (
        "This pull request was produced by the agent factory from a written intent.\n\n"
        f"- Run: `{run}`; records in `{rules.records}{run}/`\n"
        f"- Spec: `{rules.records}{run}/spec.md`\n"
        f"- Price change declared: {'yes' if field(spec, 'price_change') else 'no'}\n"
        f"- Risk by path (local gates): {data.get('risk')}\n\n"
        "The verifier's findings are in `verify.md` and the decision in `decision.md` of the "
        "run folder. The factory only records a recommendation; a person merges.\n"
    )


def check_runs(slug: str, commit: str) -> tuple[list[dict[str, object]], bool]:
    """Every check run GitHub lists for a commit, once each, and whether the list is
    complete: as many different runs as GitHub says there are."""
    runs: dict[object, dict[str, object]] = {}
    totals: list[object] = []
    malformed = False
    for page in range(1, _MAX_CHECK_PAGES + 1):
        listed = gh_api(f"repos/{slug}/commits/{commit}/check-runs?per_page=100&page={page}")
        batch = field(listed, "check_runs")
        if not isinstance(batch, list):
            fail("the check runs could not be read")
        for item in batch:
            identity = field(item, "id")
            if _positive(identity) is None or identity in runs:
                # A run that cannot be told apart from another, or one listed twice
                # (the same id with the same or another state), is never counted.
                malformed = True
                continue
            runs[identity] = item
        totals.append(field(listed, "total_count"))
        if len(batch) < 100:
            break
    # Every page must give the same total: a list that changed while it was read is not
    # one list.
    total = (
        totals[0] if totals and all(_api_count(each) and each == totals[0] for each in totals)
        else None
    )  # fmt: skip
    complete = not malformed and _api_count(total) and total == len(runs)
    return list(runs.values()), complete


def _positive(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def workflow_runs(
    slug: str,
    workflow: str,
    event: str,
    head: str,
    number: int,
    branch: str,
    base: str,
    base_sha: str,
) -> tuple[list[dict[str, object]], str | None]:
    """The runs of one required workflow that belong to pull request `number` at `head`,
    from the one event the policy names for it, and why the list cannot be trusted, if
    it cannot.

    A `pull_request` run is for the pull request's head, on the run's branch, and lists
    the pull request it ran for, from that branch into the protected one; every entry
    for that number must say so. A run at that head and branch that names this number
    without its branches, or names no pull request at all, may be one of them and
    cannot be told apart: the list is not trusted. A `pull_request_target` run is for
    the protected branch; its run name ends with the number of the pull request, the
    head it judged and the base it judged it against, which must be the base the
    pull request has now. A run of another event, of another workflow file, or for
    another pull request at the same commit is not one of them.
    """
    path = f".github/workflows/{workflow}"
    if event == "pull_request":
        listed = gh_api(
            f"repos/{slug}/actions/workflows/{workflow}/runs?head_sha={head}&per_page=100"
        )
    else:
        listed = gh_api(
            f"repos/{slug}/actions/workflows/{workflow}/runs?event={event}&per_page=100"
        )
    found: list[dict[str, object]] = []
    unreadable: list[dict[str, object]] = []
    unclear: str | None = None
    runs = field(listed, "workflow_runs")
    # The listing is read as a whole before any run is passed over: an entry that is not
    # a run cannot be passed over for what it does not say.
    if not isinstance(runs, list) or any(not isinstance(item, dict) for item in runs):
        return [], "the list of this workflow's runs holds an entry that is not a run"
    # Before any entry is passed over as another pull request's or another branch's: one
    # run listed twice (one id, perhaps as two attempts that say different things), or
    # two runs with one number, is a list that does not hold together.
    run_ids = [_positive(item.get("id")) for item in runs]
    run_numbers = [_positive(item.get("run_number")) for item in runs]
    for listed_ids in (run_ids, run_numbers):
        known = [each for each in listed_ids if each is not None]
        if len(set(known)) != len(known):
            return [], "the list of this workflow's runs gives one run id or run number twice"
    for item in runs:
        # A run is passed over only for what it says; a run that does not say which
        # event, workflow file, commit or branch it ran for cannot be passed over.
        item_event, item_path = item.get("event"), item.get("path")
        if not usable_ref(item_event) or not usable_ref(item_path):
            unclear = "a run of this workflow does not say which event or workflow file it ran"
            continue
        assert isinstance(item_path, str)
        if item_event != event or item_path.split("@")[0] != path:
            continue
        if event == "pull_request":
            sha, ref = item.get("head_sha"), item.get("head_branch")
            if not isinstance(sha, str) or not COMMIT_ID.fullmatch(sha) or not branch_ref(ref):
                unclear = "a run of this workflow does not say which commit and branch it ran for"
                continue
            if sha != head:
                # The list was asked for this commit only.
                unclear = "a run listed for this commit says it ran for another commit"
                continue
            if ref != branch:
                # Another pull request's run at the same commit, unless it names this
                # one: then what it says of itself does not hold together.
                if _may_name(item, number):
                    unclear = "a run names this pull request but says it ran on another branch"
                continue
            ours, problem = _pull_request_run(item, number, branch, base)
        else:
            title = item.get("display_title")
            if not isinstance(title, str) or ANCHOR_TITLE.fullmatch(title) is None:
                listed_for = item.get("head_branch")
                if not (branch_ref(listed_for) and listed_for != base):
                    # It may be an anchor run for this pull request; whether it matters
                    # depends on the runs that can be read (below).
                    unreadable.append(item)
                continue
            ours, problem = _target_run(item, number, head, base, base_sha)
        if problem:
            unclear = problem
        elif ours:
            found.append(item)
    if unreadable and unclear is None:
        # A run whose name cannot be read is never passed over for one that reads well
        # unless it is older: one with the same run number (another attempt of the same
        # run, or a listing that disagrees with itself) or a newer one leaves the
        # workflow unresolved, and so does one that shares a run id with a run found.
        numbers = [_positive(item.get("run_number")) for item in found]
        newest = max((n for n in numbers if n is not None), default=0)
        ids = {item.get("id") for item in found}
        if any(
            (_positive(item.get("run_number")) or newest + 1) >= newest
            or not _positive(item.get("id"))
            or item.get("id") in ids
            for item in unreadable
        ):
            unclear = (
                "an anchor run that may be as new as the runs found, or is one of them, has "
                "a name that cannot be read as one"
            )
    return found, unclear


def _may_name(item: dict[str, object], number: int) -> bool:
    """Whether a run's list of pull requests names `number`, or cannot be read well
    enough to tell that it does not."""
    listed = item.get("pull_requests")
    if listed is None:
        return False
    if not isinstance(listed, list):
        return True
    return any(
        not isinstance(entry, dict)
        or _positive(entry.get("number")) is None
        or entry.get("number") == number
        for entry in listed
    )


def usable_ref(value: object) -> bool:
    """An event name or workflow path as the API gives it: a string without whitespace."""
    return isinstance(value, str) and re.fullmatch(r"\S+", value) is not None


_BRANCH_PART = re.compile(r"[^\x00-\x20\x7f~^:?*\[\\]+")


def branch_ref(value: object) -> bool:
    """A branch name Git accepts (the rules of `git check-ref-format --branch`, read
    here without Git): no space or control character, none of `~^:?*[\\`, no `..` and
    no `@{`, not `@` and not `HEAD`, no empty part between slashes, no part that begins
    with a dot or ends with `.lock`, and no dot or slash at the end. A name that breaks
    them is not a branch: a run that gives one does not say which branch it ran on."""
    if not isinstance(value, str) or value in ("", "@", "HEAD") or len(value) > 255:
        return False
    if ".." in value or "@{" in value or value.endswith((".", "/")) or value.startswith("-"):
        return False
    return all(
        _BRANCH_PART.fullmatch(part) is not None
        and not part.startswith(".")
        and not part.endswith(".lock")
        for part in value.split("/")
    )


ANCHOR_TITLE = re.compile(r"factory-anchor ([1-9][0-9]*) ([0-9a-f]{40}) (\S+) ([0-9a-f]{40})")


def _pull_request_run(
    item: dict[str, object], number: int, branch: str, base: str
) -> tuple[bool, str | None]:
    """Whether a `pull_request` run at this head and branch is one for this pull request,
    and why that cannot be told. It is left out only when every pull request it lists is
    well formed (an object with a whole number), and this one is either not among them
    or named once with both branches readable and another base (a run from before a
    retarget). Named once from this branch into the protected one, it is this pull
    request's; named twice, or with a branch that cannot be read, it cannot be told."""
    listed = item.get("pull_requests")
    if (
        not isinstance(listed, list)
        or not listed
        or any(
            not isinstance(pull, dict) or _positive(pull.get("number")) is None for pull in listed
        )
    ):
        return False, "a run at this head does not say clearly which pull request it ran for"
    associated = [pull for pull in listed if pull.get("number") == number]
    if not associated:
        return False, None
    head_ref, base_ref = (
        field(field(associated[0], "head"), "ref"),
        field(field(associated[0], "base"), "ref"),
    )
    if len(associated) != 1 or not branch_ref(head_ref) or not branch_ref(base_ref):
        return False, "a run at this head names this pull request twice, or without its branches"
    named_head = field(field(associated[0], "head"), "sha")
    if named_head is not None and named_head != item.get("head_sha"):
        # The run is at this head, yet names this pull request at another commit: the
        # two do not agree, and neither is taken.
        return False, "a run at this head names this pull request at another commit"
    if head_ref != branch:
        # The run is at this head on this branch, yet names this pull request with
        # another head branch: the two do not agree, and neither is taken.
        return False, (
            "a run at this head and branch names this pull request with another head branch"
        )
    # The same head into another base: a run from before the pull request was retargeted.
    return base_ref == base, None


def _target_run(
    item: dict[str, object], number: int, head: str, base: str, base_sha: str
) -> tuple[bool, str | None]:
    """Whether a `pull_request_target` run is the anchor for this pull request, head and
    base, and why that cannot be told. Its whole run name must read `factory-anchor
    <number> <head> <base branch> <base commit>`, and the run must be listed for the
    protected branch. A run whose name gives another pull request or another head, or
    this head against an older base commit, is another run. A run whose name cannot be
    read at all is weighed by `workflow_runs`: it is never passed over for an older run
    that reads well."""
    title = item.get("display_title")
    parsed = ANCHOR_TITLE.fullmatch(title) if isinstance(title, str) else None
    if parsed is None:
        return False, "an anchor run has a name that cannot be read as one"
    named, judged, ref, judged_base = parsed.groups()
    if not branch_ref(ref):
        return False, "an anchor run's name gives a base branch that is not a branch name"
    if named != str(number) or judged != head:
        return False, None
    if judged_base != base_sha:
        return False, None
    # The name is written by the trusted workflow from its event; the branch the run is
    # listed for is GitHub's own field. Both must name the protected branch: a run is
    # counted only where the two agree.
    if ref == base and item.get("head_branch") == base:
        return True, None
    return False, (
        "an anchor run for this pull request and head names another base branch, or is "
        "not listed for the protected branch"
    )


def newest_run(runs: list[dict[str, object]]) -> dict[str, object] | None:
    """The newest of a workflow's runs, by run number, or None when that cannot be told:
    a run without a whole id, number or attempt, or two runs with one id or one
    number."""
    keys = [
        (
            _positive(item.get("run_number")),
            _positive(item.get("id")),
            _positive(item.get("run_attempt")),
        )
        for item in runs
    ]
    if (
        any(None in key for key in keys)
        or len({key[1] for key in keys}) != len(keys)
        or len({key[0] for key in keys}) != len(keys)
    ):
        return None
    return max(runs, key=lambda item: item["run_number"])  # type: ignore[arg-type,return-value]


def run_state(run: dict[str, object] | None) -> tuple[object, ...] | None:
    """What of a selected run must read the same twice in one poll, the commit it ran
    at included."""
    if run is None:
        return None
    return tuple(
        run.get(key)
        for key in ("id", "run_number", "run_attempt", "head_sha", "status", "conclusion")
    )


def resolve_workflow(
    slug: str,
    workflow: str,
    event: str,
    head: str,
    number: int,
    branch: str,
    base: str,
    base_sha: str,
) -> dict[str, object] | None:
    """The newest run of a required workflow for this pull request and head, with the
    jobs of its current attempt, or None when there is none yet.

    Every required job of the workflow is read from this one run and this one attempt:
    jobs of different runs are never combined. A run or a job whose identity is not
    what it should be makes the whole workflow `ambiguous`, which never counts as
    success.
    """
    runs, unclear = workflow_runs(slug, workflow, event, head, number, branch, base, base_sha)
    if not runs and unclear is None:
        return None
    newest = newest_run(runs) if unclear is None else None
    if newest is None:
        return {
            "workflow": workflow,
            "run": None,
            "attempt": None,
            "event": event,
            "state": None,
            "ambiguous": unclear
            or "its runs cannot be ordered (an id, number or attempt is missing or repeated)",
            "jobs": [],
        }
    run_id, attempt = _positive(newest.get("id")), _positive(newest.get("run_attempt"))
    identity: dict[str, object] = {
        "workflow": workflow,
        "run": run_id,
        "attempt": attempt,
        "event": event,
        "run_status": newest.get("status"),
        "run_conclusion": newest.get("conclusion"),
        "head_sha": newest.get("head_sha"),
        "state": run_state(newest),
    }
    if run_id is None or attempt is None:
        return {**identity, "ambiguous": "the run has no id or attempt", "jobs": []}
    run_head = newest.get("head_sha")
    if not isinstance(run_head, str) or not COMMIT_ID.fullmatch(run_head):
        # Its jobs are held to the commit it gives; a run that gives none holds them
        # to nothing.
        return {**identity, "ambiguous": "the run does not say which commit it ran at", "jobs": []}
    jobs, problem = attempt_jobs(slug, run_id, attempt, run_head)
    if problem:
        return {**identity, "ambiguous": problem, "jobs": []}
    return {**identity, "jobs": jobs, "jobs_state": jobs_state(jobs)}


def attempt_jobs(
    slug: str, run_id: int, attempt: int, run_head: object
) -> tuple[list[dict[str, object]], str | None]:
    """The jobs of one attempt of one run, and why they cannot be used, if they cannot.
    A job that names a commit must name the commit its run gives."""
    listed = gh_api(f"repos/{slug}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
    raw = field(listed, "jobs")
    # The listing is read as a whole: an entry that is not a job is not dropped before
    # the jobs are counted.
    if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
        return [], "the list of the attempt's jobs holds an entry that is not a job"
    jobs: list[dict[str, object]] = raw
    total = field(listed, "total_count")
    if not _api_count(total) or total != len(jobs):
        return [], "the jobs could not be read completely"
    if any(
        _positive(item.get("run_id")) != run_id or _positive(item.get("run_attempt")) != attempt
        for item in jobs
    ):
        return [], "a job belongs to another run or attempt"
    if any(item.get("head_sha") is not None and item.get("head_sha") != run_head for item in jobs):
        return [], "a job names another commit than its run"
    ids = [_positive(item.get("id")) for item in jobs]
    if None in ids or len(set(ids)) != len(ids):
        return [], "a job has no whole id, or two jobs share one"
    # Every job, not only the required ones (review 13, finding 7): one without a name
    # or a status, or one that completed without a conclusion the API defines, is not a
    # job this listing can be read with.
    if any(not _readable_job(item) for item in jobs):
        return [], "a job has no name or status, or ended without a known conclusion"
    return jobs, None


def _readable_job(item: dict[str, object]) -> bool:
    """Whether a listed job has a name and a status, each text that is not blank, and a
    completed one a conclusion, as text, that the API defines for a job (review 14,
    finding 7: a status of blanks counted, and a conclusion that was a list or an object
    raised)."""
    name, status = item.get("name"), item.get("status")
    if not (isinstance(name, str) and name.strip() and isinstance(status, str) and status.strip()):
        return False
    conclusion = item.get("conclusion")
    return status != "completed" or (isinstance(conclusion, str) and conclusion in CONCLUSIONS)


def jobs_state(jobs: list[dict[str, object]]) -> list[list[str]]:
    """What of an attempt's jobs must read the same twice in one poll."""
    return sorted(
        [str(item.get(key)) for key in ("id", "name", "status", "conclusion")] for item in jobs
    )


def required_jobs(
    rules: Policy, resolved: dict[str, dict[str, object] | None]
) -> dict[str, dict[str, object] | None]:
    """For each required check, its job in the one run resolved for its workflow."""
    jobs: dict[str, dict[str, object] | None] = {}
    for check in rules.required_checks:
        workflow, name = check.split("/", 1)
        run = resolved.get(workflow)
        if run is None:
            jobs[check] = None
            continue
        identity = {key: run.get(key) for key in ("workflow", "run", "attempt", "event")}
        matched = [item for item in dicts(run, "jobs") if item.get("name") == name]
        if run.get("ambiguous") or len(matched) > 1:
            # Evidence that cannot be resolved is not a result: the poll is not finished,
            # so it neither passes nor lets the approver return the change on it.
            reason = run.get("ambiguous") or "two jobs have this name"
            jobs[check] = {**identity, "status": f"ambiguous: {reason}", "conclusion": None}
        elif not matched:
            jobs[check] = None
        else:
            jobs[check] = {
                **identity,
                "job": matched[0].get("id"),
                "status": matched[0].get("status"),
                "conclusion": matched[0].get("conclusion"),
                "run_status": run.get("run_status"),
                "run_conclusion": run.get("run_conclusion"),
            }
    return jobs


def read_checks(rules: Policy, slug: str, branch: str, head: str, number: int) -> dict[str, object]:
    """One poll: the pull request, each required workflow's run once, the commit's check
    runs and statuses, then the pull request and the runs once more. If anything moved
    while it was read, the poll is not finished and says so."""

    def pull_request_now() -> tuple[str | None, object]:
        found = gh_api(f"repos/{slug}/pulls/{number}")
        problem = pull_request_problem(
            found, slug=slug, branch=branch, base=rules.protected_branch, head=head, number=number
        )
        return problem, field(field(found, "base"), "sha")

    problem, base_then = pull_request_now()
    if problem:
        return {"refused": f"the pull request is not at the local commit ({problem})"}
    if not isinstance(base_then, str) or not re.fullmatch(r"[0-9a-f]{40}", base_then):
        return {"refused": "the pull request's base commit could not be read"}
    protected = rules.protected_branch
    workflows = sorted({check.split("/", 1)[0] for check in rules.required_checks})
    resolved = {
        workflow: resolve_workflow(
            slug, workflow, rules.event_of(workflow), head, number, branch, protected, base_then
        )
        for workflow in workflows
    }
    # A run or a job is one thing in the whole poll: an id that two workflows share
    # makes both unclear.
    seen_runs: dict[object, list[str]] = {}
    seen_jobs: dict[object, list[str]] = {}
    for workflow, run in resolved.items():
        if run is None:
            continue
        if run.get("run") is not None:
            seen_runs.setdefault(run.get("run"), []).append(workflow)
        for job in dicts(run, "jobs"):
            seen_jobs.setdefault(job.get("id"), []).append(workflow)
    shared = {
        workflow
        for owners in [*seen_runs.values(), *seen_jobs.values()]
        if len(set(owners)) > 1
        for workflow in owners
    }
    for workflow in shared:
        run = resolved[workflow]
        if run is not None:
            run.update(ambiguous="a run or a job id is shared with another workflow", jobs=[])
    runs, complete = check_runs(slug, head)
    statuses = commit_statuses(slug, head)
    judged = judge_checks(
        rules.required_checks, required_jobs(rules, resolved), runs, statuses, complete=complete
    )
    moved: list[str] = []
    for workflow in workflows:
        before = resolved[workflow]
        again, unclear = workflow_runs(
            slug, workflow, rules.event_of(workflow), head, number, branch, protected, base_then
        )
        # The selected run must read the same again: its id, number, attempt, status and
        # conclusion. Runs that cannot be ordered, or are unclear, read as no state.
        if not again and unclear is None:
            now: object = None
        else:
            now = run_state(newest_run(again) if unclear is None else None)
        then = before.get("state") if before else None
        if now != then:
            moved.append(f"{workflow} (its run read differently the second time)")
        elif before is not None and before.get("jobs_state") is not None:
            # The jobs of the selected attempt, read again: a job that changed between
            # the two reads leaves what was judged unsure.
            run_id, attempt = _positive(before.get("run")), _positive(before.get("attempt"))
            jobs_again, problem_again = (
                attempt_jobs(slug, run_id, attempt, before.get("head_sha"))
                if run_id is not None and attempt is not None
                else ([], "the run has no id or attempt")
            )
            if problem_again or jobs_state(jobs_again) != before.get("jobs_state"):
                moved.append(f"{workflow} (its jobs read differently the second time)")
    problem, base_now = pull_request_now()
    if problem:
        moved.append(f"the pull request ({problem})")
    elif base_now != base_then:
        moved.append(f"the base branch (from {base_then[:12]} to {str(base_now)[:12]})")
    judged["base_commit"] = base_then
    if moved:
        earlier = judged["failed"]
        judged.update(
            finished=False,
            passed=False,
            failed=[
                *(earlier if isinstance(earlier, list) else []),
                *(f"changed while read: {item}" for item in moved),
            ],
        )
    return judged


MAX_STATUS_PAGES = 10


def commit_statuses(slug: str, head: str) -> object:
    """The commit's combined status with every status it counts, read page by page. When
    the pages do not add up to the count the first one gives, what was read is returned
    as it is, and the judge holds it as not listed completely."""
    first = gh_api(f"repos/{slug}/commits/{head}/status?per_page=100&page=1")
    listed, count = field(first, "statuses"), field(first, "total_count")
    if not isinstance(first, dict) or not isinstance(listed, list) or not _api_count(count):
        return first
    collected = list(listed)
    batch: object = listed
    page = 1
    # Every page must be about the commit asked for, where it names one.
    agree = _about(first, head)
    # A page shorter than a full one is the last.
    while (
        len(collected) < count
        and isinstance(batch, list)
        and len(batch) == 100
        and page < MAX_STATUS_PAGES
    ):
        page += 1
        more = gh_api(f"repos/{slug}/commits/{head}/status?per_page=100&page={page}")
        batch = field(more, "statuses")
        if not isinstance(batch, list) or not batch:
            break
        # Every page must give the same count and the same combined state, for the same
        # commit: an answer that changed while it was read is not one answer.
        more_count = field(more, "total_count")
        if (
            not _api_count(more_count)
            or more_count != count
            or field(more, "state") != field(first, "state")
            or not _about(more, head)
        ):
            agree = False
            break
        collected.extend(batch)
    # A status that names a commit must name the one asked for.
    if any(not _about(status, head) for status in collected):
        agree = False
    return {**first, "statuses": collected, "pages_agree": agree}


def _api_count(value: object) -> TypeGuard[int]:
    """A count as the API gives one: a whole number of the integer type, not a
    boolean, not a float that equals one, and not negative."""
    return type(value) is int and value >= 0


def _about(answer: object, head: str) -> bool:
    """An answer that names a commit (`sha`) names `head`; one that names none is taken
    as an answer for the commit it was asked for."""
    if not isinstance(answer, dict) or "sha" not in answer:
        return True
    return answer.get("sha") == head


# Where run records are kept when the policy names no other folder.
DEFAULT_RECORDS = "factory/runs/"


def fallback_record_folders() -> list[Path]:
    """The folders a run's record may be in, found without relying on the working
    policy: the folder it names, the folder the committed policy names, and the default.
    A policy that is missing or cannot be read names none."""
    names = {DEFAULT_RECORDS}
    # Any failure to read a policy names no folder; it never stops the fallback.
    with contextlib.suppress(Exception):
        if (working := load_policy(state.ROOT)) is not None:
            names.add(working.records)
    committed = git_bytes("show", f"HEAD:{POLICY_PATH}")
    if committed is not None:
        with contextlib.suppress(Exception):
            names.add(parse_policy(committed.decode("utf-8")).records)
    return [state.ROOT / name for name in sorted(names)]


FALLBACK_ERROR = "being read (the note of this request could not be written)"


def fallbacks_in(data: object) -> int | None:
    """How many entries a record holds that `note_poll_in_record` wrote: the requests
    whose note could not be written. None when the record cannot say."""
    checks = field(data, "checks") if isinstance(data, dict) else None
    if checks is None and isinstance(data, dict):
        return 0
    if not isinstance(checks, list):
        return None
    return sum(1 for entry in checks if field(entry, "error") == FALLBACK_ERROR)


def fallbacks_now() -> int | None:
    """`fallbacks_in` for the record of the run the marker names, read before a new poll
    is noted (the note keeps the count): an entry added after it shows that a later
    request could not note itself. None when the run or its record cannot be read.

    Read without the record lock, before anything can refuse the command: the record is
    only counted here, never written, and every write replaces it as a whole, so the
    count is of one version of it."""
    with contextlib.suppress(Exception):
        active = state.active_run()
        run = active.get("run") if active else None
        if not isinstance(run, str) or not RUN_ID.fullmatch(run):
            return None
        working = load_policy(state.ROOT)
        folder = working.records if working is not None else DEFAULT_RECORDS
        path = state.ROOT / folder / run / RUN_FILE
        if path.is_symlink() or not path.is_file():
            return None
        data, unreadable = parse_record(path.read_bytes())
        return None if unreadable else fallbacks_in(data)
    return None


def note_poll_in_record(poll: str) -> None:
    """The record says that the checks are being read, written when the note of this
    poll could be neither removed nor written over, and before the stop file, the
    policy or anything else can refuse the command. It only takes the standing away
    from an earlier poll, so it is written even while factory/STOP exists.

    The record is found without the policy and without trusting the marker: the run the
    marker names, and every open run (no outcome yet) in the folders
    `fallback_record_folders` gives, whatever the marker says. Writing the entry into
    more than one open run only takes standing away. Each candidate is tried on its
    own: one that cannot be read or written does not stop the others. The entry goes
    into the round the record itself is in (one more than its returns), not the round
    the marker names. A record is written only under the record lock: when the lock
    cannot be taken, nothing is written, and the earlier poll stands (the limit the
    README names)."""
    try:
        LOCK.acquire()
    except OSError:
        return
    active = state.active_run()
    named = active.get("run") if active else None
    marked = named if isinstance(named, str) and RUN_ID.fullmatch(named) else None
    paths: dict[Path, None] = {}
    for folder in fallback_record_folders():
        if marked is not None:
            paths[folder / marked / RUN_FILE] = None
        try:
            run_dirs = sorted(folder.iterdir()) if folder.is_dir() else []
        except (OSError, ValueError):
            continue
        for run_dir in run_dirs:
            with contextlib.suppress(OSError, ValueError):
                if RUN_ID.fullmatch(run_dir.name) and not run_dir.is_symlink():
                    paths[run_dir / RUN_FILE] = None
    for path in paths:
        with contextlib.suppress(Exception):
            _note_poll_in(path, poll)


def _note_poll_in(path: Path, poll: str) -> None:
    """Add the "being read" entry of `poll` to one open record, in its own round."""
    if path.is_symlink() or not path.is_file():
        return
    data, unreadable = load_record(path)
    if unreadable or not isinstance(data, dict) or data.get("outcome") is not None:
        return
    returns, rounds = data.get("returns"), data.get("rounds")
    round_number = 1
    if isinstance(returns, int) and not isinstance(returns, bool) and returns >= 0:
        round_number = returns + 1
    elif isinstance(rounds, int) and _whole_number(rounds):
        round_number = rounds
    if not isinstance(data.setdefault("checks", []), list):
        return
    entries(data, "checks").append(
        {
            "round": round_number,
            "at": state.now(),
            "poll": poll,
            "passed": False,
            "error": FALLBACK_ERROR,
        }
    )
    text = json.dumps(data, indent=2) + "\n"
    if parse_record(text.encode("utf-8"))[1] is None:
        state.write_atomically(path, text)


def _whole_number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def request_this_poll() -> tuple[str, OSError | None]:
    """Note a new poll before the record lock, the stop file, the policy or the record is
    read: a poll refused for any reason, the lock included, leaves no earlier poll that
    counts. The note is written over where it cannot be replaced; where it can be
    neither, the record says so; if that cannot be written either, nothing records the
    request."""
    poll = secrets.token_hex(8)
    try:
        state.request_poll(poll, fallbacks_now())
    except OSError as error:
        note_poll_in_record(poll)
        return poll, error
    return poll, None


def cmd_checks(args: argparse.Namespace) -> None:
    poll, noted = args.requested
    active, rules, run, round_number, data = opened()
    # Before anything can refuse, the latest entry of the round says that the checks are
    # being read: whatever stops this command, an earlier green poll does not stand in
    # for this one.
    entries(data, "checks").append(
        {
            "round": round_number,
            "at": state.now(),
            "poll": poll,
            "passed": False,
            "error": "being read",
        }
    )
    save(rules, run, data)

    def refuse(reason: str) -> NoReturn:
        # Recorded only while this poll is still the latest of the round, and the run
        # is still open in that round: a closed record is never written again.
        LOCK.acquire()
        fresh = load(rules, run)
        mine = latest(fresh, "checks", round_number)
        now = state.active_run()
        if (
            mine is not None
            and mine.get("poll") == poll
            and fresh.get("outcome") is None
            and now is not None
            and now.get("run") == run
            and now.get("round") == round_number
        ):
            entries(fresh, "checks").append(
                {
                    "round": round_number,
                    "at": state.now(),
                    "poll": poll,
                    "passed": False,
                    "error": reason,
                }
            )
            save(rules, run, fresh)
        fail(reason)

    if noted is not None:
        refuse(f"the request for this poll could not be noted ({noted.strerror}); run it again")
    if active.get("stage") is not None:
        refuse(f"stage {active.get('stage')} has not ended; the checks are read between stages")
    number = field(data.get("pull_request"), "number")
    if isinstance(number, bool) or not isinstance(number, int):
        refuse("the run has no pull request yet; run 'publish' first")
    if git("status", "--porcelain", "--", ".", f":(exclude){rules.records}{run}"):
        refuse("the working tree holds uncommitted work; the checks judge commits")
    if field(data.get("pull_request"), "repository") != data.get("repository"):
        refuse("the pull request was not opened in the run's repository; run 'publish' again")
    slug, branch, head = bound_repository(data), str(data["branch"]), git("rev-parse", "HEAD")
    # GitHub is asked without the lock: another command may run meanwhile, and this one
    # reads the record again before it writes.
    LOCK.release()
    deadline = time.monotonic() + max(args.wait, 0) * 60
    while True:
        judged = read_checks(rules, slug, branch, head, number)
        if "refused" in judged:
            refuse(f"{judged['refused']}; run 'publish' again")
        if judged["finished"] or time.monotonic() >= deadline:
            break
        time.sleep(max(args.interval, 1))
    LOCK.acquire()
    if git("rev-parse", "HEAD") != head:
        refuse("a commit was made while the checks were read; read them again")
    marker_now = state.active_run()
    data = load(rules, run)
    mine = latest(data, "checks", round_number)
    if (
        marker_now is None
        or marker_now.get("run") != run
        or marker_now.get("round") != round_number
        or data.get("outcome") is not None
    ):
        fail("the run moved on while the checks were read; this poll is not recorded")
    if mine is None or mine.get("poll") != poll:
        fail("a newer poll of the checks began while this one ran; this one is not recorded")
    if (size := len(json.dumps(judged, indent=2).encode("utf-8"))) > MAX_POLL_BYTES:
        refuse(
            f"the checks of this commit take {size} bytes to record, more than the "
            f"{MAX_POLL_BYTES} a poll may; a person reads them on GitHub"
        )
    entries(data, "checks").append(
        {
            "round": round_number,
            "at": state.now(),
            "poll": poll,
            "repository": slug,
            "pull_request": number,
            "head_commit": head,
            "impl": implementation(rules, run, head),
            **judged,
        }
    )
    save(rules, run, data)
    for item in judged["results"]:  # type: ignore[attr-defined]
        print(f"{item['result']:12} {item['name']}" + (" (required)" if item["required"] else ""))
    for label in ("missing", "pending", "failed"):
        if judged[label]:
            print(f"{label}: {', '.join(judged[label])}")  # type: ignore[arg-type]
    print("checks: " + ("all green" if judged["passed"] else "not all green, or not finished"))


def rules_shown(
    rules: Policy, data: dict[str, object], round_number: int, impl: str
) -> tuple[str, list[str], list[str]]:
    """What the rules will do with a merge and with a return proposed now, and a digest
    of both. The approver is shown them; its proposal counts only while they hold."""
    merge = merge_blockers(data, round_number, impl, rules.required_checks)
    back = return_blockers(data, round_number, rules.max_returns)
    text = json.dumps({"merge": merge, "return": back}, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest(), merge, back


def write_decision_input(
    rules: Policy, run: str, data: dict[str, object], round_number: int
) -> str:
    """Write the approver's input file; returns the digest of the rule determinations
    it shows."""
    gates, verify = latest(data, "gates", round_number), latest(data, "verify", round_number)
    checks = latest(data, "checks", round_number)
    impl = implementation(rules, run)
    pull = data.get("pull_request")
    lines = [
        f"# Inputs for the decision on run {run}, round {round_number}",
        "",
        f"- Returns used: {data.get('returns')} of {rules.max_returns}",
        f"- Verifier's verdict: {verify.get('verdict') if verify else 'none recorded'}",
        "",
        "## What this decision is about",
        "",
        "Your proposal counts for exactly these; if any of them changes, it is void.",
        "",
        f"- Repository: {data.get('repository')}",
        f"- Pull request: #{field(pull, 'number')} ({field(pull, 'url')})",
        f"- Published commit: {field(data.get('published'), 'head')}",
        f"- Base commit of the run: {data.get('base_commit')}",
        f"- Implementation digest: {impl}",
        f"- Commit the gates judged: {field(gates, 'head_commit')}",
        f"- Poll of the checks: {field(checks, 'poll')}, read for commit "
        f"{field(checks, 'head_commit')} against base commit {field(checks, 'base_commit')}",
        "",
        "## Gates (local run)",
        "",
    ]
    results = gates.get("gates") if gates else None
    for name, result in results.items() if isinstance(results, dict) else []:
        lines.append(f"- {name}: {field(result, 'status')}. {field(result, 'summary')}")
        details = field(result, "details")
        lines += [f"  - {detail}" for detail in (details if isinstance(details, list) else [])]
    if not isinstance(results, dict):
        lines.append("- No gate results were recorded.")
    lines += ["", "## Checks of the pull request", ""]
    if checks:
        lines.append(f"- Finished: {checks.get('finished')}; all green: {checks.get('passed')}")
        for item in dicts(checks, "results"):
            where = (
                f" (run {item.get('run')}, attempt {item.get('attempt')}, job {item.get('job')})"
                if item.get("required") is True
                else ""
            )
            lines.append(f"  - {item.get('name')}: {item.get('result')}{where}")
        for label in ("missing", "pending", "failed"):
            if checks.get(label):
                lines.append(f"  - {label}: {checks.get(label)}")
    else:
        lines.append("- No checks were recorded.")
    shown, merge, back = rules_shown(rules, data, round_number, impl)
    lines += [
        "",
        "## What the record tool will do with your proposal",
        "",
        "It holds the proposal to fixed rules, which can only make it more careful.",
        "",
        "- `merge` "
        + ("stands as things are." if not merge else "will be recorded as `escalate`:"),
        *[f"  - {blocker}" for blocker in merge],
        "- `return` "
        + ("stands as things are." if not back else "will be recorded as `escalate`:"),
        *[f"  - {blocker}" for blocker in back],
        "- `escalate` always stands.",
        "",
        "If what is said here changes before your proposal is recorded (an agent stops or "
        "is started again, a model is reported), the proposal is void and you decide again.",
    ]
    write_work(run, "decision-input.md", "\n".join(lines) + "\n")
    return shown


def set_aside_foreign(
    rules: Policy, run: str, name: str, earlier: Sequence[dict[str, object]]
) -> tuple[str | None, str | None]:
    """A record file (verify.md, decision.md) that does not hold what the tool last
    wrote into it is moved out of the run folder into the run's scratch folder, where it
    is never committed or published; the last committed version is put back when it is
    the one the tool wrote, otherwise the file starts again. Returns what was done (None
    when the file is the tool's own) and the digest the file is left with (None: it does
    not exist). A caller that appends to the file compares it with that digest, not with
    the file read again: text written in between is never taken as the tool's."""
    path = run_folder(rules, run) / name
    prior = last_file_digest(earlier)
    try:
        info: os.stat_result | None = path.lstat()
    except FileNotFoundError:
        info = None
    if (info is None and prior is None) or (
        info is not None
        and stat.S_ISREG(info.st_mode)
        and info.st_nlink == 1
        and sha256_of(path) == prior
    ):
        return None, prior
    said = f"{name} was missing"
    if info is not None:
        aside = state.run_work(run) / f"{name}.set-aside-{state.now().replace(':', '')}"
        aside.parent.mkdir(parents=True, exist_ok=True)
        os.replace(path, aside)
        said = (
            f"{name} did not hold what the record tool last wrote into it; it was moved "
            f"to {aside.relative_to(state.ROOT).as_posix()} and is not part of the record"
        )
    committed = git_bytes("show", f"HEAD:{rules.records}{run}/{name}")
    copy = written_copy(path)
    kept = copy.read_bytes() if copy.is_file() and not copy.is_symlink() else None
    for text, which in ((committed, "the last committed version"), (kept, "the tool's text")):
        if prior is not None and text is not None and sha256_bytes(text) == prior:
            state.write_atomically(path, text.decode("utf-8"))
            return said + f"; {which} was put back.", prior
    return said + "; the file starts again.", None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


EVIDENCE = (("verify.md", "verify"), ("decision.md", "decisions"))


def evidence_problems(
    rules: Policy, run: str, data: dict[str, object], commit: str | None = None
) -> list[str]:
    """Where verify.md and decision.md are not what the record tool last wrote into
    them: in the run folder, or, with `commit`, in that commit. A file the record has no
    entry for must not exist, and one in the folder must be an ordinary file with one
    name."""
    problems: list[str] = []
    for name, key in EVIDENCE:
        expected = last_file_digest(dicts(data, key))
        if commit is None:
            path = run_folder(rules, run) / name
            try:
                info: os.stat_result | None = path.lstat()
            except FileNotFoundError:
                info = None
            if info is not None and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
                problems.append(f"{name} is not an ordinary file of its own")
                continue
            held = sha256_of(path) if info is not None else None
        else:
            stored = git_bytes("show", f"{commit}:{rules.records}{run}/{name}")
            held = sha256_bytes(stored) if stored is not None else None
        if held != expected:
            where = "" if commit is None else f" in commit {commit[:12]}"
            problems.append(f"{name}{where} is not what the record tool last wrote into it")
    return problems


def evidence_history_problems(
    rules: Policy, run: str, data: dict[str, object], end: str
) -> list[str]:
    """Where a commit between the run's base and `end` holds verify.md or decision.md
    as anything but text the record tool wrote. A push sends every commit, not only the
    last, and the repository may be public: each version of the two files in the
    history must be an ordinary file whose digest an entry of the record gives (a
    version that removes the file is allowed). run.json is not checked this way."""
    base = data.get("base_commit")
    if (
        not isinstance(base, str)
        or git_try("cat-file", "-e", f"{base}^{{commit}}")[0]
        or git_try("merge-base", "--is-ancestor", base, end)[0]
    ):
        return [f"the run's base commit does not come before {end[:12]}"]
    problems: list[str] = []
    for name, key in EVIDENCE:
        allowed = {
            digest
            for entry in dicts(data, key)
            if isinstance(digest := entry.get("file_sha256"), str)
        }
        path = f"{rules.records}{run}/{name}"
        for commit in git("rev-list", "--full-history", f"{base}..{end}", "--", path).split():
            listed = git_bytes("ls-tree", "-z", "--full-tree", commit, "--", path)
            if listed is None:
                problems.append(f"{name} in commit {commit[:12]} could not be read")
                break
            if not listed:
                continue  # removed in this commit
            meta = listed.split(b"\t", 1)[0].split(b" ")
            stored = (
                git_bytes("cat-file", "blob", meta[2].decode("ascii", errors="replace"))
                if meta[:2] == [b"100644", b"blob"] and len(meta) == 3
                else None
            )
            if stored is None or sha256_bytes(stored) not in allowed:
                problems.append(
                    f"{name} in commit {commit[:12]} is not text the record tool wrote, "
                    "and a push would publish it"
                )
                break
    return problems


def last_file_digest(earlier: Sequence[dict[str, object]]) -> str | None:
    """The digest the last entry says its record file was left with, or None when there
    is no entry yet. An entry without one makes the file one the tool cannot vouch for."""
    if not earlier:
        return None
    digest = earlier[-1].get("file_sha256")
    return digest if isinstance(digest, str) else "(not recorded)"


def append_decision(
    rules: Policy,
    run: str,
    round_number: object,
    recorded: str,
    body: Sequence[str],
    *,
    prior: str | None,
) -> str:
    """Append a decision to decision.md; returns the digest of the text written."""
    return append_record(
        run_folder(rules, run) / "decision.md",
        f"# Decision on run {run}\n\n"
        "What the approver proposed and what the record tool recorded after holding the "
        "proposal to its rules. `merge` means accepted for merging: a person merges.\n",
        f"\n## Round {round_number}: {recorded}\n\n" + "\n".join(body) + "\n",
        prior=prior,
    )


def cmd_record_decision(args: argparse.Namespace) -> None:
    """Hold the approver's proposal to the rules and record the decision, holding the
    lock of poll requests (`state.poll_lock`) from the look at the latest request until
    the decision is saved: a new poll asked for in between waits for the decision."""
    try:
        lock = state.poll_lock()
        lock.__enter__()
    except OSError as error:
        fail(
            f"the lock of the poll requests could not be taken ({error.strerror}); "
            "no decision was recorded"
        )
    try:
        record_decision(args)
    finally:
        lock.__exit__(None, None, None)


def record_decision(args: argparse.Namespace) -> None:
    del args
    active, rules, run, round_number, data = opened()
    between_stages(active)
    stage = last_stage(data, "approve", round_number)
    if latest(data, "decisions", round_number) is not None:
        fail(f"round {round_number} already has its decision")
    head, impl = git("rev-parse", "HEAD"), implementation(rules, run)
    evidence = evidence_digest(data, round_number, impl)
    if stage.get("evidence_sha256") != evidence:
        fail(
            "the evidence changed after the approver was given it (a new poll of the checks, "
            "a new publication, or a change to the work): nothing is recorded. Run 'checks' "
            "if it is not current, then 'begin approve' again."
        )
    if stage.get("rules_shown_sha256") != rules_shown(rules, data, round_number, impl)[0]:
        fail(
            "what the approver was told the rules would do with its proposal changed after "
            "it was given it (an agent stopped or was started again, a model was reported): "
            "nothing is recorded. Run 'begin approve' again."
        )
    if problem := poll_problem(run, data, round_number):
        fail(problem)
    if problems := contract_problems(rules, run, data):
        fail("the contract changed: " + "; ".join(problems))
    refuse_contract_changes(rules, run, data)
    inputs = stage.get("inputs_sha256")
    if not isinstance(inputs, str) or inputs != approver_inputs(rules, run):
        fail(
            "the files the approver was given (its inputs, the spec or verify.md) changed "
            "after it was given them: nothing is recorded. Run 'begin approve' again."
        )
    message, source, eligible = stage_result(run, stage)
    proposed = keyword(message, "DECISION", DECISIONS)
    independence, _ = model_independence(data, round_number)
    recorded, blockers = decide(
        proposed,
        data=data,
        round_number=round_number,
        impl=impl,
        max_returns=rules.max_returns,
        proposal_eligible=eligible,
        required=rules.required_checks,
    )
    body = [
        f"Recorded at {state.now()} for commit {head}.",
        "",
        f"- Proposed by the approver: {proposed or 'unreadable'} ({source})",
        f"- Recorded: {recorded}",
        f"- Verifier's model against the builders' models: {independence}",
    ]
    body += [f"- Changed by rule: {blocker}" for blocker in blockers]
    body += ["", "### The approver's message", "", public.redact(message.strip())[:_MAX_MESSAGE]]
    written = append_decision(
        rules, run, round_number, recorded, body, prior=last_file_digest(dicts(data, "decisions"))
    )
    if approver_inputs(rules, run) != inputs:
        fail("the files the approver was given changed while the decision was written")
    entries(data, "decisions").append(
        {
            "round": round_number,
            "at": state.now(),
            "proposed": proposed,
            "recorded": recorded,
            "changed_by_rule": blockers,
            "source": source,
            "proposal_eligible": eligible,
            "stage_id": stage.get("stage_id"),
            "result_sha256": stage.get("result_sha256") if eligible else None,
            "evidence_sha256": evidence,
            "inputs_sha256": stage.get("inputs_sha256"),
            "model_independence": independence,
            "head_commit": head,
            "impl": impl,
            "file_sha256": written,
        }
    )
    if recorded == "return":
        returns = data.get("returns")
        data["returns"] = (returns if isinstance(returns, int) else 0) + 1
        write_return_notes(run, round_number, message, latest(data, "checks", round_number))
        # The record first, the marker second: if the tool stops in between, the next
        # command finds the return in the record and moves the marker on (`opened`).
        save(rules, run, data)
        active.update({"round": round_number + 1})
        state.write_active(active)
    else:
        data["outcome"] = "accepted" if recorded == "merge" else "escalated"
        if recorded == "merge":
            data["reviewed"] = {"commit": head, "impl": impl, "note": REVIEWED_NOTE}
        save(rules, run, data)
    print(
        f"decision recorded: {recorded}"
        + (f" (proposed: {proposed})" if proposed != recorded else "")
    )


def write_return_notes(
    run: str, round_number: int, message: str, checks: dict[str, object] | None
) -> None:
    """What the next builder is pointed at besides the verifier's findings: why the
    approver returned the change, and which checks of the pull request failed."""
    lines = [
        f"# Why round {round_number} was returned",
        "",
        "## The approver's message",
        "",
        public.redact(message.strip())[:_MAX_MESSAGE],
        "",
        "## Checks of the pull request that did not succeed",
        "",
    ]
    failing = [
        f"- {item.get('name')}: {item.get('result')}"
        for item in dicts(checks, "results")
        if item.get("result") not in ("success", "skipped", "neutral")
    ]
    lines += failing or ["- none recorded"]
    write_work(run, f"round-{round_number}-return.md", "\n".join(lines) + "\n")


def record_escalation(
    rules: Policy, run: str, round_number: object, data: dict[str, object], reasons: Sequence[str]
) -> None:
    """An escalation the tool records by rule, without the approver. It is written only
    onto text the tool wrote: anything else in decision.md is set aside first."""
    note, left = set_aside_foreign(rules, run, "decision.md", dicts(data, "decisions"))
    if note:
        reasons = [*reasons, note]
    written = append_decision(
        rules,
        run,
        round_number,
        "escalate",
        [
            f"Recorded at {state.now()} by the record tool, without the approver.",
            "",
            *[f"- {reason}" for reason in reasons],
        ],
        prior=left,
    )
    entries(data, "decisions").append(
        {
            "round": round_number,
            "at": state.now(),
            "proposed": None,
            "recorded": "escalate",
            "changed_by_rule": list(reasons),
            "source": "the record tool",
            "proposal_eligible": False,
            "head_commit": git("rev-parse", "HEAD"),
            "impl": implementation(rules, run),
            "file_sha256": written,
        }
    )
    data["outcome"] = "escalated"


def cmd_escalate(args: argparse.Namespace) -> None:
    active, rules, run, round_number, data = opened()
    between_stages(active)
    reasons = [ESCALATIONS[args.reason]]
    spec = run_folder(rules, run) / SPEC_FILE
    # After the build has begun the committed spec is the contract and is never
    # removed; 'finish' refuses an uncommitted change to it.
    if (
        not frozen(data)
        and spec.exists()
        and (spec.is_symlink() or public.kinds(spec.read_text(encoding="utf-8", errors="replace")))
    ):
        # Nothing that must not be public is kept, not even in a record of a failure.
        spec.unlink()
        reasons.append("The spec file held something that must not be public, so it was not kept.")
    record_escalation(rules, run, round_number, data, reasons)
    save(rules, run, data)
    print("decision recorded: escalate")


def close(*, stopped: bool) -> None:
    active = state.active_run()
    if active is None:
        fail("no run is active")
    if not isinstance(active.get("run"), str):
        if stopped:
            # A marker nobody can read would keep every run from starting.
            state.clear_active()
            print("the marker of the active run could not be read; it was removed")
            print("no run folder was changed; look at factory/runs/ for one left unfinished")
            return
        fail("the marker of the active run cannot be read; 'abort' removes it")
    rules, run = policy(), str(active["run"])
    data = load(rules, run)
    if not stopped and late_models(run, data):
        # A model reported after its stage ended counts before the acceptance is held
        # up again below.
        save(rules, run, data)
    branch = str(data.get("branch"))
    decisions = dicts(data, "decisions")
    if not stopped:
        # Refused before anything is written: an edit that was never committed does not
        # cost the run its outcome.
        refuse_contract_changes(rules, run, data)
    set_aside: list[str] = []
    if not state.stopped() and (stopped or data.get("outcome") in OUTCOMES):
        # Only what the tool wrote is committed and published, whatever the outcome:
        # text it did not write is moved out of the run folder first.
        for name, key in EVIDENCE:
            note, _ = set_aside_foreign(rules, run, name, dicts(data, key))
            if note:
                print(note)
                set_aside.append(note)
    if stopped:
        if data.get("outcome") == "accepted" and decisions:
            decisions[-1]["withdrawn_at"] = state.now()
            data["reviewed"] = None
        data["outcome"] = "stopped"
    elif data.get("outcome") not in OUTCOMES:
        fail("the run has no outcome yet; record a decision first")
    elif data["outcome"] == "accepted":
        # The acceptance is checked once more against what is committed now.
        accepted = decisions[-1:]
        round_number = accepted[0].get("round") if accepted else None
        impl = implementation(rules, run)
        blockers = merge_blockers(data, round_number, impl, rules.required_checks)
        blockers += [f"A record file was changed after the decision: {note}" for note in set_aside]
        # The poll asked for last is checked when the decision is recorded. Once the run
        # has its outcome no poll is recorded and 'checks' is refused, so a request made
        # after the decision cannot change the evidence the decision stands on.
        if git("status", "--porcelain", "--", ".", f":(exclude){rules.records}{run}"):
            blockers.append("The working tree holds work that is not committed.")
        if not accepted or accepted[0].get("impl") != impl:
            blockers.append("The work or its spec changed after the decision was recorded.")
        verified = field(latest(data, "verify", round_number), "file_sha256")
        if verified != sha256_of(run_folder(rules, run) / "verify.md"):
            blockers.append("verify.md is not the record the verdict left.")
        # What 'validate' would say of this record, the history included: an accepted
        # record that would not validate is never committed or pushed as accepted.
        probe = {**data, "ended_at": data.get("ended_at") or state.now()}
        found, _ = folder_problems(rules, run_folder(rules, run), probe)
        blockers += [
            f"The record would not validate: {problem}."
            for problem in found
            if problem != "verify.md is not the record the last verdict left"
        ]
        blockers += [
            f"The contract changed: {problem}." for problem in contract_problems(rules, run, data)
        ]
        gates = latest(data, "gates", round_number)
        gated = field(gates, "head_commit")
        if not isinstance(gated, str) or git_try("cat-file", "-e", f"{gated}^{{commit}}")[0]:
            blockers.append("The commit the gates judged is not in the history.")
        elif touched := touched_since(rules, run, gated):
            blockers.append(
                "Commits after the gates ran changed more than the tool's own record files: "
                + ", ".join(touched[:10])
            )
        if blockers:
            # The recorded merge stays in the record, marked as withdrawn.
            for entry in accepted:
                entry["withdrawn_at"] = state.now()
            record_escalation(rules, run, round_number, data, [EVIDENCE_CHANGED, *blockers])
            data["reviewed"] = None
    if git("rev-parse", "--abbrev-ref", "HEAD") != branch:
        fail(f"the current branch is not {branch}; switch to it and run this again")
    # The run ends with its last closing step. A close run again after its push failed
    # can withdraw a merge or record an escalation after the end the first attempt
    # wrote; the end then moves with them, so no entry is dated after it.
    written = [
        str(value)
        for entry in dicts(data, "decisions")
        for value in (entry.get("at"), entry.get("withdrawn_at"))
        if isinstance(value, str)
    ]
    ended_at = data.get("ended_at")
    if ended_at is None or any(value > str(ended_at) for value in written):
        data["ended_at"] = state.now()
    save(rules, run, data)
    if problems := validate_run(data, rules.required_checks, rules.event_of, rules.max_returns):
        fail("the record is not well-formed: " + "; ".join(problems))
    if state.stopped():
        # The stop file freezes everything, the tool's own commits included.
        state.clear_active()
        print(f"run {run} closed: {data['outcome']}")
        print("factory/STOP exists: the final record was written but not committed")
        return
    # The marker stays until the record is committed and, where the run was published,
    # pushed: a failure here leaves a run that 'finish' can close again.
    try:
        commit_records(
            rules, run, "stop the run" if stopped else "record the decision", closing=True
        )
    except SystemExit:
        if not stopped:
            raise
        state.clear_active()
        print(
            f"run {run} was stopped; its record was not committed because of the problem "
            "above. Correct or remove that file and commit the folder by hand."
        )
        raise
    if not bound(data):
        # Never published, and never will be: nothing leaves this machine.
        state.clear_active()
        print(f"run {run} closed: {data['outcome']}")
        print(
            f"this run was started without an 'origin' and was never published: its record "
            f"is on the local branch {branch} only."
        )
        return
    # Origin is asked nothing before it is known to be the run's own repository.
    checked_destination(data)
    try:
        on_origin = remote_head(branch)
    except RemoteUnreadableError:
        fail("origin could not be asked whether the run was published; run this again")
    published = on_origin is not None or bool(data.get("published") or data.get("pull_request"))
    kept_local = ""
    if published:
        bound_repository(data)
        # Resolved once: the commit checked is the commit pushed, even if HEAD moves
        # while this command runs.
        closing = git("rev-parse", "HEAD")
        kept_local = closing_push_problem(rules, run, data, on_origin, closing)
        if not kept_local:
            push_exact(data, branch, closing, expected=str(on_origin))
    state.clear_active()
    print(f"run {run} closed: {data['outcome']}")
    if kept_local:
        print(
            f"the final record was not pushed: {kept_local}. It stays on the local branch "
            f"{branch}; a person decides what to do with it."
        )
    elif published:
        print("the final record was pushed")
    else:
        print(
            f"this run was never published: its record is on the local branch {branch} only. "
            "Push that branch by hand if the record should be kept."
        )


def closing_push_problem(
    rules: Policy, run: str, data: dict[str, object], on_origin: str | None, closing: str
) -> str:
    """Why `closing`, the final record of a published run, may not be pushed, or "".

    The closing push may only add the record to what the run itself last published: the
    branch on origin must be at the commit the record says was published,
    that commit must be the verified work of the round verified last, the contract's
    history must be intact, and the commits after it may touch the record files only.
    Anything else keeps the record on this machine."""
    recorded = field(data.get("published"), "head")
    if not isinstance(recorded, str) or git_try("cat-file", "-e", f"{recorded}^{{commit}}")[0]:
        return "the record does not name a commit of this history as the one it published"
    if on_origin is None:
        # Never pushed (the push failed or did not run), or removed since: the closing
        # push neither publishes the work for the first time nor brings a branch back.
        return (
            "the run's branch is not on origin (its publication failed or never ran, or the "
            "branch was removed), and closing the run does not create it"
        )
    if on_origin != recorded:
        return (
            f"the branch on origin is at {on_origin[:12]}, not at {recorded[:12]}, the "
            "commit the run last published"
        )
    if not isinstance(field(data.get("published"), "confirmed_at"), str):
        # The push may have arrived while its confirmation failed: the closing push
        # builds only on a publication the record confirmed. 'publish' again, before
        # the run is closed, confirms it.
        return (
            "the run's last publication was never confirmed (its push failed, or origin "
            "could not be asked whether it arrived); run 'publish' again before closing a "
            "run to confirm it"
        )
    if frozen(data) and (problems := contract_history_problems(rules, run, data, closing)):
        return "the run's contract was changed in its history (" + "; ".join(problems) + ")"
    rounds = [entry.get("round") for entry in dicts(data, "verify")]
    gated = verified_commit(data, rounds[-1]) if rounds else None
    if gated is None or touched_since(rules, run, gated, recorded):
        return "the commit the run last published is not the work its verifier read last"
    if touched := unreviewed_since(rules, run, recorded, closing):
        return (
            "commits after the last publication changed more than the record files ("
            + ", ".join(touched[:10])
            + ")"
        )
    if problems := evidence_problems(rules, run, data, closing) + evidence_history_problems(
        rules, run, data, closing
    ):
        return "; ".join(problems)
    return ""


def cmd_finish(args: argparse.Namespace) -> None:
    del args
    refuse_if_stopped()
    close(stopped=False)


def cmd_abort(args: argparse.Namespace) -> None:
    del args
    close(stopped=True)


def cmd_status(args: argparse.Namespace) -> None:
    del args
    active = state.active_run()
    print(json.dumps({"stopped": state.stopped(), "active": active}, indent=2))


def repository_problems(rules: Policy, run: str, data: object) -> list[str] | None:
    """What the Git history says about an accepted record, or None when this clone
    cannot tell (a shallow clone lacks the history the record names).

    The commit the gates judged, the one published, the one whose checks were read and
    the one the decision was recorded for must exist, follow one another, differ only
    in the three record files, and hold the implementations the record names."""
    if git_try("rev-parse", "--is-shallow-repository")[1].strip() != "false":
        return None
    decisions = dicts(data, "decisions")
    round_number = field(decisions[-1], "round") if decisions else None
    gates = latest(data, "gates", round_number)
    checks = latest(data, "checks", round_number)
    named = {
        "the commit the gates judged": field(gates, "head_commit"),
        "the published commit": field(field(data, "published"), "head"),
        "the commit whose checks were read": field(checks, "head_commit"),
        "the commit the decision was recorded for": field(field(data, "reviewed"), "commit"),
    }
    problems: list[str] = []
    base = field(data, "base_commit")
    contract = field(field(data, "contract"), "commit")
    # Shapes first: no value from the record reaches a Git command unless it is a commit
    # id, so a malformed one is reported, never raised.
    for what, commit in {
        **named,
        "the run's base commit": base,
        "the commit that fixed the contract": contract,
        "the base the gates judged against": field(gates, "base_commit"),
    }.items():
        if not isinstance(commit, str) or not COMMIT_ID.fullmatch(commit):
            problems.append(f"{what} is not a commit id: {json.dumps(commit)[:60]}")
        elif git_try("cat-file", "-e", f"{commit}^{{commit}}")[0]:
            problems.append(f"{what} ({commit}) is not in this repository")
    if problems:
        return problems
    chain = list(named.values())
    for earlier, later in itertools.pairwise(chain):
        if git_try("merge-base", "--is-ancestor", str(earlier), str(later))[0]:
            problems.append(f"{str(earlier)[:12]} does not come before {str(later)[:12]}")
        elif touched := touched_since(rules, run, str(earlier), str(later)):
            problems.append(
                f"the commits from {str(earlier)[:12]} to {str(later)[:12]} change more than "
                "the record files: " + ", ".join(touched[:10])
            )
    reviewed = field(data, "reviewed")
    if implementation(rules, run, str(field(reviewed, "commit"))) != field(reviewed, "impl"):
        problems.append("the reviewed commit does not hold the implementation the record names")
    # The contract: the base comes before the commit that fixed it, which comes before
    # the work; nothing between the base and that commit is more than the intent and
    # the spec; the intent and the spec at the contract, the gated and the reviewed
    # commits are the ones the record names; and the history never touched either.
    if field(gates, "base_commit") != base:
        problems.append("the gates judged the work against another base than the run's")
    if base == contract or git_try("merge-base", "--is-ancestor", str(base), str(contract))[0]:
        problems.append(f"the run's base commit ({base}) does not come before the contract")
        return problems
    # The run began after its base: the base does not hold the run's intent, and one
    # commit between the base and the contract added it, and no other touched it.
    folder = f"{rules.records}{run}"
    if git_bytes("cat-file", "-e", f"{base}:{folder}/intent.md") is not None:
        problems.append("the run's base commit already holds the run's intent")
        return problems
    touching = git_try("log", "--format=%H", f"{base}..{contract}", "--", f"{folder}/intent.md")
    added = git_try(
        "log", "--format=%H", "--diff-filter=A", f"{base}..{contract}", "--", f"{folder}/intent.md"
    )
    if touching[0] or added[0] or len(touching[1].split()) != 1 or touching[1] != added[1]:
        problems.append(
            "the intent was not added by exactly one commit between the base and the contract"
        )
    if git_try("merge-base", "--is-ancestor", str(contract), str(chain[0]))[0]:
        problems.append("the commit that fixed the contract does not come before the work")
        return problems
    # (The commits before the contract are checked with the contract's history below.)
    head = _INTENT_HEAD.format(run=run).encode("utf-8")
    for what, commit in (("contract", contract), ("gated", chain[0]), ("reviewed", chain[-1])):
        spec = git_bytes("show", f"{commit}:{folder}/{SPEC_FILE}")
        if spec is None or hashlib.sha256(spec).hexdigest() != field(field(data, "spec"), "sha256"):
            problems.append(f"the {what} commit does not hold the spec the record checked")
        intent = git_bytes("show", f"{commit}:{folder}/intent.md")
        if (
            intent is None
            or not intent.startswith(head)
            or hashlib.sha256(intent.removeprefix(head)).hexdigest() != field(data, "intent_sha256")
        ):
            problems.append(f"the {what} commit does not hold the intent the record was made for")
    problems += [
        f"the contract's history: {problem}"
        for problem in contract_history_problems(rules, run, data, str(chain[-1]))  # type: ignore[arg-type]
    ]
    if implementation(rules, run, str(named["the commit whose checks were read"])) != field(
        checks, "impl"
    ):
        problems.append("the commit whose checks were read does not hold their implementation")
    spec = git_bytes("show", f"{contract}:{folder}/{SPEC_FILE}")
    existing = git_bytes("ls-tree", "-r", "-z", "--name-only", str(contract))
    if spec is not None and existing is not None:
        names = [part.decode("utf-8", "surrogateescape") for part in existing.split(b"\0") if part]
        text = spec.decode("utf-8", errors="replace")
        problems += spec_metadata_problems(rules, run, data, text, names)
    return problems


def spec_metadata_problems(
    rules: Policy, run: str, data: object, text: str, existing: Sequence[str] | None
) -> list[str]:
    """Whether what the record says about its checked spec is what the spec says: its
    run, title, price change and allowed paths, and, given the files that `existing`
    lists at the commit that fixed the contract, the high-risk paths those reach."""
    recorded = field(data, "spec")
    try:
        spec = parse_spec(text)
    except SpecError as error:
        return [f"the checked spec does not parse: {error}"]
    problems: list[str] = []
    if spec.run != run:
        problems.append(f"the checked spec names run {spec.run}")
    said: list[tuple[str, object]] = [
        ("title", spec.title),
        ("price_change", spec.price_change),
        ("allowed_paths", list(spec.allowed_paths)),
    ]
    if existing is not None:
        high = {
            entry.path
            for allowed in spec.allowed_paths
            for entry in rules.high
            if patterns.reaches(allowed, entry.path, existing)
        }
        said.append(("high_risk_paths", sorted(high)))
    for key, value in said:
        if field(recorded, key) != value:
            problems.append(f"the record's '{key}' of its spec is not what the spec says")
    return problems


def folder_problems(rules: Policy, folder: Path, data: object) -> tuple[list[str], bool]:
    """Everything `validate` checks of one run folder: the record on its own, the files
    beside it and, for an accepted run, the Git history it names. `finish` checks the
    same before it commits an accepted record, so a record it publishes validates.
    Returns the problems and whether the history could be checked."""
    run = folder.name
    problems = list(validate_run(data, rules.required_checks, rules.event_of, rules.max_returns))
    checked = True
    if field(data, "outcome") == "accepted":
        for name in (SPEC_FILE, "verify.md", "decision.md"):
            if not (folder / name).is_file():
                problems.append(f"an accepted run has its {name}")
        if not dicts(data, "verify"):
            problems.append("verify.md is not the record the last verdict left")
        if not dicts(data, "decisions"):
            problems.append("decision.md is not the record the last decision left")
        found = repository_problems(rules, run, data)
        checked = found is not None
        problems += found or []
    # Whatever the outcome, verify.md and decision.md are what the last verdict and the
    # last decision left; a file the record has no entry for is not there.
    for name, key, said in (
        ("verify.md", "verify", "verify.md is not the record the last verdict left"),
        ("decision.md", "decisions", "decision.md is not the record the last decision left"),
    ):
        earlier = dicts(data, key) if isinstance(data, dict) else []
        if sha256_of(folder / name) != last_file_digest(earlier) and said not in problems:
            problems.append(said)
    if field(data, "run") != run:
        problems.append("the record names another run")
    for path in sorted(folder.iterdir()):
        if path.name not in RECORD_FILES or path.is_symlink() or not path.is_file():
            problems.append(f"{path.name} does not belong in a run folder")
    intent = folder / "intent.md"
    head = _INTENT_HEAD.format(run=run)
    try:
        text = intent.read_bytes().decode("utf-8") if intent.is_file() else ""
    except UnicodeDecodeError:
        problems.append("intent.md is not UTF-8 text")
        text = None
    if text is not None:
        digest = hashlib.sha256(text.removeprefix(head).encode("utf-8")).hexdigest()
        if not text.startswith(head) or digest != field(data, "intent_sha256"):
            problems.append("intent.md is not the intent the record was made for")
    spec_digest = field(field(data, "spec"), "sha256")
    spec_file = folder / SPEC_FILE
    if spec_digest is not None and (not spec_file.is_file() or sha256_of(spec_file) != spec_digest):
        problems.append("spec.md is not the spec the record checked")
    elif spec_digest is not None:
        text = spec_file.read_text(encoding="utf-8", errors="replace")
        problems += spec_metadata_problems(rules, run, data, text, None)
    return problems, checked


def cmd_validate(args: argparse.Namespace) -> None:
    rules = policy()
    folders = [Path(item) for item in args.folders] or sorted(
        path for path in (state.ROOT / rules.records).glob("*") if path.is_dir()
    )
    problems: list[str] = []
    unchecked: list[str] = []
    for folder in folders:
        record = folder / RUN_FILE
        if not record.is_file():
            problems.append(f"{folder.name}: no {RUN_FILE}")
            continue
        data, unreadable = load_record(record)
        if unreadable:
            problems.append(f"{folder.name}: {RUN_FILE} {unreadable}")
            continue
        try:
            found, checked = folder_problems(rules, folder, data)
        except (RecursionError, ValueError, TypeError, OSError) as error:
            # A value of a shape the checks did not expect, or a file they could not
            # read: the folder is reported, never a traceback.
            found, checked = [f"could not be checked ({type(error).__name__})"], True
        if not checked:
            unchecked.append(folder.name)
            print(
                printable(
                    f"{folder.name}: the Git history it names was not checked (shallow clone)"
                )
            )
        problems += [f"{folder.name}: {problem}" for problem in found]
    for problem in problems:
        print(printable(problem))
    if problems:
        raise SystemExit(1)
    if unchecked and not args.shape_only:
        # Only the records' own rules ran; a shallow clone cannot show the history they
        # name, so this is reported as unchecked, not as well-formed.
        print(
            f"{len(unchecked)} run record(s) were checked without their Git history (a "
            "shallow clone): fetch the whole history, or pass --shape-only to check the "
            "records alone"
        )
        raise SystemExit(EXIT_UNCHECKED)
    if unchecked:
        print(
            f"{len(folders)} run record(s) are well-formed as records; their Git history was "
            "not checked (--shape-only, shallow clone)"
        )
        return
    print(f"{len(folders)} run record(s) are well-formed")


def load_record(path: Path) -> tuple[object, str | None]:
    """A committed `run.json`, or why it cannot be read: too large, not UTF-8 text, not
    JSON, or nested deeper than a record the tool writes."""
    try:
        raw = path.read_bytes()
    except OSError as error:
        return None, f"cannot be read ({type(error).__name__})"
    return parse_record(raw)


def parse_record(raw: bytes) -> tuple[object, str | None]:
    """The record these bytes hold, or why 'validate' would refuse them. 'save' applies
    the same test to what it is about to write."""
    if len(raw) > MAX_RECORD_BYTES:
        return None, f"is larger than {MAX_RECORD_BYTES} bytes"
    try:
        data = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return None, "is not UTF-8 text"
    except RecursionError:
        return None, f"is nested deeper than {MAX_RECORD_DEPTH} levels"
    except ValueError:
        return None, "is not JSON"
    # Iteratively, so that the depth itself cannot exhaust the stack.
    pending: list[tuple[object, int]] = [(data, 1)]
    while pending:
        value, depth = pending.pop()
        if depth > MAX_RECORD_DEPTH:
            return None, f"is nested deeper than {MAX_RECORD_DEPTH} levels"
        if isinstance(value, dict):
            pending += [(item, depth + 1) for item in value.values()]
        elif isinstance(value, list):
            pending += [(item, depth + 1) for item in value]
    return data, None


def printable(text: str) -> str:
    """A diagnostic as it is printed: a value from a record that is not printable (a
    control character, a lone surrogate) is shown escaped, and so is one that standard
    output cannot encode (an accented letter on an ASCII terminal), so that printing
    never fails and never sends a control sequence to the terminal."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"

    def fits(char: str) -> bool:
        try:
            char.encode(encoding)
        except (UnicodeEncodeError, LookupError):
            return False
        return True

    return "".join(
        char if char.isprintable() and fits(char) else char.encode("unicode_escape").decode("ascii")
        for char in text
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_record.py", description=(__doc__ or "").split("\n\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, handler: object, text: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=text)
        sub.set_defaults(handler=handler)
        return sub

    add("preflight", cmd_preflight, "check that a run may start")
    new = add("new", cmd_new, "start a run: folder, intent, branch and marker")
    new.add_argument("--slug", required=True)
    new.add_argument(
        "--intent-file",
        help="read the intent from this file of the repository instead of standard input",
    )
    new.add_argument(
        "--start", help="commit to branch from (default: the protected branch on origin)"
    )
    new.add_argument("--no-fetch", action="store_true")
    for name, handler, text in (
        ("begin", cmd_begin, "begin a stage and print the agent's fixed prompt"),
        ("end", cmd_end, "end a stage and record its times and token counts"),
    ):
        add(name, handler, text).add_argument("stage", choices=sorted(AGENT_OF))
    add("check-spec", cmd_check_spec, "validate the spec; exit 4 when it needs a person")
    add("commit", cmd_commit, "commit the run folder").add_argument("subject")
    add("gates", cmd_gates, "run the gates on the committed work and write the verifier's diff")
    add("record-verify", cmd_record_verify, "record the verifier's final message")
    add("publish", cmd_publish, "push the branch and open or re-check the pull request")
    checks = add("checks", cmd_checks, "wait for the pull request's required checks; record them")
    # Longer than the slowest required job may run (factory-tests: 60 minutes), with
    # time for it to be queued and started.
    checks.add_argument("--wait", type=int, default=75, help="minutes to wait (default 75)")
    checks.add_argument("--interval", type=int, default=30, help="seconds between two looks")
    add("record-decision", cmd_record_decision, "hold the approver's proposal to the rules")
    add("escalate", cmd_escalate, "record an escalation decided by a fixed rule").add_argument(
        "reason", choices=sorted(ESCALATIONS)
    )
    add("finish", cmd_finish, "check the outcome once more, commit and push the final record")
    add("abort", cmd_abort, "stop the run and record that it was stopped")
    add("status", cmd_status, "show the stop file and the active run")
    validate = add("validate", cmd_validate, "check committed run records")
    validate.add_argument("folders", nargs="*")
    validate.add_argument(
        "--shape-only",
        action="store_true",
        help="in a shallow clone, accept records whose Git history cannot be checked",
    )
    args = parser.parse_args(argv)
    if args.command == "checks":
        # Before the lock: a lock that cannot be taken still leaves no earlier poll.
        args.requested = request_this_poll()
    if args.command not in UNLOCKED:
        try:
            LOCK.acquire()
        except OSError as error:
            # The boundary: no command changes a record without the lock; only the note
            # of a new poll (and its fallback into the open records) comes before it.
            fail(f"the record lock could not be taken ({error.strerror}); no record was changed")
    try:
        args.handler(args)
    finally:
        LOCK.release()
    return 0
