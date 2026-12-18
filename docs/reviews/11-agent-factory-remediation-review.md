# Review 11: Codex review of the remediation of review 10

- Date: 2026-12-17
- Reviewer: OpenAI Codex, as a cloud task in its web interface, in a new session, run
  once. The model and its settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `e2958af`: the fourteen local commits
  that answered the sixteen findings of [review 10](10-agent-factory-remediation-review.md)
  (`a340347` to `e2958af`), on top of `95d5a17`, against `main` at `586c5a4`
- Brief: [`11-agent-factory-remediation-review-prompt.md`](11-agent-factory-remediation-review-prompt.md)

The brief calls this the tenth review of the factory: it is the tenth independent
review of it, numbered 11 here because 05 is the remediation report.

The fourteen commits were not on GitHub when the review ran. The reviewer checked that
the attached archive's embedded commit id was `e2958af`, cloned the attached Git
bundle with its whole history, checked that the 331 archived files matched the clone
byte for byte, ran the factory's tests (1,239 passed, in 46 minutes 34 seconds) and
reviewed that clone offline, running code in disposable copies with a stand-in GitHub
API and synthetic hook events. Part 1 of its output judges each finding of review 10
again, with a table of its own runs of the triage's parent comparisons, Part 2 lists
what it found, and each finding says what access it needs ((a) a factory agent through
its tools, (b) same-user local access, (c) GitHub API behaviour, (d) the owner's
procedure) and whether it must be fixed before the pull request is merged.

The review is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `/tmp/review` using step 3, a complete-history clone of the verified Git bundle at `e2958afcea2d6a2c2215be3e7872f895bdf5650d`, branch `factory/phase-1-loop`. The archive identified the same commit, and all 331 included files matched the clone byte for byte. All 1,239 factory tests passed in 46 minutes 34 seconds, and Ruff, formatting, mypy and `git diff --check` passed. Of Review 10's sixteen findings, I judge four fixed, eleven partly fixed and one not fixed. The fourteen remediation commits make substantial improvements, but I reproduced accepted publications with lost agent evidence, stale poll evidence, contradictory workflow identities and records that failed validation in a fresh clone, so I recommend changes before merging.

## Part 1: review 10's findings

All publication experiments used disposable repositories and local bare remotes. GitHub responses were simulated, hook events were synthetic, and no live GitHub workflow or Claude Code session was exercised. The reviewed checkout remained clean.

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | Partly fixed | The original `.gitattributes` spec escalated with exit 4, the guard denied the edit, and checkout conversion was refused independently for all five record files. `factory/policy.yaml:143`, `factory/records.py:630–636,716–794`. | An index entry with the correct blob but the wrong Git file type passed both byte comparisons and produced an invalid fresh checkout. Finding 5. |
| 2 | Partly fixed | Repeated two sequential starts and one stop, and the unreadable-file case. Both retained a running-agent count. `factory/hooks/stage.py:137–191`, `factory/records.py:838–913`. | Concurrent hook writers can lose both starts and reported models. A missing or structurally incomplete hook record can still lower an established count. Findings 1 and 10. |
| 3 | Partly fixed | The original contradictory outer branch, wrong outer SHA, blank workflow path and non-object listing entry all left the poll unfinished. `factory/records.py:1835–1872,1905–1964`. | Contradictory nested commit identities, malformed branch names and conflicting listings of the same run can still produce green polls. Finding 3. |
| 4 | Partly fixed | Both original unreadable-anchor ties, including the higher attempt of the same run, remained unresolved. `factory/records.py:1873–1903`. | An unreadable higher attempt with the selected run's identity can disappear before duplicate detection when its outer branch differs. Finding 4. |
| 5 | Partly fixed | Repeated conflicting page SHA, conflicting individual status SHA, case-only duplicate contexts and malformed status state. All remained unresolved. `factory/records.py:2235–2289`, `factory/rules.py:546–604`. | Later pages accept a floating-point count numerically equal to the first page's integer count. Finding 14. |
| 6 | Partly fixed | Repeated the deeply nested marker, oversized policy integer, different marked run and unavailable record lock. The original sequences invalidated the earlier proposal. `factory/records.py:2295–2381,3376–3386`, `factory/state.py:99–109,145–207`. | A request arriving during decision recording, overlong fallback paths, an incorrect marker round and unlocked fallback writes remain problematic. Findings 2, 6 and 7. |
| 7 | Fixed | Repeated the delayed builder stop after the approver was shown an escalation. `record-decision` refused the proposal, and a fresh approval was available. Both merge and return blockers are included in the digest. `factory/records.py:1295–1317,2492–2500,2654–2669`. | None found for a change in the displayed rule determinations between commands. Concurrent poll invalidation is addressed separately in finding 2. |
| 8 | Fixed | A successful transfer followed by a failed acknowledgement left `confirmed_at` null. Neither abort nor escalation followed by finish pushed a closing record. Repeating publication confirmed it and permitted the subsequent closing push. `factory/records.py:1706–1724,2969–3016`. | None found. |
| 9 | Partly fixed | The original foreign decision prefix, altered merge decision and pre-contract abort cases were handled correctly. I checked the committed and receiving copies. `factory/records.py:655–664,2578–2613,2768–2801,2843–2857`. | Foreign verification text and changes made after an escalation can still reach origin. The escalation also has a race in selecting its prior digest. Finding 8. |
| 10 | Fixed | With `diff.ignoreSubmodules=all`, an outside staged Git link was refused by commit and finish. Publication refused the dirty tree. A committed Git link subsequently removed was detected by the history checks. `factory/records.py:638–653,696–715,779–794`. | None found for the outside-folder Git-link defect. File types inside the permitted folder are addressed in finding 5. |
| 11 | Not fixed | Reproduced both documented layouts with synthetic files. The parent-directory input missed an intermediary `.env` name, and all three editing tools missed the protected cyclic alias. `factory/hooks/guard.py:149–170,210–307,341–397`, `factory/README.md:118–133,378–384`. | A further acyclic reverse alias involving an external `.env` link is also missed. Finding 11. |
| 12 | Partly fixed | Exercised all seven contradictions separately against a genuine accepted record, including the two diagnostic cases. All seven now received the expected specific refusals. `factory/rules.py:611–655,657–756,927–997`. | Other impossible timestamps, missing publication data, malformed rule digests and contradictory superseded polls still validate. Finding 9. |
| 13 | Partly fixed | Blank and space-padded event types, duplicated IDs in the immediately preceding listing and duplicated IDs after removal all failed the reset. `factory/gates/approval.py:108–190`, `factory/gates/run.py:433–508`. | The reset discards inconsistencies observed in its first event listing before it performs the removal. Finding 12. |
| 14 | Fixed | Repeated the malformed accepted history in actual depth-one, depth-four and full clones. The new pytest check failed in all three. The parent check passed in both shallow clones. The workflow requests full history. `factory/tests/test_config.py:382–394`, `.github/workflows/factory-gates.yml:46–56`. | None found. |
| 15 | Partly fixed | The old test failed after a legitimate upgrade to 2026.2. The revised test advanced the existing catalog correctly through further versions. The leap-day control passed. `factory/tests/test_price.py:640–699,860–888`. | The helper still assumes a narrower version grammar than the price gate supports. Finding 15. |
| 16 | Partly fixed | Reproduced six setup failures and one behavioural failure for the literal `7c7d7c3` comparison, then six behavioural failures and one passing control after adaptation. `docs/reviews/09-agent-factory-remediation-review.md:394–417`. | The correction is accurate. Review 10's own classification omits a new parser regression and overstates the inability to exercise the committed-record test. Finding 16. |

