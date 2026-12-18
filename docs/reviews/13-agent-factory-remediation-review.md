# Review 13: Codex review of the remediation of review 12

- Date: 2026-12-18
- Reviewer: OpenAI Codex, as a cloud task, run once. The model and its settings were
  not recorded.
- Scope: branch `factory/phase-1-loop` at commit `ff5c792`: the fourteen commits that
  answered the sixteen findings of [review 12](12-agent-factory-remediation-review.md)
  (`cef7170` to `ff5c792`), on top of `c7e6614`, against `main` at `586c5a4`
- Brief: [`13-agent-factory-remediation-review-prompt.md`](13-agent-factory-remediation-review-prompt.md)

The brief calls this the twelfth review of the factory and the closing review of its
first pull request: it is the twelfth independent review of it, numbered 13 here
because 05 is the remediation report. The brief recorded here is the one the author
prepared for this review on 18 December 2026 and left in the review package of
`ff5c792`. The owner supplied the review's output in a file that also held notes of
the reviewer's reproductions and the instructions for this round; the text as sent to
the reviewer was not among it, so whether the brief was sent unchanged is not recorded.
The output below is the text between the two markers that file put around the report,
copied unchanged; the reproduction notes are not recorded here.

The commits were not on GitHub when the review ran. The reviewer cloned the attached
Git bundle with its whole history (step 3 of the brief), ran 1,035 of the 1,324 factory
tests (every new test, every test outside `test_records.py` and 47 record-tool tests;
all passed), ran the local gates against `586c5a4`, and reviewed that clone offline,
running code in disposable repositories with local bare remotes, synthetic hook events
and stand-in GitHub responses. Part 1 of its output judges each finding of review 12
again, with its own runs of the triage's parent comparisons, Part 2 lists what it
found, each with the access it needs ((a) a factory agent through its tools, (b)
same-user local access, (c) GitHub API behaviour, (d) a mistake in a procedure or a
record) and its kind, Part 3 judges each guarantee of `factory/README.md`, and a list
names what it accepts for a later pull request.

The review is reproduced verbatim below, followed by the triage, which is the author's
and not part of the review.

---

## Raw review output

I reviewed `/tmp/review` at `ff5c7922fc26cbe6485385acd9ea115eabb37ec7`, using **step 3** of the brief. The original checkout was a non-shallow checkout of `586c5a4` that lacked both review commits, so I verified the supplied Git bundle, cloned its complete history and confirmed all fourteen commits since `c7e6614`. All 36 new regression tests passed, and I reproduced the reported parent failures, but I also found agent-accessible gaps in the guardrails, a regression in the handling of agents that cross stages, and several guarantees that remain stronger than their implementation. **I would request changes before merging**, with the next work confined to the demonstrated defects and corrections to the documentation.

## Part 1: review 12's findings

I ran 1,035 distinct tests of the 1,324 collected at `ff5c792`. All passed. These included every new test, every test outside `test_records.py`, and 47 additional record-tool tests covering overlapping hooks, resumed agents, poll ordering, fallback locking, evidence files, chronology and contract checks. I did not repeat the remaining 289 record-tool tests. Ruff, the format check and mypy passed.

I also ran the local gates in a separate clone against `586c5a4`. Scope was skipped, risk failed on 61 high-risk paths without the label, and price passed with no difference in 36,980 cases. The result agrees with the supplied report. All GitHub and Claude Code behaviour tested below used stand-ins or synthetic events.

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | fixed | Both interference tests passed. `factory/records.py:1254–1272,1918–1931,3391–3397,3414–3464` passes the resolved commit through the checks and the push. Both parent tests demonstrated publication of the wrong commit. | None found within the stated boundary. |
| 2 | partly fixed | Both regressions passed. I also delivered a verifier start after the decision, a resumed verifier with two starts and one subsequent stop, and a late verifier reporting the builder's model. Each withdrew acceptance. `factory/records.py:929–993,1586–1610` | A previously unplaced builder that stops inside a subsequent build remains open in the earlier build. An additional agent reporting no model can also be hidden by the stage's other model reports. |
| 3 | partly fixed | All three regressions passed and failed behaviourally on the parent. `factory/records.py:2158–2173,2342–2367` rejects `HEAD`, `@` and non-object job entries. | An additional job object with valid identifiers but no job fields, or an undefined conclusion, can still produce a green poll. |
| 4 | fixed | Both defects and the positive control behaved as intended. The selected SHA is in `run_state`, is checked for shape, and is used for the job reads. `factory/records.py:2274–2282,2331–2339,2461–2485` | No further defect found in the two-read SHA comparison. The relationship between the anchor's execution SHA and the base in its title remains unconfirmed. |
| 5 | fixed | Both append interference tests passed. `factory/records.py:427–466,1855–1884,3126–3147,3198–3225` compares the bytes read through the descriptor and returns the digest of the bytes written. The callers retain it. | None found within the stated boundary. |
| 6 | partly fixed | The original fallback interleaving now refuses approval, and a subsequent clean poll succeeds. `factory/records.py:1447–1467,2588–2619,2694–2706`, `factory/state.py:176–210` | Two ordinary successful requests can still be recorded in reverse registration order. The earlier one can displace the later result, although approval then fails closed. The new preliminary read also contradicts the documented order. |
| 7 | narrowed fairly | I made the note, work directory and run directory unwritable while leaving the existing locks writable. The refused poll left the previous note intact and `record-decision` accepted the previous poll. `factory/README.md:319–323,531–535` now describes this. | None beyond the stated storage limitation. |
| 8 | fixed | Both negative tests and the two-round control passed. I separately committed and restored foreign `decision.md` text after a return. Publication refused it and the bare remote lacked the offending commit. `factory/records.py:1921–1926,2981–3023,3460–3463` | The mechanism deliberately covers only the two evidence files. Other reverted changes can still reach origin, including protected files changed before the gates. |
| 9 | partly fixed | All six end-to-end cases and the five unit cases passed. `factory/rules.py:701–754,947–966,1074–1097,1119–1147` addresses the reported missing lists, failed retained result and principal ordering defects. The rules-digest limitation is accurately stated at `factory/README.md:428–430`. | Earlier judged polls can lack their identifiers or claim an invented required job. Publication confirmation can occur after the recorded merge. |
| 10 | partly fixed | I reproduced the local override and the receiving clone's validation failure. `factory/records.py:669–672,775–814` uses this machine's attributes, as `factory/README.md:253–256,536–539` now says. | The guard itself permits the builder to write `.git/info/attributes`. The restriction of this case to an independently acting same-user process is too narrow. |
| 11 | fixed | Seven unit cases and the end-to-end case passed. The literal parent comparison gave four behavioural failures and four passes. `factory/records.py:1032–1080` now considers the counts before the timestamps. | The stated no-start limitation remains. A separate regression in the new processing of malformed stage identifiers is reported below. |
| 12 | fixed | Both regressions passed and failed behaviourally on the parent. `factory/records.py:1504–1526,1707–1744` uses one spec reading and rechecks the existing contract on later builds. | None found within the stated boundary. |
| 13 | partly fixed | All three new cases passed. `factory/gates/approval.py:109–166` checks supplied IDs, blank names and repeated IDs. `factory/gates/run.py:499–525` checks each listing before trusting its apparent freshness. | A first, individually readable stale listing and a second, individually readable fresh listing can contradict one another without a failure. |
| 14 | narrowed fairly | I reproduced the external `.env` intermediary with an external target. The guard denied the link and allowed the target under its direct name. `factory/README.md:139–143,465–469,540–541` covers this layout. | None found in the narrowed intermediary claim. Search patterns have a separate problem. |
| 15 | fixed | `factory/tests/test_price.py:675–716` increments the suffix without converting the complete number. The literal parent comparison passed and the adapted comparison with the old helper raised the 4,300-digit conversion error. | None found. |
| 16 | fixed | I repeated the `27d25a8` tests against `e2958af`. The literal comparison gave three behavioural failures and four `KeyError` setup failures. The adapted comparison gave six behavioural failures and one pass. `docs/reviews/11-agent-factory-remediation-review.md:414–442` now records the distinction correctly. | None found in the correction. |

