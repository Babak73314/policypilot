You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the SIXTH review of the "agent factory" in this repository. It checks the fixes made for the fifth review, before the owner decides whether to push them, approve the pull request and merge it. You are running as a Codex cloud task in a disposable container. Today is 2026-12-17.

Answer in English, in Markdown. The repository is written in English, and your answer will be recorded in it word for word.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `f6ce3bea0b3db3dd8bc4c0f4abb97c405f926662` (short `f6ce3be`).

This commit is NOT on GitHub yet. The branch there is still at `5884a3f`, the commit of the fourth review, so the checkout this task started with does not contain `f6ce3be`. The commit reaches you as attached files:

- `policypilot-phase1-f6ce3be.tar.gz` (required): a `git archive` of `f6ce3be`, without `docs/media` and `docs/images`.
- `policypilot-phase1-f6ce3be.bundle` (optional): a Git bundle with the whole history; it needs no other repository.

Set up the tree you review before anything else:

1. Find the attachments: `find / -name 'policypilot-phase1-f6ce3be*' -not -path '/proc/*' 2>/dev/null`.
2. Check the archive: `gzip -dc <archive> | git get-tar-commit-id` must print `f6ce3bea0b3db3dd8bc4c0f4abb97c405f926662`. If it prints anything else, stop and say so.
3. If the bundle is attached and `git bundle verify <bundle>` succeeds, run `git clone --quiet <bundle> /tmp/review`. You then have every commit: `git -C /tmp/review log --oneline 5f585fb..HEAD`.
4. Otherwise, put the archive's tree on top of your checkout's history. Your checkout (the directory the task started in) must contain `5884a3f`; check with `git cat-file -e '5884a3f^{commit}'`. Then:

       git clone --quiet --no-checkout <your checkout> /tmp/review
       git -C /tmp/review reset --quiet 5884a3f
       tar -xzf <archive> -C /tmp/review
       git -C /tmp/review add -A -- . ':(exclude)docs/media' ':(exclude)docs/images'

   `git -C /tmp/review diff --cached 5884a3f` is then both remediations together (28 files). The commits are not separate there, and `5f585fb` is not available to compare with; the table below says which commit made which change. Do not commit.
5. If your checkout does not contain `5884a3f` either, review the archive alone (`mkdir /tmp/review && tar -xzf <archive> -C /tmp/review && git -C /tmp/review init -q && git -C /tmp/review add -A`) and say that you had no history to compare with.
6. Review `/tmp/review` only. The checkout is an older commit: ignore it, except as the source of its history and its installed dependencies.

Say in the first paragraph of your answer which tree you reviewed and how you identified it (which of steps 3, 4 or 5 you used).

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the checkout. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion, and you are encouraged to. The gates (`python3 -m factory.gates`), the hook scripts, the record tool (`factory/bin/run_record.py`) and `scripts/audit_exceptions.py` run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, outside `/tmp/review`: to try the gates or the record tool end to end, copy `/tmp/review` first.
- To run the factory's tests, run them in `/tmp/review`, which is a Git repository (one test lists its tracked files). If the API's dependencies are installed in the checkout (`<your checkout>/apps/api/.venv` exists), run `cd /tmp/review/apps/api && PYTHONDONTWRITEBYTECODE=1 <your checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider`: 976 tests, about ten to fifteen minutes, serial; `-k` runs a part, for example `-k "r06_8 or r06_9"`. That environment's `policypilot` package comes from the checkout's `apps/api/src`; no file under `apps/` changed between `5884a3f` and `f6ce3be`, so it is the same code. Do not use `uv run`, which would try to synchronise the environment, and do not install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. From 15 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

