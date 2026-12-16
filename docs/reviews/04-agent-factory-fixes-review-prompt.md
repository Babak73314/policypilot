You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the SECOND review of the "agent factory" in this repository. The first review found 24 problems; the same coding agent that wrote the code then changed it. Your job is to check those changes: whether each problem is really gone, and what the changes themselves got wrong. You are running as a Codex cloud task in a disposable container. Today is 2026-12-16.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `4f134c22a209854df0ee6c042c5c055decf589da` (short `4f134c2`).

Before anything else, find out which tree you have:

- In the checkout: `git rev-parse HEAD`.
- If the checkout is at another commit, look for an attached archive named `policypilot-phase1-4f134c2.tar.gz`. `gzip -dc <file> | git get-tar-commit-id` prints the commit it was made from. Extract it under `/tmp` and review that tree. It has no history, and it leaves out `docs/media` and `docs/images`.
- An attached `policypilot-phase1-4f134c2.bundle` holds the history: `git clone <file> /tmp/policypilot` gives a clone at that commit.
- If you have neither that commit nor one of those files, stop and say which commit you have. Do not review another commit instead.

Say in the first paragraph of your answer which tree you reviewed and how you identified it.

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the repository. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion, and you are encouraged to. The gates (`python3 -m factory.gates`), the hook scripts, the record tool (`factory/bin/run_record.py`) and `scripts/audit_exceptions.py` run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, never inside the checkout: to try the gates or the record tool end to end, copy the repository to `/tmp` first.
- If the API's dependencies are already installed (`apps/api/.venv` exists), you may also run `cd apps/api && uv run pytest ../../factory/tests -q` (621 tests, about three minutes) and `uv run pytest tests/unit/test_audit_exceptions.py -q`. Do not try to install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. On 15 and 16 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

An independent review of the first version (commit `a7548fe`) reported 24 findings. Its brief, its raw output and the author's triage are in the repository:

- `docs/reviews/03-agent-factory-review-prompt.md`
- `docs/reviews/03-agent-factory-review.md` ("Raw review output", then "Triage")

Ten commits followed, all by the same agent, within a few hours:

- `1adecb5` fix(factory): refuse empty YAML documents and a boolean policy version
- `7d3f95c` fix(factory): gates see submodules and symlinks, and verify what the API lists
- `a6fdc06` fix(factory): the price gate fails on any pricing error and checks what it ran
- `72ef07d` feat(factory): wider risk policy and a list of required checks
- `341d31b` fix(factory): approval counts only for the label's own event on the current head
- `5cb70c1` fix(factory): a recorded decision is tied to its evidence and to what is committed
- `642af7c` fix(factory): the guard judges links, roles and the exact prompt of the stage
- `d7f5d42` ci(security): check every accepted advisory before the audit uses it
- `da34c30` docs(factory): say what the gates reach, what a record rests on and what is unverified
- `4f134c2` docs(reviews): record the third independent review and its triage

With the history, `git diff a7548fe 4f134c2 --stat` and `git log a7548fe..4f134c2` show them. The record tool (`factory/records.py`) was largely rewritten; `factory/rules.py`, `factory/public.py`, `factory/gates/approval.py` and `scripts/audit_exceptions.py` are new.

Nobody but their author has read these changes. The triage table, the commit messages, the pull request description, `factory/README.md` and the comments in the code are a set of claims to test, not evidence. The author says 20 findings are fixed and 4 are partly fixed (7, 10, 15 and 16). Look for what is wrong, not for confirmation.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; `factory-anchor.yml` has never run on GitHub, because a `pull_request_target` workflow only takes effect once it is on the default branch; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. What exists is unit tests, static validation and real CI runs of `ci.yml` and `factory-gates.yml` on pull request 1.

## What you are asked to do

1. **Check the 24 findings.** For each one, read the original finding in the raw output, then try the input or the sequence of steps it describes against this tree. Say whether it is fixed, partly fixed, not fixed, or that you cannot tell. A regression test is not proof by its existence: read it and decide whether it would fail without the fix (where that is cheap, undo the fix in a copy under `/tmp` and run the test). For the four that the author calls partly fixed, say whether the remainder is described accurately and whether leaving it as a stated limit is defensible.
2. **Review what the fixes added, as new code.** Fixes written in a hurry introduce their own defects: new bypasses, state errors, rules that now block honest work, checks that can never pass, tests that cannot fail.
3. **Decide whether the loop can still work.** Follow `.claude/skills/factory/SKILL.md` step by step against the record tool's commands, arguments and exit codes, and say whether an honest run of a small, low-risk change can reach a recorded `merge`, or where it gets stuck.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder.

Added by the fixes, and also fixed: evidence is tied to a commit by a digest of every file except the run's own folder; a verdict or a proposal counts only when the SubagentStop hook captured it inside the stage the tool had begun; the policy lists the checks a pull request must show; the label counts only in the job that adding it started, for the commit it was added to; accepted advisories are listed in a text file with a reason, a pinned version and a review date.

