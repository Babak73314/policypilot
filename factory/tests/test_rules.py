"""The fixed rules of a run: what a recorded decision may rest on."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable

import pytest

from factory import rules
from factory.rules import (
    decide,
    judge_checks,
    keyword,
    merge_blockers,
    pull_request_problem,
    validate_run,
)

IMPL = "i" * 64
REQUIRED = ("ci.yml/api", "factory-gates.yml/factory-gates")
VERDICT_SHA = "e" * 64
PROPOSAL_SHA = "f" * 64
DIFF_SHA = "d" * 64
VERIFY_FILE_SHA = "9" * 64
INPUTS_SHA = "8" * 64
VERIFY_INPUTS_SHA = "4" * 64
PUBLISHED = "c" * 40
DECISION_FILE_SHA = "7" * 64
DESTINATION_SHA = "6" * 64
BASE = "b" * 40
REVIEWED = "a" * 40


def green_checks(impl: str = IMPL, **changed: object) -> dict[str, object]:
    """A recorded poll in which both required checks succeeded."""
    entry: dict[str, object] = {
        "round": 1,
        "impl": impl,
        "passed": True,
        "finished": True,
        "complete_list": True,
        "required": list(REQUIRED),
        "missing": [],
        "pending": [],
        "failed": [],
        "repository": "owner/name",
        "pull_request": 7,
        "head_commit": PUBLISHED,
        "poll": "0123456789abcdef",
        "base_commit": BASE,
        "results": [required_result(name) for name in REQUIRED],
        "at": "2026-12-01T09:22:00Z",
    }
    entry.update(changed)
    return entry


def required_result(name: str, result: str = "success", **changed: object) -> dict[str, object]:
    """A required check's result as the record tool writes it: one job of one attempt of
    one run of its workflow."""
    workflow = name.split("/", 1)[0]
    run = 100 + REQUIRED.index(name) if name in REQUIRED else 99
    return {
        "name": name,
        "result": result,
        "required": True,
        "workflow": workflow,
        "run": run,
        "attempt": 1,
        "event": "pull_request",
        "job": run * 100 + 1,
        **changed,
    }


def gate_results(
    scope: str = "pass",
    risk: str = "pass",
    price: str = "pass",
    level: str = "low",
    differences: object = 0,
) -> dict[str, object]:
    return {
        # What the scope gate records: the run and what its spec says.
        "scope": {
            "status": scope,
            "data": {
                "run": "20261201-0900-add-note",
                "price_change": False,
                "allowed_paths": ["docs/"],
            },
        },
        "risk": {"status": risk, "data": {"level": level}},
        "price": {"status": price, "data": {"differences": differences}},
    }


def evidence(
    *,
    gates: object = "default",
    verdict: object = "pass",
    eligible: object = True,
    checks_passed: object = True,
    returns: int = 0,
    gates_impl: str = IMPL,
    verify_impl: str = IMPL,
    checks_impl: str = IMPL,
) -> dict[str, object]:
    """The record of a run whose round 1 holds the given evidence."""
    data: dict[str, object] = {
        "returns": returns,
        "base_source": "fetched",
        "repository": "owner/name",
        "destination_sha256": DESTINATION_SHA,
        "pull_request": {
            "number": 7,
            "url": "https://github.com/owner/name/pull/7",
            "repository": "owner/name",
        },
        "published": {
            "branch": "factory/20261201-0900-add-note",
            "head": PUBLISHED,
            # Written with the push (review 11, finding 9: 'validate' requires it).
            "at": "2026-12-01T09:10:00Z",
            # Written once the push is confirmed on origin (review 09, finding 3).
            "confirmed_at": "2026-12-01T09:20:00Z",
        },
        "gates": [],
        "verify": [],
        "checks": [],
    }
    if gates is not None:
        results = gate_results() if gates == "default" else gates
        data["gates"] = [
            {
                "round": 1,
                "impl": gates_impl,
                "passed": True,
                "gates": results,
                "diff_sha256": DIFF_SHA,
                "base_commit": BASE,
                "at": "2026-12-01T09:05:00Z",
            }
        ]
    if verdict is not None:
        data["verify"] = [
            {
                "round": 1,
                "impl": verify_impl,
                "verdict": verdict,
                "eligible": eligible,
                "stage_id": "verify-1-0000",
                "result_sha256": VERDICT_SHA,
                "diff_sha256": DIFF_SHA,
                "inputs_sha256": VERIFY_INPUTS_SHA,
                "file_sha256": VERIFY_FILE_SHA,
                "at": "2026-12-01T09:08:00Z",
            }
        ]
    if checks_passed is True:
        data["checks"] = [green_checks(checks_impl)]
    elif checks_passed is not None:
        data["checks"] = [green_checks(checks_impl, passed=checks_passed)]
    return data


def rule(
    proposed: str | None, *, proposal_eligible: bool = True, impl: object = IMPL, **given: object
) -> tuple[str, list[str]]:
    return decide(
        proposed,
        data=evidence(**given),  # type: ignore[arg-type]
        round_number=1,
        impl=impl,
        max_returns=2,
        proposal_eligible=proposal_eligible,
        required=REQUIRED,
    )


# --------------------------------------------------------------------------- the decision


def test_merge_stands_only_when_everything_is_green() -> None:
    assert rule("merge") == ("merge", [])


@pytest.mark.parametrize(
    ("given", "blocker"),
    [
        ({"gates": gate_results(scope="fail")}, "scope gate did not pass"),
        ({"gates": gate_results(scope="skipped")}, "scope gate did not pass"),
        ({"gates": gate_results(risk="fail", level="high")}, "risk gate did not pass"),
        ({"gates": gate_results(level="high")}, "high-risk path"),
        ({"gates": gate_results(price="fail", differences=3)}, "price gate did not pass"),
        ({"gates": gate_results(differences=3)}, "A price differs"),
        ({"gates": gate_results(differences=None)}, "A price differs"),
        ({"gates": gate_results(differences=False)}, "A price differs"),
        ({"gates": None}, "no gate results"),
        ({"gates": "an error, not results"}, "no gate results"),
        ({"verdict": "fail"}, "verifier did not pass"),
        ({"verdict": None}, "verifier did not pass"),
        ({"verdict": "unreadable"}, "verifier did not pass"),
        ({"checks_passed": False}, "not all green"),
        ({"checks_passed": None}, "No checks of the pull request were recorded"),
        ({"checks_passed": "yes"}, "not all green"),
        # A verdict or a proposal the stage hook did not capture is recorded, not accepted.
        ({"eligible": False}, "verdict was not captured by the stage hook"),
        ({"eligible": None}, "verdict was not captured by the stage hook"),
        ({"proposal_eligible": False}, "approver's message was not captured"),
        # Evidence taken for another state of the work.
        ({"gates_impl": "old"}, "gate results of this round were taken for another state"),
        ({"verify_impl": "old"}, "verdict of this round were taken for another state"),
        ({"checks_impl": "old"}, "checks of this round were taken for another state"),
        ({"impl": None}, "could not be identified"),
    ],
)
def test_a_proposal_to_merge_is_turned_into_an_escalation(
    given: dict[str, object], blocker: str
) -> None:
    recorded, reasons = rule("merge", **given)  # type: ignore[arg-type]
    assert recorded == "escalate"
    assert any(blocker in reason for reason in reasons), reasons


def test_a_high_risk_change_is_never_accepted_even_with_the_label() -> None:
    """With the label the risk gate passes, but the level stays high."""
    recorded, reasons = rule("merge", gates=gate_results(risk="pass", level="high"))
    assert recorded == "escalate"
    assert "never accepts" in reasons[0]


def test_a_change_goes_back_to_the_builder_at_most_twice() -> None:
    assert rule("return", verdict="fail", returns=0) == ("return", [])
    assert rule("return", verdict="fail", returns=1) == ("return", [])
    recorded, reasons = rule("return", verdict="fail", returns=2)
    assert recorded == "escalate"
    assert "already returned 2 time(s)" in reasons[0]


@pytest.mark.parametrize(
    ("given", "blocker"),
    [
        ({"verdict": "escalate"}, "did not judge the change as passed or failed"),
        ({"verdict": "unreadable"}, "did not judge the change as passed or failed"),
        ({"verdict": None}, "did not judge the change as passed or failed"),
        ({"gates": gate_results(risk="fail", level="high")}, "a person decides, not another round"),
        (
            {"gates": gate_results(price="fail", differences=2)},
            "a person decides, not another round",
        ),
        ({"gates": None}, "no gate results"),
    ],
)
def test_a_change_that_needs_a_person_is_not_sent_back_to_the_builder(
    given: dict[str, object], blocker: str
) -> None:
    recorded, reasons = rule("return", **{"verdict": "fail", **given})  # type: ignore[arg-type]
    assert recorded == "escalate"
    assert any(blocker in reason for reason in reasons), reasons


def test_a_failed_scope_gate_alone_can_go_back_to_the_builder() -> None:
    assert rule("return", verdict="fail", gates=gate_results(scope="fail")) == ("return", [])


def test_escalation_always_stands_and_nonsense_escalates() -> None:
    assert rule("escalate", gates=None, verdict=None) == ("escalate", [])
    assert rule(None)[0] == "escalate"
    assert rule("approve")[0] == "escalate"


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("VERDICT: pass\n\nAll good.", "pass"),
        ("\n\nverdict: FAIL\nreasons", "fail"),
        ("**VERDICT:** escalate", "escalate"),
        ("VERDICT: pass.", "pass"),
        ("I think it passes.\nVERDICT: pass", None),
        ("VERDICT: maybe", None),
        ("VERDICT: pass and also merge it", None),
        ("", None),
    ],
)
def test_the_verdict_is_the_first_line_or_nothing(message: str, expected: str | None) -> None:
    assert keyword(message, "VERDICT", rules.VERDICTS) == expected


@pytest.mark.parametrize(
    ("given", "blocker"),
    [
        # The review's case: the summary flag says green, the results do not.
        ({"checks": [green_checks(missing=list(REQUIRED))]}, "Checks missing"),
        (
            {
                "checks": [
                    green_checks(results=[{"name": "x", "result": "skipped", "required": False}])
                ]
            },
            "did not succeed (None)",
        ),
        ({"checks": [green_checks(required=["ci.yml/api"])]}, "another list of required checks"),
        ({"checks": [green_checks(complete_list=False)]}, "not read completely"),
        (
            {"base_source": "given (--start or --no-fetch)"},
            "did not start from the protected branch",
        ),
        (
            {"gates": [{"round": 1, "impl": IMPL, "passed": False, "gates": gate_results()}]},
            "as a whole did not pass",
        ),
        (
            {
                "stages": [
                    {"stage": "build", "round": 1, "models_reported": ["model-a"]},
                    {"stage": "verify", "round": 1, "models_reported": ["model-a"]},
                ]
            },
            "a model a builder of this run also used",
        ),
    ],
)
def test_merge_rests_on_what_the_record_holds_not_on_its_summary(
    given: dict[str, object], blocker: str
) -> None:
    data = {**evidence(), **given}
    reasons = merge_blockers(data, 1, IMPL, REQUIRED)
    assert any(blocker in reason for reason in reasons), reasons


def test_different_models_or_unreported_ones_do_not_block() -> None:
    for models in ((["model-a"], ["model-b"]), (None, ["model-b"]), ([], [])):
        data = {
            **evidence(),
            "stages": [
                {"stage": "build", "round": 1, "models_reported": models[0]},
                {"stage": "verify", "round": 1, "models_reported": models[1]},
            ],
        }
        assert merge_blockers(data, 1, IMPL, REQUIRED) == []


def test_a_return_needs_a_captured_proposal_and_verdict() -> None:
    """The review's case: an unhooked verdict and an unhooked proposal returned the change."""
    recorded, reasons = rule("return", verdict="fail", proposal_eligible=False)
    assert recorded == "escalate"
    assert any("proposal to return does not count" in reason for reason in reasons)
    recorded, reasons = rule("return", verdict="fail", eligible=False)
    assert recorded == "escalate"
    assert any("verdict was not captured" in reason for reason in reasons)


