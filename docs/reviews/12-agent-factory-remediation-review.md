# Review 12: Codex review of the remediation of review 11

- Date: 2026-12-18
- Reviewer: OpenAI Codex, as a cloud task, run once. The model and its settings were
  not recorded.
- Scope: branch `factory/phase-1-loop` at commit `c7e6614`: the sixteen commits that
  answered the sixteen findings of [review 11](11-agent-factory-remediation-review.md)
  (`27d25a8` to `c7e6614`), on top of `e2958af`, against `main` at `586c5a4`
- Brief: [`12-agent-factory-remediation-review-prompt.md`](12-agent-factory-remediation-review-prompt.md)

The brief calls this the eleventh review of the factory: it is the eleventh independent
review of it, numbered 12 here because 05 is the remediation report.

The commits were on GitHub when the review ran. The reviewer cloned the attached Git
bundle with its whole history (step 3 of the brief), ran the factory's tests in
batches (1,288 passed), and reviewed that clone offline, running code in disposable
repositories with local bare remotes, synthetic hook events and stand-in GitHub
responses. Part 1 of its output judges each finding of review 11 again, with a table
of its own runs of the triage's parent comparisons, Part 2 lists what it found, and
each finding says what access it needs ((a) a factory agent through its tools, (b)
same-user local access, (c) GitHub API behaviour, (d) a mistake in a procedure or a
record) and whether it must be fixed before the pull request is merged.

The review is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `/tmp/review` using step 3, a complete-history clone of the verified Git bundle at `c7e6614491d060d9da9674d2a169decba0706abd`, branch `factory/phase-1-loop`. All 1,288 factory tests passed in separate batches, as did Ruff, formatting, mypy and `git diff --check` for the sixteen commits since `e2958af`. I judge four of Review 11's findings fixed, eleven partly fixed and one not fixed. The changes substantially improve synchronization and record validation, but I reproduced accepted publications with an unreviewed commit, an unaccounted builder, contradictory workflow evidence and foreign decision text. I recommend changes before merging.

## Part 1: review 11's findings

All experiments were offline, using disposable repositories, local bare remotes, synthetic hook events and stand-in GitHub responses. No live GitHub workflow or Claude Code session was exercised. The reviewed clone remained clean.

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | Fixed | Repeated both overlapping-stop sequences and the lock contention test. Both starts, both stops where applicable, and the conflicting model survived. `factory/hooks/stage.py:150–207`, `factory/state.py:143–161`, `factory/tests/test_records.py:5350–5423`. | None found for lost updates between cooperating hook writers. Stage attribution remains a separate problem in finding 2. |
| 2 | Partly fixed | The scheduled decision-versus-request regression and its control passed. A normal request waits until the decision is saved. `factory/records.py:2871–2886`, `factory/state.py:168–200`. | An earlier registered request can resume after a newer fallback request and regain standing. Finding 6. |
| 3 | Partly fixed | The four contradictory workflow cases remained unresolved. The valid association and job control passed. `factory/records.py:1975–2009,2090–2129,2246–2266`. | `HEAD` passes the branch checker. A contradictory job listing containing a non-object can also be accepted. Finding 3. |
| 4 | Partly fixed | All three regressions passed. I independently tested the same ID with another number, the same number with another ID, and a genuinely unrelated run. `factory/records.py:1978–1983,2011–2042`. | An unreadable newer anchor on branch `HEAD` disappears. The selected anchor's own commit can change between reads. Findings 3 and 4. |
| 5 | Fixed | Both index flags and both evidence files were refused in mode `120000`. After repair, closing and receiving-clone validation succeeded. `factory/records.py:743–750,817–874`, `factory/tests/test_records.py:5852–5877`. | None found for the equal-content, wrong-mode defect. The checkout-equivalence guarantee has a separate limitation in finding 10. |
| 6 | Partly fixed | The overlong marker, overlong policy folder, wrong round and mismatched-marker regressions passed. `factory/records.py:304–314,2484–2549`, `factory/tests/test_records.py:5591–5652`. | A failed fallback write can preserve the earlier green poll even when the record lock was obtained. Finding 7. |
| 7 | Fixed | Repeated the unavailable-lock sequence. The fallback never reached the record read, abort closed the run, and no subsequent write reopened it. `factory/records.py:2499–2520,3643–3657`, `factory/tests/test_records.py:5655–5679`. | None found for the unlocked fallback overwrite. |
| 8 | Partly fixed | The five new regressions passed, including restoration after escalation and the scheduled change immediately after `set_aside_foreign`. `factory/records.py:2765–2850,3010–3044`, `factory/tests/test_records.py:5880–5967`. | Text changed after the append can become the recorded digest. Foreign text committed and restored before publication remains in pushed history. Findings 5 and 8. |
| 9 | Partly fixed | All ten original contradictions received their expected diagnostics. Both retry-after-failed-push cases passed, as did the malformed-name regression. `factory/rules.py:68–77,628–740,1031–1107`, `factory/records.py:3153–3167`. | Contradictory compact and full earlier polls, impossible ordering inside the run, and an unrelated valid-looking rules digest still validate. Finding 9. |
| 10 | Partly fixed | Removal, an empty object and missing start information after an established open identity retained the count. An actual subsequent stop cleared it. `factory/records.py:914–1024,1516–1534`. | An unmatched start can disappear before that identity is first preserved. A start delivered between stages can be ignored altogether. Findings 2 and 11. |
| 11 | Not fixed | Reproduced the three documented layouts with synthetic files. `factory/hooks/guard.py:149–170,210–307,341–397`, `factory/README.md:119–137,421–426`. | The external intermediary can also point to an ordinary file outside the repository that has a second tree alias. Finding 14. |
| 12 | Partly fixed | All three distinct-listing regressions failed the reset appropriately. The consistent control passed. `factory/gates/run.py:428–477,499–519`, `factory/tests/test_run.py:1275–1324`. | A contradictory first listing can be treated as fresh before reconciliation. Malformed event IDs and blank label names can survive reconciliation. Finding 13. |
| 13 | Partly fixed | Both hidden-spec regressions passed. The subsequent inconsistent digest was refused by an ordinary record commit. `factory/records.py:600–628,795–807,1437–1456`. | `check-spec` can bind the parsed metadata of one file to the digest of another. A subsequent build also skips the initial contract comparison. Finding 12. |
| 14 | Fixed | Both floating-point second-page cases and the floating-point job count remained unresolved. I also tested a floating-point check-run count. `factory/records.py:1898–1927,2251–2255,2407–2453`. | None found for whole-number counts. |
| 15 | Partly fixed | The numbered, release-candidate, final and leap-day controls passed, with explicit expected versions. `factory/tests/test_price.py:640–711,928–960`. | A gate-accepted version with a sufficiently long numeric suffix raises during integer conversion. Finding 15. |
| 16 | Partly fixed | The Review 10 corrections concerning the parser, shallow history and grouped comparisons are supported. The README census is updated. `docs/reviews/10-agent-factory-remediation-review.md:343–371`, `factory/README.md:6–27`. | Review 11's own literal parent comparison for `27d25a8` differs from the recorded classification. Finding 16. |