The limits listed under "Limits" in `factory/README.md` are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

## Facts you may not be able to check

- Checked against the official Claude Code documentation on 2026-12-15, and the settings file was accepted by `claude doctor` (CLI 2.1.348): the subagent and skill front matter, the hook configuration in `.claude/settings.json` (`matcher`, exec-form `args`, `onFailure`, the `PreToolUse` deny output, the `SubagentStart` and `SubagentStop` inputs), the permission rule syntax including the `!` carve-out, `attribution.sessionUrl`, and the model aliases `sonnet`, `opus` and `haiku`. Do not flag these as wrong merely because they post-date your training data.
- NOT checked against documentation (it could not be reached), so treat each as an assumption, scrutinise the reasoning built on it, and say which of your findings depend on it:
  - which copy of a workflow file `pull_request_target` runs and what it checks out by default;
  - that an event caused by the `GITHUB_TOKEN` starts no new workflow run;
  - that `pull-requests: write` is enough to remove a label, and `pull-requests: read` enough to read a pull request's labels in a `pull_request` job, also for a pull request from a fork;
  - that the payload of an `opened`, `reopened` or `synchronize` event carries, as `pull_request.updated_at`, a time that is not later than the moment the head changed, and that the issue events API lists every `labeled` event with its `created_at`;
  - that a job of a `pull_request_target` workflow is listed among the check runs of the pull request's head commit, and that a workflow job's check run has `app.slug` equal to `github-actions`;
  - the limits of the pull request files, commits, contents, trees and check-runs APIs.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented; it was taken from files that CLI version wrote.

## Where to look

- `factory/records.py`, `factory/rules.py`, `factory/public.py`, `factory/state.py`, `factory/bin/run_record.py`
- `factory/hooks/guard.py`, `factory/hooks/stage.py`
- `factory/gates/` (`approval.py`, `run.py`, `sources.py`, `risk.py`, `scope.py`, `policy.py`, `patterns.py`, `spec.py`, `subset_yaml.py`, `price.py`, `price_snapshot.py`, `model.py`, `report.py`, `price_inputs.json`)
- `factory/policy.yaml`, `factory/templates/spec.md`
- `factory/tests/` (`test_records.py`, `test_rules.py`, `test_guard.py`, `test_approval.py`, `test_run.py`, `test_sources.py`, `test_price.py`, `test_path_gates.py`, `test_public.py`, `test_config.py`, `test_subset_yaml.py`, `conftest.py`) and `factory/tests/fixtures/*.diff`
- `.claude/settings.json`, `.claude/agents/*.md`, `.claude/skills/factory/SKILL.md`
- `.github/workflows/factory-gates.yml`, `.github/workflows/factory-anchor.yml`, and the `security` job of `.github/workflows/ci.yml`
- `scripts/audit_exceptions.py`, `apps/api/pip-audit-ignore.txt`, `apps/api/tests/unit/test_audit_exceptions.py`
- `CLAUDE.md`, `factory/README.md`, `docs/design/testing-and-evals.md` (the CI section), `docs/reviews/03-agent-factory-review.md`
- For context, unchanged: `apps/api/src/policypilot/domain/rating/`, `apps/api/src/policypilot/seed/`, `apps/api/src/policypilot/services/quoting.py` and `catalog.py`, `apps/api/src/policypilot/i18n/formatting.py`, `apps/api/tests/unit/rating/`

## What to look for

