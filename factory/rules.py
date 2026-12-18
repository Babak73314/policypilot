"""The fixed rules of a factory run: what a recorded decision may rest on.

Everything here is a function of plain data, without git, files or the network, so that
the rules can be read and tested on their own. `factory/records.py` gathers the data
and applies them.

- `decide` holds the approver's proposal to the rules. They can only make a decision
  more careful: `merge` and `return` stand only when nothing blocks them, and anything
  else is recorded as an escalation.
- `merge_blockers` says why a round's evidence does not carry an acceptance.
- `judge_checks` reads a pull request's checks against the list the policy requires.
- `validate_run` checks a committed `run.json`, including that an outcome it claims is
  carried by the evidence it holds.

These rules check that a record is consistent. They cannot tell whether it is
authentic: the hook records and the scratch files a verdict rests on are files on the
same machine, kept from the agents by the guard, and a record can be written by hand.
The checks GitHub runs, and the person who merges, do not depend on them.
"""

from __future__ import annotations

import datetime
import hashlib
import itertools
import json
import re
from collections.abc import Callable, Sequence

from factory import public, state
from factory.gates.spec import RUN_ID

SCHEMA = 4
AGENT_OF = state.STAGES
DECISIONS = ("merge", "return", "escalate")
VERDICTS = ("pass", "fail", "escalate")
OUTCOMES = ("accepted", "escalated", "stopped")
# A check the policy does not require may also be skipped or neutral; a required one may not.
NOT_BLOCKING = ("success", "skipped", "neutral")
# The conclusions GitHub's API defines for a completed job, workflow run or check run.
# A completed one with any other value (or none) is not a result.
CONCLUSIONS = frozenset(
    {
        "success",
        "failure",
        "neutral",
        "cancelled",
        "skipped",
        "timed_out",
        "action_required",
        "stale",
        "startup_failure",
    }
)
# The states of a commit status.
STATUS_STATES = frozenset({"success", "pending", "failure", "error"})
TOKEN_KEYS = (
    "requests",
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)
# The run started from the protected branch as fetched from origin.
FETCHED = "fetched"
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def is_time(value: object) -> bool:
    """A time as the record tool writes it: UTC, to the second, and a date and time that
    exist (no 30 February, no hour 24)."""
    if not isinstance(value, str) or TIME.fullmatch(value) is None:
        return False
    try:
        datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


COMMIT_ID = re.compile(r"[0-9a-f]{40}")
_SHA = COMMIT_ID
_HEX64 = re.compile(r"[0-9a-f]{64}")
_POLL = re.compile(r"[0-9a-f]{16}")
# The name of a stage hook record: the first 32 hex digits of a digest of the agent id.
HOOK_FILE = re.compile(r"[0-9a-f]{32}")
# A GitHub repository, `owner/name`.
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
# What `end` writes into a verify or approve stage whose result the hook captured.
CAPTURED = "captured by the SubagentStop hook"
# Where a stage's times come from: the two values the record tool writes.
TIME_SOURCES = (
    "SubagentStart and SubagentStop hooks",
    "the record tool's begin and end calls (no hook record was found)",
)


def keyword(message: str, name: str, allowed: Sequence[str]) -> str | None:
    """The value of a first line such as `VERDICT: pass`, or None when it is not there."""
    for line in message.splitlines():
        if not line.strip():
            continue
        found = re.fullmatch(
            rf"\**{name}\**\s*:\**\s*([A-Za-z]+)\**\.?", line.strip(), re.IGNORECASE
        )
        value = found.group(1).lower() if found else None
        return value if value in allowed else None
    return None


def field(holder: object, key: str) -> object:
    return holder.get(key) if isinstance(holder, dict) else None


def dicts(holder: object, key: str) -> list[dict[str, object]]:
    listed = field(holder, key)
    return (
        [entry for entry in listed if isinstance(entry, dict)] if isinstance(listed, list) else []
    )


def latest(data: object, key: str, round_number: object) -> dict[str, object] | None:
    """The last entry of a round under `key` (gates, verify, checks or decisions)."""
    matching = [entry for entry in dicts(data, key) if entry.get("round") == round_number]
    return matching[-1] if matching else None


def evidence_digest(data: object, round_number: object, impl: object) -> str:
    """A digest of what the approver of a round decides on: the implementation, the
    round's gate results, verdict and checks, the pull request with its address, the
    published commit and the run's base: every identity its input file shows. A
    proposal counts only for the evidence it was given; any change to these makes it
    stale."""
    pull = field(data, "pull_request")
    payload = {
        "impl": impl,
        "gates": latest(data, "gates", round_number),
        "verify": latest(data, "verify", round_number),
        "checks": latest(data, "checks", round_number),
        "pull_request": field(pull, "number"),
        "pull_request_url": field(pull, "url"),
        "repository": field(data, "repository"),
        "published": field(field(data, "published"), "head"),
        "base_commit": field(data, "base_commit"),
    }
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _gate_blockers(results: dict[str, object], *, for_return: bool) -> list[str]:
    blockers: list[str] = []
    tail = "; a person decides, not another round." if for_return else "."
    if field(field(results.get("risk"), "data"), "level") != "low":
        blockers.append(
            "The change touches a high-risk path"
            + (tail if for_return else "; the factory never accepts one.")
        )
    differences = field(field(results.get("price"), "data"), "differences")
    if isinstance(differences, bool) or differences != 0:
        blockers.append("A price differs, or the prices could not be compared" + tail)
    return blockers


def checks_blockers(checks: object, required: Sequence[str]) -> list[str]:
    """Why a recorded poll of the checks does not show every required check green.

    Read from the individual results, not from the poll's summary flag."""
    if not isinstance(checks, dict):
        return ["No checks of the pull request were recorded for this round."]
    problems: list[str] = []
    results: dict[str, object] = {}
    runs: dict[str, set[tuple[object, object]]] = {}
    for item in dicts(checks, "results"):
        name = str(item.get("name"))
        if item.get("required") is not True:
            # Every other check and status counts from its own result, whatever the
            # summary lists say.
            result = item.get("result")
            if name.startswith("status: "):
                if result != "success":
                    problems.append(f"The commit status {name[8:]} is {result}.")
            elif result not in NOT_BLOCKING:
                problems.append(f"The check {name} did not succeed ({result}).")
            continue
        if name not in required:
            problems.append(
                f"The check {name} is recorded as required, but the policy does not require it "
                f"({item.get('result')})."
            )
        if name in results:
            problems.append(f"The required check {name} was recorded more than once.")
        results[name] = item.get("result")
        workflow = name.split("/", 1)[0]
        if item.get("workflow") != workflow or not all(
            _whole(item.get(key)) for key in ("run", "attempt", "job")
        ):
            problems.append(f"The required check {name} is not tied to one run, attempt and job.")
        # repr keeps 1 and "1" apart and takes any value, hashable or not.
        runs.setdefault(workflow, set()).add((repr(item.get("run")), repr(item.get("attempt"))))
    for workflow, seen in sorted(runs.items()):
        if len(seen) > 1:
            problems.append(f"The required jobs of {workflow} come from more than one run.")
    # One job, and one run, is never the evidence of two required checks or workflows.
    jobs: dict[str, list[str]] = {}
    owners: dict[str, set[str]] = {}
    for item in dicts(checks, "results"):
        if item.get("required") is True:
            name = str(item.get("name"))
            jobs.setdefault(repr(item.get("job")), []).append(name)
            owners.setdefault(repr(item.get("run")), set()).add(name.split("/", 1)[0])
    for names in jobs.values():
        if len(names) > 1:
            problems.append(f"The required checks {', '.join(sorted(names))} name one job.")
    for workflows in owners.values():
        if len(workflows) > 1:
            problems.append(f"The workflows {', '.join(sorted(workflows))} name one run.")
    if field(checks, "required") != list(required):
        problems.append("The checks were read against another list of required checks.")
    for name in required:
        if results.get(name) != "success":
            problems.append(f"The required check {name} did not succeed ({results.get(name)}).")
    for key in ("missing", "pending", "failed"):
        if field(checks, key):
            problems.append(f"Checks {key}: {', '.join(map(str, field(checks, key)))}.")  # type: ignore[call-overload]
    if checks.get("complete_list") is not True or checks.get("passed") is not True:
        problems.append("The checks were not read completely, or were not all green.")
    return problems


