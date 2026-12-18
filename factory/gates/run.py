"""Run the gates: on a local branch, in a pull request job, or from the base branch.

    python -m factory.gates local    [--base REV] [--head REV] [--json FILE]
    python -m factory.gates approval --base-root DIR --head-root DIR
    python -m factory.gates ci       --base-root DIR --head-root DIR [--json FILE]
    python -m factory.gates anchor   [--json FILE]
    python -m factory.gates reset-approval

`local` compares two commits of this repository and treats the approval label as absent.
`approval` and `ci` run in a `pull_request` job on the merge commit. `approval` runs
first, before anything of the pull request is installed or run: it is the only step
that holds a token, and it asks the API whether the approval label counts for this head.
`ci` then reads the changed files from git and prices both trees, with no token, and
takes the answer of `approval` from the environment. `anchor` runs in a
`pull_request_target` job that has only the base branch on disk: it reads the pull
request through the GitHub API, never executes anything from it, and runs the scope and
risk gates only. `reset-approval` runs in the same kind of job when the head commit
changes, and removes an approval label that is older than that change.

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
from datetime import UTC, datetime
from pathlib import Path

from factory.gates import approval, report
from factory.gates.model import GateResult, Status
from factory.gates.policy import POLICY_PATH, Policy, combine, load_policy, parse_policy
from factory.gates.price import HISTORY_FILE, SnapshotError, price_gate, take_snapshot
from factory.gates.risk import risk_gate
from factory.gates.scope import scope_gate
from factory.gates.sources import (
    ApiSource,
    GhCliTransport,
    GitSource,
    Source,
    SourceError,
    TooManyError,
    Transport,
    UrllibTransport,
    git_environment,
)

MAX_EVENTS = 5000
PRICED_PATHS = ("apps/api/src", "data/seed")
ENVIRONMENT = ("apps/api/uv.lock", "apps/api/pyproject.toml")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
_SHA = re.compile(r"[0-9a-f]{40,64}")
_REF = re.compile(r"\S{1,255}")
APPROVAL_ENV = "FACTORY_APPROVAL"

Snapshot = dict[str, object] | SnapshotError
Pricer = Callable[[], tuple[Snapshot, Snapshot]]


class GateRunError(RuntimeError):
    """The gates could not be run at all. Treated as a failure."""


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
            env=git_environment(),
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise GateRunError(f"git {args[0]} failed") from error
    return done.stdout.decode("utf-8", errors="replace").strip()


def export_tree(repo: Path, commit: str, target: Path) -> None:
    """Write the files a pricing run needs, as they are at `commit`, into `target`: the
    engine and the seed, and the history of published rate tables when it has one."""
    present = [path for path in PRICED_PATHS if _git(repo, "ls-tree", "-d", commit, path)]
    if _git(repo, "ls-tree", commit, "--", HISTORY_FILE):
        present.append(HISTORY_FILE)
    if not present:
        return
    try:
        done = subprocess.run(  # noqa: S603
            ["git", "-C", str(repo), "archive", "--format=tar", commit, "--", *present],  # noqa: S607
            check=True,
            capture_output=True,
            timeout=120,
            env=git_environment(),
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
        if _git(repo, "diff", "--name-only", source.base, source.head, "--", *ENVIRONMENT):
            # One interpreter prices both sides here. That is only a fair comparison while
            # both sides lock the same dependencies, so neither side is run.
            refused = SnapshotError(
                "the dependency lock or the build configuration differs between the two "
                "commits, and a local run has one environment for both; the pull request "
                "job prices each side in its own"
            )
            return refused, refused
        with tempfile.TemporaryDirectory(prefix="factory-price-") as scratch:
            sides: list[Snapshot] = []
            for name, commit in (("base", source.base), ("head", source.head)):
                root = Path(scratch) / name
                root.mkdir()
                export_tree(repo, commit, root)
                sides.append(_snapshot(root, python))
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


def _api(event: dict[str, object]) -> tuple[UrllibTransport, str, int]:
    """The API transport, the repository and the pull request number of an event."""
    pull_request = event["pull_request"]
    assert isinstance(pull_request, dict)
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    number = pull_request.get("number")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise GateRunError("GITHUB_TOKEN is not set")
    if (
        not _REPOSITORY.fullmatch(repository)
        or isinstance(number, bool)
        or not isinstance(number, int)
    ):
        raise GateRunError("the repository or the pull request number is malformed")
    api_url = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    return UrllibTransport(api_url, token), repository, number


def _live(event: dict[str, object]) -> dict[str, object] | None:
    """The pull request as it is now, or None when it cannot be read."""
    try:
        transport, repository, number = _api(event)
        return ApiSource(transport, repository, number, "", "").pull_request()
    except (GateRunError, SourceError):
        return None


def _merge_tip(head_root: Path) -> tuple[str, str]:
    """The base and the pull request's head of the merge commit GitHub checked out."""
    parents = _git(head_root, "rev-list", "--parents", "-n", "1", "HEAD").split()
    if len(parents) != 3:
        raise GateRunError("the checked-out commit is not the pull request's merge commit")
    return parents[1], parents[2]