### Regression-test evidence

I ran all 1,288 tests across batches using the installed API environment, with bytecode and pytest caching disabled. I also repeated the following comparisons in separate temporary trees containing the implementation of the indicated parent and the relevant regression tests.

| Commit | Independent result against its parent |
|---|---|
| `27d25a8` | Three behavioural failures and four setup failures in the literal comparison. After removing only the assertions on the newly introduced `agents_open` field, six behavioural failures and one passing control across the two selectors. |
| `353d10c` | Six behavioural failures and one passing control, including both path-length exceptions and the unlocked fallback. |
| `5be40c4` | Ten behavioural failures and one passing control. Nine incorrect green completions and one incorrectly completed failure. |
| `f620355` | Nine behavioural failures. Four accepted wrong-mode closures, two receiving-repository content failures, two incorrectly successful commit/publication commands and one incorrectly successful escalation. |
| `c0436a6` | The combined regression collected ten discrepancies. Eight cases validated incorrectly and two failed with different diagnostics, as recorded. |
| `495a1ea` | Three behavioural failures and one passing control. |
| `a6851b3` | Two behavioural failures at the first `begin build`. |
| `f597462` | Two behavioural failures. Both retries failed because the withdrawal followed the recorded end. |
| `83921be` | With the `825ce99` rules tests, one behavioural failure and 203 passes. The list-valued check name produced only the generic diagnostic. |
| `3c0de82` | With the earlier catalog fixture, two behavioural failures and one passing helper control. |
| Review 10 correction, `a8aee6c` | The additional YAML parser regression raised the uncaught integer-conversion exception on its parent. |
| Review 10 correction, `e2d8bb3` | The parent committed-record test passed the malformed shallow-history fixture. The revised test refused it because the history was unchecked. |

I also repeated the three existing regressions associated with `f620355`. All three passed at `5be40c4`. All three failed at `f620355` and `c0436a6`. At `b3a5246` the early-verdict regression passed again and the two earlier finish assertions still failed, exactly where the triage says.

**The changes to existing tests preserve their substantive checks.** In `53f374d`, the two finish tests retain the escalation or withdrawal assertions and gain checks on receiving content. In `825ce99`, the revised fixtures provide valid times, the five changed expectations identify earlier refusals of the same contradictions, and the additional missing-check, failed-poll and unfinished-poll cases retain the older purposes. I found no substantive weakening in these two commits.

Several new regressions establish narrower properties than their names suggest.

- `factory/tests/test_records.py:5350–5423` verifies preservation of overlapping updates and that a hook waits for the lock. It does not establish that every builder record belongs to a stage the record tool examines.
- `factory/tests/test_records.py:5536–5564` exercises the normal note-writing path. Its scheduling assertion does not cover the transition from a registered request to a later fallback-only request.
- `factory/tests/test_records.py:5655–5679` establishes that an unavailable record lock prevents the fallback read. It does not establish successful invalidation when the lock is available but the record cannot be replaced.
- `factory/tests/test_records.py:5852–5877` checks the remote before repair and a fresh clone afterwards. It does not assert that local HEAD remained unchanged after the refused commit.
- `factory/tests/test_records.py:5880–5967` checks two receiving-content cases, two refused commands and one scheduled escalation. The scheduled case changes the file before `append_record` checks its prior digest. It misses changes during the append and before the new digest is recorded.
- `factory/tests/test_records.py:6032–6061` correctly collects all ten original contradictions. A validator that checks only the summary flags of superseded polls, or only the form of the rules digest, still passes it.

## Part 2: findings

### 1. The closing push can send a different commit from the one it checked

- Severity: High
- File(s): `factory/records.py:3205–3210,3227–3275,1153–1175`
- Needs: (b)
- Finding: After an ordinary recorded merge, I paused `finish` immediately after the real `closing_push_problem` returned successfully. I committed an additional `docs/unverified.md` as a separate local process, then resumed `finish`. The checked commit was `23cc9c22ac23`; the receiving branch ended at `15fdf2e52000`, including the additional file. The tool reported an accepted closure and a successful push. A fresh clone validated. The lease protected the old remote tip but the closing command obtained local HEAD again after checking it. The README fairly identifies same-user control as a general limitation, but its specific promise that the exact checked commit is pushed is false.
- Recommendation: Resolve the closing commit once, pass that object ID through every history, implementation, mode and evidence check, and supply that same ID to `push_exact`. Add a scheduled regression that moves local HEAD between the final check and the push.
- Before merge: yes

