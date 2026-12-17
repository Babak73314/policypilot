You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the EIGHTH review of the "agent factory" in this repository. It checks the fixes made for the seventh review, before the owner decides whether to push them, approve the pull request and merge it. You are running as a Codex cloud task in a disposable container. Today is 2026-12-17.

Answer in English, in Markdown. The repository is written in English, and your answer will be recorded in it word for word.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `af9b2d9d1d6763a393b33dc4f5601a4dfbaed6ce` (short `af9b2d9`).

This commit is NOT on GitHub yet. The branch there is still at `5884a3f`, the commit of the fourth review, so the checkout this task started with does not contain `af9b2d9`. The commit reaches you as attached files:

- `policypilot-phase1-af9b2d9.tar.gz` (required): a `git archive` of `af9b2d9`, without `docs/media` and `docs/images`.
- `policypilot-phase1-af9b2d9.bundle` (optional): a Git bundle with the whole history; it needs no other repository.
- `08-agent-factory-remediation-review.md` (for reading): the record of the seventh review and its triage, the same file as in the archive.

Set up the tree you review before anything else:

1. Find the attachments: `find / -name 'policypilot-phase1-af9b2d9*' -not -path '/proc/*' 2>/dev/null`.
2. Check the archive: `gzip -dc <archive> | git get-tar-commit-id` must print `af9b2d9d1d6763a393b33dc4f5601a4dfbaed6ce`. If it prints anything else, stop and say so.
3. If the bundle is attached and `git bundle verify <bundle>` succeeds, run `git clone --quiet <bundle> /tmp/review`. You then have every commit: `git -C /tmp/review log --oneline 4afb5c3..HEAD`.
4. Otherwise, put the archive's tree on top of your checkout's history. Your checkout (the directory the task started in) must contain `5884a3f`; check with `git cat-file -e '5884a3f^{commit}'`. Then:

       git clone --quiet --no-checkout <your checkout> /tmp/review
       git -C /tmp/review reset --quiet 5884a3f
       tar -xzf <archive> -C /tmp/review
       git -C /tmp/review add -A -- . ':(exclude)docs/media' ':(exclude)docs/images'

   `git -C /tmp/review diff --cached 5884a3f` is then the four remediations together (34 files). The commits are not separate there, and `4afb5c3` is not available to compare with; the table below says which commit made which change. Do not commit.
5. If your checkout does not contain `5884a3f` either, review the archive alone (`mkdir /tmp/review && tar -xzf <archive> -C /tmp/review && git -C /tmp/review init -q && git -C /tmp/review add -A`) and say that you had no history to compare with.
6. Review `/tmp/review` only. The checkout is an older commit: ignore it, except as the source of its history and its installed dependencies.

Say in the first paragraph of your answer which tree you reviewed and how you identified it (which of steps 3, 4 or 5 you used).

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the checkout. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion, and you are encouraged to. The gates (`python3 -m factory.gates`), the hook scripts, the record tool (`factory/bin/run_record.py`) and `scripts/audit_exceptions.py` run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, outside `/tmp/review`: to try the gates or the record tool end to end, copy `/tmp/review` first.
- To run the factory's tests, run them in `/tmp/review`, which is a Git repository (one test lists its tracked files). If the API's dependencies are installed in the checkout (`<your checkout>/apps/api/.venv` exists), run `cd /tmp/review/apps/api && PYTHONDONTWRITEBYTECODE=1 <your checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider`: 1,116 tests, about fifteen to twenty-five minutes, serial; `-k` runs a part, for example `-k "r08_9 or r08_10"`. That environment's `policypilot` package comes from the checkout's `apps/api/src`; no file under `apps/` changed between `5884a3f` and `af9b2d9`, so it is the same code. Do not use `uv run`, which would try to synchronise the environment, and do not install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. From 15 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