### Parent runs and the strength of the tests

I obtained the following results using the tests of the fixing commit against the implementation immediately preceding it, in separate disposable trees.

| Finding | Fix | Literal comparison |
|---|---|---|
| 1 | `cef7170` | 2 behavioural failures |
| 2 | `3027e93` | 2 behavioural failures at the intermediate assertions. Removing those assertions produced 2 behavioural failures at the recorded merge. |
| 3 | `7084c09` | 3 behavioural failures |
| 4 | `968f626` | 2 behavioural failures, 1 control passed |
| 5 | `144275d` | 2 behavioural failures |
| 6 | `7c4a52f` | 1 behavioural failure |
| 8 | `98711ac` | 2 behavioural failures, 1 control passed |
| 9 | `c8833a5` | 1 end-to-end test exposed all 6 missed cases, 4 unit failures, 1 control passed |
| 11 | `c3375bd` | 4 behavioural failures, 4 passes |
| 12 | `a41e552` | 2 behavioural failures |
| 13 | `1a8064c` | 3 behavioural failures |
| 15 | `eca3ce0` | 1 pass. With the old helper restored, 1 behavioural failure. |

The parent classifications in review 12 are supported by these comparisons.

I found no weakened assertion in an existing test. The existing lines removed from the test modules are confined to the implementation and description of `next_free_version`. The other test changes are additions.

There are limits to what the new tests establish:

- **Finding 2.** The new tests place an agent outside a stage and leave it there. An implementation that never reconciles its subsequent placement passes both tests.
- **Finding 3.** The non-job case supplies `null`. Checking only that every entry is a dictionary passes the test without establishing that every dictionary describes a job.
- **Finding 6.** The original sequence tests whether the approver can begin. It does not test that the earlier poll cannot displace a later ordinary poll, or that the same protection is applied independently at decision recording.
- **Finding 8.** Both negative cases use `verify.md`. An implementation checking only that filename would pass them. The separate `decision.md` experiment above supports the actual implementation.
- **Finding 9.** A validator that checks only the six amended fields and comparisons passes while accepting the additional contradictions below.
- **Finding 13.** The new cases do not require reconciliation of two individually readable listings when the second look avoids removal.

The test-job change is consistent across `.github/workflows/factory-gates.yml:55`, `factory/records.py:3815–3819` and `.claude/skills/factory/SKILL.md:75–80`. The job has 60 minutes and the default polling period is 75 minutes. I found no reason to change the owner's chosen test layout in this pull request.

## Part 2: findings

### 1. A builder can change a protected file and publish the reverted change in history

- Severity: High
- File(s): `factory/hooks/guard.py:82–96,734–747,816–819,1002–1017`, `factory/gates/sources.py:116–117`, `factory/gates/scope.py:33–55,96–105`, `factory/gates/run.py:75–79`, `factory/README.md:61–68,143–147,187–188`
- Needs: (a)
- Kind: class (a)
- Finding: In a disposable build whose spec permitted `docs/`, the guard allowed a normal pytest invocation with its log file directed to `factory/README.md`. Pytest truncated that protected file to zero bytes. The guard also allowed the builder's subsequent staging, commit and ordinary revert. I completed the run with an in-scope test file as the final change. Scope, risk and price passed, the decision was `merge`, and `finish` closed the run as accepted. The receiving bare repository contained the intermediate commit with the empty protected file. The output-option list misses pytest's log file, and the scope and risk checks use the net change for ordinary implementation paths. The history check before publication covers later commits and the two evidence files, leaving this earlier protected change unexamined. This used the actual guard and local Git, without a separate process changing files behind the tool's back. Live Claude Code permission handling was not exercised.
- Recommendation: Cover pytest's log output and equivalent supported output options in the guard. More importantly, apply the existing scope and high-risk path checks to the implementation commits after the contract as well as to the net change, accounting separately for the record tool's permitted files. Add a test that checks both the final verdict and whether the receiving repository contains a reverted protected change.
- Before merge: yes

### 2. The builder can edit Git metadata that controls the verifier's evidence

- Severity: High
- File(s): `factory/hooks/guard.py:465–534,750–768`, `factory/policy.yaml` under `high`, `factory/records.py:669–672,1815–1820`, `factory/README.md:126–147,528–539`
- Needs: (a)
- Kind: class (a)
- Finding: The builder's `Write` request for `.git/info/attributes` passed the guard. In a disposable run I used a local attribute to mark the ordinary text file being changed as binary. The verifier's generated diff then contained only the binary-files-differ message for that file. The run passed the gates, was accepted and validated. I also repeated finding 10 with a committed CRLF requirement in the fixture and the local override made during the build. The guard permitted the override, local validation passed, and validation in the receiving clone failed. The actual repository does not currently require that conversion. Separately, the guard allowed a branch-creating `git checkout` with a trailing path separator and no paths, and Git switched the active build to the new branch. The guard treats the presence of `--` as sufficient evidence of a path checkout. These results contradict the restriction of Git metadata interference to class (b) and the stated branch-movement rule. Claude Code's additional treatment of writes to `.git` was not tested.
- Recommendation: Deny factory-agent file edits to the repository's Git administrative directories and reject Git commands that change configuration, refs or the current branch. Recognise a path checkout only when it actually has a path and no branch-changing option. Add guard tests for these cases and retain the local-attributes limitation for independently acting processes. Explain that the verifier receives Git's rendered diff and that some changes require inspection of the files themselves.
- Before merge: yes

### 3. A search pattern can select an `.env` file the guard would deny by name