### Regression-test evidence

I reran the principal comparisons described in the triage and repeated the relevant selectors against the individual commits' immediate parents.

| Commit or comparison | Independent result |
|---|---|
| `a340347` | Four behavioural failures on its parent. |
| `2cb43af` | Three behavioural failures on its parent. Together with `a340347`, the seven failures against `95d5a17` agree with the triage. |
| `e225d58` | Three behavioural failures. Both running-agent assertions observed zero instead of one, and the stale proposal recorded a merge. |
| `b277a8e` | Two behavioural failures, one passing recovery control. |
| `8005fc3` | Ten failures and three passes. Nine cases reached an incorrectly completed poll, one encountered the unhashable-state exception, and the boolean-count case already passed. |
| `a8aee6c` | Four behavioural record-tool failures, plus a fifth failure in the YAML parser test when the selector includes both changed test modules. |
| `392914a` | Five behavioural failures and two diagnostic differences when the seven cases were exercised separately. The combined pytest test stops at its first failure on the parent. |
| `6a7842f` | Two behavioural failures and one diagnostic difference, as classified. |
| `e2d8bb3` | The parent test passed the malformed shallow-history fixture. The new test failed it. |
| `95c1a77` | The old assertion expected 2026.2 after the helper generated 2026.3. The revised regression passed with the existing numbered versions. |
| Review 09 correction, `7c7d7c3` | Six literal `KeyError` failures and one behavioural failure. The adapted comparison produced six behavioural failures and one pass. |

Several tests establish narrower properties than their names suggest. The checkout-conversion tests inspect the local commit and do not perform a receiving checkout. The overlapping-start test delivers its events serially. The poll-refusal tests restore the environment before recording a decision and do not interleave the two commands. The reset test supplies the same first and second listing. The new catalog regression checks distinct versions and append order, without independently calculating the expected next unused version.

## Part 2: findings

### 1. Concurrent hook updates can erase a builder's reported model and unmatched start

- Severity: High
- File(s): `factory/hooks/stage.py:122–191`, `factory/records.py:838–913`, `factory/tests/test_records.py:4832–4871`
- Needs: (a)
- Finding: I reproduced this with separate executions of the unchanged stage-hook script. A builder's first stop was still reading its transcript when another start of the same agent ID completed. The second start was visible on disk. When the first stop finished, it replaced the newer record with its older copy, reducing two starts to one. In a second experiment the resumed builder also stopped and reported the verifier's model before the earlier stop finished. That model was visible in the hook record and subsequently disappeared. The record tool reported zero running builders and model independence as `different`. Both experiments obtained accepted publication and successful validation. This depends on Claude Code allowing overlapping delivery to hook processes for the same ID, which I could not establish. All events in the experiment preceded the final reconciliation.
- Recommendation: Serialize lifecycle read-modify-write operations using a lock shared by the relevant hook writers and the record tool. Preserve cumulative starts, stops and model observations under that lock. Add a regression using concurrent hook processes in which the first stop finishes last, including a model conflict recorded by the second stop.
- Before merge: yes

### 2. A new poll request can arrive before a merge is recorded and still be ignored

- Severity: High
- File(s): `factory/records.py:1274–1286,2647–2742,2863–2868,3376–3386`, `factory/state.py:145–207`
- Needs: (a)
- Finding: With a captured proposal on a green poll, I paused `record-decision` after its check of the latest poll request, using a scheduling wrapper that left Git's answers unchanged. A concurrent `checks` invocation wrote a new poll ID while the record still had no outcome. I then allowed the decision command to continue. It recorded a merge on the old poll. The waiting `checks` command subsequently refused the already accepted outcome, and `finish` pushed an accepted record that validated using the old poll ID. This requires overlapping permitted orchestration commands. No evidence file had to be edited by hand. The new request-before-lock mechanism creates a window that the single comparison in `cmd_record_decision` does not cover.
- Recommendation: Give poll registration and decision finalization a common ordering mechanism. Make the transition to a decided state conditional on the same poll generation still being current, under synchronization that also governs new request registration. Add a deterministic two-process regression with the newer request durably recorded before the outcome is saved.
- Before merge: yes

### 3. Workflow selection still accepts contradictory identities