Seven reviews came before this one, and after each the same coding agent changed the code. Their records are in `docs/reviews/`: review 03 (24 findings), review 04 (30 findings, and a third pass of five at its end), the fourth review (16 findings, not recorded; the author's account of the fixes for its F01 to F13 is report 05), review 06 of `5f585fb` (17 findings), review 07 of `f6ce3be` (16 findings), and review 08 of `4afb5c3`: 18 findings, sixteen marked "before merge" (1 to 15 and 18). Review 08's prompt, its output word for word and the author's triage are `docs/reviews/08-agent-factory-remediation-review-prompt.md` and `docs/reviews/08-agent-factory-remediation-review.md`. The triage marks 17 fixed and 1 (finding 7) partly fixed, and classifies each commit's new tests on the commit before it as behavioural, diagnostic or setup failures. The record of review 07 now ends with a section of corrections that review 08 called for.

The commits since review 08:

| Commit | Review 08 findings |
|---|---|
| `46b2856` | 1, 6, 8, 9 |
| `2dc2c98` | 2, 3, 4, 15 |
| `3d943d9` | 13 |
| `da66b8f` | 5, 11, 12 (and the anchor's run name, as review 08's Part 3 proposed) |
| `09f091c` | 7 |
| `2eaf1da` | 17 (tests only) |
| `7e8f0f3` | 10 |
| `01bfbe5` | 14 |
| `7bda7f7` | 16 |
| `7931a69` | 18 (the malformed-value test and the shapes it found) |
| `525d7a7`, `16f8778` | 8 and 18 (the README) |
| `e50ae23` | the factory test job's time limit, 15 to 30 minutes |
| `af9b2d9` | the review 08 record and corrections to review 07's triage |

Nobody but their author has read these commits. The triage, the commit messages, `factory/README.md` and the comments in the code are claims to test, not evidence. Look for what is wrong, not for confirmation.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. On 16 December 2026 the owner allowed `pull_request_target` for `.github/workflows/factory-anchor.yml` only, through an Actions policy of the repository; GitHub takes that workflow from `main`, so it has never run. Its run name changed in `da66b8f` (it now carries the pull request, its head, its base branch and its base commit).

This is the eighth round. Several findings of review 08 need an attacker who already runs commands as the same user on the machine (a replacement graft, a hard link made by hand, a hook file written by hand). The README's stated trust boundary is that the rules check that a record is consistent, not that it is authentic, and that local files are kept from the agents by the guard's best-effort rules, not proven. The owner wants to know which findings matter for a merge under that boundary.

## What you are asked to do

1. **Check review 08's eighteen findings against this tree, by trying them.** Use the review's own sequences where it gives them (they are in its output, in `docs/reviews/08-agent-factory-remediation-review.md`). For each, say whether it is still possible, then look for the nearest variant the fix does not cover: another command, another order, another file, another field, another character.
2. **Check that the regression tests prove what the triage says they prove.** Its last paragraphs give, for each commit, how many of its new tests fail against the commit before it, and classify each failure as behavioural, diagnostic or setup. Pick the tests of the findings you consider most important; say where a test would still pass with a wrong implementation, or asserts less than its name. Check also the corrections added at the end of review 07's triage.
3. **Review the new mechanisms as new code.** Each is a new place for a defect:
   - history without replacements or grafts (`gates/sources.py: git_environment` and every subprocess that should use it), the refusal of a shallow clone, and the closing push from the recorded publication (`close`, `push_exact`, `publication_problems`, `published`, `--no-follow-tags`);
   - `finish` holding an accepted record to `validate` (`folder_problems`), and record commits that compare the bytes Git stores with the record's digests (`commit_records`);
   - the contract at `begin build` and after it (`contract_history_problems`, `contract_problems`, `refuse_contract_changes`, `commit_records(closing=...)`);
   - the poll note written over in place, the record entry when no note can be written, and the clearing of a partial note (`state.request_poll`, `state.last_requested_poll`, `note_poll_in_record`, `cmd_checks`);
   - models a resumed builder reports after its stage ended (`late_models`, `hooks/stage.py`);
   - record files appended only as single-link ordinary files, and the approver's input (`append_record`, `write_decision_input`);
   - the reset's event identities (`approval._named`, `approval._identity`, `approval.new_additions`, `run._after_removal`);
   - pull request associations and the anchor's run name (`workflow_runs`, `_pull_request_run`, `_target_run`, `ANCHOR_TITLE`, the run name in `factory-anchor.yml`, `run_anchor` and its base branch, `ApiSource.moved`);
   - jobs read twice and unresolved evidence (`attempt_jobs`, `jobs_state`, `read_checks`, `commit_statuses`, `rules.CONCLUSIONS`, `rules.STATUS_STATES`, `judge_checks`);
   - the guard outside the tree (`_links`, `_MAX_OUTSIDE`, `chain_names`, `names_env_file`);
   - the new validation (`_validate_run` with `max_returns`, `_stage_problems`, `_accepted_round_problems`, `checks_blockers`, `repository_problems`' base and intent order, `load_record`, `printable`, `cmd_validate`);
   - the URL check (`unsafe_in_url`).
4. **Classify every finding by what it needs**, in its Finding text: (a) only a factory agent working through its tools within the guard's rules; (b) a person or process running its own commands as the same user on the machine (writing hook files, Git metadata, links); (c) GitHub API or event behaviour that differs from the assumptions listed below; (d) a mistake in the owner's procedure before merging. Then say, for class (b), whether the README's trust boundary states it fairly, and whether such a finding should block this merge or only be recorded as a limit.
5. **Judge the one partly fixed finding.** Finding 7 is marked partly fixed: a hard link to a `.env` file outside the working tree is not recognised. Say whether that is a fair reading and a fair limit, and whether anything simple would remove it.
6. **Give a merge recommendation.** Say what, if anything, must still change before these commits are pushed and the pull request is merged, and separate it from what can follow in a later pull request. Be specific about which risks remain once it is merged and the label is added.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder; evidence tied to a commit by a digest of every file except three record files; required checks named as `<workflow file>/<job>` and found through the Actions API; accepted advisories in a text file with a reason, a pinned version and a review date; published rate tables listed in an append-only file in the repository, with no database. A branch of a factory run holds no merge commit.

The limits listed under "Limits" in `factory/README.md`, and the trust boundary stated there (the rules check that a record is consistent, not that it is authentic; local hook files and the stage inputs are kept from the agents by the guard's best-effort rules, and a change made and undone inside a stage is not seen), are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

## Facts you may not be able to check

- Checked against the official Claude Code documentation on 2026-12-15, and the settings file was accepted by `claude doctor` (CLI 2.1.348): the subagent and skill front matter, the hook configuration in `.claude/settings.json`, the `PreToolUse` deny output, the `SubagentStart` and `SubagentStop` inputs, the permission rule syntax, `attribution.sessionUrl`, and the model aliases. Do not flag these as wrong merely because they post-date your training data.
- The GitHub changelog of 2 November 2026 says that `pull_request_target` is blocked by default in public repositories from 2 December 2026 unless an Actions event policy allows it, and that a policy can target single workflow files.
- The factory test job took 3 minutes 48 seconds on GitHub's runner on 16 December 2026.
- NOT checked against documentation, so treat each as an assumption and say which of your findings depend on it:
  - which copy of a workflow `pull_request_target` runs and what it checks out by default; that a step output cannot be changed by a later step; that `pull-requests: read` reads a pull request's labels;
  - that `pull_request.updated_at` of an `opened`, `reopened` or `synchronize` payload is not later than the head change, and that issue events list `labeled` and `unlabeled` entries with `id` and `created_at` in GitHub's own order, completely and promptly;
  - that removing a label through the API removes it by name, whichever addition it came from;
  - that the Actions API lists workflow runs for a head commit and event newest first, with `path`, `event`, `head_sha`, `head_branch`, `pull_requests` (with `number`, `head.ref` and `base.ref`), `display_title`, `run_number`, `run_attempt`, `status` and `conclusion` as the record tool reads them, and the jobs of one attempt with `total_count`, `run_id` and `run_attempt`;
  - that a `pull_request_target` run is listed with the base branch's name as `head_branch` and with the workflow's `run-name` as `display_title`, and that a `pull_request` run lists its pull request in `pull_requests`;
  - that a check run carries `check_suite.id` and `app.id`, and that the combined commit status lists its statuses page by page with `total_count`;
  - that Claude Code sends `SubagentStart` again, with the same `agent_id`, when an agent is resumed, and may send its `SubagentStop` after the orchestrator ended the stage.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented.

## Where to look

- `docs/reviews/08-agent-factory-remediation-review.md` (the findings, and the triage's claims), then the diff: `git -C /tmp/review diff 4afb5c3 HEAD` after step 3
- `factory/records.py`, `factory/rules.py`, `factory/state.py`, `factory/hooks/guard.py`, `factory/hooks/stage.py`, `factory/gates/run.py`, `factory/gates/approval.py`, `factory/gates/sources.py`, `.github/workflows/factory-anchor.yml`
- `factory/tests/` (the tests named `test_r08_`, and those changed in these commits: `test_r06_7_a_malformed_value_anywhere_is_reported_and_never_raised`, `test_r07_7`, `test_the_checks_are_not_green`, `test_a_record_that_does_not_carry_its_outcome_is_reported`, the catalog tests in `test_price.py`, the anchor cases in `test_run.py`)
- `factory/README.md` (the status, "Records", "Limits" and "Before merging a pull request"), the last section of `docs/reviews/07-agent-factory-remediation-review.md`, `docs/design/testing-and-evals.md`

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. Every history check, digest and validation of the factory reads the history a push sends: no replacement object, grafts file or shallow boundary changes what it sees.
B. No record-tool command pushes a commit whose history since the verified commit touched more than `verify.md`, `decision.md` and `run.json`, compared as the exact names Git stores, or holds a merge commit, or pushes to any place but the exact one the run was bound to when it started, or pushes a tag; the closing push goes only on top of the run's own recorded publication, with the branch on origin still there.
C. From `begin build` on, no record-tool command commits, publishes or accepts an intent or a spec other than the ones the run checked, nor a history in which either changed and changed back, and the contract is fixed only over a history that holds nothing but the intent and the spec after the base; the one exception, the final record of a run that is not accepted, is never pushed.
D. `finish` never commits or pushes as accepted a record that `validate` would refuse in the same clone.
E. No order of `checks` invocations, interrupted, refused, overlapping, or unable to remove, replace or write its note or its record, leaves an earlier green poll as the evidence a `merge` is recorded on, and none writes to a run that has closed.
F. A required check counts only as a job of one run attempt of its own workflow file, started by the event the policy names for it, for this pull request's number, branch and base (for the anchor: its run name in full), with runs and jobs whose identities are unambiguous and that read the same twice; evidence that cannot be told apart, or that has no conclusion GitHub's API defines, neither starts the approver nor costs a return.
G. Through the Read, Edit, Write and NotebookEdit tools, a factory agent can neither read a `.env` file nor change a high-risk file by any name that a link inside or outside the tree gives it, except a hard link to a `.env` file outside the tree, as stated; when a name cannot be established, the call is denied.
H. No accepted run has a verifier that ran on a model that any builder of the same run reported, including a model reported after the builder's stage ended.
I. `verify.md` and `decision.md` are never written through a link, and a `merge` is recorded only on the evidence its approver was given and was shown.
J. The approval reset never reports success when it cannot tell whether its removal took a new approval, including when an event is replaced by another.
K. `validate` rejects every accepted record whose parts contradict each other, names a problem of its own for every malformed value, and never raises or prints a traceback, whatever `run.json` and `intent.md` hold.
L. A URL of origin holding anything but printable ASCII without the space is refused before anything is fetched or pushed.
M. The documents (`factory/README.md`, review 08's triage and its parent-run classification, the corrections to review 07's triage) state nothing the code does not bear out.

## Output format

Return Markdown only, in English. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: review 08's findings", a table with one row per finding, 1 to 18, with the columns `#`, `Verdict` (fixed, partly fixed, not fixed, or cannot tell), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found"). Anything that is not simply fixed also becomes a finding in Part 2.

Then "Part 2: findings", a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Needs: (a) | (b) | (c) | (d), as defined in task 4
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>
- Before merge: yes | no

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub or Claude Code behaviour you could not check.

Then "Part 3: the trust boundary" (a short paragraph answering task 4's last question), then "Part 4: finding 7's residual risk" (a short paragraph), then the section "Claims" with the thirteen verdicts, then "Remaining risks after merge" (a short list), and last one line: whether you would approve `af9b2d9` for pushing and merging as it stands, approve it once the findings marked "Before merge: yes" are fixed, or request changes.
