"""The gates end to end: fixture diffs on a copied tree, the pull request job and the
base-anchored job."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from conftest import REPO, apply_fixture, commit, git, spec_text, write
from factory.gates import run
from factory.gates.run import approval_in_force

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


# --------------------------------------------------------------------------- approval


@pytest.mark.parametrize(
    ("action", "labels", "expected"),
    [
        ("labeled", [LABEL], True),
        ("unlabeled", [LABEL, "documentation"], True),
        ("labeled", ["documentation"], False),
        ("synchronize", [LABEL], False),
        ("opened", [LABEL], False),
        ("reopened", [LABEL], False),
        (None, [LABEL], False),
        ("edited", [LABEL], False),
    ],
)
def test_the_label_counts_only_in_a_run_started_by_a_label_event(
    action: str | None, labels: list[str], expected: bool
) -> None:
    assert approval_in_force(action, labels, LABEL) is expected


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


def event(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, action: str, labels: list[str]) -> None:
    path = tmp_path / "event.json"
    payload = {
        "action": action,
        "pull_request": {
            "number": 7,
            "labels": [{"name": name} for name in labels],
            "head": {"sha": "a" * 40},
        },
    }
    path.write_text(json.dumps(payload))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))


def ci(
    base_root: Path, head_root: Path, tmp_path: Path
) -> tuple[int, dict[str, dict[str, object]]]:
    output = tmp_path / "ci.json"
    code = run.main(
        ["ci", "--base-root", str(base_root), "--head-root", str(head_root), "--json", str(output)]
    )
    return code, json.loads(output.read_text())["gates"]


def test_the_pull_request_job_judges_the_merge_commit(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base_root, head_root = merge_ref(tree, "declared-price-change", tmp_path)

    event(tmp_path, monkeypatch, "synchronize", [LABEL])
    code, gates = ci(base_root, head_root, tmp_path)
    assert code == 1
    assert statuses(gates) == {"scope": "pass", "risk": "fail", "price": "fail"}

    event(tmp_path, monkeypatch, "labeled", [LABEL])
    code, gates = ci(base_root, head_root, tmp_path)
    assert code == 0
    assert statuses(gates) == {"scope": "pass", "risk": "pass", "price": "pass"}
    assert gates["price"]["data"]["differences"] > 0


def test_the_label_does_not_excuse_an_undeclared_price_change(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base_root, head_root = merge_ref(tree, "silent-price-change", tmp_path)
    event(tmp_path, monkeypatch, "labeled", [LABEL])
    code, gates = ci(base_root, head_root, tmp_path)
    assert code == 1
    assert statuses(gates) == {"scope": "pass", "risk": "pass", "price": "fail"}


def test_the_pull_request_job_refuses_a_commit_that_is_not_a_merge(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    event(tmp_path, monkeypatch, "opened", [])
    code = run.main(["ci", "--base-root", str(tree), "--head-root", str(tree)])
    assert code == 1
    assert "not the pull request's merge commit" in capsys.readouterr().out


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


class Then:
    """An answer that changes: the first value once, the second from then on."""

    def __init__(self, first: object, later: object) -> None:
        self.values = [first, later]

    def next(self) -> object:
        return self.values.pop(0) if len(self.values) > 1 else self.values[0]


class Canned:
    def __init__(self, answers: dict[str, object]) -> None:
        self.answers = answers

    def json(self, path: str, query: Mapping[str, str | int] | None = None) -> object:
        answer = self.answers.get(path)
        return answer.next() if isinstance(answer, Then) else answer

    def text(self, path: str, query: Mapping[str, str | int] | None = None) -> str | None:
        answer = self.answers.get(path)
        return answer if isinstance(answer, str) else None


def pull_request(
    files: list[dict[str, str]], *, labels: list[str], spec: str | None
) -> dict[str, object]:
    head, base, first = "a" * 40, "b" * 40, "1" * 40
    run_files = [f for f in files if f["filename"].startswith("factory/runs/")]
    other = [f for f in files if not f["filename"].startswith("factory/runs/")]
    return {
        "repos/owner/name/pulls/7": {
            "head": {"sha": head},
            "base": {"sha": base},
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
        f"repos/owner/name/git/trees/{head}": {"tree": [], "truncated": False},
        f"repos/owner/name/contents/factory/runs/{RUN}/spec.md": spec,
    }


def anchor(
    answers: dict[str, object],
    small: Callable[[], Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    *,
    event_head: str = "a" * 40,
) -> tuple[int, dict[str, object]]:
    base_root = small()
    path = tmp_path / "event.json"
    path.write_text(
        json.dumps({"action": action, "pull_request": {"number": 7, "head": {"sha": event_head}}})
    )
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/name")
    monkeypatch.setenv("GITHUB_TOKEN", "not-a-real-token")
    monkeypatch.setattr(run, "UrllibTransport", lambda *_: Canned(answers))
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


def test_the_anchor_holds_a_workflow_edit_until_a_label_event(
    small: Callable[[], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = [{"filename": ".github/workflows/factory-gates.yml", "status": "modified"}]
    answers = pull_request(files, labels=[LABEL], spec=None)
    code, record = anchor(answers, small, tmp_path, monkeypatch, "synchronize")
    assert code == 1
    assert statuses(record["gates"]) == {"scope": "skipped", "risk": "fail"}  # type: ignore[arg-type]
    code, record = anchor(answers, small, tmp_path, monkeypatch, "labeled")
    assert code == 0
    code, _ = anchor(
        pull_request(files, labels=[], spec=None), small, tmp_path, monkeypatch, "labeled"
    )
    assert code == 1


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
        "required_checks:\n  - none\n"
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
    code, _ = anchor(answers, small, tmp_path, monkeypatch, "labeled", event_head="c" * 40)
    assert code == 1
    assert "stale" in capsys.readouterr().out
    answers["repos/owner/name/contents/factory/policy.yaml"] = "high: [broken"
    code, _ = anchor(answers, small, tmp_path, monkeypatch, "labeled")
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
