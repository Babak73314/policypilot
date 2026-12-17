You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the SEVENTH review of the "agent factory" in this repository. It checks the fixes made for the sixth review, before the owner decides whether to push them, approve the pull request and merge it. You are running as a Codex cloud task in a disposable container. Today is 2026-12-17.

Answer in English, in Markdown. The repository is written in English, and your answer will be recorded in it word for word.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `4afb5c3cb97dc69162583415287589e2d7b86fe4` (short `4afb5c3`).

This commit is NOT on GitHub yet. The branch there is still at `5884a3f`, the commit of the fourth review, so the checkout this task started with does not contain `4afb5c3`. The commit reaches you as attached files:

- `policypilot-phase1-4afb5c3.tar.gz` (required): a `git archive` of `4afb5c3`, without `docs/media` and `docs/images`.
- `policypilot-phase1-4afb5c3.bundle` (optional): a Git bundle with the whole history; it needs no other repository.
- `07-agent-factory-remediation-review.md` (for reading): the record of the sixth review and its triage, the same file as in the archive.

Set up the tree you review before anything else:

1. Find the attachments: `find / -name 'policypilot-phase1-4afb5c3*' -not -path '/proc/*' 2>/dev/null`.
2. Check the archive: `gzip -dc <archive> | git get-tar-commit-id` must print `4afb5c3cb97dc69162583415287589e2d7b86fe4`. If it prints anything else, stop and say so.
3. If the bundle is attached and `git bundle verify <bundle>` succeeds, run `git clone --quiet <bundle> /tmp/review`. You then have every commit: `git -C /tmp/review log --oneline f6ce3be..HEAD`.
4. Otherwise, put the archive's tree on top of your checkout's history. Your checkout (the directory the task started in) must contain `5884a3f`; check with `git cat-file -e '5884a3f^{commit}'`. Then:

       git clone --quiet --no-checkout <your checkout> /tmp/review
       git -C /tmp/review reset --quiet 5884a3f
       tar -xzf <archive> -C /tmp/review
       git -C /tmp/review add -A -- . ':(exclude)docs/media' ':(exclude)docs/images'

   `git -C /tmp/review diff --cached 5884a3f` is then the three remediations together (31 files). The commits are not separate there, and `f6ce3be` is not available to compare with; the table below says which commit made which change. Do not commit.
5. If your checkout does not contain `5884a3f` either, review the archive alone (`mkdir /tmp/review && tar -xzf <archive> -C /tmp/review && git -C /tmp/review init -q && git -C /tmp/review add -A`) and say that you had no history to compare with.
6. Review `/tmp/review` only. The checkout is an older commit: ignore it, except as the source of its history and its installed dependencies.

Say in the first paragraph of your answer which tree you reviewed and how you identified it (which of steps 3, 4 or 5 you used).

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the checkout. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion, and you are encouraged to. The gates (`python3 -m factory.gates`), the hook scripts, the record tool (`factory/bin/run_record.py`) and `scripts/audit_exceptions.py` run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, outside `/tmp/review`: to try the gates or the record tool end to end, copy `/tmp/review` first.
- To run the factory's tests, run them in `/tmp/review`, which is a Git repository (one test lists its tracked files). If the API's dependencies are installed in the checkout (`<your checkout>/apps/api/.venv` exists), run `cd /tmp/review/apps/api && PYTHONDONTWRITEBYTECODE=1 <your checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider`: 1,046 tests, about fifteen minutes, serial; `-k` runs a part, for example `-k "r07_9 or r07_10"`. That environment's `policypilot` package comes from the checkout's `apps/api/src`; no file under `apps/` changed between `5884a3f` and `4afb5c3`, so it is the same code. Do not use `uv run`, which would try to synchronise the environment, and do not install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. From 15 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