### 2. A builder start recorded before finish can belong to no stage

- Severity: High
- File(s): `factory/hooks/stage.py:127–148,167–184`, `factory/records.py:914–945,1516–1534,1607–1612`, `factory/hooks/guard.py:540–557`
- Needs: (a)
- Finding: I checked that the guard accepted two starts with the exact same valid builder prompt while the build was active. I delivered one builder's normal lifecycle, ended the build, and delivered the start of the other builder before the gates, verification or approval. Its hook record had `starts: 1`, no stop and `stage_ids: []`. The tool counted zero running builders, recorded a merge, pushed it and validated it in a fresh clone. Separately, a builder recorded between stages reported the verifier's model without affecting model independence. This depends on Claude Code permitting overlapping starts or sufficiently delayed delivery of a previously authorized start, which I could not establish. The hook record existed well before the final reading.
- Recommendation: Reconcile every builder and verifier record of the active run, including records with no attributable stage. Treat an unmatched or unattributable lifecycle as unresolved and include its reported models in the conservative independence check. Test delayed first delivery with a new agent ID.
- Before merge: yes

### 3. A reserved branch name can hide a newer failed workflow

- Severity: High
- File(s): `factory/records.py:1978–2018,2066–2084,2108–2129,2246–2266`
- Needs: (c)
- Finding: `git check-ref-format --branch HEAD` rejected `HEAD`, but `branch_ref("HEAD")` returned true. I supplied a newer failed CI run naming the current pull request and branch, with `HEAD` as its associated base. It was discarded as an earlier retarget. The older successful run produced a green poll and carried an accepted, validated publication. An unreadable newer anchor with `HEAD` as its outer branch likewise disappeared. Separately, a jobs array containing the expected jobs plus `null`, with the count equal to the number of valid objects, produced a green poll because `dicts` removed the non-object before the count comparison. These depend on inconsistent API data. I have no evidence that GitHub normally supplies it.
- Recommendation: Test branch acceptance against Git's actual branch-name rules, including reserved names. Validate the original jobs array and every element before filtering or comparing counts. Add the failed-run and unreadable-anchor controls with `HEAD`.
- Before merge: yes

### 4. The selected anchor's commit can change between reads without invalidating the poll

- Severity: High
- File(s): `factory/records.py:2132–2161,2185–2191,2228–2243,2359–2384`
- Needs: (c)
- Finding: I supplied a successful anchor with the exact expected run name and branch. Its first listing gave one `head_sha`, and its second listing gave another. Its jobs consistently named the first SHA. The poll finished green, a merge was recorded, the closing record was pushed and a fresh clone validated. `run_state` omits `head_sha`, and the second jobs read is checked against the first listing's SHA. A missing or malformed anchor SHA also passed separately when its jobs omitted their SHA. This depends on malformed or inconsistent Actions responses. It does not require assuming that an anchor's outer SHA always equals the base SHA embedded in its title.
- Recommendation: Validate the selected anchor's own commit identity, include it in the state compared across reads, and check the second jobs listing against the second selected run. Establish the relationship between the outer commit and the event's base through an observed GitHub run before imposing any additional equality rule.
- Before merge: yes

### 5. An append can adopt foreign text as the tool's recorded output

- Severity: Medium
- File(s): `factory/records.py:412–448,1771–1802,2942–2964,3015–3042`
- Needs: (b)
- Finding: I paused `record-decision` after the real `append_decision` returned, appended a line to `decision.md`, then resumed it. The decision recorded a merge and stored the digest of the modified file. `finish` accepted it, the additional line reached origin, and a fresh clone validated. The tool's `.written` copy still represented its own output. There is a second opening between the prior digest comparison at line 432 and the separate read at lines 442–444. Same-user interference is fairly disclosed in general, but the claimed evidence ownership guarantee is stronger than this implementation.
- Recommendation: Read and verify the prior bytes through one opened descriptor, construct the complete output once, and return its digest from `append_record`. Record that digest directly in every caller. Refuse a discrepancy between the resulting file and those expected bytes.
- Before merge: yes

### 6. An older registered poll can regain standing after a newer fallback request

- Severity: Medium
- File(s): `factory/state.py:176–200`, `factory/records.py:1388–1400,2484–2568,2571–2586,2637–2669`
- Needs: (b)
- Finding: I paused request A immediately after its normal note was registered and before it took the record lock. Request B then failed to replace or overwrite the note, acquired the record lock, wrote its own fallback entry and exited refused. After restoring note access, I resumed A. It appended its own start and green result after B, and the unchanged note still named A. An approver could then record a merge on A, and the published record validated. A's API read happened after B, so this is an ordering defect rather than proof that its sampled GitHub state was older. The README's same-user boundary is fair, but B successfully left a durable invalidation that the implementation subsequently lost.
- Recommendation: Give normal registration and fallback invalidation a common persistent ordering. Before a poll starts or completes, check that no subsequent fallback generation has invalidated its registration. Add this exact interleaving to the two-process tests.
- Before merge: yes

### 7. A writable lock does not guarantee that fallback invalidation is recorded

- Severity: Medium
- File(s): `factory/records.py:2499–2520,2523–2549,2556–2568`, `factory/README.md:271–293`
- Needs: (b)
- Finding: Starting with a captured proposal, I made the work directory, poll note and run folder temporarily read-only while leaving both existing lock files writable. With `factory/STOP` present, `checks` exited with the stop refusal. The old note and latest green entry were unchanged. After restoring permissions and removing the stop file, `record-decision` recorded a merge and `finish` published an accepted record that validated in a fresh clone. The fallback silently suppresses the failed record replacement. The general local boundary is fair, but the README identifies only inability to take the lock as the remaining fallback gap.
- Recommendation: Distinguish successful record invalidation from successful lock acquisition. Preserve an independently detectable failure indication wherever storage permits it, and document accurately the case where neither the note nor the record can be changed. Test an existing writable lock in a read-only directory.
- Before merge: no

