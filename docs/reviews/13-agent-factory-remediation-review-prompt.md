You are an independent senior reviewer (Python, GitHub Actions security, coding-agent configuration, software supply chain). This is the TWELFTH review of the "agent factory" in this repository, and the CLOSING review of its first pull request; it will be recorded as review 13, after the records numbered 03 to 12. It checks the fixes made for the review recorded as review 12 and whether the factory's documentation claims what the code does, before the owner decides whether to approve the pull request and merge it. You are running as a Codex cloud task in a disposable container. Today is 2026-12-18.

Answer in English, in Markdown. The repository is written in English, and your answer will be recorded in it word for word.

## The commit under review

Branch `factory/phase-1-loop` of the repository `Babak73314/policypilot`, at commit `ff5c7922fc26cbe6485385acd9ea115eabb37ec7` (short `ff5c792`).

If the owner pushed the commit before starting this task, the checkout this task started with should be that branch at that commit. Two files may also be attached, for the case where the checkout is not that commit: `policypilot-phase1-ff5c792.bundle` (a Git bundle with the whole history; it needs no other repository) and `policypilot-phase1-ff5c792.tar.gz` (a `git archive` of `ff5c792`, without `docs/media` and `docs/images`).

Set up the tree you review before anything else. Do not use the network for it.

1. In your checkout (the directory the task started in), run `git rev-parse HEAD`, `git rev-parse --is-shallow-repository`, `git cat-file -e 'ff5c7922fc26cbe6485385acd9ea115eabb37ec7^{commit}'`, `git cat-file -e 'c7e6614^{commit}'` and `git cat-file -e '586c5a4^{commit}'`.
2. If the checkout holds `ff5c792` and both other commits and is not shallow, make the review tree from it:

       git clone --quiet --no-hardlinks <your checkout> /tmp/review
       git -C /tmp/review checkout --quiet --detach ff5c7922fc26cbe6485385acd9ea115eabb37ec7

   `git -C /tmp/review rev-parse HEAD` must print `ff5c7922fc26cbe6485385acd9ea115eabb37ec7`, and `git -C /tmp/review log --oneline c7e6614..HEAD` lists the commits of this round.
3. Otherwise, if the bundle is attached (`find / -name 'policypilot-phase1-ff5c792*' -not -path '/proc/*' 2>/dev/null`) and `git bundle verify <bundle>` succeeds, run `git clone --quiet <bundle> /tmp/review` and check `git -C /tmp/review rev-parse HEAD` as above.
4. Otherwise, if only the archive is attached, `gzip -dc <archive> | git get-tar-commit-id` must print `ff5c7922fc26cbe6485385acd9ea115eabb37ec7`. Put its tree on top of `c7e6614`, if your checkout holds it, as `<old>`:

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
- To run the factory's tests, run them in `/tmp/review`, which is a Git repository (one test lists its tracked files). If the API's dependencies are installed in the checkout (`<your checkout>/apps/api/.venv` exists), run `cd /tmp/review/apps/api && PYTHONDONTWRITEBYTECODE=1 <your checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider`: 1,324 tests, about 36 minutes serial on the author's machine; `-k` runs a part, for example `-k "r12_1 or r12_2"`. That environment's `policypilot` package comes from the checkout's `apps/api/src`; no file under `apps/` changed between `5884a3f` and `ff5c792`, so it is the same code whichever of them the checkout holds. Do not use `uv run`, which would try to synchronise the environment, and do not install anything.

## What happened so far

PolicyPilot is a public portfolio project: an AI copilot for a fictional multi-carrier insurance agency (FastAPI and LangGraph in `apps/api`, React in `apps/web`). Prices come only from a deterministic rating engine. From 15 December 2026 an AI coding agent (Claude Code) added a small "agent factory": coding agents change the repository from a written intent, deterministic gates decide what is acceptable, and a person approves anything risky. It is pull request 1, open and not merged, against `main` (`586c5a4`).