def _models(data: object, stage: str, rounds: set[object]) -> tuple[set[str], bool]:
    """The models the stages `stage` of these rounds reported, and whether every such
    stage reported at least one and names no agent that reported none (otherwise what
    was used is not fully known). A stage without the list of agents that reported
    none, as one recorded before it existed, is not taken as complete."""
    found: set[str] = set()
    known = True
    matching = [
        entry
        for entry in dicts(data, "stages")
        if entry.get("stage") == stage and entry.get("round") in rounds
    ]
    for entry in matching:
        reported = entry.get("models_reported")
        names = (
            [m for m in reported if isinstance(m, str) and m] if isinstance(reported, list) else []
        )
        found.update(names)
        known = known and bool(names) and entry.get("models_unreported") == []
    return found, known and bool(matching)


def model_independence(data: object, round_number: object) -> tuple[str, list[str]]:
    """Whether every verifier of the run, up to and including that round, ran on a model
    that no builder of the run used up to that round: every build went into the
    implementation, and every verdict shaped what was built next.

    `conflict` when a model is on both sides; `different` when every builder and every
    verifier reported its models and none is shared; `not established` when one
    reported none, even beside another agent of its stage that did. Missing evidence is
    never taken for independence.
    """
    rounds = {
        entry.get("round")
        for entry in dicts(data, "stages")
        if entry.get("stage") in ("build", "verify")
        and isinstance(entry.get("round"), int)
        and isinstance(round_number, int)
        and int(entry["round"]) <= round_number  # type: ignore[call-overload]
    }
    built, built_known = _models(data, "build", rounds)
    checked, checked_known = _models(data, "verify", rounds)
    if shared := sorted(built & checked):
        return "conflict", shared
    if built_known and checked_known:
        return "different", []
    return "not established", []


def merge_blockers(
    data: object, round_number: object, impl: object, required: Sequence[str]
) -> list[str]:
    """Why a round's evidence does not support accepting the implementation `impl`.

    An empty list means: the run started from the fetched protected branch; every gate
    passed on a low-risk change with no price difference; the verifier's verdict, which
    the stage hook captured, is pass, from a model the builder did not use (where the
    hooks reported models); every required check succeeded; and all of it was taken
    for this very implementation.
    """
    gates, verify = latest(data, "gates", round_number), latest(data, "verify", round_number)
    checks = latest(data, "checks", round_number)
    blockers: list[str] = []
    if field(data, "base_source") != FETCHED:
        blockers.append(
            "The run did not start from the protected branch as fetched from origin, so "
            "its local evidence compares against another base."
        )
    results = gates.get("gates") if gates else None
    if not isinstance(results, dict):
        blockers.append("There are no gate results for this round.")
    else:
        if gates is not None and gates.get("passed") is not True:
            blockers.append("The gate run as a whole did not pass.")
        for name in ("scope", "risk", "price"):
            status = field(results.get(name), "status")
            if status != "pass":
                blockers.append(f"The {name} gate did not pass (result: {status}).")
        blockers += _gate_blockers(results, for_return=False)
    verdict = verify.get("verdict") if verify else None
    if verdict != "pass":
        blockers.append(f"The verifier did not pass the change (verdict: {verdict}).")
    elif verify is not None and verify.get("eligible") is not True:
        blockers.append(
            "The verifier's verdict was not captured by the stage hook, so it does not count."
        )
    independence, shared = model_independence(data, round_number)
    if independence == "conflict":
        blockers.append(
            f"The verifier ran on a model a builder of this run also used ({', '.join(shared)})."
        )
    if running := sorted(
        {
            f"{entry.get('stage')} of round {entry.get('round')}"
            for entry in dicts(data, "stages")
            if entry.get("stage") in ("build", "verify")
            and isinstance(entry.get("round"), int)
            and isinstance(round_number, int)
            and int(entry["round"]) <= round_number  # type: ignore[call-overload]
            and entry.get("agents_running") not in (None, 0)
        }
    ):
        blockers.append(
            "An agent was started or resumed and has not stopped ("
            + ", ".join(running)
            + "), so the models it used are not all known."
        )
    blockers += checks_blockers(checks, required)
    number = field(field(data, "pull_request"), "number")
    if checks is not None and (not _whole(number) or checks.get("pull_request") != number):
        blockers.append("The checks were read for another pull request than the run's.")
    repository = field(data, "repository")
    if (
        not isinstance(repository, str)
        or not REPOSITORY.fullmatch(repository)
        or field(field(data, "pull_request"), "repository") != repository
        or (checks is not None and checks.get("repository") != repository)
    ):
        blockers.append(
            "The pull request and its checks are not tied to the repository the run was bound to."
        )
    published = field(data, "published")
    if not (isinstance(published, dict) and is_time(published.get("confirmed_at"))):
        blockers.append("The publication of the work was not confirmed on origin.")
    head = field(checks, "head_commit")
    if checks is not None and (
        not isinstance(head, str) or not _SHA.fullmatch(head) or field(published, "head") != head
    ):
        blockers.append("The checks were read for another commit than the one published.")
    if not isinstance(impl, str) or not impl:
        blockers.append("The implementation under decision could not be identified.")
    for what, entry in (("gate results", gates), ("verdict", verify), ("checks", checks)):
        if entry is not None and entry.get("impl") != impl:
            blockers.append(f"The {what} of this round were taken for another state of the work.")
    return blockers


