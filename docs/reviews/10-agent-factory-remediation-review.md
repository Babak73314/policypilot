# Review 10: Codex review of the remediation of review 09

- Date: 2026-12-17
- Reviewer: OpenAI Codex, as a cloud task in its web interface, in a new session, run
  once. The model and its settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `95d5a17`: the sixteen local commits
  that answered the eighteen findings of [review 09](09-agent-factory-remediation-review.md)
  (`797e536` to `95d5a17`), on top of `af9b2d9`, against `main` at `586c5a4`
- Brief: [`10-agent-factory-remediation-review-prompt.md`](10-agent-factory-remediation-review-prompt.md)

The brief calls this the ninth review of the factory: it is the ninth independent
review of it, numbered 10 here because 05 is the remediation report.

The sixteen commits were not on GitHub when the review ran. The reviewer checked that
the attached archive's embedded commit id was `95d5a17`, cloned the attached Git
bundle with its whole history, checked that the 329 archived files matched the clone
byte for byte, ran the factory's tests (1,201 passed and 1 failed, in 40 minutes 2
seconds; the failing price test passed when run alone, see the triage) and reviewed
that clone offline, running code in disposable copies with a stand-in GitHub API and
synthetic hook events. Part 1 of its output judges each finding of review 09 again,
Part 2 lists what it found, and each finding says what access it needs ((a) a factory
agent through its tools, (b) same-user local access, (c) GitHub API behaviour, (d) the
owner's procedure) and whether it must be fixed before the pull request is merged.

The reviewer's answer began with a short note to the owner, in Persian, about how its
chat had displayed an earlier answer; it is not part of the review and is left out.
The review itself is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `/tmp/review` using step 3, a complete-history clone of the verified bundle at `95d5a1759c9e0fe06193c9337ba61773ef13d9c3`, branch `factory/phase-1-loop`. The archive identified the same commit, and all 329 included files matched the clone byte for byte. The sixteen commits since `af9b2d9` substantially improve the record tool, but several guarantees remain stronger than the implementation, including fresh-clone validation, agent lifecycle accounting and check selection. The full suite produced 1,201 passes and one failure in 40 minutes 2 seconds, with the failing pricing test passing separately and its nested rating suite passing three subsequent runs. Ruff, formatting and mypy passed, and I recommend changes before merging.

## Part 1: review 09's findings

All publication experiments used disposable repositories, local bare remotes, synthetic hook events and a stand-in GitHub API. No live GitHub or Claude Code behaviour was established.

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | Partly fixed | Repeated both ignore-rule cases. All five files reached the receiving repository and fresh-clone validation passed. `factory/records.py:693–755`, `factory/tests/test_records.py:3926–3952`. | Checkout-time line-ending conversion produces an accepted publication that fails validation in a fresh clone. Finding 1. |
| 2 | Partly fixed | Repeated the resumed-builder sequence, including delivery during closure. The decision was escalated before closure. `factory/records.py:804–855`, `factory/rules.py:300–313`. | Overlapping lifecycle events for one agent ID can leave a running agent counted as stopped. Finding 2. |
| 3 | Partly fixed | Rejected initial publication and deleted remote branches remained absent after closure. `factory/records.py:1640–1646,2774–2788`. | A push that reached origin but failed confirmation can still carry a closing push. Finding 8. |
| 4 | Fixed | Repeated seven oversized polls. Every oversized result was refused, approval was unavailable, and a subsequent ordinary poll permitted a valid closure. The bounded multi-page regression passed. `factory/records.py:242–277,2332–2349`. | None found for publication beyond the record-size bound. Compact evidence validation has a separate defect in finding 12. |
| 5 | Partly fixed | The original contradictory association, missing fields and whitespace-only base all produced unfinished polls. `factory/records.py:1770–1786,1823–1857`. | Contradictions in the outer branch and malformed workflow-list entries can still disappear. Finding 3. |
| 6 | Partly fixed | Repeated the changed combined state, repeated context, changed count, empty failure and inverse disagreement cases. All remained unfinished. `factory/records.py:2129–2164`, `factory/rules.py:535–594`. | Page commit identities and differently capitalized duplicate contexts remain unchecked. Finding 5. |
| 7 | Partly fixed | Repeated the unwritable-note cases with missing policy, ordinary malformed policy and unreadable marker. The fallback invalidated the old proposal. `factory/records.py:2171–2252`. | Other parser failures and inconsistent marker identities can preserve the earlier green poll. Finding 6. |
| 8 | Partly fixed | Newer anchor runs with null, empty, generic or legacy titles correctly held up approval. `factory/records.py:1788–1812`. | An unreadable run tied with the selected run number can disappear, including a contradictory attempt of the same run. Finding 4. |
| 9 | Partly fixed | The original external aliases and intermediary-link case passed the new regressions. `factory/hooks/guard.py:210–307,341–397`. | Path normalization before traversal and cyclic external aliases still lose relevant names. Finding 11. |
| 10 | Partly fixed | Both assume-unchanged and skip-worktree variants refused the altered spec. Ordinary pre-contract evidence commits were refused. `factory/records.py:646–738`. | Closing and escalation paths still admit unrecorded decision text. Staged Git links can also evade the outside-folder check. Findings 9 and 10. |
| 11 | Partly fixed | The original late-model, malformed-model, timing, verdict and poll contradictions were rejected through full validation. `factory/rules.py:601–725,895–931,1033–1039`. | Several new chronology, publication, compact-poll and model inconsistencies still validate. Finding 12. |
| 12 | Partly fixed | Changed timestamps and missing event types now fail the reset. `factory/gates/approval.py:108–184`. | Conflicting duplicate identities and whitespace-only event types still produce successful resets. Finding 13. |
| 13 | Partly fixed | Actual depth-one and depth-four clones returned status 3. Shape-only validation returned 0 with a warning. The local scope gate refused incomplete history. `factory/gates/sources.py:124–133`, `factory/records.py:3005–3054`. | The committed-record CI test discards the history-check result and runs in a shallow checkout. Finding 14. |
| 14 | Partly fixed | The poll base and required job identities are displayed. Changes to the run base and PR URL invalidate the proposal. `factory/records.py:2358–2425,2456–2481`, `factory/rules.py:110–129`. | The displayed result of applying the decision rules can change after the proposal without invalidating it. Finding 7. |
| 15 | Fixed | Repeated malformed Unicode and lone-surrogate diagnostics with ASCII output. Validation reported errors without a traceback. `factory/records.py:3093–3110`. | None found for the reported encoding defect. |
| 16 | Fixed | Repeated the configured U+034F push URL with an ASCII effective destination. Both `new` and `publish` refused it. `factory/records.py:900–938`. | None found. |
| 17 | Partly fixed | The helper successfully advanced a legitimate 2026.2 catalog to 2026.3. `factory/tests/test_price.py:636–675`. | The newly added regression itself assumes fixed version numbers. Finding 15. |
| 18 | Partly fixed | Reproduced the corrected review 08 census and oversized-valid-record behaviour, and reran the principal parent selectors. `docs/reviews/08-agent-factory-remediation-review.md`, final section. | Review 09's classification of the seven literal `7c7d7c3` parent failures is incorrect. Finding 16. |

## Part 2: findings

### 1. Checkout conversion can invalidate an accepted publication

- Severity: High
- File(s): `factory/records.py:693–755,2671–2679,2958–3002`, `factory/policy.yaml`, `factory/tests/test_records.py:3926–3952`
- Needs: (a)
- Finding: I repeated the ignore-rule experiment with `.gitattributes` as the permitted change and checkout-time CRLF conversion for a record Markdown file. The guard permitted the builder's edit and Git operations. Scope, risk and price passed. The generated record was accepted, pushed and validated locally. All five record files existed on origin. A fresh clone failed validation because `decision.md` no longer matched its recorded digest. Repeating the experiment with `verify.md` gave the corresponding failure. The index and commit comparisons correctly established the stored bytes but did not establish the bytes Git would materialize on checkout. The regression checks ignored files and leaves this distinction untested.
- Recommendation: Protect Git attributes that affect record files, establish an explicit canonical byte representation for them and exercise checkout conversion in the receiving-clone regression. Verify the resulting record using the same representation that `validate` reads.
- Before merge: yes

### 2. One stop can clear multiple starts of the same agent

- Severity: High
- File(s): `factory/hooks/stage.py:149–169`, `factory/records.py:804–855`, `factory/rules.py:300–313`
- Needs: (a)
- Finding: I delivered two starts of the same builder ID followed by one stop. The hook recorded two starts and one end time. The record tool reported zero running builders, and the run subsequently obtained a merge, accepted publication and successful validation. If the stop belongs to the first execution and the resumed execution is still active, its models remain unknown. This depends on Claude Code permitting that delivery order, which I could not establish. Separately, an unreadable hook record caused an already recorded running count to fall from one to zero. That second case requires same-user intervention and falls within the README's local-file trust boundary, although treating missing evidence as evidence of completion is avoidable.
- Recommendation: Track unmatched starts and stops per agent, retain uncertainty where their order cannot be established and refuse to decrease a known running count solely because an agent record disappeared or became unreadable. Add the overlapping-delivery case alongside the existing sequential-resume control.
- Before merge: yes

### 3. Contradictory outer workflow fields can conceal a newer failure

- Severity: High
- File(s): `factory/records.py:1770–1786,1823–1857`, `factory/rules.py:97–103`
- Needs: (c)
- Finding: I supplied a newer failed workflow run whose pull-request association explicitly named the current PR, its correct head branch and `main`, while its outer branch named another branch. With the older successful run still listed, the poll was green and carried an accepted, validated publication. A whitespace-only workflow path and a non-object run entry were also silently passed over in separate experiments. The association check happens after the outer filters, and `dicts()` silently drops non-object entries. These results depend on malformed or contradictory Actions API responses.
- Recommendation: Validate the listing's entry shapes before filtering. Reconcile outer identity fields with any explicit association to the current PR before excluding a run. Treat contradictory or unreadable evidence as unresolved.
- Before merge: yes

### 4. An unreadable anchor attempt can disappear on a run-number tie

- Severity: High
- File(s): `factory/records.py:1788–1812,1890–1909`, `factory/tests/test_records.py:4397–4441`
- Needs: (c)
- Finding: An unreadable failed anchor with the same run number as the readable success was discarded. I also supplied the same run ID and run number with a higher attempt and an unreadable title. The older success carried an accepted, validated publication. The ordering check uses a strict greater-than comparison, and duplicate detection runs only on the readable candidates. The existing controls cover an older run and a different branch. Neither establishes the behaviour of a tie. This depends on inconsistent or duplicated Actions listing evidence.
- Recommendation: Keep a same-number unreadable candidate unresolved and check duplicate run identities across the relevant readable and unreadable candidates. Exclude an unreadable candidate only when its irrelevance is established.
- Before merge: yes

### 5. Commit-status pages can agree on counts while identifying different commits

- Severity: High
- File(s): `factory/records.py:2129–2164`, `factory/rules.py:546–594`
- Needs: (c)
- Finding: I supplied 101 successful statuses over two pages. The total and combined state agreed, but the second response named another commit SHA. The poll was green and led to an accepted, validated publication. A conflicting SHA on an individual status also went unnoticed. In a separate experiment two contexts differing only in capitalization, one successful and one failing, produced a finished failure that consumed a return. Whether GitHub can produce these responses, and the precise context identity rules of its combined-status endpoint, were not established here.
- Recommendation: Check any supplied response and status commit identities against the requested commit, validate each page's count as an integer and establish the API's context comparison rules. Treat inconsistent identities as an unfinished poll. Validate state types before set membership so malformed values produce a controlled diagnostic.
- Before merge: yes

### 6. The poll fallback still has paths that preserve stale approval evidence

- Severity: Medium
- File(s): `factory/state.py:99–109,145–167,212–220`, `factory/records.py:2171–2252,3163–3166`, `factory/gates/subset_yaml.py:57–63`
- Needs: (b)
- Finding: Starting from a captured proposal on a green poll, I reproduced accepted publication after `checks` failed on a deeply nested active marker. I also reproduced it with an unwritable note and a policy containing an integer beyond the parser's conversion limit. The corresponding exceptions occur before the old evidence is invalidated. A syntactically valid marker naming another run similarly prevented the fallback from reaching the actual writable record. An unwritable record lock caused the command to fail before it attempted to invalidate an otherwise writable note. The README fairly discloses the possibility of local interference, but its narrower promise that the remaining gap requires both the note and record to be unwritable is inaccurate.
- Recommendation: Make marker and policy parsing uniformly bounded and defensive. Establish a durable indication of a new request before fallible metadata processing, and verify the marker's run against the open records when falling back. Explicitly define the boundary for failure to acquire the record lock.
- Before merge: yes

### 7. The approver can be shown an escalation and have its proposal recorded as a merge

- Severity: Medium
- File(s): `factory/records.py:1175–1213,1290–1293,2409–2425,2456–2496`, `factory/rules.py:110–129`
- Needs: (a)
- Finding: I resumed a builder during its build stage and left it running through approval. The generated decision input expressly said that a merge proposal would be recorded as escalation because the builder had not stopped. After the proposal was captured, I delivered the builder's stop on its own model. `record-decision` recorded a merge, and `finish` accepted, pushed and validated it. The running-agent state was reconciled, but the evidence digest did not change and the input still contained the earlier determination. This depends on delayed hook delivery, an explicit assumption of the review. No evidence file was edited by hand.
- Recommendation: Wait for lifecycle evidence to settle before beginning approval, or bind the decision-relevant agent state and the displayed rule determinations to the proposal and require another approval when they change.
- Before merge: yes

### 8. Closing pushes do not require the recorded confirmation

- Severity: Medium
- File(s): `factory/records.py:1640–1646,2735–2747,2764–2801`, `factory/tests/test_records.py:4170–4230`
- Needs: (a)
- Finding: I simulated an initial push that successfully reached the local remote followed by a failed confirmation query. `publish` returned failure and the recorded `confirmed_at` remained null. Once communication recovered, both `abort` and escalation followed by `finish` successfully pushed their closing records. The branch existed at the expected commit, and the lease protected it against movement. The closing check never examined the recorded confirmation. This can arise from an ordinary interrupted publication without modifying evidence. It does not recreate the deleted-branch defect or demonstrate an overwrite.
- Recommendation: Require a recorded confirmation before closing pushes, or implement an explicit recovery path that verifies and records the previously unconfirmed publication before building on it. Test a successful transfer with a failed acknowledgement.
- Before merge: yes

### 9. Escalation and abort can commit decision text the tool did not write

- Severity: Medium
- File(s): `factory/records.py:402–443,646–652,2571–2586,2648–2652,2713–2716`
- Needs: (b)
- Finding: I placed ordinary extra text in `decision.md` before a decision existed. `escalate` appended to it because `record_escalation` explicitly supplies `UNCHECKED`. A subsequent closure committed the text and, on a published run, pushed it. I also altered an existing decision after a merge proposal and obtained a published escalation containing that text. Separately, aborting before the contract committed an existing decision file even though the record contained no decisions. All these records validated. The README's authenticity limitation is fair for deliberate local changes, but the specific append-only and pre-contract guarantees are broader than the code.
- Recommendation: Apply the prior-digest rule to escalation too. Where recovery is needed, preserve the suspect file outside published evidence and generate a clean escalation record. Refuse unrelated decision files on an abort that has no recorded decision.
- Before merge: yes

### 10. A staged Git link can escape the outside-folder check

- Severity: Medium
- File(s): `factory/records.py:638–643,687–695,746–755`, `factory/gates/sources.py:68–72`
- Needs: (b)
- Finding: With local Git configured to ignore submodule differences, I staged a Git link outside the run folder. The record tool's outside-folder diff returned no paths. Its `commit` command then created a commit containing the outside Git link and `run.json`. An explicit diff including submodule changes showed both paths. The closing publication checks detected the extra path in my separate experiment and retained the record locally. This is a local Git-configuration issue and fits the general trust boundary, although the unconditional record-commit guarantee does not hold.
- Recommendation: Apply the gates' explicit submodule-difference handling to staged-path enumeration. Read back the committed path set as well as the record-file contents.
- Before merge: no

### 11. Link accounting still loses names in two path-resolution cases

- Severity: Medium
- File(s): `factory/hooks/guard.py:210–307,341–397`
- Needs: (b)
- Finding: The new external-directory alias regression passes. In a separate prepared fixture, an ordinary directory link combined with a parent-directory component in the original tool path caused the guard to miss an intermediary `.env` name. The operating system resolved the path to the same file that the guard denied through its other spelling. I also tested a cyclic external-directory alias that gave an ordinary file a protected spelling. All three editing-tool checks allowed the ordinary spelling for both existing and new files. The traversal avoids repeating an external directory before preserving every relevant alias. These are synthetic local layouts, not live Claude Code observations. The README fairly identifies the general local-machine limitation, but its specific symbolic-link guarantee understates these cases.
- Recommendation: Preserve the original component sequence before resolving links. Where a cycle prevents complete alias accounting within the available bound, deny the operation. Add tests for parent-directory components in the tool argument itself and for protected aliases passing through a cycle.
- Before merge: no

### 12. Accepted records can contradict their own lifecycle and poll evidence

- Severity: Medium
- File(s): `factory/rules.py:601–697,741–833,895–931`, `factory/records.py:257–277`
- Needs: (b)
- Finding: Starting from a genuine accepted record, full validation succeeded with a verifier stage ending years after the run ended, a publication confirmation before run creation and a builder reporting hook measurements while capturing zero agents. It also accepted an earlier compact poll carrying a negative result count and a non-digest value. With the existing evidence-rebinding helper, the accepted poll could simultaneously hold full results and incompatible `superseded_results`. A malformed reported-model element combined with a late-model list produced only the generic unexpected-shape diagnostic. These are internally observable inconsistencies. The README's limitation about authenticating locally written records does not account for accepting them.
- Recommendation: Enforce chronology across the run, stages, publication and confirmation. Validate compact poll count, digest and position, require exactly one results representation and validate every model element before performing set operations. Extend malformed-value tests to combinations and genuine records.
- Before merge: yes

### 13. Approval-reset comparisons do not establish a unique immutable event identity

- Severity: Medium
- File(s): `factory/gates/approval.py:108–184`, `factory/gates/run.py:428–503`
- Needs: (c)
- Finding: I supplied a label event whose event type contained only whitespace. The reset deleted the label and returned success. I also supplied an earlier listing with two different event descriptions under one ID and a later listing repeating one description twice. The identity count and membership check accepted it. Conflicting duplicate IDs appearing only in the later listing were also accepted. These cases require malformed or inconsistent GitHub issue-event data. I have no evidence that GitHub normally produces them.
- Recommendation: Reject unreadable event types and inconsistent duplicate identities within each listing before comparing listings. Compare the multiplicities of stable event descriptions as well as identities, and preserve uncertainty across successive reads.
- Before merge: no

### 14. The automated committed-record test still passes with unchecked history

- Severity: Medium
- File(s): `factory/tests/test_config.py:382–391`, `.github/workflows/factory-gates.yml:46–54,81–85`, `factory/records.py:2958–2978`
- Needs: (d)
- Finding: A full clone rejected an accepted record whose base was the contract commit. A depth-one clone correctly returned status 3 from `validate`, but the committed-record pytest test passed on that same malformed history after supplying the workflow files required by its fixture. The test discards the boolean returned by `folder_problems`. The factory-tests job uses checkout without a full-history request, while the separate gates job explicitly requests full history. This depends on the checkout action using its usual shallow default, which I did not verify against the live action.
- Recommendation: Give the committed-record validation job full history and require successful history checking for accepted records. Keep a separately named shape-only test if that behaviour is useful in shallow development checkouts.
- Before merge: yes

### 15. The new Kestrel regression reintroduces fixed version assumptions

- Severity: Low
- File(s): `factory/tests/test_price.py:636–675,833–847`
- Needs: (d)
- Finding: I first advanced the catalog legitimately to Kestrel 2026.2 and verified its history. The revised catalog helper successfully generated 2026.3. Running the new `test_r09_17` against that legitimate starting catalog failed at line 839 because the first generated version was required to equal 2026.2. The regression now contains the dependency removed from the helper. The helper also constructs its later date by incrementing the year while retaining the month and day, which deserves a leap-day control.
- Recommendation: Derive the expected next unused versions from the initial catalog and history. Check that the two new versions are distinct, correctly recorded and leave earlier entries unchanged. Use calendar-valid date arithmetic.
- Before merge: no

### 16. Review 09's parent-run classification overstates setup failures

- Severity: Low
- File(s): `docs/reviews/09-agent-factory-remediation-review.md:319–325`, `factory/tests/test_records.py:4213–4223`
- Needs: (d)
- Finding: The literal `7c7d7c3` parent selector produced seven failures. Six were setup failures involving missing fields. The unconfirmed-publication test reached its behavioural assertion and failed because the parent recorded a merge. After the stated adaptation, I obtained six behavioural failures and one passing control, as claimed. The remaining principal parent-run counts I reproduced agreed with the triage, including 10 failures for `797e536`, 15 failures and five passes for `3893262`, three failures for `9a7a01a`, 16 failures and 13 passes for `293fff3`, and 13 failures and six passes for `4e433f6`. The review 08 corrections were supported by the parent experiments and the census of 1,611 replacements, 1,590 changed values and 1,577 replacements subject to the stronger assertion.
- Recommendation: Correct the literal `7c7d7c3` classification to six setup failures and one behavioural failure. Preserve the adapted classification. Record the actual failing assertion alongside the counts in future parent comparisons.
- Before merge: no

## Part 3: finding 2's residual risk

The stated residual risk is real, and the README is fair about a start delivered after the final hook read being invisible to `finish`. It does not fully cover an earlier start whose completion is incorrectly inferred from overlapping events or unreadable records. A shared standard-library `fcntl.flock` around lifecycle updates and the final reconciliation, together with an atomically recorded closing state and explicit unmatched-start accounting, would remove the local read/write race. It cannot establish that Claude Code has delivered every event before closure. That remaining boundary requires a lifecycle guarantee from the orchestrator or an explicit acknowledgement that no further agent can start. I would accept the documented delivery limitation after the locally observable accounting errors are corrected.

## Claims

| Claim | Verdict | Evidence |
|---|---|---|
| A | Does not hold | A staged Git link outside the run folder entered a record commit under a local submodule-diff setting. `factory/records.py:638–643,687–695`. |
| B | Does not hold | A closing push can proceed with a null publication confirmation when the initial transfer succeeded but acknowledgement failed. `factory/records.py:2764–2801`. |
| C | Does not hold | The frozen-spec regression is effective, but pre-contract closure can commit decision text without a corresponding decision. `factory/records.py:646–652,2713–2716`. |
| D | Does not hold | Checkout conversion caused a freshly cloned accepted publication to fail its Markdown digest check. `factory/records.py:748–755,2970–2975`. |
| E | Does not hold | Marker parsing, policy integer conversion and lock acquisition failures preserved an earlier usable poll in reproduced cases. `factory/state.py:99–109`, `factory/records.py:2171–2252,3163–3166`. |
| F | Does not hold | Contradictory workflow associations, tied unreadable anchor attempts and mismatched status-page commit identities could carry completed polls. `factory/records.py:1770–1812,2129–2164`. |
| G | Does not hold | Original-path normalization and incomplete cyclic-alias accounting produced incorrect file-tool decisions. `factory/hooks/guard.py:210–307,341–397`. |
| H | Does not hold | Two starts followed by one stop of the same synthetic agent ID permitted acceptance before all starts were accounted for. `factory/hooks/stage.py:154–169`, `factory/records.py:847–855`. |
| I | Does not hold | Escalation explicitly bypasses the prior-file digest, and changes to displayed lifecycle blockers do not invalidate the proposal. `factory/records.py:2413–2425,2585`, `factory/rules.py:110–129`. |
| J | Does not hold | Conflicting duplicate event identities and whitespace-only event types can survive reset reconciliation. `factory/gates/approval.py:108–184`. |
| K | Does not hold | The new shape and output checks work for the original cases, but chronology and compact-poll contradictions still validate. `factory/rules.py:601–697,895–931`. |
| L | Holds | Both configured and effective fetch and push URLs are checked, and the original rewritten push-URL experiment was refused before transfer. `factory/records.py:900–938`. |
| M | Does not hold | The README overstates several guarantees, and review 09 misclassifies one literal parent failure. `factory/README.md:181–226,236–276`, `docs/reviews/09-agent-factory-remediation-review.md:319–325`. |

## Remaining risks after merge

- The local bootstrap gate correctly skipped scope because there was no factory run, identified 61 high-risk paths requiring human approval and found no price difference across 36,980 cases. The bootstrap PR still depends on a person independently reviewing the rules it introduces.
- Adding `human-approved` authorizes the high-risk changes under the policy. It does not establish that the record tool's lifecycle, publication or evidence handling is correct.
- The anchor workflow, actual Actions API response shapes, issue-event ordering and Claude Code hook delivery remain unverified in production.
- The repository still relies on human enforcement of failed checks because `main` has no branch protection. The final head, label, latest checks and base commit must be checked immediately before merging.
- The full-suite pricing failure was not independently reproducible. The isolated test passed, as did three subsequent runs of its 26 nested rating tests. Its original cause remains undetermined.
- The local trust boundary remains significant. Same-user control over Git configuration, hook files and filesystem links can affect evidence. The documented external hard-link limitation remains.
- The regression suite is useful evidence of substantial progress. Its passing cases do not establish the universal guarantees in the README.

**Recommendation: Request changes to `95d5a17`. Approve pushing and merging after the findings marked “Before merge: yes” are corrected and the complete suite passes.**

## Triage

Every finding was checked against the code before it was classified; none was rejected.
Status values: **fixed** (with a regression test that fails without the fix, commit
noted), **partly fixed** (the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason here) and **not
changed** (with the reason). Result: 15 fixed, 0 partly fixed, 1 not changed, 0
rejected. All eleven findings marked "Before merge: yes" (1 to 9, 12 and 14) were
worked on, and so were four of the five marked "no"; finding 11 is a stated limit.

The fixes were written by the same coding agent that wrote the code under review, on
17 December 2026, and nobody else has reviewed them. The last four reviews each judged
most of the previous round's "fixed" as partly fixed, so these statuses are the
author's claim, to be checked. Nothing of the factory has run for real: no factory
run, no live Claude Code session and no live GitHub workflow of the factory. The tests
use canned GitHub answers, synthetic hook events, disposable repositories and local
bare remotes.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | Checkout conversion can invalidate an accepted publication | High | fixed (`a340347`) | `**/.gitattributes` is a high-risk path, so a spec that lists one is escalated before the build and a builder cannot edit one. A record commit also compares each record file with the bytes a checkout of the stored blob would write (`git cat-file --filters`), so an `eol` attribute from anywhere, `.git/info/attributes` included, refuses the commit; that file is the test's way to set the attribute. The two cases (`verify.md`, `decision.md`) are tests in which nothing is committed. |
| 2 | One stop can clear multiple starts of the same agent | High | fixed (`e225d58`) | The stage hook counts an agent's starts and stops apart; an agent counts as running while it has more starts than stops, or a count cannot be read. A hook record that cannot be read counts as a running agent of every build and verify stage, so missing evidence no longer lowers the count. Both cases are tests. Left as stated in the README, as review 09 left it: the hook and the record tool share no lock, so a start delivered after `finish` last read the hook records is outside the record. See Part 3 below. |
| 3 | Contradictory outer workflow fields can conceal a newer failure | High | fixed (`8005fc3`) | A listing whose entry is not a run, a run listed for this commit that names another commit, a run with a blank workflow path, and a run on another branch whose pull requests name this one leave the workflow unresolved instead of being passed over. Four tests and a control (another pull request's run at the same commit is still left out). Against canned answers only. |
| 4 | An unreadable anchor attempt can disappear on a run-number tie | High | fixed (`8005fc3`) | An anchor run whose name cannot be read is passed over only when its run number is lower than the found run's, and only when it has an id that no found run has; a tie, another attempt of the same run, or a missing id leaves the workflow unresolved. Both of the review's cases are tests. |
| 5 | Commit-status pages can agree on counts while identifying different commits | High | fixed (`8005fc3`) | Every status page, and every status, that names a commit must name the commit asked for; a count must be a whole number (not a boolean); two contexts that differ only in letter case count as one context named twice; a state that is not a string is reported, not used in a set. Each leaves the poll unfinished. GitHub's own rule for comparing contexts was not established: the case-insensitive comparison leaves the poll unfinished whichever rule GitHub uses. Five tests and a control (101 statuses over two pages for this commit stay green). |
| 6 | The poll fallback still has paths that preserve stale approval evidence | Medium | fixed (`a8aee6c`) | `checks` notes the request for a new poll before it takes the record lock; a lock that cannot be taken ends the command with a message and no traceback, after the note. Reading the marker catches a nesting too deep to parse; the policy parser refuses a number too long to convert as a parse error. The fallback writes to the marked run and to every open run, whatever the marker says, under the lock when it can be taken and without it when not. The review's four cases are tests. The remaining gap, a `checks` that can write neither the note nor any record, is stated as before. |
| 7 | The approver can be shown an escalation and have its proposal recorded as a merge | Medium | fixed (`e225d58`) | The approver's input states what the rules will do with a merge and with a return, and the proposal is bound to a digest of those two determinations. If they change before the decision is recorded (a builder stops or starts again, a model is reported), `record-decision` records nothing and the approver decides again. The review's sequence is a test. |
| 8 | Closing pushes do not require the recorded confirmation | Medium | fixed (`b277a8e`) | `abort` and `finish` push a closing record only on top of a publication whose confirmation is recorded; otherwise the record stays local and the message says to run `publish` again, which confirms a push that had arrived. The test fails the confirmation query after a push that reached the receiving repository (`abort`, and an escalation followed by `finish`); a third test runs `publish` again and the closing push follows. |
| 9 | Escalation and abort can commit decision text the tool did not write | Medium | fixed (`2cb43af`) | Escalation applies the same rule as every append: the file must hold what the tool last wrote. Text the tool did not write is moved to the run's work folder (`factory/.work/<run>/`, not committed), the last committed version is put back, and the message says so; the closing of a stopped run does the same. Before the contract, `decision.md` is committed only when the record holds a decision. Three tests. |
| 10 | A staged Git link can escape the outside-folder check | Medium | fixed (`a340347`) | Staged paths are listed with `--ignore-submodules=none`, whatever Git's settings say, and the paths of the record commit are read back and must be in the run folder. The review's case is a test. |
| 11 | Link accounting still loses names in two path-resolution cases | Medium | not changed | Marked "no" before merge and needs same-user local access to prepare. The README's guard section and its Limits now name both layouts: a `..` after a link in the path the tool is given, and a protected name reached through a cycle of links outside the tree. A later pull request can deny an edit whose names cannot all be collected, as the review recommends. |
| 12 | Accepted records can contradict their own lifecycle and poll evidence | Medium | fixed (`392914a`) | `validate` holds a record to its chronology: no stage ends after the run ended, and the publication is made and confirmed, in that order, within the run. A stage that captured no agent gives neither the hooks' times nor token counts. Only a poll that a later poll of its round superseded may keep, in place of its results, exactly their count (a whole number, not negative) and their SHA-256 digest, never both forms. Late models are compared with the reported ones only when every reported model is a name. The review's seven cases are tests on a genuine accepted record through `validate`. |
| 13 | Approval-reset comparisons do not establish a unique immutable event identity | Medium | fixed (`6a7842f`) | An event type of blanks, or with blanks around it, makes the event unreadable; an id listed more than once in either listing makes the listings impossible to reconcile. The reset then fails, so a person checks the label. Events without an id are still compared by their description, with multiplicity. Three tests. It still relies on GitHub listing every label event. |
| 14 | The automated committed-record test still passes with unchecked history | Medium | fixed (`e2d8bb3`) | The factory-tests job checks out the whole history (`fetch-depth: 0`), and the committed-record test fails when the history an accepted record names cannot be checked. No run record is committed yet, so the test checks none today and nothing could be run against the parent. |
| 15 | The new Kestrel regression reintroduces fixed version assumptions | Low | fixed (`95c1a77`) | The test derives the next unused versions from the catalog it starts from, checks that the two new versions are distinct, recorded in order and leave earlier entries unchanged, and runs from the committed catalog and from a catalog already upgraded once. The later date is a year later in calendar terms, with a leap-day test. |
| 16 | Review 09's parent-run classification overstates setup failures | Low | fixed (this commit) | The record of review 09 gets a section of corrections at its end. Below, each commit's parent run names its selector, its adaptations, its classification and the assertion that failed. |

Beyond the findings: the review's full run had one failure, a price test that passed
when run alone; its cause was not found. Three later runs of the price tests here,
under load, passed. `0023e14` makes the price tests print the nested rating suite's
output when they fail, so a repeat shows its cause.

How each fix was checked: each commit's new tests were run against the code of the
commit before it (the "parent"), and each failure is classified as **behavioural**
(the defect happens on the parent), **diagnostic** (the parent refused too, with other
wording) or **setup** (the test cannot run on the parent, for example because it uses
a name the fix adds). The assertion that failed is named.

- `a340347` and `2cb43af` (findings 1, 9, 10), run together while they were written,
  against `95d5a17` (`records.py` and `policy.yaml` of `95d5a17`), selector `-k
  r10_` over `test_records.py` (7 cases then): 7 behavioural. The spec that allows
  `.gitattributes` was not escalated; both converted record files were committed; the
  escalation's foreign text was not set aside; an altered decision was published; the
  abort before the contract gave no set-aside message; the staged Git link was
  committed with exit status 0.
- `e225d58` and `b277a8e` (findings 2, 7, 8), against `0023e14`, selector `-k
  "r10_2 or r10_7 or r10_8"`: 5 behavioural, 1 control passes on both. The two
  running-agent cases fail at `assert 0 == 1` (no running agent counted); the
  proposal case at "decision recorded: merge"; both closing cases at "the final record
  was pushed".
- `8005fc3` (findings 3, 4, 5), against `0023e14`, selector `-k "r10_3 or r10_4 or
  r10_5"`: 4 + 2 + 3 behavioural (the poll finished; the test's assertion that the poll
  is unresolved fails). The state that is not a name: `checks` ended with a traceback
  (`TypeError: unhashable type`). The count that is a boolean passes on the parent,
  which already saw `True` disagree with 101: a hardening, not a regression. The
  controls pass on both.
- `a8aee6c` (finding 6), against `0023e14`, selector `-k r10_6`: 4 of 4 behavioural
  ("decision recorded: merge" after the refused `checks`). A first version of the test
  checked for a traceback before the decision; on the parent three cases stopped at
  that check. The traceback check is now last, so each case reaches the decision.
- `392914a` (finding 12), against `a8aee6c`, each case run as its own test (the
  test's helper is new): 5 behavioural (`validate` reported "1 run record(s) are
  well-formed"); 2 diagnostic: the latest poll with only a digest was refused on the
  parent because the required check "did not succeed (None)", and the model that is not
  a name gave the generic "a value of an unexpected shape (TypeError)", which the
  review named.
- `6a7842f` (finding 13), against `a8aee6c`, selector `-k r10_13` in `test_run.py`: 2
  behavioural (the reset deleted the label and exited 0: the blank event type, and the
  earlier listing with one id twice); 1 diagnostic (one id twice in the later listing:
  the parent failed too, with "added again while this run removed it").
- `95c1a77` (finding 15, tests only): the old test, run from a catalog already upgraded
  once, fails at `assert '2026.3' == '2026.2'`, the review's failure. The new test
  passes from both catalogs.
- `e2d8bb3` (finding 14): no committed record exists, so the test has nothing to fail
  on in this repository; see the table.

Changes to existing tests, none of them made to let a test pass:

- `0023e14`: the price tests' assertions print the nested suite's output.
- `e2d8bb3`: the committed-record test asserts that the history was checked.
- `95c1a77`: `test_r09_17` derives its versions and runs from two starting catalogs,
  as finding 15 asks.

The full suite at `a8aee6c`, before the last four commits (30 minutes 12 seconds
here), passed 1,232 tests. Its result at the final head is given in the pull request
and in the package report.

Part 3 of the review (finding 2's residual risk) proposed one `fcntl.flock` shared by
the stage hook and the record tool, an atomically recorded closing state and explicit
accounting of unmatched starts. The unmatched starts are counted (`e225d58`); the
shared lock and the closing state are not built. As the review says, neither would show
that Claude Code delivered every event before closure; the README states that limit.

## Corrections after review 11

[Review 11](11-agent-factory-remediation-review.md) checked this triage on 17 December
2026. The text above is left as it was written; these corrections hold where it
differs.

- Statuses. Of the fifteen findings this triage calls fixed, review 11 judged four
  fixed (7, 8, 10 and 14) and eleven partly fixed (1 to 6, 9, 12, 13, 15 and 16), and
  finding 11 not fixed, as this triage says. Review 11's findings name what remained;
  its triage says what was done.
- `a8aee6c` (finding 6). Its parent run used the selector `-k r10_6` over
  `factory/tests/test_records.py` only. The commit also added a test matching `r10_6`
  to `factory/tests/test_subset_yaml.py`
  (`test_r10_6_a_number_too_long_to_convert_is_a_parse_error`), which with the parser
  of its parent `8005fc3` (the same as `0023e14`'s) fails with an uncaught
  `ValueError` ("Exceeds the limit (4300 digits) for integer string conversion"),
  checked again here: five failures in all, four behavioural in the record tool and one
  in the YAML parser.
- `e2d8bb3` (finding 14). "Nothing could be run against the parent" is wrong: with the
  accepted-record fixture of the tests, the parent's committed-record test passes a
  malformed record in a shallow clone and the new test fails it, as review 11 reports
  (not run again here).
- Parents. "Each commit's new tests were run against the code of the commit before it"
  is too broad: several runs used an earlier common revision (`95d5a17` for `a340347`
  and `2cb43af`; `0023e14` for `e225d58`, `b277a8e`, `8005fc3` and `a8aee6c`;
  `a8aee6c` for `392914a` and `6a7842f`). The list names the revision of each run;
  the statement holds only where the list's revision is the commit before.
- The README's status still named seven reviews, and its census of findings left out
  this review's sixteen. Both are corrected with review 11's record.