Eleven reviews came before this one, and after each the same coding agent changed the code. Their records are in `docs/reviews/` (03, 04, report 05, 06 to 12). The counts of findings were 24, 30, 5, 16, 17, 16, 18, 18, 16, 16 and, in review 12 of `c7e6614`, 16 again: each round's fixes added mechanisms, and the next review found problems in them. By review 12's own classification, 11 of its 16 findings needed a person or process acting as the same user on the machine (class b), 3 needed GitHub to return inconsistent data (class c), 1 was a mistake in a review record (class d) and 1 was within reach of a factory agent (class a, finding 2).

The owner therefore made review 12's round the closing round of this pull request. Its goal was that `factory/README.md` claims exactly what the code does, not that the code meets every claim. The owner classified each finding: fix (a change inside existing functions, with a regression test), narrow (the code stays; the README sentence that promised more says what the code does, and the case is listed under Limits) or defer. No new mechanism was allowed, except one small one each for findings 6 and 8, which the owner allowed. Result, per the triage: 13 fixed, 3 narrowed (7, 10, 14), and parts of 9 and 11 narrowed. Review 12's prompt, its output word for word and the triage are `docs/reviews/12-agent-factory-remediation-review-prompt.md` and `docs/reviews/12-agent-factory-remediation-review.md`. The triage also has a table of what became of each of review 12's thirteen claims (A to M), and classifies each commit's new tests on the commit immediately before it as behavioural, diagnostic or setup, with the literal and an adapted comparison given apart where they differ. The record of review 11 now ends with "Corrections after review 12".

The commits since review 12:

| Commit | Review 12 findings |
|---|---|
| `cef7170` | 1 |
| `3027e93` | 2 |
| `7084c09` | 3 |
| `968f626` | 4 |
| `144275d` | 5 |
| `7c4a52f` | 6 (the count of fallback entries in the poll note, a small mechanism the owner allowed) |
| `98711ac` | 8 (the check of every version of the evidence files a push sends, a small mechanism the owner allowed) |
| `c8833a5` | 9 (the rules digest narrowed) |
| `c3375bd` | 11 (the record with no sign of a start narrowed) |
| `a41e552` | 12 |
| `1a8064c` | 13 |
| `eca3ce0` | 15 (tests only) |
| `262b9f5` | none: the test job's limit (60 minutes), `checks --wait` (75 minutes) and the skill's text, the owner's decision on the test time |
| `ff5c792` | 16, and 7, 10 and 14 narrowed: the record of review 12 and its brief, the corrections to review 11's record, `factory/README.md` |

Nobody but their author has read these commits. The triage, the commit messages, `factory/README.md` and the comments in the code are claims to test, not evidence.

Nothing of the factory has run for real. No factory run has taken place; the hooks, the skill and the agents have never been exercised in a live Claude Code session; the record tool's `publish` and `checks` commands have only been run against a stand-in `gh` in tests. On 16 December 2026 the owner allowed `pull_request_target` for `.github/workflows/factory-anchor.yml` only, through an Actions policy of the repository; GitHub takes that workflow from `main`, so it has never run.

When this brief was written, `ff5c792` had not been pushed and its checks on GitHub had not run. Run locally against `586c5a4` on 18 December 2026, the gates gave: scope skipped (the change holds no factory run), risk failed on 61 high-risk paths with no `human-approved` label, and price passed with no difference in 36,980 cases.

The factory test job's limit was raised from 30 to 60 minutes (it ran 1,288 tests in 24 minutes 30 seconds on GitHub at `c7e6614`), and the record tool's `checks` now waits 75 minutes by default. The owner decided not to replace the price gate in the tests, not to add a parallel test runner and not to split the job in this pull request.

## What you are asked to do

This is a closing review. Its three tasks are below, in this order of importance. Do not look for new hardening in areas the README already states as a limit: report such a case only if the README states it falsely or incompletely.