def return_blockers(data: object, round_number: object, max_returns: int) -> list[str]:
    """Why a round's change is not sent back to the builder for another round."""
    blockers: list[str] = []
    used = field(data, "returns")
    used = used if isinstance(used, int) and not isinstance(used, bool) else 0
    if used >= max_returns:
        blockers.append(
            f"The change was already returned {used} time(s); the limit is {max_returns}."
        )
    verify = latest(data, "verify", round_number)
    verdict = verify.get("verdict") if verify else None
    if verdict not in ("pass", "fail"):
        blockers.append(
            f"The verifier did not judge the change as passed or failed (verdict: {verdict}); "
            "a person looks at it."
        )
    elif verify is not None and verify.get("eligible") is not True:
        blockers.append(
            "The verifier's verdict was not captured by the stage hook; a person looks at it."
        )
    gates = latest(data, "gates", round_number)
    results = gates.get("gates") if gates else None
    if not isinstance(results, dict):
        blockers.append("There are no gate results for this round.")
    else:
        blockers += _gate_blockers(results, for_return=True)
    return blockers


def decide(
    proposed: str | None,
    *,
    data: object,
    round_number: object,
    impl: object,
    max_returns: int,
    proposal_eligible: bool,
    required: Sequence[str],
) -> tuple[str, list[str]]:
    """Hold the approver's proposal to the fixed rules; return what is recorded and why.

    The rules can only make a decision more careful. A proposal to merge or to return
    the change counts only when the stage hook captured it. `merge` then stands only
    when `merge_blockers` finds nothing, and `return` only while returns are left and
    nothing calls for a person. Everything else is recorded as an escalation.
    """
    if proposed not in DECISIONS:
        return "escalate", ["The approver gave no decision the record tool could read."]
    if proposed == "escalate":
        return "escalate", []
    blockers = (
        return_blockers(data, round_number, max_returns)
        if proposed == "return"
        else merge_blockers(data, round_number, impl, required)
    )
    if not proposal_eligible:
        blockers.append(
            f"The approver's message was not captured by the stage hook, so its proposal "
            f"to {proposed} does not count."
        )
    return ("escalate", blockers) if blockers else (proposed, [])


def pull_request_problem(
    found: object, *, slug: str, branch: str, base: str, head: str, number: int | None = None
) -> str | None:
    """Why a pull request is not this run's: open, from this branch at this commit, into
    the protected branch of this repository, and, when `number` is given, the pull
    request of that number."""
    if not isinstance(found, dict):
        return "it could not be read"
    head_side, base_side = found.get("head"), found.get("base")
    if found.get("state") != "open":
        return "it is not open"
    if field(head_side, "ref") != branch or field(field(head_side, "repo"), "full_name") != slug:
        return f"its head is not the branch {branch} of this repository"
    if field(base_side, "ref") != base or field(field(base_side, "repo"), "full_name") != slug:
        return f"its base is not {base} of this repository"
    if field(head_side, "sha") != head:
        return "its head is not the local commit"
    listed = found.get("number")
    if isinstance(listed, bool) or not isinstance(listed, int) or listed < 1:
        return "it has no number"
    if number is not None and listed != number:
        return f"it is pull request {listed}, not {number}"
    return None


def _newest(item: dict[str, object]) -> tuple[str, int]:
    """Order of check runs of one name: a run that has not started yet is the newest."""
    identity = item.get("id")
    return str(item.get("started_at") or "~"), identity if isinstance(identity, int) else 0


def judge_checks(
    required: Sequence[str],
    jobs: dict[str, dict[str, object] | None],
    runs: Sequence[dict[str, object]],
    statuses: object,
    *,
    complete: bool,
) -> dict[str, object]:
    """Read one poll of a commit's checks against the list the policy requires.

    `jobs` holds, for each required check (`<workflow file>/<job>`), the job of the
    latest run of that workflow for this commit, as the Actions API lists it, or None
    when there is none. A required check counts only as that job, ended in success: a
    job of the same name in another workflow does not stand in for it. `runs` are all
    check runs of the commit and `statuses` its combined status; any of them that
    failed, and any that has not finished, keeps the checks from being green. Names
    from the API are recorded with anything that must not be public removed.
    """
    results: list[dict[str, object]] = []
    missing: list[str] = []
    pending: list[str] = []
    failed: list[str] = []
    for name in required:
        job = jobs.get(name)
        if job is None:
            missing.append(name)
            continue
        finished = job.get("status") == "completed"
        result = str(job.get("conclusion") if finished else job.get("status"))
        run_finished = job.get("run_status") == "completed"
        entry: dict[str, object] = {"name": name, "result": result, "required": True}
        entry.update(
            {key: job[key] for key in ("workflow", "run", "attempt", "event", "job") if key in job}
        )
        results.append(entry)
        # Evidence that cannot be resolved is not a result: neither a pass nor a failure
        # the approver could return the change for. A job is a result only when it ended
        # with a conclusion the API defines and its run ended with one too.
        if not finished or result.startswith("ambiguous"):
            pending.append(name)
        elif result not in CONCLUSIONS:
            pending.append(f"{name} (it ended without a known conclusion: {result})")
        elif not run_finished:
            # The job ended, its run has not: another job of it can still fail the run,
            # and a failed job's run can still be run again before anyone judges it.
            pending.append(f"{name} (its run has not finished)")
        elif job.get("run_conclusion") not in CONCLUSIONS:
            pending.append(f"{name} (its run ended without a known conclusion)")
        elif result != "success":
            failed.append(name)
        elif job.get("run_conclusion") != "success":
            failed.append(f"{name} (its run ended {job.get('run_conclusion')})")
    # Runs of one name in one check suite of one app are attempts at one check: the
    # newest counts. Runs in different suites or apps are different checks, and each
    # counts. A run whose suite or app cannot be told is a check of its own: it is never
    # hidden behind another of the same name.
    newest: dict[tuple[str, ...], dict[str, object]] = {}
    for item in runs:
        suite = field(item.get("check_suite"), "id")
        app = field(item.get("app"), "id")
        if _whole(suite) and _whole(app):
            key: tuple[str, ...] = (str(item.get("name")), "suite", str(app), str(suite))
        else:
            key = (str(item.get("name")), "run", str(item.get("id")))
        held = newest.get(key)
        if held is None or _newest(item) >= _newest(held):
            newest[key] = item
    for key, item in sorted(newest.items()):
        name = public.redact(key[0])
        finished = item.get("status") == "completed"
        result = str(item.get("conclusion") if finished else item.get("status"))
        results.append({"name": name, "result": result, "required": False})
        if not finished:
            pending.append(name)
        elif result not in CONCLUSIONS:
            pending.append(f"{name} (it ended without a known conclusion: {result})")
        elif result not in NOT_BLOCKING:
            failed.append(name)
    # The commit's statuses, when they cannot all be read or do not agree with the
    # combined state, are unresolved, not failed: an incomplete answer is no reason to
    # send the change back.
    pending += _status_results(statuses, results, failed)
    finished = complete and not missing and not pending
    return {
        "finished": finished,
        "passed": finished and not failed,
        "complete_list": complete,
        "required": list(required),
        "missing": missing,
        "pending": pending,
        "failed": failed,
        "results": results,
    }