Five reviews came before this one, and after each the same coding agent changed the code. Their records are in `docs/reviews/`: review 03 (24 findings), review 04 (30 findings, and a third pass of five at its end), the fourth review (16 findings, not recorded; the author's account of the fixes for its F01 to F13 is report 05, `05-agent-factory-remediation.md`), and review 06, of `5f585fb`: 17 findings, twelve marked "before merge". Review 06's prompt, its output word for word and the author's triage are `docs/reviews/06-agent-factory-remediation-review-prompt.md` and `docs/reviews/06-agent-factory-remediation-review.md`. The triage marks 16 fixed and 1 (finding 5) partly fixed. Report 05 now ends with a section of corrections that review 06 called for.

The commits since review 06:

| Commit | Review 06 findings |
|---|---|
| `1be7e24` | 1, 2, 3, 10, 15 |
| `6f59c54` | 8, 9, 11, 16, and part of 17 (the F05 wrong-event test) |
| `9e58561` | 4, 12 |
| `dbabf7e` | 5, 6, 7 |
| `4268356` | 14 |
| `c91efb0` | 13, part of 17 (tests only) |
| `f6ce3be` | documentation, the review 06 record, corrections to report 05 |

Nobody but their author has read these commits. The triage, the commit messages, `factory/README.md` and the comments in the code are claims to test, not evidence. Look for what is wrong, not for confirmation.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. On 16 December 2026 the owner allowed `pull_request_target` for `.github/workflows/factory-anchor.yml` only, through an Actions policy of the repository; GitHub takes that workflow from `main`, so it has never run.

## What you are asked to do

1. **Check review 06's seventeen findings against this tree, by trying them.** Use the review's own sequences where it gives them (they are in its output, in `docs/reviews/06-agent-factory-remediation-review.md`). For each, say whether it is still possible, then look for the nearest variant the fix does not cover: another command, another order, another file, another field.
2. **Check that the regression tests prove what the triage says they prove.** Its last paragraphs give, for each commit, how many of its new tests fail against the commit before it. Pick the tests of the findings you consider most important; say where a test would still pass with a wrong implementation, or asserts less than its name.
3. **Review the new mechanisms as new code.** Each is a new place for a defect: the contract fixed at `begin build` and its history check (`contract_history_problems`, `frozen`, `touched_since`); the run's binding to a repository and an exact destination (`_exact_lines`, `remote_identity`, `checked_destination`, `bound_repository`, `destination_digest`, `cmd_new`); the poll requested before anything is read (`state.request_poll`, `last_requested_poll`, `poll_problem`, the `refuse` closure in `cmd_checks`); the ordering and identity rules for workflow runs and jobs (`newest_run`, `workflow_runs`, `resolve_workflow`, `read_checks`); the guard's link aliases and its walk that refuses when a folder cannot be read (`link_aliases`, `_tree_entries`, `spellings`, `high_risk_identities(besides=...)`); the approver's file digest (`approver_inputs`, `begin approve`, `end approve`, `record-decision`); the models kept across a resumed agent (`models_seen` in `factory/hooks/stage.py`, `cmd_end`); run-wide independence (`model_independence`); and the new validation (`_accepted_round_problems`, the `validate_run` wrapper, `repository_problems`).
4. **Judge the one partly fixed finding.** Finding 5 is marked partly fixed: a change to the approver's files made and undone between the start and the end of its stage is not seen, and the README files this under the existing limit about an orchestrator with a shell of its own. Say whether that is a fair reading, and whether anything simple would close it.
5. **Give a merge recommendation.** Say what, if anything, must still change before these commits are pushed and the pull request is merged, and separate it from what can follow in a later pull request. Be specific about which risks remain once it is merged and the label is added.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder; evidence tied to a commit by a digest of every file except three record files; required checks named as `<workflow file>/<job>` and found through the Actions API; accepted advisories in a text file with a reason, a pinned version and a review date; published rate tables listed in an append-only file in the repository, with no database. A branch of a factory run holds no merge commit.

The limits listed under "Limits" in `factory/README.md`, and the trust boundary stated there (the rules check that a record is consistent, not that it is authentic; local hook files and the approver's files are kept from the agents by the guard's best-effort rules), are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

## Facts you may not be able to check

- Checked against the official Claude Code documentation on 2026-12-15, and the settings file was accepted by `claude doctor` (CLI 2.1.348): the subagent and skill front matter, the hook configuration in `.claude/settings.json`, the `PreToolUse` deny output, the `SubagentStart` and `SubagentStop` inputs, the permission rule syntax, `attribution.sessionUrl`, and the model aliases. Do not flag these as wrong merely because they post-date your training data.
- The GitHub changelog of 2 November 2026 says that `pull_request_target` is blocked by default in public repositories from 2 December 2026 unless an Actions event policy allows it, and that a policy can target single workflow files.
- NOT checked against documentation, so treat each as an assumption and say which of your findings depend on it:
  - which copy of a workflow `pull_request_target` runs and what it checks out by default; that a step output cannot be changed by a later step; that `pull-requests: read` reads a pull request's labels;
  - that `pull_request.updated_at` of an `opened`, `reopened` or `synchronize` payload is not later than the head change, and that issue events list `labeled` and `unlabeled` entries with `created_at` in GitHub's own order, completely and promptly;
  - that removing a label through the API removes it by name, whichever addition it came from;
  - that the Actions API lists workflow runs for a head commit and event newest first, with `path`, `event`, `head_sha`, `head_branch`, `pull_requests` (with `head.ref` and `base.ref`), `display_title`, `run_number`, `run_attempt` and `conclusion` as the record tool reads them, and the jobs of one attempt with `total_count`, `run_id` and `run_attempt`;
  - that a check run carries `check_suite.id` and `app.id`;
  - that Claude Code sends `SubagentStart` again, with the same `agent_id`, when an agent is resumed.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented.

## Where to look

- `docs/reviews/06-agent-factory-remediation-review.md` (the findings, and the triage's claims), then the diff: `git -C /tmp/review diff 5f585fb HEAD` after step 3
- `factory/records.py`, `factory/rules.py`, `factory/state.py`, `factory/hooks/guard.py`, `factory/hooks/stage.py`, `factory/gates/run.py`
- `factory/tests/` (the tests named `test_r06_`, and those the triage says were corrected: `test_f02_abort_after_a_refused_publication_pushes_nothing_unreviewed`, `test_f05_a_run_of_another_file_or_event_is_not_the_required_one`, `test_f05_the_event_of_a_workflow_the_base_requires_is_the_base_branchs`, `test_f09_the_committed_history_holds_every_table_of_the_real_catalog`)
- `factory/README.md` (the status, "Records", "Limits" and "Before merging a pull request"), `docs/reviews/05-agent-factory-remediation.md` (its last section), `docs/design/testing-and-evals.md`

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. From `begin build` on, no record-tool command commits, publishes or accepts an intent or a spec other than the ones the run checked, nor a history in which either changed and changed back.
B. No record-tool command pushes a commit whose history since the verified commit touched more than `verify.md`, `decision.md` and `run.json`, or holds a merge commit, or pushes to any place but the exact one the run was bound to when it started.
C. The pull request and its checks are read only from the repository the run was bound to, and the record names that repository and no URL.
D. No order of `checks` invocations, interrupted, refused before or after reading the record, or overlapping, leaves an earlier green poll as the evidence a `merge` is recorded on, and none writes to a run that has closed.
E. A required check counts only as a job of one run attempt of its own workflow file, started by the event the policy names for it, for this pull request's branch into its base, at this commit, with runs and jobs whose identities are unambiguous.
F. Through the Read, Edit, Write and NotebookEdit tools, a factory agent can neither read a `.env` file nor change a high-risk file, by any name: its own path, a symbolic link to it, a folder a protected link points at, or a hard link; when a name cannot be established, the call is denied.
G. No accepted run has a verifier that ran on a model that any builder of the same run reported, in any round, including a model reported before the agent was started again.
H. `validate` rejects every accepted record whose parts contradict each other, names what is wrong, and never raises on a malformed value; in a full clone it also rejects a record whose base, intent or spec does not match the history.
I. A `merge` is recorded only on the evidence its approver was given (the work, the gate results, the verdict, the pull request and a finished poll of its checks) and on the files it read, unchanged since.
J. The approval reset never reports success when it cannot tell whether its removal took a new approval.
K. The documents (`factory/README.md`, review 06's triage, the corrections to report 05) state nothing the code does not bear out, and the triage's statuses and "fails against the commit before it" figures are accurate.

## Output format

Return Markdown only, in English. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: review 06's findings", a table with one row per finding, 1 to 17, and the columns `#`, `Verdict` (fixed, partly fixed, not fixed, or cannot tell), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found"). Anything that is not simply fixed also becomes a finding in Part 2.

Then "Part 2: findings", a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>
- Before merge: yes | no

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub or Claude Code behaviour you could not check.

Then "Part 3: finding 5's residual risk" (a short paragraph), then the section "Claims" with the eleven verdicts, then "Remaining risks after merge" (a short list), and last one line: whether you would approve `f6ce3be` for pushing and merging as it stands, approve it once the findings marked "Before merge: yes" are fixed, or request changes.
