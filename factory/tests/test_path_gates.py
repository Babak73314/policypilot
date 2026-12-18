"""Patterns, the policy file, the spec's front matter, and the scope and risk gates."""

from __future__ import annotations

import subprocess

import pytest

from conftest import REPO, spec_text
from factory.gates import patterns
from factory.gates.model import Change, Commit, History
from factory.gates.policy import PolicyError, combine, parse_policy
from factory.gates.risk import risk_gate
from factory.gates.scope import scope_gate
from factory.gates.spec import SpecError, parse_spec

POLICY = parse_policy((REPO / "factory/policy.yaml").read_text(encoding="utf-8"))
RUN = "20261201-0900-add-note"
SPEC_PATH = f"factory/runs/{RUN}/spec.md"
INTENT = Change(f"factory/runs/{RUN}/intent.md", "added")
SPEC = Change(SPEC_PATH, "added")


# --------------------------------------------------------------------------- patterns


@pytest.mark.parametrize(
    ("pattern", "path", "expected"),
    [
        ("docs/", "docs/roadmap.md", True),
        ("docs/", "docs/adr/0001.md", True),
        ("docs/", "docs", True),
        ("docs/", "docsx/roadmap.md", False),
        ("docs/roadmap.md", "docs/roadmap.md", True),
        ("docs/roadmap.md", "docs/roadmap.md.bak", False),
        ("docs/*.md", "docs/roadmap.md", True),
        ("docs/*.md", "docs/adr/0001.md", False),
        ("docs/**/*.md", "docs/adr/0001.md", True),
        ("docs/**/*.md", "docs/roadmap.md", True),
        ("docs/**", "docs/a/b/c.txt", True),
        ("**/*.py", "a/b/c.py", True),
        ("apps/web/src/lib/format.t?", "apps/web/src/lib/format.ts", True),
        ("a.b", "aXb", False),
    ],
)
def test_pattern_matching(pattern: str, path: str, expected: bool) -> None:
    assert patterns.matches(pattern, path) is expected


def test_matching_can_ignore_case() -> None:
    assert not patterns.matches(".github/", ".GitHub/workflows/ci.yml")
    assert patterns.matches(".github/", ".GitHub/workflows/ci.yml", casefold=True)


@pytest.mark.parametrize(
    "pattern", ["", " docs/", "/abs", "./rel", "a/../b", "a//b", "a\\b", "a/./b"]
)
def test_unclean_patterns_are_refused(pattern: str) -> None:
    with pytest.raises(patterns.PatternError):
        patterns.validate(pattern)


@pytest.mark.parametrize(
    ("allowed", "high", "expected"),
    [
        ("docs/", "data/seed/", False),
        ("data/seed/products.yaml", "data/seed/", True),
        ("data/", "data/seed/", True),
        ("apps/**/*.md", "apps/api/evals/", True),
        ("**/*.py", ".github/", True),
        ("CLAUDE.md", "CLAUDE.md", True),
        ("claude.md", "CLAUDE.md", True),
        ("apps/web/", "apps/api/evals/", False),
        ("apps/api/src/policypilot/services/", "apps/api/src/policypilot/seed/loader.py", False),
    ],
)
def test_overlap_errs_on_the_side_of_yes(allowed: str, high: str, expected: bool) -> None:
    assert patterns.may_overlap(allowed, high) is expected


EXISTING = [
    "apps/api/tests/conftest.py",
    "apps/api/tests/unit/test_tokens.py",
    "docs/roadmap.md",
    "docs/tools/build.py",
]