- Severity: High
- File(s): `factory/records.py:1835–1872,1905–1964,2077–2095`, `factory/tests/test_records.py:4988–5042`
- Needs: (c)
- Finding: I supplied a successful workflow whose outer head SHA was correct and whose explicit association with the current pull request named a different head SHA. The poll was green and carried an accepted, validated publication. Separately, a newer failed run naming the correct pull request and head branch but giving `..` as its base branch was treated as an old retarget and discarded. That also carried an accepted publication. A conflicting pull-request association on another attempt of the same run, and an attempt job naming a different head SHA, were accepted in separate polls. `usable_ref` establishes only the absence of whitespace, and filtering and job selection do not reconcile all supplied identities. These experiments depend on malformed or inconsistent Actions API data. I have no evidence that GitHub normally returns such responses.
- Recommendation: Validate branch references as usable Git branch names. Reconcile explicit association and job commit identities where the API supplies them and their semantics are established. Check conflicting run identities across the listing before excluding candidates as unrelated. Keep conflicting evidence unresolved through both reads.
- Before merge: yes

### 4. An unreadable anchor can still disappear despite sharing the selected run's identity

- Severity: High
- File(s): `factory/records.py:1873–1903,1966–2015`, `factory/tests/test_records.py:5044–5072`
- Needs: (c)
- Finding: I supplied a readable successful anchor and an unreadable failed entry with its same run ID and number, a higher attempt and another outer branch. The failed entry was discarded by the branch filter before it reached the unreadable-candidate identity check. The older success carried an accepted, validated publication. An entry with the same run identity and a readable title naming a different head similarly disappeared. An invalid branch spelling on a newer unreadable entry also produced a green poll. These cases depend on inconsistent GitHub listing evidence. A genuinely unrelated run on another branch remains a valid exclusion.
- Recommendation: Reconcile repeated run IDs and contradictory run numbers across relevant entries before using a title or branch to exclude them. Validate the outer branch independently. Add controls that distinguish an unrelated run with a different identity from a conflicting attempt of the selected run.
- Before merge: yes

### 5. A record blob can have the right bytes and the wrong Git file type

- Severity: Medium
- File(s): `factory/records.py:630–636,716–794,3172–3216`, `factory/tests/test_records.py:4721–4753`
- Needs: (b)
- Finding: In a disposable copy of the complete reviewed repository, I completed an ordinary run using the full pricing grid. Its receiving clone validated, including with `core.autocrlf=true` and the repository's existing attributes. I then repeated closure with a record's index entry retaining its ordinary file's blob bytes but carrying Git's symbolic-link mode. With either `assume-unchanged` or `skip-worktree`, and independently for `verify.md` and `decision.md`, the working file remained ordinary, both byte checks passed, and `finish` committed and pushed an accepted record. The receiving tree held mode `120000`. All four fresh clones failed validation. This requires same-user manipulation of Git metadata, which falls within the README's general trust boundary. The specific guarantee about index flags and receiving checkouts remains too strong.
- Recommendation: Check the index entry's mode and stage as well as its blob, and repeat the mode check on the committed tree. Require every present record file to be an ordinary file in both representations. Extend the regression to validate an actual receiving checkout and include equal-content, different-mode cases.
- Before merge: yes

### 6. Fallback path errors and an incorrect marker round preserve earlier poll evidence

- Severity: Medium
- File(s): `factory/records.py:2295–2381`, `factory/gates/spec.py:26`, `factory/README.md:251–268`
- Needs: (b)
- Finding: Starting from a captured proposal, with the poll note unable to be replaced or overwritten, I supplied an active marker containing a syntactically matching run name with an overlong path component. The fallback raised `OSError` while inspecting that candidate, before reaching the genuine writable record. Restoring the marker permitted a merge, accepted publication and successful validation on the old poll. A policy naming an overlong records folder produced the same result. Separately, an otherwise correct marker naming round 2 during round 1 caused the fallback to invalidate the wrong round. A merge was recorded on the earlier poll, although final validation subsequently withdrew it. The README fairly acknowledges local interference, but these cases leave a writable record available and exceed its stated fallback limitation.
- Recommendation: Bound run and records-path components, handle filesystem failures independently for each candidate, and continue scanning other candidates after one fails. Derive the active round from the record's authoritative progression, or invalidate every potentially current round when the marker disagrees. Test both an unusable first candidate and a correct run name with an incorrect round.
- Before merge: yes

### 7. The unlocked poll fallback can replace a record after it has closed

- Severity: Medium
- File(s): `factory/records.py:2311–2362,3376–3386`, `factory/state.py:126–143,210–235`
- Needs: (b)
- Finding: I forced both poll-note and lock acquisition failures and paused the fallback after it read an open record. I restored access and completed a separate `abort`, which committed and pushed the stopped record and removed the active marker. Resuming the fallback replaced the local record with its earlier snapshot plus a poll entry. The outcome reverted to null while the active marker remained absent. This is a controlled scheduling experiment involving same-user permissions. The README describes the unlocked fallback, but its promise that no poll writes to a closed run is incorrect. Atomic file replacement prevents a partial write while still permitting this lost update.
- Recommendation: Never replace a shared `run.json` without exclusive ownership. Use a separate durable invalidation indication when the normal lock is unavailable, and have approval and closure refuse unresolved invalidations. Test closure between the fallback's read and write.
- Before merge: yes

### 8. Foreign evidence can still be committed and published during escalation

- Severity: Medium
- File(s): `factory/records.py:402–436,1084–1100,1680–1707,2578–2613,2768–2789,2843–2921`
- Needs: (b)
- Finding: After a normal publication, I recorded an escalation, changed `decision.md`, and ran `finish`. The closing commit and receiving repository contained the additional text, and validation passed. Changing `verify.md` after a recorded merge caused the expected escalation, but the foreign verification text was committed and pushed with it. I also reproduced ordinary publication of altered verification text after a record commit. In a separate controlled interleaving, text introduced between `set_aside_foreign` and escalation's fresh `sha256_of` call became the prefix of the tool's new decision. The escalation computes its expected prior digest from the file again. These cases require same-user modification of evidence. The general authenticity limitation is fair, but the specific assertions about preserving only tool-written text are broader than the implementation.
- Recommendation: Establish the expected digest from the last recorded entry, or from the explicitly verified restoration, and retain that expectation through the append. Apply the ownership check to both evidence files immediately before every record commit and publication, including already escalated outcomes. Preserve unexpected content outside the published record. Check the receiving repository in each regression.
- Before merge: yes

