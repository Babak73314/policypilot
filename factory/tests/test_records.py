"""The record tool, driven the way the factory skill drives it.

Each test runs `factory/bin/run_record.py` of a copied tree as a separate process. GitHub
is a bare repository in a temporary folder and a stand-in `gh` that answers from a file;
the subagent hooks are fed the events Claude Code would send.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import IDENTITY, REPO, git, spec_text, write
from factory import records
from factory.gates.policy import parse_policy
from factory.rules import AGENT_OF, validate_run

REQUIRED = parse_policy((REPO / "factory/policy.yaml").read_text(encoding="utf-8")).required_checks
GITHUB_URL = "https://github.com/owner/name.git"
PASS = "VERDICT: pass\n\nThe diff adds the note and nothing else."
MERGE = "DECISION: merge\n\nEvery check is green."

FAKE_GH = '''#!/usr/bin/env python3
"""Stands in for `gh api` in tests: answers from the JSON file named by FAKE_GH."""
import json, os, subprocess, sys

args = sys.argv[1:]
if args[:1] != ["api"]:
    sys.exit("fake gh: only 'api' is known")
fields = dict(value.split("=", 1) for value in args[3::2])
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
with open(os.environ["FAKE_GH"]) as handle:
    store = json.load(handle)
key = ("POST " if fields else "GET ") + args[1].replace(head, "@HEAD")
with open(os.environ["FAKE_GH"] + ".log", "a") as log:
    log.write(json.dumps({"key": key, "fields": fields}) + "\\n")
if key not in store:
    sys.exit(f"HTTP 404: {key}")
print(json.dumps(store[key]).replace("@HEAD", head))
'''


def green(names: tuple[str, ...] = REQUIRED, **changed: object) -> list[dict[str, object]]:
    """Check runs as GitHub lists them when every named workflow job succeeded."""
    return [
        {
            "id": index,
            "name": name,
            "status": "completed",
            "conclusion": "success",
            "started_at": "2026-12-01T09:00:00Z",
            "app": {"slug": "github-actions"},
            **changed,
        }
        for index, name in enumerate(names, 1)
    ]


def transcript(path: Path, *, usage: object = "complete", extra: str = "") -> Path:
    """A transcript in the layout Claude Code wrote on 15 December 2026: one line per
    content block, each repeating the request's message id and usage."""
    counts = {
        "input_tokens": 3,
        "cache_creation_input_tokens": 100,
        "cache_read_input_tokens": 20,
        "output_tokens": 40,
    }
    first = counts if usage == "complete" else usage
    lines = [
        {"type": "user", "message": {"role": "user", "content": "go"}},
        {"type": "assistant", "message": {"id": "msg_1", "model": "model-a", "usage": first}},
        {"type": "assistant", "message": {"id": "msg_1", "model": "model-a", "usage": first}},
        {
            "type": "assistant",
            "message": {
                "id": "msg_2",
                "model": "model-a",
                "usage": {**counts, "output_tokens": 60},
            },
        },
        {"type": "attachment", "attachment": {}},
    ]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n" + extra)
    return path