1. **Look for anything a factory agent can do through its tools within the guard's rules** (class (a) below) that lets a run be accepted, a protected file be changed or read, a label be added, a push go elsewhere than stated, or evidence be other than what the README says. The agents and their tools are in `.claude/agents/`, `.claude/settings.json` and `factory/hooks/guard.py`; the agents' prompts come from `factory/state.py`. Review 12's finding 2 is the one earlier class (a) case: check its fix and its nearest variants (another role, another order of starts and stops, a resumed agent, a start between other stages).
2. **Check that every guarantee in `factory/README.md` is true as written.** Read "Local guardrails", "Records", "Limits" and "Before merging a pull request" sentence by sentence. The list in "Records" opens with a boundary that every one of its sentences shares (each check reads local files and Git metadata at one moment, and holds when no other process of the same user changes them before the step that relies on it, unless the sentence says otherwise). A sentence is false if the code does not do what it says within that boundary, or if a stated limit is narrower than what the code allows. Try the sentences you doubt; say which you tried.
3. **Check this round's fixes and their regression tests.** For each of review 12's sixteen findings, say whether the fix, or the narrowed sentence, does what the triage says, and look for the nearest variant the fix does not cover. Check the parent-run classification for the findings you consider most important, and say where a test would still pass with a wrong implementation. Check the two allowed mechanisms as new code: the count of fallback entries kept in the poll note (`state.request_poll`, `fallbacks_in`, `fallbacks_now`, `poll_problem`), and the check of every version of the evidence files in the commits a push sends (`evidence_history_problems`). Check that no existing test was weakened.

Classify every finding by what it needs, in its Finding text: (a) only a factory agent working through its tools within the guard's rules; (b) a person or process running its own commands as the same user on the machine (writing hook files, Git metadata, links, permissions, free space, or pausing a command); (c) GitHub API or event behaviour that differs from the assumptions listed below; (d) a mistake in a review record or in the owner's procedure before merging.

**Mark "Before merge: yes" only for:** a class (a) finding; a regression this round introduced (something that worked at `c7e6614` and does not now); or a statement of the documentation that is false as written. A class (b) or (c) case that `factory/README.md` already states, fairly and completely, is not a finding: put it in the list "For a later pull request" instead, with one line each. A class (b) or (c) case that the README does not state, or states too narrowly, is a finding about the documentation.

## Fixed choices (do not recommend replacing them; comment on how they are used)

Four subagents (spec-writer, builder, verifier, approver) and one skill; run state kept in git as Markdown plus `run.json`; risk by path in `factory/policy.yaml`; three deterministic gates (scope, risk, price difference) that need no configured secret and no model; a `human-approved` label that only a person adds; a person merges; one workflow on `pull_request` (tests and the three gates) and one on `pull_request_target` (scope and risk from the base branch, and the withdrawal of a stale label); gates and hooks on the Python standard library only, with a strict YAML subset; the verifier on a different model from the builder; evidence tied to a commit by a digest of every file except three record files; required checks named as `<workflow file>/<job>` and found through the Actions API; accepted advisories in a text file with a reason, a pinned version and a review date; published rate tables listed in an append-only file in the repository, with no database. A branch of a factory run holds no merge commit. The test job's layout and its 60-minute limit are the owner's decision for this pull request.

The limits listed under "Limits" in `factory/README.md`, including the list "Left for a later pull request (review 12)", and the trust boundary stated there and at the head of "Records", are known. Report one of them only if the documentation understates it or the code makes it worse than stated.

## Facts you may not be able to check

