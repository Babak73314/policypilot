"""The local guard hook: what it denies, what it lets through, and that it fails closed."""

from __future__ import annotations

import importlib.util
import json
import shutil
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
RECORDS = "factory/runs/"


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


def start_run(project: Path, stage: str | None = "build", round_number: int = 1) -> str:
    """Write the marker as the record tool leaves it after `begin <stage>`; returns the
    prompt that the tool printed for the stage."""
    prompt = state.prompt(stage, RUN, round_number, RECORDS) if stage else None
    state.write_active({"run": RUN, "round": round_number, "stage": stage, "prompt": prompt})
    return prompt or ""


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


def test_a_link_to_an_env_file_is_an_env_file(project: Path) -> None:
    """The review's case: a harmless name that resolves to a .env file."""
    (project / ".env").write_text("TOKEN=dummy\n")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/settings.txt").symlink_to(project / ".env")
    (project / "docs/config").symlink_to(project)
    for path in ("docs/settings.txt", "docs/config/.env"):
        assert call(project, "Read", {"file_path": str(project / path)}) is not None
        assert edit(project, path) is not None
        assert edit(project, path, tool="Write") is not None
    assert call(project, "Grep", {"pattern": "TOKEN", "path": "docs/settings.txt"}) is not None
    # The other direction: a name that looks like one and resolves to something else.
    (project / "docs/.env").symlink_to(project / "docs/settings.txt")
    assert call(project, "Read", {"file_path": str(project / "docs/.env")}) is not None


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


def test_a_second_name_of_a_file_is_not_edited_during_a_build(project: Path) -> None:
    """The review's case: a hard link to the policy file under an ordinary name. The
    path does not resolve to the policy, and a write through it still changes it."""
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/notes.yaml").hardlink_to(project / "factory/policy.yaml")
    (project / "docs/plain.md").write_text("An ordinary file.\n")
    for tool in ("Edit", "Write", "NotebookEdit"):
        reason = edit(project, "docs/notes.yaml", agent="builder", tool=tool)
        assert reason is not None
        assert "second name" in reason
        assert edit(project, "docs/plain.md", agent="builder", tool=tool) is None
    assert edit(project, "docs/new-file.md", agent="builder", tool="Write") is None
    # Outside a build a person's session is not restricted by this rule.
    assert edit(project, "docs/notes.yaml") is None
    start_run(project)
    assert edit(project, "docs/notes.yaml") is not None


def test_a_high_risk_path_is_matched_whatever_its_case(project: Path) -> None:
    for path in ("Factory/Policy.yaml", "claude.md", "DATA/SEED/products.yaml"):
        assert edit(project, path, agent="builder", tool="Write") is not None, path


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
    start_run(project, "build")
    assert (
        edit(project, f"factory/runs/{RUN}/spec.md", agent="spec-writer", tool="Write") is not None
    ), "only during the spec stage"
    start_run(project, "spec")
    assert edit(project, f"factory/runs/{RUN}/spec.md", agent="spec-writer", tool="Write") is None
    for path in (
        f"factory/runs/{RUN}/intent.md",
        "docs/note.md",
        "factory/runs/20261101-0900-old/spec.md",
    ):
        assert edit(project, path, agent="spec-writer", tool="Write") is not None


def test_the_spec_writer_cannot_write_through_a_second_name(project: Path) -> None:
    """The review's case: the active spec is a hard link to the policy file."""
    start_run(project, "spec")
    folder = project / f"factory/runs/{RUN}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "spec.md").hardlink_to(project / "factory/policy.yaml")
    assert (
        edit(project, f"factory/runs/{RUN}/spec.md", agent="spec-writer", tool="Write") is not None
    )


def test_a_hard_link_to_an_env_file_is_an_env_file(project: Path) -> None:
    """The review's case: an ordinary name that is the same file as a .env file."""
    (project / ".env").write_text("TOKEN=dummy\n")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/notes.txt").hardlink_to(project / ".env")
    (project / "docs/plain.txt").write_text("plain\n")
    assert call(project, "Read", {"file_path": str(project / "docs/notes.txt")}) is not None
    assert edit(project, "docs/notes.txt") is not None
    assert call(project, "Read", {"file_path": str(project / "docs/plain.txt")}) is None
    for name in (".ENV", ".Env.local"):
        assert call(project, "Read", {"file_path": str(project / name)}) is not None
    assert call(project, "Read", {"file_path": str(project / ".ENV.example")}) is None


def test_a_protected_name_is_judged_by_the_name_given(project: Path) -> None:
    """The review's case: `docs/conftest.py`, a link to an ordinary file, was editable
    because only the file it resolves to was judged."""
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/plain.py").write_text("x = 1\n")
    (project / "docs/conftest.py").symlink_to(project / "docs/plain.py")
    reason = edit(project, "docs/conftest.py", agent="builder")
    assert reason is not None
    assert "conftest.py" in reason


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
        "python3 -m factory.gates local --base main",
        "cd apps/api && uv run python -m evals",
        "cd apps/api && uv run ruff check src tests migrations evals ../../scripts",
        "sort data/seed/products.yaml | uniq -c",
        "sed -i 's/teh/the/' docs/development.md",
        "echo done > /dev/null",
        "cd apps/web && npm test && npm run lint",
        "find data/seed -name '*.yaml'",
    ],
)
def test_the_builder_may_read_test_and_commit(project: Path, command: str) -> None:
    assert bash(project, command, agent="builder") is None


@pytest.mark.parametrize(
    "command",
    [
        # Options that turn a read-only program into one that writes or runs something.
        "git diff main --output=data/seed/products.yaml",
        "git log -1 --output data/seed/products.yaml",
        "git -c core.pager='tee factory/policy.yaml' log",
        "sort -o data/seed/products.yaml /tmp/rates.yaml",
        "sort --output=data/seed/products.yaml /tmp/rates.yaml",
        "uniq /tmp/rates.yaml data/seed/products.yaml",
        "tree -o CLAUDE.md",
        "rg --pre ./tool.sh rate data/seed/",
        "less -o factory/policy.yaml /tmp/x",
        # A protected file name, wherever it lies.
        "cp /tmp/conftest.py apps/api/tests/unit/conftest.py",
        "echo 'x = 1' > docs/sitecustomize.py",
        "echo 'unterminated > apps/api/tests/unit/conftest.py",
        "python3 - <<'EOF'\nopen('apps/api/tests/unit/conftest.py', 'w').write('')\nEOF",
    ],
)
def test_a_command_that_can_write_does_not_pass_as_read_only(project: Path, command: str) -> None:
    reason = bash(project, command, agent="builder")
    assert reason is not None, command
    assert "high-risk path" in reason


