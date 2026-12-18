You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the TENTH review of the "agent factory" in this repository. It checks the fixes made for the ninth review, before the owner decides whether to push them, approve the pull request and merge it. You are running as a Codex cloud task in a disposable container. Today is 2026-12-17.

Answer in English, in Markdown. The repository is written in English, and your answer will be recorded in it word for word.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `e2958afcea2d6a2c2215be3e7872f895bdf5650d` (short `e2958af`).

This commit is NOT on GitHub yet. The branch there is still at `5884a3f`, the commit of the fourth review, so the checkout this task started with does not contain `e2958af`. The commit reaches you as attached files:

- `policypilot-phase1-e2958af.tar.gz` (required): a `git archive` of `e2958af`, without `docs/media` and `docs/images`.
- `policypilot-phase1-e2958af.bundle` (optional): a Git bundle with the whole history; it needs no other repository.
- `10-agent-factory-remediation-review.md` (for reading): the record of the ninth review and its triage, the same file as in the archive.

Set up the tree you review before anything else:

1. Find the attachments: `find / -name 'policypilot-phase1-e2958af*' -not -path '/proc/*' 2>/dev/null`.
2. Check the archive: `gzip -dc <archive> | git get-tar-commit-id` must print `e2958afcea2d6a2c2215be3e7872f895bdf5650d`. If it prints anything else, stop and say so.
3. If the bundle is attached and `git bundle verify <bundle>` succeeds, run `git clone --quiet <bundle> /tmp/review`. You then have every commit: `git -C /tmp/review log --oneline 95d5a17..HEAD`.
4. Otherwise, put the archive's tree on top of your checkout's history. Your checkout (the directory the task started in) must contain `5884a3f`; check with `git cat-file -e '5884a3f^{commit}'`. Then:

       git clone --quiet --no-checkout <your checkout> /tmp/review
       git -C /tmp/review reset --quiet 5884a3f
       tar -xzf <archive> -C /tmp/review
       git -C /tmp/review add -A -- . ':(exclude)docs/media' ':(exclude)docs/images'

   `git -C /tmp/review diff --cached 5884a3f` is then the six remediations together (41 files). The commits are not separate there, and `95d5a17` is not available to compare with; the table below says which commit made which change. Do not commit.
5. If your checkout does not contain `5884a3f` either, review the archive alone (`mkdir /tmp/review && tar -xzf <archive> -C /tmp/review && git -C /tmp/review init -q && git -C /tmp/review add -A`) and say that you had no history to compare with.
6. Review `/tmp/review` only. The checkout is an older commit: ignore it, except as the source of its history and its installed dependencies.

Say in the first paragraph of your answer which tree you reviewed and how you identified it (which of steps 3, 4 or 5 you used).

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the checkout. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion, and you are encouraged to. The gates (`python3 -m factory.gates`), the hook scripts, the record tool (`factory/bin/run_record.py`) and `scripts/audit_exceptions.py` run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, outside `/tmp/review`: to try the gates or the record tool end to end, copy `/tmp/review` first.
- To run the factory's tests, run them in `/tmp/review`, which is a Git repository (one test lists its tracked files). If the API's dependencies are installed in the checkout (`<your checkout>/apps/api/.venv` exists), run `cd /tmp/review/apps/api && PYTHONDONTWRITEBYTECODE=1 <your checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider`: 1239 tests, about 35 minutes, serial; `-k` runs a part, for example `-k "r10_2 or r10_7"`. That environment's `policypilot` package comes from the checkout's `apps/api/src`; no file under `apps/` changed between `5884a3f` and `e2958af`, so it is the same code. Do not use `uv run`, which would try to synchronise the environment, and do not install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. From 15 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