- Severity: High
- File(s): `factory/hooks/guard.py:116–118,447–462`, `.claude/settings.json` under `PreToolUse`, `factory/README.md:123–126,463–469`
- Needs: (a)
- Kind: class (a)
- Finding: I created an ignored `.env` containing a synthetic marker. A verifier's direct `Read` was denied. A `Grep` request searching the repository with a character-class pattern selecting the same file passed the guard. Running ripgrep with that file filter returned the marker from `.env`, despite the ignore rule. For a search filter, the guard tests the spelling of the pattern rather than the names it can select. No prepared links or same-user interference were needed. The guard decision and ripgrep behaviour are verified. Whether Claude Code independently filters the results of that particular search was not checked in a live session.
- Recommendation: Apply the protected-name rule to the files selected by a search, or restrict search inputs to forms whose selection can be checked safely. Add a regression using a synthetic ignored file and a matching pattern. Until that is enforced, say “The guard denies direct reads of recognised `.env` paths. It does not establish that directory searches and file filters exclude every such file.”
- Before merge: yes

### 4. A missing model report can be hidden by another agent's report

- Severity: High
- File(s): `factory/records.py:916–976,1645–1655`, `factory/rules.py:230–273`, `factory/README.md:201–218`
- Needs: (a)
- Kind: class (a)
- Finding: The guard accepted two starts with the same valid build prompt. I delivered two builder lifecycles within the build, one with a model report and one with no transcript. The stage recorded two captured agents and correctly omitted the token total, but it retained only the known model. With a different reported verifier model the tool recorded independence as `different`, accepted the merge, pushed the record and validated it. I obtained the same independence result with an additional verifier starting and stopping between stages without a model report. `_models` asks whether each stage has at least one reported model. It cannot tell whether every agent reported a model. This depends on Claude Code admitting the additional start and delivering the incomplete report, neither of which I could confirm live.
- Recommendation: Preserve whether every participating builder and verifier supplied model evidence, including agents reconciled after the stage. Use `not established` whenever that evidence is incomplete, while continuing to block a known conflict. Add a mixed known-and-unknown agent test. If the owner retains the current representation, replace the guarantee with “Independence is assessed from the union of models reported by each stage. A missing report from one agent can be hidden by another report in that stage.”
- Before merge: yes

### 5. An agent that stops in a later build can remain permanently open in the earlier one

- Severity: Medium
- File(s): `factory/records.py:935–965,979–993,1032–1042,1596–1610`, `factory/hooks/stage.py:168–191`
- Needs: (a)
- Kind: regression
- Finding: I delivered a builder start after round one's build had ended, allowed the approver to return the change, and delivered that builder's matching stop during round two's build. Its hook record then had one start, one stop and a valid round-two stage identifier. Round one continued to list the agent as open, and round two reported zero running agents. The proposed merge was escalated because the round-one builder was supposedly still running. The identical sequence using the `c7e6614` implementation closed as accepted. Once the agent acquires a known stage identifier, `unplaced` stops returning it to the earlier stage, so `open_agents` never receives the proof that the previously open agent stopped. Whether Claude Code delivers this ordering remains unconfirmed.
- Recommendation: When reconciling an ended stage, include the current records of agents already listed in that stage's `agents_open`, even if they have subsequently acquired another stage identifier. Retain their model reports. Add the two-round sequence with a matched stop, an unmatched start and a conflicting reported model as separate cases.
- Before merge: yes

### 6. The approval reset can pass on two contradictory readable listings

- Severity: Medium
- File(s): `factory/gates/run.py:499–525`, `factory/gates/approval.py:160–204`, `factory/README.md:500–513,555–560`
- Needs: (c)
- Kind: false documented statement
- Finding: I supplied a first listing containing a stale approval and a second listing containing a fresh approval under the same event ID but with a different creation time. Both individual listings were readable. The reset returned success and kept the label. I repeated the experiment with the old event missing and a different fresh event in its place, with the same result. The reconciliation between the listings runs after removal, and neither sequence reaches removal. The documented exception covers an unreadable first listing. Here the first listing was readable. This depends on GitHub returning inconsistent event histories.
- Recommendation: Reconcile a readable first listing with the second before accepting the fresh-label shortcut. Alternatively, narrow the guarantee to “If the second listing is individually readable and shows a later approval, the reset can keep the label without reconciling that listing with the first. Missing or changed earlier events are detected when the reset reaches its post-removal reconciliation.”
- Before merge: yes

### 7. Job objects that do not describe usable jobs can still produce a green poll

- Severity: Medium
- File(s): `factory/records.py:2342–2375,2377–2406`, `factory/rules.py:480–509`, `factory/README.md:333–334,353–359`
- Needs: (c)
- Kind: false documented statement
- Finding: I added an extra object to the selected anchor attempt's jobs, adjusted `total_count`, and supplied a unique job ID and matching run ID and attempt. With no name, status or conclusion, the poll finished green. I then supplied a completed `factory-approval-reset` job with an undefined conclusion. That poll also finished green, and the run was accepted and published. The listing check establishes object type and identity, while conclusion checks are applied to matched required jobs. The README says listings must contain jobs only and that a job ending without a defined conclusion leaves the poll unfinished. This requires GitHub to supply malformed or contradictory job data.
- Recommendation: Validate the basic name, status and completed conclusion of every job before matching required jobs, or write “Every listed job must be an object with a unique positive ID and the selected run and attempt. The completed-conclusion check applies to required jobs and the commit's check runs.” Include an extra malformed object in the regression tests.
- Before merge: yes

### 8. Validation accepts earlier polls without their promised identities and accepts an impossible confirmation order

- Severity: Medium
- File(s): `factory/rules.py:629–643,701–754,947–966,1080–1097,1119–1147`, `factory/README.md:390–426`
- Needs: (b)
- Kind: false documented statement
- Finding: I started with a genuine accepted record and independently inserted an earlier successful judged poll without `poll`, `head_commit` or `base_commit`, an earlier successful poll whose required list and matching result named a job absent from the policy, and an earlier successful poll with empty required and result lists. Each validated. I also set the publication's `confirmed_at` later than the accepted poll and merge, within an extended run end. That validated too. The general poll checks validate identifiers when present. The stronger identity and policy checks apply to the accepted poll. The new ordering compares `published.at` and omits `published.confirmed_at`. These are contradictions inside the record and do not require changes during a check.
- Recommendation: Require the promised identifiers on judged polls and check retained required-job identities against the policy. Include publication confirmation in the accepted chronology. If the owner chooses narrower documentation, say “The accepted poll is checked against the policy and must identify its poll, head and base. Earlier judged polls are checked for summary and result consistency with their own lists. Their identifiers are checked when supplied. Publication confirmation must follow publication within the run, but its order relative to the poll and decision is not checked.”
- Before merge: yes

### 9. An older ordinary poll can displace a newer completed poll