def _combined(states: Sequence[str]) -> str:
    """The combined state GitHub documents for a commit's latest statuses: `failure`
    when one is an error or a failure, `pending` when there are none or one is pending,
    `success` otherwise."""
    if any(state in ("error", "failure") for state in states):
        return "failure"
    if not states or "pending" in states:
        return "pending"
    return "success"


def _status_results(
    statuses: object, results: list[dict[str, object]], failed: list[str]
) -> list[str]:
    """Add the commit's statuses to the results, and say what keeps them unresolved.

    The statuses count only as one consistent answer: listed completely (as many as the
    count, every page with the same count and combined state), each context named once,
    every state one the API defines, and the combined state the one the statuses imply,
    whatever the jobs say. An answer that does not hold together is unresolved, never a
    failure: an inconsistent answer is no reason to send the change back. Only then is
    a status that did not succeed a failure."""
    listed = field(statuses, "statuses")
    count = field(statuses, "total_count")
    combined = field(statuses, "state")
    if (
        not isinstance(listed, list)
        or isinstance(count, bool)
        or not isinstance(count, int)
        or count != len(listed)
        or field(statuses, "pages_agree") is False
    ):
        return ["commit statuses (not listed completely)"]
    contexts = [field(status, "context") for status in listed]
    states = [field(status, "state") for status in listed]
    # Two contexts that differ only in letter case are taken as the same context: how
    # the API compares them is not established here, so neither is read as the answer.
    if any(not isinstance(context, str) or not context.strip() for context in contexts) or len(
        {str(context).casefold() for context in contexts}
    ) != len(contexts):
        return ["commit statuses (a context is missing or listed twice)"]
    if any(not isinstance(state, str) or state not in STATUS_STATES for state in states):
        return [
            "commit statuses (a state the API does not define: "
            + ", ".join(
                sorted(
                    {
                        repr(state)[:40]
                        for state in states
                        if not isinstance(state, str) or state not in STATUS_STATES
                    }
                )
            )
            + ")"
        ]
    implied = _combined([str(state) for state in states])
    if combined != implied:
        return [
            f"commit statuses (the combined state, {combined}, disagrees with the statuses "
            f"listed, which make it {implied})"
        ]
    unresolved: list[str] = []
    for context, state_now in zip(contexts, states, strict=True):
        name = public.redact(str(context))
        results.append({"name": f"status: {name}", "result": state_now, "required": False})
        if state_now == "pending":
            unresolved.append(name)
        elif state_now != "success":
            failed.append(name)
    return unresolved


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _poll_problems(index: int, entry: dict[str, object], newest: bool = False) -> list[str]:
    """The fields of one poll of the checks, as the record tool writes them: a judged
    poll has results and no error, a refused or unfinished one an error and no results.
    `newest` is the record's last poll, the one a merge rests on, whose results
    merge_blockers judges one by one."""
    problems: list[str] = []
    where = f"checks[{index}]"
    poll = entry.get("poll")
    if poll is not None and not (isinstance(poll, str) and _POLL.fullmatch(poll)):
        problems.append(f"{where}: 'poll' is not a poll id the record tool gives")
    for key in ("base_commit", "head_commit"):
        value = entry.get(key)
        if value is not None and not (isinstance(value, str) and _SHA.fullmatch(value)):
            problems.append(f"{where}: '{key}' is not a commit id")
    results, error = entry.get("results"), entry.get("error")
    if results is not None and not (
        isinstance(results, list) and all(isinstance(item, dict) for item in results)
    ):
        problems.append(f"{where}: 'results' is not a list of check results")
    if error is not None and not (isinstance(error, str) and error):
        problems.append(f"{where}: 'error' is not a reason")
    # A judged poll that a later poll of its round superseded keeps the digest of its
    # results in their place (the record stays within its bound): a count and a digest,
    # never beside the results themselves.
    superseded = entry.get("superseded_results")
    if superseded is not None:
        count, digest = field(superseded, "count"), field(superseded, "sha256")
        if not (
            isinstance(superseded, dict)
            and sorted(superseded) == ["count", "sha256"]
            and type(count) is int
            and count >= 0
            and isinstance(digest, str)
            and _HEX64.fullmatch(digest) is not None
        ):
            problems.append(f"{where}: 'superseded_results' is not a count and a digest")
        if results is not None:
            problems.append(f"{where}: a poll keeps its results or their digest, not both")
    if isinstance(results, list):
        for position, item in enumerate(results):
            if isinstance(item, dict) and (bad := _result_problem(item)):
                problems.append(f"{where}: results[{position}] {bad}")
    judged = results is not None or isinstance(superseded, dict)
    if judged and error is None:
        # The record tool writes these with every poll it judges, kept whole or compact
        # (review 13, finding 8): a judged poll without them, or with null in their place
        # (review 14, finding 8), names no evidence.
        if entry.get("poll") is None:
            problems.append(f"{where}: a judged poll has no id the record tool gives")
        for key, what in (("head_commit", "head commit"), ("base_commit", "base commit")):
            if entry.get(key) is None:
                problems.append(f"{where}: a judged poll names no {what}")
        problems += _judged_poll_problems(where, entry, results, superseded, newest)
    if judged == (error is not None):
        problems.append(
            f"{where}: a poll is either judged, with results, or refused, with an error"
        )
    if error is not None and entry.get("passed") is not False:
        problems.append(f"{where}: a poll that carries an error did not pass")
    return problems


def _result_problem(item: dict[str, object]) -> str | None:
    """Why one recorded check result is not one the record tool writes, or None."""
    name, result, required = item.get("name"), item.get("result"), item.get("required")
    if not (isinstance(name, str) and name and isinstance(result, str) and result):
        return "does not give a check's name and result"
    if not isinstance(required, bool):
        return "does not say whether the check is required"
    for key in ("workflow", "event"):
        value = item.get(key)
        if value is not None and not (isinstance(value, str) and value):
            return f"has a '{key}' that is not a name"
    for key in ("run", "attempt", "job"):
        value = item.get(key)
        if value is not None and not _whole(value):
            return f"has a '{key}' that is not an id"
    return None


