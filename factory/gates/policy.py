"""The risk policy: which paths need a person's approval (`factory/policy.yaml`)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from factory.gates import patterns
from factory.gates.subset_yaml import SubsetYamlError, parse

POLICY_PATH = "factory/policy.yaml"
# The label is put into an API address and the branch into a git revision.
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,49}")
_BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,99}")
# A required check is a job of one workflow file: `<file>.yml/<job id>`.
_CHECK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.ya?ml/[A-Za-z0-9_][A-Za-z0-9_-]*")
_KEYS = {
    "version",
    "approval_label",
    "protected_branch",
    "max_returns",
    "required_checks",
    "pull_request_target_workflows",
    "records",
    "high",
}
TARGET_EVENT = "pull_request_target"
PULL_REQUEST_EVENT = "pull_request"


class PolicyError(ValueError):
    """The policy file is missing a field or holds something the gates do not understand."""


@dataclass(frozen=True)
class HighRisk:
    path: str
    reason: str


@dataclass(frozen=True)
class Policy:
    approval_label: str
    protected_branch: str
    max_returns: int
    required_checks: tuple[str, ...]
    records: str
    high: tuple[HighRisk, ...]
    # Workflows of required checks that run on `pull_request_target`; every other one
    # counts only from a `pull_request` run.
    target_workflows: tuple[str, ...] = ()

    def event_of(self, workflow: str) -> str:
        """The one event a run of this required workflow must come from."""
        return TARGET_EVENT if workflow in self.target_workflows else PULL_REQUEST_EVENT

    def high_risk_rule(self, path: str) -> HighRisk | None:
        """The first high-risk entry that covers `path`, compared without regard to case."""
        for entry in self.high:
            if patterns.matches(entry.path, path, casefold=True):
                return entry
        return None

    def in_records(self, path: str) -> bool:
        """Whether `path` lies under the records folder (exact case: anything else that
        only looks like it falls through to the high-risk entries)."""
        return path.startswith(self.records)

    def run_of(self, path: str) -> str | None:
        """The run id when `path` lies inside a run folder, else None."""
        if not self.in_records(path):
            return None
        run_id, slash, rest = path[len(self.records) :].partition("/")
        return run_id if slash and rest else None


def _text(document: dict[str, object], key: str) -> str:
    value = document.get(key)
    if not isinstance(value, str) or not value:
        raise PolicyError(f"'{key}' must be a non-empty string")
    return value


def parse_policy(text: str) -> Policy:
    try:
        document: dict[str, object] = dict(parse(text))
    except SubsetYamlError as error:
        raise PolicyError(str(error)) from error
    if unknown := sorted(set(document) - _KEYS):
        raise PolicyError(f"unknown keys: {', '.join(unknown)}")
    version = document.get("version")
    if isinstance(version, bool) or version != 1:
        raise PolicyError("'version' must be the number 1")
    max_returns = document.get("max_returns")
    if isinstance(max_returns, bool) or not isinstance(max_returns, int):
        raise PolicyError("'max_returns' must be a whole number")
    records = _text(document, "records")
    label, branch = _text(document, "approval_label"), _text(document, "protected_branch")
    if not _LABEL.fullmatch(label):
        raise PolicyError("'approval_label' may hold letters, digits, '.', '_' and '-' only")
    if not _BRANCH.fullmatch(branch) or ".." in branch:
        raise PolicyError("'protected_branch' is not a plain branch name")
    checks = document.get("required_checks")
    if (
        not isinstance(checks, list)
        or not checks
        or not all(isinstance(name, str) and _CHECK.fullmatch(name) for name in checks)
        or len(set(checks)) != len(checks)
    ):
        raise PolicyError(
            "'required_checks' must be a non-empty list of distinct '<workflow file>/<job>'"
        )
    targets = document.get("pull_request_target_workflows", [])
    workflows = {str(name).split("/", 1)[0] for name in checks}
    if (
        not isinstance(targets, list)
        or not all(isinstance(name, str) and name in workflows for name in targets)
        or len(set(targets)) != len(targets)
    ):
        raise PolicyError(
            "'pull_request_target_workflows' must list distinct workflow files of the "
            "required checks"
        )
    entries = document.get("high")
    if not isinstance(entries, list) or not entries:
        raise PolicyError("'high' must be a non-empty list")
    high: list[HighRisk] = []
    try:
        if not records.endswith("/"):
            raise PolicyError("'records' must be a directory and end with '/'")
        patterns.validate(records)
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != {"path", "reason"}:
                raise PolicyError("each 'high' entry needs exactly 'path' and 'reason'")
            path, reason = entry["path"], entry["reason"]
            if not isinstance(path, str) or not isinstance(reason, str) or not reason:
                raise PolicyError("'path' and 'reason' must be strings")
            high.append(HighRisk(patterns.validate(path), reason))
    except patterns.PatternError as error:
        raise PolicyError(str(error)) from error
    return Policy(
        approval_label=label,
        protected_branch=branch,
        max_returns=max_returns,
        required_checks=tuple(str(name) for name in checks),
        records=records,
        high=tuple(high),
        target_workflows=tuple(str(name) for name in targets),
    )


def combine(base: Policy | None, head: Policy | None) -> Policy:
    """The policy a change is judged by: the base branch's, plus anything the change adds.

    A pull request can make the rules stricter for itself but never looser, because every
    high-risk entry and every required check of the base branch stays in force. The base
    branch's label, branch, limit and records folder win. Only a pull request that
    introduces the policy file is judged by its own copy.
    """
    if base is None and head is None:
        raise PolicyError(f"{POLICY_PATH} not found on either side of the change")
    if base is None or head is None:
        chosen = base or head
        assert chosen is not None
        return chosen
    seen = {entry.path.casefold() for entry in base.high}
    added = tuple(entry for entry in head.high if entry.path.casefold() not in seen)
    # The event of a workflow the base branch already requires is the base branch's.
    known = {name.split("/", 1)[0] for name in base.required_checks}
    return Policy(
        approval_label=base.approval_label,
        protected_branch=base.protected_branch,
        max_returns=base.max_returns,
        required_checks=base.required_checks
        + tuple(name for name in head.required_checks if name not in base.required_checks),
        records=base.records,
        high=base.high + added,
        target_workflows=base.target_workflows
        + tuple(name for name in head.target_workflows if name not in known),
    )


def load_policy(root: Path) -> Policy | None:
    """Read the policy of a checked-out tree, or None when the tree has none."""
    path = root / POLICY_PATH
    if not path.is_file():
        return None
    return parse_policy(path.read_text(encoding="utf-8"))