- Severity: Medium
- File(s): `factory/records.py:1447–1467,2599–2619,2694–2724,2776–2808`, `factory/state.py:176–210`, `factory/README.md:299–325`
- Needs: (b)
- Kind: false documented statement
- Finding: I paused request A after its note and before it acquired the record lock. Request B wrote a later note and completed successfully. A then resumed, recorded its own result after B and also printed `checks: all green`. The note still named B and the record's latest poll named A. `begin approve` correctly refused, but B's usable result had been displaced. The README explicitly says the older poll is dropped. The new fallback count also reads the marker, working policy and record before writing the note, contrary to the opening sentence of this bullet. Finally, `finish` accepted and pushed a completed round-one run whose active marker I had changed to round 55. The round comparison is in `opened`, which the closing path does not use.
- Recommendation: Check the request identity before inserting the initial poll entry and before recording completion, or document the fail-closed behaviour precisely. A suitable replacement is “Before taking the record lock, `checks` attempts to count earlier fallback entries and then writes its request note. Concurrent polls can be recorded out of request order. A mismatch between the latest record and the note prevents approval until another poll succeeds. Commands using `opened` check the marker's round. Closing uses the recorded decision and run state.”
- Before merge: yes

### 10. A malformed stage identifier now raises an exception during reconciliation

- Severity: Medium
- File(s): `factory/records.py:929–940,979–993,1015–1026`, `factory/README.md:209–223`
- Needs: (b)
- Kind: regression
- Finding: I appended a JSON object to the `stage_ids` list of an otherwise complete builder hook record. `end build` raised `TypeError: unhashable type: 'dict'` in the newly introduced `unplaced` function. The same experiment completed the stage on `c7e6614`. `agent_records` verifies that `stage_ids` is a list, but the new code assumes that its elements are hashable. A damaged hook record therefore interrupts reconciliation instead of being counted conservatively. `abort` remained available in the experiment.
- Recommendation: Validate the elements of `stage_ids` and the individual stage identifier fields when reading the hook record. Classify a structurally invalid record as unreadable and retain the existing conservative running-agent behaviour. Add a malformed-element regression.
- Before merge: yes

### 11. The owner's merge procedure overstates label withdrawal and the effect of rerunning stale checks

- Severity: Medium
- File(s): `factory/README.md:107–112,562–581`, `.github/workflows/factory-anchor.yml:25–54`, `factory/gates/run.py:337–359`, `factory/gates/approval.py:63–80`
- Needs: (d)
- Kind: false documented statement
- Finding: Step 2 says a subsequent push withdraws the label. On this bootstrap pull request the anchor is absent, so there is no reset job to withdraw it. The attached PR description correctly acknowledges that distinction. Step 4 also says to run the gates again if `main` moves. An anchor run retains the base identity of its triggering event and explicitly rejects a different live base commit. Rerunning that old event cannot establish a successful judgment against the new base. This conclusion uses the stated assumptions about the workflow source and event identity. Actual GitHub event delivery was not tested.
- Recommendation: Replace those instructions with “After any further push, review the new head and ensure a fresh approval-label event occurs for it. On the bootstrap pull request, remove a surviving old label yourself before adding it again. If `main` moves, obtain new runs whose triggering event identifies the current base and reviewed head. Confirm those identities before merging. Rerunning a stale event is insufficient.” Make the bootstrap exception apply explicitly to the anchor and reset requirements of steps 2 and 3.
- Before merge: yes

## Part 3: the README's guarantees

The verdicts below apply to the written guarantees within the stated trust boundary. A successful local experiment with a stand-in establishes what the implementation does with those inputs. It cannot establish what the real services will send.

### Local guardrails and the loop

| Section | Verdict | Evidence |
|---|---|---|
| Status and bootstrap, lines 6–38 | cannot tell | The review records and workflow history agree with the account. Repository event policy, past GitHub timings and the absence of live sessions cannot be established offline. |
| The loop, lines 42–55 | false | The four agent definitions and skill implement the stated division of roles. The builder's effective tool permissions permit the changes demonstrated in findings 1 and 2. |
| Scope, lines 61–64 | false | `factory/gates/scope.py:33–55,96–105` checks ordinary paths in the net change. The reverted protected file in finding 1 was outside the spec and reached origin. |
| Risk and label, lines 65–76 | false | The protected-path and label checks operate on the stated event and net change. The reverted protected change and bootstrap withdrawal exception prevent the broader claim from holding. |
| Price difference and its coverage, lines 77–98 | true as written | The price and catalog tests passed. The independent full-grid local run priced 36,980 cases identically. The service and database exclusions are stated. |
| Workflow division and bootstrap, lines 100–112 | true as written | The workflow files separate the approval step, the pricing job and the API-based anchor. The local gate identified bootstrap. Actual GitHub workflow selection remains an assumption. |
| Anchor identity and movement, lines 114–119 | cannot tell | The title parsing and base/head checks are present. The actual API's representation of the anchor has not been observed. |
| Local guardrails, lines 123–143 | false | Direct reads and the explicitly narrowed link cases behave as described. A search filter selecting an ignored `.env` passed the guard. |
| Local guardrails, lines 143–152 | false | Pytest log output, the Git administrative-file edit and the branch-changing checkout passed the guard. The role restrictions, fixed prompt comparison and stop-file handling are present. |

### Records

