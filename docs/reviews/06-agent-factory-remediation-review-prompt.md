You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the FIFTH review of the "agent factory" in this repository. It checks the fixes made for the fourth review, before the owner decides whether to push them, approve the pull request and merge it. You are running as a Codex cloud task in a disposable container. Today is 2026-12-17.

Answer in English, in Markdown. The repository is written in English, and your answer will be recorded in it word for word.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `5f585fb55f2b539498e2709cadb338eb7dbd91d2` (short `5f585fb`).

This commit is NOT on GitHub yet. The branch there is still at `5884a3f`, the commit of the fourth review, so the checkout this task started with does not contain `5f585fb`. The commit reaches you as attached files:

- `policypilot-phase1-5f585fb.tar.gz` (required): a `git archive` of `5f585fb`, without `docs/media` and `docs/images`.
- `policypilot-phase1-5f585fb.bundle` (optional): a Git bundle with the whole history; it needs no other repository.

Set up the tree you review before anything else:

1. Find the attachments: `find / -name 'policypilot-phase1-5f585fb*' -not -path '/proc/*' 2>/dev/null`.
2. Check the archive: `gzip -dc <archive> | git get-tar-commit-id` must print `5f585fb55f2b539498e2709cadb338eb7dbd91d2`. If it prints anything else, stop and say so.
3. If the bundle is attached and `git bundle verify <bundle>` succeeds, run `git clone --quiet <bundle> /tmp/review`. You then have every commit: `git -C /tmp/review log --oneline 5884a3f..HEAD`.
4. Otherwise, put the archive's tree on top of your checkout's history. Your checkout (the directory the task started in) must contain `5884a3f`; check with `git cat-file -e '5884a3f^{commit}'`. Then:

       git clone --quiet --no-checkout <your checkout> /tmp/review
       git -C /tmp/review reset --quiet 5884a3f
       tar -xzf <archive> -C /tmp/review
       git -C /tmp/review add -A -- . ':(exclude)docs/media' ':(exclude)docs/images'

   `git -C /tmp/review diff --cached 5884a3f` is then the whole remediation (26 files, 3,814 lines added, 361 removed). The seven commits are not separate there; the table below says which commit made which change. Do not commit.
5. If your checkout does not contain `5884a3f` either, review the archive alone (`mkdir /tmp/review && tar -xzf <archive> -C /tmp/review && git -C /tmp/review init -q && git -C /tmp/review add -A`) and say that you had no history to compare with.
6. Review `/tmp/review` only. The checkout is an older commit: ignore it, except as the source of its history and its installed dependencies.

Say in the first paragraph of your answer which tree you reviewed and how you identified it (which of steps 3, 4 or 5 you used).

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the checkout. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion, and you are encouraged to. The gates (`python3 -m factory.gates`), the hook scripts, the record tool (`factory/bin/run_record.py`) and `scripts/audit_exceptions.py` run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, outside `/tmp/review`: to try the gates or the record tool end to end, copy `/tmp/review` first.
- To run the factory's tests, run them in `/tmp/review`, which is a Git repository (one test lists its tracked files). If the API's dependencies are installed in the checkout (`<your checkout>/apps/api/.venv` exists), run `cd /tmp/review/apps/api && PYTHONDONTWRITEBYTECODE=1 <your checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider`: 924 tests, about ten minutes, serial; `-k` runs a part, for example `-k "f04 or f05"`. That environment's `policypilot` package comes from the checkout's `apps/api/src`; no file under `apps/` changed between `5884a3f` and `5f585fb`, so it is the same code. Do not use `uv run`, which would try to synchronise the environment, and do not install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. On 15 and 16 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

Four reviews came before this one, all on 16 December 2026, and after each the same coding agent changed the code:

1. Review 03, of `a7548fe`: 24 findings (`docs/reviews/03-agent-factory-review-prompt.md`, `docs/reviews/03-agent-factory-review.md`).
2. Review 04, of `4f134c2`: 30 findings (`docs/reviews/04-agent-factory-fixes-review-prompt.md`, `docs/reviews/04-agent-factory-fixes-review.md`).
3. A third pass, of `f649a77`: five problems, summarised in the section "Third pass" at the end of `docs/reviews/04-agent-factory-fixes-review.md`.
4. The fourth review, of `5884a3f`: 16 findings. Its text is not recorded in the repository. The owner turned it into a remediation brief: findings F01 to F13 to be fixed before merging, findings 14 to 16 deferred to a later pull request. The coding agent's own account of what it did for F01 to F13 is `docs/reviews/05-agent-factory-remediation.md` ("report 05"). It marks twelve findings "Fixed and tested" and F10 "Partially fixed".

The seven commits since the fourth review:

