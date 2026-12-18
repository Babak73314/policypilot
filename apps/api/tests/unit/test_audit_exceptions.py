"""The accepted advisories: the checker that reads the list, and what the list rests on."""

from __future__ import annotations

import importlib.util
import json
import os
import re
from datetime import date
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
EXCEPTIONS = REPO / "apps/api/pip-audit-ignore.txt"
LOCK = REPO / "apps/api/uv.lock"

_SPEC = importlib.util.spec_from_file_location(
    "audit_exceptions", REPO / "scripts/audit_exceptions.py"
)
assert _SPEC is not None
assert _SPEC.loader is not None
checker = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(checker)

TODAY = date(2026, 12, 16)
SMALL_LOCK = """
version = 1

[[package]]
name = "orjson"
version = "3.13.0"

[[package]]
name = "Typing_Extensions"
version = "4.12.2"
"""
ENTRY = "# The reason.\nPYSEC-2026-4404  orjson==3.13.0  2027-01-15\n"


def accepted(text: str, lock: str = SMALL_LOCK, today: date = TODAY) -> list[str]:
    return checker.accepted(text, lock, today)  # type: ignore[no-any-return]


# --------------------------------------------------------------------------- the checker


def test_the_committed_exceptions_are_accepted_for_the_locked_versions() -> None:
    """Fails when the lock moves to another version of a package with an exception:
    the exception was assessed for the old one."""
    ids = accepted(EXCEPTIONS.read_text(encoding="utf-8"), LOCK.read_text(encoding="utf-8"))
    assert ids == ["PYSEC-2026-4404", "PYSEC-2026-4406", "PYSEC-2026-4403", "PYSEC-2026-4405"]


def test_a_well_formed_entry_is_accepted() -> None:
    assert accepted(ENTRY) == ["PYSEC-2026-4404"]
    assert accepted("") == []
    assert accepted("# Only a comment.\n\n") == []
    other_ids = (
        "# A reason.\nGHSA-2c3f-4g5h-6j7m  typing-extensions==4.12.2  2026-12-16\n"
        "# Another.\nCVE-2026-111186  orjson==3.13.0  2027-03-18\n"
    )
    assert accepted(other_ids) == ["GHSA-2c3f-4g5h-6j7m", "CVE-2026-111186"]


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        # A date that is not one, past, or too far ahead.
        (ENTRY.replace("2027-01-15", "2027-99-99"), "no review date that is a real date"),
        (ENTRY.replace("2027-01-15", "2027-02-30"), "no review date that is a real date"),
        (ENTRY.replace("2027-01-15", "soon"), "no review date that is a real date"),
        (ENTRY.replace("2027-01-15", "2026-12-15"), "was due for review on 2026-12-15"),
        (ENTRY.replace("2027-01-15", "2027-03-19"), "more than 92 days ahead"),
        (ENTRY.replace("2027-01-15", "2099-01-01"), "more than 92 days ahead"),
        # No reason, or a reason that is not directly above the entry.
        ("PYSEC-2026-4404  orjson==3.13.0  2027-01-15\n", "has no reason"),
        ("#\nPYSEC-2026-4404  orjson==3.13.0  2027-01-15\n", "has no reason"),
        ("# Why.\n\nPYSEC-2026-4404  orjson==3.13.0  2027-01-15\n", "has no reason"),
        (ENTRY + "PYSEC-2026-4406  orjson==3.13.0  2027-01-15\n", "PYSEC-2026-4406 has no reason"),
        # The version the exception was assessed for is not the locked one.
        (ENTRY.replace("3.13.0", "3.12.9"), "assess that version again"),
        (ENTRY.replace("orjson==3.13.0", "ujson==5.0.0"), "no longer a locked dependency"),
        (ENTRY.replace("orjson==3.13.0", "orjson"), "does not name '<package>==<version>'"),
        (ENTRY.replace("orjson==3.13.0", "orjson>=3"), "does not name '<package>==<version>'"),
        # Something that is not an entry.
        (ENTRY.replace("PYSEC-2026-4404", "--strict"), "not an advisory ID"),
        (ENTRY.replace("PYSEC-2026-4404", "PYSEC-2026-4404;id"), "not an advisory ID"),
        ("# Why.\nPYSEC-2026-4404  2027-01-15\n", "expected '<ID>"),
        (ENTRY + "# Again.\nPYSEC-2026-4404  orjson==3.13.0  2027-01-15\n", "listed twice"),
    ],
)
def test_an_entry_that_does_not_hold_is_refused(text: str, problem: str) -> None:
    with pytest.raises(checker.ExceptionsError, match=re.escape(problem)):
        accepted(text)