@pytest.mark.parametrize(
    ("allowed", "high", "expected"),
    [
        # A protected place: any overlap counts, as before.
        ("data/", "data/seed/", True),
        ("docs/", "data/seed/", False),
        ("apps/**/*.md", "apps/api/evals/", True),
        # A protected file name: a directory that holds none is not a request for one.
        ("docs/", "**/conftest.py", False),
        ("docs/roadmap.md", "**/conftest.py", False),
        ("docs/**/*.md", "**/conftest.py", False),
        ("docs/**/*.py", "**/conftest.py", False),
        # Naming one, or covering one that exists, is.
        ("docs/conftest.py", "**/conftest.py", True),
        ("conftest.py", "**/conftest.py", True),
        ("docs/CONFTEST.py", "**/conftest.py", True),
        ("apps/api/tests/", "**/conftest.py", True),
        ("apps/**/*.py", "**/conftest.py", True),
        ("**/*.py", "**/conftest.py", True),
        ("apps/api/tests/unit/", "**/conftest.py", False),
        # The review's cases: an exact path written as a directory, or without its slash.
        ("CLAUDE.md/", "CLAUDE.md", True),
        ("docs/conftest.py/", "**/conftest.py", True),
        ("factory", "factory/", True),
        ("Factory", "factory/", True),
        ("docs/sitecustomize/", "**/sitecustomize/**", True),
        ("docs/sitecustomize.py/", "**/sitecustomize.py", True),
    ],
)
def test_a_spec_reaches_a_protected_name_only_by_naming_it_or_covering_one(
    allowed: str, high: str, expected: bool
) -> None:
    assert patterns.reaches(allowed, high, EXISTING) is expected


def test_a_spec_for_ordinary_paths_does_not_reach_the_real_policy() -> None:
    """Every spec would escalate if a protected file name counted for every directory."""
    tracked = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, text=True, check=True
    ).stdout.split("\0")
    for allowed in ("docs/", "README.md", "apps/web/src/chat/", "apps/api/src/policypilot/api/"):
        hit = [
            entry.path for entry in POLICY.high if patterns.reaches(allowed, entry.path, tracked)
        ]
        assert hit == [], (allowed, hit)
    for allowed in ("apps/api/tests/", "apps/web/", "apps/api/src/policypilot/"):
        assert any(patterns.reaches(allowed, entry.path, tracked) for entry in POLICY.high), allowed


# --------------------------------------------------------------------------- policy


def test_the_policy_lists_the_paths_the_owner_named() -> None:
    for path in (
        "apps/api/src/policypilot/domain/rating/engine.py",
        "data/seed/products.yaml",
        "apps/api/tests/unit/rating/golden.yaml",
        "apps/api/tests/unit/rating/test_engine.py",
        "apps/api/evals/runner.py",
        ".github/workflows/ci.yml",
        ".claude/settings.json",
        ".claude/agents/builder.md",
        "factory/policy.yaml",
        "factory/gates/price.py",
        "factory/hooks/guard.py",
        "factory/STOP",
        "apps/api/src/policypilot/seed/loader.py",
        "apps/api/pyproject.toml",
        "apps/api/tests/conftest.py",
        "CLAUDE.md",
        ".GITHUB/workflows/ci.yml",
    ):
        assert POLICY.high_risk_rule(path) is not None, path
    for path in (
        "README.md",
        "docs/roadmap.md",
        "apps/web/src/chat/ChatPage.tsx",
        "apps/api/src/policypilot/services/leads.py",
        "apps/api/tests/unit/test_pii.py",
    ):
        assert POLICY.high_risk_rule(path) is None, path
    assert POLICY.approval_label == "human-approved"
    assert POLICY.protected_branch == "main"
    assert "factory-anchor.yml/factory-anchor" in POLICY.required_checks