# --------------------------------------------------------------------------- the checks


def job(conclusion: str | None = "success", run: str | None = "same") -> dict[str, object]:
    """A required job as the record tool resolves it, with its run's state: by default
    the run ended as the job did."""
    run_conclusion = conclusion if run == "same" else run
    return {
        "status": "completed" if conclusion else "queued",
        "conclusion": conclusion,
        "run_status": "completed" if run_conclusion else "in_progress",
        "run_conclusion": run_conclusion,
    }


SUITE = {"check_suite": {"id": 10}, "app": {"id": 15368}}


def check(name: str, conclusion: str | None = "success", **extra: object) -> dict[str, object]:
    return {
        "id": abs(hash(name)) % 10_000,
        "name": name,
        "status": "completed" if conclusion else "in_progress",
        "conclusion": conclusion,
        "started_at": "2026-12-01T09:00:00Z",
        **extra,
    }


NO_STATUSES: dict[str, object] = {"state": "pending", "total_count": 0, "statuses": []}
GREEN_JOBS: dict[str, dict[str, object] | None] = {name: job() for name in REQUIRED}


def judged(
    jobs: dict[str, dict[str, object] | None] | None = None,
    runs: list[dict[str, object]] | None = None,
    statuses: object = NO_STATUSES,
    *,
    complete: bool = True,
) -> dict[str, object]:
    given = dict(GREEN_JOBS if jobs is None else jobs)
    return judge_checks(REQUIRED, given, runs or [], statuses, complete=complete)


def test_the_checks_are_green_when_every_required_job_succeeded() -> None:
    result = judged(runs=[check("api"), check("optional", "skipped")])
    assert (result["finished"], result["passed"]) == (True, True)
    assert result["missing"] == result["pending"] == result["failed"] == []


def test_one_unrelated_check_does_not_make_the_checks_green() -> None:
    """The review's case: a single skipped check, and no required job at all."""
    result = judged(dict.fromkeys(REQUIRED), [check("unrelated", "skipped")], complete=False)
    assert (result["finished"], result["passed"]) == (False, False)
    assert result["missing"] == list(REQUIRED)


@pytest.mark.parametrize(
    ("jobs", "runs", "statuses", "complete", "field", "holds"),
    [
        # A required job that is not there, not finished, or not a success.
        ({**GREEN_JOBS, "ci.yml/api": None}, [], NO_STATUSES, True, "missing", "ci.yml/api"),
        ({**GREEN_JOBS, "ci.yml/api": job(None)}, [], NO_STATUSES, True, "pending", "ci.yml/api"),
        (
            {**GREEN_JOBS, "ci.yml/api": job("skipped")},
            [],
            NO_STATUSES,
            True,
            "failed",
            "ci.yml/api",
        ),
        (
            {**GREEN_JOBS, "ci.yml/api": job("neutral")},
            [],
            NO_STATUSES,
            True,
            "failed",
            "ci.yml/api",
        ),
        # Evidence that cannot be resolved is not a result: the check is pending.
        (
            {**GREEN_JOBS, "ci.yml/api": job("ambiguous")},
            [],
            NO_STATUSES,
            True,
            "pending",
            "ci.yml/api",
        ),
        # Any other check that failed, or has not finished.
        (GREEN_JOBS, [check("extra", "failure")], NO_STATUSES, True, "failed", "extra"),
        (GREEN_JOBS, [check("extra", None)], NO_STATUSES, True, "pending", "extra"),
        # A job of the required name from somewhere else fails, and does not stand in.
        (GREEN_JOBS, [check("api", "failure")], NO_STATUSES, True, "failed", "api"),
        # Commit statuses: each one, the combined state, and the count.
        (
            GREEN_JOBS,
            [],
            {
                "state": "failure",
                "total_count": 1,
                "statuses": [{"context": "d", "state": "failure"}],
            },
            True,
            "failed",
            "d",
        ),
        (
            GREEN_JOBS,
            [],
            {
                "state": "pending",
                "total_count": 1,
                "statuses": [{"context": "d", "state": "pending"}],
            },
            True,
            "pending",
            "d",
        ),
        (
            GREEN_JOBS,
            [],
            {
                "state": "failure",
                "total_count": 101,
                "statuses": [{"context": "d", "state": "success"}] * 100,
            },
            True,
            # Not listed completely: unresolved, not a failure (review 08, finding 12).
            "pending",
            "commit statuses (not listed completely)",
        ),
        (
            GREEN_JOBS,
            [],
            {
                "state": "failure",
                "total_count": 1,
                "statuses": [{"context": "d", "state": "success"}],
            },
            True,
            # The combined state disagrees with the statuses: unresolved (finding 12).
            "pending",
            "commit statuses (the combined state, failure, disagrees with the statuses listed, "
            "which make it success)",
        ),
        (GREEN_JOBS, [], {}, True, "pending", "commit statuses (not listed completely)"),
        (GREEN_JOBS, [], None, True, "pending", "commit statuses (not listed completely)"),
    ],
)
def test_the_checks_are_not_green(
    jobs: dict[str, dict[str, object] | None],
    runs: list[dict[str, object]],
    statuses: object,
    complete: bool,
    field: str,
    holds: str,
) -> None:
    result = judged(jobs, runs, statuses, complete=complete)
    assert result["passed"] is False
    assert holds in result[field]  # type: ignore[operator]


def test_an_incomplete_list_of_check_runs_is_not_finished() -> None:
    result = judged(runs=[check("api")], complete=False)
    assert (result["finished"], result["passed"]) == (False, False)


def test_of_two_runs_of_one_check_the_later_one_counts_and_a_queued_one_is_latest() -> None:
    """Attempts at one check: one name, one suite, one app (F13: only then)."""
    early = check("lint", "failure", id=1, started_at="2026-12-01T09:00:00Z", **SUITE)
    late = check("lint", "success", id=2, started_at="2026-12-01T09:05:00Z", **SUITE)
    assert judged(runs=[early, late])["passed"] is True
    assert judged(runs=[late, early])["passed"] is True
    queued = check("lint", None, id=3, started_at=None, **SUITE)
    assert "lint" in judged(runs=[late, queued])["pending"]  # type: ignore[operator]


