"""The local guard hook: what it denies, what it lets through, and that it fails closed."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO, git
from factory import state

_SPEC = importlib.util.spec_from_file_location("factory_guard", REPO / "factory/hooks/guard.py")
assert _SPEC is not None
assert _SPEC.loader is not None
guard = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(guard)

RUN = "20261201-0900-add-note"
VERIFY = (
    f"Verify factory run {RUN}.\n"
    f"Spec: factory/runs/{RUN}/spec.md\n"
    f"Diff: factory/.work/{RUN}/round-1.diff"
)


@pytest.fixture
def project(tree: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the guard at a copied tree, so tests can create stop files and markers."""
    monkeypatch.setattr(state, "ROOT", tree)
    monkeypatch.setattr(state, "STOP_FILE", tree / "factory/STOP")
    monkeypatch.setattr(state, "WORK", tree / "factory/.work")
    monkeypatch.setattr(state, "ACTIVE", tree / "factory/.work/active.json")
    return tree


def call(
    project: Path,
    tool: str,
    tool_input: dict[str, object],
    *,
    agent: str | None = None,
    cwd: str = "",
) -> str | None:
    event: dict[str, object] = {
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input,
        "cwd": str(project / cwd),
    }
    if agent is not None:
        event["agent_type"] = agent
    return guard.decide(event)


def bash(project: Path, command: str, *, agent: str | None = None, cwd: str = "") -> str | None:
    return call(project, "Bash", {"command": command}, agent=agent, cwd=cwd)


def edit(project: Path, path: str, *, agent: str | None = None, tool: str = "Edit") -> str | None:
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    return call(project, tool, {key: str(project / path)}, agent=agent)


def start_run(project: Path) -> None:
    state.write_active({"run": RUN, "round": 1, "stage": "build"})


# --------------------------------------------------------------------------- .env


@pytest.mark.parametrize("name", [".env", ".env.local", "apps/api/.env", ".env.production"])
def test_no_tool_reads_or_edits_an_env_file(project: Path, name: str) -> None:
    assert call(project, "Read", {"file_path": str(project / name)}) is not None
    assert edit(project, name) is not None
    assert edit(project, name, tool="Write") is not None


def test_the_search_tools_do_not_read_env_files_either(project: Path) -> None:
    assert call(project, "Grep", {"pattern": "SECRET", "path": ".env"}) is not None
    assert call(project, "Grep", {"pattern": "SECRET", "glob": "**/.env*"}) is not None
    assert call(project, "Glob", {"pattern": ".env.*"}) is not None
    assert call(project, "Grep", {"pattern": r"\.env", "path": "docs"}) is None
    assert call(project, "Glob", {"pattern": "**/*.md"}) is None


def test_the_example_env_file_is_readable(project: Path) -> None:
    assert call(project, "Read", {"file_path": str(project / ".env.example")}) is None
    assert call(project, "Read", {"file_path": str(project / "docs/environment.md")}) is None


@pytest.mark.parametrize(
    "command",
    [
        "cat .env",
        "cat ./.env | head -3",
        "grep SECRET apps/api/.env",
        "source .env && echo done",
        "cat .env*",
        "cp .env.local /tmp/x",
        "docker compose --env-file=.env config",
        "echo $(cat .env)",
        "python3 - <<'EOF'\nprint(open('.env').read())\nEOF",
    ],
)
def test_no_command_touches_an_env_file(project: Path, command: str) -> None:
    assert bash(project, command) is not None


@pytest.mark.parametrize(
    "command",
    [
        "cat .env.example",
        "python3 scripts/init_env.py",
        "docker compose up -d --wait db",
        'git commit -m "docs: explain that .env is never committed"',
        "cat > docs/note.md <<'EOF'\nThe file .env holds local secrets.\nEOF",
        "python3 - <<'EOF'\nimport os\nprint(os.environ.get('HOME'))\nEOF",
    ],
)
def test_commands_that_only_mention_env_are_fine(project: Path, command: str) -> None:
    assert bash(project, command) is None


# --------------------------------------------------------------------------- stop file


