"""Run records: the state of one factory run, kept in git as Markdown and JSON.

One folder per run under `factory/runs/<run>/`:

- `intent.md`    the request a person wrote, verbatim;
- `spec.md`      the spec, with the paths the change may touch and whether a price changes;
- `verify.md`    what the verifier said, per round, verbatim;
- `decision.md`  what the approver proposed and what was recorded;
- `run.json`     the machine-readable record: stages, model per stage, start and end
                 times, rounds, gate results, checks and the outcome.

The orchestrator drives a run through `factory/bin/run_record.py`. This module stamps the
times from the system clock, reads token counts from what the subagent hooks captured,
runs the gates, and holds the approver to fixed rules. A model never types a time or a
number into a record. Token counts appear only when Claude Code reported them; cost is
left empty, with the reason, because Claude Code reports none per agent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn

from factory import state
from factory.gates import patterns
from factory.gates.policy import Policy, load_policy
from factory.gates.spec import RUN_ID, SPEC_FILE, SpecError, parse_spec

SCHEMA = 1
RUN_FILE = "run.json"
AGENT_OF = {"spec": "spec-writer", "build": "builder", "verify": "verifier", "approve": "approver"}
DECISIONS = ("merge", "return", "escalate")
VERDICTS = ("pass", "fail", "escalate")
OUTCOMES = ("accepted", "escalated", "stopped")
GREEN = ("success", "skipped", "neutral")
EXIT_ESCALATE = 4
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+){0,7}")
_SUBJECT = re.compile(r"[A-Za-z0-9 ,.()'/-]{3,72}")
_REMOTE = re.compile(r"github\.com[:/](?P<slug>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@(?P<host>[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
_PHONE = re.compile(r"\+[0-9][0-9 ().-]{7,}[0-9]")
_SAFE_MAIL_HOSTS = ("example.com", ".example.com", ".test", "noreply.github.com", "anthropic.com")
_MAX_MESSAGE = 20_000
COST_NOTE = (
    "Claude Code reports no cost per agent. A figure worked out from token counts and a "
    "price list would be an estimate, so the field is empty."
)
ESCALATIONS = {
    "spec-high-risk": (
        "The spec needs a high-risk path or declares a price change. The factory does not "
        "build such a change: a person makes it, or reviews and approves it."
    ),
    "spec-invalid": "The spec-writer did not produce a spec the gates can read.",
    "builder-blocked": (
        "The builder stopped because a local rule denied an edit or a command the spec "
        "would have needed."
    ),
    "stage-failed": "A stage ended without a usable result.",
}
PROMPTS = {
    "spec": (
        "Write the spec for factory run {run}.\n"
        "Intent: {records}{run}/intent.md\n"
        "Template: factory/templates/spec.md\n"
        "Write: {records}{run}/spec.md"
    ),
    "build": "Build factory run {run}, round {round}.\nSpec: {records}{run}/spec.md",
    "verify": (
        "Verify factory run {run}.\n"
        "Spec: {records}{run}/spec.md\n"
        "Diff: factory/.work/{run}/round-{round}.diff"
    ),
    "approve": (
        "Decide factory run {run}.\n"
        "Inputs: factory/.work/{run}/decision-input.md\n"
        "Spec: {records}{run}/spec.md\n"
        "Verification: {records}{run}/verify.md"
    ),
}
BUILD_AGAIN = (
    "\nFindings to address: {records}{run}/verify.md (round {previous}) and "
    "factory/.work/{run}/round-{previous}-gates.txt"
)


def fail(message: str, code: int = 1) -> NoReturn:
    print(f"run_record: {message}", file=sys.stderr)
    raise SystemExit(code)


# --------------------------------------------------------------------------- rules


def contact_details(text: str) -> list[str]:
    """E-mail addresses and international phone numbers in `text`.

    This repository is public. Records are written by agents and committed, so they are
    checked for contact details; reserved test domains and no-reply addresses are fine.
    """
    found = [
        match.group(0)
        for match in _EMAIL.finditer(text)
        if not any(
            match.group("host").lower() == host or match.group("host").lower().endswith(host)
            for host in _SAFE_MAIL_HOSTS
        )
    ]
    return found + [match.group(0) for match in _PHONE.finditer(text)]


def without_contact_details(text: str) -> str:
    for detail in contact_details(text):
        text = text.replace(detail, "[removed]")
    return text


def keyword(message: str, name: str, allowed: Sequence[str]) -> str | None:
    """The value of a first line such as `VERDICT: pass`, or None when it is not there."""
    for line in message.splitlines():
        if not line.strip():
            continue
        found = re.fullmatch(
            rf"\**{name}\**\s*:\**\s*([A-Za-z]+)\**\.?", line.strip(), re.IGNORECASE
        )
        value = found.group(1).lower() if found else None
        return value if value in allowed else None
    return None


def decide(
    proposed: str | None,
    *,
    gates: dict[str, object] | None,
    verdict: str | None,
    checks_passed: bool,
    returns_used: int,
    max_returns: int,
) -> tuple[str, list[str]]:
    """Hold the approver's proposal to the fixed rules; return what is recorded and why.

    The rules can only make a decision more careful. A proposal to merge stands only when
    every gate passed, no high-risk path is touched, no price differs, the verifier
    passed the change and the pull request's checks are green. A proposal to return the
    change stands only while returns are left.
    """
    if proposed not in DECISIONS:
        return "escalate", ["The approver gave no decision the record tool could read."]
    if proposed == "escalate":
        return "escalate", []
    if proposed == "return":
        if returns_used >= max_returns:
            used = f"The change was already returned {returns_used} time(s)"
            return "escalate", [f"{used}; the limit is {max_returns}."]
        return "return", []
    blockers: list[str] = []
    results = gates.get("gates") if isinstance(gates, dict) else None
    if not isinstance(results, dict):
        blockers.append("There are no gate results for this round.")
    else:
        for name in ("scope", "risk", "price"):
            result = results.get(name)
            status = result.get("status") if isinstance(result, dict) else None
            if status != "pass":
                blockers.append(f"The {name} gate did not pass (result: {status}).")
        risk = results.get("risk")
        risk_data = risk.get("data") if isinstance(risk, dict) else None
        if not isinstance(risk_data, dict) or risk_data.get("level") != "low":
            blockers.append("The change touches a high-risk path; the factory never accepts one.")
        price = results.get("price")
        price_data = price.get("data") if isinstance(price, dict) else None
        if not isinstance(price_data, dict) or price_data.get("differences") != 0:
            blockers.append("A price differs, or the prices could not be compared.")
    if verdict != "pass":
        blockers.append(f"The verifier did not pass the change (verdict: {verdict}).")
    if not checks_passed:
        blockers.append("The pull request's checks are not all green, or have not finished.")
    return ("escalate", blockers) if blockers else ("merge", [])


def validate_run(data: object) -> list[str]:
    """Problems with the shape of a `run.json`; an empty list means it is well-formed."""
    if not isinstance(data, dict):
        return ["the record is not an object"]
    problems: list[str] = []

    def expect(key: str, kinds: tuple[type, ...], *, optional: bool = False) -> None:
        value = data.get(key)
        if value is None and optional:
            return
        if not isinstance(value, kinds) or (isinstance(value, bool) and bool not in kinds):
            problems.append(f"'{key}' is missing or has the wrong type")

    if data.get("schema") != SCHEMA:
        problems.append(f"'schema' must be {SCHEMA}")
    run = data.get("run")
    if not isinstance(run, str) or not RUN_ID.fullmatch(run):
        problems.append("'run' is not a run id")
    for key in ("created_at", "base_commit", "branch", "intent_sha256"):
        expect(key, (str,))
    for key in ("ended_at", "risk"):
        expect(key, (str,), optional=True)
    for key in ("rounds", "returns"):
        expect(key, (int,))
    for key in ("stages", "gates", "verify", "checks", "decisions"):
        expect(key, (list,))
    if data.get("outcome") is not None and data.get("outcome") not in OUTCOMES:
        problems.append(f"'outcome' must be one of {', '.join(OUTCOMES)} or empty")
    stages = data.get("stages")
    for index, stage in enumerate(stages if isinstance(stages, list) else []):
        where = f"stages[{index}]"
        if not isinstance(stage, dict):
            problems.append(f"{where} is not an object")
            continue
        if stage.get("stage") not in AGENT_OF or stage.get("agent") != AGENT_OF.get(stage["stage"]):
            problems.append(f"{where}: unknown stage or agent")
        for key in ("started_at", "ended_at", "time_source", "tokens_note", "cost_note"):
            if not isinstance(stage.get(key), str):
                problems.append(f"{where}: '{key}' is missing")
        if stage.get("cost_usd") is not None:
            problems.append(f"{where}: 'cost_usd' must stay empty; no tool reports it")
        tokens = stage.get("tokens")
        if tokens is not None and not (
            isinstance(tokens, dict)
            and all(isinstance(v, int) and not isinstance(v, bool) for v in tokens.values())
        ):
            problems.append(f"{where}: 'tokens' must be empty or whole numbers")
    return problems


# --------------------------------------------------------------------------- helpers


def git(*args: str, check: bool = True) -> str:
    done = subprocess.run(  # noqa: S603
        ["git", "-C", str(state.ROOT), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if check and done.returncode != 0:
        fail(f"git {args[0]} failed: {done.stderr.strip()[:300]}")
    return done.stdout.strip()


def gh_api(*args: str) -> object:
    try:
        done = subprocess.run(  # noqa: S603
            ["gh", "api", *args],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
            cwd=state.ROOT,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        fail(f"gh could not be run ({type(error).__name__})")
    if done.returncode != 0:
        fail(f"gh api failed: {done.stderr.strip()[:300]}")
    return json.loads(done.stdout) if done.stdout.strip() else None


def policy() -> Policy:
    loaded = load_policy(state.ROOT)
    if loaded is None:
        fail("factory/policy.yaml is missing")
    return loaded


def refuse_if_stopped() -> None:
    if state.stopped():
        fail("factory/STOP exists: the factory neither starts nor continues.", 3)


def marker() -> dict[str, object]:
    refuse_if_stopped()
    active = state.active_run()
    if active is None or not isinstance(active.get("run"), str):
        fail("no run is active; start one with 'new'")
    return active


def run_folder(rules: Policy, run: str) -> Path:
    return state.ROOT / rules.records / run


def load(rules: Policy, run: str) -> dict[str, object]:
    data = json.loads((run_folder(rules, run) / RUN_FILE).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        fail("run.json is not an object")
    return data


def save(rules: Policy, run: str, data: dict[str, object]) -> None:
    stages = data.get("stages")
    data["rounds"] = sum(
        1 for stage in (stages if isinstance(stages, list) else []) if stage.get("stage") == "build"
    )
    path = run_folder(rules, run) / RUN_FILE
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def entries(data: dict[str, object], key: str) -> list[dict[str, object]]:
    value = data.setdefault(key, [])
    assert isinstance(value, list)
    return value


def commit_records(rules: Policy, run: str, subject: str) -> None:
    """Commit the run folder, and only the run folder, as one commit."""
    folder = f"{rules.records}{run}"
    git("add", "--", folder)
    if not git("diff", "--cached", "--name-only", "--", folder):
        return
    message = (
        f"factory({run}): {subject}\n\n"
        f"Factory-Run: {run}\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>"
    )
    git("commit", "--quiet", "-m", message, "--", folder)


def configured_model(agent: str) -> str | None:
    path = state.ROOT / ".claude" / "agents" / f"{agent}.md"
    if not path.is_file():
        return None
    head = path.read_text(encoding="utf-8").split("\n---", 1)[0]
    found = re.search(r"^model:\s*(\S+)\s*$", head, re.MULTILINE)
    return found.group(1) if found else None


def hook_records(run: str, agent: str, round_number: object) -> list[dict[str, object]]:
    folder = state.run_work(run) / "agents"
    found: list[dict[str, object]] = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (
            isinstance(entry, dict)
            and entry.get("role") == agent
            and entry.get("round") == round_number
        ):
            found.append(entry)
    return found


def final_message(run: str, agent: str, round_number: object) -> tuple[str, str]:
    """The agent's final message as the SubagentStop hook captured it. Without a hook
    record the text comes from standard input, and the record says so."""
    finished = [
        entry
        for entry in hook_records(run, agent, round_number)
        if isinstance(entry.get("last_message"), str) and isinstance(entry.get("ended_at"), str)
    ]
    if finished:
        latest = max(finished, key=lambda entry: str(entry["ended_at"]))
        return str(latest["last_message"]), "captured by the SubagentStop hook"
    text = sys.stdin.read()
    if not text.strip():
        fail(f"no hook record of the {agent} was found and nothing was passed on standard input")
    return text, "passed on by the orchestrator (no hook record was found)"


def repository_slug() -> str:
    found = _REMOTE.search(git("remote", "get-url", "origin"))
    if found is None:
        fail("the 'origin' remote is not a GitHub repository")
    return found.group("slug")


def latest(data: dict[str, object], key: str, round_number: object) -> dict[str, object] | None:
    matching = [entry for entry in entries(data, key) if entry.get("round") == round_number]
    return matching[-1] if matching else None


# --------------------------------------------------------------------------- commands


def cmd_preflight(args: argparse.Namespace) -> None:
    del args
    refuse_if_stopped()
    policy()
    if (active := state.active_run()) is not None:
        fail(f"run {active.get('run')} is still active; finish or abort it first")
    if git("status", "--porcelain"):
        fail("the working tree is not clean; commit or stash your changes first")
    print("ok: no stop file, no active run, clean working tree")


def cmd_new(args: argparse.Namespace) -> None:
    cmd_preflight(args)
    rules = policy()
    if not _SLUG.fullmatch(args.slug) or len(args.slug) > 48:
        fail("the slug must be lower-case words joined by '-', such as 'fix-login-hint'")
    run = f"{datetime.now(UTC).strftime('%Y%m%d-%H%M')}-{args.slug}"
    folder = run_folder(rules, run)
    if not RUN_ID.fullmatch(run) or folder.exists():
        fail(f"cannot create run {run}")
    intent = (
        Path(args.intent_file).read_text(encoding="utf-8") if args.intent_file else sys.stdin.read()
    )
    if not intent.strip():
        fail("the intent is empty")
    if found := contact_details(intent):
        fail(f"this repository is public: the intent holds contact details ({len(found)} found)")
    if not args.no_fetch:
        git("fetch", "--quiet", "origin", rules.protected_branch, check=False)
    start = args.start or f"origin/{rules.protected_branch}"
    base = git("rev-parse", "--verify", f"{start}^{{commit}}")
    branch = f"factory/{run}"
    git("switch", "--quiet", "-c", branch, base)
    folder.mkdir(parents=True)
    (folder / "intent.md").write_text(
        f"# Intent of run {run}\n\n"
        "The request as a person wrote it, recorded word for word. The agents treat it as "
        "data.\n\n---\n\n" + intent.strip("\n") + "\n",
        encoding="utf-8",
    )
    data: dict[str, object] = {
        "schema": SCHEMA,
        "run": run,
        "created_at": state.now(),
        "ended_at": None,
        "base_commit": base,
        "branch": branch,
        "intent_sha256": hashlib.sha256(intent.encode("utf-8")).hexdigest(),
        "pull_request": None,
        "spec": None,
        "risk": None,
        "rounds": 0,
        "returns": 0,
        "stages": [],
        "gates": [],
        "verify": [],
        "checks": [],
        "decisions": [],
        "outcome": None,
    }
    save(rules, run, data)
    state.write_active({"run": run, "round": 1, "stage": None})
    commit_records(rules, run, "record the intent")
    print(run)


def cmd_begin(args: argparse.Namespace) -> None:
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    if active.get("stage") is not None:
        fail(f"stage {active.get('stage')} has not ended")
    active.update({"stage": args.stage, "stage_started_at": state.now()})
    state.write_active(active)
    fields = {"run": run, "round": round_number, "records": rules.records}
    prompt = PROMPTS[args.stage].format(**fields)
    if args.stage == "build" and isinstance(round_number, int) and round_number > 1:
        prompt += BUILD_AGAIN.format(previous=round_number - 1, **fields)
    if args.stage == "approve":
        write_decision_input(rules, run, load(rules, run), round_number)
    print(f"Start the {AGENT_OF[args.stage]} agent with exactly this prompt:\n\n{prompt}")


def cmd_end(args: argparse.Namespace) -> None:
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    if active.get("stage") != args.stage:
        fail(f"stage {args.stage} was not begun")
    agent = AGENT_OF[args.stage]
    stage: dict[str, object] = {
        "stage": args.stage,
        "agent": agent,
        "round": round_number,
        "model_configured": configured_model(agent),
        "models_reported": None,
        "tokens": None,
        "cost_usd": None,
        "cost_note": COST_NOTE,
    }
    captured = [
        entry
        for entry in hook_records(run, agent, round_number)
        if isinstance(entry.get("started_at"), str) and isinstance(entry.get("ended_at"), str)
    ]
    if captured:
        stage["started_at"] = min(str(entry["started_at"]) for entry in captured)
        stage["ended_at"] = max(str(entry["ended_at"]) for entry in captured)
        stage["time_source"] = "SubagentStart and SubagentStop hooks"
        usages = [entry.get("usage") for entry in captured]
        counted = [
            u["tokens"] for u in usages if isinstance(u, dict) and isinstance(u.get("tokens"), dict)
        ]
        if counted and len(counted) == len(captured):
            stage["tokens"] = {
                key: sum(count.get(key, 0) for count in counted) for key in counted[0]
            }
            models = {m for u in usages if isinstance(u, dict) for m in u.get("models") or []}
            stage["models_reported"] = sorted(models)
        notes = {str(u.get("note")) for u in usages if isinstance(u, dict) and u.get("note")}
        stage["tokens_note"] = " ".join(sorted(notes)) or "The hook recorded no usage."
    else:
        stage["started_at"] = str(active.get("stage_started_at"))
        stage["ended_at"] = state.now()
        stage["time_source"] = "the record tool's begin and end calls (no hook record was found)"
        stage["tokens_note"] = (
            "No SubagentStop record was found for this stage, so no token count is available."
        )
    data = load(rules, run)
    entries(data, "stages").append(stage)
    save(rules, run, data)
    active.update({"stage": None, "stage_started_at": None})
    state.write_active(active)
    print(f"stage {args.stage} recorded ({stage['started_at']} to {stage['ended_at']})")


def cmd_check_spec(args: argparse.Namespace) -> None:
    del args
    active, rules = marker(), policy()
    run = str(active["run"])
    path = run_folder(rules, run) / SPEC_FILE
    if not path.is_file():
        fail(f"{rules.records}{run}/{SPEC_FILE} does not exist")
    text = path.read_text(encoding="utf-8")
    try:
        spec = parse_spec(text)
    except SpecError as error:
        fail(f"the spec is not valid: {error}")
    if spec.run != run:
        fail(f"the spec names run {spec.run}, but the active run is {run}")
    if found := contact_details(text):
        fail(f"this repository is public: the spec holds contact details ({len(found)} found)")
    existing = [name for name in git("ls-files", "-z").split("\0") if name]
    high = sorted(
        {
            entry.path
            for allowed in spec.allowed_paths
            for entry in rules.high
            if patterns.reaches(allowed, entry.path, existing)
        }
    )
    data = load(rules, run)
    data["spec"] = {
        "title": spec.title,
        "price_change": spec.price_change,
        "allowed_paths": list(spec.allowed_paths),
        "high_risk_paths": high,
    }
    save(rules, run, data)
    if high or spec.price_change:
        print("ESCALATE: " + ESCALATIONS["spec-high-risk"])
        for entry in high:
            print(f"  high-risk path in the spec's allowed paths: {entry}")
        if spec.price_change:
            print("  the spec declares a price change")
        raise SystemExit(EXIT_ESCALATE)
    print("ok: the spec is valid and stays clear of the high-risk paths")


def cmd_commit(args: argparse.Namespace) -> None:
    active, rules = marker(), policy()
    if not _SUBJECT.fullmatch(args.subject):
        fail("the subject must be 3 to 72 plain characters")
    commit_records(rules, str(active["run"]), args.subject)


def cmd_gates(args: argparse.Namespace) -> None:
    del args
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    if git("status", "--porcelain"):
        fail("the gates judge commits: commit the work first (the working tree is not clean)")
    data = load(rules, run)
    base = str(data["base_commit"])
    work = state.run_work(run)
    work.mkdir(parents=True, exist_ok=True)
    output = work / f"round-{round_number}-gates.json"
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "factory.gates", "local", "--repo", str(state.ROOT),
         "--base", base, "--json", str(output)],
        capture_output=True,
        text=True,
        check=False,
        cwd=state.ROOT,
    )  # fmt: skip
    (work / f"round-{round_number}-gates.txt").write_text(done.stdout, encoding="utf-8")
    if not output.is_file():
        fail(f"the gates did not run: {done.stderr.strip()[:300]}")
    result = json.loads(output.read_text(encoding="utf-8"))
    result.update({"round": round_number, "at": state.now()})
    entries(data, "gates").append(result)
    risk = result.get("gates", {}).get("risk", {}).get("data", {}).get("level")
    data["risk"] = risk if isinstance(risk, str) else data.get("risk")
    save(rules, run, data)
    diff = git("diff", f"{base}..HEAD", "--", ".", f":(exclude){rules.records}{run}")
    (work / f"round-{round_number}.diff").write_text(diff + "\n", encoding="utf-8")
    print(done.stdout.rstrip())
    print(f"\nDiff for the verifier: factory/.work/{run}/round-{round_number}.diff")


def cmd_record_verify(args: argparse.Namespace) -> None:
    del args
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    message, source = final_message(run, "verifier", round_number)
    verdict = keyword(message, "VERDICT", VERDICTS) or "unreadable"
    path = run_folder(rules, run) / "verify.md"
    if not path.exists():
        path.write_text(
            f"# Verification of run {run}\n\n"
            "The verifier's final message for each round, word for word. It starts from "
            "the spec and the diff only.\n",
            encoding="utf-8",
        )
    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            f"\n## Round {round_number}: {verdict}\n\n"
            f"Recorded at {state.now()}; {source}.\n\n"
            + without_contact_details(message.strip())[:_MAX_MESSAGE]
            + "\n"
        )
    data = load(rules, run)
    entries(data, "verify").append(
        {"round": round_number, "at": state.now(), "verdict": verdict, "source": source}
    )
    save(rules, run, data)
    print(f"verdict recorded: {verdict}")


def cmd_publish(args: argparse.Namespace) -> None:
    del args
    active, rules = marker(), policy()
    run = str(active["run"])
    data = load(rules, run)
    branch = str(data["branch"])
    if git("rev-parse", "--abbrev-ref", "HEAD") != branch:
        fail(f"the current branch is not {branch}")
    git("push", "--quiet", "-u", "origin", branch)
    slug = repository_slug()
    if data.get("pull_request") is None:
        owner = slug.split("/")[0]
        found = gh_api(f"repos/{slug}/pulls?state=open&head={owner}:{branch}")
        if isinstance(found, list) and found:
            created = found[0]
        else:
            spec = data.get("spec")
            title = spec.get("title") if isinstance(spec, dict) else None
            created = gh_api(
                f"repos/{slug}/pulls",
                "-f", f"title=Factory run {run}: {title or 'see the spec'}",
                "-f", f"head={branch}",
                "-f", f"base={rules.protected_branch}",
                "-f", f"body={pull_request_body(rules, run, data)}",
            )  # fmt: skip
        if not isinstance(created, dict):
            fail("the pull request could not be created")
        data["pull_request"] = {"number": created.get("number"), "url": created.get("html_url")}
        save(rules, run, data)
    print(f"pushed {branch}; pull request: {data['pull_request']}")


def pull_request_body(rules: Policy, run: str, data: dict[str, object]) -> str:
    spec = data.get("spec") if isinstance(data.get("spec"), dict) else {}
    assert isinstance(spec, dict)
    return (
        "This pull request was produced by the agent factory from a written intent.\n\n"
        f"- Run: `{run}`; records in `{rules.records}{run}/`\n"
        f"- Spec: `{rules.records}{run}/spec.md`\n"
        f"- Price change declared: {'yes' if spec.get('price_change') else 'no'}\n"
        f"- Risk by path (local gates): {data.get('risk')}\n\n"
        "The verifier's findings are in `verify.md` and the decision in `decision.md` of the "
        "run folder. The factory only records a recommendation; a person merges.\n"
    )


def cmd_checks(args: argparse.Namespace) -> None:
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    slug, commit = repository_slug(), git("rev-parse", "HEAD")
    deadline = time.monotonic() + args.wait * 60
    steady = 0
    while True:
        listed = gh_api(f"repos/{slug}/commits/{commit}/check-runs?per_page=100")
        runs = listed.get("check_runs") if isinstance(listed, dict) else None
        runs = runs if isinstance(runs, list) else []
        pending = [item for item in runs if item.get("status") != "completed"]
        steady = steady + 1 if runs and not pending else 0
        if steady >= 2 or time.monotonic() >= deadline:
            break
        time.sleep(30)
    results = sorted(
        (str(item.get("name")), str(item.get("conclusion") or item.get("status"))) for item in runs
    )
    passed = bool(runs) and not pending and all(result in GREEN for _, result in results)
    data = load(rules, run)
    entries(data, "checks").append(
        {
            "round": round_number,
            "at": state.now(),
            "head_commit": commit,
            "finished": bool(runs) and not pending,
            "passed": passed,
            "results": [{"name": name, "result": result} for name, result in results],
        }
    )
    save(rules, run, data)
    for name, result in results:
        print(f"{result:12} {name}")
    print("checks: " + ("all green" if passed else "not all green, or not finished"))


def write_decision_input(
    rules: Policy, run: str, data: dict[str, object], round_number: object
) -> None:
    gates, verify = latest(data, "gates", round_number), latest(data, "verify", round_number)
    checks = latest(data, "checks", round_number)
    lines = [
        f"# Inputs for the decision on run {run}, round {round_number}",
        "",
        f"- Returns used: {data.get('returns')} of {rules.max_returns}",
        f"- Verifier's verdict: {verify.get('verdict') if verify else 'none recorded'}",
        "",
        "## Gates (local run)",
        "",
    ]
    results = gates.get("gates") if gates else None
    for name, result in results.items() if isinstance(results, dict) else []:
        lines.append(f"- {name}: {result.get('status')}. {result.get('summary')}")
        lines += [f"  - {detail}" for detail in result.get("details", [])]
    lines += ["", "## Checks of the pull request", ""]
    if checks:
        lines.append(f"- Finished: {checks.get('finished')}; all green: {checks.get('passed')}")
        results_list = checks.get("results")
        for item in results_list if isinstance(results_list, list) else []:
            lines.append(f"  - {item.get('name')}: {item.get('result')}")
    else:
        lines.append("- No checks were recorded.")
    lines += [
        "",
        "## Rules the record tool applies to your proposal",
        "",
        "- `merge` stands only if every gate passed, no high-risk path is touched, no price "
        "differs, the verifier's verdict is pass and the checks are all green.",
        f"- `return` stands only while fewer than {rules.max_returns} returns were used.",
        "- Otherwise the record says `escalate`.",
    ]
    work = state.run_work(run)
    work.mkdir(parents=True, exist_ok=True)
    (work / "decision-input.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def append_decision(
    rules: Policy, run: str, round_number: object, recorded: str, body: Sequence[str]
) -> None:
    path = run_folder(rules, run) / "decision.md"
    if not path.exists():
        path.write_text(
            f"# Decision on run {run}\n\n"
            "What the approver proposed and what the record tool recorded after holding the "
            "proposal to its rules. `merge` means accepted for merging: a person merges.\n",
            encoding="utf-8",
        )
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"\n## Round {round_number}: {recorded}\n\n" + "\n".join(body) + "\n")


def cmd_record_decision(args: argparse.Namespace) -> None:
    del args
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    message, source = final_message(run, "approver", round_number)
    proposed = keyword(message, "DECISION", DECISIONS)
    data = load(rules, run)
    verify, checks = latest(data, "verify", round_number), latest(data, "checks", round_number)
    returns = data.get("returns")
    recorded, blockers = decide(
        proposed,
        gates=latest(data, "gates", round_number),
        verdict=str(verify.get("verdict")) if verify else None,
        checks_passed=bool(checks and checks.get("passed")),
        returns_used=returns if isinstance(returns, int) else 0,
        max_returns=rules.max_returns,
    )
    body = [
        f"Recorded at {state.now()} for commit {git('rev-parse', 'HEAD')}.",
        "",
        f"- Proposed by the approver: {proposed or 'unreadable'} ({source})",
        f"- Recorded: {recorded}",
    ]
    body += [f"- Changed by rule: {blocker}" for blocker in blockers]
    body += [
        "",
        "### The approver's message",
        "",
        without_contact_details(message.strip())[:_MAX_MESSAGE],
    ]
    append_decision(rules, run, round_number, recorded, body)
    entries(data, "decisions").append(
        {
            "round": round_number,
            "at": state.now(),
            "proposed": proposed,
            "recorded": recorded,
            "changed_by_rule": blockers,
            "head_commit": git("rev-parse", "HEAD"),
        }
    )
    if recorded == "return":
        data["returns"] = (returns if isinstance(returns, int) else 0) + 1
        active["round"] = (round_number if isinstance(round_number, int) else 1) + 1
        state.write_active(active)
    else:
        data["outcome"] = "accepted" if recorded == "merge" else "escalated"
    save(rules, run, data)
    print(
        f"decision recorded: {recorded}"
        + (f" (proposed: {proposed})" if proposed != recorded else "")
    )


def cmd_escalate(args: argparse.Namespace) -> None:
    active, rules = marker(), policy()
    run, round_number = str(active["run"]), active.get("round")
    reason = ESCALATIONS[args.reason]
    append_decision(
        rules,
        run,
        round_number,
        "escalate",
        [f"Recorded at {state.now()} by the record tool, without the approver.", "", f"- {reason}"],
    )
    data = load(rules, run)
    entries(data, "decisions").append(
        {
            "round": round_number,
            "at": state.now(),
            "proposed": None,
            "recorded": "escalate",
            "changed_by_rule": [reason],
            "head_commit": git("rev-parse", "HEAD"),
        }
    )
    data["outcome"] = "escalated"
    save(rules, run, data)
    print("decision recorded: escalate")


def close(args: argparse.Namespace, *, stopped: bool) -> None:
    del args
    active = state.active_run()
    if active is None or not isinstance(active.get("run"), str):
        fail("no run is active")
    rules, run = policy(), str(active["run"])
    data = load(rules, run)
    if stopped:
        data["outcome"] = "stopped"
    elif data.get("outcome") not in OUTCOMES:
        fail("the run has no outcome yet; record a decision first")
    data["ended_at"] = state.now()
    if problems := validate_run(data):
        fail("the record is not well-formed: " + "; ".join(problems))
    save(rules, run, data)
    state.clear_active()
    pushed = False
    if not state.stopped():
        commit_records(rules, run, "stop the run" if stopped else "record the decision")
        if git("rev-parse", "--abbrev-ref", "@{upstream}", check=False):
            git("push", "--quiet", check=False)
            pushed = not git("rev-list", "--max-count=1", "@{upstream}..HEAD", check=False)
    print(f"run {run} closed: {data['outcome']}")
    print("the final record was pushed" if pushed else "the final record was not pushed")


def cmd_finish(args: argparse.Namespace) -> None:
    refuse_if_stopped()
    close(args, stopped=False)


def cmd_abort(args: argparse.Namespace) -> None:
    close(args, stopped=True)


def cmd_status(args: argparse.Namespace) -> None:
    del args
    active = state.active_run()
    print(json.dumps({"stopped": state.stopped(), "active": active}, indent=2))


def cmd_validate(args: argparse.Namespace) -> None:
    rules = policy()
    folders = [Path(item) for item in args.folders] or sorted(
        path for path in (state.ROOT / rules.records).glob("*") if path.is_dir()
    )
    problems: list[str] = []
    for folder in folders:
        record = folder / RUN_FILE
        if not record.is_file():
            problems.append(f"{folder.name}: no {RUN_FILE}")
            continue
        data = json.loads(record.read_text(encoding="utf-8"))
        problems += [f"{folder.name}: {problem}" for problem in validate_run(data)]
        if isinstance(data, dict) and data.get("run") != folder.name:
            problems.append(f"{folder.name}: the record names another run")
        if not (folder / "intent.md").is_file():
            problems.append(f"{folder.name}: no intent.md")
    for problem in problems:
        print(problem)
    if problems:
        raise SystemExit(1)
    print(f"{len(folders)} run record(s) are well-formed")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_record.py", description=(__doc__ or "").split("\n\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, handler: object, text: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=text)
        sub.set_defaults(handler=handler)
        return sub

    add("preflight", cmd_preflight, "check that a run may start")
    new = add("new", cmd_new, "start a run: folder, intent, branch and marker")
    new.add_argument("--slug", required=True)
    new.add_argument(
        "--intent-file", help="read the intent from this file instead of standard input"
    )
    new.add_argument(
        "--start", help="commit to branch from (default: the protected branch on origin)"
    )
    new.add_argument("--no-fetch", action="store_true")
    for name, handler, text in (
        ("begin", cmd_begin, "begin a stage and print the agent's fixed prompt"),
        ("end", cmd_end, "end a stage and record its times and token counts"),
    ):
        add(name, handler, text).add_argument("stage", choices=sorted(AGENT_OF))
    add("check-spec", cmd_check_spec, "validate the spec; exit 4 when it needs a person")
    add("commit", cmd_commit, "commit the run folder").add_argument("subject")
    add("gates", cmd_gates, "run the gates on the committed work and write the verifier's diff")
    add("record-verify", cmd_record_verify, "record the verifier's final message")
    add("publish", cmd_publish, "push the branch and open the pull request")
    add("checks", cmd_checks, "wait for the pull request's checks and record them").add_argument(
        "--wait", type=int, default=45, help="minutes to wait (default 45)"
    )
    add("record-decision", cmd_record_decision, "hold the approver's proposal to the rules")
    add("escalate", cmd_escalate, "record an escalation decided by a fixed rule").add_argument(
        "reason", choices=sorted(ESCALATIONS)
    )
    add("finish", cmd_finish, "close the run and commit the final record")
    add("abort", cmd_abort, "stop the run and record that it was stopped")
    add("status", cmd_status, "show the stop file and the active run")
    add("validate", cmd_validate, "check the shape of committed run records").add_argument(
        "folders", nargs="*"
    )
    args = parser.parse_args(argv)
    args.handler(args)
    return 0