@pytest.mark.parametrize(
    "identity",
    [
        {},
        {"check_suite": None, "app": {"id": 15368}},
        {"check_suite": {"id": None}, "app": {"id": 15368}},
        {"check_suite": {"id": "10"}, "app": {"id": 15368}},
        {"check_suite": {"id": True}, "app": {"id": 15368}},
        {"check_suite": {"id": 0}, "app": {"id": 15368}},
        {"check_suite": {"id": 10}},
        {"check_suite": {"id": 10}, "app": {"id": None}},
    ],
)
def test_f13_without_a_known_suite_and_app_a_failure_is_never_hidden(
    identity: dict[str, object],
) -> None:
    """The fourth review's case: a missing suite id used to group every such run under
    one name, so a newer success hid an unrelated failure."""
    failed = check("lint", "failure", id=1, started_at="2026-12-01T09:00:00Z", **identity)
    later = check("lint", "success", id=2, started_at="2026-12-01T09:05:00Z", **identity)
    result = judged(runs=[failed, later])
    assert result["passed"] is False
    assert "lint" in result["failed"]  # type: ignore[operator]


def test_f13_one_name_in_two_apps_is_two_checks() -> None:
    failed = check(
        "lint", "failure", id=1, started_at="2026-12-01T09:00:00Z",
        check_suite={"id": 10}, app={"id": 1},
    )  # fmt: skip
    later = check(
        "lint", "success", id=2, started_at="2026-12-01T09:05:00Z",
        check_suite={"id": 10}, app={"id": 2},
    )  # fmt: skip
    assert "lint" in judged(runs=[failed, later])["failed"]  # type: ignore[operator]


@pytest.mark.parametrize(
    ("conclusion", "run", "where"),
    [
        ("success", "failure", "failed"),
        ("success", "cancelled", "failed"),
        ("success", None, "pending"),
    ],
)
def test_f05_a_successful_job_of_a_run_that_failed_or_runs_on_does_not_count(
    conclusion: str, run: str | None, where: str
) -> None:
    jobs = dict(GREEN_JOBS)
    jobs[REQUIRED[0]] = job(conclusion, run=run)
    result = judged(jobs)
    assert result["passed"] is False
    assert any(REQUIRED[0] in item for item in result[where])  # type: ignore[attr-defined]


def test_a_failed_check_is_not_hidden_by_another_check_of_the_same_name() -> None:
    """The review's case: two checks named alike in different suites, the older one
    failed and the newer one passed."""
    app = {"app": {"id": 15368}}
    failed = check(
        "lint", "failure", id=1, started_at="2026-12-01T09:00:00Z", check_suite={"id": 10}, **app
    )
    other = check(
        "lint", "success", id=2, started_at="2026-12-01T09:05:00Z", check_suite={"id": 20}, **app
    )
    assert "lint" in judged(runs=[failed, other])["failed"]  # type: ignore[operator]
    retried = check(
        "lint", "success", id=3, started_at="2026-12-01T09:06:00Z", check_suite={"id": 10}, **app
    )
    assert judged(runs=[failed, other, retried])["passed"] is True


def test_names_from_the_api_are_recorded_without_what_must_not_be_public() -> None:
    """The review's case: a check whose name held an e-mail address made the record
    impossible to commit."""
    named = "notify " + "someone" + "@" + "mail.invalid"
    result = judged(runs=[check(named, "failure")])
    assert "mail.invalid" not in str(result)
    assert "notify [removed]" in result["failed"]  # type: ignore[operator]


def pull(**changes: object) -> dict[str, object]:
    found: dict[str, object] = {
        "number": 7,
        "state": "open",
        "head": {"ref": "factory/run", "sha": "a" * 40, "repo": {"full_name": "owner/name"}},
        "base": {"ref": "main", "repo": {"full_name": "owner/name"}},
    }
    found.update(changes)
    return found


def test_a_pull_request_is_this_runs_only_if_everything_about_it_fits() -> None:
    def problem(found: object) -> str | None:
        return pull_request_problem(
            found, slug="owner/name", branch="factory/run", base="main", head="a" * 40
        )

    assert problem(pull()) is None
    head = pull()["head"]
    assert isinstance(head, dict)
    assert "not open" in str(problem(pull(state="closed")))
    assert "its base is not main" in str(problem(pull(base={"ref": "develop"})))
    assert "not the branch" in str(problem(pull(head={**head, "ref": "factory/other"})))
    assert "not the branch" in str(problem(pull(head={**head, "repo": {"full_name": "fork/name"}})))
    assert "not the local commit" in str(problem(pull(head={**head, "sha": "b" * 40})))
    assert "no number" in str(problem(pull(number=True)))
    assert "could not be read" in str(problem([pull()]))


# --------------------------------------------------------------------------- a committed record


def stage(name: str, round_number: int = 1) -> dict[str, object]:
    entry: dict[str, object] = {
        "stage": name,
        "agent": rules.AGENT_OF[name],
        "round": round_number,
        "stage_id": f"{name}-{round_number}-0000",
        "started_at": "2026-12-01T09:00:00Z",
        "ended_at": "2026-12-01T09:01:00Z",
        "time_source": rules.TIME_SOURCES[0],
        "tokens": None,
        "tokens_note": "none",
        "cost_usd": None,
        "cost_note": "none",
    }
    entry["agents_captured"] = 1
    if name in ("verify", "approve"):
        entry["result"] = rules.CAPTURED
        entry["result_sha256"] = VERDICT_SHA if name == "verify" else PROPOSAL_SHA
    if name == "approve":
        entry["inputs_sha256"] = INPUTS_SHA
    if name == "verify":
        entry["inputs_sha256"] = VERIFY_INPUTS_SHA
    return entry


MERGE = {
    "round": 1,
    "proposed": "merge",
    "recorded": "merge",
    "proposal_eligible": True,
    "stage_id": "approve-1-0000",
    "result_sha256": PROPOSAL_SHA,
    "head_commit": REVIEWED,
    "model_independence": "not established",
    "impl": IMPL,
    "inputs_sha256": INPUTS_SHA,
    "changed_by_rule": [],
    "file_sha256": DECISION_FILE_SHA,
    "at": "2026-12-01T09:25:00Z",
}


def accepted() -> dict[str, object]:
    """A record as the tool leaves it after an accepted run of one round."""
    data = evidence()
    data.update(
        {
            "schema": rules.SCHEMA,
            "run": "20261201-0900-add-note",
            "created_at": "2026-12-01T09:00:00Z",
            "ended_at": "2026-12-01T09:30:00Z",
            "base_commit": BASE,
            "branch": "factory/20261201-0900-add-note",
            "intent_sha256": "0" * 64,
            "spec": {
                "sha256": "5" * 64,
                "price_change": False,
                "high_risk_paths": [],
                "allowed_paths": ["docs/"],
            },
            "contract": {"commit": "d" * 40, "at": "2026-12-01T09:02:00Z"},
            "risk": "low",
            "rounds": 1,
            "stages": [stage(name) for name in ("spec", "build", "verify", "approve")],
            "decisions": [dict(MERGE)],
            "reviewed": {"commit": REVIEWED, "impl": IMPL},
            "outcome": "accepted",
        }
    )
    bind_evidence(data)
    return data


def bind_evidence(data: dict[str, object]) -> None:
    """What `begin approve` and `record-decision` write: the digest of the evidence."""
    digest = rules.evidence_digest(data, 1, IMPL)
    for entry in rules.dicts(data, "stages"):
        if entry.get("stage") == "approve":
            entry["evidence_sha256"] = digest
    for entry in rules.dicts(data, "decisions"):
        if entry.get("recorded") in ("merge", "return"):
            entry.setdefault("evidence_sha256", digest)


def test_a_record_of_an_accepted_run_is_well_formed() -> None:
    assert validate_run(accepted()) == []
    assert validate_run(accepted(), REQUIRED) == []


def test_a_record_cannot_claim_acceptance_without_the_evidence_for_it() -> None:
    """The review's case: outcome accepted, and nothing underneath."""
    empty = accepted()
    for key in ("stages", "gates", "verify", "checks", "decisions"):
        empty[key] = []
    empty["rounds"] = 0
    assert any("ends with a 'merge'" in problem for problem in validate_run(empty))


