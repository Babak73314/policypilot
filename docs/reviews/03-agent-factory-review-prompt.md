You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). Review the CODE AND CONFIGURATION of the "agent factory" in this repository. You are running as a Codex cloud task in a disposable container, with the repository checked out at branch `factory/phase-1-loop`. Today is 2026-12-16.

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the repository. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion. The gates (`python3 -m factory.gates`), the hook scripts and the record tool run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, never inside the checkout: to try the gates or the record tool end to end, copy the repository to `/tmp` first.
- If the API's dependencies are already installed (`apps/api/.venv` exists), you may also run `cd apps/api && uv run pytest ../../factory/tests -q`. Do not try to install anything.

## What was built, and by whom

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. On 15 and 16 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky.

The agent's own account of its work (the pull request descriptions, `factory/README.md`, the commit messages, the comments in the code) is a set of claims to test, not evidence. Look for what is wrong, not for confirmation.

There are two changes:

1. Pull request 1, open and not merged: this branch (head `a7548fe`) against `main` (`586c5a4`). If the clone has the history, `git diff 586c5a4 HEAD --stat` lists its 51 files and `git log --oneline 586c5a4..HEAD` its commits. If those commits are not in the clone, review the files under "Where to look" as they stand.
2. Pull request 2, already merged into `main` and from there into this branch: commits `4da2cc2` and `2bb7e9b` (`git show` them if they are in the clone). It upgrades `filelock` in `apps/api/uv.lock` and accepts four `orjson` advisories with reasons and a review date.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; `factory-anchor.yml` has never run on GitHub, because a `pull_request_target` workflow only takes effect once it is on the default branch; the record tool's `publish` and `checks` commands have never been executed. What exists is unit tests, static validation and one real CI run of `factory-gates.yml` on pull request 1.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and a reset of the label on a new push); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder.

The limits listed under "Limits" in `factory/README.md` are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

## Facts you may not be able to check

- Checked against the official Claude Code documentation on 2026-12-15, and the settings file was accepted by `claude doctor` (CLI 2.1.348): the subagent and skill front matter, the hook configuration in `.claude/settings.json` (`matcher`, exec-form `args`, `onFailure`, the `PreToolUse` deny output, the `SubagentStart` and `SubagentStop` inputs), the permission rule syntax including the `!` carve-out, `attribution.sessionUrl`, and the model aliases `sonnet`, `opus` and `haiku`. Do not flag these as wrong merely because they post-date your training data.
- NOT checked against documentation (it could not be reached): the GitHub behaviour the workflows rely on. In particular: which copy of a workflow file `pull_request_target` runs and what it checks out by default; that an event caused by the `GITHUB_TOKEN` starts no new workflow run; that `pull-requests: write` is enough to remove a label; the limits of the pull request files, commits and contents APIs. Treat these as assumptions, scrutinise the reasoning built on them, and say which of your findings depend on them.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented; it was taken from files that CLI version wrote.

## Where to look

- `CLAUDE.md`, `factory/README.md`, `.gitignore`
- `factory/policy.yaml`, `factory/templates/spec.md`
- `factory/gates/` (`subset_yaml.py`, `patterns.py`, `policy.py`, `spec.py`, `sources.py`, `scope.py`, `risk.py`, `price.py`, `price_snapshot.py`, `price_inputs.json`, `report.py`, `run.py`)
- `factory/hooks/guard.py`, `factory/hooks/stage.py`, `factory/state.py`
- `factory/records.py`, `factory/bin/run_record.py`
- `factory/tests/` and `factory/tests/fixtures/*.diff`
- `.claude/settings.json`, `.claude/agents/*.md`, `.claude/skills/factory/SKILL.md`
- `.github/workflows/factory-gates.yml`, `.github/workflows/factory-anchor.yml`, and the `security` job of `.github/workflows/ci.yml`
- `apps/api/pip-audit-ignore.txt`, the `filelock` entry of `apps/api/uv.lock`, the CI section of `docs/design/testing-and-evals.md`
- For context, unchanged by these pull requests: `apps/api/src/policypilot/domain/rating/`, `apps/api/src/policypilot/seed/`, `apps/api/src/policypilot/services/quoting.py` and `catalog.py`, `apps/api/tests/unit/rating/`