def run_approval(
    args: argparse.Namespace,
) -> tuple[dict[str, object], list[GateResult], list[str]]:
    """Whether the approval label counts for this head, asked before any code of the pull
    request runs. The answer goes to the step's outputs for the gates step to read."""
    base_root, head_root = Path(args.base_root).resolve(), Path(args.head_root).resolve()
    event = _event()
    _, tip = _merge_tip(head_root)
    policy = combine(_load(base_root), _load(head_root))
    label = policy.approval_label
    if approval.head_sha(event["pull_request"]) != tip:
        raise GateRunError("the checked-out merge commit is not built from the event's head")
    live = _live(event) if approval.started_by_label(event, label) else None
    approved, reason = approval.in_force(event, live, label)
    read_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    answer = f"approved:{tip}" if approved else "absent"
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write(f"approval={answer}\n")
    result = GateResult(
        "approval",
        "pass",
        f"Approval, as read at {read_at}: {reason}.",
        data={"answer": answer, "read_at": read_at, "action": event.get("action")},
    )
    return report.as_record("approval", "", tip, [result], []), [result], []


def run_ci(args: argparse.Namespace) -> tuple[dict[str, object], list[GateResult], list[str]]:
    base_root, head_root = Path(args.base_root).resolve(), Path(args.head_root).resolve()
    event = _event()
    pull_request = event["pull_request"]
    assert isinstance(pull_request, dict)
    base, tip = _merge_tip(head_root)
    if _git(base_root, "rev-parse", "HEAD") != base:
        raise GateRunError("the base tree is not the first parent of the merge commit")
    source = GitSource(head_root, base, "HEAD", history_head=tip)
    base_policy, head_policy = _load(base_root), _load(head_root)
    notes = [] if base_policy is not None else [_bootstrap_note()]
    policy = combine(base_policy, head_policy)
    # The event names the head commit, the checkout is GitHub's test merge of it.
    if approval.head_sha(pull_request) != tip:
        raise GateRunError("the checked-out merge commit is not built from the event's head")
    # The approval was read by the step before, with a token, before anything of the pull
    # request ran. This step holds no token: the pull request's engine runs below it.
    approved = os.environ.get(APPROVAL_ENV) == f"approved:{tip}"
    notes.append(
        f"Approval: the '{policy.approval_label}' label "
        + ("counted for this head" if approved else "did not count for this head")
        + " when the approval step read it, before any code of the pull request ran. This "
        "run does not see a withdrawal after that read; the run the withdrawal starts, and "
        "the anchor, do."
    )

    def pricer() -> tuple[Snapshot, Snapshot]:
        return (
            _snapshot(base_root, args.base_python or sys.executable),
            _snapshot(head_root, args.head_python or sys.executable),
        )

    results = evaluate(source, policy, approved=approved, pricer=pricer)
    return report.as_record("ci", base, tip, results, notes), results, notes