| Section | Verdict | Evidence |
|---|---|---|
| Record contents, times, tokens and costs, lines 156–161 | true as written | `factory/hooks/stage.py:48–124` and `factory/records.py:1575–1655` use hook times, recorded usage and explicit reasons for absent values. The synthetic incomplete-report case omitted token totals. |
| Shared boundary, lines 163–168 | false | The timing qualification is appropriate. The division of responsibilities needs to acknowledge that the builder itself can modify Git metadata through guard-permitted tools. |
| 1. Implementation digests, lines 170–175 | true as written | `factory/records.py:337–391,3291–3333` hashes the tree entries except the three mutable files and checks intervening commits. The push-interference regressions passed. |
| 2. Captured verdicts and proposals, lines 176–179 | true as written | `factory/records.py:1089–1125,1586–1592,1670–1682` and `factory/rules.py:364–424` distinguish captured messages from orchestrator input. The relevant resume and fallback tests passed. |
| 3. Required checks, lines 180–186 | true as written | `factory/rules.py:164–228,480–550` examines required individual results and other checks separately. The stronger claim about malformed extra jobs occurs in the workflow-resolution bullet below. |
| 4. Publication and destination, lines 187–197 | false | The configured and effective URL checks, destination digest and exact push are implemented at `factory/records.py:1128–1232`. The claims about publishing only what the verifier read are too broad given findings 1 and 2. |
| 5. Fetched base, lines 198–200 | true as written | `factory/records.py:1344–1373` uses a full fetch refspec and compares the selected base with `FETCH_HEAD`. The acceptance rules require the fetched source. |
| 6. Agent independence and lifecycle, lines 201–223 | false | The added unplaced-agent checks and unmatched-start count work for the original cases. Findings 4, 5 and 10 demonstrate incomplete model evidence, a stale running count and malformed-record handling. |
| 7. Contract and intervening history, lines 224–246 | true as written | `factory/records.py:541–581,618–649,1504–1526,1707–1744` checks the fixed contract and uses the same spec bytes for the recorded digest. Both new regressions and the earlier contract tests passed. |
| 8. Record commits and evidence-file history, lines 247–274 | true as written | `factory/records.py:704–895,2952–3023` checks staged bytes, modes, checkout conversion and every committed version of the two evidence files. I verified refusal of restored foreign text in both filenames. The local Git qualification is necessary. |
| 9. Size and retained results, lines 275–279 | true as written | `factory/records.py:242–277,2791–2808,3737–3759` applies the size and depth reader before writing, compacts superseded results and refuses an oversized judged poll. The opening claim here concerns what `validate` can read, not all of its semantic checks. |
| 10. Closing push, lines 280–295 | true as written | `factory/records.py:1209–1232,3382–3464` checks publication confirmation, the branch on origin, ancestry, evidence history and the lease. The closing interference test confirmed that a subsequently added commit was not pushed. |
| 11. Verifier inputs, lines 296–298 | true as written | `factory/records.py:1527–1539,1662–1669,1829–1850` checks the contract, diff and combined inputs at the documented points. This binds the files supplied, independently of the completeness of Git's rendering of the diff. |
| 12. Poll request and locking, lines 299–325 | false | The fallback-count fix works on its reported sequence and both unwritable-storage gaps are documented. The preliminary read, ordinary request-order experiment and wrong-round closing experiment contradict other sentences in the bullet. |
| 13. Workflow and status resolution, lines 326–365 | false | The reserved-name and selected-SHA fixes work. `attempt_jobs` still admits incomplete job objects, and the conclusion check applies to matched required jobs. Both malformed extra-job experiments finished green. |
| 14. Approver inputs and rule determinations, lines 366–382 | true as written | `factory/records.py:1406–1444,1543–1566,2828–2899,3055–3148` binds the review inputs, checks their digests again, and compares the rule determinations before recording. The stated between-read limitation applies. |
| 15. Final decision and closing validation, lines 383–388 | true as written | `factory/records.py:3251–3351` rechecks acceptance using `folder_problems` and the history checks. Late conflicting verifier evidence withdrew acceptance. The local checkout limitation is now explicit. |
| `validate`: accepted evidence and identities, lines 390–405 | false | The final accepted evidence receives the stronger checks. The supposed policy identity of every retained required job did not hold for the earlier judged poll I inserted. |
| `validate`: stages, polls and chronology, lines 405–426 | false | The new tests establish the amended list, count and time comparisons. The missing poll identifiers and publication-confirmation ordering in finding 8 remain accepted. |
| `validate`: rules digest and Git history, lines 427–438 | true as written | `factory/rules.py:837–841` checks the form and location of the rules digest. `factory/records.py:3484–3585` checks the named commits, ancestry, contract and spec metadata. The inability to reconstruct the displayed rules is now stated. |
| `validate`: malformed values, encoding, size and shallow clones, lines 438–447 | true as written | `factory/records.py:3504–3519,3621–3759` checks commit shapes before Git calls, reports malformed records and distinguishes unchecked shallow history from successful full validation. |
| Public-data checks, lines 449–455 | true as written | `factory/public.py` implements pattern-based detection and redaction. The record tool checks the staged content at `factory/records.py:775–799` and redacts the message text. The limitation on unrecognised forms is explicit. |

### Limits

| Section | Verdict | Evidence |
|---|---|---|
| Shared GitHub identity, lines 459–461 | cannot tell | The local configuration is consistent with the owner's account. Actual GitHub identity and permissions were unavailable offline. |
| Absence of branch protection, line 462 | cannot tell | Repository settings could not be inspected under the offline rule. |
| Shell and file guard limitations, lines 463–469 | false | The warning about shell parsing is appropriate. The listed file-rule gaps omit search-pattern selection and direct Git administrative-file edits. |
| Hook locking and late delivery, lines 470–475 | false | The lock serialises updates and the delivery qualification is fair. The new reconciliation can retain a stopped agent indefinitely or raise on a malformed stage identifier. |
| Local hook evidence and temporary input changes, lines 476–481 | true as written | `factory/hooks/stage.py:158–207` and the stage input comparisons establish the stated local evidence boundary. |
| Pricing and dependencies, lines 482–489 | true as written | The snapshot code and the workflow execute the recorded sides using the documented arrangements. There is no claim of isolation from deliberately deceptive pricing code. |
| Seeder and catalog history, lines 490–497 | true as written | The catalog tests passed and `git log -- data/seed/products.yaml` showed only `a456c65`. The database exclusion is explicit. |
| Anchor checkout, lines 498–499 | cannot tell | `factory/gates/run.py:380–389` records the checkout SHA. The workflow relies on GitHub's default checkout behaviour, which this review could not establish. |
| Approval reset, lines 500–513 | false | The three new tests passed. The two readable yet contradictory listings in finding 6 passed without reconciliation. |
| Label-read timing, lines 514–516 | true as written | `factory/gates/run.py:240–266,395–405` reads approval before the untrusted pricing phase and rechecks a counted approval in the anchor. |
| GitHub API assumptions, lines 517–525 | true as written | The limitations correctly describe the lack of live confirmation. The malformed-input findings concern stronger guarantees elsewhere. |
| Separate models and provider, lines 526–527 | true as written | The builder and verifier are configured as `sonnet` and `opus`. The provider and the actual runtime model reports were not independently observed. |
| Later work: classification, lines 528–530 | false | The local attribute override can be requested by the builder through its permitted file tool. |
| Later work: unwritable note and record, lines 531–535 | true as written | Reproduced the refused poll with writable locks and no durable invalidation. |
| Later work: checkout conversion, lines 536–539 | true as written | Reproduced local success and receiving-clone failure. The preceding classification of who can make the override needs correction. |
| Later work: external `.env` intermediary, lines 540–541 | true as written | Reproduced with an external target and a direct alternative name. |
| Later work: rules digest, lines 542–543 | true as written | The validation code checks only its hexadecimal shape and stage. |
| Later work: no sign of a start, lines 544–546 | true as written | `_runs` and `open_agents` implement the stated exception for a missing start and preserve a previously known running agent. |
| Later work: intermediate `run.json`, lines 547–549 | true as written | `evidence_history_problems` iterates the two entries of `EVIDENCE`. `run.json` is outside that check. |
| Later work: same-user changes between reads, lines 550–554 | true as written | The commit, append and spec regressions confirm the three stated improvements. The general remaining timing limitation is appropriately qualified. |
| Later work: unreadable first approval listing, lines 555–557 | false | The stated example is accurate, but the exception also applies to two readable listings that disagree. |
| Later work: canned API responses, lines 558–560 | true as written | The relevant tests and my independent variants used synthetic responses. |

### Before merging a pull request

| Section | Verdict | Evidence |
|---|---|---|
| Step 1: review and note the head | true as written | This is an appropriate human control for the implementation and the bootstrap exception. |
| Step 2: approval after the last push | false | The bootstrap pull request has no automatic reset. A surviving label must be removed and added again after reviewing the new head. |
| Step 3: required green runs | false | The instruction needs an explicit bootstrap exception for both anchor jobs. For later runs the requirement to inspect the final pushed head is correct. |
| Step 4: final head, label and base | false | An old anchor event carries the old base identity. A fresh event covering the new base is needed when the base changes. |
| Step 5: bootstrap review | true as written | The base has no factory implementation. The pull request supplies the code judging its own change. Independent owner review is essential. |
| Working on the factory, lines 583–593 | true as written | The stated lint, type and test tools are present. The policy covers the factory, Claude configuration and workflows, with the documented exception for a new run's record files. |