def _judged_poll_problems(
    where: str, entry: dict[str, object], results: object, superseded: object, newest: bool
) -> list[str]:
    """What a judged poll says of itself must hold together, kept whole or as a digest:
    a poll that passed finished and names nothing missing, pending or failed; a finished
    poll names nothing missing or pending and has a result for every check it required;
    a finished poll that did not pass names a failure; one that did not finish did not
    pass."""
    problems: list[str] = []
    passed, finished = entry.get("passed"), entry.get("finished")
    if not isinstance(passed, bool) or not isinstance(finished, bool):
        return [f"{where}: a judged poll says whether it finished and whether it passed"]
    lists = {name: entry.get(name) for name in ("required", "missing", "pending", "failed")}
    if not all(isinstance(value, list) for value in lists.values()):
        return problems  # reported as lists that are not lists of check names
    required, missing, pending, failed = (
        lists["required"], lists["missing"], lists["pending"], lists["failed"]
    )  # fmt: skip
    assert isinstance(required, list)
    count = len(results) if isinstance(results, list) else field(superseded, "count")
    if passed and not finished:
        problems.append(f"{where}: a poll that did not finish passed")
    if finished and (missing or pending):
        problems.append(f"{where}: a finished poll names a check that is missing or pending")
    if finished and entry.get("complete_list") is False:
        problems.append(f"{where}: a finished poll read an incomplete list of check runs")
    if passed and failed:
        problems.append(f"{where}: a poll that passed names a failed check")
    if passed and isinstance(results, list) and not newest:
        # An earlier poll that kept its results, read as merge_blockers reads the
        # newest: a required check and a commit status succeed; any other check
        # succeeds, is skipped or is neutral.
        for item in results:
            if not isinstance(item, dict):
                continue
            strict = item.get("required") is True or str(item.get("name")).startswith("status: ")
            if item.get("result") not in (("success",) if strict else NOT_BLOCKING):
                problems.append(f"{where}: a poll that passed holds a result that did not succeed")
                break
    if finished and not passed and not failed:
        problems.append(f"{where}: a finished poll that did not pass names no failed check")
    if finished and not (type(count) is int and count >= len(required)):
        problems.append(f"{where}: a finished poll has fewer results than the checks it requires")
    if finished and isinstance(results, list):
        # Only names that are text: a malformed name is reported by _result_problem
        # and must not raise here (an unhashable list).
        named = {
            item["name"]
            for item in results
            if isinstance(item, dict) and item.get("required") and isinstance(item.get("name"), str)
        }
        if not set(map(str, required)) <= named:
            problems.append(f"{where}: a finished poll has no result for a check it requires")
    return problems


def _stage_problems(stages: list[object]) -> list[str]:
    problems: list[str] = []
    seen: set[object] = set()
    for index, stage in enumerate(stages):
        where = f"stages[{index}]"
        if not isinstance(stage, dict):
            problems.append(f"{where} is not an object")
            continue
        name = stage.get("stage")
        if (
            not isinstance(name, str)
            or name not in AGENT_OF
            or stage.get("agent") != AGENT_OF[name]
        ):
            problems.append(f"{where}: unknown stage or agent")
        for key in ("started_at", "ended_at"):
            if not is_time(stage.get(key)):
                problems.append(f"{where}: '{key}' is not a time the record tool wrote")
        for key in ("stage_id", "time_source", "tokens_note", "cost_note"):
            if not isinstance(stage.get(key), str) or not stage[key]:
                problems.append(f"{where}: '{key}' is missing")
        if stage.get("time_source") not in TIME_SOURCES:
            problems.append(f"{where}: 'time_source' is not one the record tool writes")
        prefix = f"{stage.get('stage')}-{stage.get('round')}-"
        stage_id = str(stage.get("stage_id"))
        if not (
            stage_id.startswith(prefix) and re.fullmatch("[0-9a-f]+", stage_id.removeprefix(prefix))
        ):
            problems.append(f"{where}: 'stage_id' is not the id of this stage and round")
        if isinstance(stage.get("stage_id"), str):
            if stage["stage_id"] in seen:
                problems.append(f"{where}: its stage id is used twice")
            seen.add(stage["stage_id"])
        started, ended = stage.get("started_at"), stage.get("ended_at")
        if isinstance(started, str) and isinstance(ended, str) and ended < started:
            problems.append(f"{where}: it ended before it started")
        if not _whole(stage.get("round")):
            problems.append(f"{where}: 'round' is not a round number")
        captured = stage.get("agents_captured")
        if not (isinstance(captured, int) and not isinstance(captured, bool) and captured >= 0):
            problems.append(f"{where}: 'agents_captured' is not a count")
        running = stage.get("agents_running")
        if running is not None and not (
            stage.get("stage") in ("build", "verify")
            and isinstance(running, int)
            and not isinstance(running, bool)
            and running >= 0
        ):
            problems.append(f"{where}: 'agents_running' is not a count of a build or verify stage")
        still = stage.get("agents_open")
        if still is not None and not (
            stage.get("stage") in ("build", "verify")
            and isinstance(still, list)
            and all(isinstance(name, str) and HOOK_FILE.fullmatch(name) for name in still)
            and len(set(still)) == len(still)
            and isinstance(running, int)
            and not isinstance(running, bool)
            and len(still) <= running
        ):
            problems.append(
                f"{where}: 'agents_open' is not a list of hook records within the running count"
            )
        missing = stage.get("models_unreported")
        if missing is not None and not (
            stage.get("stage") in ("build", "verify")
            and isinstance(missing, list)
            and all(isinstance(name, str) and HOOK_FILE.fullmatch(name) for name in missing)
            and len(set(missing)) == len(missing)
        ):
            problems.append(
                f"{where}: 'models_unreported' is not a list of hook records of a build or "
                "verify stage"
            )
        # The models are names the transcripts gave, and a model that arrived late is
        # one of the models the stage reports: independence is judged on the reported.
        reported, late = stage.get("models_reported"), stage.get("models_late")
        if reported is not None and not (
            isinstance(reported, list)
            and all(isinstance(m, str) and m for m in reported)
            and len(set(reported)) == len(reported)
        ):
            problems.append(f"{where}: 'models_reported' is not a list of model names")
        if late is not None and not (
            isinstance(late, list)
            and late
            and all(isinstance(m, str) and m for m in late)
            and isinstance(reported, list)
            and all(isinstance(m, str) for m in reported)
            and set(late) <= set(reported)
        ):
            problems.append(f"{where}: 'models_late' names a model the stage does not report")
        shown = stage.get("rules_shown_sha256")
        if shown is not None and not (
            stage.get("stage") == "approve" and isinstance(shown, str) and _HEX64.fullmatch(shown)
        ):
            problems.append(f"{where}: 'rules_shown_sha256' is not a digest of an approve stage")
        if stage.get("stage") in ("verify", "approve"):
            digest = stage.get("result_sha256")
            if (stage.get("result") == CAPTURED) != (
                isinstance(digest, str) and _HEX64.fullmatch(digest) is not None
            ):
                problems.append(f"{where}: its result and its result digest do not agree")
            if stage.get("result") == CAPTURED and captured != 1:
                problems.append(f"{where}: a captured result comes from exactly one agent")
            # The hook captures a result only from an agent it saw start and stop inside
            # the stage, so the stage's times are the hook's.
            if stage.get("result") == CAPTURED and stage.get("time_source") != TIME_SOURCES[0]:
                problems.append(
                    f"{where}: a captured result, but the stage's times are not the hooks'"
                )
        if captured == 0 and (
            stage.get("time_source") == TIME_SOURCES[0] or stage.get("tokens") is not None
        ):
            problems.append(
                f"{where}: it captured no agent, but gives the hooks' times or token counts"
            )
        if stage.get("cost_usd") is not None:
            problems.append(f"{where}: 'cost_usd' must stay empty; no tool reports it")
        tokens = stage.get("tokens")
        if tokens is not None and not (
            isinstance(tokens, dict)
            and tuple(sorted(tokens)) == tuple(sorted(TOKEN_KEYS))
            and all(
                isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in tokens.values()
            )
        ):
            problems.append(f"{where}: 'tokens' must be empty or the five counts")
    return problems