def run_anchor(args: argparse.Namespace) -> tuple[dict[str, object], list[GateResult], list[str]]:
    transport: Transport
    number: object
    event: dict[str, object]
    if args.transport == "gh":
        # For trying the anchor by hand: the event is described on the command line.
        if not args.repository or not args.pr:
            raise GateRunError("--transport gh needs --repository and --pr")
        repository, number = str(args.repository), int(args.pr)
        transport = GhCliTransport()
        event = {"action": args.action, "label": {"name": args.label}}
    else:
        event = _event()
        transport, repository, number = _api(event)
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
    base_ref = base_now.get("ref")
    if not isinstance(head_sha, str) or not isinstance(base_sha, str):
        raise GateRunError("the pull request has no commits to compare")
    if not _SHA.fullmatch(head_sha) or not _SHA.fullmatch(base_sha):
        raise GateRunError("the pull request's commit ids are malformed")
    if not isinstance(base_ref, str) or not _REF.fullmatch(base_ref):
        raise GateRunError("the pull request's base branch could not be read")
    if args.transport == "gh":
        event["pull_request"] = {
            "head": {"sha": head_sha},
            "base": {"sha": base_sha, "ref": base_ref},
        }
    elif approval.head_sha(event.get("pull_request")) != head_sha:
        raise GateRunError(
            "this run is stale: the pull request has moved on since the event that started it"
        )
    elif _base_sha(event.get("pull_request")) != base_sha:
        # The run's name carries the event's base; the record tool counts this run only
        # for that base, so it must be the base judged here.
        raise GateRunError(
            "this run is stale: the base branch has moved on since the event that started it"
        )
    elif _base_ref(event.get("pull_request")) != base_ref:
        # A retarget changes the base branch without changing a commit id.
        raise GateRunError(
            "this run is stale: the pull request targets another base branch than at the "
            "event that started it"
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
        base_ref=base_ref,
    )
    base_policy = _load(Path(args.base_root).resolve())
    if base_policy is None:
        raise GateRunError(f"the base branch has no {POLICY_PATH}")
    head_text = source.head_text(POLICY_PATH)
    head_policy = parse_policy(head_text) if head_text is not None else None
    policy = combine(base_policy, head_policy)
    approved, reason = approval.in_force(event, current, policy.approval_label)
    checkout = (
        _git(Path(args.base_root).resolve(), "rev-parse", "HEAD")
        if args.transport != "gh"
        else "local"
    )
    notes = [
        f"Approval: {reason}.",
        "Read through the API from the base branch; no code of the pull request was run. "
        "The price gate runs in the pull request's own job.",
        f"Policy and gate code: the base branch as checked out at {checkout}.",
    ]
    results = evaluate(source, policy, approved=approved, pricer=None)
    if source.moved():
        raise GateRunError(
            "the pull request changed while it was being read, so what was read may mix "
            "two versions of it; the run for the new version judges it"
        )
    if approved:
        # The label may have been taken off while the gates ran: ask once more.
        still, _ = approval.in_force(event, source.pull_request(), policy.approval_label)
        if not still:
            raise GateRunError(
                "the approval label was withdrawn while the gates ran, so this run does "
                "not count it; the run for that event judges again"
            )
    return report.as_record("anchor", base_sha, head_sha, results, notes), results, notes


def _base_sha(pull_request: object) -> str | None:
    base = pull_request.get("base") if isinstance(pull_request, dict) else None
    sha = base.get("sha") if isinstance(base, dict) else None
    return sha if isinstance(sha, str) and _SHA.fullmatch(sha) else None


def _base_ref(pull_request: object) -> str | None:
    base = pull_request.get("base") if isinstance(pull_request, dict) else None
    ref = base.get("ref") if isinstance(base, dict) else None
    return ref if isinstance(ref, str) and _REF.fullmatch(ref) else None


def _events(pull: ApiSource, repository: str, number: int) -> list[object] | None:
    """The pull request's issue events, or None when there are more than the gates read."""
    try:
        return pull.pages(f"repos/{repository}/issues/{number}/events", MAX_EVENTS)
    except TooManyError:
        return None


def _after_removal(
    pull: ApiSource,
    repository: str,
    number: int,
    label: str,
    first: list[object] | None,
    looked: list[object] | None,
) -> tuple[Status, str]:
    """Look at the events once more after removing the label. The API removes a label by
    its name: a person who added it again between the last look and the removal lost that
    addition too, and the job fails so that this shows. The three listings (the first
    look, the look just before the removal, the look after it) are reconciled in turn:
    what could not be told in the first stays untold, however the later two agree."""
    withdrawn = (
        f"The '{label}' label was withdrawn: the head commit changed after it was added. "
        "A person adds it again after reviewing the new commit."
    )
    later = _events(pull, repository, number)
    if first is None or looked is None or later is None:
        # What happened cannot be told, so the job does not say all is well: a person
        # looks at the label before merging.
        return "fail", (
            f"{withdrawn} There were too many events to tell whether it was added again "
            "while it was being removed, so this job fails: a person checks the label "
            "and adds it again if it was lost."
        )
    added_meanwhile = approval.new_additions(looked, later, label)
    if (
        added_meanwhile is None
        or approval.unclear_additions(first, label)
        or approval.unclear_additions(looked, label)
        or approval.new_additions(first, looked, label) is None
    ):
        # An event that cannot be read in any of the three listings, or one that was
        # listed before and is not now, or is listed again as another event: what
        # happened to the label cannot be told either.
        return "fail", (
            f"{withdrawn} The pull request's events could not all be read, or an event "
            "listed in an earlier look is missing from a later one or changed in it, so "
            "this job cannot tell "
            "whether the label was added again while it was being removed, and fails: "
            "a person checks the label and adds it again if it was lost."
        )
    if added_meanwhile and label not in approval.labels(pull.pull_request()):
        return "fail", (
            f"The '{label}' label was added again while this run removed it, and the "
            "removal, which goes by the label's name, took that addition too. A person "
            "adds it again after checking the head commit."
        )
    return "pass", withdrawn