## For a later pull request

These cases are adequately acknowledged within the stated boundary, apart from the specific additional defects reported above.

- **(b) Unrecordable poll request.** `factory/README.md:531–535` states that a request unable to write either its note or the record can leave an earlier poll usable.
- **(b) Independently imposed checkout attributes.** `factory/README.md:536–539` states that a local override can hide a conversion that another clone will apply. The builder's ability to impose that override is finding 2.
- **(b) External `.env` intermediary.** `factory/README.md:540–541` states that an alternative name can reach the target of an external `.env` link.
- **(b) Rules digest substituted by hand.** `factory/README.md:542–543` states that `validate` cannot reconstruct what the approver was shown.
- **(b) No remaining evidence of a start.** `factory/README.md:544–546` states the exception for a record with neither a start time nor a counted start.
- **(b) Intermediate `run.json` contents.** `factory/README.md:547–549` explicitly excludes reverted historical versions of that file from the evidence-history check.
- **(b) Changes between other local reads and their use.** `factory/README.md:550–554` states the remaining timing boundary.
- **(b) Temporary approver-input changes.** `factory/README.md:476–481` states that a change made and undone between the stage's two observations is unseen.
- **(c) Approval events not yet visible.** `factory/README.md:511–513` states the dependency on GitHub listing every label event promptly.
- **(c) Unobserved workflow and API conventions.** `factory/README.md:517–525,558–560` identifies the assumptions about workflow selection, run names, commit associations and the canned nature of the tests.
- **(c) Unreadable first listing followed by a genuinely clean fresh listing.** `factory/README.md:555–557` explicitly describes the decision to retain the label in this case.

## Remaining risks after merge

- **The first live factory run is still an integration test.** The subagent event ordering, transcript layout, permissions and runtime model identities remain unobserved. A small, low-risk documentation change would exercise the complete loop without making a pricing change.
- **The anchor still needs its first real run.** Confirm the workflow source, checkout SHA, event payload, run name and discovery through the Actions API on the next pull request. Until then, the canned tests are the evidence for those interfaces.
- **The first pull request judges its own gate code.** The owner should inspect the workflow and policy changes, review the final head and verify the checks for that head immediately before merging.
- **The shared identity and absence of branch protection remain important.** The guard is a local control, and the human merge decision remains the final independent control.
- **Runtime remains an operational risk.** The 60-minute job limit provides substantially more room than the reported previous execution. The 75-minute polling default cannot guarantee completion when the job is queued or repeatedly cancelled.
- **The test evidence should retain its exact scope.** My selected 1,035 tests passed. The author's complete 1,324-test result was not independently repeated here. `git diff --check c7e6614 HEAD` was clean, while the full comparison with `586c5a4` reported whitespace in two existing `.diff` fixtures. The PR description should specify the comparison when claiming a clean diff check.

**Recommendation: Request changes to `ff5c792`. Approve merging once the findings marked “Before merge: yes” are addressed, their regressions pass, and the complete suite passes on the final head.**

## Triage

This section is the author's remediation and triage. It is not part of the review.

Every finding was checked against the code at `ff5c792` before anything was changed,
and each code fix starts from the sequence the review describes, as a test that fails
on the commit before the fix. The owner classified the findings on 18 December 2026
and made this the last remediation round of the pull request: findings 1 to 5 and 10
fixed in code; 6, 7 and 8 a limited fix or, where that would need more machinery, a
narrowed statement; 9 the documentation first; 11 the documentation and the owner's
procedure. No new lock, state file, service, dependency or record format was added; the
one new record field is `models_unreported` (finding 4). Result: nine findings fixed in
code (in two of them, 3 and 8, a part is a documented limitation), two resolved in the
documentation (9 and 11), none rejected, none unresolved.

The fixes were written by the same coding agent that wrote the code under review, on
18 December 2026, and nobody else has reviewed them. Nothing of the factory has run for
real: no factory run, no live Claude Code session and no live GitHub workflow of the
factory. The tests use canned GitHub answers, synthetic hook events, a synthetic
marker in place of any secret, disposable repositories and local bare remotes.

| # | Finding | Severity | Needs | Owner's classification | Disposition | Commit |
|---|---|---|---|---|---|---|
| 1 | A builder can change a protected file and publish the reverted change in history | High | (a) | fix in code | Fixed in code | `608375c`, `4ecf630` |
| 2 | The builder can edit Git metadata that controls the verifier's evidence | High | (a) | fix in code | Fixed in code | `3ca52bd` |
| 3 | A search pattern can select an `.env` file the guard would deny by name | High | (a) | fix in code | Fixed in code, and a documented limitation | `95dc864` |
| 4 | A missing model report can be hidden by another agent's report | High | (a) | fix in code | Fixed in code | `06d5657` |
| 5 | An agent that stops in a later build can remain permanently open in the earlier one | Medium | (a), a regression | fix in code | Fixed in code | `dcba64e` |
| 6 | The approval reset can pass on two contradictory readable listings | Medium | (c) | limited fix or documentation | Fixed in code | `9d612e4` |
| 7 | Job objects that do not describe usable jobs can still produce a green poll | Medium | (c) | limited fix or documentation | Fixed in code | `0adc60d` |
| 8 | Validation accepts earlier polls without their promised identities and accepts an impossible confirmation order | Medium | (b) | limited fix or documentation | Fixed in code, and a documented limitation | `9579cad` |
| 9 | An older ordinary poll can displace a newer completed poll | Medium | (b) | documentation first | Documented limitation | `57a9927` |
| 10 | A malformed stage identifier now raises an exception during reconciliation | Medium | (b), a regression | fix in code | Fixed in code | `74b5986` |
| 11 | The owner's merge procedure overstates label withdrawal and the effect of rerunning stale checks | Medium | (d) | documentation and owner procedure | Documented limitation: the procedure is corrected; no code changed | `57a9927` |

### Each finding

**1. Fixed in code.** Files: `factory/hooks/guard.py`, `factory/gates/scope.py`,
`factory/records.py`, with tests in `test_guard.py`, `test_path_gates.py` and
`test_records.py`. The guard now treats pytest's `--log-file`, `--debug` (which
writes `pytestdebug.log` when given no file) and `--cov-report TYPE:PATH` as outputs
of a check, in their `=` and separate-argument forms, and reads mypy's long options in
the shortened forms mypy accepts (`608375c`). More importantly, the scope gate now also
reads the run's commits one by one: a path outside the spec, or one the risk gate would
flag, that a commit changed and the change as a whole no longer shows fails it, and
`publish` runs the same check on the commit it pushes, so such a history is refused
before anything leaves the machine (`4ecf630`). It reuses the gate's commit history,
`high_risk_changes` and the spec's patterns. A pull request opened by hand has no run
and is not judged by its history, as before. Tests: ten commands that write a check's log,
debug file or report to a high-risk path, the review's among them; a high-risk file and a file outside the spec made and undone, judged
by the gate and end to end (the gates fail, `publish` exits 1, the receiving bare
repository holds neither the head nor the commit in between, and the run closes
escalated); controls for a file of the spec made and undone (accepted, and `validate`
passes) and a change without a run. Residual: the command rules read the command text,
as before.