@pytest.mark.parametrize(
    "path",
    [
        # what carries a premium to the customer, beyond the engine itself
        "apps/api/src/policypilot/services/quoting.py",
        "apps/api/src/policypilot/services/catalog.py",
        "apps/api/src/policypilot/i18n/formatting.py",
        "apps/api/src/policypilot/seed/run.py",
        "apps/web/src/components/QuoteCard.tsx",
        "apps/web/src/lib/format.ts",
        # a file that would shadow a protected module or reconfigure a check
        "apps/api/src/policypilot/seed/loader/__init__.py",
        "apps/api/tests/unit/conftest.py",
        "apps/api/conftest.py",
        "apps/api/pytest.ini",
        "apps/api/src/sitecustomize.py",
        "apps/api/src/usercustomize.py",
        # dependencies and the audit's exceptions
        "apps/api/uv.lock",
        "apps/api/pip-audit-ignore.txt",
        "scripts/audit_exceptions.py",
        "apps/api/tests/unit/test_audit_exceptions.py",
        # found unprotected by the second review
        "apps/api/src/policypilot/agents/guardrails.py",
        "apps/api/src/policypilot/agents/__init__.py",
        "apps/api/src/policypilot/db/models.py",
        "apps/api/migrations/versions/0001_initial.py",
        "apps/api/tests/unit/test_quote_text.py",
        "apps/api/pytest.toml",
        "apps/api/.pytest.toml",
        "apps/api/.pytest.ini",
        "apps/api/tox.ini",
        "apps/api/setup.cfg",
        "apps/api/tests/pyproject.toml",
        "apps/api/src/sitecustomize/__init__.py",
        "apps/web/vitest.config.ts",
        "apps/web/tsconfig.app.json",
        "apps/web/package.json",
        "apps/web/package-lock.json",
        "scripts/smoke.py",
        ".gitmodules",
    ],
)
def test_the_policy_covers_what_the_review_found_unprotected(path: str) -> None:
    assert POLICY.high_risk_rule(path) is not None


def policy_text(
    *,
    version: str = "1",
    label: str = "human-approved",
    branch: str = "main",
    returns: str = "2",
    checks: str = "required_checks:\n  - ci.yml/api\n",
    records: str = "factory/runs/",
    high: str = "high:\n  - path: data/seed/\n    reason: Rates.\n",
    extra: str = "",
) -> str:
    return (
        f"version: {version}\napproval_label: {label}\nprotected_branch: {branch}\n"
        f"max_returns: {returns}\n{checks}records: {records}\n{high}{extra}"
    )


def test_a_change_can_add_rules_but_not_remove_them() -> None:
    base = parse_policy(policy_text())
    head = parse_policy(
        policy_text(
            label="anything",
            branch="other",
            returns="9",
            checks="required_checks:\n  - ci.yml/web\n",
            records="elsewhere/",
            high="high:\n  - path: docs/\n    reason: New.\n",
        )
    )
    merged = combine(base, head)
    assert [entry.path for entry in merged.high] == ["data/seed/", "docs/"]
    assert merged.required_checks == ("ci.yml/api", "ci.yml/web")
    assert (merged.approval_label, merged.protected_branch) == ("human-approved", "main")
    assert (merged.max_returns, merged.records) == (2, "factory/runs/")
    assert combine(None, head) is head
    assert combine(base, None) is base
    with pytest.raises(PolicyError):
        combine(None, None)


def test_f05_the_event_of_a_workflow_the_base_requires_is_the_base_branchs() -> None:
    base = parse_policy(
        policy_text(
            checks="required_checks:\n  - ci.yml/api\n  - a.yml/x\n",
            extra="pull_request_target_workflows:\n  - a.yml\n",
        )
    )
    head = parse_policy(
        policy_text(
            checks="required_checks:\n  - ci.yml/api\n  - b.yml/y\n",
            extra="pull_request_target_workflows:\n  - ci.yml\n  - b.yml\n",
        )
    )
    merged = combine(base, head)
    assert merged.event_of("a.yml") == "pull_request_target"
    assert merged.event_of("ci.yml") == "pull_request", "a change cannot move the base's event"
    # A workflow the change itself adds may be named for pull_request_target: that only
    # makes its own judgement stricter, since no pull_request_target run of a workflow the
    # base branch does not hold can exist until the change is merged, so the check stays
    # missing (review 06, finding 17, corrected the report that said otherwise).
    assert merged.event_of("b.yml") == "pull_request_target"


@pytest.mark.parametrize(
    "extra",
    [
        "pull_request_target_workflows:\n  - other.yml\n",
        "pull_request_target_workflows:\n  - ci.yml\n  - ci.yml\n",
        "pull_request_target_workflows: ci.yml\n",
    ],
)
def test_f05_only_required_workflows_can_be_named_for_pull_request_target(extra: str) -> None:
    with pytest.raises(PolicyError, match="pull_request_target_workflows"):
        parse_policy(policy_text(extra=extra))