### 8. Restoring foreign evidence before publication still sends its earlier contents to origin

- Severity: Medium
- File(s): `factory/records.py:363–391,1198–1213,1832–1842,2814–2840,3263–3275`
- Needs: (b)
- Finding: After an ordinary publication I committed additional text to `verify.md` and then committed the original bytes again. Repeating publication succeeded. I read the additional text directly from the intermediate commit in the receiving bare repository. The subsequent merge, closing push and fresh-clone validation all succeeded. The history check permits every change to the three mutable filenames, while ownership is checked only at the selected tip. The README's local authenticity boundary fairly covers hand-made commits, but its assurance that foreign evidence never reaches origin understates the consequence of publishing their history.
- Recommendation: Check newly published intermediate evidence blobs against the tool's recorded outputs, or restrict publication to the known sequence of tool-created record commits. Include the receiving repository's reachable intermediate commits in the regression. At minimum, narrow the documentation explicitly if historical ownership remains outside the guarantee.
- Before merge: yes

### 9. Validation still accepts contradictory judged polls and impossible chronology

- Severity: Medium
- File(s): `factory/rules.py:628–740,823–827,1031–1107,1131–1139,1240–1283`
- Needs: (b)
- Finding: I changed a genuine accepted record separately for each case and recomputed the evidence digest where applicable. A compact superseded poll with `passed: true`, `finished: false`, zero results and no `pending` field validated. A fully retained earlier successful poll with a failed required result also validated. A contract dated in 1999, a merge dated at creation before its evidence, and a poll dated before publication each validated. Replacing the actual approve-stage rules digest with 64 zeroes also passed. `_judged_poll_problems` returns early for a missing list, and the later list check exempts compact entries. The other comparisons primarily enforce types and the run's outer time bounds. These are internal consistency defects, which the stated authenticity limitation does not cover.
- Recommendation: Require all summary lists for every judged poll, validate retained results against their summaries, constrain the contract and decision evidence to their attainable order, and verify the accepted stage's rules digest against the reconstructible determinations. Keep publication retries and same-second timestamps as valid controls.
- Before merge: yes

### 10. Local attributes can conceal a checkout conversion in the receiving repository

- Severity: Medium
- File(s): `factory/records.py:648–652,754–761,817–826`, `factory/README.md:228–235`
- Needs: (b)
- Finding: In a disposable repository I committed an attribute requiring CRLF checkout of `verify.md`, then used `.git/info/attributes` locally to disable that conversion. The tool accepted and pushed the record. A fresh clone using the committed attributes failed validation because `verify.md` differed from its recorded digest. Both local conversion checks use the local attribute environment. The repository's current ordinary LF attributes do not by themselves produce this failure. The README fairly identifies local Git control as a trust limitation, but its checkout claim is unconditional.
- Recommendation: Exercise checkout equivalence in an isolated Git environment using the proposed tree's committed attributes and a defined receiving configuration. Explicitly separate that guarantee from arbitrary machine-specific overrides. Add a regression with conflicting committed and local attributes.
- Before merge: no

### 11. An incomplete hook record can hide unmatched starts before the first reconciliation

- Severity: Medium
- File(s): `factory/records.py:949–982,1002–1024,1516–1534`
- Needs: (b)
- Finding: I delivered two builder starts and one stop, then removed only `started_at` from the hook record before `end build`. The remaining record still said `starts: 2`, `stops: 1` and contained its end time. `agent_records` accepted it, `_runs` immediately returned false, and the stage stored zero running agents and an empty `agents_open`. The resulting merge, closing push and fresh-clone validation succeeded. The existing regressions damage the record after its identifier is already preserved. Same-user modification of hook files is fairly disclosed, but the stronger incomplete-record claim remains inaccurate.
- Recommendation: Validate lifecycle counts and their corresponding timestamps together. A record showing more starts than stops must remain open regardless of the presence of `started_at`. Add damage-before-first-observation tests and require valid stop evidence before clearing an established identity.
- Before merge: no

### 12. The checked spec's metadata and digest can come from different reads

- Severity: Medium
- File(s): `factory/records.py:1437–1456,1615–1659`
- Needs: (b)
- Finding: I paused `check-spec` after it parsed a spec allowing `docs/`, replaced the file with a spec allowing `factory/`, and resumed it. The command reported success and stored the low-risk metadata of the first spec together with the digest of the second. After a record commit, `begin build` fixed the contract and issued the builder prompt for the second file. Separately, after a return, a changed intent hidden by `assume-unchanged` permitted the next `begin build`; an ordinary record commit later refused the difference. I did not establish an accepted publication from these cases. The general local boundary is fair, and the later checks limit the impact.
- Recommendation: Read the spec bytes once, parse and scan those bytes, and hash exactly those bytes. Check the fixed contract on every `begin build`, including later rounds and a retry after its initial creation.
- Before merge: yes

### 13. The reset can still report success on contradictory or unreadable event evidence

- Severity: Medium
- File(s): `factory/gates/run.py:445–477,499–519`, `factory/gates/approval.py:102–143,163–190,193–203`
- Needs: (c)
- Finding: I supplied a first listing containing the same positive event ID twice with different approval times, one after the head change. The reset reported that the approval was fresh without entering reconciliation. In separate removal experiments, a repeated string-valued ID identifying both a labeled and an unlabeled entry, and a newly listed addition with a whitespace-only label name, each allowed deletion and a successful reset. `_identity` treats a malformed ID as absent and `_named` accepts a name of blanks. These depend on inconsistent event responses. The experiments do not establish that GitHub normally returns them or that an old label alone can authorize a new head.
- Recommendation: Validate each listing before using it to establish freshness. Distinguish a missing ID from a supplied malformed ID, and reject whitespace-only label names. Add independently changing first, second and final listing controls for those cases.
- Before merge: no

