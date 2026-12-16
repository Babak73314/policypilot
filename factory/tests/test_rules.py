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
REQUIRED = ("api", "factory-gates")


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
    data: dict[str, object] = {"returns": returns, "gates": [], "verify": [], "checks": []}
    if gates is not None:
        results = gate_results() if gates == "default" else gates
        data["gates"] = [{"round": 1, "impl": gates_impl, "gates": results}]
    if verdict is not None:
        data["verify"] = [
            {"round": 1, "impl": verify_impl, "verdict": verdict, "eligible": eligible}
        ]
    if checks_passed is not None:
        data["checks"] = [{"round": 1, "impl": checks_impl, "passed": checks_passed}]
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
        ({"checks_passed": False}, "required checks are not all green"),
        ({"checks_passed": None}, "required checks are not all green"),
        ({"checks_passed": "yes"}, "required checks are not all green"),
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


# --------------------------------------------------------------------------- the checks


def check(name: str, conclusion: str | None = "success", **extra: object) -> dict[str, object]:
    return {
        "id": 1,
        "name": name,
        "status": "completed" if conclusion else "in_progress",
        "conclusion": conclusion,
        "started_at": "2026-12-01T09:00:00Z",
        "app": {"slug": "github-actions"},
        **extra,
    }


NO_STATUSES: dict[str, object] = {"state": "pending", "total_count": 0, "statuses": []}


def judged(
    runs: list[dict[str, object]], statuses: object = NO_STATUSES, *, complete: bool = True
) -> dict[str, object]:
    return judge_checks(runs, statuses, REQUIRED, complete=complete)


def test_the_checks_are_green_when_every_required_one_succeeded() -> None:
    result = judged([check("api"), check("factory-gates"), check("optional", "skipped")])
    assert (result["finished"], result["passed"]) == (True, True)
    assert result["missing"] == result["pending"] == result["failed"] == []


def test_one_unrelated_check_does_not_make_the_checks_green() -> None:
    """The review's case: a single skipped check, and a list GitHub cut short."""
    result = judged([check("unrelated", "skipped")], complete=False)
    assert (result["finished"], result["passed"]) == (False, False)
    assert result["missing"] == ["api", "factory-gates"]


@pytest.mark.parametrize(
    ("runs", "statuses", "complete", "field", "holds"),
    [
        # A required check that has not appeared, or has not finished.
        ([check("api")], NO_STATUSES, True, "missing", "factory-gates"),
        (
            [check("api"), check("factory-gates", None)],
            NO_STATUSES,
            True,
            "pending",
            "factory-gates",
        ),
        # A required check must succeed; skipped or neutral is not enough for it.
        (
            [check("api"), check("factory-gates", "skipped")],
            NO_STATUSES,
            True,
            "failed",
            "factory-gates",
        ),
        ([check("api", "neutral"), check("factory-gates")], NO_STATUSES, True, "failed", "api"),
        ([check("api", "failure"), check("factory-gates")], NO_STATUSES, True, "failed", "api"),
        ([check("api", "cancelled"), check("factory-gates")], NO_STATUSES, True, "failed", "api"),
        # A check of that name from another app is not the workflow's check.
        (
            [check("api", app={"slug": "someone-else"}), check("factory-gates")],
            NO_STATUSES,
            True,
            "missing",
            "api",
        ),
        ([check("api", app=None), check("factory-gates")], NO_STATUSES, True, "missing", "api"),
        # Any other check that failed, and any commit status that is not a success.
        (
            [check("api"), check("factory-gates"), check("extra", "failure")],
            NO_STATUSES,
            True,
            "failed",
            "extra",
        ),
        (
            [check("api"), check("factory-gates")],
            {"statuses": [{"context": "deploy", "state": "failure"}]},
            True,
            "failed",
            "deploy",
        ),
        (
            [check("api"), check("factory-gates")],
            {"statuses": [{"context": "deploy", "state": "pending"}]},
            True,
            "pending",
            "deploy",
        ),
        (
            [check("api"), check("factory-gates")],
            None,
            True,
            "failed",
            "commit statuses (not readable)",
        ),
    ],
)
def test_the_checks_are_not_green(
    runs: list[dict[str, object]], statuses: object, complete: bool, field: str, holds: str
) -> None:
    result = judged(runs, statuses, complete=complete)
    assert result["passed"] is False
    assert holds in result[field]  # type: ignore[operator]