Nine reviews came before this one, and after each the same coding agent changed the code. Their records are in `docs/reviews/`: review 03 (24 findings), review 04 (30 findings, and a third pass of five at its end), the fourth review (16 findings, not recorded; the author's account of the fixes for its F01 to F13 is report 05), review 06 of `5f585fb` (17 findings), review 07 of `f6ce3be` (16 findings), review 08 of `4afb5c3` (18 findings), review 09 of `af9b2d9` (18 findings), and review 10 of `95d5a17`: 16 findings, eleven marked "before merge" (1 to 9, 12 and 14). Review 10 judged three findings of review 09 fixed and fifteen partly fixed. Its prompt, its output word for word and the author's triage are `docs/reviews/10-agent-factory-remediation-review-prompt.md` and `docs/reviews/10-agent-factory-remediation-review.md`. The triage marks 15 fixed and 1 (finding 11, the guard's link accounting) not changed, a stated limit, and classifies each commit's new tests on the commit before it as behavioural, diagnostic or setup failures, with the selectors used and the assertion that failed. The record of review 09 now ends with a section of corrections that review 10 called for.

The commits since review 10:

| Commit | Review 10 findings |
|---|---|
| `a340347` | 1, 10 |
| `2cb43af` | 9 |
| `0023e14` | tests only: the price tests print the nested rating suite's output when they fail (the review's one failing test, which passed alone) |
| `e225d58` | 2, 7 |
| `b277a8e` | 8 |
| `8005fc3` | 3, 4, 5 |
| `a8aee6c` | 6 |
| `392914a` | 12 |
| `6a7842f` | 13 |
| `e2d8bb3` | 14 |
| `95c1a77` | 15 (tests only) |
| `945bc99` | the README, including finding 11 as a stated limit |
| `6574077` | the review 10 record and corrections to review 09's triage (16) |
| `e2958af` | the README: where the guard handles a `..` and where it does not (11) |

Nobody but their author has read these commits. The triage, the commit messages, `factory/README.md` and the comments in the code are claims to test, not evidence. Each of the last four reviews judged most of the previous round's "fixed" findings partly fixed. Look for what is wrong, not for confirmation.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. On 16 December 2026 the owner allowed `pull_request_target` for `.github/workflows/factory-anchor.yml` only, through an Actions policy of the repository; GitHub takes that workflow from `main`, so it has never run. Its run name carries the pull request, its head, its base branch and its base commit.

This is the tenth round. Review 10 marked its findings 10, 11, 13, 15 and 16 as not needed before merge; all but 11 were changed anyway. Its Part 3 accepted the documented boundary between the stage hook and `finish` once the locally observable accounting errors were corrected, and suggested a lock shared by the hook and the record tool, which was not built. The README's stated trust boundary is that the rules check that a record is consistent, not that it is authentic, and that local files are kept from the agents by the guard's best-effort rules, not proven. Keep that distinction: say what each finding needs, and weigh it for the merge accordingly.

## What you are asked to do

1. **Check review 10's sixteen findings against this tree, by trying them.** Use the review's own sequences where it gives them (they are in its output, in `docs/reviews/10-agent-factory-remediation-review.md`). For each, say whether it is still possible, then look for the nearest variant the fix does not cover: another command, another order, another file, another field, another character.
2. **Check that the regression tests prove what the triage says they prove.** Its last paragraphs give, for each commit, how many of its new tests fail against the commit before it, and classify each failure as behavioural, diagnostic or setup. Pick the tests of the findings you consider most important; say where a test would still pass with a wrong implementation, or asserts less than its name. Check also the corrections added at the end of review 09's record.
3. **Review the new mechanisms as new code.** Each is a new place for a defect:
   - record commits compared with the bytes a checkout would write (`checked_out`, `git cat-file --filters`), `**/.gitattributes` as a high-risk path, staged paths listed with `--ignore-submodules=none` and the commit's paths read back (`commit_records`, `staged_paths`);
   - text the tool did not write, set aside by an escalation or a stopped closing (`set_aside_foreign`, `append_record`, `record_names_to_commit`, `close`);
   - agent starts and stops counted apart, and unreadable hook records counted as running (`factory/hooks/stage.py`, `agent_records`, `_count`, `running_agents`, `late_models`);
   - the proposal bound to what the approver was told the rules would do with it (`rules_shown`, `write_decision_input`, `rules_shown_sha256`, `cmd_record_decision`);
   - a closing push only on a confirmed publication (`closing_push_problem`, `close`);
   - workflow listings, anchor ties and commit statuses (`workflow_runs`, `usable_ref`, `_may_name`, `_target_run`, `commit_statuses`, `_about`, `rules._status_results`);
   - the poll request before the lock and the fallback that writes to every open run (`request_this_poll`, `note_poll_in_record`, `fallback_record_folders`, `state.active_run`, `state.last_requested_poll`, `subset_yaml._scalar`, `main`);
   - the new validation of chronology and of superseded polls (`_validate_run`, `_poll_problems`, `_stage_problems`);
   - the reset's blank event types and ids listed twice (`approval.unclear_additions`, `approval.new_additions`);
   - the committed-record test in a full checkout (`test_committed_run_records_are_well_formed`, the factory-tests job of `factory-gates.yml`);
   - the Kestrel catalog test (`a_year_later`, `kestrel_versions`, `test_r09_17`).
4. **Classify every finding by what it needs**, in its Finding text: (a) only a factory agent working through its tools within the guard's rules; (b) a person or process running its own commands as the same user on the machine (writing hook files, Git metadata, links); (c) GitHub API or event behaviour that differs from the assumptions listed below; (d) a mistake in the owner's procedure before merging. For class (b), say whether the README's trust boundary states it fairly.
5. **Judge the one finding left as a limit, and the stated boundary.** Finding 11 (a `..` after a link in the path the tool is given, and a protected name reached through a cycle of links outside the tree) is not changed and is stated in the README's guard section and Limits. Say whether the statement is fair and complete, and whether leaving it to a later pull request is reasonable. Say also whether the stated boundary between the stage hook and `finish` (no shared lock) still reads fairly after the changes to agent accounting.
6. **Give a merge recommendation.** Say what, if anything, must still change before these commits are pushed and the pull request is merged, and separate it from what can follow in a later pull request. Be specific about which risks remain once it is merged and the label is added.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder; evidence tied to a commit by a digest of every file except three record files; required checks named as `<workflow file>/<job>` and found through the Actions API; accepted advisories in a text file with a reason, a pinned version and a review date; published rate tables listed in an append-only file in the repository, with no database. A branch of a factory run holds no merge commit.

The limits listed under "Limits" in `factory/README.md` (among them a hard link to a `.env` file outside the tree, kept after review 09's Part 4 because uv installs the API environment's packages as hard links, so a rule against every file with a second name would deny reading them, and the two link layouts of review 10's finding 11), and the trust boundary stated there (the rules check that a record is consistent, not that it is authentic; local hook files and the stage inputs are kept from the agents by the guard's best-effort rules, and a change made and undone inside a stage is not seen), are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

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
  - that Claude Code sends `SubagentStart` again, with the same `agent_id`, when an agent is resumed, and may send its `SubagentStop` after the orchestrator ended the stage;
  - that a check run's `id` and a commit status's `context` identify it within one listing.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented.

## Where to look

- `docs/reviews/10-agent-factory-remediation-review.md` (the findings, and the triage's claims), then the diff: `git -C /tmp/review diff 95d5a17 HEAD` after step 3
- `factory/records.py`, `factory/rules.py`, `factory/state.py`, `factory/hooks/guard.py`, `factory/hooks/stage.py`, `factory/gates/approval.py`, `factory/gates/sources.py`
- `factory/tests/` (the tests named `test_r10_`, and those changed in these commits: `test_committed_run_records_are_well_formed`, `test_r09_17` and the price tests' assertions in `test_price.py`)
- `factory/README.md` (the status, "Local guardrails", "Records", "Limits" and "Before merging a pull request"), the last section of `docs/reviews/09-agent-factory-remediation-review.md`

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. Every record commit holds exactly the record files the stage allows, each as the bytes the file holds and as a checkout of the commit would write them, whatever ignore rules, index flags, filters, attributes, encoding or submodule settings say, and nothing outside the run folder.
B. No record-tool command pushes a commit whose history since the verified commit touched more than `verify.md`, `decision.md` and `run.json`, or holds a merge commit, or pushes to any place but the exact one the run was bound to, or pushes a tag; no closing command creates the branch on origin, and a closing push goes only on top of a publication whose confirmation is recorded, with the branch on origin still at it.
C. From `begin build` on, no record-tool command commits, publishes or accepts an intent or a spec other than the ones the run checked, nor a history in which either changed and changed back; before the contract no verdict is committed, and a decision only when the record holds one.
D. `finish` never commits or pushes as accepted a record that `validate` would refuse in a fresh full clone of the receiving repository, however many polls the run made.
E. No order of `checks` invocations, interrupted, refused, overlapping, or unable to take the lock or to remove, replace or write its note, with or without a readable policy or marker, and whichever run the marker names, leaves an earlier green poll as the evidence a `merge` is recorded on, and none writes to a run that has closed.
F. A required check counts only as a job of one run attempt of its own workflow file, started by the event the policy names for it, for this pull request's number, branch, commit and base (for the anchor: its run name in full, with no unreadable run as new as it); commit statuses count only from a listing whose pages, statuses, contexts (in any letter case), states and combined state agree and name this commit; evidence that cannot be told apart neither starts the approver nor costs a return.
G. Through the Read, Edit, Write and NotebookEdit tools, a factory agent can neither read a `.env` file nor change a high-risk file by any name that a link inside or outside the tree gives it, whatever the order of the folders, except in the three layouts the README states; when a name cannot be established, the call is denied.
H. No merge stands while a builder or verifier of the run has more starts than stops or a hook record cannot be read, and no accepted run has a verifier on a model any builder of the run reported, except for a start delivered after `finish` last read the hook records, as stated.
I. Every command that writes `verify.md` or `decision.md`, escalation and closing included, appends only to text the tool wrote and never through a link, and a `merge` is recorded only on the evidence its approver was given and on the rule determinations it was shown.
J. The approval reset never reports success when it cannot tell whether its removal took a new approval, including when an event id reappears with other contents or twice in one listing, or an event's type is missing or blank.
K. `validate` rejects every accepted record whose parts contradict each other, its chronology and the form of its superseded polls included, names a problem of its own for every malformed value, exits non-zero when it could not check the history it claims to check (unless asked for `--shape-only`), and never raises or prints a traceback, whatever `run.json`, `intent.md` and the output encoding are.
L. In CI, the committed-record test fails for an accepted record whose history it cannot check, and the factory-tests job checks out that history.
M. The documents (`factory/README.md`, review 10's triage and its parent-run classification, the corrections to review 09's record) state nothing the code does not bear out.

## Output format

Return Markdown only, in English. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: review 10's findings", a table with one row per finding, 1 to 16, with the columns `#`, `Verdict` (fixed, partly fixed, not fixed, or cannot tell), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found"). Anything that is not simply fixed also becomes a finding in Part 2.

Then "Part 2: findings", a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Needs: (a) | (b) | (c) | (d), as defined in task 4
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>
- Before merge: yes | no

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub or Claude Code behaviour you could not check.

Then "Part 3: finding 11 and the stated boundary" (a short paragraph answering task 5), then the section "Claims" with the thirteen verdicts, then "Remaining risks after merge" (a short list), and last one line: whether you would approve `e2958af` for pushing and merging as it stands, approve it once the findings marked "Before merge: yes" are fixed, or request changes.