### 14. The external intermediary exception also applies to targets outside the tree

- Severity: Low
- File(s): `factory/hooks/guard.py:210–307,379–397`, `factory/README.md:131–137,421–426`
- Needs: (b)
- Finding: I reproduced the documented reverse alias case and moved the ordinary target outside the repository. One tree link reached the external `.env` intermediary, and another reached the same ordinary external target directly. The first Read was denied and the second allowed. No hard link, cycle or parent-directory component was involved. A same-user prepared layout is required, which the README fairly acknowledges. Its description of the third exception unnecessarily restricts the target to a file inside the tree.
- Recommendation: Describe the exception in terms of a lost external intermediary, wherever its target resides. Preserve intermediary names and identities during reverse traversal in a later guard change.
- Before merge: no

### 15. The catalog fixture still has a numeric conversion limit absent from the gate

- Severity: Low
- File(s): `factory/gates/price.py:57–60,285–294`, `factory/tests/test_price.py:654–687`
- Needs: (b)
- Finding: I set Kestrel's version to `v` followed by 4,301 digits and appended the corresponding history entry. The pricing snapshot succeeded and `history_problems` returned no problems. `give_kestrel_a_new_version` raised Python's integer-conversion `ValueError`. The version grammar has no corresponding numeric length bound. This requires an unusual catalog value supplied through repository changes. It is a fixture limitation with no demonstrated price-gate bypass, and the machine-local trust boundary is immaterial to its impact.
- Recommendation: Increment a numeric suffix as decimal text, or use a bounded alternative suffix when the existing number is too long for integer conversion. Add a regression at the conversion boundary.
- Before merge: no

### 16. Review 11's parent-run account overstates the literal hook regression results

- Severity: Low
- File(s): `docs/reviews/11-agent-factory-remediation-review.md:328–339,352–356`, `factory/tests/test_records.py:5426–5473`
- Needs: (d)
- Finding: Using the tests introduced by `27d25a8` with the implementation of `e2958af`, the stated selector produced seven failures. Three reached the expected behavioural assertions. The remaining four, including the supposed passing control, raised `KeyError: 'agents_open'`. Removing only the new-field assertions produced the three expected running-count failures and a passing control. The underlying behaviour is independently demonstrated, but the literal and adapted comparisons are different. The `f620355` account also describes three receiving-content cases in addition to the two command cases and escalation, although its nine tests comprise four mode cases, two receiving-content cases, two command cases and one escalation.
- Recommendation: Record the literal and adapted hook comparisons separately, identify the adaptation, and correct the `f620355` breakdown. Retain the Review 10 corrections, which I verified.
- Before merge: no

## Part 3: finding 11 and the stated boundary

Leaving Review 11's finding 11 for a later pull request is reasonable. The three prepared layouts are real and require local preparation, and the cost of denying every multiply named file remains relevant to the installed environment. The README should broaden the third layout as described in finding 14. The shared hook-record lock now provides the promised synchronization between cooperating readers and writers, and the stated limit of events delivered after the final reading is fair. It does not explain an event already recorded before that reading whose empty stage membership causes the tool to ignore it. That distinction makes finding 2 important before merge. The general distinction between record consistency and authenticity is sound, provided the more specific guarantees are narrowed wherever they depend on uncontested local files, Git metadata or storage availability.

## Claims

| Claim | Verdict | Evidence |
|---|---|---|
| A | Does not hold | The new mode and conflict checks work, but local attribute overrides can conceal a receiving-checkout conversion. `factory/records.py:648–652,743–761,817–874`. |
| B | Does not hold | The closing push can resolve a different local HEAD after checking the history, even with a correct remote lease and no tag following the push. `factory/records.py:1153–1175,3205–3210`. |
| C | Does not hold | `check-spec` hashes a second read, subsequent builds skip the initial comparison, and nonaccepted closing commits have an explicit history exception. `factory/records.py:695–699,795–799,1437–1456,1633–1659`. |
| D | Does not hold | The many-poll regression passed, but I obtained an accepted publication that failed validation in a fresh clone because of checkout conversion. `factory/records.py:3124–3135,3176–3180`, `factory/tests/test_records.py:4042–4063`. |
| E | Does not hold | A newer fallback request can lose standing to an earlier registration, and record replacement can fail despite successful lock acquisition. `factory/records.py:2484–2568,2571–2586,2871–2886`. |
| F | Does not hold | Reserved branch names, malformed job listings and a changing anchor SHA can yield completed green polls, although the status-page count regressions now pass. `factory/records.py:2069–2084,2185–2191,2246–2266,2359–2384`. |
| G | Does not hold | Reverse traversal loses the external `.env` intermediary when an alternative tree alias reaches its ordinary external target directly. `factory/hooks/guard.py:210–307,379–397`. |
| H | Does not hold | The shared lock prevents the original lost update, but unattributed hook records and incomplete start data can still leave an accepted run with an unmatched builder. `factory/records.py:914–945,968–1024`. |
| I | Does not hold | A post-append edit can be adopted as the new evidence digest, and restored foreign evidence can remain in pushed history. `factory/records.py:412–448,2814–2840,2942–2964`. |
| J | Does not hold | A freshness shortcut avoids reconciliation and malformed event identities or blank label names can survive a removal check. `factory/gates/run.py:454–477,499–519`, `factory/gates/approval.py:102–143`. |
| K | Does not hold | Superseded polls and impossible within-run orderings still validate, despite the improved date parser, malformed-name handling and shallow-history checks. `factory/rules.py:698–740,1031–1107,1131–1139`. |
| L | Does not hold | The explicit expected versions are useful, but a gate-accepted numeric suffix can exceed Python's integer conversion limit. `factory/tests/test_price.py:675–695,928–960`. |
| M | Does not hold | The amended existing tests preserve their substantive purposes and the Review 10 corrections are supported, but Review 11 misclassifies four literal parent failures and several README guarantees remain too broad. `docs/reviews/11-agent-factory-remediation-review.md:328–356`. |