**2. Fixed in code.** Files: `factory/hooks/guard.py`, tests in `test_guard.py`. During
a run, Edit, Write and NotebookEdit are denied for a path in the repository's Git
directory or common directory (`.git` in any letter case or as a pattern, and the
directories `git rev-parse --git-dir --git-common-dir` gives, by any name that resolves
there), and a command that is not known to be read-only is denied when it names such a
path. A `checkout` counts as restoring files only with at least one path after `--` and
no option that creates, detaches or moves a branch; commands that change refs,
configuration, index flags, stash, notes, remotes, worktrees or submodules, and fetch,
pull and merge, are denied, while their reading forms, staging, committing, reverting and
restoring files stay allowed. Tests: 21 edits (seven paths by three tools; one path is a link
to `.git` under another name), 36 commands
including the review's `git checkout -b side --` and the attribute written by a shell
redirect, and 25 controls. Residual: these are rules on the path and the command text
the tool is given; a command that reaches Git's files by a name the guard does not see
is not recognised, and Claude Code's own treatment of `.git` was not tested. The README
also says now that the verifier is given Git's rendered diff, in which a file Git
renders as binary shows only as a line saying that it differs.

**3. Fixed in code, and a documented limitation.** Files: `factory/hooks/guard.py`,
tests in `test_guard.py`. Grep's `glob` and Glob's `pattern` are split into their
patterns (blanks, commas outside braces, `{a,b}` expanded), and the last part of each
selecting pattern is matched, ignoring letter case and with `*` and `?` matching a
leading dot as ripgrep's do, against the names of the tree's `.env` files under the
folder searched, or against the common `.env` names outside the tree; a filter that can
select one is denied. The earlier check of the filter's spelling stays, and so does the
`.env.example` exception. Tests use a synthetic marker: 15 filters refused (the
review's `**/.en[v]`, case variants, classes, braces, lists), one outside the tree, and
nine controls (`*.py`, `**/*.md`, the example file, and a broad filter over a folder
without a `.env` file). Residual, stated in the guard section and Limits: a search with
no filter, a pattern that excludes (`!...`) and Grep's `type` are not judged, and rely
on Claude Code's search skipping hidden and git-ignored files as ripgrep does by
default, which was not checked in a live session.

**4. Fixed in code.** Files: `factory/records.py`, `factory/rules.py`, tests in
`test_rules.py` and `test_records.py`. Each build and verify stage now records
`models_unreported`, the hook records of its agents whose last stop reported no model,
kept up to date when late stops are reconciled (a record that goes missing stays
listed), including agents between stages, still open, or found after the stage ended.
Independence is "not established", never "different", while any builder or verifier
stage lists one, or has no list (a record written before the field existed); a known
shared model is still a conflict and holds up a merge; "not established" is still
accepted, as the owner decided earlier. `validate` checks the field's form. Tests: two
builders with one model report, two verifiers with one, a verifier between stages with
none, a builder with none beside one on the verifier's model (conflict), and a control
where every agent reported (each checks the recorded decision, `finish` and
`validate`), and eight unit cases. Residual: none beyond the stated limit of a start
delivered after the last reading.

**5. Fixed in code.** Files: `factory/records.py`, tests in `test_records.py`. When a
stage's late agents are reconciled, the records named in its `agents_open` are read too,
even after a later stage took them over, so a matched stop in round two closes the
agent in round one as well, and its models count for both stages. Tests: the review's
two-round sequence with a stop in round two (accepted), with the stop reporting the
other side's model (conflict, no merge), with no stop (it stays open in both rounds and
no merge is recorded), and the verifier's version.

**6. Fixed in code.** Files: `factory/gates/run.py`, tests in `test_run.py`. When the
first listing is readable and the look just before the removal, read on its own, shows
the label fresh but contradicts the first (an event missing, or listed again under its
id with another type, time or label, as `approval.new_additions` already finds), the
label is withdrawn and the reconciliation after the removal fails the job; it no longer
keeps the label on the second listing alone. Tests: the review's changed creation time
and missing earlier event, and a control where a new approval beside the first
listing's events keeps the label. Residual, unchanged and stated: an unreadable first
listing followed by a clean second one that shows a later approval keeps the label.

**7. Fixed in code.** Files: `factory/records.py`, tests in `test_records.py`. Before
any job is counted or matched, every listed job must have a non-blank name, a status
and, once completed, a conclusion GitHub's API defines (`CONCLUSIONS`, already used for
check runs); otherwise the workflow is unresolved. Tests: an object with only its ids, a
job without a status, a completed job without a conclusion and one with a conclusion
the API does not define (each unresolved), and controls with a valid extra job that
succeeded, one skipped, and one still queued (each accepted). Residual: the shape of GitHub's job objects is still an
assumption, as stated.

**8. Fixed in code, and a documented limitation.** Files: `factory/rules.py`, tests in
`test_rules.py` and `test_records.py`. A judged poll, kept whole or compact, must name
its poll id, head commit and base commit; and the poll the merge rests on may not be
read before the publication was confirmed. Tests: four unit cases (each identity
missing, and a confirmation after the poll), a control of an earlier poll as the tool
writes it, and one end-to-end test that collects the review's two cases on a genuine
accepted record. The owner's list of what must keep validating holds: two rounds, a
repeated publication, retries, polls in one second, compact superseded polls, and
refused and unfinished polls (existing tests). Narrowed: an earlier judged poll is held
to its own lists and results, not to today's policy, because the record does not keep
the policy it was judged under; a required job it names is not checked against the
policy, and its required list may be empty.

**9. Documented limitation.** File: `factory/README.md`. The poll bullet now says what
`checks` reads first (the marker, the working policy and the record, without the lock,
writing nothing, to count fallback entries), when the note is written, that polls are
noted in the order they are asked for but written into the record in the order they
take its lock, that of two overlapping ordinary polls the earlier can write its result
after the later, that `begin approve` and `record-decision` then refuse until another
`checks` (the later, usable result is lost, never taken over), which commands compare
the marker's round, and that closing goes by the record's decisions and state. No
mechanism was added; the fallback protections are unchanged.

**10. Fixed in code.** Files: `factory/records.py`, tests in `test_records.py`.
`agent_records` reads a hook record only when every element of `stage_ids` is text and
`stage_id` and `stopped_in` are text or empty; otherwise the record is unreadable and
counts, as an unreadable record always did, as a running agent of every build and verify
stage, so a merge cannot stand and `abort` still closes the run. The sets built from
stage ids keep text only. Tests: an object and a number among the stage ids, a start
stage that is an object and a stop stage that is a list; each is counted running, with
no traceback.