### 9. Accepted records can still contradict their chronology and superseded evidence

- Severity: Medium
- File(s): `factory/rules.py:64,146–210,611–655,773–866,927–997`, `factory/records.py:250–278`, `factory/README.md:325–362`
- Needs: (b)
- Finding: Starting from a genuine accepted record in a full clone, I obtained successful validation after removing `published.at`, despite retaining the confirmation. Verification, gate, check and decision entries dated years before creation or after closure also validated individually. An impossible calendar date for the run's end was accepted. A superseded poll claiming success with zero stored results and the digest of an empty list passed despite naming the required checks. An earlier contradictory failed poll, a malformed optional result object and an object in the approver's `rules_shown_sha256` field also passed. I used the repository's evidence-rebinding helper where applicable. These are internal consistency failures, which the README's distinction between consistency and authenticity does not cover.
- Recommendation: Parse timestamps as calendar-valid UTC values, require publication time when confirmation exists and enforce chronology across all recorded evidence. Validate the new rules digest as a digest and check it against the decision-relevant state wherever that state is reconstructible. Enforce the semantics of finished and successful compact polls, including a possible result count, and validate every result object's field types. Add these cases to the genuine-record regression.
- Before merge: yes

### 10. Missing or structurally incomplete hook records still erase known running agents

- Severity: Medium
- File(s): `factory/records.py:838–913`, `factory/tests/test_records.py:4853–4871`, `factory/README.md:186–196,384–392`
- Needs: (b)
- Finding: I established a running builder count of one. Removing that builder's hook record reduced the count to zero. Replacing it with an empty JSON object produced the same result. In both cases the earlier proposal was correctly invalidated because the rules changed, but a new approval obtained a merge, accepted publication and successful validation without a corresponding builder stop. A structurally malformed entry with missing start information behaved similarly. The new test corrupts JSON syntax, which exercises only the unreadable-file branch. Same-user control of these files is fairly disclosed. The stronger claim that missing evidence cannot lower the count is inaccurate.
- Recommendation: Retain the identities of previously observed outstanding agents and require affirmative lifecycle evidence before clearing them. Treat an incomplete hook structure or an unavailable directory listing as uncertainty. Include deletion, an empty object and missing lifecycle fields in the regression.
- Before merge: no

### 11. An acyclic external `.env` intermediary is missing from reverse alias accounting

- Severity: Medium
- File(s): `factory/hooks/guard.py:149–170,210–321,341–397`, `factory/README.md:118–133,378–384`
- Needs: (b)
- Finding: I reproduced Review 10's two documented layouts. In an additional synthetic fixture, a link in the tree reached an external link named `.env`, whose target was an ordinary file back inside the tree. The guard denied Read through the external `.env` name and through the tree's link, but allowed Read through the ordinary target's name. All three identified the same file. There was no hard link, parent-directory component or cycle. The reverse search retains the final resolved target and loses the external intermediary's name. The README fairly describes the general machine-local boundary, but its enumeration of the file-rule exceptions is incomplete.
- Recommendation: Preserve relevant intermediary names and identities during reverse alias collection. Deny an operation when the bounded traversal cannot establish the necessary identities. Add this acyclic case alongside the two existing documented exceptions, and describe it explicitly until the traversal is corrected.
- Before merge: no

### 12. Approval reset forgets contradictory evidence from its first read

- Severity: Medium
- File(s): `factory/gates/approval.py:108–190`, `factory/gates/run.py:428–508`, `factory/tests/test_run.py:1220–1265`
- Needs: (c)
- Finding: I supplied three successive event listings to the reset. In separate experiments the first listing contained a blank event type, conflicting duplicate identities, or an existing event whose timestamp changed on the second read. The final two listings were mutually consistent. The reset deleted the label and returned success in all three cases. The first read is reduced to a stale/fresh answer and its evidence is discarded. The regression supplies identical first and second listings, so it cannot establish that uncertainty survives all reads. These results depend on incomplete or inconsistent issue-event responses. I have no evidence that GitHub normally produces them.
- Recommendation: Retain the initial event listing and reconcile it with the immediately preceding and post-removal listings. Preserve observed uncertainty through the reset, even if a later response appears consistent. Add independent inputs for all three reads.
- Before merge: no

### 13. The first build can freeze a spec different from the checked spec

- Severity: Medium
- File(s): `factory/records.py:495–548,582–609,655–685,1321–1338,1486–1549`
- Needs: (b)
- Finding: With a committed spec, I repeated `check-spec` on changed working bytes while an index flag hid the difference from Git status. Both `assume-unchanged` and `skip-worktree` permitted `begin build` to name the earlier commit as the contract even though its spec differed from the checked digest. After restoring the committed working bytes, the record tool committed the build record with that contradictory digest. The local gates ran, but `begin verify` and `validate` correctly refused the mismatch. I did not obtain accepted publication. This requires same-user Git metadata changes and is contained by later checks, so the broad trust boundary is fair.
- Recommendation: Compare the checked spec digest against HEAD, index and working bytes before storing the initial contract. Apply the same digest invariant before ordinary record commits once the contract exists. Add a regression in which an index flag is already present when the spec is rechecked.
- Before merge: no

### 14. Status-page count validation is inconsistent across pages

- Severity: Low
- File(s): `factory/records.py:2235–2281`, `factory/rules.py:546–604`, `factory/tests/test_records.py:5084–5144`
- Needs: (c)
- Finding: A first status page reporting integer `101` and a second reporting floating-point `101.0` produced a finished green poll and accepted publication. With the last status failing and the combined state consistently reporting failure, the same count discrepancy produced a completed failure that consumed a return. The first page requires an integer. Later pages reject booleans and compare values using Python equality, under which the float and integer compare equal. The boolean regression would pass even without its new type check because `True` already differs from 101. This depends on the API supplying a count outside its expected integer representation and does not establish that any status was actually omitted.
- Recommendation: Apply the identical strict integer and range check to every page before comparing counts. Add the numerically equal floating-point case and retain the valid integer control.
- Before merge: no