## Remaining risks after merge

- **Bootstrap approval remains a human control.** I reproduced the local result against `586c5a4` with scope skipped, 61 high-risk paths requiring approval and identical prices in 36,980 cases. Adding the label authorizes the bootstrap gate to count the owner's approval. It cannot establish that the submitted workflow, policy or gate implementation is trustworthy. The owner must review the exact final head and wait for its new checks.
- **The first live anchor remains unverified.** Its workflow selection, default checkout, token permissions, label-event ordering and Actions API representation should be checked on the first subsequent pull request. The workflow-identity and reset findings above depend on simulated responses. I found no live evidence that GitHub produces those contradictions.
- **The test timeout is a real operational merge risk.** The reported GitHub duration of 24 minutes 30 seconds leaves 5 minutes 30 seconds under the 30-minute limit. A roughly 22% slowdown would consume that margin. The comment at `.github/workflows/factory-gates.yml:46–50` still describes a much faster suite. Increase the timeout or split the tests into independently required batches before relying on predictable completion. A timeout must remain a failed check.
- **The slowest local tests were concentrated in end-to-end runs and catalog work.** With `--durations=20`, the longest observed calls were `test_r09_4_many_polls_of_many_statuses_keep_the_record_within_its_bound` (18.02 s), the `abort` case of `test_r11_9_a_close_run_again_after_a_failed_push_ends_after_its_last_entry` (15.91 s), the two `test_r11_15` catalog cases (15.58 s and 13.93 s), and `test_f09_on_the_real_catalog_a_version_cannot_come_back_with_other_contents` (13.62 s). These were concurrent local batches, so their timings cannot establish a serial GitHub runtime.
- **Local evidence still depends on the machine and event delivery.** Even after the recommended changes, undelivered hooks, changes made and undone within a stage, and deliberate same-user interference remain outside what the record can prove. The final pushed head needs its own review and green checks. The shared GitHub identity and absence of branch protection make the owner's final check especially important.

**Recommendation: Request changes to `c7e6614`. Approve merging once the findings marked “Before merge: yes” are fixed, their regressions pass, and the complete suite passes again on the final head.**

## Triage

Every finding was checked against the code before it was classified, and each fix
starts from the sequence the review describes, as a test; none was rejected. This was the
closing round of the pull request: its aim is that `factory/README.md` claims what the
code does. The owner decided the classification on 18 December 2026, from the
author's proposal: **fix** (a change inside existing functions, with a regression test
that fails without it), **narrow** (the code stays; the README sentence that promised
more says what the code does, and the case is listed under Limits) or **defer** (listed
as known, for a later pull request). The owner moved findings 6 and 8 from narrow to
fix and allowed one small new mechanism for each; no other was added. Result: 13 fixed
(in two of them, 9 and 11, a part narrowed), 3 narrowed, 0 deferred, 0 rejected.

The fixes were written by the same coding agent that wrote the code under review, on
18 December 2026, and nobody else has reviewed them. Nothing of the factory has run for
real: no factory run, no live Claude Code session and no live GitHub workflow of the
factory. The tests use canned GitHub answers, synthetic hook events, disposable
repositories and local bare remotes.