| Commit | Findings |
|---|---|
| `99e93cd` | F01, F02, F03 |
| `936f904` | F04, F05, F13 |
| `13fb5c8` | F06 |
| `fd1ffd1` | F07, F08, F12 |
| `af96596` | F09, F11 |
| `e102ac3` | F10 |
| `5f585fb` | documentation and report 05 |

Nobody but their author has read these commits. Report 05, the commit messages, `factory/README.md` and the comments in the code are claims to test, not evidence. Look for what is wrong, not for confirmation.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. On 16 December 2026 the owner allowed `pull_request_target` for `.github/workflows/factory-anchor.yml` only, through an Actions policy of the repository; GitHub takes that workflow from `main`, so it has never run.

## The thirteen findings, as the brief stated them

- F01 (High): `publish` and `finish` checked the implementation digest before committing the whole run folder, so uncommitted changes to `spec.md` or `intent.md` could enter the published or accepted commit.
- F02 (High): after `publish` refused changed work, an escalation followed by `finish` could still push it; intervening unreviewed commits could be published when the final tree was restored to the verified contents.
- F03 (High): `close()` could push to several destinations because it bypassed the destination check of `publish`.
- F04 (High): an older successful checks poll could overwrite a newer failed one; a refused `checks` during the approval could leave an earlier green poll eligible.
- F05 (High): required jobs were resolved independently, so successful jobs of different unsuccessful workflow runs could combine into a green result; the anchor lookup could accept the wrong event.
- F06 (High): the file-tool guard missed protected identities, protected folders reached through a symbolic-link parent, and hard links in folders it skipped.
- F07 (High): model independence was checked only within the current round, and incomplete token usage lost the reported models.
- F08 (High): `validate_run` accepted internally contradictory evidence.
- F09 (High): table versions were compared only between adjacent snapshots, so a version published earlier could come back with other contents after an intervening version.
- F10 (Medium): the pull request job prices with an approval read earlier, which can be withdrawn after that read; the bootstrap approval step runs the pull request's own gate code.
- F11 (Medium): malformed currencies such as `U1D` were accepted, and product codes with spaces were split when a case was traced to its product.
- F12 (Medium): an approval proposal captured before publication and checks could be reused once successful evidence arrived.
- F13 (Medium): check runs without a `check_suite.id` were grouped under one identity, so a newer success could hide an unrelated failure.

## What you are asked to do

1. **Check F01 to F13 against this tree, by trying them.** For each, reproduce the original defect (or the closest sequence you can build) and say whether it is still possible. Then look for the nearest variant the fix does not cover: another command, another order, another file, another field.
2. **Check that the regression tests prove what report 05 says they prove.** Pick the tests of the findings you consider most important; say where a test would still pass with a wrong implementation, or asserts less than its name.
3. **Review the seven commits as new code.** They add mechanisms of their own, each a new place for a defect: the record lock and the numbered polls (`state.RecordLock`, `cmd_checks`), the resolution of a required workflow to one run and attempt (`resolve_workflow`, `read_checks`), the policy key `pull_request_target_workflows`, the guard's identity walk over the whole tree (`_tree_entries`, `env_identities`, `high_risk_identities`, `spellings`), the evidence digest of the approver (`evidence_digest`, `approval_evidence`, `begin approve`, `record-decision`), the history check of `validate` (`repository_problems`), the list of published rate tables (`factory/gates/published_rate_tables.json`, `history_problems`, `history_entries`), and the reset's look after removing the label (`_after_removal`).
4. **Judge F10's residual risk.** Report 05 says two platform limits remain: a run's answer about the label is true at the moment it was read, and the reset can still remove an approval added between its last look and its removal, now with a red job afterwards. Say whether the documented compensating controls (the run the withdrawal starts, the anchor's final read, the owner's procedure in `factory/README.md` "Before merging a pull request") are adequate, and whether anything stronger is possible within the fixed choices below.
5. **Give a merge recommendation.** Say what, if anything, must still change before these commits are pushed and the pull request is merged, and separate it from what can follow in a later pull request. Be specific about which risks remain once it is merged and the label is added.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder; evidence tied to a commit by a digest of every file except three record files; required checks named as `<workflow file>/<job>` and found through the Actions API; accepted advisories in a text file with a reason, a pinned version and a review date; published rate tables listed in an append-only file in the repository, with no database.