def test_every_problem_is_reported_and_nothing_is_accepted() -> None:
    text = (
        "PYSEC-2026-4404  orjson==3.13.0  2027-01-15\n"
        "# Why.\nPYSEC-2026-4406  orjson==9.9.9  2020-01-01\n"
    )
    with pytest.raises(checker.ExceptionsError) as caught:
        accepted(text)
    message = str(caught.value)
    assert "line 1: PYSEC-2026-4404 has no reason" in message
    assert "line 3: PYSEC-2026-4406 was accepted for orjson==9.9.9" in message
    assert "line 3: the exception for PYSEC-2026-4406 was due for review" in message


def test_a_lock_that_cannot_be_read_accepts_nothing() -> None:
    for lock in ("not toml [", "", "version = 1\n"):
        with pytest.raises(checker.ExceptionsError):
            accepted(ENTRY, lock)


# --------------------------------------------------------------------------- the audit's findings


def finding(
    vuln: str = "PYSEC-2026-4404", name: str = "orjson", version: str = "3.13.0"
) -> dict[str, object]:
    return {
        "name": name,
        "version": version,
        "vulns": [{"id": vuln, "aliases": ["CVE-2026-111186"], "fix_versions": []}],
    }


def audit(*dependencies: dict[str, object]) -> dict[str, object]:
    clean = {"name": "typing-extensions", "version": "4.12.2", "vulns": []}
    return {"dependencies": [clean, *dependencies], "fixes": []}


def judged(text: str, report: object) -> tuple[list[str], list[str]]:
    return checker.judge(checker.waivers(text, SMALL_LOCK, TODAY), report)  # type: ignore[no-any-return]


def test_a_finding_is_accepted_by_an_entry_for_its_package_and_version() -> None:
    accepted, problems = judged(ENTRY, audit(finding()))
    assert (accepted, problems) == (["orjson==3.13.0 PYSEC-2026-4404"], [])
    by_alias = ENTRY.replace("PYSEC-2026-4404", "CVE-2026-111186")
    assert judged(by_alias, audit(finding()))[1] == []
    assert judged("", audit()) == ([], [])


@pytest.mark.parametrize(
    ("text", "report", "problem"),
    [
        # Found and not accepted.
        ("", audit(finding()), "found by the audit and not accepted"),
        # The review's case: the advisory's entry pinned to another locked package.
        (
            ENTRY.replace("orjson==3.13.0", "typing-extensions==4.12.2"),
            audit(finding()),
            "found by the audit and not accepted",
        ),
        (
            ENTRY.replace("orjson==3.13.0", "typing-extensions==4.12.2"),
            audit(finding()),
            "did not find it for that package and version; remove the entry",
        ),
        # Accepted, and no longer found: the entry goes.
        (ENTRY, audit(), "did not find it for that package and version; remove the entry"),
        (ENTRY, audit(finding("PYSEC-2026-9999")), "found by the audit and not accepted"),
        # What the audit did not check, or an output that is not an audit.
        (
            ENTRY,
            audit(finding(), {"name": "x", "version": "1", "skip_reason": "not on PyPI"}),
            "skipped",
        ),
        (ENTRY, {"dependencies": []}, "lists no dependencies"),
        (ENTRY, [], "lists no dependencies"),
        (ENTRY, audit({"name": "orjson", "version": "3.13.0", "vulns": "x"}), "cannot be read"),
    ],
)
def test_an_audit_that_does_not_match_the_entries_fails(
    text: str, report: object, problem: str
) -> None:
    _, problems = judged(text, report)
    assert any(problem in item for item in problems), problems