### 15. The catalog fixture still assumes numbered versions

- Severity: Low
- File(s): `factory/tests/test_price.py:640–699,860–888`, `factory/gates/price.py:54–60,198–225,286–297`
- Needs: (d)
- Finding: I used a Kestrel version of `2026.2-rc1` and appended its correct history entry. History validation reported no problems, the current tables were recorded, and the price gate passed. The revised catalog regression then failed with `the Kestrel block has no version`. The helper accepts only a four-digit year and a decimal sequence number, while the enforced version grammar also permits other characters. The new test correctly addresses the original fixed-number assertion and leap-day problem. Its broader claim about starting from any legitimate version remains unsupported.
- Recommendation: Generate an unused fixture version using the enforced version grammar and the existing history, independently of whether the current production version has a numeric suffix. Add a starting catalog with a valid nonnumeric suffix and calculate the expected fixture versions independently of the helper.
- Before merge: no

### 16. The review record and README still overstate parts of the evidence

- Severity: Low
- File(s): `docs/reviews/10-agent-factory-remediation-review.md:273–275,282–324`, `docs/reviews/09-agent-factory-remediation-review.md:394–417`, `factory/tests/test_subset_yaml.py:177–181`, `factory/README.md:6–24`
- Needs: (d)
- Finding: The correction to Review 09's `7c7d7c3` classification is accurate. The principal Review 10 parent comparisons also agree with my runs. However, `a8aee6c` introduced a fifth test matching `r10_6` in the YAML parser module. Against the immediate parent it fails with the uncaught integer-conversion `ValueError`, in addition to the four behavioural record-tool failures. The triage describes four of four without identifying the narrower module selection. It also says nothing could be run against the committed-record test's parent, although the accepted-record fixture allows exactly that comparison. Several grouped runs use an earlier common baseline despite the general statement that every commit was tested against its immediate parent. Finally, the README's status still says seven reviews and its opening census omits Review 10's sixteen findings.
- Recommendation: Record the module paths, exact comparison revisions, selectors, adaptations and failing assertions for each comparison. Include the parser regression, the shallow-history comparison and the updated review census. Preserve the accurate Review 09 correction.
- Before merge: no

## Part 3: finding 11 and the stated boundary

The README now describes Review 10's two original link layouts fairly, including the distinction between a `..` in a link target and one in the tool's original argument. The additional acyclic reverse alias in finding 11 means the stated list is still incomplete. Deferring the traversal work is reasonable for this personal portfolio project if the additional limitation is documented, the owner controls the local layout and the guard remains explicitly best effort. The lifecycle boundary needs more work before merge. A start delivered after the last reconciliation is an unavoidable limitation without a delivery guarantee from the orchestrator. Losing an already delivered start or an already recorded model through concurrent local writes is preventable. I would accept the delivery limitation after the hook writers and final reconciliation are synchronized and the remaining missing-record limitation is described accurately.

## Claims

| Claim | Verdict | Evidence |
|---|---|---|
| A | Does not hold | The outside-folder Git-link fix works, but equal-content record entries with symbolic-link modes survived both byte checks and reached origin. `factory/records.py:716–794`. |
| B | Holds | The tested history, destination, tag, lease and closing-confirmation controls refused the relevant unsafe transfers, including the original failed-acknowledgement sequence. `factory/records.py:353–382,1013–1058,1084–1100,2969–3016`. |
| C | Does not hold | The initial contract can name a commit containing a different spec from the one checked, and a subsequent record commit can preserve the inconsistency before later checks refuse it. `factory/records.py:582–609,1321–1338`. |
| D | Does not hold | Four accepted publications with incorrect index file types validated locally and failed validation in fresh full receiving clones. `factory/records.py:716–794,2873–2884,3172–3216`. |
| E | Does not hold | A newer request recorded during decision processing left the old poll carrying an accepted merge, and the unlocked fallback independently replaced a closed record. `factory/records.py:2311–2362,2668–2672,2863–2868,3376–3386`. |
| F | Does not hold | Contradictory workflow associations and anchor attempts produced green polls, and a malformed later status-page count permitted a completed failure. `factory/records.py:1835–1903,1921–1964,2235–2289`. |
| G | Does not hold | An external intermediary `.env` link was missed through its ordinary target's name in an acyclic layout outside the three listed exceptions. `factory/hooks/guard.py:210–321,341–397`. |
| H | Does not hold | Concurrent hook processes erased a recorded start and a conflicting model before reconciliation, and missing hook evidence could also lower a known count. `factory/hooks/stage.py:137–191`, `factory/records.py:838–913`. |
| I | Does not hold | The rule-determination digest fixes the original proposal problem, but escalation can still adopt newly introduced text and closure can publish foreign evidence. `factory/records.py:2578–2613,2662–2669,2768–2789,2843–2921`. |
| J | Does not hold | Inconsistencies in the initial event listing were discarded before reconciliation of the two later reads. `factory/gates/run.py:428–508`. |
| K | Does not hold | Full validation accepted impossible evidence times, missing publication time, contradictory compact polls and malformed fields despite correctly refusing the seven original regression cases. `factory/rules.py:611–655,927–997`. |
| L | Holds | The committed-record test now fails when accepted history goes unchecked, and the factory-tests job explicitly requests full history. `factory/tests/test_config.py:382–394`, `.github/workflows/factory-gates.yml:46–56`. |
| M | Does not hold | The earlier review correction is accurate, but the current documentation overstates lifecycle, checkout, poll and validation guarantees and incompletely classifies the parent regressions. `factory/README.md:186–227,251–268,325–362`, `docs/reviews/10-agent-factory-remediation-review.md:282–324`. |

## Remaining risks after merge

