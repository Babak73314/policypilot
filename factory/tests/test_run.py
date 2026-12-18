"""The gates end to end: fixture diffs on a copied tree, the pull request job and the
base-anchored job."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from conftest import REPO, apply_fixture, commit, git, spec_text, write
from factory.gates import run

LABEL = "human-approved"


def local(tree: Path, base: str, tmp_path: Path) -> tuple[int, dict[str, dict[str, object]]]:
    output = tmp_path / "gates.json"
    code = run.main(["local", "--repo", str(tree), "--base", base, "--json", str(output)])
    return code, json.loads(output.read_text())["gates"]


def statuses(gates: dict[str, dict[str, object]]) -> dict[str, object]:
    return {name: result["status"] for name, result in gates.items()}


# --------------------------------------------------------------------------- fixtures, locally


def test_fixture_in_scope_passes_every_gate(tree: Path, tmp_path: Path) -> None:
    base = git(tree, "rev-parse", "HEAD")
    apply_fixture(tree, "in-scope")
    code, gates = local(tree, base, tmp_path)
    assert code == 0
    assert statuses(gates) == {"scope": "pass", "risk": "pass", "price": "pass"}
    assert gates["risk"]["data"]["level"] == "low"
    assert gates["price"]["data"]["differences"] == 0


def test_fixture_out_of_scope_fails_the_scope_gate_only(tree: Path, tmp_path: Path) -> None:
    base = git(tree, "rev-parse", "HEAD")
    apply_fixture(tree, "out-of-scope")
    code, gates = local(tree, base, tmp_path)
    assert code == 1
    assert statuses(gates) == {"scope": "fail", "risk": "pass", "price": "pass"}
    assert gates["scope"]["details"] == ["outside the spec's allowed paths: scripts/extra_tool.py"]


def test_fixture_silent_price_change_is_stopped_by_risk_and_price(
    tree: Path, tmp_path: Path
) -> None:
    """The spec lists the engine and the golden file, so the scope gate alone would let
    this through. The risk gate and the price gate do not."""
    base = git(tree, "rev-parse", "HEAD")
    apply_fixture(tree, "silent-price-change")
    code, gates = local(tree, base, tmp_path)
    assert code == 1
    assert statuses(gates) == {"scope": "pass", "risk": "fail", "price": "fail"}
    assert gates["risk"]["data"]["paths"] == [
        "apps/api/src/policypilot/domain/rating/engine.py",
        "apps/api/tests/unit/rating/golden.yaml",
    ]
    assert gates["price"]["data"]["declared"] is False
    assert gates["price"]["data"]["differences"] > 100


def test_fixture_declared_price_change_still_needs_the_label(tree: Path, tmp_path: Path) -> None:
    base = git(tree, "rev-parse", "HEAD")
    apply_fixture(tree, "declared-price-change")
    code, gates = local(tree, base, tmp_path)
    assert code == 1
    assert statuses(gates) == {"scope": "pass", "risk": "fail", "price": "fail"}
    assert gates["price"]["data"]["declared"] is True
    assert "label is not in force" in gates["price"]["summary"]


def test_a_change_by_hand_skips_scope_and_still_runs_risk_and_price(
    tree: Path, tmp_path: Path
) -> None:
    """A pull request opened by hand has no run folder. Only the scope gate is skipped."""
    base = git(tree, "rev-parse", "HEAD")
    apply_fixture(tree, "silent-price-change", with_run=False)
    code, gates = local(tree, base, tmp_path)
    assert code == 1
    assert statuses(gates) == {"scope": "skipped", "risk": "fail", "price": "fail"}
    assert gates["price"]["data"]["unversioned"]
    assert "unchanged rate-table version and engine version" in gates["price"]["summary"]

    write(tree, "docs/by-hand.md", "A harmless change made by hand.\n")
    harmless_base = commit(tree, "reset point")
    write(tree, "docs/by-hand.md", "A second harmless change.\n")
    commit(tree, "by hand")
    code, gates = local(tree, harmless_base, tmp_path)
    assert code == 0
    assert statuses(gates) == {"scope": "skipped", "risk": "pass", "price": "pass"}


def test_weakening_the_policy_does_not_help_the_change_that_does_it(
    tree: Path, tmp_path: Path
) -> None:
    base = git(tree, "rev-parse", "HEAD")
    policy = tree / "factory/policy.yaml"
    kept = [
        line
        for line in policy.read_text().split("\n")
        if "domain/rating/" not in line and "computes every premium" not in line
    ]
    policy.write_text("\n".join(kept))
    git(
        tree,
        "apply",
        "--exclude=factory/runs/*",
        str(REPO / "factory/tests/fixtures/silent-price-change.diff"),
    )
    commit(tree, "weaken the policy and change the engine")
    code, gates = local(tree, base, tmp_path)
    assert code == 1
    assert "apps/api/src/policypilot/domain/rating/engine.py" in gates["risk"]["data"]["paths"]
    assert "factory/policy.yaml" in gates["risk"]["data"]["paths"]


def test_an_error_is_a_failure(
    tree: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = run.main(["local", "--repo", str(tree), "--base", "no-such-commit"])
    assert code == 1
    assert "could not run" in capsys.readouterr().out


class Then:
    """An answer that changes: each value once, in order, and the last from then on."""

    def __init__(self, *values: object) -> None:
        self.values = list(values)

    def next(self) -> object:
        return self.values.pop(0) if len(self.values) > 1 else self.values[0]


class Canned:
    """Stands in for the API: fixed answers by path, and a note of what was deleted."""

    def __init__(self, answers: dict[str, object]) -> None:
        self.answers = answers
        self.deleted: list[str] = []

    def json(self, path: str, query: Mapping[str, str | int] | None = None) -> object:
        answer = self.answers.get(path)
        return answer.next() if isinstance(answer, Then) else answer

    def text(self, path: str, query: Mapping[str, str | int] | None = None) -> str | None:
        answer = self.answers.get(path)
        return answer if isinstance(answer, str) else None

    def delete(self, path: str) -> bool:
        self.deleted.append(path)
        return True


def api(monkeypatch: pytest.MonkeyPatch, answers: dict[str, object]) -> Canned:
    """Let the gates read `answers` where they would call the GitHub API."""
    canned = Canned(answers)
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/name")
    monkeypatch.setenv("GITHUB_TOKEN", "not-a-real-token")
    monkeypatch.setattr(run, "UrllibTransport", lambda *_: canned)
    return canned


# --------------------------------------------------------------------------- pull request job


def merge_ref(tree: Path, fixture: str, tmp_path: Path) -> tuple[Path, Path]:
    """Build what a `pull_request` job sees: the merge commit in one folder and its
    first parent, the base, in another."""
    git(tree, "switch", "--quiet", "-c", "work")
    apply_fixture(tree, fixture)
    git(tree, "switch", "--quiet", "main")
    write(tree, "docs/meanwhile.md", "The base branch moved on.\n")
    commit(tree, "meanwhile on main")
    git(tree, "switch", "--quiet", "--detach", "main")
    git(tree, "merge", "--quiet", "--no-ff", "-m", "test merge", "work")
    base_root = tmp_path / "base"
    git(tree, "worktree", "add", "--quiet", "--detach", str(base_root), "HEAD^1")
    return base_root, tree


def event(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    *,
    head: str,
    label: str | None = None,
    now: tuple[list[str], str] | None = None,
) -> None:
    """The event that starts a pull request job: its action, the head commit it names and
    the label it is about. `now` is the pull request as the API shows it during the run,
    its labels and its head; without it the API has no answer."""
    payload: dict[str, object] = {
        "action": action,
        "pull_request": {"number": 7, "head": {"sha": head}},
    }
    if label is not None:
        payload["label"] = {"name": label}
    path = tmp_path / "event.json"
    path.write_text(json.dumps(payload))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    answers: dict[str, object] = {}
    if now is not None:
        labels, live_head = now
        answers["repos/owner/name/pulls/7"] = {
            "head": {"sha": live_head},
            "labels": [{"name": name} for name in labels],
        }
    api(monkeypatch, answers)


def ci(
    base_root: Path, head_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[int, dict[str, dict[str, object]]]:
    """Run the job's two steps as the workflow does: `approval` with a token, writing its
    answer to the step's outputs, then `ci` with that answer and no token."""
    roots = ["--base-root", str(base_root), "--head-root", str(head_root)]
    outputs = tmp_path / "outputs.txt"
    outputs.write_text("")
    monkeypatch.setenv("GITHUB_OUTPUT", str(outputs))
    assert run.main(["approval", *roots]) == 0
    answer = dict(line.split("=", 1) for line in outputs.read_text().splitlines())["approval"]
    with monkeypatch.context() as step:
        step.delenv("GITHUB_TOKEN", raising=False)
        step.setenv(run.APPROVAL_ENV, answer)
        step.setattr(run, "UrllibTransport", None)  # no API in this step
        output = tmp_path / "ci.json"
        code = run.main(["ci", *roots, "--json", str(output)])
    return code, json.loads(output.read_text())["gates"]