def _captured(data: dict[str, object], entry: dict[str, object], stage: str) -> bool:
    """Whether an entry rests on a result the stage hook captured for that very stage."""
    return any(
        item.get("stage") == stage
        and item.get("stage_id") == entry.get("stage_id")
        and item.get("round") == entry.get("round")
        and item.get("result") == CAPTURED
        and item.get("agents_captured") == 1
        and isinstance(item.get("result_sha256"), str)
        and _HEX64.fullmatch(str(item.get("result_sha256"))) is not None
        and item.get("result_sha256") == entry.get("result_sha256")
        for item in dicts(data, "stages")
    )


def _accepted_round_problems(
    data: dict[str, object],
    last: dict[str, object],
    event_of: Callable[[str], str] | None,
) -> list[str]:
    """What an accepted round's own entries must agree on."""
    problems: list[str] = []
    round_number = last.get("round")
    if data.get("rounds") != round_number or any(
        not isinstance(later := entry.get("round"), int)
        or not isinstance(round_number, int)
        or later > round_number
        for key in ("stages", "gates", "verify", "checks", "decisions")
        for entry in dicts(data, key)
    ):
        problems.append(
            "the accepted round is not the run's last round: the record holds evidence of "
            "a later round"
        )
    if last.get("changed_by_rule") != []:
        problems.append("a merge was recorded although a rule changed the approver's proposal")
    published = data.get("published")
    if not (
        isinstance(published, dict)
        and _SHA.fullmatch(str(published.get("head")))
        and published.get("branch") == data.get("branch")
    ):
        problems.append("an accepted run names the commit it published on its own branch")
    if not isinstance(data.get("repository"), str) or not isinstance(
        data.get("destination_sha256"), str
    ):
        problems.append(
            "an accepted run names the repository and the destination it was published to"
        )
    if data.get("risk") != "low":
        problems.append("an accepted run records a risk other than low")
    gates, verify = latest(data, "gates", round_number), latest(data, "verify", round_number)
    checks = latest(data, "checks", round_number)
    if field(gates, "base_commit") != data.get("base_commit"):
        problems.append("the gates judged the work against another base than the run's")
    if not _HEX64.fullmatch(str(last.get("file_sha256"))):
        problems.append("the merge does not name the decision.md it left")
    if field(checks, "head_commit") != field(published, "head") or field(
        checks, "pull_request"
    ) != field(data.get("pull_request"), "number"):
        problems.append("the checks were read for another commit or pull request than published")
    if (
        field(verify, "diff_sha256") != field(gates, "diff_sha256")
        or field(verify, "impl") != field(gates, "impl")
        or not _HEX64.fullmatch(str(field(verify, "diff_sha256")))
    ):
        problems.append("the verifier judged another diff than the one the gates wrote")
    if not _HEX64.fullmatch(str(field(verify, "file_sha256"))):
        problems.append("the verdict does not name the verify.md it left")
    if field(checks, "finished") is not True:
        problems.append("the merge rests on a poll of the checks that did not finish")
    # The accepted round's evidence in the order the record tool writes it: the
    # contract, the gates, the verdict, the publication, the poll the merge rests on, the
    # merge. Entries written in the same second are in order.
    steps = [
        ("the contract was fixed", field(data.get("contract"), "at")),
        ("the gates ran", field(gates, "at")),
        ("the verdict was recorded", field(verify, "at")),
        ("the work was last published", field(published, "at")),
        ("the checks the merge rests on were read", field(checks, "at")),
        ("the merge was recorded", last.get("at")),
    ]
    dated = [(what, str(when)) for what, when in steps if is_time(when)]
    for (before, earlier), (after, later) in itertools.pairwise(dated):
        if later < earlier:
            problems.append(f"{after} before {before}")
    # 'publish' confirms the push before any poll can be read on it (review 13,
    # finding 8); its time against the publication's own is checked with the record.
    confirmed, polled = field(published, "confirmed_at"), field(checks, "at")
    if is_time(confirmed) and is_time(polled) and str(polled) < str(confirmed):
        problems.append(
            "the checks the merge rests on were read before the publication was confirmed"
        )
    poll, base = field(checks, "poll"), field(checks, "base_commit")
    if not (isinstance(poll, str) and _POLL.fullmatch(poll)):
        problems.append("the poll the merge rests on has no id the record tool gives")
    if not (isinstance(base, str) and _SHA.fullmatch(base)):
        problems.append("the poll the merge rests on names no base commit")
    if field(checks, "error") is not None or not isinstance(field(checks, "results"), list):
        problems.append("the poll the merge rests on was not judged: it carries an error")
    scope = field(field(gates, "gates"), "scope")
    said = field(scope, "data")
    spec = data.get("spec")
    if (
        field(scope, "status") != "pass"
        or field(said, "run") != data.get("run")
        or field(said, "price_change") != field(spec, "price_change")
        or field(said, "allowed_paths") != field(spec, "allowed_paths")
    ):
        problems.append(
            "the scope gate judged the work against another spec than the one the record checked"
        )
    approve = [
        stage for stage in dicts(data, "stages") if stage.get("stage_id") == last.get("stage_id")
    ]
    inputs = last.get("inputs_sha256")
    if not _HEX64.fullmatch(str(inputs)) or [s.get("inputs_sha256") for s in approve] != [inputs]:
        problems.append("the merge does not name the files its approver was given")
    if event_of is not None:
        for item in dicts(checks, "results"):
            name = item.get("name")
            if (
                item.get("required") is True
                and isinstance(name, str)
                and item.get("event") != event_of(name.split("/", 1)[0])
            ):
                problems.append(
                    f"the required check {name} came from another event than its workflow runs on"
                )
    return problems


def validate_run(
    data: object,
    required: Sequence[str] | None = None,
    event_of: Callable[[str], str] | None = None,
    max_returns: int | None = None,
) -> list[str]:
    """Problems with a `run.json`; an empty list means it is well-formed and that what
    it claims as its outcome is carried by what it holds. With `required`, the checks
    are read against that list of required checks; with `event_of`, each required job
    must come from the event its workflow runs on; with `max_returns`, no more returns
    than the policy allows.

    This is consistency, not authenticity: a record written by hand to be consistent
    passes. Malformed values are reported, never raised."""
    try:
        return _validate_run(data, required, event_of, max_returns)
    except (TypeError, ValueError, KeyError, AttributeError, RecursionError) as error:
        return [f"the record holds a value of an unexpected shape ({type(error).__name__})"]