- The local bootstrap gate skipped scope because the change contains no factory run, identified 61 high-risk paths requiring human approval and found no price difference across 36,980 cases. The bootstrap pull request still requires independent human review of the policy and workflow code it introduces.
- Adding `human-approved` authorizes the high-risk changes under the policy. It does not establish the correctness of agent accounting, workflow selection or record publication.
- The actual Actions API response shapes, issue-event completeness and ordering, anchor execution and checkout behaviour, and Claude Code hook delivery ordering remain unverified. Findings 3, 4, 12 and 14 depend on API behaviour outside the stated assumptions. Finding 1 depends on concurrent hook delivery.
- The local guard remains best effort. Same-user control of Git metadata, hook records and filesystem links can influence evidence. The documented external hard-link and prepared-link limitations remain, together with the additional alias described above.
- The final record creates a new pull-request head. The owner must check that head's required results, the label and the current base immediately before merging. The bootstrap anchor exception must be accounted for separately. Without branch protection, failed checks still depend on human enforcement.
- The complete suite passed in this review. The earlier intermittent pricing failure did not recur, so its original cause remains undetermined.

**Recommendation: Request changes to `e2958af`. Approve pushing and merging once findings 1–9 marked “Before merge: yes” are corrected, their regressions pass and the complete suite passes again.**

## Triage

Every finding was checked against the code before it was classified; none was rejected.
Status values: **fixed** (with a regression test that fails without the fix, commit
noted), **partly fixed** (the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason here) and **not
changed** (with the reason). Result: 15 fixed, 0 partly fixed, 1 not changed, 0
rejected. All nine findings marked "Before merge: yes" (1 to 9) were worked on, and so
were six of the seven marked "no"; finding 11 is a stated limit.

The fixes were written by the same coding agent that wrote the code under review, on
17 December 2026, and nobody else has reviewed them. Review 11 judged four of the
fifteen findings of review 10 that its triage called fixed as fixed, and the other
eleven as partly fixed, so these statuses are the author's claim, to be checked.
Nothing of the factory has run for real: no factory run, no live Claude Code session
and no live GitHub workflow of the factory. The tests use canned GitHub answers,
synthetic hook events, disposable repositories and local bare remotes.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | Concurrent hook updates can erase a builder's reported model and unmatched start | High | fixed (`27d25a8`) | The stage hook reads the transcript first, then reads, changes and writes the hook record under the run's lock of its hook records (`factory/.work/<run>/agents.lock`); the record tool reads the records under the same lock. The review's two sequences are tests that run the real hook script while another holds the record, and a third shows the hook waits for the lock. Claude Code's own delivery of hook events was not observed: whether it runs two hook processes for one agent at once is not known, and the lock does not depend on it. |
| 2 | A new poll request can arrive before a merge is recorded and still be ignored | High | fixed (`353d10c`) | A poll request is noted only under its own lock (`factory/.work/poll.lock`), and `record-decision` holds it from its look at the latest request until the decision is saved. The test pauses `record-decision` after its look, as the review did, and runs `checks` meanwhile: the request now waits, and is noted after the decision. A control shows a request noted before the look stops the decision. |
| 3 | Workflow selection still accepts contradictory identities | High | fixed (`5be40c4`) | Branches are read with Git's branch-name rules (`..`, `@{`, control characters and the rest of `check-ref-format`); an association naming this pull request at another head than its run, another attempt of the same run with a conflicting association, and a job naming another commit than its run leave the workflow unresolved, in both reads. Four tests and a control. Against canned answers only. |
| 4 | An unreadable anchor can still disappear despite sharing the selected run's identity | High | fixed (`5be40c4`) | Before any entry of a listing is passed over by its branch or its title, the listing must not give one run id or one run number twice. The review's three cases are tests. A run with another id and number on another branch is still passed over. |
| 5 | A record blob can have the right bytes and the wrong Git file type | Medium | fixed (`f620355`) | A record commit refuses a record file that the index holds as anything but an ordinary file (mode 100644, stage 0), and reads the modes back from the commit. The review's four cases (two files, two index flags) are tests; each then closes normally once the entry is put right, and its fresh clone validates. |
| 6 | Fallback path errors and an incorrect marker round preserve earlier poll evidence | Medium | fixed (`353d10c`) | The fallback tries each candidate record on its own, so an overlong name in the marker or the policy does not stop it before the genuine record, and it writes into the round the record is in (one more than its returns), not the marker's. A command refuses a marker whose round is not the record's. Four tests. |
| 7 | The unlocked poll fallback can replace a record after it has closed | Medium | fixed (`353d10c`) | The fallback writes nothing without the record lock. The test pauses the fallback after its read, as the review did, and shows that it holds the lock while it reads. The separate durable sign of an invalidation that the review suggests for a `checks` that can take neither the note nor the lock was not built; that case leaves no trace, and the README states it. |
| 8 | Foreign evidence can still be committed and published during escalation | Medium | fixed (`f620355`) | `verify.md` and `decision.md` must hold what the tool last wrote before every record commit, in the commit a publication pushes, and before the closing push. Closing sets foreign text aside for every outcome (not only for a stopped run), which withdraws an acceptance. The tool keeps a copy of its own last text in the run's work folder, so it is put back even when it was never committed. An escalation appends onto the digest the set-aside left, never onto the file read again. Five tests, each checking the receiving repository. |
| 9 | Accepted records can still contradict their chronology and superseded evidence | Medium | fixed (`c0436a6`, then `83921be` and `f597462`) | `validate` requires real dates and times, dates every gates, verify, checks and decisions entry (and a withdrawal) within the run, requires the publication's time when it is confirmed, holds a judged poll to what it says of itself whether it keeps its results or only their count, checks the kinds of a result's fields, and requires `rules_shown_sha256` to be a digest on an approve stage only. The review's ten cases are one test on a genuine accepted record through `validate`. The whole suite then found two defects of `c0436a6` itself, both fixed (see below): a list as a check's name raised in the new poll check (`83921be`), and a close run again after a failed push dated its withdrawal after the run's end, so the run could not be closed (`f597462`). |
| 10 | Missing or structurally incomplete hook records still erase known running agents | Medium | fixed (`27d25a8`) | A build or verify stage names the agents it ended with running (`agents_open`); a name stays open until a hook record shows that agent stopped. A record without the fields the hook always writes counts as one that cannot be read. The review's three cases (removed, an empty object, without its start) are tests, with a control in which a record that shows the stop closes the agent. |
| 11 | An acyclic external `.env` intermediary is missing from reverse alias accounting | Medium | not changed | Marked "no" before merge and needs same-user local access to prepare. The README's guard section and its Limits now name it as the third layout: a file of the tree that a link named `.env` outside the tree points to is protected through the link names, not through its own name. A later pull request can keep the names of intermediaries in the reverse search, as the review recommends. |
| 12 | Approval reset forgets contradictory evidence from its first read | Medium | fixed (`495a1ea`) | The reset keeps its first listing of events and reconciles it with the look before the removal as well as the look after it; what the first could not tell fails the job. The review's three cases are tests with three different listings, and a control in which the three agree. Against canned answers only. |
| 13 | The first build can freeze a spec different from the checked spec | Medium | fixed (`a6851b3`) | `begin build` checks the spec in HEAD, the index and the working tree against the one `check-spec` accepted, as if the contract were already fixed at HEAD, and every record commit after it checks the same. The test hides the change with each index flag and then, after the build, gives the record a checked digest that is not the contract's spec. |
| 14 | Status-page count validation is inconsistent across pages | Low | fixed (`5be40c4`) | Every page's count of statuses, and every count of check runs and jobs, must be a whole number of the integer type. Three tests (a float on the second status page, green and failed; a float job count). |
| 15 | The catalog fixture still assumes numbered versions | Low | fixed (`3c0de82`, tests only) | The fixture reads any version and counts on the number at its end, or adds one, in the gate's grammar. A new test starts from "2026.2-rc1" and from "2026.2-final", each with its history entry, and states the versions it expects. |
| 16 | The review record and README still overstate parts of the evidence | Low | fixed (this commit) | The record of review 10 gets a section of corrections at its end, and the README's status names ten reviews and every census. Below, each comparison names its module, its revision, its selector and the assertion that failed. |