Six reviews came before this one, and after each the same coding agent changed the code. Their records are in `docs/reviews/`: review 03 (24 findings), review 04 (30 findings, and a third pass of five at its end), the fourth review (16 findings, not recorded; the author's account of the fixes for its F01 to F13 is report 05), review 06 of `5f585fb` (17 findings), and review 07 of `f6ce3be`: 16 findings, thirteen marked "before merge" (1 to 12 and 16), and, in its Part 1, a reset that reported success when it could not read the events (claim J). Review 07's prompt, its output word for word and the author's triage are `docs/reviews/07-agent-factory-remediation-review-prompt.md` and `docs/reviews/07-agent-factory-remediation-review.md`. The triage marks 15 fixed and 1 (finding 7) partly fixed. The triage of review 06 and report 05 now end with sections of corrections that review 07 called for.

The commits since review 07:

| Commit | Review 07 findings |
|---|---|
| `f8219ce` | 1, 2, 14 |
| `ae1a6ff` | 6 |
| `d822e42` | 3, 4, 5 |
| `aec7acc` | 7, 8, 9, 12, 15 |
| `917246c` | 10, 11, part of 16 (the malformed-value test) |
| `86246cd` | part of 16 (Unicode whitespace in origin's URL) |
| `8b0b543` | Part 1 finding 14 and claim J (the reset) |
| `e4c34ad` | 13 (a test only) |
| `4afb5c3` | documentation, the review 07 record, corrections to review 06's triage and report 05 |

Nobody but their author has read these commits. The triage, the commit messages, `factory/README.md` and the comments in the code are claims to test, not evidence. Look for what is wrong, not for confirmation.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. On 16 December 2026 the owner allowed `pull_request_target` for `.github/workflows/factory-anchor.yml` only, through an Actions policy of the repository; GitHub takes that workflow from `main`, so it has never run. Its run name changed in `aec7acc` (it now ends with the base commit).

## What you are asked to do

1. **Check review 07's sixteen findings, and claim J, against this tree, by trying them.** Use the review's own sequences where it gives them (they are in its output, in `docs/reviews/07-agent-factory-remediation-review.md`). For each, say whether it is still possible, then look for the nearest variant the fix does not cover: another command, another order, another file, another field, another character.
2. **Check that the regression tests prove what the triage says they prove.** Its last paragraphs give, for each commit, how many of its new tests fail against the commit before it, and which pass there too. Pick the tests of the findings you consider most important; say where a test would still pass with a wrong implementation, or asserts less than its name. Check also the corrections added at the end of review 06's triage and of report 05.
3. **Review the new mechanisms as new code.** Each is a new place for a defect:
   - the history read path by path as bytes (`touched_since`, `shown`) and the fetched base (`cmd_new`, its fetch refspec and `FETCH_HEAD`);
   - runs without a bound origin (`bound`, `checked_destination`, `push_exact`, `close`);
   - the guard's path resolution (`spellings`, `link_aliases`, `UnclearIdentityError`, `_MAX_ALIASES`);
   - the verifier's inputs and the contract check before every record commit (`verifier_inputs`, `begin verify`, `record-verify`, `commit_records(closing=...)`, `refuse_contract_changes`);
   - work files written without following links (`state.write_atomically`, `write_work`, `inputs_digest`, `approver_inputs`, `sha256_of`);
   - the models gathered at the end of a stage (`cmd_end`);
   - the anchor bound to its base (`run_anchor`, `_base_sha`, the run name in `factory-anchor.yml`, `workflow_runs`);
   - unclear and changing workflow evidence (`workflow_runs`' second result, `newest_run`, `run_state`, `read_checks`, `required_jobs`, `judge_checks`);
   - the poll note (`state.POLL_REQUESTED`, `request_poll`, `last_requested_poll`, `poll_problem`, `cmd_checks`) and check-run ids (`check_runs`);
   - the new validation (`_accepted_round_problems`, `checks_blockers`' job and run identities, `_stage_problems`, `TIME_SOURCES`, `repository_problems`, `spec_metadata_problems`, the `file_sha256` of decisions, `cmd_validate`);
   - the URL check (`unsafe_in_url`, `_exact_lines`);
   - the reset's reading of events (`approval.unclear_additions`, `_after_removal`).
4. **Judge the one partly fixed finding.** Finding 7 is marked partly fixed: the anchor's run is matched by its run name (pull request, head and base commit) and by `head_branch` being the base branch's name, which rests on how GitHub lists a `pull_request_target` run, and only a live run will show that. Say whether that is a fair reading, what happens if GitHub lists it otherwise (does the factory fail closed?), and whether anything simple would remove the dependency.
5. **Give a merge recommendation.** Say what, if anything, must still change before these commits are pushed and the pull request is merged, and separate it from what can follow in a later pull request. Be specific about which risks remain once it is merged and the label is added.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder; evidence tied to a commit by a digest of every file except three record files; required checks named as `<workflow file>/<job>` and found through the Actions API; accepted advisories in a text file with a reason, a pinned version and a review date; published rate tables listed in an append-only file in the repository, with no database. A branch of a factory run holds no merge commit.

The limits listed under "Limits" in `factory/README.md`, and the trust boundary stated there (the rules check that a record is consistent, not that it is authentic; local hook files and the stage inputs are kept from the agents by the guard's best-effort rules, and a change made and undone inside a stage is not seen), are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

## Facts you may not be able to check

- Checked against the official Claude Code documentation on 2026-12-15, and the settings file was accepted by `claude doctor` (CLI 2.1.348): the subagent and skill front matter, the hook configuration in `.claude/settings.json`, the `PreToolUse` deny output, the `SubagentStart` and `SubagentStop` inputs, the permission rule syntax, `attribution.sessionUrl`, and the model aliases. Do not flag these as wrong merely because they post-date your training data.
- The GitHub changelog of 2 November 2026 says that `pull_request_target` is blocked by default in public repositories from 2 December 2026 unless an Actions event policy allows it, and that a policy can target single workflow files.
- NOT checked against documentation, so treat each as an assumption and say which of your findings depend on it:
  - which copy of a workflow `pull_request_target` runs and what it checks out by default; that a step output cannot be changed by a later step; that `pull-requests: read` reads a pull request's labels;
  - that `pull_request.updated_at` of an `opened`, `reopened` or `synchronize` payload is not later than the head change, and that issue events list `labeled` and `unlabeled` entries with `created_at` in GitHub's own order, completely and promptly;
  - that removing a label through the API removes it by name, whichever addition it came from;
  - that the Actions API lists workflow runs for a head commit and event newest first, with `path`, `event`, `head_sha`, `head_branch`, `pull_requests` (with `head.ref` and `base.ref`), `display_title`, `run_number`, `run_attempt`, `status` and `conclusion` as the record tool reads them, and the jobs of one attempt with `total_count`, `run_id` and `run_attempt`;
  - that a `pull_request_target` run is listed with the base branch's name as `head_branch` and with the workflow's `run-name` as `display_title`, and that a `pull_request` run lists its pull request in `pull_requests`;
  - that a check run carries `check_suite.id` and `app.id`;
  - that Claude Code sends `SubagentStart` again, with the same `agent_id`, when an agent is resumed.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented.

## Where to look

- `docs/reviews/07-agent-factory-remediation-review.md` (the findings, and the triage's claims), then the diff: `git -C /tmp/review diff f6ce3be HEAD` after step 3
- `factory/records.py`, `factory/rules.py`, `factory/state.py`, `factory/hooks/guard.py`, `factory/hooks/stage.py`, `factory/gates/run.py`, `factory/gates/approval.py`, `.github/workflows/factory-anchor.yml`
- `factory/tests/` (the tests named `test_r07_`, and those changed in these commits: `test_r06_7_a_malformed_value_anywhere_is_reported_and_never_raised`, `test_f09_the_committed_history_holds_every_table_of_the_real_catalog`, `test_r06_10_a_place_that_differs_by_a_space_is_another_place`, the anchor and stale-base cases in `test_run.py`)
- `factory/README.md` (the status, "Records", "Limits" and "Before merging a pull request"), the last sections of `docs/reviews/05-agent-factory-remediation.md` and `docs/reviews/06-agent-factory-remediation-review.md`, `docs/design/testing-and-evals.md`

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. From `begin build` on, no record-tool command commits, publishes or accepts an intent or a spec other than the ones the run checked, nor a history in which either changed and changed back; no verdict is recorded on a spec or a diff other than the ones the verifier was given.
B. No record-tool command pushes a commit whose history since the verified commit touched more than `verify.md`, `decision.md` and `run.json`, compared as the exact names git stores, or holds a merge commit, or pushes to any place but the exact one the run was bound to when it started; a run started without one is never published.
C. The run's base is the commit that the fetch of the protected branch brought, whatever local tags or remote-tracking branches say.
D. No order of `checks` invocations, interrupted, refused, overlapping, or unable to write its note or its record, leaves an earlier green poll as the evidence a `merge` is recorded on, and none writes to a run that has closed.
E. A required check counts only as a job of one run attempt of its own workflow file, started by the event the policy names for it, for this pull request's branch into its base (for the anchor: its base commit), at this commit, with runs and jobs whose identities are unambiguous and that did not change while they were read; evidence that cannot be told apart neither starts the approver nor costs a return.
F. Through the Read, Edit, Write and NotebookEdit tools, a factory agent can neither read a `.env` file nor change a high-risk file, by any name: its own path, a symbolic link to it or to a folder above it, a chain of such links, a `..` after a link, or a hard link; when a name cannot be established, the call is denied.
G. No accepted run has a verifier that ran on a model that any builder of the same run reported, in any round, including a model reported before the agent was started again and not stopped since.
H. `validate` rejects every accepted record whose parts contradict each other, names what is wrong, and never raises on a malformed value; in a full clone it also rejects a record whose base, contract commit, intent, spec or spec metadata does not match the history.
I. A `merge` is recorded only on the evidence its approver was given (the work, the gate results, the verdict, the pull request and a finished poll of its checks) and on the files it read, regular files unchanged since it was given them.
J. The approval reset never reports success when it cannot tell whether its removal took a new approval.
K. A URL of origin holding whitespace or an invisible character of any script is refused before anything is fetched or pushed.
L. The documents (`factory/README.md`, review 07's triage, the corrections to review 06's triage and report 05) state nothing the code does not bear out, and the triage's statuses and "fail against the commit before it" figures are accurate.

## Output format

Return Markdown only, in English. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: review 07's findings", a table with one row per finding, 1 to 16, and a last row for claim J, with the columns `#`, `Verdict` (fixed, partly fixed, not fixed, or cannot tell), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found"). Anything that is not simply fixed also becomes a finding in Part 2.

Then "Part 2: findings", a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>
- Before merge: yes | no

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub or Claude Code behaviour you could not check.

Then "Part 3: finding 7's residual risk" (a short paragraph), then the section "Claims" with the twelve verdicts, then "Remaining risks after merge" (a short list), and last one line: whether you would approve `4afb5c3` for pushing and merging as it stands, approve it once the findings marked "Before merge: yes" are fixed, or request changes.