**11. Documented limitation: the owner's procedure is corrected; no code changed.**
Files: `factory/README.md` and the proposed pull request description and comment (kept
outside the repository until the owner decides). "Before merging" now has two parts. For
the bootstrap pull request: no anchor or reset runs; review the workflows, gate code,
hooks, record tool and policy; remove a surviving label yourself; add it after the last
push so a label event exists for the reviewed head; wait for that head's checks without
waiting for the anchor; and, if `main` moved, add the label again for new runs, since
re-running an old run repeats its old event. For later pull requests: the reset
withdraws a stale label; a moved base needs a new event naming the current base and the
reviewed head; and the head, label, base and checks are checked just before merging.

### The README's guarantees

Part 3 of the review judged each section of `factory/README.md`. Each section it
judged false is now made true by a fix or rewritten to say what the code does:

| Section | What changed |
|---|---|
| The loop; Scope; Risk and label | The scope gate and `publish` read the run's history (finding 1); the risk bullet says the reset does not run on the bootstrap pull request (finding 11). |
| Local guardrails (both parts) | The search-filter rule and its residual (finding 3), the check outputs (finding 1), and the Git metadata and branch rules (finding 2). |
| Shared boundary | A factory agent is kept from Git's metadata by the guard's best-effort rules; a process outside Claude Code is not. |
| 4. Publication | `publish` refuses a history that changed a protected or out-of-scope file back (finding 1). |
| 6. Agent independence and lifecycle | `models_unreported` (finding 4), agents kept open across stages (finding 5), malformed stage ids (finding 10). |
| 12. Poll request and locking | Rewritten (finding 9). |
| 13. Workflow and status resolution | Every listed job is read first (finding 7). |
| `validate`: accepted evidence | The policy check is stated for the poll the merge rests on only (finding 8). |
| `validate`: stages, polls and chronology | Poll identities and the confirmation's order (finding 8). |
| Limits: shell and file guard | Search filters and Git's files added. |
| Limits: hook locking | Findings 5 and 10 fixed. |
| Limits: approval reset; later work, unreadable first listing | Two readable listings that disagree now fail (finding 6), so the stated exception is again the only one. |
| Limits: later work, classification | The builder could write `.git/info/attributes`; the guard now denies it, and the sentence says so. |
| Before merging, steps 2 to 4 | Rewritten in two parts (finding 11). |

### How each fix was checked

Each commit's new tests were run against the code of the commit immediately before it
(the "parent"), keeping the new tests, and each failure is classified as
**behavioural** (the defect happens on the parent), **diagnostic** (the parent refused
too, with other wording) or **setup** (the test cannot run on the parent). Where a test
could not run on the parent as written, the literal comparison (the tests as
committed) and an adapted one are given apart. No failure below is diagnostic.

- `74b5986` (finding 10), against `ff5c792`, `test_records.py -k r13_10`: 4
  behavioural. Three (an object among the stage ids, a start stage that is an object,
  a stop stage that is a list) raised the uncaught `TypeError: unhashable type` the
  review reported; the fourth (a number among the stage ids) counted no running agent
  (`assert 0 == 1`).
- `dcba64e` (finding 5), against `74b5986`, `test_records.py -k r13_5`: 3 behavioural,
  1 pass. The builder that stops in round two and the verifier's version were not accepted:
  round one still counted them running; with the other side's model, `model-b` was not
  among round one's models. The builder that never stops passes on the parent as well,
  which already kept it open.
- `06d5657` (finding 4), against `dcba64e`, `-k r13_4` over `test_rules.py` and
  `test_records.py`. Literal: 12 failed, 1 passed. Unit: 3 behavioural (independence
  "different" instead of "not established") and 4 behavioural (the malformed list was
  not refused); the control "every agent reported" passes. End to end: 3 behavioural
  (independence "different" and a merge recorded where "not established" was expected)
  and 2 setup (`KeyError: 'models_unreported'` in the conflict case and the control,
  where the field the fix adds is read). Adapted (the three assertions on
  `models_unreported` removed): 3 behavioural, and the two setup cases pass.
- `3ca52bd` (finding 2), against `06d5657`, `test_guard.py -k r13_2`: 56 behavioural
  (all 21 edits and 35 of the 36 commands were allowed), 26 pass: `git checkout main`,
  which the parent already refused, and the 25 controls.
- `95dc864` (finding 3), against `3ca52bd`, `test_guard.py -k r13_3`: 16 behavioural
  (the 15 filters and the search outside the tree were allowed), 9 pass (the controls,
  and the broad filter over a folder without a `.env` file).
- `608375c` (finding 1, the guard), against `95dc864`, `test_guard.py -k r13_1`: 9
  behavioural (the command was allowed), 8 pass: `-o log_file=...`, which the parent
  already refused, and the seven controls.
- `4ecf630` (finding 1, the history), against `608375c`, `-k r13_1_a` over
  `test_path_gates.py` and `test_records.py`: 5 behavioural. The three gate cases
  passed where they must fail (`'pass' == 'fail'`); end to end, the gates printed no
  failure and the run went on, as the review found. The three controls pass.
- `9d612e4` (finding 6), against `4ecf630`, `test_run.py -k r13_6`: 2 behavioural (the
  label stayed and the job passed: "added again after this change; it stays"), 1
  control passes.
- `0adc60d` (finding 7), against `9d612e4`, `test_records.py -k r13_7`: 4 behavioural
  (the poll finished green, `(True, True) == (False, False)`), 3 controls pass.
- `9579cad` (finding 8), against `0adc60d`, `-k r13_8` over `test_rules.py` and
  `test_records.py`: 4 unit cases behavioural (`validate_run` found no problem), the
  unit control passes, and the end-to-end test is behavioural (`validate` exited 0, "1
  run record(s) are well-formed", for both of the review's cases).

Changes to existing tests: one. Finding 4 makes `models_unreported` part of what a
fully reported stage is, so the unit helpers `with_models` and `_models` of
`test_rules.py`, which give synthetic stages their models, now also write
`models_unreported: []`, as `end` does when every agent reported. Without it every
existing test that builds a record this way would read "not established". The only line
removed is the helper's old docstring; no assertion, expected value or test was
removed, skipped or loosened. No other existing test file line changed.

### Deferred to a later pull request

- What the review lists in "For a later pull request" stays as it states it, in the
  README's Limits.
- Those that this round narrowed (findings 3, 8 and 9; see above), listed under Limits
  as "Left for a later pull request (review 13)".
- Found during this round, outside the eleven findings and not changed: the guard's
  earlier check of a filter's spelling also refuses a filter such as `.env.exampl?`,
  which can select only the example file. A harmless false refusal, reachable only by a
  factory agent's own search. No case of the owner's exception B (a high-severity
  problem reachable by a factory agent through its tools) was found.
- The test job's time: replacing the price gate in the record tests, a parallel runner
  or a second job, as the owner left them in review 12's round.
