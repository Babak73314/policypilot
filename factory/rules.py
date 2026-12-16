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
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from factory import state
from factory.gates.spec import RUN_ID

SCHEMA = 2
AGENT_OF = state.STAGES
DECISIONS = ("merge", "return", "escalate")
VERDICTS = ("pass", "fail", "escalate")
OUTCOMES = ("accepted", "escalated", "stopped")
# A check the policy does not require may also be skipped or neutral; a required one may not.
NOT_BLOCKING = ("success", "skipped", "neutral")
WORKFLOW_APP = "github-actions"
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_SHA = re.compile(r"[0-9a-f]{40}")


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


def merge_blockers(data: object, round_number: object, impl: object) -> list[str]:
    """Why a round's evidence does not support accepting the implementation `impl`.

    An empty list means: every gate passed on a low-risk change with no price difference,
    the verifier's captured verdict is pass, the required checks are green, and all of
    it was taken for this very implementation.
    """
    gates, verify = latest(data, "gates", round_number), latest(data, "verify", round_number)
    checks = latest(data, "checks", round_number)
    blockers: list[str] = []
    results = gates.get("gates") if gates else None
    if not isinstance(results, dict):
        blockers.append("There are no gate results for this round.")
    else:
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
    if checks is None or checks.get("passed") is not True:
        blockers.append(
            "The pull request's required checks are not all green, or have not finished."
        )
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
) -> tuple[str, list[str]]:
    """Hold the approver's proposal to the fixed rules; return what is recorded and why.

    The rules can only make a decision more careful. A proposal to merge stands only
    when `merge_blockers` finds nothing and the proposal itself was captured by the
    stage hook. A proposal to return the change stands only while returns are left and
    nothing calls for a person. Everything else is recorded as an escalation.
    """
    if proposed not in DECISIONS:
        return "escalate", ["The approver gave no decision the record tool could read."]
    if proposed == "escalate":
        return "escalate", []
    if proposed == "return":
        blockers = return_blockers(data, round_number, max_returns)
        return ("escalate", blockers) if blockers else ("return", [])
    blockers = merge_blockers(data, round_number, impl)
    if not proposal_eligible:
        blockers.append(
            "The approver's message was not captured by the stage hook, so its proposal "
            "to merge does not count."
        )
    return ("escalate", blockers) if blockers else ("merge", [])


def pull_request_problem(
    found: object, *, slug: str, branch: str, base: str, head: str
) -> str | None:
    """Why a pull request is not this run's: open, from this branch at this commit, into
    the protected branch of this repository."""
    if not isinstance(found, dict):
        return "it could not be read"
    head_side, base_side = found.get("head"), found.get("base")
    if found.get("state") != "open":
        return "it is not open"
    if field(head_side, "ref") != branch or field(field(head_side, "repo"), "full_name") != slug:
        return f"its head is not the branch {branch} of this repository"
    if field(base_side, "ref") != base:
        return f"its base is not {base}"
    if field(head_side, "sha") != head:
        return "its head is not the local commit"
    number = found.get("number")
    if isinstance(number, bool) or not isinstance(number, int):
        return "it has no number"
    return None


def _started(item: dict[str, object]) -> tuple[str, int]:
    identity = item.get("id")
    return str(item.get("started_at") or ""), identity if isinstance(identity, int) else 0


def judge_checks(
    runs: Sequence[dict[str, object]], statuses: object, required: Sequence[str], *, complete: bool
) -> dict[str, object]:
    """Read one poll of a commit's checks against the list the policy requires.

    Of several runs with one name, the one that started last counts (a label event
    starts a job again). A required check must come from a workflow of this repository
    and have ended in success. Any other check or commit status must not have failed.
    """
    newest: dict[str, dict[str, object]] = {}
    for item in runs:
        held = newest.get(str(item.get("name")))
        if held is None or _started(item) >= _started(held):
            newest[str(item.get("name"))] = item
    results: list[dict[str, object]] = []
    pending: list[str] = []
    failed: list[str] = []
    missing = [
        name
        for name in required
        if name not in newest or field(newest[name].get("app"), "slug") != WORKFLOW_APP
    ]
    for name, item in sorted(newest.items()):
        finished = item.get("status") == "completed"
        result = str(item.get("conclusion") if finished else item.get("status"))
        results.append({"name": name, "result": result, "required": name in required})
        if not finished:
            pending.append(name)
        elif (result != "success") if name in required else (result not in NOT_BLOCKING):
            failed.append(name)
    listed = field(statuses, "statuses")
    for status in listed if isinstance(listed, list) else []:
        context, state_now = str(field(status, "context")), str(field(status, "state"))
        results.append({"name": f"status: {context}", "result": state_now, "required": False})
        if state_now == "pending":
            pending.append(context)
        elif state_now != "success":
            failed.append(context)
    if not isinstance(statuses, dict):
        failed.append("commit statuses (not readable)")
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