def run_reset(args: argparse.Namespace) -> tuple[dict[str, object], list[GateResult], list[str]]:
    """Withdraw an approval label that is older than the change of the head commit."""
    event = _event()
    transport, repository, number = _api(event)
    policy = _load(Path(args.base_root).resolve())
    if policy is None:
        raise GateRunError(f"the base branch has no {POLICY_PATH}")
    label = policy.approval_label
    pull = ApiSource(transport, repository, number, "", "")
    pull_request = event["pull_request"]
    assert isinstance(pull_request, dict)
    status: Status = "pass"
    if label not in approval.labels(pull.pull_request()):
        summary = f"The pull request does not carry the '{label}' label; nothing to withdraw."
    elif event.get("action") not in approval.HEAD_CHANGES:
        summary = f"The head commit did not change; the '{label}' label stays."
    else:
        # Too many events to read: withdrawing is the careful side. The listing is kept,
        # and reconciled with the later ones after a removal.
        first = _events(pull, repository, number)
        # A listing that cannot be read as one answer never shows the label fresh: it is
        # taken as stale, and the reconciliation after the removal fails on it.
        if (
            first is None
            or approval.unreadable_listing(first, label)
            or approval.is_stale(first, label, pull_request.get("updated_at"))
        ):
            # Look once more just before removing it: a person may have added the label
            # again, to this head, in the meantime.
            now = pull.pull_request()
            looked = _events(pull, repository, number)
            moved = approval.head_sha(now) != approval.head_sha(pull_request)
            if moved:
                summary = "The head moved on again; the run for that change withdraws the label."
            elif label in approval.labels(now) and (
                looked is None
                or approval.unreadable_listing(looked, label)
                or approval.is_stale(looked, label, pull_request.get("updated_at"))
                # A readable first listing that the second contradicts (an event gone,
                # or listed again with another time or label) cannot show the label
                # fresh either (review 13, finding 6): it is withdrawn, and the
                # reconciliation after the removal fails on the contradiction.
                or (
                    first is not None
                    and not approval.unreadable_listing(first, label)
                    and approval.new_additions(first, looked, label) is None
                )
            ):
                # Between this last look and the removal a person could still add the
                # label again, and the removal by name would take that addition too. The
                # look after the removal makes that show (see approval.py).
                transport.delete(f"repos/{repository}/issues/{number}/labels/{label}")
                status, summary = _after_removal(pull, repository, number, label, first, looked)
            else:
                summary = f"The '{label}' label was added again after this change; it stays."
        else:
            summary = f"The '{label}' label was added after this change of the head; it stays."
    result = GateResult("approval-reset", status, summary)
    return report.as_record("reset", "", "", [result], []), [result], []


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m factory.gates", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    modes = parser.add_subparsers(dest="mode", required=True)

    local = modes.add_parser("local", help="compare two commits of this repository")
    local.add_argument("--repo", default=".")
    local.add_argument("--base", help="default: the merge base with the protected branch")
    local.add_argument("--head", default="HEAD")
    local.add_argument("--python", help="interpreter with the API's dependencies")

    approve = modes.add_parser("approval", help="ask whether the approval label counts")
    approve.add_argument("--base-root", required=True)
    approve.add_argument("--head-root", required=True)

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
    anchor.add_argument("--label", help="label the event names, with --transport gh")

    reset = modes.add_parser("reset-approval", help="withdraw an approval older than the head")
    reset.add_argument("--base-root", default=".")

    for mode in (local, approve, ci, anchor, reset):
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
        runners = {
            "local": run_local,
            "approval": run_approval,
            "ci": run_ci,
            "anchor": run_anchor,
            "reset-approval": run_reset,
        }
        runner = runners[args.mode]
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