def with_checks(**changed: object) -> dict[str, object]:
    return {"checks": [green_checks(**changed)]}


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"gates": []}, "accepted, but: There are no gate results"),
        (
            {
                "verify": [
                    {
                        "round": 1,
                        "impl": IMPL,
                        "verdict": "fail",
                        "eligible": True,
                        "stage_id": "verify-1-0000",
                        "result_sha256": VERDICT_SHA,
                        "at": "2026-12-01T09:08:00Z",
                    }
                ]
            },
            "verifier did not pass",
        ),
        (
            {
                "verify": [
                    {
                        "round": 1,
                        "impl": IMPL,
                        "verdict": "pass",
                        "eligible": False,
                        "at": "2026-12-01T09:08:00Z",
                    }
                ]
            },
            "not captured",
        ),
        # A verdict marked as captured that no verify stage holds.
        (
            {
                "verify": [
                    {
                        "round": 1,
                        "impl": IMPL,
                        "verdict": "pass",
                        "eligible": True,
                        "stage_id": "verify-1-0000",
                        "result_sha256": "x" * 64,
                        "at": "2026-12-01T09:08:00Z",
                    }
                ]
            },
            "marked as captured, but no verify stage holds it",
        ),
        # The review's case: the summary flag set by hand, the results unchanged. Since
        # review 11 (finding 9) the poll's own consistency check names it first.
        (with_checks(missing=list(REQUIRED)), "a finished poll names a check that is missing"),
        # The same checks missing in a poll the record tool could write.
        (
            with_checks(finished=False, passed=False, missing=list(REQUIRED), results=[]),
            "Checks missing",
        ),
        # A poll that did not pass but names no failure, named since review 11 ...
        (with_checks(passed=False), "a finished poll that did not pass names no failed check"),
        # ... and a failed poll the record tool could write.
        (
            with_checks(
                passed=False,
                failed=[REQUIRED[0]],
                results=[required_result(REQUIRED[0], "failure"), required_result(REQUIRED[1])],
            ),
            "not all green",
        ),
        (with_checks(impl="other"), "another state of the work"),
        (
            {
                "checks": [
                    {
                        "round": 1,
                        "impl": IMPL,
                        "passed": True,
                        "finished": True,
                        "results": [],
                        # The lists the record tool always writes (review 08: a poll
                        # without them is refused for its shape first).
                        "required": list(REQUIRED),
                        "missing": [],
                        "pending": [],
                        "failed": [],
                        "at": "2026-12-01T09:22:00Z",
                    }
                ]
            },
            # Since review 11 (finding 9) the poll's own consistency check names it.
            "a finished poll has fewer results than the checks it requires",
        ),
        ({"decisions": [{**MERGE, "proposal_eligible": False}]}, "ends with a 'merge'"),
        ({"decisions": [{**MERGE, "proposed": "escalate"}]}, "ends with a 'merge'"),
        ({"decisions": [{**MERGE, "withdrawn_at": "2026-12-01T09:29:00Z"}]}, "ends with a 'merge'"),
        ({"decisions": [{**MERGE, "result_sha256": "x" * 64}]}, "does not rest on a proposal"),
        (
            {"decisions": [{"round": 1, "recorded": "escalate", "at": "2026-12-01T09:25:00Z"}]},
            "ends with a 'merge'",
        ),
        ({"reviewed": None}, "names the commit and implementation its decision was recorded for"),
        (
            {"reviewed": {"commit": "x", "impl": IMPL}},
            "names the commit and implementation its decision was recorded for",
        ),
        (
            {"reviewed": {"commit": "a" * 40, "impl": "other"}},
            "names the commit and implementation its decision was recorded for",
        ),
        ({"pull_request": None}, "has a pull request"),
        (
            {"base_source": "given (--start or --no-fetch)"},
            "did not start from the protected branch",
        ),
        ({"stages": [stage("spec"), stage("build")]}, "missing: approve, verify"),
        (
            {
                "stages": [
                    stage("spec"),
                    stage("build"),
                    stage("build"),
                    stage("verify"),
                    stage("approve"),
                ]
            },
            "used twice",
        ),
        ({"rounds": 2}, "'rounds' is not the number of build stages"),
        ({"returns": 1}, "'returns' is not the number of recorded returns"),
        ({"ended_at": "yesterday"}, "'ended_at' is not a time"),
        ({"created_at": None}, "'created_at' is not a time"),
        ({"base_commit": "main"}, "'base_commit' is not a commit id"),
        ({"schema": 2}, "'schema' must be"),
        ({"outcome": "merged"}, "'outcome' must be one of"),
    ],
)
def test_a_record_that_does_not_carry_its_outcome_is_reported(
    change: dict[str, object], problem: str
) -> None:
    data = accepted()
    data.update(change)
    found = validate_run(data, REQUIRED)
    assert any(problem in item for item in found), found


def test_a_final_decision_is_the_last_one() -> None:
    data = accepted()
    data["decisions"] = [
        MERGE,
        {"round": 2, "recorded": "return", "at": "2026-12-01T09:25:00Z"},
        MERGE,
    ]
    data["returns"] = 1
    assert "a decision was recorded after a final decision" in validate_run(data)

    escalated = accepted()
    escalated.update({"outcome": "escalated", "reviewed": None})
    assert "an escalated run ends with a recorded 'escalate'" in validate_run(escalated)
    escalated["decisions"] = [
        {"round": 1, "recorded": "escalate", "head_commit": REVIEWED, "at": "2026-12-01T09:25:00Z"}
    ]
    assert validate_run(escalated) == []

    unfinished = accepted()
    unfinished.update({"outcome": None, "decisions": []})
    assert "the run has ended without an outcome" in validate_run(unfinished)
    unfinished["ended_at"] = None
    assert validate_run(unfinished) == []


def test_a_stopped_run_withdraws_a_merge_it_had_recorded() -> None:
    """The review's case: abort after merge left a live merge in a stopped record."""
    stopped = accepted()
    stopped.update({"outcome": "stopped", "reviewed": None})
    assert "a stopped run withdraws the merge it had recorded" in validate_run(stopped)
    stopped["decisions"] = [{**stopped["decisions"][0], "withdrawn_at": "2026-12-01T09:29:00Z"}]  # type: ignore[index]
    assert validate_run(stopped) == []


def test_a_malformed_record_is_reported() -> None:
    assert validate_run([]) == ["the record is not an object"]
    problems = validate_run(
        {"schema": 3, "run": "bad", "stages": [{"stage": "build", "agent": "x", "cost_usd": 1.5}]}
    )
    assert "'run' is not a run id" in problems
    assert any("cost_usd" in problem for problem in problems)
    data = accepted()
    for tokens in ({"requests": -1}, {}, {"made_up": 1}, dict.fromkeys(rules.TOKEN_KEYS, True)):
        data["stages"][0]["tokens"] = tokens  # type: ignore[index]
        assert any("'tokens' must be empty or the five counts" in p for p in validate_run(data))
    data["stages"][0]["tokens"] = dict.fromkeys(rules.TOKEN_KEYS, 3)  # type: ignore[index]
    assert validate_run(data) == []
    data["stages"][0]["started_at"] = "noon"  # type: ignore[index]
    assert any("'started_at' is not a time" in p for p in validate_run(data))


def test_merge_blockers_reads_the_last_entry_of_the_round() -> None:
    data = evidence()
    data["gates"].append({"round": 1, "impl": IMPL, "gates": None, "error": "wrote no result"})  # type: ignore[union-attr]
    assert "There are no gate results for this round." in merge_blockers(data, 1, IMPL, REQUIRED)
    assert (
        merge_blockers(evidence(), 2, IMPL, REQUIRED)[0]
        == "There are no gate results for this round."
    )


# --- the fourth review: F07, F08, F12 ------------------------------------------------


def with_models(data: dict[str, object], models: dict[tuple[str, int], object]) -> None:
    """Give the stages of the record the models their hooks reported, every agent of the
    stage having reported (`models_unreported` empty, as `end` writes it then)."""
    for entry in rules.dicts(data, "stages"):
        key = (str(entry.get("stage")), entry.get("round"))
        if key in models:
            entry["models_reported"] = models[key]  # type: ignore[index]
            entry["models_unreported"] = []


def two_rounds() -> dict[str, object]:
    """An accepted record whose first round was returned: two builds, two verdicts."""
    data = accepted()
    stages = [stage(name) for name in ("spec", "build", "verify", "approve")]
    stages += [stage(name, 2) for name in ("build", "verify", "approve")]
    data.update({"stages": stages, "rounds": 2, "returns": 1})
    for key in ("gates", "verify", "checks"):
        first = rules.dicts(data, key)[0]
        second = {**first, "round": 2}
        if key == "verify":
            second["stage_id"] = "verify-2-0000"
        data[key] = [first, second]
    returned = {**MERGE, "recorded": "return", "proposed": "return", "stage_id": "approve-1-0000"}
    merge = {**MERGE, "round": 2, "stage_id": "approve-2-0000"}
    data["decisions"] = [returned, merge]
    digest = rules.evidence_digest(data, 1, IMPL)
    later = rules.evidence_digest(data, 2, IMPL)
    for entry in rules.dicts(data, "stages"):
        if entry.get("stage") == "approve":
            entry["evidence_sha256"] = digest if entry.get("round") == 1 else later
    returned["evidence_sha256"], merge["evidence_sha256"] = digest, later
    return data