## What to look for

1. Gate bypasses: a change that should fail the scope, risk or price gate but passes or is skipped. Consider renames, letter case, symlinks, submodules, a path that shadows a protected module (a package directory beside a protected file, a new `conftest.py`, a `sitecustomize.py`), a new or badly named run folder, a spec edited or committed late, merge commits, more files or commits than the API lists, and any difference between what the git source and the API source report for the same change.
2. The reach of the price gate: which changes can alter a premium a customer sees without altering what `price_snapshot.py` prices (the quoting and catalog services, the seeding of rate tables into the database, formatting), and whether the policy and the documents account for that. Whether the two pricing runs are really isolated from each other and from the installed copy of the project.
3. Approval: every way the label could count when it should not (a label left over after a push, a label event for another label, a re-run of an old job, the first pull request, a race between the two workflows) and every way it could fail to count after a person did approve.
4. Workflows. In `factory-anchor.yml`: any path by which content a pull request controls is executed, checked out or interpolated into a command; the token permissions; the `needs` and `if` logic; pull requests from forks. In `factory-gates.yml`: what a pull request can change about its own judgement. In `ci.yml`: the shell of the `pip-audit` step (parsing of the exceptions file, the date comparison, failure modes).
5. The guard hook. For the file tools, whose rules are claimed to be exact: any path form that lets a factory agent edit a high-risk file or read a `.env` file. For shell commands: holes beyond the documented best-effort limit that would be cheap to close, and false blocks that would stop ordinary work (running tests, committing, reading). Whether failing closed can lock a person out, and how they recover.
6. The record tool: any sequence of commands, including out-of-order ones and the standard-input fallback in `final_message`, that records `merge` or an `accepted` outcome without passing gates, a verifier verdict of pass and green checks; state errors across rounds and returns; what a dishonest orchestrator could falsify in a record; wrong assumptions in `publish` and `checks` about git or the GitHub API, including checks that have not started yet.
7. Agents and skill: the tools each agent has against what it needs; whether text in an intent, a spec, a diff or a comment could steer an agent; whether the steps of `SKILL.md` match the record tool's commands, arguments and exit codes exactly; whether the orchestrator can skip a stage and still finish.
8. Tests that do not test what they claim, fixtures that could go stale without failing, and important paths with no test.
9. Statements in `CLAUDE.md`, `factory/README.md`, the workflow comments and the commit messages that the code does not bear out, and anything a public repository should not hold: secrets, contact details, names of people or companies.
10. The dependency change: whether the reasons given in `apps/api/pip-audit-ignore.txt` hold (trace from the lock file and the project's imports whether any code path of this project can call `orjson`), and whether the exception mechanism can hide an advisory it should not.

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. A pull request with no run folder skips the scope gate only; the risk and price gates still judge it.
B. A pull request cannot relax the risk policy for itself, by editing `factory/policy.yaml`, the gate code or a workflow.
C. `factory-anchor.yml` never executes, checks out or interpolates anything a pull request controls.
D. No sequence of record-tool commands records `merge` for a change that touches a high-risk path, shows a price difference, failed a gate, lacks a verifier verdict of pass or lacks green checks.
E. Through the Edit, Write and NotebookEdit tools, a factory agent cannot change a high-risk file, whatever form the path takes.
F. The strict YAML subset accepts no text that a full YAML 1.1 parser would read differently.
G. No time, token count, model name or cost in a run record is typed or estimated by a model.
H. The price gate fails, and never passes, when either side cannot be priced.
I. No code path of this project calls `orjson`, so the four accepted advisories do not apply to it as built.

## Output format

Return Markdown only. Start with a 3-5 sentence overall assessment. Then a numbered list of findings, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Then the section "Claims" with the nine verdicts, and last a short "Top 5 to fix" list referencing finding numbers.