class Factory:
    """One copied tree with an `origin`, a stand-in GitHub and the record tool."""

    def __init__(self, tree: Path, tmp_path: Path, *, full_grid: bool = False) -> None:
        self.tree, self.tmp, self.run, self.agents = tree, tmp_path, "", 0
        self.target: Path | None = None
        if not full_grid:
            # These tests are about the record tool. The price gate still runs in each
            # of them, on a few cases instead of the whole grid.
            grid_file = tree / "factory/gates/price_inputs.json"
            grid = json.loads(grid_file.read_text())
            for product, age in (("life", "age"), ("health", "age"), ("auto", "driver_age")):
                grid[product][age] = {"from": 30, "to": 31}
            grid_file.write_text(json.dumps(grid))
            git(tree, "commit", "--quiet", "-am", "a small price grid for these tests")
        self.origin = tmp_path / "origin.git"
        self.store = tmp_path / "github.json"
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        self.env = {
            **os.environ,
            **IDENTITY,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "FAKE_GH": str(self.store),
        }
        subprocess.run(
            ["git", "init", "--quiet", "--bare", "-b", "main", str(self.origin)], check=True
        )
        git(tree, "remote", "add", "origin", GITHUB_URL)
        self.connect()
        git(tree, "push", "--quiet", "origin", "main")
        self.store.write_text("{}")

    def connect(self, to: Path | None = None) -> None:
        """Point the GitHub address at a local repository (or at nothing that exists)."""
        if self.target is not None:
            git(self.tree, "config", "--unset-all", f"url.{self.target}.insteadOf")
        self.target = to or self.origin
        git(self.tree, "config", f"url.{self.target}.insteadOf", GITHUB_URL)

    def tool(self, *args: str, stdin: str = "", expect: int = 0) -> str:
        done = subprocess.run(
            [sys.executable, str(self.tree / "factory/bin/run_record.py"), *args],
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
            cwd=self.tree,
            env=self.env,
        )
        assert done.returncode == expect, f"{args}: {done.stdout}{done.stderr}"
        return done.stdout + done.stderr

    def hook(self, event: str, agent: str, agent_id: str, **extra: object) -> None:
        payload = {"hook_event_name": event, "agent_type": agent, "agent_id": agent_id, **extra}
        done = subprocess.run(
            [sys.executable, str(self.tree / "factory/hooks/stage.py")],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
        assert (done.returncode, done.stderr) == (0, "")

    def agent_starts(self, agent: str) -> str:
        self.agents += 1
        self.hook("SubagentStart", agent, f"agent-{self.agents}")
        return f"agent-{self.agents}"

    def agent_stops(self, agent: str, agent_id: str, message: str = "done") -> None:
        self.hook(
            "SubagentStop",
            agent,
            agent_id,
            last_assistant_message=message,
            agent_transcript_path=str(transcript(self.tmp / f"{agent_id}.jsonl")),
        )

    def stage(self, name: str, message: str = "done", *, hooked: bool = True) -> str:
        """Begin a stage, let its agent run (as the hooks see it) and end the stage."""
        prompt = self.tool("begin", name)
        if hooked:
            self.agent_stops(AGENT_OF[name], self.agent_starts(AGENT_OF[name]), message)
        self.tool("end", name)
        return prompt

    def start(self, slug: str = "add-note", intent: str = "Add a note to the docs.\n") -> str:
        self.run = self.tool("new", "--slug", slug, stdin=intent).strip().splitlines()[-1]
        return self.run

    @property
    def folder(self) -> Path:
        return self.tree / "factory/runs" / self.run

    def record(self) -> dict[str, object]:
        return json.loads((self.folder / "run.json").read_text())

    def spec(self, paths: tuple[str, ...] = ("docs/",)) -> None:
        self.tool("begin", "spec")
        write(self.tree, f"factory/runs/{self.run}/spec.md", spec_text(self.run, list(paths)))
        self.tool("end", "spec")
        self.tool("check-spec")
        self.tool("commit", "add the spec")

    def work(self, path: str = "docs/note.md", text: str = "A note.\n") -> None:
        """What a builder does: change a file and commit it."""
        write(self.tree, path, text)
        git(self.tree, "add", "--", path)
        git(self.tree, "commit", "--quiet", "-m", f"change {path}")

    def build(self, path: str = "docs/note.md", text: str = "A note.\n") -> str:
        prompt = self.tool("begin", "build")
        agent_id = self.agent_starts("builder")
        self.work(path, text)
        self.agent_stops("builder", agent_id)
        self.tool("end", "build")
        return prompt

    def verify(self, message: str = PASS, *, hooked: bool = True) -> str:
        self.stage("verify", message, hooked=hooked)
        out = self.tool("record-verify", stdin="" if hooked else message)
        self.tool("commit", "gates and verification")
        return out

    def github(self, *, checks: list[dict[str, object]] | None = None, **pull: object) -> None:
        branch = f"factory/{self.run}"
        found: dict[str, object] = {
            "number": 7,
            "state": "open",
            "html_url": "https://github.com/owner/name/pull/7",
            "head": {"ref": branch, "sha": "@HEAD", "repo": {"full_name": "owner/name"}},
            "base": {"ref": "main"},
        }
        found.update(pull)
        runs = green() if checks is None else checks
        self.store.write_text(
            json.dumps(
                {
                    f"GET repos/owner/name/pulls?state=open&head=owner:{branch}&per_page=100": [],
                    "POST repos/owner/name/pulls": found,
                    "GET repos/owner/name/pulls/7": found,
                    "GET repos/owner/name/commits/@HEAD/check-runs?per_page=100&page=1": {
                        "total_count": len(runs),
                        "check_runs": runs,
                    },
                    "GET repos/owner/name/commits/@HEAD/status?per_page=100": {
                        "state": "pending",
                        "total_count": 0,
                        "statuses": [],
                    },
                }
            )
        )

    def publish(self, *, checks: list[dict[str, object]] | None = None) -> str:
        self.github(checks=checks)
        self.tool("publish")
        return self.tool("checks", "--wait", "0")

    def decide(self, message: str = MERGE, *, hooked: bool = True) -> str:
        self.stage("approve", message, hooked=hooked)
        return self.tool("record-decision", stdin="" if hooked else message)

    def up_to_the_decision(self) -> None:
        """Everything of round 1 before the approver, with nothing in the way of a merge."""
        self.start()
        self.spec()
        self.build()
        self.tool("gates")
        self.verify()
        self.publish()


@pytest.fixture
def factory(tree: Path, tmp_path: Path) -> Factory:
    return Factory(tree, tmp_path)


# --------------------------------------------------------------------------- one run, end to end


def test_a_run_in_the_skills_own_order_ends_accepted(tree: Path, tmp_path: Path) -> None:
    """Every command in the order `.claude/skills/factory/SKILL.md` gives them, with the
    price gate on its whole grid."""
    factory = Factory(tree, tmp_path, full_grid=True)
    assert "ok" in factory.tool("preflight")
    run = factory.start()
    assert git(tree, "rev-parse", "--abbrev-ref", "HEAD") == f"factory/{run}"
    assert "Add a note to the docs." in (factory.folder / "intent.md").read_text()
    assert f"Factory-Run: {run}" in git(tree, "log", "-1", "--format=%B")

    prompt = factory.tool("begin", "spec")
    assert f"Write the spec for factory run {run}." in prompt
    write(tree, f"factory/runs/{run}/spec.md", spec_text(run, ["docs/"]))
    factory.tool("end", "spec")
    assert "ok" in factory.tool("check-spec")
    factory.tool("commit", "add the spec")

    # The builder commits its work and leaves a clean tree; only then does the stage end.
    factory.build()
    assert git(tree, "status", "--porcelain") == "M factory/runs/" + run + "/run.json"

    out = factory.tool("gates")
    for gate in ("scope", "risk", "price"):
        assert f"[PASS] {gate}" in out
    assert git(tree, "status", "--porcelain", "--", ".", ":(exclude)factory/runs") == ""
    diff = (tree / f"factory/.work/{run}/round-1.diff").read_text()
    assert "docs/note.md" in diff
    assert "spec.md" not in diff

    verify_prompt = factory.tool("begin", "verify")
    assert f"Diff: factory/.work/{run}/round-1.diff" in verify_prompt
    factory.agent_stops("verifier", factory.agent_starts("verifier"), PASS)
    factory.tool("end", "verify")
    assert factory.tool("record-verify").strip() == "verdict recorded: pass"
    assert "nothing else" in (factory.folder / "verify.md").read_text()
    factory.tool("commit", "gates and verification")

    factory.github()
    assert "pull request: {'number': 7" in factory.tool("publish")
    assert git(tree, "rev-parse", "HEAD") == git(factory.origin, "rev-parse", f"factory/{run}")
    assert "checks: all green" in factory.tool("checks", "--wait", "0")

    factory.tool("begin", "approve")
    inputs = (tree / f"factory/.work/{run}/decision-input.md").read_text()
    assert "- Verifier's verdict: pass" in inputs
    assert "- `merge` stands as things are." in inputs
    factory.agent_stops("approver", factory.agent_starts("approver"), MERGE)
    factory.tool("end", "approve")
    assert factory.tool("record-decision").strip() == "decision recorded: merge"
    reviewed = git(tree, "rev-parse", "HEAD")
    out = factory.tool("finish")
    assert f"run {run} closed: accepted" in out
    assert "the final record was pushed" in out

    data = factory.record()
    assert validate_run(data) == []
    assert (data["outcome"], data["rounds"], data["returns"], data["risk"]) == (
        "accepted",
        1,
        0,
        "low",
    )
    # The record names the commit that was reviewed; the commit that holds the record
    # comes after it and changes only the run folder.
    assert data["reviewed"]["commit"] == reviewed  # type: ignore[index]
    assert (
        git(tree, "diff", "--name-only", reviewed, "HEAD")
        == f"factory/runs/{run}/decision.md\nfactory/runs/{run}/run.json"
    )
    assert git(tree, "rev-parse", "HEAD") == git(factory.origin, "rev-parse", f"factory/{run}")
    impls = {
        entry["impl"] for key in ("gates", "verify", "checks", "decisions") for entry in data[key]
    }  # type: ignore[union-attr,index]
    assert impls == {data["reviewed"]["impl"]}  # type: ignore[index]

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
    assert "well-formed" in factory.tool("validate")
    # Only the builder's commit touches anything outside the run folder.
    subjects = git(tree, "log", "--format=%s", "main..HEAD").splitlines()
    assert [s for s in subjects if not s.startswith(f"factory({run}): ")] == ["change docs/note.md"]


# --------------------------------------------------------------------------- evidence and commits


def test_evidence_taken_before_a_change_does_not_carry_a_merge(factory: Factory) -> None:
    factory.up_to_the_decision()
    factory.work("docs/later.md", "Added after the gates, the verdict and the checks.\n")
    out = factory.decide()
    assert "decision recorded: escalate (proposed: merge)" in out
    text = (factory.folder / "decision.md").read_text()
    for what in ("gate results", "verdict", "checks"):
        assert f"The {what} of this round were taken for another state of the work." in text
    assert "closed: escalated" in factory.tool("finish")


def test_a_change_after_the_decision_withdraws_the_acceptance(factory: Factory) -> None:
    """The review's case: gates, verdict and checks pass, `merge` is recorded, and then
    a protected file is committed."""
    factory.up_to_the_decision()
    assert "decision recorded: merge" in factory.decide()
    factory.work("CLAUDE.md", "Rewritten after the decision.\n")
    out = factory.tool("finish")
    assert "closed: escalated" in out
    data = factory.record()
    assert (data["outcome"], data["reviewed"]) == ("escalated", None)
    assert [entry["recorded"] for entry in data["decisions"]] == ["merge", "escalate"]  # type: ignore[union-attr,index]
    assert validate_run(data) == []
    assert data["decisions"][0]["withdrawn_at"]  # type: ignore[index]
    assert "The acceptance no longer holds" in (factory.folder / "decision.md").read_text()


def test_uncommitted_work_at_the_end_withdraws_the_acceptance(factory: Factory) -> None:
    factory.up_to_the_decision()
    factory.decide()
    write(factory.tree, "docs/not-committed.md", "x\n")
    assert "closed: escalated" in factory.tool("finish")
    assert "not committed" in (factory.folder / "decision.md").read_text()


# --------------------------------------------------------------------------- who said it


@pytest.mark.parametrize("unhooked", ["verify", "approve"])
def test_a_result_handed_over_by_the_orchestrator_is_recorded_and_does_not_count(
    factory: Factory, unhooked: str
) -> None:
    """The review's case: no hook record, and the first lines typed on standard input."""
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    out = factory.verify(hooked=unhooked != "verify")
    assert ("does not count" in out) is (unhooked == "verify")
    factory.publish()
    out = factory.decide(hooked=unhooked != "approve")
    assert "decision recorded: escalate (proposed: merge)" in out
    text = (factory.folder / "decision.md").read_text()
    who = "verifier's verdict" if unhooked == "verify" else "approver's message"
    assert f"The {who} was not captured by the stage hook" in text
    name = "verify.md" if unhooked == "verify" else "decision.md"
    assert "passed on by the orchestrator" in (factory.folder / name).read_text()


def test_a_verdict_or_a_decision_needs_its_stage(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    assert "is not the stage that just ended" in factory.tool("record-verify", stdin=PASS, expect=1)
    assert "is not the stage that just ended" in factory.tool(
        "record-decision", stdin=MERGE, expect=1
    )
    assert "record the verifier's verdict first" in factory.tool("begin", "approve", expect=1)
    factory.tool("begin", "verify")
    assert "has not ended" in factory.tool("record-verify", stdin=PASS, expect=1)
    factory.tool("end", "verify")
    assert "nothing was passed on standard input" in factory.tool("record-verify", expect=1)


def test_only_one_agent_that_ran_inside_the_stage_is_its_result(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    # A verifier that started before its stage was begun, and one that stops after it ended.
    early = factory.agent_starts("verifier")
    factory.tool("begin", "verify")
    factory.agent_stops("verifier", early, PASS)
    late = factory.agent_starts("verifier")
    factory.tool("end", "verify")
    factory.agent_stops("verifier", late, PASS)
    stage = factory.record()["stages"][-1]  # type: ignore[index]
    assert (stage["agents_captured"], stage["result"]) == (0, "no hook record of this stage")
    assert "does not count" in factory.tool("record-verify", stdin=PASS)
    assert factory.record()["verify"][-1]["eligible"] is False  # type: ignore[index]


def test_two_agents_in_one_stage_leave_no_result(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    factory.tool("begin", "verify")
    factory.agent_stops("verifier", factory.agent_starts("verifier"), "VERDICT: fail\n\nNo.")
    factory.agent_stops("verifier", factory.agent_starts("verifier"), PASS)
    factory.tool("end", "verify")
    stage = factory.record()["stages"][-1]  # type: ignore[index]
    assert stage["agents_captured"] == 2
    assert "none is taken as its result" in stage["result"]
    assert stage["tokens"]["requests"] == 4


# --------------------------------------------------------------------------- the checks


def test_the_checks_count_only_as_the_required_ones_on_the_pull_requests_head(
    factory: Factory,
) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    factory.verify()
    assert "no pull request yet" in factory.tool("checks", "--wait", "0", expect=1)

    # The review's case: one unrelated, skipped check.
    out = factory.publish(checks=green(("unrelated",), conclusion="skipped"))
    assert "checks: not all green, or not finished" in out
    assert "missing: " + ", ".join(REQUIRED) in out
    assert factory.record()["checks"][-1]["passed"] is False  # type: ignore[index]

    # A list GitHub cut short is not a finished list.
    store = json.loads(factory.store.read_text())
    key = "GET repos/owner/name/commits/@HEAD/check-runs?per_page=100&page=1"
    store[key] = {"total_count": 101, "check_runs": green()}
    factory.store.write_text(json.dumps(store))
    assert "not all green, or not finished" in factory.tool("checks", "--wait", "0")
    assert factory.record()["checks"][-1]["complete_list"] is False  # type: ignore[index]

    # The pull request moved on: its head is no longer the local commit.
    factory.github(
        head={"ref": f"factory/{factory.run}", "sha": "c" * 40, "repo": {"full_name": "owner/name"}}
    )
    assert "not at the local commit" in factory.tool("checks", "--wait", "0", expect=1)

    factory.github()
    assert "checks: all green" in factory.tool("checks", "--wait", "0")
    write(factory.tree, "docs/not-committed.md", "x\n")
    assert "uncommitted work" in factory.tool("checks", "--wait", "0", expect=1)


# --------------------------------------------------------------------------- final is final


def test_nothing_is_recorded_after_a_final_decision(factory: Factory) -> None:
    factory.up_to_the_decision()
    assert "decision recorded: merge" in factory.decide()
    for command in (
        ["record-decision"],
        ["record-verify"],
        ["begin", "build"],
        ["gates"],
        ["checks", "--wait", "0"],
        ["publish"],
        ["escalate", "stage-failed"],
        ["check-spec"],
    ):
        out = factory.tool(*command, stdin="VERDICT: fail\n", expect=1)
        assert "already has its outcome (accepted)" in out, command
    assert "closed: accepted" in factory.tool("finish")
    assert validate_run(factory.record()) == []


def test_a_returned_change_starts_another_round_with_the_findings(factory: Factory) -> None:
    factory.start()
    factory.spec()
    run = factory.run
    factory.build()
    factory.tool("gates")
    assert "verdict recorded: fail" in factory.verify(
        "VERDICT: fail\n\nThe note is missing a title."
    )
    factory.publish()
    assert "decision recorded: return" in factory.decide("DECISION: return\n\nFix the title.")
    data = factory.record()
    assert (data["returns"], data["outcome"]) == (1, None)
    assert "no outcome yet" in factory.tool("finish", expect=1)
    # Round 1 is closed: its stages are not run a second time, and nothing of it is
    # carried into round 2.
    assert "is not the stage that just ended" in factory.tool(
        "record-decision", stdin=MERGE, expect=1
    )
    factory.tool("commit", "decision")

    prompt = factory.build("docs/note.md", "# A note\n\nWith a title.\n")
    assert "round 2" in prompt
    assert f"Findings to address: factory/runs/{run}/verify.md (round 1)" in prompt
    assert "already had its build stage" in factory.tool("begin", "build", expect=1)
    factory.tool("gates")
    factory.verify()
    factory.publish()
    assert "decision recorded: merge" in factory.decide()
    assert "closed: accepted" in factory.tool("finish")
    data = factory.record()
    assert (data["rounds"], data["returns"], data["outcome"]) == (2, 1, "accepted")
    assert [entry["recorded"] for entry in data["decisions"]] == ["return", "merge"]  # type: ignore[union-attr,index]
    assert validate_run(data) == []


def test_a_change_that_needs_a_person_is_not_returned_to_the_builder(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    factory.verify("VERDICT: escalate\n\nThe spec and the intent disagree.")
    factory.publish()
    assert "decision recorded: escalate (proposed: return)" in factory.decide("DECISION: return")
    assert "a person looks at it" in (factory.folder / "decision.md").read_text()


# --------------------------------------------------------------------------- the gates


def test_the_gates_commit_the_tools_records_and_refuse_other_uncommitted_work(
    factory: Factory,
) -> None:
    factory.start()
    factory.spec()
    assert "has no build yet" in factory.tool("gates", expect=1)
    factory.build()
    write(factory.tree, "docs/left-over.md", "not committed\n")
    out = factory.tool("gates", expect=1)
    assert "commit the work first" in out
    assert "docs/left-over.md" in out
    (factory.tree / "docs/left-over.md").unlink()
    factory.tool("gates")
    assert f"factory({factory.run}): record the build of round 1" in git(
        factory.tree, "log", "--format=%s"
    )


def test_a_gate_run_that_fails_leaves_a_failure_not_the_earlier_result(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.build()
    assert "[PASS] scope" in factory.tool("gates")
    # Now the gate code itself no longer starts, so it writes no result at all.
    factory.work("factory/gates/report.py", "def broken(:\n")
    out = factory.tool("gates", expect=1)
    assert "the gates wrote no result" in out
    first, second = factory.record()["gates"]  # type: ignore[misc]
    assert first["gates"]["scope"]["status"] == "pass"
    assert (second["gates"], second["error"]) == (None, "the gates wrote no result")
    assert first["invocation"], second["invocation"] == (1, 2)
    # The failure is this round's result now: the verifier is not started on it.
    assert "run 'gates' first" in factory.tool("begin", "verify", expect=1)


def test_the_verifier_reads_the_diff_of_what_is_committed(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    factory.work("docs/after.md", "Committed after the gates wrote the diff.\n")
    assert "run 'gates' again" in factory.tool("begin", "verify", expect=1)
    factory.tool("gates")
    factory.tool("begin", "verify")
    factory.work("docs/during.md", "Committed while the verifier was reading.\n")
    factory.agent_stops("verifier", factory.agent_starts("verifier"), PASS)
    factory.tool("end", "verify")
    out = factory.tool("record-verify", expect=1)
    assert "read something else than what is committed" in out
    factory.tool("escalate", "stage-failed")
    assert "closed: escalated" in factory.tool("finish")


# --------------------------------------------------------------------------- publishing


def test_a_run_does_not_start_from_a_base_it_could_not_fetch(factory: Factory) -> None:
    factory.connect(factory.tmp / "nowhere.git")
    out = factory.tool("new", "--slug", "x", stdin="intent", expect=1)
    assert "could not be fetched from origin" in out
    assert git(factory.tree, "rev-parse", "--abbrev-ref", "HEAD") == "main"


@pytest.mark.parametrize(
    ("pull", "problem"),
    [
        ({"base": {"ref": "release"}}, "its base is not main"),
        ({"state": "closed"}, "it is not open"),
        (
            {"head": {"ref": "factory/other", "sha": "@HEAD", "repo": {"full_name": "owner/name"}}},
            "its head is not the branch",
        ),
        (
            {"head": {"ref": "RUN", "sha": "@HEAD", "repo": {"full_name": "fork/name"}}},
            "its head is not the branch",
        ),
        (
            {"head": {"ref": "RUN", "sha": "c" * 40, "repo": {"full_name": "owner/name"}}},
            "its head is not the local commit",
        ),
    ],
)
def test_publishing_refuses_a_pull_request_that_is_not_this_runs(
    factory: Factory, pull: dict[str, object], problem: str
) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    factory.verify()
    text = json.dumps(pull).replace("RUN", f"factory/{factory.run}")
    factory.github(**json.loads(text))
    out = factory.tool("publish", expect=1)
    assert problem in out
    assert factory.record()["pull_request"] is None


def test_a_recorded_pull_request_is_checked_again_each_time(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.build()
    factory.tool("gates")
    factory.verify()
    factory.publish()
    factory.github(state="closed")
    assert "it is not open" in factory.tool("publish", expect=1)
    asked = [
        json.loads(line)["key"] for line in Path(f"{factory.store}.log").read_text().splitlines()
    ]
    assert asked.count("POST repos/owner/name/pulls") == 1


def test_finish_keeps_the_run_open_until_the_final_record_reached_origin(factory: Factory) -> None:
    factory.up_to_the_decision()
    factory.decide()
    factory.connect(factory.tmp / "nowhere.git")
    out = factory.tool("finish", expect=1)
    assert "did not reach origin" in out
    assert (factory.tree / "factory/.work/active.json").exists()
    factory.connect()
    out = factory.tool("finish")
    assert "closed: accepted" in out
    assert "the final record was pushed" in out
    assert git(factory.tree, "rev-parse", "HEAD") == git(
        factory.origin, "rev-parse", f"factory/{factory.run}"
    )
    assert not (factory.tree / "factory/.work/active.json").exists()


def test_an_escalation_before_publishing_says_that_its_record_is_local(factory: Factory) -> None:
    run = factory.start("raise-a-rate")
    factory.tool("begin", "spec")
    write(
        factory.tree,
        f"factory/runs/{run}/spec.md",
        spec_text(run, ["data/seed/products.yaml"], price_change=True),
    )
    factory.tool("end", "spec")
    out = factory.tool("check-spec", expect=records.EXIT_ESCALATE)
    assert "ESCALATE" in out
    assert "data/seed/" in out
    assert "declares a price change" in out
    assert "needs a person" in factory.tool("begin", "build", expect=1)
    factory.tool("commit", "add the spec")
    factory.tool("escalate", "spec-high-risk")
    out = factory.tool("finish")
    assert "closed: escalated" in out
    assert f"its record is on the local branch factory/{run} only" in out
    data = factory.record()
    assert (data["outcome"], data["rounds"]) == ("escalated", 0)
    assert data["spec"]["high_risk_paths"] == ["data/seed/"]  # type: ignore[index]
    assert "does not build such a change" in (factory.folder / "decision.md").read_text()
    assert validate_run(data) == []


# --------------------------------------------------------------------------- public records

MADE_UP = "someone" + "@" + "mail.invalid"


@pytest.mark.parametrize(
    "intent",
    [
        f"Please mail me at {MADE_UP} when done.",
        "Book a slot at " + "calendly" + ".com/someone first.",
        "Use the key " + "ghp" + "_" + "a" * 36 + " for the API.",
    ],
)
def test_an_intent_that_must_not_be_public_is_refused(factory: Factory, intent: str) -> None:
    out = factory.tool("new", "--slug", "x", stdin=intent, expect=records.EXIT_PUBLIC)
    assert "this repository is public" in out
    assert "mail.invalid" not in out
    assert "ghp" not in out
    assert git(factory.tree, "rev-parse", "--abbrev-ref", "HEAD") == "main"


def test_the_intent_file_is_an_ordinary_file_of_the_repository(factory: Factory) -> None:
    tree = factory.tree
    outside = factory.tmp / "outside.md"
    outside.write_text("An intent from somewhere else.\n")
    write(tree, ".env", "TOKEN=x\n")
    write(tree, ".gitignore", (tree / ".gitignore").read_text() + ".env\nintent-link.md\n")
    git(tree, "commit", "--quiet", "-am", "ignore local files")
    (tree / "intent-link.md").symlink_to(outside)
    for path in (
        str(outside),
        ".env",
        "intent-link.md",
        "../outside.md",
        "factory/.work/x",
        ".git/config",
    ):
        out = factory.tool("new", "--slug", "x", "--intent-file", path, expect=1)
        assert "must be an ordinary file of this repository" in out, path
    write(tree, "docs/intent.md", "Add a note to the docs.\n")
    git(tree, "add", "docs/intent.md")
    git(tree, "commit", "--quiet", "-m", "an intent")
    git(tree, "push", "--quiet", "origin", "main")
    out = factory.tool("new", "--slug", "x", "--intent-file", "docs/intent.md")
    factory.run = out.strip().splitlines()[-1]
    assert "Add a note to the docs." in (factory.folder / "intent.md").read_text()


def test_a_spec_that_must_not_be_public_is_never_committed(factory: Factory) -> None:
    run = factory.start()
    spec = f"factory/runs/{run}/spec.md"
    factory.tool("begin", "spec")
    write(factory.tree, spec, spec_text(run, ["docs/"]) + f"\nContact: {MADE_UP}\n")
    factory.tool("end", "spec")
    out = factory.tool("check-spec", expect=records.EXIT_PUBLIC)
    assert "the spec holds an e-mail address" in out
    refusal = factory.tree / f"factory/.work/{run}/spec-refused.txt"
    assert "an e-mail address" in refusal.read_text()
    assert "mail.invalid" not in refusal.read_text()
    # The commit is refused too, whatever the orchestrator does next.
    out = factory.tool("commit", "add the spec", expect=records.EXIT_PUBLIC)
    assert "spec.md: an e-mail address" in out
    assert git(factory.tree, "ls-files", "--", spec) == ""

    # The second attempt is pointed at the tool's refusal by its fixed prompt.
    prompt = factory.tool("begin", "spec")
    assert f"The record tool refused the first spec: factory/.work/{run}/spec-refused.txt" in prompt
    factory.tool("end", "spec")
    factory.tool("check-spec", expect=records.EXIT_PUBLIC)
    assert "had two attempts" in factory.tool("begin", "spec", expect=1)
    factory.tool("escalate", "spec-invalid")
    assert not (factory.tree / spec).exists()
    assert "closed: escalated" in factory.tool("finish")
    assert "was not kept" in (factory.folder / "decision.md").read_text()
    assert "mail.invalid" not in git(factory.tree, "log", "-p", "main..HEAD")


def test_a_run_folder_holds_only_its_five_files(factory: Factory) -> None:
    factory.start()
    write(factory.tree, f"factory/runs/{factory.run}/notes.txt", "scratch\n")
    out = factory.tool("commit", "add notes", expect=records.EXIT_PUBLIC)
    assert "notes.txt: a run folder holds only" in out


@pytest.mark.parametrize(
    "spec",
    [
        "no front matter",
        spec_text("20261201-0900-another-run", ["docs/"]),
    ],
)
def test_an_unusable_spec_is_refused(factory: Factory, spec: str) -> None:
    factory.start()
    write(factory.tree, f"factory/runs/{factory.run}/spec.md", spec)
    factory.tool("check-spec", expect=1)
    assert "no spec has passed" in factory.tool("begin", "build", expect=1)


def test_a_spec_changed_after_the_check_is_checked_again(factory: Factory) -> None:
    run = factory.start()
    factory.spec()
    write(
        factory.tree, f"factory/runs/{run}/spec.md", spec_text(run, ["docs/", "apps/web/src/chat/"])
    )
    assert "the spec changed after 'check-spec'" in factory.tool("begin", "build", expect=1)


# --------------------------------------------------------------------------- starting and stopping


def test_the_stop_file_refuses_to_start_and_to_continue(factory: Factory) -> None:
    tree = factory.tree
    write(tree, "factory/STOP", "stopped\n")
    assert "factory/STOP exists" in factory.tool("new", "--slug", "x", stdin="intent", expect=3)
    (tree / "factory/STOP").unlink()
    factory.start()
    write(tree, "factory/STOP", "stopped\n")
    for command in (["begin", "spec"], ["gates"], ["check-spec"], ["finish"], ["publish"]):
        assert "factory/STOP exists" in factory.tool(*command, expect=3)
    out = factory.tool("abort")
    assert "closed: stopped" in out
    assert "written but not committed" in out
    assert factory.record()["outcome"] == "stopped"


def test_a_run_does_not_start_in_a_dirty_tree_or_beside_another_run(factory: Factory) -> None:
    write(factory.tree, "docs/uncommitted.md", "x\n")
    assert "not clean" in factory.tool("new", "--slug", "x", stdin="i", expect=1)
    (factory.tree / "docs/uncommitted.md").unlink()
    factory.start()
    assert "still active" in factory.tool("preflight", expect=1)
    out = factory.tool("abort")
    assert "closed: stopped" in out
    assert validate_run(factory.record()) == []


# --------------------------------------------------------------------------- the stage hook


def test_the_stage_hook_ignores_other_agents_and_idle_time(factory: Factory) -> None:
    factory.hook("SubagentStart", "builder", "a1")
    assert not (factory.tree / "factory/.work").exists()
    run = factory.start()
    factory.hook("SubagentStart", "Explore", "a2")
    factory.hook("SubagentStart", "factory:builder", "../../a3")
    files = sorted(path.name for path in (factory.tree / f"factory/.work/{run}/agents").iterdir())
    assert files == ["______a3.json"]
    entry = json.loads((factory.tree / f"factory/.work/{run}/agents/______a3.json").read_text())
    assert entry["stage_id"] is None, "no build stage was begun, so the agent belongs to none"


def usage_of(factory: Factory, tmp_path: Path, **layout: object) -> dict[str, object]:
    sys.path.insert(0, str(factory.tree))
    from factory.hooks import stage as stage_hook

    return stage_hook.read_usage(transcript(tmp_path / "t.jsonl", **layout))


def test_token_counts_are_a_total_of_complete_usage_or_nothing(
    factory: Factory, tmp_path: Path
) -> None:
    whole = usage_of(factory, tmp_path)
    assert whole["tokens"] == {
        "requests": 2,
        "input_tokens": 6,
        "cache_creation_input_tokens": 200,
        "cache_read_input_tokens": 40,
        "output_tokens": 100,
    }
    # The review's case: a request with a message id and an empty usage object.
    for layout in (
        {"usage": {}},
        {"usage": None},
        {"usage": {"input_tokens": 3, "output_tokens": 40}},
        {
            "usage": {
                "input_tokens": -3,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
                "output_tokens": 1,
            }
        },
        {
            "usage": {
                "input_tokens": True,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
                "output_tokens": 1,
            }
        },
        {"extra": "not json\n"},
        {
            "extra": json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "id": "msg_2",
                        "usage": {
                            "input_tokens": 1,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "output_tokens": 1,
                        },
                    },
                }
            )
            + "\n"
        },
    ):
        partial = usage_of(factory, tmp_path, **layout)
        assert partial["tokens"] is None, layout
        assert "no total is given" in str(partial["note"]), layout
    missing = usage_of(factory, tmp_path)
    assert missing["tokens"] is not None
    (tmp_path / "t.jsonl").write_text(json.dumps({"type": "user", "message": {}}) + "\n")
    from factory.hooks import stage as stage_hook

    empty = stage_hook.read_usage(tmp_path / "t.jsonl")
    assert (empty["tokens"], empty["note"]) == (
        None,
        "The subagent transcript held no usage entries.",
    )
    assert stage_hook.read_usage(tmp_path / "absent.jsonl")["tokens"] is None


def test_a_stage_whose_usage_is_incomplete_records_no_token_count(factory: Factory) -> None:
    factory.start()
    factory.spec()
    factory.tool("begin", "build")
    agent_id = factory.agent_starts("builder")
    factory.work()
    factory.hook(
        "SubagentStop",
        "builder",
        agent_id,
        last_assistant_message="done",
        agent_transcript_path=str(transcript(factory.tmp / "partial.jsonl", usage={})),
    )
    factory.tool("end", "build")
    stage = factory.record()["stages"][-1]  # type: ignore[index]
    assert stage["tokens"] is None
    assert "no total is given" in stage["tokens_note"]
    assert stage["time_source"] == "SubagentStart and SubagentStop hooks"


# --------------------------------------------------------------------------- committed records


def test_validate_checks_the_folder_and_the_intent_behind_a_record(factory: Factory) -> None:
    factory.start()
    assert "well-formed" in factory.tool("validate")
    intent = factory.folder / "intent.md"
    intent.write_text(intent.read_text().replace("Add a note", "Raise the rates"))
    assert "intent.md is not the intent the record was made for" in factory.tool(
        "validate", expect=1
    )
    git(factory.tree, "checkout", "--", str(intent))
    write(factory.tree, f"factory/runs/{factory.run}/extra.py", "x = 1\n")
    assert "extra.py does not belong in a run folder" in factory.tool("validate", expect=1)