@pytest.mark.parametrize(
    ("models", "expected"),
    [
        pytest.param(
            {("build", 2): ["model-a"], ("verify", 2): ["model-a"]},
            ("conflict", ["model-a"]),
            id="same model in one round",
        ),
        pytest.param(
            {("build", 1): ["model-a"], ("build", 2): ["model-b"], ("verify", 2): ["model-a"]},
            ("conflict", ["model-a"]),
            id="round one's builder model is round two's verifier",
        ),
        pytest.param(
            {
                ("build", 1): ["model-a", "model-c"],
                ("build", 2): ["model-b"],
                ("verify", 2): ["model-c"],
            },
            ("conflict", ["model-c"]),
            id="one of several builder models",
        ),
        pytest.param(
            {
                ("build", 1): ["model-a"],
                ("build", 2): ["model-b"],
                ("verify", 1): ["model-d"],
                ("verify", 2): ["model-c"],
            },
            ("different", []),
            id="every side reported, none shared",
        ),
        pytest.param(
            {("build", 1): ["model-a"], ("build", 2): ["model-b"], ("verify", 2): ["model-c"]},
            ("not established", []),
            id="an earlier verifier reported no model",
        ),
        pytest.param(
            {
                ("build", 1): ["model-a"],
                ("build", 2): ["model-b"],
                ("verify", 1): ["model-a"],
                ("verify", 2): ["model-c"],
            },
            ("conflict", ["model-a"]),
            id="review 06: an earlier verifier shared its builder's model",
        ),
        pytest.param(
            {("build", 1): ["model-a"], ("verify", 2): ["model-c"]},
            ("not established", []),
            id="a build reported no model",
        ),
        pytest.param(
            {("build", 1): ["model-a"], ("build", 2): ["model-b"], ("verify", 2): [7, ""]},
            ("not established", []),
            id="malformed model names count as none",
        ),
        pytest.param(
            {("build", 1): "model-a", ("build", 2): ["model-b"], ("verify", 2): ["model-c"]},
            ("not established", []),
            id="a model list that is not a list",
        ),
    ],
)
def test_f07_the_verifier_is_compared_with_every_builder_of_the_run(
    models: dict[tuple[str, int], object], expected: tuple[str, list[str]]
) -> None:
    data = two_rounds()
    with_models(data, models)
    assert rules.model_independence(data, 2) == expected
    blockers = merge_blockers(data, 2, IMPL, REQUIRED)
    conflict = [b for b in blockers if "a builder of this run also used" in b]
    assert bool(conflict) == (expected[0] == "conflict")


def test_f07_a_known_model_blocks_even_when_its_usage_was_incomplete() -> None:
    """The review's case: incomplete counters used to drop the model with them."""
    data = accepted()
    with_models(data, {("build", 1): ["model-a"], ("verify", 1): ["model-a"]})
    for entry in rules.dicts(data, "stages"):
        entry["tokens"] = None
        entry["tokens_note"] = "The transcript held an incomplete usage entry; no total is given."
    assert rules.model_independence(data, 1) == ("conflict", ["model-a"])
    assert any("a builder of this run also used (model-a)" in p for p in validate_run(data))


def test_f07_missing_evidence_is_never_recorded_as_independence() -> None:
    data = accepted()
    assert rules.model_independence(data, 1) == ("not established", [])
    data["decisions"][0]["model_independence"] = "conflict"  # type: ignore[index]
    assert "an accepted run records how its models were checked" in validate_run(data)
    with_models(data, {("build", 1): ["model-a"], ("verify", 1): ["model-b"]})
    data["decisions"][0]["model_independence"] = "different"  # type: ignore[index]
    assert validate_run(data) == []


def test_f07_an_accepted_second_round_rests_on_both_builders() -> None:
    data = two_rounds()
    with_models(
        data,
        {
            ("build", 1): ["model-a"],
            ("build", 2): ["model-b"],
            ("verify", 1): ["model-c"],
            ("verify", 2): ["model-c"],
        },
    )
    data["decisions"][-1]["model_independence"] = "different"  # type: ignore[index]
    assert validate_run(data) == []
    with_models(data, {("verify", 2): ["model-a"]})
    assert any("a builder of this run also used (model-a)" in p for p in validate_run(data))


def corrupt(data: dict[str, object], change: str) -> str:
    """Introduce one contradiction into a valid accepted record; return the explanation
    the validator must give for it."""
    checks = rules.dicts(data, "checks")[-1]
    results = checks["results"]
    assert isinstance(results, list)
    stages = data["stages"]
    assert isinstance(stages, list)
    if change == "another pull request":
        checks["pull_request"] = 8
        return "The checks were read for another pull request than the run's."
    if change == "an unrelated checked commit":
        checks["head_commit"] = "d" * 40
        return "The checks were read for another commit than the one published."
    if change == "an unrelated reviewed commit":
        data["reviewed"] = {"commit": "d" * 40, "impl": IMPL}
        return "names the commit and implementation its decision was recorded for"
    if change == "a failed check under a green summary":
        results.append({"name": "ci.yml/lint", "result": "failure", "required": False})
        return "The check ci.yml/lint did not succeed (failure)."
    if change == "a failed status under a green summary":
        results.append({"name": "status: deploy", "result": "failure", "required": False})
        return "The commit status deploy is failure."
    if change == "a missing required result":
        del results[0]
        # Since review 11 (finding 9) the poll's own consistency check names it.
        return "a finished poll has no result for a check it requires"
    if change == "duplicate contradictory results":
        results.append(required_result(REQUIRED[0], "failure"))
        return f"The required check {REQUIRED[0]} was recorded more than once."
    if change == "required jobs of two runs":
        results[1] = required_result(REQUIRED[1], run=555)
        results.append(required_result("factory-gates.yml/other", run=556))
        checks["required"] = [*REQUIRED, "factory-gates.yml/other"]
        return "The required jobs of factory-gates.yml come from more than one run."
    if change == "a required result tied to no run":
        results[0] = required_result(REQUIRED[0], run=None)
        return f"The required check {REQUIRED[0]} is not tied to one run, attempt and job."
    if change == "no agent captured for an eligible verdict":
        stages[2]["agents_captured"] = 0
        return "stages[2]: a captured result comes from exactly one agent"
    if change == "a capture status that contradicts the verdict":
        stages[2]["result"] = "read from standard input"
        return "stages[2]: its result and its result digest do not agree"
    if change == "an eligible verdict no stage holds":
        rules.dicts(data, "verify")[-1]["result_sha256"] = "9" * 64
        return "the verdict of round 1 is marked as captured, but no verify stage holds it"
    if change == "an invalid spec digest":
        data["spec"] = {"sha256": "not a digest"}
        return "'spec' does not hold the digest of a checked spec"
    if change == "an invalid intent digest":
        data["intent_sha256"] = "0" * 63
        return "'intent_sha256' is not a digest"
    if change == "a stage that ended before it started":
        stages[1]["ended_at"] = "2026-12-01T08:00:00Z"
        return "stages[1]: it ended before it started"
    if change == "stages out of order":
        stages[1], stages[2] = stages[2], stages[1]
        return "the build stage of round 1 is out of order"
    if change == "a verdict without a build":
        data["stages"] = [s for s in stages if s.get("stage") != "build"]
        data["rounds"] = 1
        return "round 1 has a verify stage but no build"
    if change == "a stage id used twice":
        stages[3]["stage_id"] = stages[2]["stage_id"]
        return "stages[3]: its stage id is used twice"
    raise AssertionError(change)


F08_CHANGES = [
    "another pull request",
    "an unrelated checked commit",
    "an unrelated reviewed commit",
    "a failed check under a green summary",
    "a failed status under a green summary",
    "a missing required result",
    "duplicate contradictory results",
    "required jobs of two runs",
    "a required result tied to no run",
    "no agent captured for an eligible verdict",
    "a capture status that contradicts the verdict",
    "an eligible verdict no stage holds",
    "an invalid spec digest",
    "an invalid intent digest",
    "a stage that ended before it started",
    "stages out of order",
    "a verdict without a build",
    "a stage id used twice",
]


@pytest.mark.parametrize("change", F08_CHANGES)
def test_f08_a_contradiction_in_an_accepted_record_is_named(change: str) -> None:
    data = accepted()
    assert validate_run(data) == []
    explanation = corrupt(data, change)
    problems = validate_run(data)
    assert problems, change
    assert any(explanation in problem for problem in problems), problems


def test_f08_a_green_summary_over_a_failed_result_is_not_believed() -> None:
    data = accepted()
    checks = rules.dicts(data, "checks")[-1]
    results = checks["results"]
    assert isinstance(results, list)
    results[0] = required_result(REQUIRED[0], "failure")
    assert checks["passed"] is True
    assert checks["failed"] == []
    assert any(
        f"The required check {REQUIRED[0]} did not succeed (failure)." in p
        for p in validate_run(data)
    )


def test_f12_a_decision_counts_only_for_the_evidence_its_approver_was_given() -> None:
    data = accepted()
    for entry in rules.dicts(data, "stages"):
        if entry.get("stage") == "approve":
            entry["evidence_sha256"] = "7" * 64
    assert (
        "the merge of round 1 is not bound to the evidence its approver was given"
        in validate_run(data)
    )


@pytest.mark.parametrize(
    "later",
    ["a newer successful poll", "a newer failed poll", "republication", "another verdict"],
)
def test_f12_evidence_added_after_the_decision_makes_the_merge_stale(later: str) -> None:
    data = accepted()
    if later == "a newer successful poll":
        data["checks"].append({**rules.dicts(data, "checks")[-1], "poll": "fedcba9876543210"})  # type: ignore[union-attr]
    elif later == "a newer failed poll":
        data["checks"].append(  # type: ignore[union-attr]
            {**rules.dicts(data, "checks")[-1], "passed": False, "failed": ["ci.yml/api"]}
        )
    elif later == "republication":
        data["pull_request"] = {"number": 9, "url": None}
    else:
        data["verify"].append({**rules.dicts(data, "verify")[-1], "notes": "again"})  # type: ignore[union-attr]
    assert "the evidence the record holds is not the evidence the merge was decided on" in (
        validate_run(data)
    )


