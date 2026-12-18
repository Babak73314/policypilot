You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the ELEVENTH review of the "agent factory" in this repository. It checks the fixes made for the tenth review, before the owner decides whether to approve the pull request and merge it. You are running as a Codex cloud task in a disposable container. Today is 2026-12-18.

Answer in English, in Markdown. The repository is written in English, and your answer will be recorded in it word for word.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `c7e6614491d060d9da9674d2a169decba0706abd` (short `c7e6614`).

The commit was pushed to GitHub on 18 December 2026, so the checkout this task started with should be that branch at that commit. Two files may also be attached, for the case where it is not: `policypilot-phase1-c7e6614.bundle` (a Git bundle with the whole history; it needs no other repository) and `policypilot-phase1-c7e6614.tar.gz` (a `git archive` of `c7e6614`, without `docs/media` and `docs/images`).

Set up the tree you review before anything else. Do not use the network for it.

1. In your checkout (the directory the task started in), run `git rev-parse HEAD`, `git rev-parse --is-shallow-repository`, `git cat-file -e 'c7e6614491d060d9da9674d2a169decba0706abd^{commit}'`, `git cat-file -e 'e2958af^{commit}'` and `git cat-file -e '586c5a4^{commit}'`.
2. If the checkout holds `c7e6614` and both other commits and is not shallow, make the review tree from it:

       git clone --quiet --no-hardlinks <your checkout> /tmp/review
       git -C /tmp/review checkout --quiet --detach c7e6614491d060d9da9674d2a169decba0706abd

   `git -C /tmp/review rev-parse HEAD` must print `c7e6614491d060d9da9674d2a169decba0706abd`, and `git -C /tmp/review log --oneline e2958af..HEAD` lists the commits of this round.
3. Otherwise, if the bundle is attached (`find / -name 'policypilot-phase1-c7e6614*' -not -path '/proc/*' 2>/dev/null`) and `git bundle verify <bundle>` succeeds, run `git clone --quiet <bundle> /tmp/review` and check `git -C /tmp/review rev-parse HEAD` as above.
4. Otherwise, if only the archive is attached, `gzip -dc <archive> | git get-tar-commit-id` must print `c7e6614491d060d9da9674d2a169decba0706abd`. Put its tree on top of the newest of `e2958af`, `5884a3f` that your checkout holds, as `<old>`:

       git clone --quiet --no-checkout <your checkout> /tmp/review
       git -C /tmp/review reset --quiet <old>
       tar -xzf <archive> -C /tmp/review
       git -C /tmp/review add -A -- . ':(exclude)docs/media' ':(exclude)docs/images'

   `git -C /tmp/review diff --cached <old>` is then everything since `<old>` together; the commits are not separate there, and the table below says which commit made which change. Do not commit.
5. If none of these works, stop and say what you found.
6. Review `/tmp/review` only. Use the checkout only as the source of its history and its installed dependencies.

Say in the first paragraph of your answer which tree you reviewed and how you identified it (which of steps 2, 3 or 4 you used).

Rules for this task:

- This is a review, and your final answer is the only deliverable. Do not change, add or delete any file of the checkout. Do not commit, push, open a pull request, comment on GitHub or add a label.
- Do not call any model API and do not use the network.
- You may run code to test a suspicion, and you are encouraged to. The gates (`python3 -m factory.gates`), the hook scripts, the record tool (`factory/bin/run_record.py`) and `scripts/audit_exceptions.py` run on the Python 3.12 standard library alone. Set `PYTHONDONTWRITEBYTECODE=1`, and build any test repository or scratch file under `/tmp`, outside `/tmp/review`: to try the gates or the record tool end to end, copy `/tmp/review` first.
- To run the factory's tests, run them in `/tmp/review`, which is a Git repository (one test lists its tracked files). If the API's dependencies are installed in the checkout (`<your checkout>/apps/api/.venv` exists), run `cd /tmp/review/apps/api && PYTHONDONTWRITEBYTECODE=1 <your checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider`: 1288 tests, about 40 minutes, serial; `-k` runs a part, for example `-k "r11_1 or r11_2"`. That environment's `policypilot` package comes from the checkout's `apps/api/src`; no file under `apps/` changed between `5884a3f` and `c7e6614`, so it is the same code whichever of the two the checkout holds. Do not use `uv run`, which would try to synchronise the environment, and do not install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. From 15 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