def test_the_committed_exceptions_accept_exactly_what_the_last_audit_found() -> None:
    """The four orjson findings pip-audit reported on 16 December 2026, as JSON."""
    report = audit(
        *[
            finding(vuln, "orjson", "3.13.0")
            for vuln in ("PYSEC-2026-4404", "PYSEC-2026-4405", "PYSEC-2026-4403", "PYSEC-2026-4406")
        ]
    )
    entries = checker.waivers(
        EXCEPTIONS.read_text(encoding="utf-8"), LOCK.read_text(encoding="utf-8"), TODAY
    )
    accepted, problems = checker.judge(entries, report)
    assert problems == []
    assert len(accepted) == 4


def test_the_program_fails_when_a_file_is_missing_or_unreadable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lock = tmp_path / "uv.lock"
    lock.write_text(SMALL_LOCK)
    listed = tmp_path / "exceptions.txt"
    listed.write_text(ENTRY)
    report = tmp_path / "audit.json"
    report.write_text(json.dumps(audit(finding())))
    assert checker.main([str(listed), str(lock), "--audit", str(report)]) == 0
    assert "accepted: orjson==3.13.0 PYSEC-2026-4404" in capsys.readouterr().out
    for args in (
        [str(tmp_path / "absent.txt"), str(lock), "--audit", str(report)],
        [str(listed), str(lock), "--audit", str(tmp_path / "absent.json")],
        [str(listed), str(lock)],
        [str(listed)],
    ):
        assert checker.main(args) == 1, args
    report.write_text("{not json")
    assert checker.main([str(listed), str(lock), "--audit", str(report)]) == 1
    listed.write_text(ENTRY.replace("2027-01-15", "2027-99-99"))
    report.write_text(json.dumps(audit(finding())))
    assert checker.main([str(listed), str(lock), "--audit", str(report)]) == 1


# --------------------------------------------------------------------------- what the list rests on


def text_of(*patterns: str) -> dict[str, str]:
    files = [path for pattern in patterns for path in REPO.glob(pattern) if path.is_file()]
    assert files, patterns
    return {
        path.relative_to(REPO).as_posix(): path.read_text(encoding="utf-8", errors="replace")
        for path in files
    }


def test_the_project_does_not_use_what_calls_orjson() -> None:
    """The orjson exceptions hold only while none of this is used. If this test fails,
    read apps/api/pip-audit-ignore.txt before changing it. It searches the source for
    names: an early warning, not proof that nothing calls orjson at run time."""
    used = re.compile(r"\borjson\b|ORJSONResponse|PostgresStore|\blanggraph_sdk\b|\blangsmith\b")
    for name, text in text_of("apps/api/src/**/*.py", "apps/api/evals/**/*.py").items():
        assert not used.search(text), name


def test_the_projects_code_leaves_tracing_off_at_run_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """With nothing in the environment, building the assistant's graph leaves LangSmith
    tracing off and sets no fallback in code. The control shows that the environment
    switch is the one this reads. This holds the default runtime only; it does not show
    that nothing calls orjson."""
    from langgraph.checkpoint.memory import InMemorySaver
    from langsmith import utils
    from langsmith._internal import _context

    for name in [name for name in os.environ if name.startswith(("LANGSMITH_", "LANGCHAIN_"))]:
        monkeypatch.delenv(name)
    utils.get_env_var.cache_clear()  # langsmith reads the environment once and caches it
    from policypilot.agents.graph import build_graph

    build_graph(InMemorySaver())
    assert utils.tracing_is_enabled() is False
    assert _context._GLOBAL_TRACING_ENABLED is None
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    utils.get_env_var.cache_clear()
    assert utils.tracing_is_enabled() is True
    monkeypatch.delenv("LANGSMITH_TRACING")
    utils.get_env_var.cache_clear()


def test_nothing_in_the_repository_turns_langsmith_tracing_on() -> None:
    """Tracing is switched on from the environment. No file that configures a run of
    this project may set it; a deployment that does is outside what was assessed."""
    switch = re.compile(r"LANGSMITH_|LANGCHAIN_TRACING|LANGCHAIN_API_KEY|LANGCHAIN_ENDPOINT")
    configured = text_of(
        ".env.example",
        "docker-compose*.yml",
        ".github/workflows/*.yml",
        "apps/api/Dockerfile",
        "apps/api/src/**/*.py",
        "apps/api/evals/**/*.py",
        "scripts/*.py",
    )
    for name, text in configured.items():
        assert not switch.search(text), name