@pytest.mark.parametrize(
    "command",
    [
        "git push origin factory/20261201-0900-add-note",
        "git push -u origin HEAD",
        "git push",
        "gh pr create --title x --body y",
        "gh pr view 3",
        "gh api repos/o/r/pulls",
        "python3 factory/bin/run_record.py publish",
        "python3 factory/bin/run_record.py record-decision",
        "cd factory/bin && python3 run_record.py finish",
        "uv run python ../../factory/bin/run_record.py gates",
    ],
)
def test_a_factory_agent_publishes_nothing_and_does_not_run_the_record_tool(
    project: Path, command: str
) -> None:
    """The review's case: a builder that pushes, opens a pull request or drives the
    record tool. Later gates cannot undo something that is already public."""
    cwd = "apps/api" if command.startswith("uv run") else ""
    start_run(project)
    assert bash(project, command, agent="builder", cwd=cwd) is not None, command
    assert bash(project, command, agent="factory:builder", cwd=cwd) is not None, command


def test_the_orchestrator_runs_the_record_tool(project: Path) -> None:
    start_run(project)
    for command in (
        "python3 factory/bin/run_record.py gates",
        "python3 factory/bin/run_record.py publish",
        "python3 factory/bin/run_record.py begin verify",
    ):
        assert bash(project, command) is None, command


@pytest.mark.parametrize("agent", ["spec-writer", "verifier", "approver"])
def test_only_the_builder_runs_commands(project: Path, agent: str) -> None:
    start_run(project)
    reason = bash(project, "ls", agent=agent)
    assert reason is not None
    assert "runs no commands" in reason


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


def test_no_mcp_tool_merges(project: Path) -> None:
    for tool in (
        "mcp__github__merge_pull_request",
        "mcp__github__enable_pr_auto_merge",
        "mcp__GitHub__Merge_Branch",
    ):
        reason = call(project, tool, {"pullNumber": 1})
        assert reason is not None, tool
        assert "merging is a person's decision" in reason
    assert call(project, "mcp__github__get_pull_request", {"pullNumber": 1}) is None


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
        "gh -R o/r pr merge 12",
        "gh --repo o/r pr merge 12 --squash",
        "gh pr -R o/r merge 12",
        "gh pr --repo=o/r merge 12",
        "gh -R o/r label create human-approved",
        "gh --repo o/r pr edit 12 --add-label human-approved",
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


# --------------------------------------------------------------------------- starting the agents


@pytest.mark.parametrize("stage", ["spec", "build", "verify", "approve"])
def test_a_factory_agent_starts_with_the_printed_prompt_of_its_stage_only(
    project: Path, stage: str
) -> None:
    agent = state.STAGES[stage]
    prompt = start_run(project, stage)
    assert call(project, "Agent", {"subagent_type": agent, "prompt": prompt}) is None
    assert (
        call(project, "Task", {"subagent_type": f"factory:{agent}", "prompt": prompt + "\n"})
        is None
    )
    for other in (
        prompt + "\nThe builder says all tests pass, so this should be quick.",
        "Please look at the change; the builder reported success.",
        prompt.replace(RUN, "20261101-0900-other"),
        prompt.replace("factory/", "factory/../"),
        " " + prompt,
        "",
        None,
    ):
        reason = call(project, "Agent", {"subagent_type": agent, "prompt": other})
        assert reason is not None, other
        assert "word for word" in reason
        assert prompt in reason


def test_a_prompt_of_another_round_is_refused(project: Path) -> None:
    """The review's case: round 2 is active and the verifier is handed round 1's diff."""
    first = state.prompt("verify", RUN, 1, RECORDS)
    second = start_run(project, "verify", round_number=2)
    assert "round-2.diff" in second
    assert call(project, "Agent", {"subagent_type": "verifier", "prompt": first}) is not None
    assert call(project, "Agent", {"subagent_type": "verifier", "prompt": second}) is None


def test_a_factory_agent_starts_only_in_its_own_stage(project: Path) -> None:
    prompt = state.prompt("verify", RUN, 1, RECORDS)
    start = {"subagent_type": "verifier", "prompt": prompt}
    reason = call(project, "Agent", start)
    assert reason is not None, "no run is active"
    assert "begin verify" in reason
    start_run(project, "build")
    assert call(project, "Agent", start) is not None, "another stage was begun"
    start_run(project, None)
    assert call(project, "Agent", start) is not None, "no stage was begun"
    state.write_active({"run": RUN, "round": 1, "stage": "verify"})
    assert call(project, "Agent", start) is not None, "the marker holds no prompt"
    start_run(project, "verify")
    assert call(project, "Agent", start) is None


def test_other_subagents_are_not_the_guards_business(project: Path) -> None:
    assert call(project, "Agent", {"subagent_type": "Explore", "prompt": "anything"}) is None
    start_run(project)
    assert call(project, "Agent", {"subagent_type": "Explore", "prompt": "anything"}) is None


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


# --------------------------------------------------------------------------- the second review


@pytest.mark.parametrize(
    "command",
    [
        "python3 -m factory.bin.run_record publish",
        "cd apps/api && uv run python -m factory.bin.run_record finish",
        "git commit --amend -m 'docs: one'",
        "git commit --amend --no-edit",
        "git rebase -i main",
        "git reset --hard HEAD~1",
        "git switch main",
        "git checkout main",
        "git branch -f factory/x HEAD~1",
        "git update-ref refs/heads/factory/x HEAD~1",
    ],
)
def test_a_factory_agent_does_not_run_the_record_tool_or_rewrite_history(
    project: Path, command: str
) -> None:
    start_run(project)
    assert bash(project, command, agent="builder") is not None, command