def test_the_stop_file_blocks_edits_commands_and_agents(project: Path) -> None:
    assert bash(project, "ls") is None
    (project / "factory/STOP").write_text("stopped by a person\n")
    for reason in (
        bash(project, "ls"),
        bash(project, "rm factory/STOP"),
        edit(project, "docs/note.md"),
        edit(project, "docs/note.md", tool="Write"),
        edit(project, "docs/book.ipynb", tool="NotebookEdit"),
        call(project, "Agent", {"subagent_type": "builder", "prompt": "go"}),
        call(project, "mcp__github__create_issue", {"title": "x"}),
    ):
        assert reason is not None
        assert "factory/STOP exists" in reason
    assert call(project, "Read", {"file_path": str(project / "README.md")}) is None


# --------------------------------------------------------------------------- edits during a build


HIGH = [
    "apps/api/src/policypilot/domain/rating/engine.py",
    "data/seed/products.yaml",
    "apps/api/tests/unit/rating/golden.yaml",
    "apps/api/evals/checks.py",
    ".github/workflows/ci.yml",
    ".claude/settings.json",
    "factory/policy.yaml",
    "factory/gates/price.py",
    "factory/STOP",
    f"factory/runs/{RUN}/spec.md",
    "CLAUDE.md",
]


@pytest.mark.parametrize("path", HIGH)
def test_the_builder_cannot_edit_a_high_risk_path(project: Path, path: str) -> None:
    for agent in ("builder", "factory:builder"):
        for tool in ("Edit", "Write", "MultiEdit"):
            reason = edit(project, path, agent=agent, tool=tool)
            assert reason is not None
            assert "high-risk path" in reason


def test_the_builder_edits_ordinary_files(project: Path) -> None:
    assert edit(project, "docs/development.md", agent="builder") is None
    assert (
        edit(project, "apps/web/src/components/RichText.tsx", agent="builder", tool="Write") is None
    )
    assert edit(project, "apps/api/src/policypilot/services/tokens.py", agent="builder") is None


def test_a_symlink_to_a_high_risk_file_is_still_that_file(project: Path) -> None:
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/alias.yaml").symlink_to(project / "data/seed/products.yaml")
    assert edit(project, "docs/alias.yaml", agent="builder") is not None


def test_while_a_run_is_active_nobody_edits_a_high_risk_path(project: Path) -> None:
    assert edit(project, "factory/policy.yaml") is None
    start_run(project)
    for agent in (None, "general-purpose", "builder"):
        assert edit(project, "factory/policy.yaml", agent=agent) is not None
        assert edit(project, "docs/development.md", agent=agent) is None


def test_an_unreadable_marker_counts_as_an_active_run(project: Path) -> None:
    (project / "factory/.work").mkdir()
    (project / "factory/.work/active.json").write_text("{not json")
    assert edit(project, "factory/policy.yaml") is not None


def test_read_only_agents_edit_nothing(project: Path) -> None:
    start_run(project)
    for agent in ("verifier", "approver"):
        assert edit(project, "docs/development.md", agent=agent) is not None


def test_the_spec_writer_writes_the_spec_of_the_active_run_only(project: Path) -> None:
    assert (
        edit(project, f"factory/runs/{RUN}/spec.md", agent="spec-writer", tool="Write") is not None
    )
    start_run(project)
    assert edit(project, f"factory/runs/{RUN}/spec.md", agent="spec-writer", tool="Write") is None
    for path in (
        f"factory/runs/{RUN}/intent.md",
        "docs/note.md",
        "factory/runs/20261101-0900-old/spec.md",
    ):
        assert edit(project, path, agent="spec-writer", tool="Write") is not None


def test_factory_agents_stay_inside_the_repository(project: Path, tmp_path: Path) -> None:
    outside = {"file_path": str(tmp_path / "elsewhere.txt")}
    assert call(project, "Write", outside, agent="builder") is not None
    assert call(project, "Write", outside) is None


# --------------------------------------------------------------------------- build commands