| # | Finding | Severity | Needs | Status | Reason |
|---|---|---|---|---|---|
| 1 | The closing push can send a different commit from the one it checked | High | (b) | fixed (`cef7170`) | `close` resolves the commit once and passes its id to every check of the closing push and to the push itself; `publish` already resolved HEAD once, and its checks now all read that id too. Two tests add a commit between the last check and the push, as the review did, for `finish` and for `publish`. |
| 2 | A builder start recorded before finish can belong to no stage | High | (a) | fixed (`3027e93`) | A builder or verifier hook record that names no stage the record knows (an agent started between stages) counts for every build or verify stage of the run: in the count of running agents when a stage ends and when the run is opened again, and with the models it reported. The test is the review's sequence, with a builder that never stops and one that stops reporting the verifier's model. Whether Claude Code can deliver such a start was not observed. |
| 3 | A reserved branch name can hide a newer failed workflow | High | (c) | fixed (`7084c09`) | `branch_ref` refuses `HEAD` and `@` as well as an empty name; a job listing must hold only job objects before its entries are counted. Three tests: a newer failed run whose base is `HEAD`, a newer unreadable anchor run listed for `HEAD`, and `null` beside the jobs. Against canned answers only. |
| 4 | The selected anchor's commit can change between reads without invalidating the poll | High | (c) | fixed (`968f626`) | The commit a selected run gives is part of what must read the same twice, and a run that gives no commit id leaves its workflow unresolved; each read's jobs are held to that read's run. Two tests and a control. The relation between an anchor run's commit and the base it names was not added: no observed run shows it. |
| 5 | An append can adopt foreign text as the tool's recorded output | Medium | (b) | fixed (`144275d`) | `append_record` reads the file once through a descriptor that follows no link, compares those bytes, writes the whole text and returns its digest, which every caller records. A line added after the write is foreign text to every later check: the test pauses after the append, as the review did, for `verify.md` and `decision.md`, and the line is neither committed nor published. |
| 6 | An older registered poll can regain standing after a newer fallback request | Medium | (b) | fixed (`7c4a52f`) | The small mechanism the owner allowed: the note of a poll keeps how many fallback entries (requests that could only mark the record) the run's record held when it was written, and `begin approve` and `record-decision` refuse while the record holds another number. The count is read without the lock, read-only, and never written by the reader. The test is the review's interleaving: request A paused after its note, request B marks the record and is refused, A finishes green; the approver no longer starts on A. |
| 7 | A writable lock does not guarantee that fallback invalidation is recorded | Medium | (b) | narrowed | Marked "no" before merge. A `checks` that takes the record lock but cannot replace the record, and cannot write its note, leaves no trace: a durable sign needs storage this case lacks by definition. The README now names it as the second gap beside the lock that cannot be taken, and Limits lists it. |
| 8 | Restoring foreign evidence before publication still sends its earlier contents to origin | Medium | (b) | fixed (`98711ac`) | The second mechanism the owner allowed, limited to the evidence files: before a publication and before the closing push, every commit between the run's base and the commit to be pushed that holds `verify.md` or `decision.md` must hold it as an ordinary file whose digest an entry of the record gives (a commit that removes the file is allowed). Two tests commit a line and the tool's text after it, for `publish` and for the closing push, and check that the receiving repository lacks the commit; a control runs two rounds of the tool's own versions to an accepted close. `run.json` is not checked this way, which Limits says. |
| 9 | Validation still accepts contradictory judged polls and impossible chronology | Medium | (b) | fixed (`c8833a5`), and narrowed | `validate` requires the four lists of every judged poll, kept whole or as a digest; refuses an earlier poll that passed while a kept result did not succeed (the newest poll is judged result by result by `merge_blockers`); dates the contract within the run; and requires the accepted round's evidence in the order the tool writes it (contract, gates, verdict, last publication, the merge's poll, merge; the same second is in order). One end-to-end test of six cases on a genuine accepted record, four unit cases, and controls for two rounds, a repeated publication and one second. Narrowed, as the owner accepted: `rules_shown_sha256` is checked only as a digest, since what the approver was shown cannot be rebuilt from the record. |
| 10 | Local attributes can conceal a checkout conversion in the receiving repository | Medium | (b) | narrowed | Marked "no" before merge. Checking a checkout with Git's settings isolated is a new mechanism. The README now says the record commit's checkout check, and `finish`'s, are this machine's, and Limits lists the override. |
| 11 | An incomplete hook record can hide unmatched starts before the first reconciliation | Medium | (b) | fixed (`c3375bd`), and narrowed | `_runs` reads the counts first: more starts than stops, or a count that is not a whole number, leaves the agent running whatever the times say; then a start time with no end after it, or beside missing counts. As the owner required, no record with evidence of an unmatched start lets a merge stand: the review's sequence (two starts, one stop, the start time removed before `end build`) is a test that ends with no merge, beside seven unit cases. Narrowed: a record with no sign of a start (no start time and no start counted) is not counted running; an agent an earlier count found running stays open. |
| 12 | The checked spec's metadata and digest can come from different reads | Medium | (b) | fixed (`a41e552`) | `check-spec` reads the spec once, through a descriptor that follows no link, and parses, scans and hashes those bytes; every `begin build` after the first checks the fixed contract in HEAD, the index and the working tree. Two tests: the spec replaced while it was parsed (the review's pause), and a changed intent hidden by `assume-unchanged` after a return. |
| 13 | The reset can still report success on contradictory or unreadable event evidence | Medium | (c) | fixed (`1a8064c`) | A listing that cannot be read as one answer (an event that cannot be read, or one id given to two entries) is never taken as showing the label fresh, at the first look or before the removal; an id that is there but is not a whole number above zero makes an event unreadable, and a label name of blanks is no name. Three tests with three listings each. Against canned answers only. One case stays as it was and is stated: a first listing that cannot be read, then a clean look before the removal that shows a later approval, keeps the label and passes. |
| 14 | The external intermediary exception also applies to targets outside the tree | Low | (b) | narrowed | Marked "no" before merge. The guard section and Limits now describe the third layout as a lost link named `.env` outside the tree, wherever its target is. Keeping the intermediaries' names in the reverse search is left for a later pull request. |
| 15 | The catalog fixture still has a numeric conversion limit absent from the gate | Low | (b) | fixed (`eca3ce0`, tests only) | The fixture adds one to the number at the end of a version as decimal text. A test starts from `v` and 4,301 nines, and states the versions it expects. |
| 16 | Review 11's parent-run account overstates the literal hook regression results | Low | (d) | fixed (this commit) | The record of review 11 gets a section "Corrections after review 12": the literal and the adapted comparison of `27d25a8`, each run again, and the breakdown of `f620355`'s nine tests. |

### The README's guarantees

The review judged all thirteen claims of its brief (A to M) as not holding. Each is now
either made true by a fix or rewritten to say what the code does. Following the
review's Part 3, the list of what a recorded merge rests on now opens with the
boundary every one of its sentences shares: each check reads local files and Git
metadata at one moment, and holds when no other process of the same user changes them
before the step that relies on it, unless the sentence says otherwise.

| Claim | What changed |
|---|---|
| A | Rewritten: the checkout check is this machine's Git, with its settings and attributes (finding 10, Limits). The mode and conflict checks hold as stated. |
| B | Made true for the commit pushed (finding 1) and for the evidence files of every commit sent (finding 8); `run.json`'s intermediate versions are stated in Limits. |
| C | Made true for the spec's single read and for every `begin build` (finding 12); the exception for the final record of a run that is not accepted was already stated. |
| D | Rewritten: "would not validate in this clone", with the exception of a local override (finding 10). |
| E | Made true for a newer fallback request (finding 6); the second gap (a lock taken, a record that cannot be written) is stated (finding 7). |
| F | Made true for `HEAD`, a listing with non-jobs and the selected run's commit (findings 3 and 4); the tests' canned answers are stated in Limits. |
| G | Rewritten for the third layout, wherever its target is (finding 14). |
| H | Made true for a record that names no stage and for counts of an unmatched start (findings 2 and 11); the record with no sign of a start, and a start delivered after the last reading, are stated. |
| I | Made true for the digest recorded after an append (finding 5) and for the history a push sends (finding 8); what the approver was shown is checked only as a digest by `validate` (finding 9). |
| J | Made true for an unreadable first listing, ids that are not numbers and names of blanks (finding 13); the case of a clean second listing is stated. |
| K | Made true for the four lists, an earlier poll's results, the contract's date and the accepted round's order (finding 9); the rules digest is stated. |
| L | Made true (finding 15). |
| M | Review 11's record corrected (finding 16); this round changed no existing test. |