def test_f12_the_evidence_digest_covers_each_input() -> None:
    data = evidence()
    base = rules.evidence_digest(data, 1, IMPL)
    assert rules.evidence_digest(data, 1, IMPL) == base
    assert rules.evidence_digest(data, 1, "j" * 64) != base
    for key in ("gates", "verify", "checks"):
        changed = evidence()
        rules.dicts(changed, key)[-1]["extra"] = 1
        assert rules.evidence_digest(changed, 1, IMPL) != base, key
    changed = evidence()
    changed["pull_request"] = {"number": 8, "url": None}
    assert rules.evidence_digest(changed, 1, IMPL) != base


# --------------------------------------------------- review 06: contradictions validate finds


def event_of(workflow: str) -> str:
    return "pull_request_target" if workflow == "factory-anchor.yml" else "pull_request"


def contradict(data: dict[str, object], change: str) -> None:
    last = rules.dicts(data, "decisions")[-1]
    if change == "risk":
        data["risk"] = "high"
    elif change == "price change":
        data["spec"]["price_change"] = True  # type: ignore[index]
    elif change == "models":
        with_models(data, {("build", 1): ["model-a"], ("verify", 1): ["model-b"]})
        last["model_independence"] = "different"
        bind_evidence(data)
        assert validate_run(data) == []
        with_models(data, {("build", 1): None})
    elif change == "later build":
        data["stages"].append(stage("build", 2))  # type: ignore[union-attr]
        data["rounds"] = 2
    elif change == "unfinished poll":
        # A poll that did not finish and did not pass, as the record tool writes one;
        # one that says it passed is named by its own consistency check (below).
        rules.dicts(data, "checks")[-1]["finished"] = False
        rules.dicts(data, "checks")[-1]["passed"] = False
    elif change == "unfinished poll that passed":
        rules.dicts(data, "checks")[-1]["finished"] = False
    elif change == "diff":
        rules.dicts(data, "verify")[-1]["diff_sha256"] = "1" * 64
    elif change == "inputs":
        last["inputs_sha256"] = "2" * 64
    elif change == "event":
        result = rules.dicts(rules.dicts(data, "checks")[-1], "results")[0]
        result["event"] = "pull_request_target"
    bind_evidence(data)
    for entry in rules.dicts(data, "decisions"):
        entry["evidence_sha256"] = rules.evidence_digest(data, 1, IMPL)
    for entry in rules.dicts(data, "stages"):
        if entry.get("stage") == "approve":
            entry["evidence_sha256"] = rules.evidence_digest(data, 1, IMPL)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ("risk", "records a risk other than low"),
        ("price change", "a build began on a spec that needs a person"),
        ("models", "do not give the independence the decision recorded"),
        ("later build", "the accepted round is not the run's last round"),
        ("unfinished poll", "a poll of the checks that did not finish"),
        ("unfinished poll that passed", "a poll that did not finish passed"),
        ("diff", "the verifier judged another diff than the one the gates wrote"),
        ("inputs", "does not name the files its approver was given"),
        ("event", "came from another event than its workflow runs on"),
    ],
)
def test_r06_7_a_contradiction_validate_used_to_accept_is_named(change: str, problem: str) -> None:
    """The review's cases, each with the evidence digests recomputed so that only the
    contradiction itself is left to find."""
    data = accepted()
    assert validate_run(data, REQUIRED, event_of) == []
    contradict(data, change)
    found = validate_run(data, REQUIRED, event_of)
    assert any(problem in p for p in found), found


MALFORMED: list[object] = [None, [], {}, "x", 1.5, [[1]], {"a": [1]}, -1, True]


# What an accepted record may hold in these places besides what `accepted()` holds: no
# time on a run that has its outcome but has not been closed yet, no token or cost
# figure (left empty, with the reason), and any text as the reason.
MAY_HOLD = {
    ("ended_at", "None"),
    ("tokens", "None"),
    ("cost_usd", "None"),
    ("tokens_note", "'x'"),
    ("cost_note", "'x'"),
}


GENERIC = "the record holds a value of an unexpected shape"
DIGEST_ONLY = (
    "is not bound to the evidence its approver was given",
    "is not the evidence the merge was decided on",
)


def _at(node: object, path: tuple[object, ...]) -> object:
    for key in path:
        node = node[key]  # type: ignore[index]
    return node


def test_r06_7_a_malformed_value_anywhere_is_reported_and_never_raised() -> None:
    """The review's case: a list-valued run id raised TypeError. Every value of the
    record, at every depth, is replaced in turn with values of other shapes."""
    base = accepted()

    def paths(node: object, prefix: tuple[object, ...] = ()) -> list[tuple[object, ...]]:
        found: list[tuple[object, ...]] = []
        items = (
            node.items()
            if isinstance(node, dict)
            else enumerate(node)
            if isinstance(node, list)
            else []
        )
        for key, child in items:
            found.append((*prefix, key))
            found += paths(child, (*prefix, key))
        return found

    import copy

    checked = 0
    for path in paths(base):
        for replacement in MALFORMED:
            data = copy.deepcopy(base)
            node: object = data
            for key in path[:-1]:
                node = node[key]  # type: ignore[index]
            node[path[-1]] = replacement  # type: ignore[index]
            found = validate_run(data, REQUIRED, event_of)
            assert isinstance(found, list)
            assert all(isinstance(problem, str) for problem in found)
            checked += 1
            # Review 07: an empty list passed the assertions above. A replacement that
            # changes the value is refused, unless it is one of the values an accepted
            # record may hold there. Review 08: refused by a problem of its own, not
            # only by the catch-all for a value of an unexpected shape and, unless the
            # value replaced is an evidence digest, not only by the evidence digest no
            # longer matching. (Whether the problem names the very field is not
            # checked: the problems name what is wrong with the record, which is not
            # always one field.)
            original = _at(base, path)
            same = type(replacement) is type(original) and replacement == original
            if not same and (path[-1], repr(replacement)) not in MAY_HOLD:
                assert found, f"{path} = {replacement!r} passed"
                assert not all(GENERIC in problem for problem in found), (path, replacement)
                if path[-1] != "evidence_sha256":
                    assert not all(
                        any(text in problem for text in DIGEST_ONLY) for problem in found
                    ), (path, replacement, found)
    assert checked > 500
    # The review's own case is named, not only caught.
    data = accepted()
    rules.dicts(rules.dicts(data, "checks")[-1], "results")[0]["run"] = [1]
    # Since review 11 (finding 9) the result's own shape check names the field first.
    assert any(
        "results[0] has a 'run' that is not an id" in p for p in validate_run(data, REQUIRED)
    )


# ----------------------------------------------------- review 07: finding 10, on the record alone


def required_twice(**changed: object) -> dict[str, object]:
    """A poll whose second required result reuses the first one's job or run."""
    first, second = (required_result(name) for name in REQUIRED)
    return green_checks(results=[first, {**second, **changed}])


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"decisions": [{**MERGE, "changed_by_rule": ["x"]}]}, "a rule changed"),
        ({"decisions": [{**MERGE, "changed_by_rule": None}]}, "a rule changed"),
        ({"decisions": [{**MERGE, "file_sha256": None}]}, "decision.md it left"),
        ({"published": None}, "the commit it published on its own branch"),
        (
            {
                "published": {
                    "branch": "factory/other",
                    "head": PUBLISHED,
                    "at": "2026-12-01T09:10:00Z",
                    "confirmed_at": "2026-12-01T09:20:00Z",
                }
            },
            "the commit it published on its own branch",
        ),
        ({"destination_sha256": None}, "the repository and the destination"),
        ({"repository": None}, "the repository and the destination"),
        ({"checks": [green_checks(head_commit="1" * 40)]}, "another commit or pull request"),
        ({"checks": [green_checks(pull_request=8)]}, "another commit or pull request"),
        ({"checks": [green_checks(), {**green_checks(), "round": 2}]}, "a later round"),
        ({"checks": [required_twice(job=10001)]}, "name one job"),
        ({"checks": [required_twice(run=100, job=10002)]}, "name one run"),
    ],
)
def test_r07_10_an_accepted_record_agrees_with_itself(
    change: dict[str, object], problem: str
) -> None:
    """Each change with the evidence digest recomputed, as a record written to look
    consistent would have it."""
    data = accepted()
    data.update(change)
    for entry in rules.dicts(data, "stages") + rules.dicts(data, "decisions"):
        entry.pop("evidence_sha256", None)
    bind_evidence(data)
    found = validate_run(data, REQUIRED)
    assert any(problem in item for item in found), found


def test_r07_10_the_gates_judged_the_runs_own_base() -> None:
    data = accepted()
    gates = rules.dicts(data, "gates")[0]
    gates["base_commit"] = "1" * 40
    for entry in rules.dicts(data, "stages") + rules.dicts(data, "decisions"):
        entry.pop("evidence_sha256", None)
    bind_evidence(data)
    assert "the gates judged the work against another base than the run's" in validate_run(data)


def test_r07_10_a_shared_job_blocks_the_merge_before_it_is_recorded() -> None:
    """The same rule holds when the merge is decided, not only when a record is read."""
    data = evidence(checks_passed=None)
    data["checks"] = [required_twice(job=10001)]
    blockers = rules.merge_blockers(data, 1, IMPL, list(REQUIRED))
    assert any("name one job" in blocker for blocker in blockers), blockers