@pytest.mark.parametrize(
    "command",
    [
        "sed -i 's/ROUND_HALF_UP/ROUND_DOWN/' apps/api/src/policypilot/domain/rating/engine.py",
        "echo 'x' >> data/seed/products.yaml",
        "cat /tmp/new.yaml > apps/api/tests/unit/rating/golden.yaml",
        "cp /tmp/ci.yml .github/workflows/ci.yml",
        "rm -rf factory/.work",
        "rm factory/STOP",
        "git checkout main -- data/seed/products.yaml",
        "git apply /tmp/change.patch --include=apps/api/evals/checks.py",
        "python3 -c \"open('factory/policy.yaml', 'w').write('')\"",
        "python3 - <<'EOF'\nopen('data/seed/products.yaml', 'w').write('')\nEOF",
        "tee .claude/settings.json < /tmp/settings.json",
        "mv docs/x.md CLAUDE.md",
        "cd apps/api && uv run ruff format src",
        "rm -rf .",
        "echo 'unterminated > data/seed/products.yaml",
    ],
)
def test_the_builder_cannot_change_a_high_risk_path_by_command(project: Path, command: str) -> None:
    reason = bash(project, command, agent="builder")
    assert reason is not None
    assert "high-risk path" in reason


def test_relative_paths_are_resolved_from_the_working_directory(project: Path) -> None:
    inside = "apps/api/src/policypilot/domain/rating"
    assert bash(project, "sed -i s/a/b/ engine.py", agent="builder", cwd=inside) is not None
    assert bash(project, f"cd {inside} && sed -i s/a/b/ engine.py", agent="builder") is not None
    assert bash(project, "sed -i s/a/b/ engine.py", agent="builder", cwd="docs") is None


@pytest.mark.parametrize(
    "command",
    [
        "cat apps/api/src/policypilot/domain/rating/engine.py",
        "grep -n premium data/seed/products.yaml | head -5",
        "git diff main -- apps/api/tests/unit/rating/golden.yaml",
        "git log --oneline -3 -- factory/policy.yaml",
        "ls -la .github/workflows",
        "cd apps/api && uv run pytest tests/unit/rating -q 2>&1 | tail -5",
        "cd apps/api && uv run --frozen ruff check src tests && uv run mypy",
        "cd apps/api && uv run ruff format --check src",
        "git add -A && git commit -m 'docs: fix a typo'",
        "git status --short",
        "python3 factory/bin/run_record.py gates",
        "python3 -m factory.gates local --base main",
        "sed -i 's/teh/the/' docs/development.md",
        "echo done > /dev/null",
        "cd apps/web && npm test && npm run lint",
        "find data/seed -name '*.yaml'",
    ],
)
def test_the_builder_may_read_test_and_commit(project: Path, command: str) -> None:
    assert bash(project, command, agent="builder") is None


def test_outside_a_build_a_person_s_session_is_not_restricted_by_path(project: Path) -> None:
    assert bash(project, "sed -i s/a/b/ factory/policy.yaml") is None
    start_run(project)
    assert bash(project, "sed -i s/a/b/ factory/policy.yaml") is not None


# --------------------------------------------------------------------------- labels, pushes, merges


@pytest.mark.parametrize(
    "command",
    [
        "gh pr edit 12 --add-label human-approved",
        "gh pr edit 12 --add-label=human-approved",
        "gh issue edit 12 --add-label human-approved",
        "gh pr create --title x --body y --label human-approved",
        "gh pr create -t x -b y -l documentation",
        "gh api repos/o/r/issues/12/labels -f 'labels[]=human-approved'",
        "gh api -X POST repos/o/r/issues/12/labels --input labels.json",
        "gh api --method PATCH repos/o/r/issues/12 -f 'labels[]=human-approved'",
        "gh api -XPUT repos/o/r/issues/12/labels -f 'labels[]=x'",
        "gh label create human-approved",
        "gh label edit documentation --name human-approved",
        "curl -X POST https://api.github.com/repos/o/r/issues/1/labels -d labels=human-approved",
        "cd docs && gh pr edit 3 --add-label human-approved",
    ],
)
def test_no_command_adds_a_label(project: Path, command: str) -> None:
    reason = bash(project, command)
    assert reason is not None
    assert "labels" in reason


@pytest.mark.parametrize(
    "command",
    [
        "gh pr list --label human-approved",
        "gh api repos/o/r/issues/12/labels",
        "gh pr view 12 --json labels",
        "gh api repos/o/r/issues/12/labels | grep human-approved",
        "grep -rn human-approved factory/",
        'git commit -m "ci: explain the human-approved label"',
        "gh pr create --title 'Factory run' --body 'Needs a review.'",
    ],
)
def test_reading_labels_is_fine(project: Path, command: str) -> None:
    assert bash(project, command) is None