Ten reviews came before this one, and after each the same coding agent changed the code. Their records are in `docs/reviews/`: review 03 (24 findings), review 04 (30 findings, and a third pass of five at its end), the fourth review (16 findings, not recorded; the author's account of the fixes for its F01 to F13 is report 05), review 06 of `5f585fb` (17 findings), review 07 of `f6ce3be` (16 findings), review 08 of `4afb5c3` (18 findings), review 09 of `af9b2d9` (18 findings), review 10 of `95d5a17` (16 findings), and review 11 of `e2958af`: 16 findings, nine marked "before merge" (1 to 9). Review 11 judged four findings of review 10 fixed, eleven partly fixed and one not fixed. Its prompt, its output word for word and the author's triage are `docs/reviews/11-agent-factory-remediation-review-prompt.md` and `docs/reviews/11-agent-factory-remediation-review.md`. The triage marks 15 fixed and 1 (finding 11, a third link layout the guard does not account for) not changed, a stated limit, and classifies each commit's new tests on the commit immediately before it as behavioural, diagnostic or setup failures, with the module, the selector and the assertion that failed. The record of review 10 now ends with a section of corrections that review 11 called for.

The commits since review 11:

| Commit | Review 11 findings |
|---|---|
| `27d25a8` | 1, 10 |
| `353d10c` | 2, 6, 7 |
| `5be40c4` | 3, 4, 14 |
| `f620355` | 5, 8 |
| `c0436a6` | 9 |
| `495a1ea` | 12 |
| `b3a5246` | a regression of `f620355` found by the author's full run (`test_r09_10`) |
| `a6851b3` | 13 |
| `3c0de82` | 15 (tests only) |
| `4f8e3c6` | the README for this round, including finding 11 as a stated limit |
| `53f374d` | two existing finish tests whose expected reason changed with `f620355` (tests only) |
| `f597462` | a defect of `c0436a6`: a close run again after a failed push could not finish |
| `83921be` | a defect of `c0436a6`: a malformed check name raised in the new poll check |
| `825ce99` | the fixtures of `test_rules.py` after `c0436a6`, and five changed expectations (tests only) |
| `93e2dfe` | the README note on the run's end |
| `c7e6614` | 16: the record of review 11, its brief, the corrections to review 10's record |
Nobody but their author has read these commits. The triage, the commit messages, `factory/README.md` and the comments in the code are claims to test, not evidence. Each of the last five reviews judged most of the previous round's "fixed" findings partly fixed. Look for what is wrong, not for confirmation.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. On 16 December 2026 the owner allowed `pull_request_target` for `.github/workflows/factory-anchor.yml` only, through an Actions policy of the repository; GitHub takes that workflow from `main`, so it has never run. Its run name carries the pull request, its head, its base branch and its base commit.

The checks of pull request 1 at `c7e6614` on GitHub (18 December 2026): `api`, `web`, `evals`, `security`, `compose-smoke` and `factory-tests` passed; `factory-gates` failed only on the risk gate (61 high-risk paths, no `human-approved` label; scope skipped because the change holds no factory run; price passed with no difference in 36,980 cases). `factory-tests` ran 1,288 tests in 24 minutes 30 seconds on GitHub's runner, against under four minutes at `5884a3f`; its job limit is 30 minutes. Say whether that margin is a risk for merging, and, if you run the suite, which tests take the longest (`--durations=20`).

This is the eleventh round. Review 11 marked its findings 10 to 16 as not needed before merge; all but 11 were changed anyway. Its Part 3 accepted the limit of a start that Claude Code delivers after the last look at the hook records, once the hook writers and the final reading are synchronized and the limit of missing hook records is described accurately: the stage hook and the record tool now share a lock for the hook records. The author ran the whole suite only after the fixes for findings 1 to 9, at `c0436a6`, and it failed: 101 of 1,274 tests. Three failures came from `f620355` (one fixed in the code by `b3a5246`; in two the reason changed, and `53f374d` changes their expected reasons) and 98 from `c0436a6` (the synthetic records of `test_rules.py` lacked the times it requires; `825ce99` changes the fixtures and five expectations). Two defects of `c0436a6` itself were found and fixed: a malformed check name raised (`83921be`), and a close run again after a failed push could not finish because its withdrawal was dated after the run's end (`f597462`). The triage lists every change to an existing test; check that none of them weakens what the test was written to check. The README's stated trust boundary is that the rules check that a record is consistent, not that it is authentic, and that local files are kept from the agents by the guard's best-effort rules, not proven. Keep that distinction: say what each finding needs, and weigh it for the merge accordingly.

## What you are asked to do

1. **Check review 11's sixteen findings against this tree, by trying them.** Use the review's own sequences where it gives them (they are in its output, in `docs/reviews/11-agent-factory-remediation-review.md`). For each, say whether it is still possible, then look for the nearest variant the fix does not cover: another command, another order, another file, another field, another character.
2. **Check that the regression tests prove what the triage says they prove.** Its last paragraphs give, for each commit, how many of its new tests fail against the commit before it, and classify each failure as behavioural, diagnostic or setup. Pick the tests of the findings you consider most important; say where a test would still pass with a wrong implementation, or asserts less than its name. Check also the corrections added at the end of review 10's record.
3. **Review the new mechanisms as new code.** Each is a new place for a defect:
   - the lock of the hook records shared by the stage hook and the record tool, and the agents a stage ended with running (`state.agents_lock`, `factory/hooks/stage.py`, `agent_records`, `running_agents`, `agents_open`);
   - the poll lock between `checks` and `record-decision`, and the fallback that writes only under the record lock, candidate by candidate, into the record's own round (`state.poll_lock`, `state.request_poll`, `cmd_record_decision`, `record_decision`, `note_poll_in_record`, `_note_poll_in`, the marker's round in `opened`);
   - branch names, run ids and numbers given twice in a listing, association and job commits, whole-number counts (`branch_ref`, `workflow_runs`, `_pull_request_run`, `attempt_jobs`, `resolve_workflow`, `_api_count`, `commit_statuses`);
   - record files as ordinary files in the index and the commit, and the evidence files only as the tool wrote them, before every record commit, publication and closing push, with the tool's copy of its own text (`record_modes_problems`, `evidence_problems`, `EVIDENCE`, `set_aside_foreign`, `append_record`, `written_copy`, `record_escalation`, `close`, `closing_push_problem`, `commit_records`, and the order of its checks after `b3a5246`);
   - the validation of times, of the chronology of every entry, of what a judged poll says of itself and of the kinds of a result's fields (`rules.is_time`, `_judged_poll_problems`, `_result_problem`, `_validate_run`);
   - the approval reset's three listings (`run.run_reset`, `run._after_removal`);
   - the contract checked at `begin build` and before each record commit in HEAD, the index and the working tree (`cmd_begin`, `contract_problems`, `commit_records`);
   - the catalog fixture (`next_free_version`, `give_kestrel_a_new_version`, `test_r11_15`);
   - the run's end moved by a close run again after a failed push (`close`).