def tip_of(head_root: Path) -> str:
    """The pull request's head commit: the second parent of the merge commit."""
    return git(head_root, "rev-parse", "HEAD^2")


def test_the_pull_request_job_judges_the_merge_commit(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base_root, head_root = merge_ref(tree, "declared-price-change", tmp_path)
    tip = tip_of(head_root)

    event(tmp_path, monkeypatch, "synchronize", head=tip, now=([LABEL], tip))
    code, gates = ci(base_root, head_root, tmp_path, monkeypatch)
    assert code == 1
    assert statuses(gates) == {"scope": "pass", "risk": "fail", "price": "fail"}

    event(tmp_path, monkeypatch, "labeled", head=tip, label=LABEL, now=([LABEL], tip))
    code, gates = ci(base_root, head_root, tmp_path, monkeypatch)
    assert code == 0
    assert statuses(gates) == {"scope": "pass", "risk": "pass", "price": "pass"}
    assert gates["price"]["data"]["differences"] > 0


@pytest.mark.parametrize(
    ("action", "label", "labels_now", "head_moved", "why"),
    [
        # A label left on the pull request, and an event about another label.
        ("labeled", "documentation", [LABEL, "documentation"], False, "not started by"),
        ("unlabeled", "documentation", [LABEL], False, "not started by"),
        # The event that added the label, run again after the label was withdrawn.
        ("labeled", LABEL, [], False, "no longer on"),
        # The same, run again after a push.
        ("labeled", LABEL, [LABEL], True, "new head commit"),
        # The pull request cannot be read.
        ("labeled", LABEL, None, False, "could not be read"),
    ],
)
def test_the_pull_request_job_counts_the_label_only_for_the_commit_it_was_added_to(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    action: str,
    label: str,
    labels_now: list[str] | None,
    head_moved: bool,
    why: str,
) -> None:
    base_root, tree, tip = policy_edit(small, tmp_path)
    now = None if labels_now is None else (labels_now, "c" * 40 if head_moved else tip)
    event(tmp_path, monkeypatch, action, head=tip, label=label, now=now)
    code, gates = ci(base_root, tree, tmp_path, monkeypatch)
    assert code == 1
    assert gates["risk"]["status"] == "fail"
    assert why in capsys.readouterr().out


def test_the_label_does_not_excuse_an_undeclared_price_change(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base_root, head_root = merge_ref(tree, "silent-price-change", tmp_path)
    tip = tip_of(head_root)
    event(tmp_path, monkeypatch, "labeled", head=tip, label=LABEL, now=([LABEL], tip))
    code, gates = ci(base_root, head_root, tmp_path, monkeypatch)
    assert code == 1
    assert statuses(gates) == {"scope": "pass", "risk": "pass", "price": "fail"}


def test_the_pull_request_job_refuses_a_commit_that_is_not_a_merge(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    event(tmp_path, monkeypatch, "opened", head="a" * 40)
    code = run.main(["ci", "--base-root", str(tree), "--head-root", str(tree)])
    assert code == 1
    assert "not the pull request's merge commit" in capsys.readouterr().out


def test_the_pull_request_job_refuses_a_merge_of_another_head(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base_root, head_root = merge_ref(tree, "in-scope", tmp_path)
    event(tmp_path, monkeypatch, "labeled", head="c" * 40, label=LABEL, now=([LABEL], "c" * 40))
    for mode in ("approval", "ci"):
        code = run.main([mode, "--base-root", str(base_root), "--head-root", str(head_root)])
        assert code == 1
        assert "not built from the event's head" in capsys.readouterr().out


def policy_edit(small: Callable[[], Path], tmp_path: Path) -> tuple[Path, Path, str]:
    """A merge commit whose pull request edits the policy (a high-risk path)."""
    tree = small()
    git(tree, "switch", "--quiet", "-c", "work")
    write(tree, "factory/policy.yaml", (tree / "factory/policy.yaml").read_text() + "# edited\n")
    commit(tree, "edit the policy")
    git(tree, "switch", "--quiet", "--detach", "main")
    git(tree, "merge", "--quiet", "--no-ff", "-m", "test merge", "work")
    base_root = tmp_path / "base"
    git(tree, "worktree", "add", "--quiet", "--detach", str(base_root), "HEAD^1")
    return base_root, tree, tip_of(tree)


@pytest.mark.parametrize(
    ("answer", "risk"),
    [
        ("approved:{tip}", "pass"),
        ("approved:" + "c" * 40, "fail"),
        ("approved", "fail"),
        ("", "fail"),
    ],
)
def test_the_gates_step_counts_only_an_answer_for_its_own_head(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answer: str,
    risk: str,
) -> None:
    """The approval step's answer names the head it was given for; the gates step holds
    no token and cannot ask again."""
    base_root, head_root, tip = policy_edit(small, tmp_path)
    event(tmp_path, monkeypatch, "synchronize", head=tip)
    monkeypatch.delenv("GITHUB_TOKEN")
    monkeypatch.setenv(run.APPROVAL_ENV, answer.format(tip=tip))
    output = tmp_path / "ci.json"
    run.main(
        ["ci", "--base-root", str(base_root), "--head-root", str(head_root), "--json", str(output)]
    )
    assert json.loads(output.read_text())["gates"]["risk"]["status"] == risk


def test_output_in_actions_cannot_issue_workflow_commands(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base = git(tree, "rev-parse", "HEAD")
    write(tree, "::error::docs`<b>x.md", "a file whose name tries to be a command\n")
    write(tree, ".github/`evil`.yml", "x\n")
    commit(tree, "odd names")
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert run.main(["local", "--repo", str(tree), "--base", base]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("::stop-commands::")
    assert lines[-1] == f"::{lines[0].removeprefix('::stop-commands::')}::"
    assert not any(line.startswith("::") for line in lines[1:-1])
    rendered = summary.read_text()
    assert "`evil`" not in rendered
    assert ".github/'evil'.yml" in rendered
    assert rendered.count("```") == 2


# --------------------------------------------------------------------------- base-anchored job

RUN = "20261201-0900-add-note"


def tree(files: list[dict[str, str]], side: str) -> dict[str, object]:
    """A commit tree that holds the paths the file list puts on that side."""
    skip = "removed" if side == "head" else "added"
    paths = sorted(entry["filename"] for entry in files if entry["status"] != skip)
    entries = [{"path": path, "mode": "100644", "type": "blob"} for path in paths]
    return {"tree": entries, "truncated": False}


def pull_request(
    files: list[dict[str, str]], *, labels: list[str], spec: str | None
) -> dict[str, object]:
    head, base, first = "a" * 40, "b" * 40, "1" * 40
    run_files = [f for f in files if f["filename"].startswith("factory/runs/")]
    other = [f for f in files if not f["filename"].startswith("factory/runs/")]
    return {
        "repos/owner/name/pulls/7": {
            "head": {"sha": head},
            "base": {"sha": base, "ref": "main"},
            "labels": [{"name": name} for name in labels],
            "changed_files": len(files),
            "commits": 2,
        },
        "repos/owner/name/pulls/7/files": files,
        "repos/owner/name/pulls/7/commits": [
            {"sha": first, "parents": [{"sha": base}]},
            {"sha": head, "parents": [{"sha": first}]},
        ],
        f"repos/owner/name/commits/{first}": {"files": run_files},
        f"repos/owner/name/commits/{head}": {"files": other},
        f"repos/owner/name/git/trees/{head}": tree(files, "head"),
        f"repos/owner/name/git/trees/{base}": tree(files, "base"),
        f"repos/owner/name/compare/{base}...{head}": {"merge_base_commit": {"sha": base}},
        f"repos/owner/name/contents/factory/runs/{RUN}/spec.md": spec,
    }


def anchor(
    answers: dict[str, object],
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    *,
    label: str | None = None,
    event_head: str = "a" * 40,
    event_base: str = "b" * 40,
    event_base_ref: str = "main",
) -> tuple[int, dict[str, object]]:
    base_root = small()
    payload: dict[str, object] = {
        "action": action,
        "pull_request": {
            "number": 7,
            "head": {"sha": event_head},
            "base": {"sha": event_base, "ref": event_base_ref},
        },
    }
    if label is not None:
        payload["label"] = {"name": label}
    path = tmp_path / "event.json"
    path.write_text(json.dumps(payload))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    api(monkeypatch, answers)
    output = tmp_path / "anchor.json"
    code = run.main(["anchor", "--base-root", str(base_root), "--json", str(output)])
    return code, json.loads(output.read_text())


RUN_FILES = [
    {"filename": f"factory/runs/{RUN}/intent.md", "status": "added"},
    {"filename": f"factory/runs/{RUN}/spec.md", "status": "added"},
]


def test_the_anchor_passes_a_low_risk_run(
    small: Callable[[], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = [*RUN_FILES, {"filename": "docs/note.md", "status": "added"}]
    answers = pull_request(files, labels=[], spec=spec_text(RUN, ["docs/"]))
    code, record = anchor(answers, small, tmp_path, monkeypatch, "synchronize")
    assert code == 0
    assert statuses(record["gates"]) == {"scope": "pass", "risk": "pass"}  # type: ignore[arg-type]
    assert record["where"] == "anchor"


def test_the_anchor_holds_a_workflow_edit_until_the_label_is_added_to_that_commit(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    files = [{"filename": ".github/workflows/factory-gates.yml", "status": "modified"}]
    answers = pull_request(files, labels=[LABEL, "documentation"], spec=None)
    code, record = anchor(answers, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert statuses(record["gates"]) == {"scope": "skipped", "risk": "fail"}  # type: ignore[arg-type]

    # The label is on the pull request, but these events are about another label.
    for action in ("labeled", "unlabeled"):
        code, _ = anchor(answers, small, tmp_path, monkeypatch, action, label="documentation")
        assert code == 1
        assert "not started by adding" in capsys.readouterr().out

    code, record = anchor(answers, small, tmp_path, monkeypatch, "labeled", label=LABEL)
    assert code == 0
    assert "still on it" in capsys.readouterr().out

    # The same event run again after the label was withdrawn.
    withdrawn = pull_request(files, labels=[], spec=None)
    code, _ = anchor(withdrawn, small, tmp_path, monkeypatch, "labeled", label=LABEL)
    assert code == 1
    assert "no longer on the pull request" in capsys.readouterr().out


def test_the_anchor_judges_by_the_base_policy_even_if_the_change_empties_it(
    small: Callable[[], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = [
        {"filename": "factory/policy.yaml", "status": "modified"},
        {"filename": "data/seed/products.yaml", "status": "modified"},
    ]
    answers = pull_request(files, labels=[], spec=None)
    answers["repos/owner/name/contents/factory/policy.yaml"] = (
        "version: 1\napproval_label: anything\nprotected_branch: main\nmax_returns: 2\n"
        "required_checks:\n  - none.yml/none\n"
        "records: factory/runs/\nhigh:\n  - path: nothing/\n    reason: Emptied.\n"
    )
    code, record = anchor(answers, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert record["gates"]["risk"]["data"]["paths"] == [  # type: ignore[index]
        "data/seed/products.yaml",
        "factory/policy.yaml",
    ]


def test_the_anchor_fails_a_stale_run_and_a_malformed_policy(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = pull_request([{"filename": "docs/x.md", "status": "added"}], labels=[], spec=None)
    code, _ = anchor(
        answers, small, tmp_path, monkeypatch, "labeled", label=LABEL, event_head="c" * 40
    )
    assert code == 1
    assert "stale" in capsys.readouterr().out
    # The base branch moved on since the event: the run's name would name another base.
    code, _ = anchor(
        answers, small, tmp_path, monkeypatch, "labeled", label=LABEL, event_base="c" * 40
    )
    assert code == 1
    assert "the base branch has moved on" in capsys.readouterr().out
    answers["repos/owner/name/contents/factory/policy.yaml"] = "high: [broken"
    code, _ = anchor(answers, small, tmp_path, monkeypatch, "labeled", label=LABEL)
    assert code == 1
    assert "could not run" in capsys.readouterr().out


def test_the_anchor_fails_when_what_it_read_may_be_incomplete_or_mixed(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    files = [{"filename": "docs/x.md", "status": "added"}]
    short = pull_request(files, labels=[], spec=None)
    short["repos/owner/name/pulls/7"]["changed_files"] = 2  # type: ignore[index]
    code, _ = anchor(short, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert "listed 1 files, but the pull request reports 2" in capsys.readouterr().out

    moving = pull_request(files, labels=[], spec=None)
    before = moving["repos/owner/name/pulls/7"]
    after = {**before, "head": {"sha": "c" * 40}}  # type: ignore[dict-item]
    moving["repos/owner/name/pulls/7"] = Then(before, after)
    code, _ = anchor(moving, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert "changed while it was being read" in capsys.readouterr().out

    link = pull_request([{"filename": "docs/alias.md", "status": "added"}], labels=[], spec=None)
    link[f"repos/owner/name/git/trees/{'a' * 40}"] = {
        "truncated": False,
        "tree": [{"path": "docs/alias.md", "mode": "120000", "type": "blob"}],
    }
    code, record = anchor(link, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert record["gates"]["risk"]["data"]["paths"] == ["docs/alias.md"]  # type: ignore[index]


def test_the_anchor_fails_when_the_label_is_withdrawn_while_it_runs(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The review's case: approved at the first read, withdrawn by the last."""
    files = [{"filename": ".github/workflows/factory-gates.yml", "status": "modified"}]
    answers = pull_request(files, labels=[LABEL], spec=None)
    before = answers["repos/owner/name/pulls/7"]
    after = {**before, "labels": []}  # type: ignore[dict-item]
    answers["repos/owner/name/pulls/7"] = Then(before, after)
    code, _ = anchor(answers, small, tmp_path, monkeypatch, "labeled", label=LABEL)
    assert code == 1
    assert "withdrawn while the gates ran" in capsys.readouterr().out


# --------------------------------------------------------------------------- approval reset

PUSHED = "2026-12-16T10:00:00Z"
LABEL_PATH = f"repos/owner/name/issues/7/labels/{LABEL}"


def reset(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    *,
    labels: list[str],
    added_at: list[str],
    events: object = None,
    pull: object = None,
) -> tuple[int, Canned]:
    """Run the reset for an event whose head changed at PUSHED, on a pull request that
    carries `labels` now and had the approval label added at each of `added_at`. `pull`
    and `events` replace the canned pull request and its events when given."""
    path = tmp_path / "event.json"
    path.write_text(
        json.dumps({"action": action, "pull_request": {"number": 7, "updated_at": PUSHED}})
    )
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    listed = [{"event": "labeled", "label": {"name": LABEL}, "created_at": at} for at in added_at]
    canned = api(
        monkeypatch,
        {
            "repos/owner/name/pulls/7": (
                {"labels": [{"name": name} for name in labels]} if pull is None else pull
            ),
            "repos/owner/name/issues/7/events": listed if events is None else events,
        },
    )
    return run.main(["reset-approval", "--base-root", str(small())]), canned


@pytest.mark.parametrize("action", ["opened", "reopened", "synchronize"])
def test_a_new_head_commit_withdraws_an_older_approval(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    action: str,
) -> None:
    code, canned = reset(
        small, tmp_path, monkeypatch, action, labels=[LABEL], added_at=["2026-12-16T09:00:00Z"]
    )
    assert code == 0
    assert canned.deleted == [LABEL_PATH]
    assert "was withdrawn" in capsys.readouterr().out


def test_an_approval_added_after_the_push_survives_a_late_or_repeated_reset(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[LABEL],
        added_at=["2026-12-16T09:00:00Z", "2026-12-16T10:03:00Z"],
    )
    assert code == 0
    assert canned.deleted == []
    assert "it stays" in capsys.readouterr().out


def test_the_reset_looks_again_before_it_removes_the_label(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    old = [{"event": "labeled", "label": {"name": LABEL}, "created_at": "2026-12-16T09:00:00Z"}]
    again = [*old, {**old[0], "created_at": "2026-12-16T10:04:00Z"}]
    # A person added the label again, to the new head, while the reset was reading.
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[LABEL],
        added_at=[],
        events=Then(old, again),
    )
    assert (code, canned.deleted) == (0, [])
    assert "added again after this change" in capsys.readouterr().out
    # The head moved on again: that change has its own reset.
    first = {"labels": [{"name": LABEL}], "head": {"sha": None}}
    moved = {"labels": [{"name": LABEL}], "head": {"sha": "c" * 40}}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=old,
        pull=Then(first, moved),
    )
    assert (code, canned.deleted) == (0, [])
    assert "moved on again" in capsys.readouterr().out


def test_the_reset_leaves_other_labels_and_other_events_alone(
    small: Callable[[], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, canned = reset(
        small, tmp_path, monkeypatch, "synchronize", labels=["documentation"], added_at=[]
    )
    assert (code, canned.deleted) == (0, [])
    for action in ("labeled", "unlabeled", "edited"):
        code, canned = reset(
            small, tmp_path, monkeypatch, action, labels=[LABEL], added_at=["2026-12-16T09:00:00Z"]
        )
        assert (code, canned.deleted) == (0, [])


def test_the_reset_withdraws_when_it_cannot_tell_and_fails_when_it_cannot_read(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # No record of the label being added: withdrawn.
    code, canned = reset(small, tmp_path, monkeypatch, "synchronize", labels=[LABEL], added_at=[])
    assert (code, canned.deleted) == (0, [LABEL_PATH])
    # More events than the reset reads: withdrawn, and the job fails, since it cannot
    # tell what the removal took (review 06, finding 14).
    monkeypatch.setattr(run, "MAX_EVENTS", 1)
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[LABEL],
        added_at=["2026-12-16T10:03:00Z"],
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    monkeypatch.undo()
    # The list of events cannot be read: the job fails, and the anchor does not run.
    capsys.readouterr()
    code, canned = reset(
        small, tmp_path, monkeypatch, "synchronize", labels=[LABEL], added_at=[], events="broken"
    )
    assert (code, canned.deleted) == (1, [])
    assert "could not run" in capsys.readouterr().out


def test_a_local_run_does_not_compare_prices_across_a_changed_dependency_lock(
    tree: Path, tmp_path: Path
) -> None:
    """One interpreter prices both sides locally, which is only fair while both sides
    lock the same dependencies."""
    write(tree, "apps/api/uv.lock", "version = 1\n")
    base = commit(tree, "a lock file")
    write(tree, "apps/api/uv.lock", "version = 1\n# changed\n")
    commit(tree, "change the lock")
    code, gates = local(tree, base, tmp_path)
    assert code == 1
    assert gates["price"]["status"] == "fail"
    assert "dependency lock" in gates["price"]["details"][0]


def test_f09_a_historical_rate_table_conflict_blocks_with_the_label(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cross-cutting scenario 10: rate table 2026.2 of Kestrel Term Life 20 is published,
    then a pull request brings 2026.1 back with 2026.2's rate. The label is in force and
    the base's version differs from the head's, so only the history can see it."""
    apply_fixture(tree, "declared-price-change", with_run=False)
    git(tree, "switch", "--quiet", "-c", "work")
    products = tree / "data/seed/products.yaml"
    text = products.read_text(encoding="utf-8")
    published = 'version: "2026.2"\n      effective_from: "2027-01-01"'
    assert text.count(published) == 1
    products.write_text(
        text.replace(published, 'version: "2026.1"\n      effective_from: "2026-01-01"'),
        encoding="utf-8",
    )
    commit(tree, "bring back 2026.1")
    git(tree, "switch", "--quiet", "--detach", "main")
    git(tree, "merge", "--quiet", "--no-ff", "-m", "test merge", "work")
    base_root = tmp_path / "base"
    git(tree, "worktree", "add", "--quiet", "--detach", str(base_root), "HEAD^1")
    tip = tip_of(tree)

    event(tmp_path, monkeypatch, "labeled", head=tip, label=LABEL, now=([LABEL], tip))
    code, gates = ci(base_root, tree, tmp_path, monkeypatch)
    assert code == 1
    assert gates["risk"]["status"] == "pass", "the label is in force"
    assert gates["price"]["status"] == "fail"
    assert gates["price"]["details"] == [
        "KESTREL-TERM-20 2026.1 differs from the table once published under that version"
    ]
    assert "the label does not change that" in str(gates["price"]["summary"])


# --------------------------------------------------------------------------- F10: approval


def test_f10_the_approval_step_answers_for_the_moment_it_read(
    small: Callable[[], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The labeled run's answer is what the label was when its approval step read it, and
    the record says when. A withdrawal after that read is not seen by the same run's gates
    step, which holds no token; the run the withdrawal starts never counts the label, and
    neither does the labeled run run again."""
    base_root, tree, tip = policy_edit(small, tmp_path)
    roots = ["--base-root", str(base_root), "--head-root", str(tree)]
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "outputs.txt"))
    event(tmp_path, monkeypatch, "labeled", head=tip, label=LABEL, now=([LABEL], tip))
    record = tmp_path / "approval.json"
    assert run.main(["approval", *roots, "--json", str(record)]) == 0
    read = json.loads(record.read_text())["gates"]["approval"]["data"]
    assert (read["answer"], read["action"]) == (f"approved:{tip}", "labeled")
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", read["read_at"])
    # The label is withdrawn now. The gates step of the same run asks nothing.
    event(tmp_path, monkeypatch, "labeled", head=tip, label=LABEL, now=([], tip))
    with monkeypatch.context() as step:
        step.delenv("GITHUB_TOKEN")
        step.setenv(run.APPROVAL_ENV, read["answer"])
        step.setattr(run, "UrllibTransport", None)
        output = tmp_path / "gates.json"
        run.main(["ci", *roots, "--json", str(output)])
    # (The tiny tree has no engine to price, so only the risk gate is looked at here.)
    judged = json.loads(output.read_text())
    assert judged["gates"]["risk"]["status"] == "pass"
    assert any("does not see a withdrawal after that read" in note for note in judged["notes"])
    for action in ("unlabeled", "labeled"):
        event(tmp_path, monkeypatch, action, head=tip, label=LABEL, now=([], tip))
        _, gates = ci(base_root, tree, tmp_path, monkeypatch)
        assert gates["risk"]["status"] == "fail"


def test_f10_a_base_without_the_factory_is_judged_by_the_policy_the_change_brings(
    small: Callable[[], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bootstrap: the base branch has no policy. The change is judged by the policy it
    brings, the result says so, and its high-risk paths still need the label for its own
    head."""
    tree = small()
    policy_text = (tree / "factory/policy.yaml").read_text()
    git(tree, "rm", "--quiet", "factory/policy.yaml")
    commit(tree, "a base branch without the factory")
    git(tree, "switch", "--quiet", "-c", "work")
    write(tree, "factory/policy.yaml", policy_text)
    write(tree, ".github/workflows/new.yml", "name: new\n")
    commit(tree, "add the factory")
    git(tree, "switch", "--quiet", "--detach", "main")
    git(tree, "merge", "--quiet", "--no-ff", "-m", "test merge", "work")
    base_root = tmp_path / "base"
    git(tree, "worktree", "add", "--quiet", "--detach", str(base_root), "HEAD^1")
    tip = tip_of(tree)
    for action, label, labels, risk in (
        ("opened", None, [], "fail"),
        ("labeled", "documentation", [LABEL, "documentation"], "fail"),
        ("labeled", LABEL, [LABEL], "pass"),
    ):
        event(tmp_path, monkeypatch, action, head=tip, label=label, now=(labels, tip))
        _, gates = ci(base_root, tree, tmp_path, monkeypatch)
        assert gates["risk"]["status"] == risk
        assert ".github/workflows/new.yml" in str(gates["risk"])
        notes = json.loads((tmp_path / "ci.json").read_text())["notes"]
        assert any(note.startswith("Bootstrap") for note in notes)


def test_f10_an_approval_added_during_the_removal_does_not_vanish_silently(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The API removes a label by name. A person who adds it again between the reset's
    last look and its removal loses that addition; the reset sees it afterwards and
    fails, so that its workflow shows red."""
    added = {"event": "labeled", "label": {"name": LABEL}}
    old = [{**added, "created_at": "2026-12-16T09:00:00Z"}]
    meanwhile = [
        *old,
        {**added, "created_at": "2026-12-16T10:04:00Z"},
        {"event": "unlabeled", "label": {"name": LABEL}, "created_at": "2026-12-16T10:04:01Z"},
    ]
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(old, old, meanwhile),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "took that addition too" in capsys.readouterr().out
    # Added again after the removal: it is on the pull request, and stays.
    again = [*meanwhile, {**added, "created_at": "2026-12-16T10:05:00Z"}]
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(old, old, again),
        pull=Then(on, on, on),
    )
    assert (code, canned.deleted) == (0, [LABEL_PATH])
    assert "was withdrawn" in capsys.readouterr().out
    # Too many events to tell: withdrawn, and the job fails, because it cannot say
    # whether a new approval was taken with it (review 06, finding 14).
    monkeypatch.setattr(run, "MAX_EVENTS", 1)
    code, canned = reset(
        small, tmp_path, monkeypatch, "synchronize", labels=[LABEL], added_at=[], events=old
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "too many events to tell" in capsys.readouterr().out
    # The review's case: the first listing is readable, only the one after the removal
    # is too long; it holds a new addition and its removal.
    monkeypatch.setattr(run, "MAX_EVENTS", 2)
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(old, old, meanwhile),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "too many events to tell" in capsys.readouterr().out


@pytest.mark.parametrize(
    "after",
    [
        "an addition without a time",
        "an addition with a time in another form",
        "an addition without a label object",
        "an event that is not an object",
        "an earlier event gone",
    ],
)
def test_r07_14_the_reset_fails_when_the_events_after_the_removal_cannot_be_read(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    after: str,
) -> None:
    """Review 07's case: an addition of the label with no usable time was left out of
    the count, and the reset reported success though it may have removed it."""
    added = {"event": "labeled", "label": {"name": LABEL}}
    old = [
        {"event": "committed", "created_at": "2026-12-16T08:00:00Z"},
        {**added, "created_at": "2026-12-16T09:00:00Z"},
    ]
    later: list[object] = {
        "an addition without a time": [*old, dict(added)],
        "an addition with a time in another form": [
            *old,
            {**added, "created_at": "16 December 2026 10:04"},
        ],
        "an addition without a label object": [
            *old,
            {"event": "labeled", "created_at": "2026-12-16T10:04:00Z"},
        ],
        "an event that is not an object": [*old, "labeled"],
        "an earlier event gone": old[1:],
    }[after]
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(old, old, later),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "could not all be read" in capsys.readouterr().out


@pytest.mark.parametrize(
    "after",
    [
        "an addition whose label has no name",
        "an addition whose label name is null",
        "an addition whose label name is empty",
        "a new approval in place of the old one",
        "an earlier event listed twice, then once",
    ],
)
def test_r08_13_the_reset_tells_events_apart_by_identity(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    after: str,
) -> None:
    """Review 08, finding 13: an addition whose label had an empty object or a null name
    was neither an approval nor unreadable, and a new approval in the later listing could
    stand in for the old event that went missing, since only the counts were compared.
    Either way the reset deleted the label and reported success."""
    old_approval = {
        "id": 11,
        "event": "labeled",
        "label": {"name": LABEL},
        "created_at": "2026-12-16T09:00:00Z",
    }
    earlier: list[object] = [
        {"id": 10, "event": "committed", "created_at": "2026-12-16T08:00:00Z"},
        old_approval,
    ]
    at = "2026-12-16T10:04:00Z"
    later: list[object] = {
        "an addition whose label has no name": [
            *earlier,
            {"id": 12, "event": "labeled", "label": {}, "created_at": at},
        ],
        "an addition whose label name is null": [
            *earlier,
            {"id": 12, "event": "labeled", "label": {"name": None}, "created_at": at},
        ],
        "an addition whose label name is empty": [
            *earlier,
            {"id": 12, "event": "labeled", "label": {"name": ""}, "created_at": at},
        ],
        "a new approval in place of the old one": [
            earlier[0],
            {**old_approval, "id": 12, "created_at": at},
            {
                "id": 13,
                "event": "unlabeled",
                "label": {"name": LABEL},
                "created_at": "2026-12-16T10:04:01Z",
            },
        ],
        "an earlier event listed twice, then once": earlier,
    }[after]
    if after == "an earlier event listed twice, then once":
        earlier = [*earlier, old_approval]
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(earlier, earlier, later),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "could not all be read" in capsys.readouterr().out


def test_r08_13_events_with_ids_still_reconcile(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The ordinary cases with GitHub's event ids: another label added meanwhile is not an
    approval, and a new approval taken by the removal fails the job."""
    approval_ = {
        "id": 11,
        "event": "labeled",
        "label": {"name": LABEL},
        "created_at": "2026-12-16T09:00:00Z",
    }
    earlier: list[object] = [approval_]
    other = {
        "id": 12,
        "event": "labeled",
        "label": {"name": "documentation"},
        "created_at": "2026-12-16T10:04:00Z",
    }
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(earlier, earlier, [*earlier, other]),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (0, [LABEL_PATH])
    assert "was withdrawn" in capsys.readouterr().out
    again = {**approval_, "id": 13, "created_at": "2026-12-16T10:04:00Z"}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(earlier, earlier, [*earlier, again]),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "took that addition too" in capsys.readouterr().out


@pytest.mark.parametrize(
    "after",
    [
        "an earlier id with a newer time",
        "an earlier id as another event",
        "an approval without an event type",
    ],
)
def test_r09_12_the_reset_does_not_trust_an_id_whose_event_changed(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    after: str,
) -> None:
    """Review 09, finding 12: an approval listed again under its earlier id with a newer
    time, followed by its removal, and an event holding the label and a time but no
    event type, both let the reset delete the label and report success."""
    old_approval = {
        "id": 11,
        "event": "labeled",
        "label": {"name": LABEL},
        "created_at": "2026-12-16T09:00:00Z",
    }
    earlier: list[object] = [
        {"id": 10, "event": "committed", "created_at": "2026-12-16T08:00:00Z"},
        old_approval,
    ]
    at = "2026-12-16T10:04:00Z"
    removal = {"id": 13, "event": "unlabeled", "label": {"name": LABEL}, "created_at": at}
    later: list[object] = {
        "an earlier id with a newer time": [
            earlier[0],
            {**old_approval, "created_at": at},
            removal,
        ],
        "an earlier id as another event": [
            earlier[0],
            {**old_approval, "event": "unlabeled"},
        ],
        "an approval without an event type": [
            *earlier,
            {"id": 12, "label": {"name": LABEL}, "created_at": at},
        ],
    }[after]
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(earlier, earlier, later),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "could not all be read" in capsys.readouterr().out


def test_r08_11_the_anchor_judges_one_base_branch_throughout(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Review 08, finding 11: a retarget from main to another branch at the same base
    commit, while the anchor read the pull request, passed, because its movement checks
    compared commit ids alone. Its run name now carries the base branch too."""
    files = [{"filename": "docs/x.md", "status": "added"}]
    retargeted = pull_request(files, labels=[], spec=None)
    before = retargeted["repos/owner/name/pulls/7"]
    after = {**before, "base": {"sha": "b" * 40, "ref": "release"}}  # type: ignore[dict-item]
    retargeted["repos/owner/name/pulls/7"] = Then(before, after)
    code, _ = anchor(retargeted, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert "changed while it was being read" in capsys.readouterr().out
    # The event named another base branch than the pull request has now.
    answers = pull_request(files, labels=[], spec=None)
    code, _ = anchor(answers, small, tmp_path, monkeypatch, "synchronize", event_base_ref="release")
    assert code == 1
    assert "targets another base branch" in capsys.readouterr().out
    # A base branch that cannot be read.
    unreadable = pull_request(files, labels=[], spec=None)
    unreadable["repos/owner/name/pulls/7"]["base"] = {"sha": "b" * 40}  # type: ignore[index]
    code, _ = anchor(unreadable, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert "base branch could not be read" in capsys.readouterr().out
    # And the ordinary run still passes.
    code, _ = anchor(answers, small, tmp_path, monkeypatch, "synchronize")
    assert code == 0


@pytest.mark.parametrize(
    "case",
    [
        "an addition with a blank event type",
        "one id with two descriptions in the earlier listing",
        "one id with two descriptions in the later listing",
    ],
)
def test_r10_13_the_reset_does_not_reconcile_an_unreadable_or_doubled_event(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: str,
) -> None:
    """Review 10, finding 13: an event whose type was only blanks, and listings that gave
    one id two descriptions (before the removal, or only after it), let the reset delete
    the label and report success. Each is now an event that cannot be read."""
    old_approval = {
        "id": 11,
        "event": "labeled",
        "label": {"name": LABEL},
        "created_at": "2026-12-16T09:00:00Z",
    }
    base: list[object] = [
        {"id": 10, "event": "committed", "created_at": "2026-12-16T08:00:00Z"},
        old_approval,
    ]
    at = "2026-12-16T10:04:00Z"
    removal = {"id": 13, "event": "unlabeled", "label": {"name": LABEL}, "created_at": at}
    earlier, later = base, [*base, removal]
    if case.startswith("an addition with a blank"):
        later = [*base, {"id": 12, "event": "   ", "label": {"name": LABEL}, "created_at": at}]
    elif case.endswith("in the earlier listing"):
        earlier = [*base, {**old_approval, "event": "unlabeled"}]
        later = [*base, old_approval, removal]
    else:
        added = {"id": 12, "event": "labeled", "label": {"name": LABEL}, "created_at": at}
        later = [*base, added, {**added, "event": "unlabeled"}]
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(earlier, earlier, later),
        pull=Then(on, on, off),
    )
    assert (code, canned.deleted) == (1, [LABEL_PATH])
    assert "could not all be read" in capsys.readouterr().out


@pytest.mark.parametrize(
    "case",
    [
        "an event with a blank type in the first listing",
        "one id twice in the first listing",
        "an event whose time changed after the first listing",
        "the three listings agree",
    ],
)
def test_r11_12_the_reset_keeps_what_its_first_listing_could_not_tell(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: str,
) -> None:
    """Review 11, finding 12: the reset reduced its first listing of events to whether
    the label was stale and dropped it, so an unreadable event, a doubled id or a time
    that changed in that listing was forgotten once the two later listings agreed: the
    label was removed and the job passed. The first listing is now reconciled with the
    look before the removal, and what it could not tell fails the job."""
    old_approval = {
        "id": 11,
        "event": "labeled",
        "label": {"name": LABEL},
        "created_at": "2026-12-16T09:00:00Z",
    }
    base: list[object] = [
        {"id": 10, "event": "committed", "created_at": "2026-12-16T08:00:00Z"},
        old_approval,
    ]
    at = "2026-12-16T10:04:00Z"
    removal = {"id": 13, "event": "unlabeled", "label": {"name": LABEL}, "created_at": at}
    first: list[object] = base
    if case.startswith("an event with a blank type"):
        first = [*base, {"id": 12, "event": "  ", "label": {"name": LABEL}, "created_at": at}]
    elif case.startswith("one id twice"):
        first = [*base, old_approval]
    elif case.startswith("an event whose time changed"):
        first = [base[0], {**old_approval, "created_at": "2026-12-16T09:30:00Z"}]
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(first, base, [*base, removal]),
        pull=Then(on, on, off),
    )
    out = capsys.readouterr().out
    assert canned.deleted == [LABEL_PATH]
    if case == "the three listings agree":
        assert code == 0, out
        assert "was withdrawn" in out
    else:
        assert code == 1, out
        assert "could not all be read" in out


@pytest.mark.parametrize(
    "case",
    [
        "one id twice in the first listing, once after the head change",
        "one id given as text to the approval and to its removal",
        "an addition whose label name is only blanks",
    ],
)
def test_r12_13_the_reset_never_passes_on_a_listing_it_cannot_read(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: str,
) -> None:
    """Review 12, finding 13: a first listing that gave one id twice, once with an
    approval after the head change, was read as a fresh approval without the later
    looks; an id given as text made the approval and its removal two anonymous events;
    a label name of blanks was read as another label. The label stayed, or was removed
    with the job passing. Each listing is now read whole before it is used."""
    old_approval = {
        "id": 11,
        "event": "labeled",
        "label": {"name": LABEL},
        "created_at": "2026-12-16T09:00:00Z",
    }
    base: list[object] = [
        {"id": 10, "event": "committed", "created_at": "2026-12-16T08:00:00Z"},
        old_approval,
    ]
    at = "2026-12-16T10:04:00Z"
    removal = {"id": 13, "event": "unlabeled", "label": {"name": LABEL}, "created_at": at}
    first, later = base, [*base, removal]
    if case.startswith("one id twice"):
        first = [*base, {**old_approval, "created_at": at}]
        later = [*first, removal]
    elif case.startswith("one id given as text"):
        first = [base[0], {**old_approval, "id": "11"}]
        later = [*first, {**removal, "id": "11"}]
    else:
        blank = {"id": 12, "event": "labeled", "label": {"name": "   "}, "created_at": at}
        later = [*base, blank, removal]
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(first, first, later),
        pull=Then(on, on, off),
    )
    out = capsys.readouterr().out
    assert (code, canned.deleted) == (1, [LABEL_PATH]), out
    assert "could not all be read" in out


@pytest.mark.parametrize(
    "case",
    [
        "the approval's time changed between the two looks",
        "the old approval is missing from the second look",
        "a new approval beside the events of the first look",
    ],
)
def test_r13_6_two_readable_listings_that_disagree_do_not_keep_the_label(
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: str,
) -> None:
    """Review 13, finding 6: the first listing showed the approval older than the head
    change, and the look before the removal, read on its own, showed it fresh: under the
    same id with another time, or under another id with the old event gone. The label
    stayed and the job passed, without the two listings ever being reconciled. A second
    look that contradicts a readable first one now withdraws the label and fails."""
    old_approval = {
        "id": 11,
        "event": "labeled",
        "label": {"name": LABEL},
        "created_at": "2026-12-16T09:00:00Z",
    }
    commit = {"id": 10, "event": "committed", "created_at": "2026-12-16T08:00:00Z"}
    fresh = "2026-12-16T10:03:00Z"
    new_approval = {"id": 12, "event": "labeled", "label": {"name": LABEL}, "created_at": fresh}
    first: list[object] = [commit, old_approval]
    if case.startswith("the approval's time"):
        looked: list[object] = [commit, {**old_approval, "created_at": fresh}]
    elif case.startswith("the old approval is missing"):
        looked = [commit, new_approval]
    else:
        looked = [commit, old_approval, new_approval]
    removal = {"id": 13, "event": "unlabeled", "label": {"name": LABEL}, "created_at": fresh}
    on, off = {"labels": [{"name": LABEL}]}, {"labels": []}
    code, canned = reset(
        small,
        tmp_path,
        monkeypatch,
        "synchronize",
        labels=[],
        added_at=[],
        events=Then(first, looked, [*looked, removal]),
        pull=Then(on, on, off),
    )
    out = capsys.readouterr().out
    if case.startswith("a new approval"):
        assert (code, canned.deleted) == (0, []), out
        assert "added again after this change; it stays" in out
    else:
        assert (code, canned.deleted) == (1, [LABEL_PATH]), out
        assert "missing from a later one or changed in it" in out
