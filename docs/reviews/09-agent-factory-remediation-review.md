# Review 09: Codex review of the remediation of review 08

- Date: 2026-12-17
- Reviewer: OpenAI Codex, as a cloud task in its web interface, in a new session, run
  once. The model and its settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `af9b2d9`: the fourteen local commits
  that answered the eighteen findings of [review 08](08-agent-factory-remediation-review.md)
  (`46b2856` to `af9b2d9`), on top of `4afb5c3`, against `main` at `586c5a4`
- Brief: [`09-agent-factory-remediation-review-prompt.md`](09-agent-factory-remediation-review-prompt.md)

The brief calls this the eighth review of the factory: it is the eighth independent
review of it, numbered 09 here because 05 is the remediation report.

The fourteen commits were not on GitHub when the review ran. The reviewer checked that
the attached archive's embedded commit id was `af9b2d9`, cloned the attached Git
bundle, checked that the 327 archived files matched the bundle's tree, ran the
factory's tests (1,116 passed) and reviewed that clone offline, running code in
disposable copies with a stand-in GitHub API and synthetic hook events. Part 1 of its
output judges each finding of review 08 again, Part 2 lists what it found, and each
finding says what access it needs ((a) a factory agent through its tools, (b)
same-user local access, (c) GitHub API behaviour, (d) the owner's procedure) and
whether it must be fixed before the pull request is merged.

The raw output is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `/tmp/review` on `factory/phase-1-loop` at `af9b2d9d1d6763a393b33dc4f5601a4dfbaed6ce`, using step 3 after verifying the archive's embedded commit ID and the self-contained Git bundle. All 327 archived files matched the corresponding bundle tree, and I examined all fourteen commits since `4afb5c3`. The full factory suite passed **1,116 tests in 1,791 seconds**, Ruff, formatting and mypy passed, and the local price gate found no differences across 36,980 cases. The local risk gate correctly refused the 61 high-risk paths without approval. **I request changes**, principally because ordinary factory operations can still publish incomplete or invalid accepted records, a late hook can escape the independence check, and closure can publish a branch whose original publication failed.

## Part 1: review 08's findings

I used disposable repositories, local bare remotes, synthetic Claude Code hook events and a stand-in GitHub API. I also ran selected regressions against their parent commits. The reviewed tree remained clean.

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | partly fixed | The replacement-graft and grafts-file publication cases both refuse the transient commit. I also confirmed refusal of publication with a shallow boundary. `factory/gates/sources.py:49-70`, `factory/records.py:311-338`, `factory/tests/test_records.py:3274-3295`. | Shallow validation still exits successfully without checking history. The local gate's history source also reads truncated history. |
| 2 | partly fixed | An unremovable note is overwritten. With both note operations refused and STOP present, the fallback entry invalidates the proposal. Successful polling clears a leftover partial. `factory/state.py:145-200`, `factory/tests/test_records.py:3456-3506`. | Both note operations refused together with a missing policy preserve an earlier usable poll. An unreadable marker can have the same effect. |
| 3 | partly fixed | The reported model arriving before the next command is reconciled. A conflicting stop arriving after the decision but before `finish` causes escalation. `factory/records.py:690-725,2383-2386`, `factory/tests/test_records.py:3509-3558`. | A stop delivered during `finish`, while the active marker still exists, escapes reconciliation. |
| 4 | fixed | The three original hard-link and symbolic-link output cases refuse the write. The writer replaces ordinary files atomically and the commands recheck the input digests. `factory/records.py:358-377,1402-1463,2204-2275`, `factory/tests/test_records.py:3561-3610`. | None found for the reported link-through-write defect. |
| 5 | partly fixed | The supplied malformed associations, changed PR number and changed attempt jobs now block approval. `factory/records.py:1638-1665,1783-1807,1893-1923`, `factory/tests/test_records.py:3646-3741`. | A contradictory head ref on the matching PR, or missing outer run identity fields, can conceal a newer failed run. |
| 6 | partly fixed | Changing `decision.md` before `finish` withdraws acceptance, and the supplied Git conversion case is refused. `factory/records.py:592-641,2416-2424`, `factory/tests/test_records.py:3298-3338`. | Ignored record files disappear from the published tree. An oversized record can be published as accepted and immediately fail validation. |
| 7 | partly fixed | Both original external-link cases are denied. I confirmed the documented external hard-link exception using a dummy file. `factory/hooks/guard.py:210-253,322-355`, `factory/tests/test_guard.py:1010-1075`. | Two aliases of one external directory can conceal the protected alias. A link followed by `..` can also conceal an intermediate external `.env` name. |
| 8 | partly fixed | An early ordinary work commit and changed intent now prevent contract fixation. Closing over a changed-and-restored contract creates the documented local-only record. `factory/records.py:447-486,1117-1131,2527-2528`, `factory/tests/test_records.py:3339-3380`. | Git's assume-unchanged flag permits an ordinary record commit to include a changed spec. Verification and decision files can also precede contract fixation. |
| 9 | partly fixed | An unexpectedly advanced remote branch prevents closure publication. With `push.followTags=true`, the receiving repository contains only the intended branches. `factory/records.py:847-862,2509-2539`, `factory/tests/test_records.py:3382-3405`. | An absent branch is allowed. `abort` can make the first successful publication after a rejected `publish`. |
| 10 | partly fixed | The reported base-order, verdict, return, poll, scope and required-job contradictions are rejected. `factory/records.py:2611-2629`, `factory/tests/test_records.py:3208-3237`, `factory/tests/test_rules.py:1420-1513`. | Contradictory late-model evidence, multiple opposing verdicts on distinct stages of one round and other malformed accepted evidence still validate. |
| 11 | partly fixed | The original same-SHA retarget fails, the full title is matched, and a matching title with missing or conflicting `head_branch` leaves the poll unresolved. `factory/records.py:1668-1699`, `factory/gates/sources.py:374-385`, `factory/tests/test_run.py:1119-1148`. | A newer failed anchor with an empty or generic display title is still discarded in favour of an older green anchor. |
| 12 | partly fixed | Missing conclusions, incomplete statuses, unknown states and a failed job in an unfinished required run now remain pending in the supplied cases. The 101-status case succeeds. `factory/rules.py:438-522`, `factory/tests/test_records.py:3744-3820`. | Contradictory combined states, changing states between pages and duplicate status entries are incompletely checked. |
| 13 | partly fixed | The original missing-name and substituted-event cases fail after removal. A proper new approval removed with the stale one also produces failure. `factory/gates/approval.py:102-165`, `factory/tests/test_run.py:1006-1116`. | Reusing an earlier ID with changed event contents, or losing the event-type field, can still produce success. |
| 14 | partly fixed | The four original exceptions, invalid UTF-8 JSON and the size and depth cases now produce controlled failures under the normal UTF-8 environment. `factory/records.py:2743-2815`, `factory/tests/test_records.py:3824-3898`. | A printable character that stdout cannot encode still produces a traceback. |
| 15 | partly fixed | The rendered input now contains all eight values asserted by the new test. I inspected the actual generated file. `factory/records.py:2127-2173`, `factory/tests/test_records.py:3611-3629`. | The current base used by the anchor poll is absent, and some displayed identities can change without invalidating the proposal. |
| 16 | partly fixed | The four new non-ASCII cases are refused. The effective URL check is an explicit printable-ASCII allowlist. `factory/records.py:103-109,770-804`, `factory/tests/test_records.py:2395-2415`. | An unsafe configured push URL rewritten to a permitted effective URL is never checked in its configured form. |
| 17 | partly fixed | The additional Evergreen version followed by the Kestrel change succeeds. The previous position-dependent history patch is gone. `factory/tests/test_price.py:634-702,794-812`. | Applying the same test after a legitimate Kestrel upgrade fails because the helper assumes Kestrel's original version and rate. |
| 18 | partly fixed | Most parent-run counts and the corrections to review 07 are supported. The stronger malformed-value test eliminates the earlier 41 generic-only and six digest-only results. `factory/tests/test_rules.py:1299-1355`, `docs/reviews/08-agent-factory-remediation-review.md:270-343`. | Two malformed-record parent cases fail during setup without an additional adaptation. The replacement census and several documented guarantees remain inaccurate. |

## Part 2: findings

### 1. A permitted ignore rule removes evidence from an accepted publication

- Severity: High
- File(s): `factory/records.py:585-641,2416-2424,2447-2492,2696-2740`, `factory/tests/test_config.py:382-386`
- Needs: (a)
- Finding: I started a run whose checked spec allowed `.gitignore`. The guard permitted the builder's Write, staging and commit. Adding an ignore rule for `decision.md` passed scope, risk and price. With a captured passing verdict and green simulated checks, `finish` published an accepted record and local `validate` passed. The bare remote lacked `decision.md`, and validation in a fresh full clone failed. Repeating the experiment with `verify.md` produced the same result. `git add -- <folder>` respects ignore rules, and the byte comparison examines only the files Git actually staged. The committed-record CI test reads `run.json` alone.
- Recommendation: Construct the exact expected set of record paths for the current stage and outcome. Require every expected file to be present as a regular staged blob with the checked contents, regardless of ignore rules. Verify the committed tree before publication. Add both ignore cases and run the complete folder validator against a fresh checkout of the receiving branch.
- Before merge: yes

### 2. A builder stop during closure escapes the final model check

- Severity: High
- File(s): `factory/hooks/stage.py:122-187`, `factory/records.py:690-725,2380-2386,2400-2449,2490-2494`
- Needs: (a)
- Finding: I stopped a builder reporting model A, resumed its ID, ended the build and used a verifier reporting `shared`. After the merge decision, I started `finish` and delivered the resumed builder's stop reporting `shared` after the closing record acquired its end time. Both before and after the stop, `finish` was still running and the active marker existed. The hook file held A and `shared`. The accepted, pushed and validated record held only A and reported independence as `different`. The control delivering the same stop before `finish` escalated correctly. This depends on live Claude Code permitting delayed stop delivery, an explicit assumption in the prompt. No hook or record file was edited by hand.
- Recommendation: Account for outstanding builder starts and resumes explicitly. Prevent acceptance while a builder has unresolved completion evidence. Coordinate final hook ingestion and closure through a shared synchronization mechanism, with a defined point after which the run cannot acquire further stage evidence. Add a regression delivering the stop while closure is in progress.
- Before merge: yes

### 3. Closure can publish a branch whose original publication failed

- Severity: High
- File(s): `factory/records.py:1488-1496,2480-2493,2509-2539`, `factory/README.md:200-206`
- Needs: (a)
- Finding: I made a disposable receiving repository reject the first push. `publish` failed, the remote branch did not exist, and the local record already contained `published.head`. When the temporary rejection ended, `abort` successfully pushed the verified work and closing record for the first time. No successful publication or PR had preceded it. Separately, deleting an existing published branch before `abort` or `finish` caused both commands to recreate it. The first sequence needs an ordinary push failure followed by recovery. The second also requires someone or something to remove the branch. `closing_push_problem` expressly accepts `None` as the remote head, contrary to the README and triage.
- Recommendation: Distinguish a pending publication from a confirmed one. At closure, require the remote branch to exist at the recorded publication, including after an interrupted first push. Keep the record local when the branch is absent. Make the push conditional on that expected remote state so a deletion or movement between checking and pushing cannot silently change the decision.
- Before merge: yes

### 4. The record tool can generate an accepted record larger than its own validation limit

- Severity: High
- File(s): `factory/records.py:85-86,223-235,2091-2118,2416-2424,2447-2461,2778-2805`
- Needs: (a)
- Finding: I supplied ten complete pages of 100 successful commit statuses with distinct context names and ran six additional polls. Each reported all green. The record grew to 2,122,138 bytes before approval. The merge was recorded, `finish` published the accepted record and the resulting 2,124,544-byte `run.json` immediately failed `validate` in the same clone. The record tool retains earlier polls and imposes no corresponding write limit. `finish` passes an in-memory object to `folder_problems`, bypassing the size and depth checks in `load_record`. The volume is synthetic, but no malformed response or hand-written record is needed.
- Recommendation: Apply the same serialization, size and depth checks to the exact record about to be saved and committed. Bound retained poll history or store compact summaries of superseded polls while preserving the latest decision evidence. Provide a controlled escalation or recovery path before the size limit is exhausted.
- Before merge: yes

### 5. Contradictory workflow associations can still conceal a newer failure

- Severity: High
- File(s): `factory/records.py:1617-1665,1702-1729,1893-1918`, `factory/tests/test_records.py:3646-3690`
- Needs: (c)
- Finding: I supplied a newer failed CI run with the correct workflow, event, head SHA and outer `head_branch`. It named PR 7 with `head.ref: other` and `base.ref: main`. The older run was green. The tool discarded the contradictory newer run, recorded all green and subsequently accepted, pushed and validated the change. A whitespace-only base ref, absent outer branch, absent head SHA, missing path or missing event also allowed the older success to stand in my simulations. `_pull_request_run` treats every unequal ref pair as an unrelated run, although its documentation permits exclusion of a matching PR specifically for another base. The outer filters discard unreadable fields before association checking. GitHub's production behaviour remains unverified.
- Recommendation: Distinguish a positively identified unrelated run from one whose association cannot be established. For a matching PR number and head, require a consistent head ref and usable base ref. Permit exclusion for a demonstrably different base. Treat missing candidate identity fields as unresolved when the listing cannot otherwise establish irrelevance.
- Before merge: yes

### 6. Contradictory commit statuses can carry a merge or spend a return

- Severity: High
- File(s): `factory/records.py:1941-1970`, `factory/rules.py:494-531`, `factory/tests/test_records.py:3744-3820`
- Needs: (c)
- Finding: I returned 100 successful statuses with combined state `success` and count 101, followed by one successful status with combined state `failure` and the same count. The poll was green and carried an accepted, validated run. Repeating a status across pages also produced green. A response reporting `failure` with zero listed statuses and count zero was green. In the opposite direction, combined `success` with an individually failed status was recorded as a finished failure and consumed a return. An unrelated failed required job also suppressed detection of a combined-state disagreement. These cases depend on inconsistent or changing API evidence. Paging across a changing status set is an operational possibility worth testing.
- Recommendation: Check the combined state and total on every page, reject duplicate or unidentified contexts and validate the status subset independently of workflow failures. Reconcile the combined state in both directions, including the documented empty-status case. Mark discrepancies unfinished and assert that neither approval nor a return is possible.
- Before merge: yes

### 7. The poll fallback still depends on the policy it promises to precede

- Severity: Medium
- File(s): `factory/records.py:1973-2026`, `factory/state.py:99-107,145-183`, `factory/tests/test_records.py:3456-3489`, `factory/README.md:210-221`
- Needs: (b)
- Finding: After a green poll and captured proposal, I made `.work` non-writable and the existing request note read-only, leaving the record folder and existing lock writable. I temporarily removed `factory/policy.yaml`. `checks` failed, the old note remained and no fallback entry appeared. Restoring the files and permissions allowed `record-decision` to record a merge, followed by accepted publication and successful validation. An invalid policy, or an unreadable marker with the same note failure, also preserved the earlier result. `note_poll_in_record` loads the policy and reads the marker before it can locate the record. The regression combines a missing policy only with a writable existing note. The README explicitly promises recovery from the missing-policy case, beyond its stated exception.
- Recommendation: Establish a durable invalidation independent of loading the current policy, using the already bound run identity and record location or a dedicated request generation. Test the missing-policy case with both note operations denied. Specify the unavoidable boundary before the first durable write and handle damaged policy and marker input without tracebacks.
- Before merge: yes

### 8. An unreadable anchor title can still select an older green run

- Severity: Medium
- File(s): `factory/records.py:1635-1638,1668-1699`, `.github/workflows/factory-anchor.yml:15-23`, `factory/tests/test_records.py:2929-2950`
- Needs: (c)
- Finding: The full-name comparison correctly rejects a recognizable malformed title for the current PR. I supplied a newer failed target-event run on the protected branch with an empty `display_title`, followed by an older green run with the expected full title. The poll was green and carried an accepted, validated run. A generic title such as `Factory anchor` behaved identically. A null title correctly blocked the poll. The fallback test checks whether a malformed string happens to contain the head or PR number, allowing wholly unreadable strings to disappear. The code still requires the protected branch in `head_branch` as well as in the run name. Real listing behaviour has not been established.
- Recommendation: Treat a candidate with an unusable title and insufficient independent association information as unresolved whenever it could supersede the selected run. Verify the live title and branch fields before relying on the workflow. If the exact trusted title and event checks establish the base ref, remove the redundant `head_branch` dependency or document why both are required.
- Before merge: yes

### 9. Two external directory aliases can conceal the protected spelling

- Severity: Medium
- File(s): `factory/hooks/guard.py:210-253,256-288,322-355`, `factory/tests/test_guard.py:1010-1075`
- Needs: (b)
- Finding: I pointed `data/seed` and `docs/mirror` to the same external directory, whose `link` pointed back to `docs/plain`. When the traversal visited the ordinary alias first, it recorded only `docs/mirror/link` and skipped the protected alias because the physical directory was already visited. The guard denied `data/seed/link/existing` but allowed all three editing tools on `docs/plain/existing` and a new file there. Separately, I linked `docs/outside` to an external `sub` directory and `docs/alias` to `outside/../via`, with `via` leading through an external `.env` symbolic link to an ordinary file. Direct Read of `via` was denied and Read of the same file through `docs/alias` was allowed. `chain_names` normalizes the target before resolving its parent links. These require a prepared link layout, and I tested guard decisions without live Claude Code.
- Recommendation: Cache the physical directory's discovered links independently of its aliases, then expand them under every reachable spelling within the existing bound. Resolve each component using filesystem semantics while retaining intermediate sensitive basenames. Add order-independent tests with two aliases and a symbolic-link target containing `..`.
- Before merge: no

### 10. A record commit can include a changed frozen spec

- Severity: Medium
- File(s): `factory/records.py:447-486,520-566,568-641,1117-1131`
- Needs: (b)
- Finding: After a normal build I set Git's assume-unchanged flag on the tracked spec and altered the working spec. Git reported no pending change to that path. The tool's ordinary `commit` succeeded and its commit contained both `run.json` and the changed `spec.md`, whose digest differed from the frozen record. A subsequent gate invocation detected the changed history. The guard denied the direct builder edit and the tested index command, so this requires local Git intervention beyond the intended agent workflow. Separately, `touched_since` always excludes all three mutable files. Before the first build I created `verify.md` and `decision.md`, committed them with the record tool and carried their initial text through an accepted, published and validated run.
- Recommendation: Compare the frozen contract's working, index and committed bytes before every ordinary record commit. Compare the actual staged path set with the permitted mutable paths and commit the checked index without restaging the folder. Before fixation, allow the intent, spec and necessary `run.json` only. Require the expected prior contents when appending verification and decision records.
- Before merge: no

### 11. The validator accepts contradictions involving the newly collected model evidence

- Severity: Medium
- File(s): `factory/rules.py:206-249,539-599,617-707,831-917`, `factory/records.py:2696-2740`
- Needs: (b)
- Finding: Starting from a genuine accepted run, I added the verifier's model to the builder's `models_late` without adding it to `models_reported`. Full validation succeeded with independence still recorded as `different`. A non-string element added to `models_reported`, a captured verifier carrying the no-hook timing source, an end time before creation and opposing verdicts on two distinct verify stages of the same round also passed. With the tests' evidence-rebinding helper, a numeric 16-digit poll ID, a numeric 40-digit poll base, a null check result entry and an accepted poll still carrying `error: being read` passed. These contradictions are observable within the record. Authenticating the record is unnecessary to detect them.
- Recommendation: Validate reported model lists and require every late model to be included in the corresponding reported set. Check captured results against timing evidence, enforce one effective verdict per round, validate record chronology and require typed poll and result fields. Reject conflicting successful and error states. Exercise these cases against genuine records as well as the minimal rules fixture.
- Before merge: yes

### 12. The approval reset trusts an event ID even when its contents contradict it

- Severity: Medium
- File(s): `factory/gates/approval.py:102-165`, `factory/gates/run.py:442-468`, `factory/tests/test_run.py:1006-1116`
- Needs: (c)
- Finding: I supplied an earlier approval event with ID 1, then a later listing containing an approval with the same ID and a different, newer timestamp, followed by its removal. The reset deleted the label and returned success while the final simulated label was absent. An additional event holding the approval label and timestamp but lacking its `event` type also escaped the uncertainty check. The identity counter matches IDs without comparing the stable event fields. These cases require API evidence that violates the expected completeness or immutability of event identities. I have no evidence that GitHub changes the timestamp of an existing issue event.
- Recommendation: Check stable event attributes whenever an ID reappears, reject contradictory duplicate IDs and require a readable event type before reconciliation. Retain the multiplicity check and the documented dependency on prompt delivery.
- Before merge: no

### 13. Shallow history is refused inconsistently

- Severity: Medium
- File(s): `factory/gates/sources.py:99-133`, `factory/records.py:320-321,2559-2567,2743-2775`, `factory/README.md:200-206,276-283`
- Needs: (b)
- Finding: I made actual depth-one and depth-four clones of an accepted disposable repository. `validate` printed that history was unchecked and exited 0, including after I changed both base fields to the contract commit and rebound the approval evidence. The full clone rejects that contradiction. `GitSource.history()` returned one and four commits respectively, against seven in the full clone. The scope gate happened to fail in both examples because the truncated root contained ordinary work. Publication's shallow check worked. The README's general refusal claim and its later full-clone qualification describe different behaviours.
- Recommendation: Make complete history a shared precondition for commands claiming to check it. Give callers an explicit partial-validation mode or a distinct unsuccessful result when repository validation was skipped. Ensure the documentation distinguishes offline record-shape checks from full history validation.
- Before merge: no

### 14. Displayed approval identities and bound evidence differ

- Severity: Medium
- File(s): `factory/records.py:1033-1072,2127-2173,2204-2229`, `factory/rules.py:109-123`, `factory/tests/test_records.py:3611-3629`
- Needs: (b)
- Finding: In the ordinary fixture, the rendered approval input contains the run's original base, while the poll's different base SHA is absent. The required jobs' run, attempt and job IDs are also absent. Conversely, the displayed PR URL and top-level run base are omitted from the approval evidence digest. I changed the recorded run base after capturing the proposal and obtained `decision recorded: merge`. `finish` subsequently withdrew it. Changing the displayed PR URL after the proposal also allowed the merge decision, followed by refusal at closure. The mutation cases require local access. The omitted poll base occurs without tampering whenever the live base differs from the run's starting base.
- Recommendation: Render both the starting base and the base of the latest poll, with the required job identities. Bind the displayed repository, PR URL, number, publication and base fields explicitly, or regenerate and compare the rendered inputs from the current evidence before recording the proposal. Test the individual labelled lines and changes after proposal.
- Before merge: no

### 15. Validation can still raise while printing a malformed value

- Severity: Low
- File(s): `factory/records.py:2743-2775,2808-2815`, `factory/tests/test_records.py:3824-3898`
- Needs: (b)
- Finding: With `PYTHONIOENCODING=ascii`, a malformed required-check conclusion containing `é` produced `UnicodeEncodeError` at `print(printable(problem))`. The ordinary UTF-8 environment reported it successfully. `str.isprintable()` establishes whether a character is printable, which does not establish whether the output stream can encode it. This requires a different local output encoding.
- Recommendation: Escape diagnostics using the actual output encoding with a backslash-replacement error handler, or produce ASCII-safe diagnostics throughout. Include a subprocess test using an ASCII stdout encoding.
- Before merge: no

### 16. The configured push URL escapes the printable-ASCII check

- Severity: Low
- File(s): `factory/records.py:103-109,770-805`, `factory/tests/test_records.py:2395-2415`
- Needs: (b)
- Finding: I configured `remote.origin.pushurl` with U+034F and an `insteadOf` rule rewriting it to the same printable local destination used for fetching. `new` fetched successfully and a separate verified run published successfully. The code checks the raw `remote.origin.url` and both effective URLs, leaving the raw push URL unchecked. Exact effective-destination binding continued to work. This is a discrepancy in the broader URL guarantee, with no demonstrated change of destination.
- Recommendation: Read and validate every configured `remote.origin.pushurl` with NUL delimiters before URL rewriting, alongside the existing configured fetch URL check. Alternatively, restrict the documented guarantee to the configured primary URL and the two effective URLs.
- Before merge: no

### 17. The catalog regression still assumes a particular current Kestrel version

- Severity: Low
- File(s): `factory/tests/test_price.py:634-660,687-715,794-812`
- Needs: (b)
- Finding: I used the new helper to create the legitimate Kestrel 2026.2 version and its real history entry. The append-only history check passed. Running the complete catalog test's new-version parameter against that resulting catalog failed at the hard-coded `"40-49": {non_smoker: "0.140"` assertion. The helper searches the entire remainder of the products file for a particular old version, date and rate. The Evergreen regression exercises growth elsewhere in the catalog, leaving this dependency intact. This requires normal catalog maintenance by the owner, outside an ordinary low-risk factory run.
- Recommendation: Select the intended product structurally and derive a new, unused version and test rate from its current contents. Alternatively, keep a fixed baseline for the historical Kestrel scenario and apply the general invariant to the live catalog separately.
- Before merge: no

### 18. The parent-run accounting still mixes setup and behavioural results

- Severity: Low
- File(s): `docs/reviews/08-agent-factory-remediation-review.md:267-343`, `docs/reviews/07-agent-factory-remediation-review.md:282-310`, `factory/tests/test_records.py:3830-3853`, `factory/tests/test_rules.py:1270-1355`
- Needs: (d)
- Finding: I reproduced the nine parent failures for `46b2856`, including the distinct grafts-file refusal and closing diagnostic, and all ten failures for `2dc2c98`. I obtained four failures and two passes for `3d943d9`, thirteen failures and one pass for `da66b8f` with the stated fixture adaptations, seven behavioural failures and one setup failure for `09f091c`, the nine behavioural failures and one setup failure for `7e8f0f3`, and four behavioural failures for `7bda7f7`. For `01bfbe5`, the literal selector produces seven failures, but two are `AttributeError` during setup because the parent lacks `MAX_RECORD_DEPTH` and `MAX_RECORD_BYTES`. Supplying those bounds independently reproduces the intended behavioural and diagnostic distinctions. The large-record test writes only spaces, so the parent rejected invalid JSON. A separate valid oversized record passed on the parent. The stronger malformed-value test fails first at `checks[0].missing` on the parent as claimed. My census of the current fixture found 1,611 replacements, 1,590 changing a value, against the stated 1,577. The previous 41 generic-only and six digest-only responses are gone. The corrections to review 07 agree with the earlier findings and parent evidence. The remaining risk is relying on the classifications and guarantees as complete evidence when deciding to merge.
- Recommendation: Record the missing parent fixture adaptations explicitly, correct the census and distinguish the invalid-JSON size fixture from a valid oversized record. Add the omitted combinations identified above. Update the affected README and triage guarantees without rewriting the historical reviews.
- Before merge: no

## Part 3: the trust boundary

The distinction between consistency and authenticity is fair and materially changes the merge recommendation. I would not block this merge solely because someone controlling Git metadata, local links, hook files or the output encoding can manufacture circumstances outside the intended workflow. Findings 9, 10, 13, 15 and 16 can be addressed as hardening or documented limits. Findings 7 and 11 deserve correction before merge because the code explicitly promises recovery from the former failure combination and detection of the latter internally visible contradictions. Neither requires proving who wrote a record. The most consequential findings, 1–4, need no deliberate alteration of the evidence files.

## Part 4: finding 7's residual risk

The triage correctly identifies the external hard-link limitation, and I reproduced it. An inode does not disclose the names of its other directory entries, so identifying every external `.env` alias selectively would require information the guard lacks. A simple conservative alternative is to deny Read of any regular file with `st_nlink > 1` when its other names cannot be accounted for, accepting false positives for ordinary hard-linked files. The documented exception is reasonable for a best-effort guard. The additional symbolic-link failures in finding 9 are separate and fixable within the existing bounded traversal design.

## Claims

| Claim | Verdict | Evidence |
|---|---|---|
| A | does not hold | Replacement objects and graft files are excluded from the relevant Git operations, but shallow validation skips history and `GitSource.history` reads the truncated graph (`factory/gates/sources.py:49-70,119-133`, `factory/records.py:2566-2567`). |
| B | does not hold | The closing push accepts an absent branch and can create it after an unsuccessful first publication, although the tag and unexpected-advancement cases are fixed (`factory/records.py:1492-1496,2519-2538`). |
| C | does not hold | An ordinary record commit included a changed frozen spec under Git's assume-unchanged flag, and precontract history can contain verification and decision files (`factory/records.py:326,467-478,568-641`). |
| D | does not hold | Six additional large successful polls produced an accepted publication that immediately failed the same clone's `validate` size check (`factory/records.py:2416-2424,2778-2786`). |
| E | does not hold | When the existing note cannot be removed or overwritten, a missing policy prevents the promised record fallback and leaves earlier green evidence usable (`factory/records.py:1973-2026`). |
| F | does not hold | Contradictory run associations can be discarded before ordering, and status inconsistencies can produce acceptance or a finished return (`factory/records.py:1619-1665,1941-1970`, `factory/rules.py:494-522`). |
| G | does not hold | Duplicate external directory aliases and a symbolic-link chain containing `..` escape protections beyond the stated hard-link exception (`factory/hooks/guard.py:235-253,322-355`). |
| H | does not hold | A conflicting model received during closure remained in the hook file while the run closed accepted with independence recorded as different (`factory/records.py:690-725,2383-2386`). |
| I | does not hold | The output-link protection works, but displayed identities can change without invalidating the recorded merge proposal and the poll base is omitted (`factory/records.py:2127-2173,2204-2229`, `factory/rules.py:109-123`). |
| J | does not hold | An event with an earlier ID and contradictory contents or an unreadable event type can pass reconciliation after removal (`factory/gates/approval.py:108-165`). |
| K | does not hold | Contradictory late-model and poll evidence still validates, and printable Unicode can raise under an incompatible output encoding (`factory/rules.py:539-599,617-707`, `factory/records.py:2771-2772,2808-2815`). |
| L | does not hold | The configured push URL can contain non-ASCII characters when Git rewrites it to a permitted effective destination (`factory/records.py:791-805`). |
| M | does not hold | The parent accounting is substantially improved, but the remaining classification, census, publication, polling and validation claims exceed the demonstrated behaviour (`docs/reviews/08-agent-factory-remediation-review.md:250-343`, `factory/README.md:193-258`). |

## Remaining risks after merge

- **Bootstrap trust.** PR 1 runs the proposed gate code and policy. The independent anchor cannot judge the pull request introducing it. The owner's review remains the control for this first merge.
- **GitHub integration.** The trusted workflow source and default checkout, token permissions, output isolation, run identities, title presentation, pagination and issue-event delivery assumptions still need a controlled live exercise.
- **Claude Code integration.** Resume identity, concurrent hook timing, transcript structure and model reporting remain unverified in a real session.
- **Human approval.** The owner and agent share an identity, `main` lacks branch protection and checking the label is not atomic with merging. The owner must review the final head, wait for its checks and confirm the label and current base immediately before merging.
- **CI duration.** The serial suite took 29 minutes 51 seconds here. The reported GitHub runner time of 3 minutes 48 seconds is encouraging. I would retain the increased 30-minute limit and observe actual runner durations before drawing conclusions from this container.
- **Deferred hardening.** External alias handling, unusual local Git configurations, diagnostic encoding, event-identity anomalies, catalog fixture resilience and the remaining documentation corrections can follow separately.

**Request changes before pushing or merging `af9b2d9`.**

## Triage

Every finding was checked against the code before it was classified; none was rejected.
Status values: **fixed** (with a regression test that fails without the fix, commit
noted), **partly fixed** (the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason here) and **not
changed** (with the reason). Result: 17 fixed, 1 partly fixed, 0 not changed, 0
rejected. All nine findings marked "Before merge: yes" (1 to 8 and 11) were worked on,
and so were the nine marked "no".

The fixes were written by the same coding agent that wrote the code under review, on
17 December 2026, and nobody else has reviewed them. The last three reviews each judged
most of the previous round's "fixed" as partly fixed, so these statuses are the
author's claim, to be checked. Nothing of the factory has run for real: no factory
run, no live Claude Code session and no live GitHub workflow of the factory. The tests
use canned GitHub answers, synthetic hook events, disposable repositories and local
bare remotes.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | A permitted ignore rule removes evidence from an accepted publication | High | fixed (`797e536`) | A record commit stages the run folder with `--force`, so no ignore rule keeps a record file out; it refuses anything staged outside the folder and any record file the commit may not change at that point; every record file must be in the index as the file holds it; the checked index is committed without a pathspec and the commit is read back. The review's two cases (`decision.md`, `verify.md`) are tests, and each ends with the complete folder validator in a fresh clone of the receiving repository. The committed-record test of `test_config.py` now runs the folder validator, not the record rules alone. |
| 2 | A builder stop during closure escapes the final model check | High | partly fixed (`7c7d7c3`) | The stage hook's records show which builders and verifiers were started or resumed and have not stopped; the count is recorded with the build and verify stages, and no merge stands while one is running, since its models are not all known. In the review's sequence the resumed builder is still running when the build ends, so the merge is held up before `finish` starts; the control (the resumed builder stops before the next command) is reconciled as before. Partly: the hook and the record tool share files but no lock, so a start delivered after `finish` last read the hook records is outside the record; the README states it. That Claude Code delivers these events this way is not verified. |
| 3 | Closure can publish a branch whose original publication failed | High | fixed (`7c7d7c3`) | A publication is recorded before its push and confirmed after it (`published.confirmed_at`); a merge stands only on a confirmed one. A closing push needs the branch on origin to exist at the recorded publication and goes with `--force-with-lease` on that commit, a compare-and-swap, so a branch removed or moved between the check and the push is not overwritten or created. The review's two sequences (a rejected first push followed by `abort`, or by an escalation and `finish`; a removed branch followed by `abort` or `finish`) are tests, and nothing reaches the receiving repository. |
| 4 | The record tool can generate an accepted record larger than its own validation limit | High | fixed (`797e536`) | `save()` applies `validate`'s reader (size and depth) to the exact bytes it writes. Only the latest poll of each round keeps its results; an earlier poll of the round keeps their count and digest. The validator accepts that compact form as a judged poll, but not as the poll a merge rests on: it has no results, so the required checks are missing. That the compact form appears only on a poll a later one of its round superseded is not checked. A judged poll whose results take more than 250,000 bytes is recorded as refused and counts for nothing. The review's case (ten pages of 100 statuses, seven polls) is a test that ends with a fresh-clone validation. |
| 5 | Contradictory workflow associations can still conceal a newer failure | High | fixed (`3893262`) | A `pull_request` run is passed over only when it is readable as another pull request's run: a run listed with this pull request's number but another head branch, or one without a readable event, path, head commit or head branch, leaves the workflow unresolved. Against canned answers only. |
| 6 | Contradictory commit statuses can carry a merge or spend a return | High | fixed (`3893262`) | Statuses are read page by page; every page must give the same total and combined state, every context is named once, every state is one GitHub defines, and the statuses must agree with the combined state. Otherwise the poll is unfinished: no approver, no return. A failed status counts as a failure only in a listing that holds together, and a failed job does not hide a disagreement. A consistent failure is still a finished failure (control). |
| 7 | The poll fallback still depends on the policy it promises to precede | Medium | fixed (`9a7a01a`) | When the request note can be neither removed nor overwritten, the "being read" entry is written without loading the policy or reading the marker: the tool looks in the records folder of the working policy, of the committed policy and in the default `factory/runs/`, for the marker's run or, when the marker cannot be read, for every open run. The review's case and a damaged policy and an unreadable marker are tests. Left, as before and stated: a `checks` that can write neither the note nor any record. |
| 8 | An unreadable anchor title can still select an older green run | Medium | fixed (`3893262`) | An anchor run whose name cannot be read is passed over only when it is older than the anchor run found, or listed for another branch; otherwise the workflow is unresolved. A null, an empty and a generic title are tests; so are the two cases that must still be passed over. It still rests on GitHub listing the run name as `display_title`. |
| 9 | Two external directory aliases can conceal the protected spelling | Low | fixed (`4e433f6`) | The guard walks each folder outside the tree once and names its links under every name of the tree that leads there, with cycle detection and the same bound; the names on the way to a file are collected part by part as the system resolves the path, so a `..` after a link skips no link. The two-alias case is a test for `Edit`, `Write` and `NotebookEdit` in three layouts, since the defect depended on the order of the walk; the `..` case is a `Read` test of a `.env` name met on the way. The external hard-link `.env` limit of review 08 stays; see Part 4 below. |
| 10 | A record commit can include a changed frozen spec | Medium | fixed (`797e536`) | Every record file must be in the index as the file holds it, which an assume-unchanged or skip-worktree flag, a filter or an encoding setting would break, so the review's case is refused. Before the contract a record commit may hold the intent, the spec and `run.json` only, so no verdict or decision comes before the build. A verdict or decision is appended only to the file as the tool last left it, so text the tool did not write is not carried into a record. |
| 11 | The validator accepts contradictions involving the newly collected model evidence | Medium | fixed (`293fff3`) | Reported models are a list of unique non-empty names, late models are among them, a running-agent count is a whole number on build and verify stages only, a captured result comes from a stage the hooks timed, no stage starts and the run does not end before the run was created, a round has at most one verdict, and a poll carries a 16-hex poll id, commit ids, result objects, and either results or an error (never both; an error never passes). The review's cases are tests, in the rules and on a genuine record through `validate`. A consistent record written by hand still passes, as the README says. |
| 12 | The approval reset trusts an event ID even when its contents contradict it | Medium | fixed (`42ae2ae`) | An event listed again under its id with another type, time or label, and an event without a type, make the comparison unreadable, so the reset fails. It still relies on GitHub listing every label event promptly. |
| 13 | Shallow history is refused inconsistently | Medium | fixed (`67182ca`) | The local gates' Git history is refused in a shallow clone (the scope gate fails), as publication already was. `validate` in a shallow clone checks the records' own rules, says the history was not checked and exits with status 3; `--shape-only` accepts that and says so. |
| 14 | Displayed approval identities and bound evidence differ | Medium | fixed (`7d5da25`) | The approver's input shows the poll's commit and base commit and the run, attempt and job of each required check; the evidence digest also binds the pull request's address, the published commit and the run's base, so changing either after the proposal voids it ("the evidence changed after the approver was given it"). |
| 15 | Validation can still raise while printing a malformed value | Low | fixed (`1ad33ad`) | Diagnostics escape what standard output cannot encode, not only what is not printable. The review's case runs with `PYTHONIOENCODING=ascii`. |
| 16 | The configured push URL escapes the printable-ASCII check | Low | fixed (`1ad33ad`) | Every configured `remote.origin.pushurl` is read NUL-delimited and held to the same rule as written, before Git rewrites it. |
| 17 | The catalog regression still assumes a particular current Kestrel version | Low | fixed (`af18386`) | The helper reads the Kestrel block structurally (its version, start date and one rate), takes the next free version, a later date and a changed rate; a test applies it twice in a row. |
| 18 | The parent-run accounting still mixes setup and behavioural results | Low | fixed (`32a5a67`, this commit) | The size case of `validate` writes a valid record over the bound. The record of review 08 gets a section of corrections at its end (the unstated adaptation, the size case, the census). Below, each commit's parent run states its selector, its adaptations and its classification. |

Beyond the findings: the full suite at `797e536` found three earlier tests failing
(the staged-text public scan, and two link cases of review 08 finding 4): the new
checks refused those writes for a less specific reason first. `8ea064d` puts the link
and public-data refusals back before the content comparison; the three tests pass
unchanged.

How each fix was checked: each commit's new tests were run against the code of the
commit before it (the "parent"), and each failure is classified as **behavioural**
(the defect happens on the parent), **diagnostic** (the parent refused too, with other
wording) or **setup** (the test cannot run on the parent, for example because it uses
a name the fix adds). Adaptations are stated where a test needed one to run.

- `797e536` (findings 1, 4, 10), in `test_records.py`, run as two selectors while
  the commit was written: `-k r09_` (the tests of findings 1 and 10, 5 cases) and
  `-k "r09_4 or not_carried"` (5 cases). Of the 10, 9 are behavioural: `decision.md` and
  `verify.md` were missing from the receiving repository; the spec hidden by
  assume-unchanged was committed; a verdict was committed before the build; every
  earlier poll kept its results; a poll too large was recorded green; `save()` wrote a
  record `validate` refuses; a verdict and a decision were appended to text the tool
  had not written. The tenth, a commit with other work staged, is a rule of the new
  design: the parent committed with a pathspec and left the other file out, which was
  not a defect.
- `7c7d7c3` (findings 2, 3), selector `-k "r09_2 or r09_3"`: with the literal selector
  all 7 fail at setup (`KeyError` on `agents_running` and `confirmed_at`, which the
  parent does not write). With the lines that read those two fields removed, and the
  runs unchanged: 6 behavioural (a merge was recorded with the builder still running;
  `abort`, and an escalation followed by `finish`, pushed a branch whose publication
  had failed; `abort` and `finish` recreated a removed branch; a merge stood on an
  unconfirmed publication) and the control passes on both.
- `3893262` (findings 5, 6, 8), selector `-k "r09_5 or r09_6 or r09_8"`: 15 fail, all
  behavioural (the parent finished the poll); 5 pass on both: the controls, and the
  null title, which the parent already held up, as the review says.
- `9a7a01a` (finding 7), selector `-k r09_7`: 3 of 3 behavioural (no fallback entry
  with no policy, with a damaged policy, where the parser raised, and with an
  unreadable marker).
- `293fff3` (finding 11), selector `-k "r09_11 or malformed_base or stale or
  r08_10_an_accepted"` over `test_rules.py` and `test_records.py`, rules from
  `5ea9d8b`: 16 fail, 13 pass. Of the fourteen rules cases, 13 validated on the parent
  (behavioural); the running-agent count written as the text `"0"` was refused there
  by the merge blocker (diagnostic). The genuine record through `validate` is
  behavioural. The malformed-base case of review 08 is diagnostic: the new code names
  the poll's own field first, and the expectation was changed to that wording. The
  controls pass on both.
- `1ad33ad` (findings 15, 16), selector `-k "r09_15 or r09_16"`: 2 of 2 behavioural (a
  `UnicodeEncodeError` traceback; `new` started with a marked push URL).
- `67182ca` (finding 13), selector `-k r09_13` over `test_sources.py` and
  `test_records.py`: the sources case is behavioural (no problem in a shallow clone);
  the records case fails at setup with the literal selector (`EXIT_UNCHECKED` does not
  exist), and with the number 3 written in its place it is behavioural (exit 0).
- `42ae2ae` (finding 12), selector `-k r09_12` in `test_run.py`: 3 of 3 behavioural
  (the reset deleted the label and exited 0).
- `7d5da25` (finding 14), selector `-k r09_14`: 3 of 3 behavioural (the input lacked
  the poll base and the job identities; a merge was recorded after the base or the
  pull request's address changed). A first version of the base case moved the base one
  commit earlier, which the parent refused for another reason (the contract's
  history); the case now moves it to the commit that added the intent, which that
  check accepts.
- `af18386` (finding 17, tests only): the new test with the old helper fails at the
  old helper's assertion that the block still holds the 2026.1 rate after the first
  upgrade, the review's failure.
- `4e433f6` (finding 9), selector `-k r09_9` in `test_guard.py`: 13 fail, 6 pass. The
  two-alias test fails for the layouts `docs/mirror` and `zz/mirror` (12 cases: the
  edit was allowed) and passes for `a-mirror` (6 cases), where the parent's walk met
  the protected name first: the order dependence the review describes. The `..` chain
  is behavioural (the read was allowed).
- `32a5a67` (finding 18, tests only): the corrected size case, run against the record
  tool of the commit before `01bfbe5` with the bound written as a number, is
  behavioural (`validate` reported the record well-formed).
- `797e536` as a whole: the full suite at that commit (26 minutes 30 seconds here):
  1,123 passed and 3 failed, the three named above and restored by `8ea064d`.

Changes to existing tests, none of them made to let a test pass:

- `797e536`: the committed-record test runs the folder validator instead of the
  record rules alone (finding 1's recommendation).
- `5ea9d8b`: `7c7d7c3` and `3893262` left rules tests failing, because `test_rules.py`
  was not run after them: the minimal accepted fixture gains `published.confirmed_at`,
  which a merge now needs, and one expected status message gets the new wording
  ("disagrees with the statuses listed"). Found when the rules tests ran after the
  finding 11 change.
- `293fff3`: the stale-poll cases of F12 named a poll `"later"`, which is not a poll id
  the tool gives; they use a 16-hex id. The malformed-base expectation of review 08
  takes the new, more specific wording.
- `af18386`, `32a5a67`: the Kestrel helper and the size case, as findings 17 and 18
  ask.

Part 3 of the review (the trust boundary) said findings 9, 10, 13, 15 and 16 could be
hardening or stated limits, that 7 and 11 should be fixed before merge, and that 1 to
4 need no deliberate change to evidence files. All eighteen were worked on; none was
left as a limit only.

Part 4 (finding 7 of review 08) proposed denying `Read` of any regular file with more
than one link whose other names cannot be accounted for. Not built: in this checkout,
10,782 of the 10,783 Python files of the API's environment are hard links (uv links
packages from its cache), so the rule would deny reading the installed packages, which
a builder needs. The external hard-link `.env` gap stays stated in the README.

## Corrections after review 10 (17 December 2026)

[Review 10](10-agent-factory-remediation-review.md) checked this triage against the
code. The text above is kept as written; these points correct it.

- The statuses were too strong. Review 10 judged three findings fixed (4, 15 and 16)
  and the other fifteen partly fixed, each with a variant the fix did not cover; its
  own findings 1 to 16 and the triage of review 10 say how each was answered.
- `7c7d7c3`: with the literal selector, six of the seven cases fail at setup (the
  `KeyError` on `agents_running` and `confirmed_at`), not seven. The seventh, the merge
  on an unconfirmed publication, reaches its own assertion and fails because the
  parent recorded a merge: behavioural. The adapted classification above (six
  behavioural, one control that passes on both) stands.
- The README and this triage gave guarantees that review 10 showed were too broad: a
  record commit held only the run folder (a staged Git link outside it could be
  committed when Git's settings ignore submodule differences); the record files a
  commit stored were the ones `validate` reads (a checkout could convert them); an
  escalation or a closing appended only to text the tool wrote; the poll fallback's
  only gap was a `checks` that could write neither the note nor any record (a marker
  nested too deeply, a policy number too long to convert, a marker naming another run
  and a lock that could not be taken each left an earlier poll counting); and no merge
  stood while a builder or verifier was running (two starts and one stop counted as
  stopped). The README now states what the fixes for review 10 do, and its Limits say
  what they do not.