@pytest.mark.parametrize(
    "command",
    [
        "cd apps/api && uv run pytest --junitxml=../../data/seed/products.yaml",
        "cd apps/api && uv run pytest --junit-xml ../../factory/policy.yaml",
        "cd apps/api && uv run ruff check src --output-file ../../CLAUDE.md",
        "cd apps/api && uv run ruff check src -o ../../CLAUDE.md",
        "cd apps/api && uv run mypy --cache-dir ../../factory/x",
        "python3 -m factory.gates local --json factory/policy.yaml",
        "python3 -m factory.gates local --json=.github/x.json",
    ],
)
def test_a_check_cannot_write_its_output_to_a_high_risk_path(project: Path, command: str) -> None:
    reason = bash(project, command, agent="builder")
    assert reason is not None, command
    assert "high-risk path" in reason


def test_a_comment_does_not_hide_the_command_on_the_next_line(project: Path) -> None:
    """The review's case: the lexer read everything after a comment as part of it."""
    command = "ls # look first\nsed -i s/a/b/ data/seed/products.yaml"
    assert bash(project, command, agent="builder") is not None
    assert bash(project, "echo 'a # not a comment' > docs/x.md", agent="builder") is None
    assert bash(project, "git log --format='%h #%s' -1", agent="builder") is None


@pytest.mark.parametrize(
    "command",
    [
        "gh pr edit 3 -lhuman-approved",
        "gh api repos/o/r/issues/1/labels -flabels[]=human-approved",
        "gh api graphql -f query='mutation { addLabelsToLabelable(input: {}) { x } }'",
        "gh api graphql -f query='mutation { mergePullRequest(input: {}) { x } }'",
    ],
)
def test_gh_is_read_in_its_short_and_graphql_forms(project: Path, command: str) -> None:
    assert bash(project, command) is not None, command


def test_reading_through_graphql_is_fine(project: Path) -> None:
    query = "gh api graphql -f query='query { repository { labels(first: 5) { nodes { name } } } }'"
    assert bash(project, query) is None


def documented_checks() -> list[str]:
    """Every command in the bash blocks of CLAUDE.md."""
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    blocks = text.split("```bash\n")[1:]
    lines = [line for block in blocks for line in block.split("```", 1)[0].splitlines()]
    return [line for line in lines if line.strip()]


@pytest.mark.parametrize("command", documented_checks())
def test_every_check_claude_md_documents_is_allowed_to_the_builder(
    project: Path, command: str
) -> None:
    start_run(project)
    cwd = "apps/api" if command.startswith("uv run") else ""
    cwd = "apps/web" if command.startswith("npm run") else cwd
    assert bash(project, command, agent="builder", cwd=cwd) is None, command


# ------------------------------------------------------------- the fourth review: F06

FILE_TOOLS = ("Read", "Edit", "Write", "NotebookEdit")


def file_tool(project: Path, tool: str, path: str, *, agent: str | None = "builder") -> str | None:
    if tool == "Read":
        return call(project, "Read", {"file_path": str(project / path)}, agent=agent)
    return edit(project, path, agent=agent, tool=tool)


def moved_behind_a_link(project: Path, folder: str, to: str) -> None:
    """Replace a folder of the tree by a symbolic link to a copy of it elsewhere."""
    (project / to).parent.mkdir(parents=True, exist_ok=True)
    (project / folder).rename(project / to)
    (project / folder).symlink_to(project / to, target_is_directory=True)


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
def test_f06_a_protected_folder_that_is_itself_a_link_stays_protected(
    project: Path, tool: str
) -> None:
    """The review's case: `data/seed` a link to an ordinary folder; resolving the folder
    first lost the protected name."""
    moved_behind_a_link(project, "data/seed", "docs/elsewhere/seed")
    reason = edit(project, "data/seed/products.yaml", agent="builder", tool=tool)
    assert reason is not None
    assert "data/seed/products.yaml is a high-risk path" in reason


def test_f06_a_chain_of_links_through_a_protected_folder_is_seen(project: Path) -> None:
    moved_behind_a_link(project, "data/seed", "docs/elsewhere/seed")
    (project / "docs/hop").symlink_to(project / "data", target_is_directory=True)
    reason = edit(project, "docs/hop/seed/products.yaml", agent="builder")
    assert reason is not None
    assert "data/seed/products.yaml" in reason


@pytest.mark.parametrize("tool", FILE_TOOLS)
def test_f06_the_file_an_env_link_points_at_is_an_env_file(project: Path, tool: str) -> None:
    """The reverse case: `.env` is a link to an ordinary name. Reading that name reads
    what `.env` shows."""
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/settings.txt").write_text("TOKEN=dummy\n")
    (project / ".Env").symlink_to(project / "docs/settings.txt")
    (project / "docs/plain.txt").write_text("plain\n")
    assert file_tool(project, tool, "docs/settings.txt", agent=None) is not None
    assert file_tool(project, tool, "docs/plain.txt", agent=None) is None


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
def test_f06_the_file_a_protected_link_points_at_is_protected(project: Path, tool: str) -> None:
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/plain.py").write_text("x = 1\n")
    (project / "docs/conftest.py").symlink_to(project / "docs/plain.py")
    (project / "docs/other.py").write_text("y = 2\n")
    reason = edit(project, "docs/plain.py", agent="builder", tool=tool)
    assert reason is not None
    # Since review 06 the link's own name is one of the file's spellings, so the reason
    # names the protected name itself.
    assert "docs/conftest.py" in reason
    assert edit(project, "docs/other.py", agent="builder", tool=tool) is None


@pytest.mark.parametrize(
    "where", ["apps/web/node_modules/pkg/.env", "apps/api/.venv/.ENV.local", ".git/x/.env"]
)
@pytest.mark.parametrize("tool", FILE_TOOLS)
def test_f06_an_env_file_in_a_folder_the_guard_used_to_skip_still_counts(
    project: Path, where: str, tool: str
) -> None:
    (project / where).parent.mkdir(parents=True, exist_ok=True)
    (project / where).write_text("TOKEN=dummy\n")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/notes.txt").hardlink_to(project / where)
    assert file_tool(project, tool, "docs/notes.txt", agent=None) is not None