4. **Classify every finding by what it needs**, in its Finding text: (a) only a factory agent working through its tools within the guard's rules; (b) a person or process running its own commands as the same user on the machine (writing hook files, Git metadata, links); (c) GitHub API or event behaviour that differs from the assumptions listed below; (d) a mistake in the owner's procedure before merging. For class (b), say whether the README's trust boundary states it fairly.
5. **Judge the one finding left as a limit, and the stated boundary.** Finding 11 of review 11 (a link outside the tree named `.env` whose target is an ordinary file of the tree, read through the file's own name) is not changed and is stated, with the two layouts of review 10's finding 11, in the README's guard section and Limits. Say whether the statement is fair and complete, and whether leaving it to a later pull request is reasonable. Say also whether the stated limit between the stage hook and `finish` (a start Claude Code delivers after the last look at the hook records) reads fairly now that they share a lock.
6. **Give a merge recommendation.** Say what, if anything, must still change before the pull request is merged, and separate it from what can follow in a later pull request. Be specific about which risks remain once it is merged and the label is added.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder; evidence tied to a commit by a digest of every file except three record files; required checks named as `<workflow file>/<job>` and found through the Actions API; accepted advisories in a text file with a reason, a pinned version and a review date; published rate tables listed in an append-only file in the repository, with no database. A branch of a factory run holds no merge commit.

The limits listed under "Limits" in `factory/README.md` (among them a hard link to a `.env` file outside the tree, kept after review 09's Part 4 because uv installs the API environment's packages as hard links, so a rule against every file with a second name would deny reading them, and the three link layouts of the findings 11 of reviews 10 and 11), and the trust boundary stated there (the rules check that a record is consistent, not that it is authentic; local hook files and the stage inputs are kept from the agents by the guard's best-effort rules, and a change made and undone inside a stage is not seen), are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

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
  - that Claude Code sends `SubagentStart` again, with the same `agent_id`, when an agent is resumed, and may send its `SubagentStop` after the orchestrator ended the stage; whether it can run two hook processes for one agent at once is not known either;
  - that a check run's `id` and a commit status's `context` identify it within one listing.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented.

## Where to look

- `docs/reviews/11-agent-factory-remediation-review.md` (the findings, and the triage's claims), then the diff: `git -C /tmp/review diff e2958af HEAD` after step 3
- `factory/records.py`, `factory/rules.py`, `factory/state.py`, `factory/hooks/stage.py`, `factory/gates/run.py`, `factory/gates/approval.py`
- `factory/tests/` (the tests named `test_r11_`, and the existing tests changed by `53f374d` and `825ce99`)
- `factory/README.md` (the status, "Local guardrails", "Records", "Limits" and "Before merging a pull request"), the last section of `docs/reviews/10-agent-factory-remediation-review.md`

## Claims to test

After the findings, give a verdict on each of these: holds, does not hold, or cannot tell, with one sentence and a file reference.

A. Every record commit holds exactly the record files the stage allows, each as an ordinary file (mode 100644, no conflict) in the index and in the commit, as the bytes the file holds and as a checkout of the commit would write them, whatever ignore rules, index flags, filters, attributes, encoding or submodule settings say, and nothing outside the run folder.
B. No record-tool command pushes a commit whose history since the verified commit touched more than `verify.md`, `decision.md` and `run.json`, or holds a merge commit, or pushes to any place but the exact one the run was bound to, or pushes a tag; no closing command creates the branch on origin, and a closing push goes only on top of a publication whose confirmation is recorded, with the branch on origin still at it.
C. `begin build` fixes the contract only on the intent the run started with and the spec `check-spec` accepted, as HEAD, the index and the working tree hold them; from then on no record-tool command commits, publishes or accepts another intent or spec, nor a history in which either changed and changed back; before the contract no verdict is committed, and a decision only when the record holds one.
D. `finish` never commits or pushes as accepted a record that `validate` would refuse in a fresh full clone of the receiving repository, however many polls the run made.
E. No order of `checks` and `record-decision` invocations, interrupted, refused, overlapping, or unable to take a lock or to remove, replace or write the note, with or without a readable policy or marker, and whichever run and round the marker names, leaves an earlier green poll as the evidence a `merge` is recorded on, except a `checks` that can neither write the note nor take the record lock, as stated; nothing writes a record without the record lock, and nothing writes to a run that has closed.
F. A required check counts only as a job of one run attempt of its own workflow file, started by the event the policy names for it, for this pull request's number, branch (a name Git accepts), commit and base, with every association and job naming that commit (for the anchor: its run name in full, with no unreadable run as new as it, and no entry sharing its run id or number); commit statuses count only from a listing whose pages (each count a whole number), statuses, contexts (in any letter case), states and combined state agree and name this commit; evidence that cannot be told apart neither starts the approver nor costs a return.
G. Through the Read, Edit, Write and NotebookEdit tools, a factory agent can neither read a `.env` file nor change a high-risk file by any name that a link inside or outside the tree gives it, whatever the order of the folders, except in the three layouts the README states; when a name cannot be established, the call is denied.
H. No write of one hook process is lost to another; no merge stands while a builder or verifier of the run has more starts than stops, a hook record cannot be read or lacks its fields, or an agent a stage ended with running has no record showing it stopped; and no accepted run has a verifier on a model any builder of the run reported, except for a start delivered after `finish` last read the hook records, as stated.
I. Every command that writes `verify.md` or `decision.md`, escalation and closing included, appends only to text the tool wrote and never through a link; every record commit, publication and closing push carries those files only as the tool last wrote them; and a `merge` is recorded only on the evidence its approver was given and on the rule determinations it was shown.
J. The approval reset never reports success when it cannot tell whether its removal took a new approval, including when an event id reappears with other contents or twice in one listing, or an event's type is missing or blank, in any of its three listings.
K. `validate` rejects every accepted record whose parts contradict each other, its chronology (every entry dated within the run, real dates and times, a publication's time), the consistency of every judged poll and the kinds of its results included, names a problem of its own for every malformed value, exits non-zero when it could not check the history it claims to check (unless asked for `--shape-only`), and never raises or prints a traceback, whatever `run.json`, `intent.md` and the output encoding are.
L. The catalog fixture gives Kestrel a new version from any version the price gate accepts, and its tests state the versions they expect.
M. The documents (`factory/README.md`, review 11's triage and its parent-run classification, the corrections to review 10's record) state nothing the code does not bear out, and the changes to existing tests (`53f374d`, `825ce99`) keep what each test was written to check.

## Output format

Return Markdown only, in English. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: review 11's findings", a table with one row per finding, 1 to 16, with the columns `#`, `Verdict` (fixed, partly fixed, not fixed, or cannot tell), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found"). Anything that is not simply fixed also becomes a finding in Part 2.

Then "Part 2: findings", a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Needs: (a) | (b) | (c) | (d), as defined in task 4
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change>
- Before merge: yes | no

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub or Claude Code behaviour you could not check.

Then "Part 3: finding 11 and the stated boundary" (a short paragraph answering task 5), then the section "Claims" with the thirteen verdicts, then "Remaining risks after merge" (a short list), and last one line: whether you would approve `c7e6614` for merging as it stands, approve it once the findings marked "Before merge: yes" are fixed, or request changes.
