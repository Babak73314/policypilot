"""The fixed rules of a run: what a recorded decision may rest on."""

from __future__ import annotations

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
VERDICT_SHA = "v" * 64
PROPOSAL_SHA = "p" * 64


def green_checks(impl: str = IMPL, **changed: object) -> dict[str, object]:
    """A recorded poll in which both required checks succeeded."""
    entry: dict[str, object] = {
        "round": 1,
        "impl": impl,
        "passed": True,
        "complete_list": True,
        "required": list(REQUIRED),
        "missing": [],
        "pending": [],
        "failed": [],
        "results": [{"name": name, "result": "success", "required": True} for name in REQUIRED],
    }
    entry.update(changed)
    return entry


def gate_results(
    scope: str = "pass",
    risk: str = "pass",
    price: str = "pass",
    level: str = "low",
    differences: object = 0,
) -> dict[str, object]:
    return {
        "scope": {"status": scope},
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
        "gates": [],
        "verify": [],
        "checks": [],
    }
    if gates is not None:
        results = gate_results() if gates == "default" else gates
        data["gates"] = [{"round": 1, "impl": gates_impl, "passed": True, "gates": results}]
    if verdict is not None:
        data["verify"] = [
            {
                "round": 1,
                "impl": verify_impl,
                "verdict": verdict,
                "eligible": eligible,
                "stage_id": "verify-1-0000",
                "result_sha256": VERDICT_SHA,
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
            "a model the builder also used",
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
        (
            {**GREEN_JOBS, "ci.yml/api": job("ambiguous")},
            [],
            NO_STATUSES,
            True,
            "failed",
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
            "failed",
            "commit statuses (not readable completely)",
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
            "failed",
            "commit statuses (failure)",
        ),
        (GREEN_JOBS, [], {}, True, "failed", "commit statuses (not readable completely)"),
        (GREEN_JOBS, [], None, True, "failed", "commit statuses (not readable completely)"),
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
        "base": {"ref": "main"},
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
        "time_source": "hooks",
        "tokens": None,
        "tokens_note": "none",
        "cost_usd": None,
        "cost_note": "none",
    }
    if name in ("verify", "approve"):
        entry["result_sha256"] = VERDICT_SHA if name == "verify" else PROPOSAL_SHA
    return entry


MERGE = {
    "round": 1,
    "proposed": "merge",
    "recorded": "merge",
    "proposal_eligible": True,
    "stage_id": "approve-1-0000",
    "result_sha256": PROPOSAL_SHA,
    "impl": IMPL,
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
            "base_commit": "b" * 40,
            "branch": "factory/20261201-0900-add-note",
            "intent_sha256": "0" * 64,
            "pull_request": {"number": 7, "url": None},
            "risk": "low",
            "rounds": 1,
            "stages": [stage(name) for name in ("spec", "build", "verify", "approve")],
            "decisions": [dict(MERGE)],
            "reviewed": {"commit": "a" * 40, "impl": IMPL},
            "outcome": "accepted",
        }
    )
    return data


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
                    }
                ]
            },
            "verifier did not pass",
        ),
        (
            {"verify": [{"round": 1, "impl": IMPL, "verdict": "pass", "eligible": False}]},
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
                    }
                ]
            },
            "marked as captured, but no verify stage holds it",
        ),
        # The review's case: the summary flag set by hand, the results unchanged.
        (with_checks(missing=list(REQUIRED)), "Checks missing"),
        (with_checks(passed=False), "not all green"),
        (with_checks(impl="other"), "another state of the work"),
        (
            {"checks": [{"round": 1, "impl": IMPL, "passed": True, "results": []}]},
            "did not succeed",
        ),
        ({"decisions": [{**MERGE, "proposal_eligible": False}]}, "ends with a 'merge'"),
        ({"decisions": [{**MERGE, "proposed": "escalate"}]}, "ends with a 'merge'"),
        ({"decisions": [{**MERGE, "withdrawn_at": "2026-12-01T09:31:00Z"}]}, "ends with a 'merge'"),
        ({"decisions": [{**MERGE, "result_sha256": "x" * 64}]}, "does not rest on a proposal"),
        ({"decisions": [{"round": 1, "recorded": "escalate"}]}, "ends with a 'merge'"),
        ({"reviewed": None}, "names the commit and implementation it reviewed"),
        (
            {"reviewed": {"commit": "x", "impl": IMPL}},
            "names the commit and implementation it reviewed",
        ),
        (
            {"reviewed": {"commit": "a" * 40, "impl": "other"}},
            "names the commit and implementation it reviewed",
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
    data["decisions"] = [MERGE, {"round": 2, "recorded": "return"}, MERGE]
    data["returns"] = 1
    assert "a decision was recorded after a final decision" in validate_run(data)

    escalated = accepted()
    escalated.update({"outcome": "escalated", "reviewed": None})
    assert "an escalated run ends with a recorded 'escalate'" in validate_run(escalated)
    escalated["decisions"] = [{"round": 1, "recorded": "escalate"}]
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
    stopped["decisions"] = [{**MERGE, "withdrawn_at": "2026-12-01T09:31:00Z"}]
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
