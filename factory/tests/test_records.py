"""Run records: the rules that hold the approver, the stage hooks and one run end to end."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import IDENTITY, commit, git, spec_text, write
from factory import records
from factory.records import contact_details, decide, keyword, validate_run


def gates(
    scope: str = "pass",
    risk: str = "pass",
    price: str = "pass",
    level: str = "low",
    differences: object = 0,
) -> dict[str, object]:
    return {
        "gates": {
            "scope": {"status": scope},
            "risk": {"status": risk, "data": {"level": level}},
            "price": {"status": price, "data": {"differences": differences}},
        }
    }


def rule(proposed: str | None, **overrides: object) -> tuple[str, list[str]]:
    arguments: dict[str, object] = {
        "gates": gates(),
        "verdict": "pass",
        "checks_passed": True,
        "returns_used": 0,
        "max_returns": 2,
    }
    arguments.update(overrides)
    return decide(proposed, **arguments)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- rules


def test_merge_stands_only_when_everything_is_green() -> None:
    assert rule("merge") == ("merge", [])


@pytest.mark.parametrize(
    ("overrides", "blocker"),
    [
        ({"gates": gates(scope="fail")}, "scope gate did not pass"),
        ({"gates": gates(scope="skipped")}, "scope gate did not pass"),
        ({"gates": gates(risk="fail", level="high")}, "risk gate did not pass"),
        ({"gates": gates(level="high")}, "high-risk path"),
        ({"gates": gates(price="fail", differences=3)}, "price gate did not pass"),
        ({"gates": gates(differences=3)}, "A price differs"),
        ({"gates": gates(differences=None)}, "A price differs"),
        ({"gates": None}, "no gate results"),
        ({"verdict": "fail"}, "verifier did not pass"),
        ({"verdict": None}, "verifier did not pass"),
        ({"verdict": "unreadable"}, "verifier did not pass"),
        ({"checks_passed": False}, "checks are not all green"),
    ],
)
def test_a_proposal_to_merge_is_turned_into_an_escalation(
    overrides: dict[str, object], blocker: str
) -> None:
    recorded, reasons = rule("merge", **overrides)
    assert recorded == "escalate"
    assert any(blocker in reason for reason in reasons)


def test_a_high_risk_change_is_never_accepted_even_with_the_label() -> None:
    """With the label the risk gate passes, but the level stays high."""
    recorded, reasons = rule("merge", gates=gates(risk="pass", level="high"))
    assert recorded == "escalate"
    assert "never accepts" in reasons[0]


def test_a_change_goes_back_to_the_builder_at_most_twice() -> None:
    assert rule("return", returns_used=0) == ("return", [])
    assert rule("return", returns_used=1) == ("return", [])
    recorded, reasons = rule("return", returns_used=2)
    assert recorded == "escalate"
    assert "already returned 2 time(s)" in reasons[0]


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
    assert keyword(message, "VERDICT", records.VERDICTS) == expected


def test_contact_details_are_found_and_test_addresses_are_not() -> None:
    # Built from parts, so that this file holds nothing that looks like a contact detail.
    made_up = "someone" + "@" + "mail.invalid"
    number = "+" + "00 000 0000 000"
    assert contact_details(f"write to {made_up} or call {number}") == [made_up, number]
    for harmless in (
        "agent@policypilot.test logs in",
        "user@example.com and ops@mail.example.com",
        "Co-Authored-By: Claude <noreply@anthropic.com>",
        "run 20261216-0931-fix, cover 50,000,000, clause 4.1, +5 points",
        "the @dataclass decorator",
        "uses: astral-sh/setup-uv@v10.3.3 and actions/checkout@v7",
    ):
        assert contact_details(harmless) == []
    assert records.without_contact_details(f"mail {made_up} now") == "mail [removed] now"


# --------------------------------------------------------------------------- one run, end to end


def tool(tree: Path, *args: str, stdin: str = "", expect: int = 0) -> str:
    done = subprocess.run(
        [sys.executable, str(tree / "factory/bin/run_record.py"), *args],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
        cwd=tree,
        env={**os.environ, **IDENTITY},
    )
    assert done.returncode == expect, f"{args}: {done.stdout}{done.stderr}"
    return done.stdout + done.stderr


def hook(tree: Path, event: str, agent: str, agent_id: str, **extra: object) -> None:
    payload = {"hook_event_name": event, "agent_type": agent, "agent_id": agent_id, **extra}
    done = subprocess.run(
        [sys.executable, str(tree / "factory/hooks/stage.py")],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )
    assert (done.returncode, done.stderr) == (0, "")


def transcript(path: Path) -> Path:
    """A transcript in the layout Claude Code wrote on 15 December 2026: one line per
    content block, each repeating the request's message id and usage."""
    usage = {
        "input_tokens": 3,
        "cache_creation_input_tokens": 100,
        "cache_read_input_tokens": 20,
        "output_tokens": 40,
    }
    lines = [
        {"type": "user", "message": {"role": "user", "content": "go"}},
        {"type": "assistant", "message": {"id": "msg_1", "model": "model-a", "usage": usage}},
        {"type": "assistant", "message": {"id": "msg_1", "model": "model-a", "usage": usage}},
        {
            "type": "assistant",
            "message": {"id": "msg_2", "model": "model-a", "usage": {**usage, "output_tokens": 60}},
        },
        {"type": "attachment", "attachment": {}},
    ]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\nnot json\n")
    return path