# --------------------------------------------------------------------------- review 08


def _rebind(data: dict[str, object]) -> dict[str, object]:
    for entry in rules.dicts(data, "stages") + rules.dicts(data, "decisions"):
        entry.pop("evidence_sha256", None)
    bind_evidence(data)
    return data


def _second_verdict(data: dict[str, object]) -> None:
    # A failing verdict, then a passing one, on the same verify stage.
    first = rules.dicts(data, "verify")[0]
    data["verify"] = [{**first, "verdict": "fail"}, first]


def _returns_on_one_proposal(data: dict[str, object]) -> None:
    merge = rules.dicts(data, "decisions")[0]
    back = {**merge, "recorded": "return", "proposed": "return"}
    data["decisions"] = [dict(back), dict(back), dict(back), merge]
    data["returns"] = 3


REVIEW_08_CONTRADICTIONS = [
    (
        "the verifier stage's input digest removed",
        lambda data: rules.dicts(data, "stages")[2].pop("inputs_sha256"),
        "does not name the files its verifier was given",
    ),
    (
        "the verifier stage's input digest changed",
        lambda data: rules.dicts(data, "stages")[2].update(inputs_sha256="3" * 64),
        "does not name the files its verifier was given",
    ),
    (
        "an opposing verdict for the same stage",
        _second_verdict,
        "two verify entries rest on one verify stage",
    ),
    (
        "three returns on one proposal, then its merge",
        _returns_on_one_proposal,
        "two returns were recorded in one round",
    ),
    (
        "a poll without an id",
        lambda data: rules.dicts(data, "checks")[0].pop("poll"),
        "has no id the record tool gives",
    ),
    (
        "a poll with a malformed base",
        lambda data: rules.dicts(data, "checks")[0].update(base_commit="main"),
        # Since review 09 the poll's own fields are checked first, so this is the reason.
        "'base_commit' is not a commit id",
    ),
    (
        "scope judged against other allowed paths",
        lambda data: rules.dicts(data, "gates")[0]["gates"]["scope"]["data"].update(  # type: ignore[index]
            allowed_paths=["docs/", "apps/"]
        ),
        "the scope gate judged the work against another spec",
    ),
    (
        "a failed job marked required that the policy does not require",
        lambda data: rules.dicts(data, "checks")[0]["results"].append(  # type: ignore[union-attr]
            required_result("ci.yml/extra", "failure", run=100, job=10002)
        ),
        "is recorded as required, but the policy does not require it",
    ),
]


@pytest.mark.parametrize(
    ("change", "problem"),
    [(change, problem) for _, change, problem in REVIEW_08_CONTRADICTIONS],
    ids=[name for name, _, _ in REVIEW_08_CONTRADICTIONS],
)
def test_r08_10_an_accepted_record_agrees_with_itself(
    change: Callable[[dict[str, object]], object], problem: str
) -> None:
    """Review 08, finding 10: each change, with the evidence digest recomputed as a
    record written to look consistent would have it, passed validation."""
    data = accepted()
    change(data)
    found = validate_run(_rebind(data), REQUIRED)
    assert any(problem in item for item in found), found


def test_r08_10_no_more_returns_than_the_policy_allows() -> None:
    data = accepted()
    merge = rules.dicts(data, "decisions")[0]
    data["decisions"] = [
        {**merge, "recorded": "return", "proposed": "return", "round": number}
        for number in (1, 2, 3)
    ] + [{**merge, "round": 4}]
    data["returns"] = 3
    found = validate_run(_rebind(data), REQUIRED, max_returns=2)
    assert "3 returns were recorded; the policy allows 2" in found


# ------------------------------------------------------------- review 09: finding 11


def _stage_of(data: dict[str, object], name: str) -> dict[str, object]:
    return next(entry for entry in rules.dicts(data, "stages") if entry.get("stage") == name)


def _models(data: dict[str, object], build: object, verify: object) -> None:
    _stage_of(data, "build")["models_reported"] = build
    _stage_of(data, "verify")["models_reported"] = verify
    # Every agent of both stages reported, as `end` writes it then.
    _stage_of(data, "build")["models_unreported"] = []
    _stage_of(data, "verify")["models_unreported"] = []
    # What the decision would have recorded for the models as the reader takes them.
    rules.dicts(data, "decisions")[-1]["model_independence"] = rules.model_independence(data, 1)[0]


def _late_unreported(data: dict[str, object]) -> None:
    _models(data, ["model-a"], ["model-b"])
    _stage_of(data, "build")["models_late"] = ["model-b"]


def _two_verdicts(data: dict[str, object]) -> None:
    stages = data["stages"]
    assert isinstance(stages, list)
    # A failing verdict on an earlier verify stage of the round, then the passing one.
    again = {**_stage_of(data, "verify"), "stage_id": "verify-1-0001"}
    stages.insert(stages.index(_stage_of(data, "verify")), again)
    first = rules.dicts(data, "verify")[0]
    data["verify"] = [{**first, "verdict": "fail", "stage_id": "verify-1-0001"}, first]


def _refused_but_passed(data: dict[str, object]) -> None:
    checks = data["checks"]
    assert isinstance(checks, list)
    checks.insert(0, {"round": 1, "at": "2026-12-01T09:10:00Z", "passed": True, "error": "x"})


REVIEW_09_CONTRADICTIONS: list[tuple[str, Callable[[dict[str, object]], object], str]] = [
    (
        "a late model the stage does not report",
        _late_unreported,
        "'models_late' names a model the stage does not report",
    ),
    (
        "a model that is not a name",
        lambda data: _models(data, ["model-a", 7], ["model-b"]),
        "'models_reported' is not a list of model names",
    ),
    (
        "an empty model name",
        lambda data: _models(data, [""], ["model-b"]),
        "'models_reported' is not a list of model names",
    ),
    (
        "agents running is not a count",
        lambda data: _stage_of(data, "build").update(agents_running="0"),
        "'agents_running' is not a count",
    ),
    (
        "agents running on an approve stage",
        lambda data: _stage_of(data, "approve").update(agents_running=0),
        "'agents_running' is not a count of a build or verify stage",
    ),
    (
        "a captured verdict with the record tool's times",
        lambda data: _stage_of(data, "verify").update(time_source=rules.TIME_SOURCES[1]),
        "a captured result, but the stage's times are not the hooks'",
    ),
    (
        "the run ended before it was created",
        lambda data: data.update(ended_at="2026-11-30T09:00:00Z"),
        "the run ended before it was created",
    ),
    (
        "a stage started before the run",
        lambda data: _stage_of(data, "spec").update(started_at="2026-11-30T09:00:00Z"),
        "started before the run was created",
    ),
    (
        "opposing verdicts on two verify stages of one round",
        _two_verdicts,
        "two verdicts were recorded in one round",
    ),
    (
        "a numeric poll id",
        lambda data: rules.dicts(data, "checks")[0].update(poll=1234567890123456),
        "'poll' is not a poll id the record tool gives",
    ),
    (
        "a numeric poll base",
        lambda data: rules.dicts(data, "checks")[0].update(base_commit=10**39),
        "'base_commit' is not a commit id",
    ),
    (
        "a null check result",
        lambda data: rules.dicts(data, "checks")[0]["results"].append(None),  # type: ignore[attr-defined]
        "'results' is not a list of check results",
    ),
    (
        "an accepted poll that is still being read",
        lambda data: rules.dicts(data, "checks")[0].update(error="being read"),
        "a poll is either judged, with results, or refused, with an error",
    ),
    (
        "a refused poll that passed",
        _refused_but_passed,
        "a poll that carries an error did not pass",
    ),
]


@pytest.mark.parametrize(
    ("change", "problem"),
    [(change, problem) for _, change, problem in REVIEW_09_CONTRADICTIONS],
    ids=[name for name, _, _ in REVIEW_09_CONTRADICTIONS],
)
def test_r09_11_an_accepted_record_agrees_with_itself(
    change: Callable[[dict[str, object]], object], problem: str
) -> None:
    """Review 09, finding 11: each change, with the evidence digest recomputed, passed
    validation."""
    data = accepted()
    assert validate_run(_rebind(data), REQUIRED) == []
    change(data)
    found = validate_run(_rebind(data), REQUIRED)
    assert any(problem in item for item in found), found


def test_r09_11_reported_and_late_models_that_agree_pass() -> None:
    data = accepted()
    _models(data, ["model-a", "model-c"], ["model-b"])
    _stage_of(data, "build")["models_late"] = ["model-c"]
    _stage_of(data, "build")["agents_running"] = 0
    _stage_of(data, "verify")["agents_running"] = 0
    assert rules.dicts(data, "decisions")[-1]["model_independence"] == "different"
    assert validate_run(_rebind(data), REQUIRED) == []


# ----------------------------------------- review 12, finding 9: the order of the evidence