def _validate_run(
    data: object,
    required: Sequence[str] | None,
    event_of: Callable[[str], str] | None,
    max_returns: int | None,
) -> list[str]:
    if not isinstance(data, dict):
        return ["the record is not an object"]
    problems: list[str] = []

    def expect(key: str, kinds: tuple[type, ...], *, optional: bool = False) -> None:
        value = data.get(key)
        if value is None and optional:
            return
        if not isinstance(value, kinds) or (isinstance(value, bool) and bool not in kinds):
            problems.append(f"'{key}' is missing or has the wrong type")

    if data.get("schema") != SCHEMA:
        problems.append(f"'schema' must be {SCHEMA}")
    run = data.get("run")
    if not isinstance(run, str) or not RUN_ID.fullmatch(run):
        problems.append("'run' is not a run id")
    for key in ("branch", "intent_sha256", "base_source"):
        expect(key, (str,))
    expect("risk", (str,), optional=True)
    repository = data.get("repository")
    if repository is not None and not (
        isinstance(repository, str) and REPOSITORY.fullmatch(repository)
    ):
        problems.append("'repository' is not a GitHub repository")
    digest = data.get("destination_sha256")
    if digest is not None and not (isinstance(digest, str) and _HEX64.fullmatch(digest)):
        problems.append("'destination_sha256' is not a digest")
    for key in ("rounds", "returns"):
        expect(key, (int,))
    for key in ("stages", "gates", "verify", "checks", "decisions"):
        expect(key, (list,))
    if not isinstance(data.get("base_commit"), str) or not _SHA.fullmatch(data["base_commit"]):
        problems.append("'base_commit' is not a commit id")
    for key, optional in (("created_at", False), ("ended_at", True)):
        value = data.get(key)
        if not (value is None and optional) and not is_time(value):
            problems.append(f"'{key}' is not a time the record tool wrote")
    created, ended_at = data.get("created_at"), data.get("ended_at")
    if isinstance(created, str) and isinstance(ended_at, str) and ended_at < created:
        problems.append("the run ended before it was created")
    listed = data.get("stages")
    for index, stage in enumerate(listed if isinstance(listed, list) else []):
        started, finished = field(stage, "started_at"), field(stage, "ended_at")
        if isinstance(created, str) and isinstance(started, str) and started < created:
            problems.append(f"stages[{index}] started before the run was created")
        if isinstance(ended_at, str) and isinstance(finished, str) and finished > ended_at:
            problems.append(f"stages[{index}] ended after the run ended")
    fixed = field(data.get("contract"), "at")
    if is_time(fixed) and isinstance(created, str) and str(fixed) < created:
        problems.append("'contract.at' is before the run was created")
    elif is_time(fixed) and isinstance(ended_at, str) and str(fixed) > ended_at:
        problems.append("'contract.at' is after the run ended")
    published = data.get("published")
    at, confirmed = field(published, "at"), field(published, "confirmed_at")
    if published is not None and at is None:
        # 'publish' writes the time of the push with the commit it pushes; a confirmation
        # without it confirms nothing the record shows.
        problems.append("'published.at' is missing from a record that says it published")
    for key, value in (("at", at), ("confirmed_at", confirmed)):
        if value is not None and not is_time(value):
            problems.append(f"'published.{key}' is not a time the record tool wrote")
        elif isinstance(value, str) and isinstance(created, str) and value < created:
            problems.append(f"'published.{key}' is before the run was created")
        elif isinstance(value, str) and isinstance(ended_at, str) and value > ended_at:
            problems.append(f"'published.{key}' is after the run ended")
    if isinstance(at, str) and isinstance(confirmed, str) and confirmed < at:
        problems.append("the publication was confirmed before it was made")
    outcome = data.get("outcome")
    if outcome is not None and outcome not in OUTCOMES:
        problems.append(f"'outcome' must be one of {', '.join(OUTCOMES)} or empty")
    if data.get("ended_at") is not None and outcome is None:
        problems.append("the run has ended without an outcome")
    stages = data.get("stages")
    problems += _stage_problems(stages if isinstance(stages, list) else [])
    for key in ("gates", "verify", "checks", "decisions"):
        entries = data.get(key)
        for index, entry in enumerate(entries if isinstance(entries, list) else []):
            if not isinstance(entry, dict) or not _whole(entry.get("round")):
                problems.append(f"{key}[{index}] does not name its round")
                continue
            for stamp in ("at", "withdrawn_at"):
                value = entry.get(stamp)
                if value is None and stamp == "withdrawn_at":
                    continue
                if not is_time(value):
                    problems.append(
                        f"{key}[{index}]: '{stamp}' is not a time the record tool wrote"
                    )
                elif isinstance(created, str) and str(value) < created:
                    problems.append(f"{key}[{index}]: '{stamp}' is before the run was created")
                elif isinstance(ended_at, str) and str(value) > ended_at:
                    problems.append(f"{key}[{index}]: '{stamp}' is after the run ended")
            if key == "checks":
                problems += _poll_problems(
                    index,
                    entry,
                    newest=not any(isinstance(other, dict) for other in entries[index + 1 :]),  # type: ignore[index]
                )
                # Only a poll a later poll of its round superseded keeps a digest in
                # place of its results: the latest poll of each round keeps them all.
                later = [
                    other
                    for other in entries[index + 1 :]  # type: ignore[index]
                    if isinstance(other, dict) and other.get("round") == entry.get("round")
                ]
                if "superseded_results" in entry and not later:
                    problems.append(
                        f"checks[{index}]: the latest poll of its round keeps only a digest "
                        "of its results"
                    )
                # A judged poll (one with results, or their digest once a later poll
                # superseded it) carries the four lists; a poll that was refused or did
                # not finish carries an error instead.
                judged_poll = "results" in entry or "superseded_results" in entry
                for listed in ("required", "missing", "pending", "failed"):
                    names = entry.get(listed)
                    if (names is None and not judged_poll) or (
                        isinstance(names, list) and all(isinstance(n, str) for n in names)
                    ):
                        continue
                    problems.append(f"checks[{index}]: '{listed}' is not a list of check names")
    pull = data.get("pull_request")
    url = field(pull, "url")
    if (
        pull is not None
        and url is not None
        and (url != f"https://github.com/{field(pull, 'repository')}/pull/{field(pull, 'number')}")
    ):
        problems.append("the pull request's address is not the one GitHub gives it")
    if problems:
        return problems

    if not _HEX64.fullmatch(str(data.get("intent_sha256"))):
        problems.append("'intent_sha256' is not a digest")
    spec = data.get("spec")
    if spec is not None and not (
        isinstance(spec, dict) and _HEX64.fullmatch(str(spec.get("sha256"))) is not None
    ):
        problems.append("'spec' does not hold the digest of a checked spec")
    built = sum(1 for stage in dicts(data, "stages") if stage.get("stage") == "build")
    if data["rounds"] != built:
        problems.append("'rounds' is not the number of build stages")
    if any(stage.get("stage") == "build" for stage in dicts(data, "stages")) and spec is None:
        problems.append("a build began without a checked spec")
    contract = data.get("contract")
    if (built or contract is not None) and not (
        isinstance(contract, dict)
        and _SHA.fullmatch(str(contract.get("commit")))
        and is_time(contract.get("at"))
    ):
        problems.append(
            "a build began without the record naming the commit that fixed the contract"
        )
    if built and (field(spec, "price_change") is not False or field(spec, "high_risk_paths") != []):
        problems.append("a build began on a spec that needs a person")
    order = {"spec": 0, "build": 1, "verify": 2, "approve": 3}
    previous = (0, -1)
    for stage in dicts(data, "stages"):
        number = stage["round"]
        here = (number if isinstance(number, int) else 0, order[str(stage["stage"])])
        if here < previous:
            problems.append(f"the {stage['stage']} stage of round {stage['round']} is out of order")
        previous = max(previous, here)
        if stage["stage"] in ("verify", "approve") and not any(
            other.get("stage") == "build" and other.get("round") == stage["round"]
            for other in dicts(data, "stages")
        ):
            problems.append(f"round {stage['round']} has a {stage['stage']} stage but no build")
    decisions = dicts(data, "decisions")
    if data["returns"] != sum(1 for entry in decisions if entry.get("recorded") == "return"):
        problems.append("'returns' is not the number of recorded returns")
    # Before the last decision there are only returns, and at most a merge that the
    # tool itself withdrew when it closed the run.
    if any(
        entry.get("recorded") != "return"
        and not (entry.get("recorded") == "merge" and entry.get("withdrawn_at"))
        for entry in decisions[:-1]
    ):
        problems.append("a decision was recorded after a final decision")
    for entry in decisions:
        if entry.get("recorded") in ("merge", "return") and not _captured(data, entry, "approve"):
            problems.append(
                f"the {entry.get('recorded')} of round {entry.get('round')} does not rest on "
                "a proposal the stage hook captured"
            )
        if entry.get("recorded") in ("merge", "return"):
            approve = [
                stage
                for stage in dicts(data, "stages")
                if stage.get("stage_id") == entry.get("stage_id")
            ]
            digest = entry.get("evidence_sha256")
            if (
                not isinstance(digest, str)
                or not _HEX64.fullmatch(digest)
                or [stage.get("evidence_sha256") for stage in approve] != [digest]
            ):
                problems.append(
                    f"the {entry.get('recorded')} of round {entry.get('round')} is not bound "
                    "to the evidence its approver was given"
                )
        if not _SHA.fullmatch(str(entry.get("head_commit"))):
            problems.append(f"a decision of round {entry.get('round')} names no commit")
    for entry in dicts(data, "verify"):
        if entry.get("eligible") is True and not _captured(data, entry, "verify"):
            problems.append(
                f"the verdict of round {entry.get('round')} is marked as captured, but no "
                "verify stage holds it"
            )
        if entry.get("eligible") is True:
            # The verdict names the files its verifier was given, as its stage does.
            given = [
                stage.get("inputs_sha256")
                for stage in dicts(data, "stages")
                if stage.get("stage_id") == entry.get("stage_id")
            ]
            digest = entry.get("inputs_sha256")
            if not _HEX64.fullmatch(str(digest)) or given != [digest]:
                problems.append(
                    f"the verdict of round {entry.get('round')} does not name the files its "
                    "verifier was given"
                )
    # One verdict in a round: the record tool refuses a second, so two verify stages of
    # one round can carry at most one verdict between them.
    judged = [repr(entry.get("round")) for entry in dicts(data, "verify")]
    if len(judged) != len(set(judged)):
        problems.append("two verdicts were recorded in one round")
    # One verdict for one verify stage, one decision for one approve stage, and at most
    # one return in a round: the record tool writes no more.
    for key, stage_name in (("verify", "verify"), ("decisions", "approve")):
        named = [repr(e.get("stage_id")) for e in dicts(data, key) if e.get("stage_id") is not None]
        if len(named) != len(set(named)):
            problems.append(f"two {key} entries rest on one {stage_name} stage")
    returned = [entry.get("round") for entry in decisions if entry.get("recorded") == "return"]
    if len(returned) != len(set(map(repr, returned))):
        problems.append("two returns were recorded in one round")
    if (
        decisions
        and any(
            isinstance(number, int)
            and isinstance(decisions[-1].get("round"), int)
            and number >= decisions[-1]["round"]  # type: ignore[operator]
            for number in returned[: -1 if decisions[-1].get("recorded") == "return" else None]
        )
    ):
        problems.append("a return was recorded in or after the round of the last decision")
    if max_returns is not None and len(returned) > max_returns:
        problems.append(f"{len(returned)} returns were recorded; the policy allows {max_returns}")
    last = decisions[-1] if decisions else None
    if outcome == "accepted":
        if (
            last is None
            or last.get("recorded") != "merge"
            or last.get("proposed") != "merge"
            or last.get("proposal_eligible") is not True
            or last.get("withdrawn_at")
        ):
            problems.append("an accepted run ends with a 'merge' that the stage hook captured")
        else:
            needed = (
                required
                if required is not None
                else field(latest(data, "checks", last.get("round")), "required")
            )
            problems += [
                f"accepted, but: {blocker}"
                for blocker in merge_blockers(
                    data,
                    last.get("round"),
                    last.get("impl"),
                    list(needed or []),  # type: ignore[call-overload]
                )
            ]
            reviewed = data.get("reviewed")
            if (
                field(reviewed, "impl") != last.get("impl")
                or field(reviewed, "commit") != last.get("head_commit")
                or not _SHA.fullmatch(str(field(reviewed, "commit")))
            ):
                problems.append(
                    "an accepted run names the commit and implementation its decision was "
                    "recorded for"
                )
            if last.get("evidence_sha256") != evidence_digest(
                data, last.get("round"), last.get("impl")
            ):
                problems.append(
                    "the evidence the record holds is not the evidence the merge was decided on"
                )
            if last.get("model_independence") not in ("different", "not established"):
                problems.append("an accepted run records how its models were checked")
            elif last.get("model_independence") != model_independence(data, last.get("round"))[0]:
                problems.append(
                    "the models the stages reported do not give the independence the "
                    "decision recorded"
                )
            problems += _accepted_round_problems(data, last, event_of)
        staged = {stage.get("stage") for stage in dicts(data, "stages")}
        if missing := sorted(set(AGENT_OF) - staged):
            problems.append(
                f"an accepted run went through every stage; missing: {', '.join(missing)}"
            )
        number = field(data.get("pull_request"), "number")
        if (
            isinstance(number, bool)
            or not isinstance(number, int)
            or not isinstance(field(data.get("pull_request"), "url"), str)
        ):
            problems.append("an accepted run has a pull request, with its address")
    elif outcome == "escalated" and (last is None or last.get("recorded") != "escalate"):
        problems.append("an escalated run ends with a recorded 'escalate'")
    elif (
        outcome == "stopped"
        and last is not None
        and last.get("recorded") == "merge"
        and not last.get("withdrawn_at")
    ):
        problems.append("a stopped run withdraws the merge it had recorded")
    return problems