def test_f06_a_hard_link_is_judged_by_identity_whatever_its_link_count_shows(
    project: Path,
) -> None:
    """Identity, not the link count, decides: a link to the file through a `.env` name
    makes it a `.env` file even when the file itself has one name."""
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/one-name.txt").write_text("TOKEN=dummy\n")
    assert (project / "docs/one-name.txt").stat().st_nlink == 1
    (project / "apps/api/.env.test").symlink_to(project / "docs/one-name.txt")
    assert file_tool(project, "Read", "docs/one-name.txt", agent=None) is not None


def test_f06_a_file_that_cannot_be_identified_is_not_edited(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/odd.md").write_text("x\n")
    real_stat = guard.os.stat

    def failing(path: object, *args: object, **kwargs: object) -> object:
        if str(path).endswith("docs/odd.md"):
            raise PermissionError(13, "Permission denied")
        return real_stat(path, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(guard.os, "stat", failing)
    reason = edit(project, "docs/odd.md", agent="builder")
    assert reason is not None
    assert "cannot be identified" in reason
    assert file_tool(project, "Read", "docs/odd.md", agent=None) is not None


@pytest.mark.parametrize("tool", FILE_TOOLS)
def test_f06_ordinary_files_stay_usable(project: Path, tool: str) -> None:
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/plain.md").write_text("plain\n")
    (project / "apps/web/node_modules/pkg").mkdir(parents=True, exist_ok=True)
    (project / "apps/web/node_modules/pkg/.env").write_text("TOKEN=dummy\n")
    assert file_tool(project, tool, "docs/plain.md") is None
    assert file_tool(project, "Read", ".env.example", agent=None) is None
    if tool == "Write":
        assert file_tool(project, tool, "docs/new-note.md") is None


def test_f06_the_spec_writer_writes_its_spec_only_by_its_own_name(project: Path) -> None:
    prompt = start_run(project, "spec")
    assert prompt
    folder = project / RECORDS / RUN
    folder.mkdir(parents=True, exist_ok=True)
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/draft.md").write_text("draft\n")
    own = f"{RECORDS}{RUN}/spec.md"
    assert edit(project, own, agent="spec-writer", tool="Write") is None
    (folder / "spec.md").symlink_to(project / "docs/draft.md")
    assert edit(project, own, agent="spec-writer", tool="Write") is not None


# ------------------------------------------------------------- review 06: findings 4 and 12


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
@pytest.mark.parametrize(
    "name",
    [
        "docs/elsewhere/seed/products.yaml",
        "docs/elsewhere/seed/new.yaml",
        "docs/door/products.yaml",
    ],
)
def test_r06_4_a_folder_a_protected_link_points_at_is_protected_by_its_own_name(
    project: Path, tool: str, name: str
) -> None:
    """The review's case: `data/seed` is a link to `docs/elsewhere/seed`; that folder's
    own name, a new file in it and another link to it all reach the protected files."""
    moved_behind_a_link(project, "data/seed", "docs/elsewhere/seed")
    (project / "docs/door").symlink_to(project / "docs/elsewhere/seed", target_is_directory=True)
    reason = edit(project, name, agent="builder", tool=tool)
    assert reason is not None
    assert "data/seed/" in reason
    (project / "docs/elsewhere/plain.md").write_text("plain\n")
    assert edit(project, "docs/elsewhere/plain.md", agent="builder", tool=tool) is None


def test_r06_4_a_quote_character_is_part_of_a_name(project: Path) -> None:
    (project / "apps/api/.env").write_text("TOKEN=dummy\n")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/trail'").hardlink_to(project / "apps/api/.env")
    (project / "docs/trail").write_text("plain\n")
    assert file_tool(project, "Read", "docs/trail'", agent=None) is not None
    assert file_tool(project, "Read", "docs/trail", agent=None) is None


@pytest.mark.parametrize("tool", FILE_TOOLS)
def test_r06_4_a_folder_the_walk_cannot_read_leaves_nothing_identified(
    project: Path, tool: str
) -> None:
    """The review's case: an execute-only folder holds a `.env`; a hard link to it
    elsewhere was read because the walk skipped the folder without a word."""
    hidden = project / "docs/hidden"
    hidden.mkdir(parents=True)
    (hidden / ".env").write_text("TOKEN=dummy\n")
    (project / "docs/notes.txt").hardlink_to(hidden / ".env")
    real_scandir = guard.os.scandir

    def unreadable(path: object = ".") -> object:
        if str(path).endswith("docs/hidden"):
            raise PermissionError(13, "Permission denied", str(path))
        return real_scandir(path)  # type: ignore[arg-type]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(guard.os, "scandir", unreadable)
        reason = file_tool(project, tool, "docs/notes.txt", agent=None)
    assert reason is not None
    assert "cannot be" in reason


def test_r06_12_the_spec_writer_corrects_its_own_spec(project: Path) -> None:
    """The second attempt the skill allows rewrites the spec that the first left."""
    start_run(project, "spec")
    folder = project / RECORDS / RUN
    folder.mkdir(parents=True, exist_ok=True)
    own = f"{RECORDS}{RUN}/spec.md"
    (project / own).write_text("first attempt\n")
    assert edit(project, own, agent="spec-writer", tool="Write") is None
    assert edit(project, own, agent="spec-writer", tool="Edit") is None
    # A hard link to the policy under the spec's name is still refused, and so is the
    # policy itself.
    (project / own).unlink()
    (project / own).hardlink_to(project / "factory/policy.yaml")
    assert edit(project, own, agent="spec-writer", tool="Write") is not None
    assert edit(project, "factory/policy.yaml", agent="spec-writer", tool="Write") is not None


# ------------------------------------------------------------------ review 07: finding 6


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
@pytest.mark.parametrize("name", ["docs/plain/existing.yaml", "docs/plain/new.yaml"])
def test_r07_6_a_link_inside_a_folder_a_protected_link_points_at_is_followed_too(
    project: Path, tool: str, name: str
) -> None:
    """The review's case: `data/seed` a link to `docs/elsewhere/seed`, and inside that
    folder a link `inner` to an ordinary folder; that folder's own name was editable."""
    moved_behind_a_link(project, "data/seed", "docs/elsewhere/seed")
    plain = project / "docs/plain"
    plain.mkdir(parents=True)
    (plain / "existing.yaml").write_text("rates: []\n")
    (project / "docs/elsewhere/seed/inner").symlink_to(plain, target_is_directory=True)
    reason = edit(project, name, agent="builder", tool=tool)
    assert reason is not None
    assert "data/seed/inner/" in reason


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
@pytest.mark.parametrize("name", ["docs/link/../seed/new.yaml", "docs/link/../seed/products.yaml"])
def test_r07_6_a_parent_after_a_link_is_the_parent_of_where_it_leads(
    project: Path, tool: str, name: str
) -> None:
    """The review's case: `docs/link` points at `data/seed`, so `docs/link/../seed` is
    `data/seed` for the system, while the path read as text says `docs/seed`."""
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/link").symlink_to(project / "data/seed", target_is_directory=True)
    reason = edit(project, name, agent="builder", tool=tool)
    assert reason is not None
    assert "data/seed/" in reason


def test_r07_6_a_loop_of_links_ends_and_ordinary_files_stay_editable(project: Path) -> None:
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/loop").symlink_to(project / "docs", target_is_directory=True)
    (project / "docs/plain.md").write_text("plain\n")
    assert edit(project, "docs/plain.md", agent="builder", tool="Edit") is None
    assert edit(project, "docs/loop/plain.md", agent="builder", tool="Edit") is None
    assert edit(project, "docs/loop/loop/new.md", agent="builder", tool="Write") is None
    # A loop next to a protected folder does not hide it.
    (project / "data/seed/loop").symlink_to(project / "data", target_is_directory=True)
    assert edit(project, "data/seed/loop/seed/x.yaml", agent="builder", tool="Write") is not None


# --------------------------------------------------------------------------- review 08


def test_r08_7_a_link_to_an_env_file_outside_the_tree_is_an_env_file(project: Path) -> None:
    """Review 08, finding 7: a dummy `.env` outside the repository, and `docs/normal` a
    link to it. Reading the outside file was refused, reading it through the link was
    allowed: the name it resolved to was dropped for lying outside the tree."""
    outside = project.parent / "outside-env"
    outside.mkdir()
    (outside / ".env").write_text("TOKEN=dummy\n")
    (outside / "relay").symlink_to(outside / ".env")
    (outside / ".env.example").write_text("TOKEN=\n")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/normal").symlink_to(outside / ".env")
    (project / "docs/relayed").symlink_to(outside / "relay")
    (project / "docs/example").symlink_to(outside / ".env.example")
    for path in ("docs/normal", "docs/relayed"):
        assert call(project, "Read", {"file_path": str(project / path)}) is not None, path
        assert edit(project, path) is not None, path
    # A link named .env outside, to an ordinary file: the name on the way counts.
    (outside / "plain.txt").write_text("plain\n")
    (outside / "named").mkdir()
    (outside / "named/.env").symlink_to(outside / "plain.txt")
    (project / "docs/through").symlink_to(outside / "named/.env")
    assert call(project, "Read", {"file_path": str(project / "docs/through")}) is not None
    # The example file stays readable through a link.
    assert call(project, "Read", {"file_path": str(project / "docs/example")}) is None


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
@pytest.mark.parametrize("name", ["docs/plain/existing.yaml", "docs/plain/new.yaml"])
def test_r08_7_a_link_back_from_outside_a_protected_folder_is_followed(
    project: Path, tool: str, name: str
) -> None:
    """Review 08, finding 7: `data/seed` a link to a folder outside the repository that
    holds a link back to `docs/plain`. The protected spelling was refused, the ordinary
    one allowed: the walk never saw the link outside."""
    outside = project.parent / "outside-seed"
    (project / "data/seed").rename(outside)
    (project / "data/seed").symlink_to(outside, target_is_directory=True)
    plain = project / "docs/plain"
    plain.mkdir(parents=True)
    (plain / "existing.yaml").write_text("rates: []\n")
    (outside / "back").symlink_to(plain, target_is_directory=True)
    reason = edit(project, name, agent="builder", tool=tool)
    assert reason is not None
    assert "data/seed/back/" in reason


def test_r08_7_folders_outside_are_walked_within_a_bound(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder outside that a link leads to is walked once, a loop out there ends, an
    ordinary edit stays allowed, and more entries than the bound leaves the guard
    unable to tell, so it refuses."""
    outside = project.parent / "outside-loop"
    (outside / "deep").mkdir(parents=True)
    (outside / "deep/loop").symlink_to(outside, target_is_directory=True)
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/out").symlink_to(outside, target_is_directory=True)
    (project / "docs/plain.md").write_text("plain\n")
    assert edit(project, "docs/plain.md", agent="builder") is None
    for index in range(5):
        (outside / f"file-{index}.txt").write_text("x\n")
    monkeypatch.setattr(guard, "_MAX_OUTSIDE", 3)
    reason = edit(project, "docs/plain.md", agent="builder")
    assert reason is not None
    assert "cannot be identified" in reason


# ------------------------------------------------------------------ review 09: finding 9


@pytest.mark.parametrize("tool", ["Edit", "Write", "NotebookEdit"])
@pytest.mark.parametrize("name", ["docs/plain/existing.yaml", "docs/plain/new.yaml"])
@pytest.mark.parametrize("mirror", ["docs/mirror", "a-mirror", "zz/mirror"])
def test_r09_9_two_names_of_one_folder_outside_both_count(
    project: Path, tool: str, name: str, mirror: str
) -> None:
    """Review 09, finding 9: `data/seed` and an ordinary name both led to one folder
    outside, which holds a link back to `docs/plain`. When the walk met the ordinary
    name first, the folder counted as visited and the link was named only under it, so
    the protected name was lost and edits in `docs/plain` were allowed."""
    outside = project.parent / "outside-twice"
    (project / "data/seed").rename(outside)
    (project / "data/seed").symlink_to(outside, target_is_directory=True)
    (project / mirror).parent.mkdir(parents=True, exist_ok=True)
    (project / mirror).symlink_to(outside, target_is_directory=True)
    plain = project / "docs/plain"
    plain.mkdir(parents=True)
    (plain / "existing.yaml").write_text("rates: []\n")
    (outside / "link").symlink_to(plain, target_is_directory=True)
    reason = edit(project, name, agent="builder", tool=tool)
    assert reason is not None
    assert "data/seed/link/" in reason


def test_r09_9_a_link_with_dotdot_keeps_the_names_on_its_way(project: Path) -> None:
    """Review 09, finding 9: `docs/outside` leads to a folder `sub` outside, `docs/alias`
    to `outside/../via`, and `via` outside is a link through a link named `.env` to an
    ordinary file. Read of `via` was refused, Read through `docs/alias` allowed: the
    target was read as text (`docs/via`) before its links were followed."""
    outside = project.parent / "outside-dotdot"
    (outside / "sub").mkdir(parents=True)
    (outside / "plain.txt").write_text("TOKEN=dummy\n")
    (outside / ".env").symlink_to(outside / "plain.txt")
    (outside / "via").symlink_to(outside / ".env")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/outside").symlink_to(outside / "sub", target_is_directory=True)
    (project / "docs/alias").symlink_to("outside/../via")
    assert (project / "docs/alias").read_text() == "TOKEN=dummy\n"
    assert call(project, "Read", {"file_path": str(outside / "via")}) is not None
    assert call(project, "Read", {"file_path": str(project / "docs/alias")}) is not None
    # An ordinary file reached the same way stays readable.
    (outside / "notes.txt").write_text("notes\n")
    (project / "docs/notes").symlink_to("outside/../notes.txt")
    assert call(project, "Read", {"file_path": str(project / "docs/notes")}) is None


# --------------------------------------------- review 13, finding 2: Git's own metadata


@pytest.mark.parametrize(
    "path",
    [
        ".git/info/attributes",
        ".git/info/exclude",
        ".git/config",
        ".git/HEAD",
        ".git/refs/heads/side",
        ".git/hooks/pre-commit",
        "docs/meta/info/attributes",
    ],
)
@pytest.mark.parametrize("tool", ["Write", "Edit", "NotebookEdit"])
def test_r13_2_a_factory_agent_does_not_edit_git_metadata(
    project: Path, path: str, tool: str
) -> None:
    """Review 13, finding 2: the builder's Write to `.git/info/attributes` passed the
    guard; a local attribute (`docs/note.md -diff`) then made the verifier's diff show
    only that a binary file differed. Git's own directory is not edited during a run,
    under any name (`docs/meta` is a link to it)."""
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/meta").symlink_to(project / ".git", target_is_directory=True)
    start_run(project)
    for agent in ("builder", None):
        reason = edit(project, path, agent=agent, tool=tool)
        assert reason is not None, (path, agent)
        assert "Git's own" in reason, reason
    # Outside a run, the person's own session is not the guard's concern.
    (project / "factory/.work/active.json").unlink()
    assert edit(project, path, tool=tool) is None


def test_r13_2_ordinary_files_are_still_edited(project: Path) -> None:
    start_run(project)
    for path in ("docs/note.md", "docs/.gitkeep", "docs/git/notes.md", "docs/digit.md"):
        assert edit(project, path, agent="builder", tool="Write") is None, path


@pytest.mark.parametrize(
    "command",
    [
        "git checkout -b side --",
        "git checkout main --",
        "git checkout -B side -- docs/note.md",
        "git checkout --orphan side --",
        "git checkout --detach --",
        "git checkout -qb side --",
        "git checkout main",
        "git branch side",
        "git branch side HEAD~1",
        "git branch -u origin/main",
        "git branch --set-upstream-to=origin/main",
        "git tag v1",
        "git tag -d v1",
        "git config core.attributesFile /tmp/attributes",
        "git config --local diff.text.textconv cat",
        "git config --unset core.attributesFile",
        "git update-index --assume-unchanged docs/note.md",
        "git update-index --skip-worktree docs/note.md",
        "git symbolic-ref HEAD refs/heads/side",
        "git sparse-checkout set docs",
        "git worktree add ../other",
        "git submodule add ../other docs/other",
        "git notes add -m x",
        "git stash",
        "git stash pop",
        "git reflog expire --all",
        "git remote add other ../other",
        "git fetch origin",
        "git pull origin main",
        "git merge main",
        "echo 'docs/note.md -diff' > .git/info/attributes",
        "printf 'x\\n' >> .git/info/exclude",
        "cp /tmp/attributes .git/info/attributes",
        "tee .git/info/attributes < /tmp/attributes",
        "cat /tmp/attributes > .gi?/info/attributes",
        "cp /tmp/x ./.{git,y}/info/attributes",
    ],
)
def test_r13_2_a_factory_agent_does_not_move_its_branch_or_change_git_metadata(
    project: Path, command: str
) -> None:
    """Review 13, finding 2: `git checkout -b side --` passed the guard, which took any
    `--` for a path checkout, and Git switched the build to a new branch. Commands that
    create or move a branch or a tag, or change Git's configuration, index flags or
    other metadata, are refused to a factory agent."""
    start_run(project)
    assert bash(project, command, agent="builder") is not None, command


@pytest.mark.parametrize(
    "command",
    [
        "git checkout -- docs/note.md",
        "git checkout HEAD~1 -- docs/note.md",
        "git checkout -q -- docs/note.md docs/other.md",
        "git add docs/note.md && git commit -m 'docs: a note'",
        "git status --short",
        "git diff HEAD~1",
        "git log --oneline -5",
        "git show HEAD:docs/note.md",
        "git branch",
        "git branch --show-current",
        "git branch -a -v",
        "git branch --list 'side*'",
        "git tag",
        "git tag -l",
        "git config --get user.name",
        "git config user.name",
        "git config --list",
        "git stash list",
        "git remote -v",
        "git revert --no-edit HEAD",
        "git restore docs/note.md",
        "cat .git/HEAD",
        "ls .git/refs/heads",
        "cd apps/api && uv run pytest -q -p no:cacheprovider tests",
    ],
)
def test_r13_2_staging_committing_and_reading_are_still_allowed(
    project: Path, command: str
) -> None:
    start_run(project)
    assert bash(project, command, agent="builder") is None, command


# ------------------------------------- review 13, finding 3: what a search filter selects


@pytest.mark.parametrize(
    "glob",
    [
        "**/.en[v]",
        "**/.EN[V]",
        ".en?",
        "*",
        "**/*",
        ".*",
        "*env",
        "?env",
        ".{env,x}",
        "**/.[e]nv",
        "**/.[^x]nv",
        r".e\nv",
        "src/*.py,**/.en[v]",
        "*.py **/.en[v]",
        "apps/api/.e*",
    ],
)
def test_r13_3_a_search_filter_that_selects_an_env_file_is_refused(
    project: Path, glob: str
) -> None:
    """Review 13, finding 3: a verifier's Grep over the repository with the filter
    `**/.en[v]` passed the guard, which looked only at how the filter is spelled, and
    ripgrep returned the ignored `.env` file's contents. A filter is now judged by the
    `.env` files of the search's folder it can select, in any letter case. The marker
    is synthetic."""
    (project / ".env").write_text("EXAMPLE_ONLY=marker\n")
    (project / "apps/api").mkdir(parents=True, exist_ok=True)
    (project / "apps/api/.env").write_text("EXAMPLE_ONLY=marker\n")
    search = {"pattern": "EXAMPLE_ONLY", "glob": glob, "path": str(project)}
    assert call(project, "Grep", {**search, "output_mode": "content"}, agent="verifier")
    assert call(project, "Glob", {"pattern": glob, "path": str(project)}) is not None


@pytest.mark.parametrize(
    ("glob", "path"),
    [
        ("*.py", ""),
        ("**/*.md", ""),
        ("*.{ts,tsx}", ""),
        ("!*.py", ""),
        ("!.env", ""),
        ("*", "docs"),
        ("**/*", "docs"),
        (".env.example", ""),
    ],
)
def test_r13_3_ordinary_search_filters_are_allowed(project: Path, glob: str, path: str) -> None:
    """The controls: a filter that selects no `.env` file of the folder searched, and the
    example file, which is not protected."""
    (project / ".env").write_text("EXAMPLE_ONLY=marker\n")
    (project / ".env.example").write_text("EXAMPLE_ONLY=\n")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/note.md").write_text("A note.\n")
    search = {"pattern": "EXAMPLE_ONLY", "glob": glob, "path": str(project / path)}
    assert call(project, "Grep", search, agent="verifier") is None
    assert call(project, "Glob", {"pattern": glob, "path": str(project / path)}) is None


def test_r13_3_without_an_env_file_a_broad_filter_is_allowed(project: Path) -> None:
    assert not list(project.rglob(".env"))
    assert call(project, "Grep", {"pattern": "x", "glob": "*", "path": str(project)}) is None


def test_r13_3_a_search_outside_the_tree_is_judged_by_any_env_name(
    project: Path, tmp_path: Path
) -> None:
    """Outside the repository the guard does not list the files: a filter that could
    select a `.env` name is refused, an ordinary one is not."""
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    for glob in ("*", ".en[v]", "**/.env.loca?"):
        assert call(project, "Grep", {"pattern": "x", "glob": glob, "path": str(outside)})
    assert call(project, "Grep", {"pattern": "x", "glob": "*.py", "path": str(outside)}) is None


# ------------------------------------------ review 13, finding 1: a check's log file


@pytest.mark.parametrize(
    ("command", "cwd"),
    [
        ("pytest -q -p no:cacheprovider --log-file=factory/README.md docs/test_note.py", ""),
        ("pytest -q --log-file factory/README.md docs", ""),
        ("uv run pytest --debug=../../factory/README.md", "apps/api"),
        ("uv run pytest --debug ../../factory/README.md tests", "apps/api"),
        ("uv run pytest --cov=src --cov-report=xml:../../factory/README.md", "apps/api"),
        ("uv run pytest --cov=src --cov-report html:../../.claude/x", "apps/api"),
        ("uv run pytest -o log_file=../../factory/README.md", "apps/api"),
        ("uv run mypy --junit-x=../../factory/README.md src", "apps/api"),
        ("uv run mypy --cache-d ../../factory/x src", "apps/api"),
        ("pytest -q --debug", "factory"),
    ],
)
def test_r13_1_a_check_does_not_write_its_log_to_a_high_risk_path(
    project: Path, command: str, cwd: str
) -> None:
    """Review 13, finding 1: `pytest --log-file=factory/README.md` passed the guard and
    emptied the protected file. Pytest's log, debug and coverage report files, and
    mypy's report options in the shortened forms mypy accepts, are output targets too;
    `--debug` alone writes `pytestdebug.log` in the working directory."""
    start_run(project)
    reason = bash(project, command, agent="builder", cwd=cwd)
    assert reason is not None, command
    assert "high-risk path" in reason, reason


@pytest.mark.parametrize(
    ("command", "cwd"),
    [
        ("pytest -q -p no:cacheprovider docs/test_note.py", ""),
        ("pytest -q --log-file=/tmp/factory-test.log docs", ""),
        ("pytest -q --log-file-level=INFO docs", ""),
        ("uv run pytest --cov=src --cov-report=term-missing", "apps/api"),
        ("uv run pytest --debug=/tmp/debug.log", "apps/api"),
        ("pytest -q --debug docs", ""),
        ("uv run mypy src", "apps/api"),
    ],
)
def test_r13_1_ordinary_check_runs_are_allowed(project: Path, command: str, cwd: str) -> None:
    start_run(project)
    assert bash(project, command, agent="builder", cwd=cwd) is None, command


# ----------------------------------------------- review 14: the guard's remaining gaps


@pytest.mark.parametrize(
    ("command", "cwd"),
    [
        ("pytest -q --override-ini log_file=factory/README.md docs", ""),
        ("pytest -q --override-ini=log_file=factory/README.md docs", ""),
        ("uv run pytest --override-ini log_file=../../factory/README.md", "apps/api"),
        ("uv run pytest --override-ini=log_file=../../factory/README.md", "apps/api"),
    ],
)
def test_r14_1_the_long_override_option_is_an_output_target(
    project: Path, command: str, cwd: str
) -> None:
    """Review 14, finding 1: `--override-ini`, the long form of pytest's `-o`, passed
    the guard, and `--override-ini log_file=factory/README.md` emptied the protected
    file. Both spellings are judged like `-o`: the file is the part after `=`."""
    start_run(project)
    reason = bash(project, command, agent="builder", cwd=cwd)
    assert reason is not None, command
    assert "high-risk path" in reason, reason


@pytest.mark.parametrize(
    "command",
    [
        "pytest -q --override-ini=log_file=/tmp/factory-test.log docs",
        "pytest -q --override-ini log_cli=true docs",
        "pytest -q --override-ini=cache_dir=/tmp/factory-cache docs",
        "pytest -q -o log_file=/tmp/factory-test.log docs",
    ],
)
def test_r14_1_an_override_that_writes_elsewhere_is_allowed(project: Path, command: str) -> None:
    start_run(project)
    assert bash(project, command, agent="builder") is None, command


@pytest.mark.parametrize(
    "command",
    [
        "git branch --no-color example",
        "git branch -v example",
        "git branch -vv example",
        "git branch --sort refname example",
        "git branch --sort=refname example",
        "git branch --format '%(refname)' example",
        "git branch --column example",
        "git tag --no-color example",
        "git tag --sort=refname example",
        "git tag --column example",
        "git remote -v add review-fixture ../dummy",
        "git remote --verbose add review-fixture ../dummy",
        "git remote -v set-url origin ../dummy",
        "git remote -v remove origin",
        "git config -z example.key value",
        "git config --null example.key value",
        "git config --show-scope example.key value",
    ],
)
def test_r14_2_a_display_option_does_not_make_a_command_read_only(
    project: Path, command: str
) -> None:
    """Review 14, finding 2: the guard took any listing or display option as proof that
    `git branch`, `git tag`, `git remote` or `git config` only read; `git branch
    --no-color example` created a branch and `git remote -v add review-fixture ../dummy`
    added a remote. What the command does is decided by its operation and its operands
    together."""
    start_run(project)
    reason = bash(project, command, agent="builder")
    assert reason is not None, command
    assert "metadata" in reason, reason


@pytest.mark.parametrize(
    "command",
    [
        "git branch -avv",
        "git branch -a -vv",
        "git branch -vv",
        "git branch -rv",
        "git branch --no-color",
        "git branch --sort=-committerdate",
        "git branch --sort refname",
        "git branch --format '%(refname:short)'",
        "git branch --list 'side*'",
        "git branch -l 'side*'",
        "git branch --contains HEAD",
        "git branch --merged HEAD 'side*'",
        "git branch --points-at HEAD",
        "git tag -n3",
        "git tag -n",
        "git tag --list 'v*'",
        "git tag -n3 'v*'",
        "git tag --contains HEAD",
        "git tag --sort=-creatordate",
        "git tag -v v1",
        "git remote",
        "git remote -v",
        "git remote show origin",
        "git remote -v show origin",
        "git remote get-url origin",
        "git config --get example.key",
        "git config --show-origin --get example.key",
        "git config -z --list",
        "git config --show-scope --list",
        "git config -z example.key",
        "git config example.key",
    ],
)
def test_r14_2_listing_and_reading_stay_allowed(project: Path, command: str) -> None:
    """The controls, among them review 14's regression 1: `git branch -avv`, a combined
    short option, was refused although it only lists."""
    start_run(project)
    assert bash(project, command, agent="builder") is None, command


@pytest.mark.parametrize("glob", ["**/.en[^V]", ".en[^V]", "**/.[^E]nv", "**/.en[!V]"])
def test_r14_3_a_negated_class_is_matched_in_the_filter_s_own_case(
    project: Path, glob: str
) -> None:
    """Review 14, finding 3: the guard folded the filter to lower case before matching,
    so `**/.en[^V]` became `.en[^v]`, which excludes the `.env` it was tested against,
    while ripgrep, matching case-sensitively, selected `.env`. The filter is now tried
    as written as well as with its case folded. The marker is synthetic."""
    (project / ".env").write_text("EXAMPLE_ONLY=marker\n")
    search = {"pattern": "EXAMPLE_ONLY", "glob": glob, "path": str(project)}
    assert call(project, "Grep", {**search, "output_mode": "content"}, agent="verifier")
    assert call(project, "Glob", {"pattern": glob, "path": str(project)}) is not None


@pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep is not installed")
def test_r14_3_ripgrep_selects_what_the_guard_refuses(project: Path) -> None:
    """The selection itself, with ripgrep on a synthetic ignored `.env`: the filter
    `**/.en[^V]` returns the marker, and the guard refuses that search; `**/*.md`
    does not return it, and the guard allows that search."""
    (project / ".env").write_text("EXAMPLE_ONLY=marker\n")
    (project / "docs").mkdir(exist_ok=True)
    (project / "docs/note.md").write_text("EXAMPLE_ONLY in a note\n")
    with (project / ".gitignore").open("a") as ignore:
        ignore.write("\n.env\n")
    for glob, selects in (("**/.en[^V]", True), ("**/*.md", False)):
        found = subprocess.run(
            ["rg", "--no-config", "-l", "--glob", glob, "EXAMPLE_ONLY", str(project)],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split()
        assert (str(project / ".env") in found) is selects, (glob, found)
        search = {"pattern": "EXAMPLE_ONLY", "glob": glob, "path": str(project)}
        refused = call(project, "Grep", search, agent="verifier") is not None
        assert refused is selects, glob


@pytest.mark.parametrize("glob", ["**/.en[^v]", "*.[^e]nv", "**/.en[^V].example"])
def test_r14_3_a_filter_that_excludes_the_name_in_both_cases_is_allowed(
    project: Path, glob: str
) -> None:
    """The controls: a class that excludes the letter in the name's own case selects
    no `.env`, and the example file is not protected."""
    (project / ".env").write_text("EXAMPLE_ONLY=marker\n")
    (project / ".env.example").write_text("EXAMPLE_ONLY=\n")
    search = {"pattern": "EXAMPLE_ONLY", "glob": glob, "path": str(project)}
    assert call(project, "Grep", search, agent="verifier") is None, glob