@pytest.mark.parametrize(
    "text",
    [
        policy_text(version="2"),
        policy_text(version="true"),
        policy_text(high=""),
        policy_text(records="r"),
        policy_text(high="high:\n  - path: ../a\n    reason: b\n"),
        policy_text(extra="extra: 1\n"),
        policy_text(returns="true"),
        policy_text(checks=""),
        policy_text(checks="required_checks: api\n"),
        policy_text(checks="required_checks:\n  - ci.yml/api\n  - ci.yml/api\n"),
        policy_text(checks="required_checks:\n  - api\n"),
        policy_text(checks="required_checks:\n  - ci.yml/api; rm\n"),
        policy_text(label="approved/../../pulls"),
        policy_text(label="needs review"),
        policy_text(label="-x"),
        policy_text(branch="main..other"),
        policy_text(branch="--all"),
    ],
)
def test_a_malformed_policy_is_an_error(text: str) -> None:
    with pytest.raises(PolicyError):
        parse_policy(text)


# --------------------------------------------------------------------------- spec


def test_a_spec_is_read() -> None:
    spec = parse_spec(spec_text(RUN, ["docs/", "README.md"], price_change=True))
    assert (spec.run, spec.price_change) == (RUN, True)
    assert spec.allowed_paths == ("docs/", "README.md")


@pytest.mark.parametrize(
    "text",
    [
        "# No front matter\n",
        "---\nrun: x\n",
        spec_text("not-a-run-id", ["docs/"]),
        spec_text(RUN, ["/absolute"]),
        spec_text(RUN, ["../outside"]),
        spec_text(RUN, ["docs/"]).replace("price_change: false", 'price_change: "false"'),
        spec_text(RUN, ["docs/"]).replace("price_change: false\n", ""),
        spec_text(RUN, ["docs/"]).replace("title:", "extra: 1\ntitle:"),
        spec_text(RUN, ["docs/"]).replace("allowed_paths:\n  - docs/\n", "allowed_paths: docs/\n"),
    ],
)
def test_a_malformed_spec_is_an_error(text: str) -> None:
    with pytest.raises(SpecError):
        parse_spec(text)


# --------------------------------------------------------------------------- scope


def history_of(*commits: list[Change]) -> History:
    return History(
        tuple(Commit(f"{index:040x}", tuple(changes)) for index, changes in enumerate(commits))
    )


def scope(
    changes: list[Change], spec: str | None, history: History, base_runs: set[str] | None = None
):
    files = {} if spec is None else {SPEC_PATH: spec}
    return scope_gate(changes, frozenset(base_runs or ()), POLICY, files.get, lambda: history)[0]


def test_scope_passes_when_every_file_is_listed() -> None:
    work = [Change("docs/note.md", "added"), Change("README.md", "modified")]
    result = scope(
        [INTENT, SPEC, *work],
        spec_text(RUN, ["docs/", "README.md"]),
        history_of([INTENT, SPEC], work),
    )
    assert result.status == "pass"
    assert result.data["run"] == RUN
    assert result.data["price_change"] is False


def test_scope_fails_on_a_file_outside_the_spec() -> None:
    work = [Change("docs/note.md", "added"), Change("scripts/tool.py", "added")]
    result = scope(
        [INTENT, SPEC, *work], spec_text(RUN, ["docs/"]), history_of([INTENT, SPEC], work)
    )
    assert result.status == "fail"
    assert result.details == ("outside the spec's allowed paths: scripts/tool.py",)


def test_a_rename_out_of_scope_is_caught_on_either_side() -> None:
    work = [Change("docs/old.md", "removed"), Change("notes/new.md", "added")]
    result = scope(
        [INTENT, SPEC, *work], spec_text(RUN, ["docs/"]), history_of([INTENT, SPEC], work)
    )
    assert result.status == "fail"
    assert "notes/new.md" in result.details[0]


def test_scope_is_skipped_without_a_run_folder() -> None:
    result = scope([Change("docs/note.md", "modified")], None, history_of())
    assert result.status == "skipped"
    assert "risk and price gates still apply" in result.summary


def test_an_existing_run_folder_is_not_a_new_run() -> None:
    changes = [Change(f"factory/runs/{RUN}/extra.md", "added")]
    assert scope(changes, None, history_of(), base_runs={RUN}).status == "skipped"