1. **The record tool and its rules.** Any sequence of commands that ends with an `accepted` outcome it should not: commands out of order, repeated, interrupted and resumed, across rounds and returns, with `finish` run twice, with a failed push in between, after `abort`. What the implementation digest covers and what it leaves out, and whether anything that matters can change without changing it. Whether the second check in `finish` and the "withdrawn" merge can be got around. What a dishonest orchestrator can still falsify: it can run shell commands of its own, so test whether the guard really keeps it from writing the files that make a verdict count (`factory/.work/<run>/agents/*.json`, `<stage id>.message`, `active.json`, `decision-input.md`, the gate result files) and from editing `run.json` before the tool commits it. Whether `validate` accepts a hand-written record that claims acceptance.
2. **The checks.** `judge_checks`, `check_runs` and `pull_request_problem`: the "latest run of a name" rule, the `app.slug` test, commit statuses, pagination and `total_count`, a required name that never appears, matrix or re-run jobs, a pull request from a fork, checks that belong to another workflow run of the same commit. Whether "all green" can be reached without the eight required checks really having passed on that commit, and whether it can ever be reached at all.
3. **Approval.** `approval.in_force`, `approval.is_stale`, `run_reset` and the two workflows: every interleaving of push, label, unlabel, another label and a re-run of an old job. Whether the reset can remove a label a person just added to the new head, or leave a stale one that still counts somewhere. What happens when the API cannot be read (which direction each path fails in). The read-only token that `factory-gates.yml` now passes to the gates step: who can read it, in particular in the bootstrap case where the gate code comes from the pull request, during the head's `uv sync`, and from the child process that prices the pull request's engine.
4. **The gates.** `patterns.reaches`, which replaced a prefix comparison in the spec check so that entries such as `**/conftest.py` do not make every spec escalate: can a spec now grant itself a protected file? The wildcard entries of the policy in both sources. The non-file kinds in `risk.py`. The snapshot's list of loaded files and its origin checks: can a file that affects a price run without being listed? The rule that a rate changes only under a new table version. The local check of the dependency lock. Anything in the anchor's new consistency checks that fails an honest pull request.
5. **The guard.** `names_env_file`, `has_second_name`, the role rules, `agent_rule` with the prompt kept in the marker, the `gh` word parsing, the writing options of read-only programs, `in_text` for wildcard entries. Run every command that `CLAUDE.md` documents as a check through the guard as the builder and say which are refused. Holes that would be cheap to close, beyond the documented best-effort limit for shell commands. Whether the stricter rules can lock a person out of their own repository, and how they recover.
6. **The stage hook.** How an agent is tied to a stage, what happens with two agents, a late stop, a resumed agent, an agent id that repeats; the all-or-nothing token total.
7. **The public-information check.** Things it should catch and does not that are cheap to add; things it catches that would stop an honest run (a spec with a date range, a verdict that quotes a diff line beginning with `+` and digits, a commit id, a URL of this repository); the difference between where it refuses and where it only redacts.
8. **The advisory exceptions.** `scripts/audit_exceptions.py` and the shell step that calls it: parsing, the word splitting of its output in bash, every exit path, which `python3` the runner has, the date logic, package name normalisation, a package locked at two versions. Whether the two tests about `orjson` and tracing hold what they say, and whether the rewritten rationale in `apps/api/pip-audit-ignore.txt` is now accurate.
9. **Tests.** Tests that cannot fail, tests that assert on a message instead of a behaviour, what the stand-in `gh` and the bare-repository `origin` hide, the small price grid used in the record tests, fixtures that could go stale without failing, and important paths with no test.
10. **Documents against code.** Statements in `CLAUDE.md`, `factory/README.md`, `SKILL.md`, the workflow comments, the commit messages and the triage of review 03 that the code does not bear out, including a triage row that says "fixed" where the fix is partial. Anything a public repository should not hold: secrets, contact details, names of people or companies.

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. No sequence of record-tool commands ends with an `accepted` outcome unless, for the implementation that is committed when the run is closed, all three gates passed on a low-risk change with no price difference, the verifier's verdict is pass, the approver proposed merge, and every required check succeeded.
B. Text passed to `record-verify` or `record-decision` on standard input is recorded and can never count toward a `merge`.
C. The `human-approved` label counts only in a job started by adding that label, while the label is still on the pull request and the head is the commit that event names. No push, no event about another label and no re-run of an older job makes it count.
D. The reset never removes a label that was added after the head change it reacts to, and when it cannot tell, it removes the label.
E. The price gate fails whenever either side cannot be priced completely, whatever the label and the spec say.
F. Every file of the tree that a pricing run executes is a high-risk path, or the gate fails.
G. A spec cannot pass `check-spec` while its `allowed_paths` cover an existing high-risk file or name a new one.
H. Through the Read, Edit, Write and NotebookEdit tools, a factory agent can neither read a `.env` file nor change a high-risk file, whether it is reached by its own path, through a symbolic link or through a hard link.
I. A factory agent cannot be started with any prompt other than the one the record tool printed for the stage and round that is begun.
J. The record tool commits no file of a run folder that `factory/public.py` matches, and `factory/README.md` describes accurately what that check covers and what it does not.
K. No advisory ID reaches `pip-audit` unless every entry of the exceptions file is valid, and the CI step fails on any error, including a missing file.
L. A token count in a run record is the total of complete usage entries, or it is empty.
M. `validate` accepts no `run.json` whose outcome is `accepted` without the evidence for it.
N. An honest run that follows `SKILL.md` step by step can reach a recorded `merge`, provided GitHub lists the required checks on the pull request's head.

## Output format

Return Markdown only. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: the findings of review 03": a table with one row per finding, 1 to 24, and the columns `#`, `Verdict` (fixed, partly fixed, not fixed, or cannot tell) and `Evidence` (what you ran or read, with file and line). Anything that is not simply fixed also becomes a finding in Part 2.

Then "Part 2: findings": a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub behaviour you could not check.

Then the section "Claims" with the fourteen verdicts, then a short "Top 5 to fix" list referencing finding numbers, and last one line: whether you would approve this commit for merging as it stands, or request changes.