def validate_run(data: object) -> list[str]:
    """Problems with a `run.json`; an empty list means it is well-formed and that what
    it claims as its outcome is carried by what it holds."""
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
    for key in ("branch", "intent_sha256"):
        expect(key, (str,))
    expect("risk", (str,), optional=True)
    for key in ("rounds", "returns"):
        expect(key, (int,))
    for key in ("stages", "gates", "verify", "checks", "decisions"):
        expect(key, (list,))
    if not isinstance(data.get("base_commit"), str) or not _SHA.fullmatch(data["base_commit"]):
        problems.append("'base_commit' is not a commit id")
    for key, optional in (("created_at", False), ("ended_at", True)):
        value = data.get(key)
        if not (value is None and optional) and not (
            isinstance(value, str) and TIME.fullmatch(value)
        ):
            problems.append(f"'{key}' is not a time the record tool wrote")
    outcome = data.get("outcome")
    if outcome is not None and outcome not in OUTCOMES:
        problems.append(f"'outcome' must be one of {', '.join(OUTCOMES)} or empty")
    if data.get("ended_at") is not None and outcome is None:
        problems.append("the run has ended without an outcome")

    stages = data.get("stages")
    for index, stage in enumerate(stages if isinstance(stages, list) else []):
        where = f"stages[{index}]"
        if not isinstance(stage, dict):
            problems.append(f"{where} is not an object")
            continue
        if stage.get("stage") not in AGENT_OF or stage.get("agent") != AGENT_OF.get(stage["stage"]):
            problems.append(f"{where}: unknown stage or agent")
        for key in ("started_at", "ended_at"):
            if not isinstance(stage.get(key), str) or not TIME.fullmatch(stage[key]):
                problems.append(f"{where}: '{key}' is not a time the record tool wrote")
        for key in ("stage_id", "time_source", "tokens_note", "cost_note"):
            if not isinstance(stage.get(key), str) or not stage[key]:
                problems.append(f"{where}: '{key}' is missing")
        if stage.get("cost_usd") is not None:
            problems.append(f"{where}: 'cost_usd' must stay empty; no tool reports it")
        tokens = stage.get("tokens")
        if tokens is not None and not (
            isinstance(tokens, dict)
            and tokens
            and all(
                isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in tokens.values()
            )
        ):
            problems.append(f"{where}: 'tokens' must be empty or whole numbers")
    if problems:
        return problems

    built = sum(1 for stage in dicts(data, "stages") if stage.get("stage") == "build")
    if data["rounds"] != built:
        problems.append("'rounds' is not the number of build stages")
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
    last = decisions[-1] if decisions else None
    if outcome == "accepted":
        if (
            last is None
            or last.get("recorded") != "merge"
            or last.get("proposal_eligible") is not True
        ):
            problems.append("an accepted run ends with a 'merge' that the stage hook captured")
        else:
            problems += [
                f"accepted, but: {blocker}"
                for blocker in merge_blockers(data, last.get("round"), last.get("impl"))
            ]
            reviewed = data.get("reviewed")
            if field(reviewed, "impl") != last.get("impl") or not field(reviewed, "commit"):
                problems.append("an accepted run names the commit and implementation it reviewed")
        staged = {stage.get("stage") for stage in dicts(data, "stages")}
        if missing := sorted(set(AGENT_OF) - staged):
            problems.append(
                f"an accepted run went through every stage; missing: {', '.join(missing)}"
            )
        number = field(data.get("pull_request"), "number")
        if isinstance(number, bool) or not isinstance(number, int):
            problems.append("an accepted run has a pull request")
    elif outcome == "escalated" and (last is None or last.get("recorded") != "escalate"):
        problems.append("an escalated run ends with a recorded 'escalate'")
    return problems