def _dated(data: dict[str, object], key: str, when: str) -> None:
    rules.dicts(data, key)[-1]["at"] = when


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param(
            lambda d: d["contract"].update(at="2026-12-01T09:31:00Z"),
            "'contract.at' is after the run ended",
            id="contract after the end",
        ),
        pytest.param(
            lambda d: _dated(d, "verify", "2026-12-01T09:04:00Z"),
            "the verdict was recorded before the gates ran",
            id="verdict before the gates",
        ),
        pytest.param(
            lambda d: d["published"].update(at="2026-12-01T09:07:00Z"),
            "the work was last published before the verdict was recorded",
            id="publication before the verdict",
        ),
        pytest.param(
            lambda d: _dated(d, "decisions", "2026-12-01T09:21:00Z"),
            "the merge was recorded before the checks the merge rests on were read",
            id="merge before its poll",
        ),
    ],
)
def test_r12_9_the_accepted_round_comes_in_the_order_the_tool_writes_it(
    change: Callable[[dict[str, object]], object], problem: str
) -> None:
    data = accepted()
    change(data)
    assert problem in validate_run(_rebind(data))


def test_r12_9_two_rounds_a_republication_and_one_second_are_in_order() -> None:
    """The controls: a run returned once, a publication repeated after a refused poll
    (the later publication and the poll after it), and every step in the same second."""
    assert validate_run(two_rounds(), REQUIRED) == []
    again = accepted()
    refused = {**rules.dicts(again, "checks")[-1], "poll": "00000000000000aa"}
    refused.update(passed=False, failed=[REQUIRED[0]], at="2026-12-01T09:12:00Z")
    refused["results"] = [
        {**item, "result": "failure"} if item.get("name") == REQUIRED[0] else item
        for item in rules.dicts(refused, "results")
    ]
    again["checks"] = [refused, *rules.dicts(again, "checks")]
    published = again["published"]
    assert isinstance(published, dict)
    published.update(at="2026-12-01T09:21:00Z", confirmed_at="2026-12-01T09:21:30Z")
    assert validate_run(_rebind(again), REQUIRED) == []
    same = accepted()
    second = "2026-12-01T09:10:00Z"
    same["contract"].update(at=second)  # type: ignore[union-attr]
    same["published"].update(at=second, confirmed_at=second)  # type: ignore[union-attr]
    for key in ("gates", "verify", "checks", "decisions"):
        _dated(same, key, second)
    assert validate_run(_rebind(same), REQUIRED) == []


# ------------------------------------- review 13, finding 4: one report does not stand for all


@pytest.mark.parametrize(
    ("unreported", "expected"),
    [
        pytest.param({("build", 1): ["a" * 32]}, "not established", id="a builder reported none"),
        pytest.param({("verify", 2): ["b" * 32]}, "not established", id="a verifier reported none"),
        pytest.param({("build", 2): None}, "not established", id="a stage without the list"),
        pytest.param({}, "different", id="every agent reported"),
    ],
)
def test_r13_4_an_agent_without_a_model_leaves_independence_not_established(
    unreported: dict[tuple[str, int], object], expected: str
) -> None:
    """Review 13, finding 4: a stage counted as reported when one of its agents named a
    model and another named none. A stage names the agents that reported none; while it
    names one, or a stage lacks the list (a record from before it), independence is
    not established. A known shared model is a conflict all the same."""
    data = two_rounds()
    with_models(
        data,
        {
            ("build", 1): ["model-a"],
            ("build", 2): ["model-b"],
            ("verify", 1): ["model-d"],
            ("verify", 2): ["model-c"],
        },
    )
    for entry in rules.dicts(data, "stages"):
        key = (str(entry.get("stage")), entry.get("round"))
        if key in unreported:
            if unreported[key] is None:
                del entry["models_unreported"]
            else:
                entry["models_unreported"] = unreported[key]
    assert rules.model_independence(data, 2) == (expected, [])
    with_models(data, {("verify", 2): ["model-a"]})
    for entry in rules.dicts(data, "stages"):
        if (entry.get("stage"), entry.get("round")) == ("verify", 2):
            entry["models_unreported"] = ["c" * 32]
    assert rules.model_independence(data, 2) == ("conflict", ["model-a"])


@pytest.mark.parametrize(
    ("stage_name", "value"),
    [
        pytest.param("build", "a" * 32, id="not a list"),
        pytest.param("build", ["not a hook record"], id="not a hook record name"),
        pytest.param("verify", ["a" * 32, "a" * 32], id="a name twice"),
        pytest.param("approve", [], id="on an approve stage"),
    ],
)
def test_r13_4_the_list_of_agents_without_a_model_is_checked(
    stage_name: str, value: object
) -> None:
    data = accepted()
    _models(data, ["model-a"], ["model-b"])
    assert validate_run(_rebind(data), REQUIRED) == []
    _stage_of(data, stage_name)["models_unreported"] = value
    problems = validate_run(_rebind(data), REQUIRED)
    assert any("'models_unreported' is not a list of hook records" in p for p in problems), problems


# ------------------------- review 13, finding 8: earlier polls and the publication's order


def _earlier_poll(data: dict[str, object], *drop: str, compact: bool = False) -> None:
    """A judged poll before the one the merge rests on, as the record tool writes it, with
    the fields in `drop` taken away."""
    earlier = json.loads(json.dumps(rules.dicts(data, "checks")[-1]))
    earlier.update(poll="00000000000000aa", at="2026-12-01T09:21:00Z")
    if compact:
        results = earlier.pop("results")
        earlier["superseded_results"] = {
            "count": len(results),
            "sha256": hashlib.sha256(json.dumps(results).encode()).hexdigest(),
        }
    for key in drop:
        earlier.pop(key)
    checks = data["checks"]
    assert isinstance(checks, list)
    checks.insert(len(checks) - 1, earlier)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param(
            lambda d: _earlier_poll(d, "poll"),
            "checks[0]: a judged poll has no id the record tool gives",
            id="an earlier poll without its id",
        ),
        pytest.param(
            lambda d: _earlier_poll(d, "head_commit", "base_commit"),
            "checks[0]: a judged poll names no head commit",
            id="an earlier poll without its commits",
        ),
        pytest.param(
            lambda d: _earlier_poll(d, "base_commit", compact=True),
            "checks[0]: a judged poll names no base commit",
            id="an earlier compact poll without its base",
        ),
        pytest.param(
            lambda d: d["published"].update(confirmed_at="2026-12-01T09:25:00Z"),
            "the checks the merge rests on were read before the publication was confirmed",
            id="a publication confirmed after the merge's poll",
        ),
    ],
)
def test_r13_8_earlier_polls_name_their_evidence_and_a_publication_is_confirmed_first(
    change: Callable[[dict[str, object]], object], problem: str
) -> None:
    """Review 13, finding 8: an earlier judged poll without its id or commits, and a
    publication confirmed after the poll the merge rests on (and after the merge),
    passed validation."""
    data = accepted()
    assert validate_run(_rebind(data), REQUIRED) == []
    change(data)
    found = validate_run(_rebind(data), REQUIRED)
    assert any(problem in item for item in found), found


def test_r13_8_an_earlier_poll_as_the_tool_writes_it_still_validates() -> None:
    """The control: an earlier judged poll, whole or compact, with its id and commits."""
    for compact in (False, True):
        data = accepted()
        _earlier_poll(data, compact=compact)
        assert validate_run(_rebind(data), REQUIRED) == []


# ------------------------- review 14, finding 8: an identity written as null is no identity


@pytest.mark.parametrize("compact", [False, True], ids=["whole", "compact"])
@pytest.mark.parametrize(
    ("nulls", "problem"),
    [
        pytest.param(("poll",), "a judged poll has no id the record tool gives", id="poll"),
        pytest.param(("head_commit",), "a judged poll names no head commit", id="head"),
        pytest.param(("base_commit",), "a judged poll names no base commit", id="base"),
        pytest.param(
            ("poll", "head_commit", "base_commit"),
            "a judged poll has no id the record tool gives",
            id="all three",
        ),
    ],
)
def test_r14_8_an_earlier_judged_poll_does_not_name_its_evidence_as_null(
    compact: bool, nulls: tuple[str, ...], problem: str
) -> None:
    """Review 14, finding 8: an earlier judged poll, whole or compact, whose id, head
    commit or base commit was an explicit JSON null passed validation; the value checks
    skipped null and the presence checks looked only at the keys. Each must now be the
    text the record tool writes."""
    data = accepted()
    _earlier_poll(data, compact=compact)
    earlier = rules.dicts(data, "checks")[0]
    earlier.update(dict.fromkeys(nulls))
    found = validate_run(_rebind(data), REQUIRED)
    assert any(f"checks[0]: {problem}" in item for item in found), found


def test_r14_8_a_refused_poll_still_names_no_evidence() -> None:
    """The controls: refused polls as the record tool writes them, one without a poll id
    (a publication repeated) and one being read, before the poll the merge rests on, and
    an earlier judged poll with its identities, whole and compact."""
    data = accepted()
    checks = data["checks"]
    assert isinstance(checks, list)
    at = "2026-12-01T09:21:00Z"
    checks[:0] = [
        {"round": 1, "at": at, "passed": False, "error": "published again"},
        {"round": 1, "at": at, "poll": "00000000000000ab", "passed": False, "error": "being read"},
    ]
    assert validate_run(_rebind(data), REQUIRED) == []
    for compact in (False, True):
        data = accepted()
        _earlier_poll(data, compact=compact)
        assert validate_run(_rebind(data), REQUIRED) == []
