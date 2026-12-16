"""Run the gates: on a local branch, in a pull request job, or from the base branch.

    python -m factory.gates local  [--base REV] [--head REV] [--json FILE]
    python -m factory.gates ci     --base-root DIR --head-root DIR [--json FILE]
    python -m factory.gates anchor [--json FILE]

`local` compares two commits of this repository and treats the approval label as absent.
`ci` runs in a `pull_request` job on the merge commit: it reads the changed files from
git and prices both trees. `anchor` runs in a `pull_request_target` job that has only the
base branch on disk: it reads the pull request through the GitHub API, never executes
anything from it, and runs the scope and risk gates only.

The exit code is 0 when no gate failed and 1 otherwise, including on any error.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import secrets
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from factory.gates import report
from factory.gates.model import GateResult
from factory.gates.policy import POLICY_PATH, Policy, combine, load_policy, parse_policy
from factory.gates.price import SnapshotError, price_gate, take_snapshot
from factory.gates.risk import risk_gate
from factory.gates.scope import scope_gate
from factory.gates.sources import (
    ApiSource,
    GhCliTransport,
    GitSource,
    Source,
    Transport,
    UrllibTransport,
)

LABEL_EVENTS = ("labeled", "unlabeled")
PRICED_PATHS = ("apps/api/src", "data/seed")
ENVIRONMENT = ("apps/api/uv.lock", "apps/api/pyproject.toml")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
_SHA = re.compile(r"[0-9a-f]{40,64}")

Snapshot = dict[str, object] | SnapshotError
Pricer = Callable[[], tuple[Snapshot, Snapshot]]


class GateRunError(RuntimeError):
    """The gates could not be run at all. Treated as a failure."""


def approval_in_force(action: str | None, labels: Sequence[str], label: str) -> bool:
    """Whether the approval label counts for the commit under review.

    It counts only in a run that a label event started. A run started by a push, or by
    opening or reopening the pull request, never counts it, so an approval given for
    one commit does not carry over to the next.
    """
    return action in LABEL_EVENTS and label in labels


def evaluate(
    source: Source, policy: Policy, *, approved: bool, pricer: Pricer | None
) -> list[GateResult]:
    changes = source.changes()
    base_runs = source.base_runs(policy.records)
    scope, spec = scope_gate(changes, base_runs, policy, source.head_text, source.history)
    results = [scope, risk_gate(changes, base_runs, policy, approved=approved)]
    if pricer is not None:
        base, head = pricer()
        declared = spec is not None and spec.price_change
        results.append(
            price_gate(
                base,
                head,
                declared=declared,
                approved=approved,
                label=policy.approval_label,
                protected=lambda path: policy.high_risk_rule(path) is not None,
            )
        )
    return results


def _snapshot(root: Path, python: str) -> Snapshot:
    try:
        return take_snapshot(root, python)
    except SnapshotError as error:
        return error


def _git(repo: Path, *args: str) -> str:
    try:
        done = subprocess.run(  # noqa: S603
            ["git", "-C", str(repo), *args],  # noqa: S607
            check=True,
            capture_output=True,
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise GateRunError(f"git {args[0]} failed") from error
    return done.stdout.decode("utf-8", errors="replace").strip()


def export_tree(repo: Path, commit: str, target: Path) -> None:
    """Write the files a pricing run needs, as they are at `commit`, into `target`."""
    present = [path for path in PRICED_PATHS if _git(repo, "ls-tree", "-d", commit, path)]
    if not present:
        return
    try:
        done = subprocess.run(  # noqa: S603
            ["git", "-C", str(repo), "archive", "--format=tar", commit, "--", *present],  # noqa: S607
            check=True,
            capture_output=True,
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise GateRunError("git archive failed") from error
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
        archive.extractall(target, filter="data")


def _load(root: Path) -> Policy | None:
    return load_policy(root)


def _default_python(repo: Path) -> str:
    candidate = repo / "apps" / "api" / ".venv" / "bin" / "python"
    return str(candidate) if candidate.is_file() else sys.executable


def run_local(args: argparse.Namespace) -> tuple[dict[str, object], list[GateResult], list[str]]:
    repo = Path(args.repo).resolve()
    head_policy = _load(repo)
    if head_policy is None:
        raise GateRunError(f"{POLICY_PATH} not found in {repo}")
    base = args.base or _git(
        repo, "merge-base", f"origin/{head_policy.protected_branch}", args.head
    )
    source = GitSource(repo, base, args.head)
    base_text = source.base_text(POLICY_PATH)
    base_policy = parse_policy(base_text) if base_text is not None else None
    notes = [] if base_policy is not None else [_bootstrap_note()]
    notes.append("Run locally: the approval label is treated as absent.")
    policy = combine(base_policy, head_policy)
    python = args.python or _default_python(repo)

    def pricer() -> tuple[Snapshot, Snapshot]:
        with tempfile.TemporaryDirectory(prefix="factory-price-") as scratch:
            sides: list[Snapshot] = []
            for name, commit in (("base", source.base), ("head", source.head)):
                root = Path(scratch) / name
                root.mkdir()
                export_tree(repo, commit, root)
                sides.append(_snapshot(root, python))
            if _git(repo, "diff", "--name-only", source.base, source.head, "--", *ENVIRONMENT):
                # One interpreter prices both sides here. That is only a fair comparison
                # while both sides lock the same dependencies.
                sides[1] = SnapshotError(
                    "the dependency lock or the build configuration differs between the two "
                    "commits, and a local run has one environment for both; the pull "
                    "request job prices each side in its own"
                )
            return sides[0], sides[1]

    results = evaluate(source, policy, approved=False, pricer=pricer)
    return report.as_record("local", source.base, source.head, results, notes), results, notes


def _bootstrap_note() -> str:
    return (
        "Bootstrap: the base branch has no policy file, so this change is judged by the "
        "policy it introduces."
    )


def _event() -> dict[str, object]:
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path:
        raise GateRunError("GITHUB_EVENT_PATH is not set")
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("pull_request"), dict):
        raise GateRunError("the event is not a pull request event")
    return data


def _action(event: dict[str, object]) -> str | None:
    action = event.get("action")
    return action if isinstance(action, str) else None


def _labels(pull_request: dict[str, object]) -> list[str]:
    raw = pull_request.get("labels")
    if not isinstance(raw, list):
        return []
    return [
        item["name"] for item in raw if isinstance(item, dict) and isinstance(item.get("name"), str)
    ]


def run_ci(args: argparse.Namespace) -> tuple[dict[str, object], list[GateResult], list[str]]:
    base_root, head_root = Path(args.base_root).resolve(), Path(args.head_root).resolve()
    event = _event()
    pull_request = event["pull_request"]
    assert isinstance(pull_request, dict)
    action = _action(event)
    parents = _git(head_root, "rev-list", "--parents", "-n", "1", "HEAD").split()
    if len(parents) != 3:
        raise GateRunError("the checked-out commit is not the pull request's merge commit")
    _, base, tip = parents
    if _git(base_root, "rev-parse", "HEAD") != base:
        raise GateRunError("the base tree is not the first parent of the merge commit")
    source = GitSource(head_root, base, "HEAD", history_head=tip)
    base_policy, head_policy = _load(base_root), _load(head_root)
    notes = [] if base_policy is not None else [_bootstrap_note()]
    policy = combine(base_policy, head_policy)
    approved = approval_in_force(action, _labels(pull_request), policy.approval_label)
    notes.append(_approval_note(action, approved, policy))

    def pricer() -> tuple[Snapshot, Snapshot]:
        return (
            _snapshot(base_root, args.base_python or sys.executable),
            _snapshot(head_root, args.head_python or sys.executable),
        )

    results = evaluate(source, policy, approved=approved, pricer=pricer)
    return report.as_record("ci", base, tip, results, notes), results, notes


def _approval_note(action: str | None, approved: bool, policy: Policy) -> str:
    state = "in force" if approved else "not in force"
    return (
        f"Event '{action}': the '{policy.approval_label}' label is {state}. It counts only "
        "in a run started by a label event; a push withdraws it."
    )


def run_anchor(args: argparse.Namespace) -> tuple[dict[str, object], list[GateResult], list[str]]:
    transport: Transport
    number: object
    action: str | None
    event_head: object = None
    if args.transport == "gh":
        if not args.repository or not args.pr:
            raise GateRunError("--transport gh needs --repository and --pr")
        repository, number, action = str(args.repository), int(args.pr), args.action
        transport = GhCliTransport()
    else:
        event = _event()
        pull_request = event["pull_request"]
        assert isinstance(pull_request, dict)
        repository = os.environ.get("GITHUB_REPOSITORY", "")
        number = pull_request.get("number")
        action = _action(event)
        head = pull_request.get("head")
        event_head = head.get("sha") if isinstance(head, dict) else None
        token = os.environ.get("GITHUB_TOKEN", "")
        if not token:
            raise GateRunError("GITHUB_TOKEN is not set")
        transport = UrllibTransport(
            os.environ.get("GITHUB_API_URL", "https://api.github.com"), token
        )
    if (
        not _REPOSITORY.fullmatch(repository)
        or isinstance(number, bool)
        or not isinstance(number, int)
    ):
        raise GateRunError("the repository or the pull request number is malformed")

    current = ApiSource(transport, repository, number, "", "").pull_request()
    head_now, base_now = current.get("head"), current.get("base")
    if not isinstance(head_now, dict) or not isinstance(base_now, dict):
        raise GateRunError("the pull request could not be read")
    head_sha, base_sha = head_now.get("sha"), base_now.get("sha")
    if not isinstance(head_sha, str) or not isinstance(base_sha, str):
        raise GateRunError("the pull request has no commits to compare")
    if not _SHA.fullmatch(head_sha) or not _SHA.fullmatch(base_sha):
        raise GateRunError("the pull request's commit ids are malformed")
    if event_head is not None and event_head != head_sha:
        raise GateRunError(
            "this run is stale: the pull request has moved on since the event that started it"
        )

    counts = {key: current.get(key) for key in ("changed_files", "commits")}
    if any(isinstance(v, bool) or not isinstance(v, int) for v in counts.values()):
        raise GateRunError("the pull request does not report how many files and commits it has")
    source = ApiSource(
        transport,
        repository,
        number,
        base_sha,
        head_sha,
        files=counts["changed_files"],  # type: ignore[arg-type]
        commits=counts["commits"],  # type: ignore[arg-type]
    )
    base_policy = _load(Path(args.base_root).resolve())
    if base_policy is None:
        raise GateRunError(f"the base branch has no {POLICY_PATH}")
    head_text = source.head_text(POLICY_PATH)
    head_policy = parse_policy(head_text) if head_text is not None else None
    policy = combine(base_policy, head_policy)
    approved = approval_in_force(action, _labels(current), policy.approval_label)
    notes = [
        _approval_note(action, approved, policy),
        "Read through the API from the base branch; no code of the pull request was run. "
        "The price gate runs in the pull request's own job.",
    ]
    results = evaluate(source, policy, approved=approved, pricer=None)
    if source.moved():
        raise GateRunError(
            "the pull request changed while it was being read, so what was read may mix "
            "two versions of it; the run for the new version judges it"
        )
    return report.as_record("anchor", base_sha, head_sha, results, notes), results, notes


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m factory.gates", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    modes = parser.add_subparsers(dest="mode", required=True)

    local = modes.add_parser("local", help="compare two commits of this repository")
    local.add_argument("--repo", default=".")
    local.add_argument("--base", help="default: the merge base with the protected branch")
    local.add_argument("--head", default="HEAD")
    local.add_argument("--python", help="interpreter with the API's dependencies")

    ci = modes.add_parser("ci", help="judge the merge commit of a pull request")
    ci.add_argument("--base-root", required=True)
    ci.add_argument("--head-root", required=True)
    ci.add_argument("--base-python")
    ci.add_argument("--head-python")

    anchor = modes.add_parser("anchor", help="judge a pull request through the API")
    anchor.add_argument("--base-root", default=".")
    anchor.add_argument("--transport", choices=("token", "gh"), default="token")
    anchor.add_argument("--repository", help="owner/name, with --transport gh")
    anchor.add_argument("--pr", help="pull request number, with --transport gh")
    anchor.add_argument("--action", help="event action to assume, with --transport gh")

    for mode in (local, ci, anchor):
        mode.add_argument("--json", dest="json_file", help="also write the results to this file")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    token = secrets.token_hex(16)
    if in_actions:
        # Nothing the gates print may be read as a workflow command.
        print(f"::stop-commands::{token}", flush=True)
    try:
        runner = {"local": run_local, "ci": run_ci, "anchor": run_anchor}[args.mode]
        try:
            record, results, notes = runner(args)
        except Exception as error:  # any error at all is a failed gate
            detail = f"{type(error).__name__}: {error}"
            summary = "The gates could not run; that counts as a failure."
            results = [GateResult("gates", "fail", summary, (detail,))]
            notes = []
            record = report.as_record(args.mode, "", "", results, notes)
        print(report.as_text(results))
        for note in notes:
            print(f"Note: {report.clean(note)}")
        if args.json_file:
            Path(args.json_file).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
        if in_actions and summary_file:
            with Path(summary_file).open("a", encoding="utf-8") as handle:
                handle.write(report.as_markdown(f"Factory gates ({args.mode})", results, notes))
        return 0 if report.passed(results) else 1
    finally:
        if in_actions:
            print(f"::{token}::", flush=True)