Beyond the findings: the fixes for findings 1 to 9 were each checked with their own
tests and their neighbours, and the whole suite was run only after all of them, at
`c0436a6`. It failed: 101 failed, 1,173 passed, in 36 minutes 25 seconds. The failures
had four causes, each fixed in a commit of its own:

- `test_r09_10_no_verdict_or_decision_comes_before_the_build` (broken by `f620355`).
  The check of the evidence files that `f620355` added to record commits ran before the
  check of which files a commit may change at that point, so a `verify.md` written
  before the build was refused as foreign evidence instead of as a file that may not be
  committed yet; the refusal stood, its message changed. `b3a5246` moves the evidence
  check after the files allowed, without changing the test.
- `test_r06_5_a_verification_record_changed_after_the_decision_costs_the_acceptance`
  and `test_r08_6_finish_never_publishes_an_accepted_record_that_would_not_validate`
  (broken by `f620355`). `finish` now sets a changed `verify.md` or `decision.md` aside
  before it compares digests, so the escalation names that step instead of the digest
  mismatch. The outcome the tests check (escalated, the merge withdrawn) is unchanged.
  `53f374d` changes the two expected reasons and adds a check that the file on the
  receiving repository is the tool's text, not the hand edit.
- 98 tests of `factory/tests/test_rules.py` (broken by `c0436a6`). Its synthetic records
  had none of the times `c0436a6` requires, and some of their polls contradicted
  themselves by accident, so `validate` stopped at those problems of shape and never
  reached the problem each test was written for. `825ce99` gives the records the times
  the tool writes; the expectations it changes are listed below.
- One of those, `test_r06_7_a_malformed_value_anywhere_is_reported_and_never_raised`,
  showed a defect of `c0436a6` itself: a list as a check's name raised `TypeError` in
  the new poll check, so `validate` gave only its catch-all for a value of an
  unexpected shape. `83921be` collects only text names.

While the time rule was checked against what the record tool writes, one more defect of
`c0436a6` was found: after a closing push was refused, `abort`, or `finish` run again,
withdrew the merge after the end the first attempt had written, the record no longer
validated, and the run could not be closed. `f597462` moves the run's end to the last
closing step, with a test of both commands. The whole suite then passed at `825ce99`:
1,288 tests, in 38 minutes 5 seconds, serial. The commits after it change only
documentation.

How each fix was checked: each commit's new tests were run against the code of the
commit immediately before it (the "parent"), keeping the new tests, and each failure is
classified as **behavioural** (the defect happens on the parent), **diagnostic** (the
parent refused too, with other wording) or **setup** (the test cannot run on the
parent). The assertion that failed is named. All selectors are over
`factory/tests/test_records.py` unless another module is named.

- `27d25a8` (findings 1 and 10), against `e2958af`, `-k "r11_1_ or r11_10"`: 6
  behavioural, 1 control passes. The two overlapping-stop cases fail at `assert (1, 1)
  == (2, 1)` and `assert (1, 1) == (2, 2)` (a start, and with it a stop and a model,
  lost); the lock test at `assert 0 is None` (the hook did not wait); the three
  missing-record cases at `assert 0 >= 1` (no running agent left).
- `353d10c` (findings 2, 6 and 7), against `27d25a8`, `-k "r11_2 or r11_6 or r11_7"`:
  6 behavioural, 1 control passes. The decision recorded while a poll was asked for
  fails at `assert (False, True) == (True, True)` (the decision was recorded on the old
  poll); the overlong marker and the overlong records folder end in a traceback
  (`OSError: [Errno 36] File name too long`); the marker naming round 2 at `assert (2,
  ...) == (1, ...)` (the entry went into round 2); the marker whose round is not the
  record's at `assert 0 == 1` (`checks` exited 0, all green); the lock test at "the
  fallback read a record without the record lock".
- `5be40c4` (findings 3, 4 and 14), against `353d10c`, `-k "r11_3 or r11_4 or
  r11_14"`: 10 behavioural, 1 control passes. Each fails at the test's assertion that
  the poll is unresolved (`(True, True) == (False, False)`, once `(True, False)`): the
  poll finished.