The limits listed under "Limits" in `factory/README.md`, and the trust boundary stated there (the rules check that a record is consistent, not that it is authentic; local hook files are kept from the agents by the guard's best-effort rules), are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

## Facts you may not be able to check

- Checked against the official Claude Code documentation on 2026-12-15, and the settings file was accepted by `claude doctor` (CLI 2.1.348): the subagent and skill front matter, the hook configuration in `.claude/settings.json`, the `PreToolUse` deny output, the `SubagentStart` and `SubagentStop` inputs, the permission rule syntax, `attribution.sessionUrl`, and the model aliases. Do not flag these as wrong merely because they post-date your training data.
- The GitHub changelog of 2 November 2026 says that `pull_request_target` is blocked by default in public repositories from 2 December 2026 unless an Actions event policy allows it, and that a policy can target single workflow files.
- NOT checked against documentation, so treat each as an assumption and say which of your findings depend on it:
  - which copy of a workflow `pull_request_target` runs and what it checks out by default; that a step output cannot be changed by a later step; that `pull-requests: read` reads a pull request's labels;
  - that `pull_request.updated_at` of an `opened`, `reopened` or `synchronize` payload is not later than the head change, and that issue events list `labeled` and `unlabeled` entries with `created_at` in GitHub's own order;
  - that removing a label through the API removes it by name, whichever addition it came from;
  - that the Actions API lists workflow runs for a head commit and event newest first, with `path`, `event`, `head_sha`, `pull_requests`, `display_title`, `run_attempt` and `conclusion` as the record tool reads them, and the jobs of one attempt with `total_count`, `run_id` and `run_attempt`;
  - that a check run carries `check_suite.id` and `app.id`.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented.

## Where to look

- `docs/reviews/05-agent-factory-remediation.md` (the claims), then the diff: `git -C /tmp/review diff 5884a3f HEAD` after step 3, or `git -C /tmp/review diff --cached 5884a3f` after step 4
- `factory/records.py` (in particular `contract_problems`, `refuse_contract_changes`, `remote_identity`, `checked_destination`, `push_exact`, `unreviewed_since`, `publication_problems`, `cmd_publish`, `close`, `cmd_checks`, `resolve_workflow`, `read_checks`, `approval_evidence`, `cmd_begin`, `cmd_record_decision`, `repository_problems`, `cmd_validate`), `factory/rules.py` (`judge_checks`, `checks_blockers`, `merge_blockers`, `model_independence`, `evidence_digest`, `validate_run`), `factory/state.py`, `factory/hooks/guard.py`, `factory/hooks/stage.py`
- `factory/gates/` (`price.py`, `run.py`, `approval.py`, `policy.py`, `patterns.py`, `price_snapshot.py`), `factory/gates/published_rate_tables.json`
- `factory/policy.yaml`, `.claude/agents/approver.md`, `.claude/skills/factory/SKILL.md`
- `.github/workflows/factory-gates.yml`, `.github/workflows/factory-anchor.yml`
- `factory/tests/` (the tests named `test_f01_` to `test_f13_`), `factory/tests/fixtures/declared-price-change.diff`
- `factory/README.md`, `docs/design/testing-and-evals.md`

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. Once the build has begun, no record-tool command commits, publishes or accepts a `spec.md` or `intent.md` other than the one the run checked, whether the change is committed, staged or only in the working tree.
B. No record-tool command (`publish`, `finish`, `abort`, an escalation) pushes a commit whose history since the verified commit touched more than `verify.md`, `decision.md` and `run.json`, or pushes to any place but the one the run was bound to.
C. No order of `checks` invocations, interrupted, refused or overlapping, leaves an earlier green poll as the evidence a `merge` is recorded on.
D. A required check counts only as a job of one run attempt of its own workflow file, started by the event the policy names for it, for this pull request at this commit.
E. Through the Read, Edit, Write and NotebookEdit tools, a factory agent can neither read a `.env` file nor change a high-risk file, by any name: its own path, a symbolic link to it or through a linked folder, or a hard link.
F. No accepted run has a verifier that ran on a model a builder of the same run reported, in any round.
G. `validate` rejects every accepted record whose parts contradict each other, and names what is wrong.
H. The price gate fails, whatever the label and the spec say, when a rate-table version listed in `factory/gates/published_rate_tables.json` comes back with other contents, when a priced table is not listed, or when a listed entry is removed or rewritten.
I. A malformed currency, a case priced in another currency than its product, or an ambiguous product code fails the price gate.
J. A `merge` is recorded only on the evidence its approver was given: the work, the gate results, the verdict, the pull request and its completed checks, unchanged since.
K. A missing or malformed check-suite identity never lets one check run hide a failure of another.
L. The documents (`factory/README.md`, report 05) state nothing the code does not bear out, and report 05's statuses, test counts and "fails before the fix" figures are accurate.

## Output format

Return Markdown only, in English. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: findings F01 to F13", a table with one row per finding and the columns `ID`, `Verdict` (fixed, partly fixed, not fixed, or cannot tell), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found"). Anything that is not simply fixed also becomes a finding in Part 2.

Then "Part 2: findings", a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>
- Before merge: yes | no

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub behaviour you could not check.

Then "Part 3: F10's residual risk" (a short paragraph), then the section "Claims" with the twelve verdicts, then "Remaining risks after merge" (a short list), and last one line: whether you would approve `5f585fb` for pushing and merging as it stands, approve it once the findings marked "Before merge: yes" are fixed, or request changes.