def stage(tree: Path, name: str, agent: str, tmp_path: Path, message: str = "done") -> str:
    prompt = tool(tree, "begin", name)
    hook(tree, "SubagentStart", agent, f"agent-{name}")
    hook(
        tree,
        "SubagentStop",
        agent,
        f"agent-{name}",
        last_assistant_message=message,
        agent_transcript_path=str(transcript(tmp_path / f"{name}.jsonl")),
    )
    tool(tree, "end", name)
    return prompt


def record(tree: Path, run: str) -> dict[str, object]:
    return json.loads((tree / "factory/runs" / run / "run.json").read_text())


def start(tree: Path, slug: str = "add-note") -> str:
    out = tool(
        tree,
        "new",
        "--slug",
        slug,
        "--start",
        "main",
        "--no-fetch",
        stdin="Add a note to the docs.\n",
    )
    return out.strip().splitlines()[-1]


def test_a_run_from_intent_to_an_accepted_decision(tree: Path, tmp_path: Path) -> None:
    run = start(tree)
    folder = tree / "factory/runs" / run
    assert git(tree, "rev-parse", "--abbrev-ref", "HEAD") == f"factory/{run}"
    assert "Add a note to the docs." in (folder / "intent.md").read_text()
    assert f"Factory-Run: {run}" in git(tree, "log", "-1", "--format=%B")

    prompt = tool(tree, "begin", "spec")
    assert f"Write the spec for factory run {run}." in prompt
    tool(tree, "end", "spec")
    write(tree, f"factory/runs/{run}/spec.md", spec_text(run, ["docs/"]))
    assert "ok" in tool(tree, "check-spec")
    tool(tree, "commit", "add the spec")

    stage(tree, "build", "builder", tmp_path)
    write(tree, "docs/note.md", "A note.\n")
    commit(tree, "docs: add a note")

    out = tool(tree, "gates")
    assert "[PASS] scope" in out
    assert "[PASS] risk" in out
    assert "[PASS] price" in out
    diff = (tree / f"factory/.work/{run}/round-1.diff").read_text()
    assert "docs/note.md" in diff
    assert "spec.md" not in diff

    verdict = "VERDICT: pass\n\nThe diff adds the note and nothing else."
    verify_prompt = stage(tree, "verify", "verifier", tmp_path, verdict)
    assert f"Diff: factory/.work/{run}/round-1.diff" in verify_prompt
    assert "pass" in tool(tree, "record-verify")
    assert "nothing else" in (folder / "verify.md").read_text()

    data = record(tree, run)
    data["checks"] = [
        {
            "round": 1,
            "at": "2026-12-01T09:30:00Z",
            "head_commit": "x",
            "finished": True,
            "passed": True,
            "results": [],
        }
    ]
    (folder / "run.json").write_text(json.dumps(data, indent=2) + "\n")

    stage(tree, "approve", "approver", tmp_path, "DECISION: merge\n\nEvery check is green.")
    assert (
        "- Verifier's verdict: pass"
        in (tree / f"factory/.work/{run}/decision-input.md").read_text()
    )
    assert "decision recorded: merge" in tool(tree, "record-decision")
    assert "run " + run + " closed: accepted" in tool(tree, "finish")

    data = record(tree, run)
    assert validate_run(data) == []
    assert (data["outcome"], data["rounds"], data["returns"], data["risk"]) == (
        "accepted",
        1,
        0,
        "low",
    )
    build = next(item for item in data["stages"] if item["stage"] == "build")  # type: ignore[union-attr]
    assert build["time_source"] == "SubagentStart and SubagentStop hooks"
    assert build["tokens"] == {
        "requests": 2,
        "input_tokens": 6,
        "cache_creation_input_tokens": 200,
        "cache_read_input_tokens": 40,
        "output_tokens": 100,
    }
    assert build["models_reported"] == ["model-a"]
    assert build["cost_usd"] is None
    assert "estimate" in build["cost_note"]
    unhooked = next(item for item in data["stages"] if item["stage"] == "spec")  # type: ignore[union-attr]
    assert unhooked["tokens"] is None
    assert "no hook record was found" in unhooked["time_source"]
    assert not (tree / "factory/.work/active.json").exists()
    assert git(tree, "status", "--porcelain") == ""
    assert "well-formed" in tool(tree, "validate")


