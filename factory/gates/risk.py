"""The risk gate: a change to a high-risk path needs a person's approval label.

High-risk paths come from `factory/policy.yaml`. Three more rules need the same label:

- a symbolic link or a submodule link, added or changed anywhere;
- under the records folder, anything but the five record files of a run folder that is
  new in this change;
- an edit to, or the deletion of, a record that already exists on the base branch.
"""

from __future__ import annotations

from collections.abc import Sequence

from factory.gates.model import Change, GateResult
from factory.gates.policy import Policy

GATE = "risk"
RECORD_FILES = frozenset({"intent.md", "spec.md", "verify.md", "decision.md", "run.json"})


def high_risk_changes(
    changes: Sequence[Change], base_runs: frozenset[str], policy: Policy
) -> list[tuple[Change, str]]:
    """Each changed file that is high risk, with the reason."""
    flagged: list[tuple[Change, str]] = []
    for change in changes:
        if change.kind != "file":
            reason = f"A {change.kind} needs a person: the gates cannot see what it points to."
            flagged.append((change, reason))
        elif policy.in_records(change.path):
            run = policy.run_of(change.path)
            if run is None:
                reason = "Only run folders belong under the records folder."
            elif run in base_runs or change.op != "added":
                reason = "Run records are append-only: this run already exists on the base branch."
            elif change.path.rsplit("/", 1)[-1] not in RECORD_FILES or change.path.count("/") != (
                policy.records.count("/") + 1
            ):
                reason = f"A run folder holds only {', '.join(sorted(RECORD_FILES))}."
            else:
                continue
            flagged.append((change, reason))
        elif (rule := policy.high_risk_rule(change.path)) is not None:
            flagged.append((change, rule.reason))
    return flagged


def risk_gate(
    changes: Sequence[Change], base_runs: frozenset[str], policy: Policy, *, approved: bool
) -> GateResult:
    flagged = high_risk_changes(changes, base_runs, policy)
    paths = sorted({change.path for change, _ in flagged})
    data: dict[str, object] = {
        "level": "high" if flagged else "low",
        "approved": approved,
        "paths": paths,
    }
    if not flagged:
        return GateResult(GATE, "pass", "No high-risk path is changed.", data=data)
    details = tuple(
        sorted({f"{change.path} ({change.op}): {reason}" for change, reason in flagged})
    )
    if approved:
        summary = (
            f"{len(paths)} high-risk path(s) changed; the '{policy.approval_label}' label "
            "is present for this commit."
        )
        return GateResult(GATE, "pass", summary, details, data)
    summary = (
        f"{len(paths)} high-risk path(s) changed and the '{policy.approval_label}' label is "
        "not in force. A person must review the change and add the label; a new push "
        "withdraws it."
    )
    return GateResult(GATE, "fail", summary, details, data)