### How each fix was checked

Each commit's new tests were run against the code of the commit immediately before it
(the "parent"), keeping the new tests, and each failure is classified as
**behavioural** (the defect happens on the parent), **diagnostic** (the parent refused
too, with other wording) or **setup** (the test cannot run on the parent). The
assertion that failed is named. All selectors are over
`factory/tests/test_records.py` unless another module is named. Where a test asserts
an intermediate value before the outcome, or could not run on the parent as written,
the literal comparison (the tests as committed) and an adapted one are given apart.

- `cef7170` (finding 1), against `c7e6614`, `-k r12_1`: 2 behavioural. The closing
  push sent the commit added after its check (`docs/unverified.md` was on origin);
  `publish` pushed the added commit and then failed on the pull request's head.
- `3027e93` (finding 2), against `cef7170`, `-k r12_2`. Literal: 2 behavioural, at
  the intermediate assertions (`agents_running` 0 where 1 was expected; `model-b` not
  among the build's reported models). Adapted (those two assertions removed): 2
  behavioural, both at the end: "decision recorded: merge".
- `7084c09` (finding 3), against `3027e93`, `-k r12_3`: 3 behavioural, each poll
  finished green (`(True, True) == (False, False)`).
- `968f626` (finding 4), against `7084c09`, `-k r12_4`: 2 behavioural (the poll
  finished green), the control passes.
- `144275d` (finding 5), against `968f626`, `-k r12_5`: 2 behavioural. For
  `verify.md` the record commit holding the added line exited 0; for `decision.md`
  the added line reached origin.
- `7c4a52f` (finding 6), against `144275d`, `-k r12_6`: 1 behavioural, `begin
  approve` started the approver on request A's green poll (exit 0, not 1).
- `98711ac` (finding 8), against `7c4a52f`, `-k r12_8`: 2 behavioural, the control
  passes. `publish` exited 0 and pushed both commits; `finish` pushed the final
  record over them.
- `c8833a5` (finding 9), against `98711ac`: `-k r12_9`, one test of six cases that
  collects every case it misses: 6 behavioural (`validate` exited 0, "1 run record(s)
  are well-formed"); `factory/tests/test_rules.py -k r12_9`: 4 behavioural
  (`validate_run` returned no problem), the control passes.
- `c3375bd` (finding 11), against `c8833a5`, `-k r12_11`: 4 behavioural, 4 pass. Three
  unit cases fail at `assert 0 == 1` (no agent counted running: more starts than stops
  without a start time, no stop count, a count that is not a number) and the review's
  sequence at `assert 0 == 1` on the build's running agents. The parent already
  counted "a start after the last stop" running; the other three cases are controls.
- `a41e552` (finding 12), against `c3375bd`, `-k r12_12`: 2 behavioural, both at
  `assert 0 == 1` on `begin build`, which printed the builder's prompt.
- `1a8064c` (finding 13), against `a41e552`, `factory/tests/test_run.py -k r12_13`: 3
  behavioural. The doubled id: `(0, []) == (1, [label])` (the label kept, the job
  passed); the id given as text and the name of blanks: `(0, [label]) == (1,
  [label])` (the label removed, the job passed).
- `eca3ce0` (finding 15, tests only), `factory/tests/test_price.py -k r12_15`. Literal:
  the test passes on `1a8064c`, since the fixture is part of the test module. Adapted
  (the new test with the fixture of `1a8064c`): 1 behavioural, `ValueError: Exceeds the
  limit (4300 digits) for integer string conversion`.

Changes to existing tests: none. The only line of an existing test file this round
changed is the catalog fixture's own helper (`next_free_version`), which is the fix for
finding 15. One fix was shaped by an existing test, and says so here: the count that
finding 6 adds is read with `parse_record` from the record's bytes, not with
`load_record`, because `test_r11_7_the_poll_fallback_never_writes_a_record_without_the_lock`
pauses `load_record` to prove that only the fallback, under the lock, reads the record;
the first version of the fix read it there and failed that test. The test was not
changed.

Beyond the findings, the owner's decision on the test job (18 December 2026): the
factory tests' limit is raised from 30 to 60 minutes, the comment above it says what
was measured, and the record tool's `checks` waits 75 minutes by default instead of 45,
longer than the slowest required job may run; the skill says so (`262b9f5`). The price
gate was not replaced in the tests, no parallel runner was added and the job was not
split.

The test time, measured before the triage was written. At `c7e6614` the factory
tests ran 1,288 tests in 1,470 seconds on GitHub's runner (24 minutes 30 seconds), about
21 minutes of it `factory/tests/test_records.py`, and passed in this container in 1,838
seconds, serial. At `5884a3f` the job ran 755 tests in 212 seconds. The end-to-end
tests of the record tool grew from 61 to 336, and each became about one and a half
times slower, because each command now runs more Git (in one test the Git calls grew
from 142 to 686); the price gate, which a record test runs through `gates`, takes about
1.6 seconds of each. The owner chose the higher limit for this pull request; replacing
the price gate in the record tests, a parallel runner or a second job are left for a
later one.