def test_two_runs_in_one_change_fail() -> None:
    other = Change("factory/runs/20261201-0901-other/spec.md", "added")
    result = scope([SPEC, other], spec_text(RUN, ["docs/"]), history_of([SPEC, other]))
    assert result.status == "fail"
    assert "more than one run" in result.summary


@pytest.mark.parametrize(
    ("spec", "summary"),
    [
        (None, "no spec.md"),
        ("no front matter", "cannot be read"),
        (spec_text("20261201-0900-another", ["docs/"]), "another run"),
    ],
)
def test_scope_fails_without_a_usable_spec(spec: str | None, summary: str) -> None:
    result = scope([INTENT, SPEC], spec, history_of([INTENT, SPEC]))
    assert result.status == "fail"
    assert summary in result.summary


def test_a_run_folder_with_a_bad_name_fails() -> None:
    change = Change("factory/runs/My Run/spec.md", "added")
    result = scope_gate([change], frozenset(), POLICY, lambda _: None, history_of)[0]
    assert result.status == "fail"
    assert "not a run id" in result.summary


def test_the_spec_may_not_be_edited_after_it_is_committed() -> None:
    work = [Change("docs/note.md", "added")]
    edited = Change(SPEC_PATH, "modified")
    result = scope(
        [INTENT, SPEC, *work],
        spec_text(RUN, ["docs/"]),
        history_of([INTENT, SPEC], work, [edited]),
    )
    assert result.status == "fail"
    assert "edited after it was first committed" in result.details[0]


def test_the_spec_must_be_committed_before_the_work() -> None:
    work = [Change("docs/note.md", "added")]
    together = scope(
        [INTENT, SPEC, *work], spec_text(RUN, ["docs/"]), history_of([INTENT, SPEC, *work])
    )
    late = scope([INTENT, SPEC, *work], spec_text(RUN, ["docs/"]), history_of(work, [INTENT, SPEC]))
    for result in (together, late):
        assert result.status == "fail"
        assert "before the spec was committed on its own" in result.details[0]


def test_unreadable_history_fails_the_scope_gate() -> None:
    result = scope(
        [INTENT, SPEC], spec_text(RUN, ["docs/"]), History((), "it contains a merge commit")
    )
    assert result.status == "fail"
    assert "merge commit" in result.details[0]


# --------------------------------------------------------------------------- risk


def risk(changes: list[Change], *, approved: bool = False, base_runs: set[str] | None = None):
    return risk_gate(changes, frozenset(base_runs or ()), POLICY, approved=approved)


def test_a_low_risk_change_passes_without_a_label() -> None:
    result = risk([INTENT, SPEC, Change("docs/note.md", "added")])
    assert result.status == "pass"
    assert result.data["level"] == "low"


@pytest.mark.parametrize(
    "path",
    [
        "apps/api/src/policypilot/domain/rating/engine.py",
        "data/seed/products.yaml",
        "apps/api/tests/unit/rating/golden.yaml",
        "apps/api/evals/scenarios/03-quotes.yaml",
        ".github/workflows/ci.yml",
        ".claude/settings.json",
        "factory/policy.yaml",
        "factory/gates/risk.py",
        "factory/STOP",
        "Factory/Runs/20261201-0900-add-note/spec.md",
    ],
)
def test_a_high_risk_path_needs_the_label(path: str) -> None:
    change = Change(path, "modified")
    refused = risk([change])
    assert refused.status == "fail"
    assert refused.data["level"] == "high"
    assert refused.data["paths"] == [path]
    allowed = risk([change], approved=True)
    assert allowed.status == "pass"
    assert allowed.data["level"] == "high"


def test_deleting_a_high_risk_file_is_high_risk_too() -> None:
    assert risk([Change("apps/api/tests/unit/rating/golden.yaml", "removed")]).status == "fail"