- Checked against the official Claude Code documentation on 2026-12-15, and the settings file was accepted by `claude doctor` (CLI 2.1.348): the subagent and skill front matter, the hook configuration in `.claude/settings.json`, the `PreToolUse` deny output, the `SubagentStart` and `SubagentStop` inputs, the permission rule syntax, `attribution.sessionUrl`, and the model aliases. Do not flag these as wrong merely because they post-date your training data.
- The GitHub changelog of 2 November 2026 says that `pull_request_target` is blocked by default in public repositories from 2 December 2026 unless an Actions event policy allows it, and that a policy can target single workflow files.
- The factory test job took 3 minutes 48 seconds on GitHub's runner on 16 December 2026 (755 tests) and 24 minutes 30 seconds on 18 December 2026 at `c7e6614` (1,288 tests).
- NOT checked against documentation, so treat each as an assumption and say which of your findings depend on it:
  - which copy of a workflow `pull_request_target` runs and what it checks out by default; that a step output cannot be changed by a later step; that `pull-requests: read` reads a pull request's labels;
  - that `pull_request.updated_at` of an `opened`, `reopened` or `synchronize` payload is not later than the head change, and that issue events list `labeled` and `unlabeled` entries with `id` and `created_at` in GitHub's own order, completely and promptly;
  - that removing a label through the API removes it by name, whichever addition it came from;
  - that the Actions API lists workflow runs for a head commit and event newest first, with `path`, `event`, `head_sha`, `head_branch`, `pull_requests` (with `number`, `head.ref` and `base.ref`), `display_title`, `run_number`, `run_attempt`, `status` and `conclusion` as the record tool reads them, and the jobs of one attempt with `total_count`, `run_id` and `run_attempt`;
  - that a `pull_request_target` run is listed with the base branch's name as `head_branch` and with the workflow's `run-name` as `display_title`, and that a `pull_request` run lists its pull request in `pull_requests`;
  - that a check run carries `check_suite.id` and `app.id`, and that the combined commit status lists its statuses page by page with `total_count`;
  - that a job stopped at its `timeout-minutes` does not end in success;
  - that Claude Code sends `SubagentStart` again, with the same `agent_id`, when an agent is resumed, and may send its `SubagentStop` after the orchestrator ended the stage; whether it can start two agents from one prompt at once, deliver a start late, or run two hook processes for one agent at once is not known either;
  - that a check run's `id` and a commit status's `context` identify it within one listing.
- The layout of the subagent transcript that `factory/hooks/stage.py` reads is undocumented.

## Where to look

- `docs/reviews/12-agent-factory-remediation-review.md` (the findings, the triage, the table of claims and the parent runs), then the diff: `git -C /tmp/review diff c7e6614 HEAD`
- `factory/README.md`, all of it
- `factory/records.py`, `factory/rules.py`, `factory/state.py`, `factory/hooks/stage.py`, `factory/hooks/guard.py`, `factory/gates/run.py`, `factory/gates/approval.py`, `.claude/agents/`, `.claude/settings.json`, `.claude/skills/factory/SKILL.md`
- `factory/tests/` (the tests named `test_r12_`)
- the last section of `docs/reviews/11-agent-factory-remediation-review.md`

## Output format

Return Markdown only, in English. Start with a 3-5 sentence overall assessment, which also names the tree you reviewed.

Then "Part 1: review 12's findings", a table with one row per finding, 1 to 16, with the columns `#`, `Verdict` (fixed, narrowed fairly, partly fixed, not fixed, or cannot tell), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found"). A row that is not "fixed" or "narrowed fairly" also becomes a finding in Part 2 when it meets the rule for findings above, and otherwise goes in the list for a later pull request.

Then "Part 2: findings", a numbered list, most severe first. For each finding use exactly this shape:

### <n>. <short title>
- Severity: Critical | High | Medium | Low
- File(s): <path:line or path with function name>
- Needs: (a) | (b) | (c) | (d), as defined above
- Kind: class (a) | regression | false documented statement | other
- Finding: <what is wrong, concretely, with the input or the sequence of steps that triggers it>
- Recommendation: <specific change; for a documentation finding, the sentence as it should read>
- Before merge: yes | no

Verify each finding against the code before reporting it. Skip findings you are not reasonably confident about, skip style-only remarks, and do not pad. Say in the finding when it depends on GitHub or Claude Code behaviour you could not check.

Then "Part 3: the README's guarantees": a table with one row per section of `factory/README.md` you checked ("Local guardrails", each bullet of "Records", the paragraphs on `validate`, each bullet of "Limits", "Before merging a pull request"), with the columns `Section`, `Verdict` (true as written, false, or cannot tell) and `Evidence` (what you tried or read).

Then "For a later pull request": the class (b) and (c) cases you found that the README already states, one line each, with the README sentence that states it.

Then "Remaining risks after merge" (a short list), and last one line: whether you would approve `ff5c792` for merging as it stands, approve it once the findings marked "Before merge: yes" are fixed, or request changes.
