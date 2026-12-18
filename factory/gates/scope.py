"""The scope gate: a factory run may change only what its spec lists.

The gate applies to a change that adds exactly one new run folder under the records
folder. It then checks that

- the run has a well-formed `spec.md`;
- every changed file is inside the spec's `allowed_paths` or inside the run folder;
- the spec was committed once, before any file outside the run folder, and not edited
  afterwards, so the builder cannot widen its own contract;
- no commit of the change touched a file outside the allowed paths, or one the risk
  gate would flag, that the change as a whole no longer shows: a change made and undone
  by a later commit is still in the history that is pushed.

A change without a run folder (a pull request opened by hand) is not judged by this
gate; the risk and price gates still judge it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from factory.gates import patterns
from factory.gates.model import Change, GateResult, History
from factory.gates.policy import Policy
from factory.gates.risk import high_risk_changes
from factory.gates.spec import RUN_ID, SPEC_FILE, Spec, SpecError, parse_spec

GATE = "scope"


def new_runs(changes: Sequence[Change], base_runs: frozenset[str], policy: Policy) -> list[str]:
    """Run folders this change adds: they hold added files and are absent from the base."""
    found = {policy.run_of(change.path) for change in changes if change.op == "added"}
    return sorted(run for run in found if run is not None and run not in base_runs)


def history_problems(history: History, spec_path: str, run_prefix: str) -> list[str]:
    if history.problem is not None:
        return [f"the commits of this change cannot be checked: {history.problem}"]
    touching = [
        (index, change)
        for index, commit in enumerate(history.commits)
        for change in commit.changes
        if change.path == spec_path
    ]
    if not touching:
        return ["no commit of this change adds the spec"]
    if len(touching) > 1 or touching[0][1].op != "added":
        return ["the spec was edited after it was first committed; a changed spec is a new run"]
    first = touching[0][0]
    problems: list[str] = []
    for commit in history.commits[: first + 1]:
        if any(not change.path.startswith(run_prefix) for change in commit.changes):
            problems.append(
                f"commit {commit.sha[:12]} changes files outside the run folder before the "
                "spec was committed on its own"
            )
    return problems


def changed_back_problems(
    history: History,
    changes: Sequence[Change],
    base_runs: frozenset[str],
    policy: Policy,
    run_prefix: str,
    allowed_paths: Sequence[str],
) -> list[str]:
    """What a commit of the run changed that the change as a whole no longer shows,
    because a later commit changed it back (review 13, finding 1). Each commit is pushed
    with the rest, so such a change is judged as the change as a whole would be: one the
    risk gate would flag, or one outside the spec's allowed paths, fails. A path the
    change as a whole still shows is judged there."""
    if history.problem is not None:
        return []  # history_problems reports it
    shown = {change.path for change in changes}
    problems: list[str] = []
    for commit in history.commits:
        for change in commit.changes:
            if change.path in shown:
                continue
            flagged = high_risk_changes([change], base_runs, policy)
            outside = not change.path.startswith(run_prefix) and not any(
                patterns.matches(allowed, change.path) for allowed in allowed_paths
            )
            if flagged:
                problem = (
                    f"commit {commit.sha[:12]} changed the high-risk path {change.path} "
                    f"({flagged[0][1]}), and a later commit changed it back"
                )
            elif outside:
                problem = (
                    f"commit {commit.sha[:12]} changed {change.path}, outside the spec's "
                    "allowed paths, and a later commit changed it back"
                )
            else:
                continue
            if problem not in problems:
                problems.append(problem)
    return problems


def scope_gate(
    changes: Sequence[Change],
    base_runs: frozenset[str],
    policy: Policy,
    head_text: Callable[[str], str | None],
    history: Callable[[], History],
) -> tuple[GateResult, Spec | None]:
    """Return the gate's result and the run's spec when it could be read."""
    runs = new_runs(changes, base_runs, policy)
    if not runs:
        summary = (
            "No factory run in this change, so there is no spec to compare it with. "
            "The risk and price gates still apply."
        )
        return GateResult(GATE, "skipped", summary, data={"run": None}), None
    if len(runs) > 1:
        summary = "The change adds more than one run folder; one pull request carries one run."
        return GateResult(GATE, "fail", summary, tuple(runs), {"run": None}), None
    run = runs[0]
    data: dict[str, object] = {"run": run}
    if not RUN_ID.fullmatch(run):
        return GateResult(
            GATE, "fail", "The run folder's name is not a run id.", (run,), data
        ), None
    prefix = f"{policy.records}{run}/"
    spec_path = prefix + SPEC_FILE
    text = head_text(spec_path)
    if text is None:
        return GateResult(GATE, "fail", f"The run has no {SPEC_FILE}.", (spec_path,), data), None
    try:
        spec = parse_spec(text)
    except SpecError as error:
        return GateResult(GATE, "fail", "The spec cannot be read.", (str(error),), data), None
    if spec.run != run:
        detail = f"spec says {spec.run}, folder is {run}"
        return GateResult(GATE, "fail", "The spec belongs to another run.", (detail,), data), None
    data["price_change"] = spec.price_change
    data["allowed_paths"] = list(spec.allowed_paths)

    outside = sorted(
        {
            change.path
            for change in changes
            if not change.path.startswith(prefix)
            and not any(patterns.matches(allowed, change.path) for allowed in spec.allowed_paths)
        }
    )
    problems = [f"outside the spec's allowed paths: {path}" for path in outside]
    past = history()
    problems += history_problems(past, spec_path, prefix)
    problems += changed_back_problems(past, changes, base_runs, policy, prefix, spec.allowed_paths)
    if problems:
        summary = "The change does not stay inside its spec."
        return GateResult(GATE, "fail", summary, tuple(problems), data), spec
    summary = f"Every changed file is inside the allowed paths of run {run}."
    return GateResult(GATE, "pass", summary, data=data), spec