def test_a_symlink_or_a_submodule_needs_the_label_wherever_it_is() -> None:
    for change in (
        Change("docs/alias.md", "added", "symlink"),
        Change("README.md", "modified", "symlink"),
        Change("vendor/lib", "added", "submodule"),
        Change("vendor/lib", "modified", "submodule"),
    ):
        refused = risk([change])
        assert refused.status == "fail", change
        assert "needs a person" in refused.details[0]
        assert risk([change], approved=True).status == "pass"


def test_a_new_run_folder_holds_the_five_record_files_and_nothing_else() -> None:
    ordinary = [
        Change(f"factory/runs/{RUN}/{name}", "added")
        for name in ("intent.md", "spec.md", "verify.md", "decision.md", "run.json")
    ]
    assert risk(ordinary).status == "pass"
    for extra in ("helper.py", "conftest.py", "notes/more.md", "spec.md/x", "SPEC.md"):
        result = risk([*ordinary, Change(f"factory/runs/{RUN}/{extra}", "added")])
        assert result.status == "fail", extra
        assert "A run folder holds only" in result.details[0]


def test_run_records_are_append_only() -> None:
    old = "20261101-0900-earlier"
    for change in (
        Change(f"factory/runs/{old}/decision.md", "modified"),
        Change(f"factory/runs/{old}/run.json", "removed"),
        Change(f"factory/runs/{old}/extra.md", "added"),
        Change("factory/runs/README.md", "added"),
    ):
        result = risk([change], base_runs={old})
        assert result.status == "fail", change
        assert result.data["level"] == "high"
    assert risk([INTENT, SPEC], base_runs={old}).status == "pass"


# ------------------------------- review 13, finding 1: changes made and undone in the history


@pytest.mark.parametrize(
    ("changed", "detail"),
    [
        pytest.param(
            Change("factory/README.md", "modified"),
            "commit 000000000000 changed the high-risk path factory/README.md",
            id="a protected file changed and changed back",
        ),
        pytest.param(
            Change("notes/outside.md", "added"),
            "commit 000000000000 changed notes/outside.md, outside the spec's allowed paths",
            id="a file outside the spec added and removed",
        ),
        pytest.param(
            Change("docs/link", "added", "symlink"),
            "commit 000000000000 changed the high-risk path docs/link",
            id="a link added and removed",
        ),
    ],
)
def test_r13_1_a_change_undone_by_a_later_commit_still_counts(changed: Change, detail: str) -> None:
    """Review 13, finding 1: a builder emptied `factory/README.md` through a check's log
    option, committed it, reverted it and committed in-scope work. Scope judged only the
    change as a whole, so the run was accepted and the intermediate commit published.
    Every commit of the run is now judged too."""
    work = [Change("docs/note.md", "added")]
    undone = Change(changed.path, "removed" if changed.op == "added" else "modified", changed.kind)
    history = History(
        (
            Commit("1" * 40, (INTENT, SPEC)),
            Commit("0" * 40, (changed,)),
            Commit("2" * 40, (undone,)),
            Commit("3" * 40, tuple(work)),
        )
    )
    result = scope([INTENT, SPEC, *work], spec_text(RUN, ["docs/"]), history)
    assert result.status == "fail"
    assert any(item.startswith(detail) for item in result.details), result.details


def test_r13_1_an_allowed_file_changed_back_is_part_of_the_work() -> None:
    """The control: a file inside the allowed paths may change and change back, and the
    run's own record files change from commit to commit."""
    work = [Change("docs/note.md", "added")]
    draft = Change("docs/draft.md", "added")
    added = Change(f"factory/runs/{RUN}/run.json", "added")
    record = Change(f"factory/runs/{RUN}/run.json", "modified")
    history = history_of(
        [INTENT, SPEC, added], [draft], [Change("docs/draft.md", "removed")], work, [record]
    )
    result = scope([INTENT, SPEC, added, *work], spec_text(RUN, ["docs/"]), history)
    assert result.status == "pass", result.details


def test_r13_1_a_change_without_a_run_is_not_judged_by_its_history() -> None:
    """Ordinary pull requests: no run folder, no scope, and no history check."""
    history = history_of([Change("factory/README.md", "modified")], [Change("docs/x.md", "added")])
    assert scope([Change("docs/x.md", "added")], None, history).status == "skipped"