def test_of_two_runs_with_one_name_the_later_one_counts() -> None:
    early = check("api", "failure", id=1, started_at="2026-12-01T09:00:00Z")
    late = check("api", "success", id=2, started_at="2026-12-01T09:05:00Z")
    assert judged([early, late, check("factory-gates")])["passed"] is True
    assert judged([late, early, check("factory-gates")])["passed"] is True
    failed_later = check("api", "failure", id=3, started_at="2026-12-01T09:10:00Z")
    assert judged([late, failed_later, check("factory-gates")])["passed"] is False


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
    return {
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
            "decisions": [
                {"round": 1, "recorded": "merge", "proposal_eligible": True, "impl": IMPL}
            ],
            "reviewed": {"commit": "a" * 40, "impl": IMPL},
            "outcome": "accepted",
        }
    )
    return data


def test_a_record_of_an_accepted_run_is_well_formed() -> None:
    assert validate_run(accepted()) == []


def test_a_record_cannot_claim_acceptance_without_the_evidence_for_it() -> None:
    """The review's case: outcome accepted, and nothing underneath."""
    empty = accepted()
    for key in ("stages", "gates", "verify", "checks", "decisions"):
        empty[key] = []
    empty["rounds"] = 0
    assert any("ends with a 'merge'" in problem for problem in validate_run(empty))


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"gates": []}, "accepted, but: There are no gate results"),
        (
            {"verify": [{"round": 1, "impl": IMPL, "verdict": "fail", "eligible": True}]},
            "verifier did not pass",
        ),
        (
            {"verify": [{"round": 1, "impl": IMPL, "verdict": "pass", "eligible": False}]},
            "not captured",
        ),
        ({"checks": [{"round": 1, "impl": IMPL, "passed": False}]}, "required checks"),
        ({"checks": [{"round": 1, "impl": "other", "passed": True}]}, "another state of the work"),
        (
            {
                "decisions": [
                    {"round": 1, "recorded": "merge", "proposal_eligible": False, "impl": IMPL}
                ]
            },
            "ends with a 'merge'",
        ),
        ({"decisions": [{"round": 1, "recorded": "escalate"}]}, "ends with a 'merge'"),
        ({"reviewed": None}, "names the commit and implementation it reviewed"),
        (
            {"reviewed": {"commit": "a" * 40, "impl": "other"}},
            "names the commit and implementation it reviewed",
        ),
        ({"pull_request": None}, "has a pull request"),
        ({"stages": [stage("spec"), stage("build")]}, "missing: approve, verify"),
        ({"rounds": 2}, "'rounds' is not the number of build stages"),
        ({"returns": 1}, "'returns' is not the number of recorded returns"),
        ({"ended_at": "yesterday"}, "'ended_at' is not a time"),
        ({"created_at": None}, "'created_at' is not a time"),
        ({"base_commit": "main"}, "'base_commit' is not a commit id"),
        ({"schema": 1}, "'schema' must be"),
        ({"outcome": "merged"}, "'outcome' must be one of"),
    ],
)
def test_a_record_that_does_not_carry_its_outcome_is_reported(
    change: dict[str, object], problem: str
) -> None:
    data = accepted()
    data.update(change)
    assert any(problem in found for found in validate_run(data)), validate_run(data)


def test_a_final_decision_is_the_last_one() -> None:
    data = accepted()
    merge = data["decisions"][0]  # type: ignore[index]
    data["decisions"] = [merge, {"round": 2, "recorded": "return"}, merge]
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


def test_a_malformed_record_is_reported() -> None:
    assert validate_run([]) == ["the record is not an object"]
    problems = validate_run(
        {"schema": 2, "run": "bad", "stages": [{"stage": "build", "agent": "x", "cost_usd": 1.5}]}
    )
    assert "'run' is not a run id" in problems
    assert any("cost_usd" in problem for problem in problems)
    data = accepted()
    data["stages"][0]["tokens"] = {"requests": -1}  # type: ignore[index]
    assert any("'tokens' must be empty or whole numbers" in p for p in validate_run(data))
    data["stages"][0]["tokens"] = {}  # type: ignore[index]
    assert any("'tokens' must be empty or whole numbers" in p for p in validate_run(data))
    data["stages"][0]["tokens"] = None  # type: ignore[index]
    data["stages"][0]["started_at"] = "noon"  # type: ignore[index]
    assert any("'started_at' is not a time" in p for p in validate_run(data))


def test_merge_blockers_reads_the_last_entry_of_the_round() -> None:
    data = evidence()
    data["gates"].append({"round": 1, "impl": IMPL, "gates": None, "error": "wrote no result"})  # type: ignore[union-attr]
    assert "There are no gate results for this round." in merge_blockers(data, 1, IMPL)
    assert merge_blockers(evidence(), 2, IMPL)[0] == "There are no gate results for this round."