def test_a_proposal_to_merge_without_green_checks_is_recorded_as_an_escalation(
    tree: Path, tmp_path: Path
) -> None:
    run = start(tree)
    write(tree, f"factory/runs/{run}/spec.md", spec_text(run, ["docs/"]))
    tool(tree, "check-spec")
    tool(tree, "commit", "add the spec")
    write(tree, "docs/note.md", "A note.\n")
    commit(tree, "docs: add a note")
    tool(tree, "gates")
    stage(tree, "verify", "verifier", tmp_path, "VERDICT: pass")
    tool(tree, "record-verify")
    stage(tree, "approve", "approver", tmp_path, "DECISION: merge")
    out = tool(tree, "record-decision")
    assert "decision recorded: escalate (proposed: merge)" in out
    decision = (tree / "factory/runs" / run / "decision.md").read_text()
    assert "Changed by rule: The pull request's checks are not all green" in decision
    assert record(tree, run)["outcome"] == "escalated"


def test_a_returned_change_starts_another_round_with_the_findings(
    tree: Path, tmp_path: Path
) -> None:
    run = start(tree)
    write(tree, f"factory/runs/{run}/spec.md", spec_text(run, ["docs/"]))
    tool(tree, "check-spec")
    tool(tree, "commit", "add the spec")
    write(tree, "scripts/extra.py", "x = 1\n")
    commit(tree, "work outside the spec")
    assert "[FAIL] scope" in tool(tree, "gates")
    stage(
        tree,
        "verify",
        "verifier",
        tmp_path,
        "VERDICT: fail\n\nscripts/extra.py is not in the spec.",
    )
    tool(tree, "record-verify")
    stage(tree, "approve", "approver", tmp_path, "DECISION: return\n\nRemove the extra file.")
    assert "decision recorded: return" in tool(tree, "record-decision")
    prompt = tool(tree, "begin", "build")
    assert "round 2" in prompt
    assert f"Findings to address: factory/runs/{run}/verify.md (round 1)" in prompt
    data = record(tree, run)
    assert (data["returns"], data["outcome"]) == (1, None)
    tool(tree, "finish", expect=1)