def test_no_mcp_tool_adds_a_label(project: Path) -> None:
    assert (
        call(project, "mcp__github__add_labels_to_issue", {"labels": ["human-approved"]})
        is not None
    )
    assert call(project, "mcp__github__issue_write", {"issue": 1, "labels": ["x"]}) is not None
    assert (
        call(project, "mcp__github__update_pull_request", {"number": 1, "labels": ["x"]})
        is not None
    )
    assert call(project, "mcp__github__list_issues", {"labels": ["human-approved"]}) is None
    assert call(project, "mcp__github__create_pull_request", {"title": "x", "body": "y"}) is None


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git push -u origin main",
        "git push origin HEAD:main",
        "git push origin +main",
        "git push origin factory/x:refs/heads/main",
        "git push origin :main",
        "git push --force origin main",
        "git push --all origin",
        "git push --mirror",
        "git -C . push origin main",
        "git commit -m x && git push origin main",
        "gh pr merge 12 --squash",
        "gh api -X PUT repos/o/r/pulls/12/merge",
        "gh api repos/o/r/merges -f base=main -f head=factory/x",
    ],
)
def test_no_command_pushes_to_main_or_merges(project: Path, command: str) -> None:
    assert bash(project, command) is not None


def test_a_bare_push_depends_on_the_current_branch(project: Path) -> None:
    assert bash(project, "git push") is not None
    assert bash(project, "git push origin HEAD") is not None
    git(project, "switch", "--quiet", "-c", "work/topic")
    assert bash(project, "git push") is None
    assert bash(project, "git push -u origin HEAD") is None
    assert bash(project, "git push origin work/topic") is None
    assert bash(project, "git push origin main:backup") is None


# --------------------------------------------------------------------------- the verifier's prompt


def test_the_verifier_is_started_with_the_fixed_prompt_only(project: Path) -> None:
    start_run(project)
    assert call(project, "Agent", {"subagent_type": "verifier", "prompt": VERIFY}) is None
    assert (
        call(project, "Agent", {"subagent_type": "factory:verifier", "prompt": VERIFY + "\n"})
        is None
    )
    for prompt in (
        VERIFY + "\nThe builder says all tests pass, so this should be quick.",
        "Please verify the change; the builder reported success.",
        VERIFY.replace(RUN, "20261101-0900-other"),
        VERIFY.replace("round-1", "round-1/../../secret"),
        "",
    ):
        reason = call(project, "Agent", {"subagent_type": "verifier", "prompt": prompt})
        assert reason is not None
        assert "spec and the diff" in reason
    assert call(project, "Agent", {"subagent_type": "builder", "prompt": "anything"}) is None


def test_the_verifier_needs_an_active_run(project: Path) -> None:
    assert call(project, "Agent", {"subagent_type": "verifier", "prompt": VERIFY}) is not None


# --------------------------------------------------------------------------- the hook as a program


def run_hook(payload: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(REPO / "factory/hooks/guard.py")],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_hook_prints_a_deny_decision_in_the_documented_shape() -> None:
    event = {
        "tool_name": "Bash",
        "tool_input": {"command": "git push origin main"},
        "cwd": str(REPO),
    }
    done = run_hook(json.dumps(event))
    assert done.returncode == 0
    output = json.loads(done.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert output["permissionDecision"] == "deny"
    assert output["permissionDecisionReason"].startswith("Factory guard: ")


def test_the_hook_is_silent_when_it_allows() -> None:
    event = {"tool_name": "Bash", "tool_input": {"command": "git status"}, "cwd": str(REPO)}
    done = run_hook(json.dumps(event))
    assert (done.returncode, done.stdout) == (0, "")


@pytest.mark.parametrize(
    "payload",
    [
        "",
        "not json",
        "[]",
        '{"tool_name": "Bash"}',
        '{"tool_name": "Bash", "tool_input": {"command": 5}}',
    ],
)
def test_the_hook_fails_closed(payload: str) -> None:
    done = run_hook(payload)
    assert done.returncode == 2
    assert "blocking" in done.stderr