- `f620355` (findings 5 and 8), against `5be40c4`, `-k "r11_5 or r11_8"`: 9 of 9
  behavioural. The four link-mode cases: `finish` closed accepted; the three
  publication cases: the added text reached the receiving repository (the assertion on
  the remote comes first); the two commit cases: `commit` and `publish` exited 0; the
  escalation appended to text written after its look.
- `c0436a6` (finding 9), against `f620355`, `-k r11_9`, one test of ten cases that
  collects every case it misses: 8 behavioural (`validate` exited 0, "1 run record(s)
  are well-formed"); 2 diagnostic (exit 1 without the expected diagnostic: the end on a
  day that does not exist, and the result whose run is not an id).
- `b3a5246` (the regression above): `test_r09_10_no_verdict_or_decision_comes_before_the_build`
  passes on `5be40c4`, fails on `f620355` and `c0436a6` at `assert
  'factory/runs/<run>/verify.md' in 'run_record: verify.md is not what the record tool
  last wrote into it; ...'`, and passes after `b3a5246`. The whole suite was not run
  between `f620355` and `c0436a6`; the full run at `c0436a6` found it.
- `495a1ea` (finding 12), against `c0436a6`, `factory/tests/test_run.py -k r11_12`: 3
  behavioural (the reset deleted the label and exited 0, `assert 0 == 1`), 1 control
  passes.
- `a6851b3` (finding 13), against `b3a5246`, `-k r11_13`: 2 of 2 behavioural (`begin
  build` exited 0 and fixed the contract). With only the change to `begin build`, the
  same test fails twice at the record commit, which exited 0 with a checked digest that
  is not the contract's spec: the check of record commits is needed on its own.
- `53f374d` (tests only): the two finish tests as they were pass on `5be40c4` and fail
  on `f620355`, each at its `assert any(...)` on the reason (the reason now names the
  set-aside step).
- `f597462`, against `53f374d`, `-k r11_9_a_close_run_again`: 2 of 2 behavioural;
  `abort` and `finish` exited 1 with "the record is not well-formed: decisions[0]:
  'withdrawn_at' is after the run ended".
- `83921be`, with the tests of `825ce99`, `factory/tests/test_rules.py` against the
  validator of `f597462`: 1 behavioural, 203 pass. The malformed-value test fails at
  `(('checks', 0, 'results', 0, 'name'), [])`: only the catch-all was reported.
- `3c0de82` (finding 15, tests only), `factory/tests/test_price.py -k r11_15`, with the
  fixture of `a6851b3`: 2 behavioural ("the Kestrel block has no version"); the test of
  the new helper's own versions passes, since it does not use the old fixture.

Changes to existing tests. `test_r09_10_no_verdict_or_decision_comes_before_the_build`
was made to pass by changing the code, not the test. Two commits change existing tests,
because a fix of this round changed what the code reports, not whether it refuses:

- `53f374d`: the two finish tests above expect the set-aside reason. The outcome they
  check is unchanged, and each gains a check on the receiving repository.
- `825ce99`, in `factory/tests/test_rules.py`: the fixtures and the entries some cases
  write in carry the times the tool writes, inside the run; two withdrawals move from
  09:31 to 09:29, inside a run that ends at 09:30. Five expectations change, each with
  a comment, because the input contradicts itself and the new poll check names that
  first: the hand-set list of missing checks ("a finished poll names a check that is
  missing or pending"), a failed poll that names no failure ("... names no failed
  check"), a passed poll without results ("... has fewer results than the checks it
  requires"), a deleted required result ("... has no result for a check it requires"),
  and a list as a result's run id ("has a 'run' that is not an id"). For the first two
  a case with a poll the tool could write is added, and it still expects the old
  message ("Checks missing", "not all green"). In `test_r06_7_a_contradiction_validate_used_to_accept_is_named`
  the unfinished poll is now one that did not pass, which still expects "a poll of the
  checks that did not finish", and the old input (unfinished, passed) is a new case
  expecting "a poll that did not finish passed". No assertion was removed.

Part 3 of the review accepted the limit of a start that Claude Code delivers after the
last look at the hook records, once the hook writers and the final reading are
synchronized and the limit of missing records is described accurately. Both are done
(findings 1 and 10); the README states the delivery limit. The review's other
suggestion, keeping the intermediaries' names in the guard's reverse search, is not
built (finding 11).

## Corrections after review 12

[Review 12](12-agent-factory-remediation-review.md) checked this triage on 18 December
2026. The text above is left as it was written; these corrections hold where it
differs.

- Statuses. Of the fifteen findings this triage calls fixed, review 12 judged four
  fixed (1, 5, 7 and 14) and eleven partly fixed (2, 3, 4, 6, 8, 9, 10, 12, 13, 15 and
  16), and finding 11 not fixed, as this triage says. Review 12's findings name what
  remained; its triage says what was done.
- `27d25a8` (findings 1 and 10). The parent run is two comparisons, and the triage
  gave the second as if it were the first. Checked again on 18 December 2026, with the
  tests of `27d25a8` and the code of `e2958af`, `-k "r11_1_ or r11_10"` over
  `factory/tests/test_records.py`:
  - Literal (the tests as committed): 3 behavioural, 4 setup. The two overlapping-stop
    cases fail at `assert (1, 1) == (2, 1)` and `assert (1, 1) == (2, 2)`, the lock
    test at `assert 0 is None`; the three missing-record cases and the control raise
    `KeyError: 'agents_open'`, a field `27d25a8` adds, before they reach what they
    check. The control does not pass in this comparison.
  - Adapted (the assertions on `agents_open` removed, and the control's tuple reduced
    to `agents_running == 0`): 6 behavioural, the three missing-record cases now at
    `assert 0 >= 1`, and the control passes. This is the comparison the triage
    describes.
- `f620355` (findings 5 and 8). Its nine tests are four mode cases (two files, two
  index flags), two receiving-repository cases (text added to `decision.md` after an
  escalation, and to `verify.md` after a merge), two command cases (a record commit and
  `publish` exited 0) and one escalation; not "three publication cases" beside the two
  commands. All nine failed behaviourally, as the triage says.