def test_a_spec_that_needs_a_high_risk_path_escalates_before_any_build(tree: Path) -> None:
    run = start(tree, "raise-a-rate")
    write(
        tree,
        f"factory/runs/{run}/spec.md",
        spec_text(run, ["data/seed/products.yaml"], price_change=True),
    )
    out = tool(tree, "check-spec", expect=records.EXIT_ESCALATE)
    assert "ESCALATE" in out
    assert "data/seed/" in out
    assert "declares a price change" in out
    tool(tree, "commit", "add the spec")
    tool(tree, "escalate", "spec-high-risk")
    tool(tree, "finish")
    data = record(tree, run)
    assert (data["outcome"], data["rounds"]) == ("escalated", 0)
    assert data["spec"]["high_risk_paths"] == ["data/seed/"]  # type: ignore[index]
    assert (
        "does not build such a change" in (tree / "factory/runs" / run / "decision.md").read_text()
    )


@pytest.mark.parametrize(
    "spec",
    [
        "no front matter",
        spec_text("20261201-0900-another-run", ["docs/"]),
        spec_text("RUN", ["docs/"]) + "\nContact: someone" + "@" + "mail.invalid\n",
    ],
)
def test_an_unusable_spec_is_refused(tree: Path, spec: str) -> None:
    run = start(tree)
    write(tree, f"factory/runs/{run}/spec.md", spec.replace("RUN", run))
    tool(tree, "check-spec", expect=1)


def test_the_stop_file_refuses_to_start_and_to_continue(tree: Path) -> None:
    write(tree, "factory/STOP", "stopped\n")
    commit(tree, "stop")
    out = tool(
        tree, "new", "--slug", "x", "--start", "main", "--no-fetch", stdin="intent", expect=3
    )
    assert "factory/STOP exists" in out
    (tree / "factory/STOP").unlink()
    commit(tree, "resume")
    start(tree)
    write(tree, "factory/STOP", "stopped\n")
    for command in (["begin", "spec"], ["gates"], ["check-spec"], ["finish"]):
        assert "factory/STOP exists" in tool(tree, *command, expect=3)
    assert "closed: stopped" in tool(tree, "abort")


def test_a_run_does_not_start_in_a_dirty_tree_or_beside_another_run(tree: Path) -> None:
    write(tree, "docs/uncommitted.md", "x\n")
    assert "not clean" in tool(
        tree, "new", "--slug", "x", "--start", "main", "--no-fetch", stdin="i", expect=1
    )
    (tree / "docs/uncommitted.md").unlink()
    start(tree)
    assert "still active" in tool(tree, "preflight", expect=1)


def test_an_intent_with_contact_details_is_refused(tree: Path) -> None:
    intent = "Please mail me at someone" + "@" + "mail.invalid when done."
    out = tool(tree, "new", "--slug", "x", "--start", "main", "--no-fetch", stdin=intent, expect=1)
    assert "contact details" in out


def test_the_stage_hook_ignores_other_agents_and_idle_time(tree: Path, tmp_path: Path) -> None:
    hook(tree, "SubagentStart", "builder", "a1")
    assert not (tree / "factory/.work").exists()
    run = start(tree)
    hook(tree, "SubagentStart", "Explore", "a2")
    hook(tree, "SubagentStart", "factory:builder", "../../a3")
    files = sorted(path.name for path in (tree / f"factory/.work/{run}/agents").iterdir())
    assert files == ["______a3.json"]


def test_a_malformed_record_is_reported() -> None:
    assert validate_run([]) == ["the record is not an object"]
    problems = validate_run(
        {"schema": 1, "run": "bad", "stages": [{"stage": "build", "agent": "x", "cost_usd": 1.5}]}
    )
    assert "'run' is not a run id" in problems
    assert any("cost_usd" in problem for problem in problems)
