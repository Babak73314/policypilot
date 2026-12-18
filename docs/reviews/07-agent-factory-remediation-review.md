# Review 07: Codex review of the remediation of review 06

- Date: 2026-12-17
- Reviewer: OpenAI Codex, as a cloud task in its web interface, in a new session, run
  once. The model and its settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `f6ce3be`: the seven local commits
  that answered the seventeen findings of [review 06](06-agent-factory-remediation-review.md)
  (`1be7e24` to `f6ce3be`), on top of `5f585fb`, against `main` at `586c5a4`
- Brief: [`07-agent-factory-remediation-review-prompt.md`](07-agent-factory-remediation-review-prompt.md)

The brief calls this the sixth review of the factory: it is the sixth independent
review of it, numbered 07 here because 05 is the remediation report.

The seven commits were not on GitHub when the review ran. The reviewer checked that the
attached archive's embedded commit id was `f6ce3be`, cloned the attached Git bundle,
ran the factory's tests (976 passed) and reviewed that clone offline, running code in
disposable copies with simulated GitHub responses. Part 1 of its output judges each
finding of review 06 again, Part 2 lists what it found, and each finding says whether
it must be fixed before the pull request is merged.

The raw output is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `/tmp/review` on `factory/phase-1-loop` at `f6ce3bea0b3db3dd8bc4c0f4abb97c405f926662`, using step 3 after verifying both the archive's commit ID and the self-contained Git bundle. I examined all seven commits since `5f585fb`, ran the full factory suite (**976 passed in 842.60 seconds**), reproduced the reported pre-fix test counts and ran additional experiments in disposable repositories. Ruff, formatting and mypy passed, and the local price gate found no difference across 36,980 cases. **I request changes.** Several original defects are corrected, but I independently obtained publication of unreviewed history, acceptance with conflicting models and acceptance on inconsistent approval and workflow evidence.

## Part 1: review 06's findings

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | Partly fixed | The original merge-only publication cases are refused. The remote assertions in `factory/tests/test_records.py:2250-2272` pass. | A filename ending in a newline defeats the history check and reached the remote. |
| 2 | Partly fixed | The first build now records the contract, rejects the record tool's `commit` during the stage and prevents publication of changed-and-restored contracts (`factory/records.py:343-380,905-919,1107-1114`). | A later record commit can extend invalid contract history. The verifier can also judge a changed working spec. |
| 3 | Fixed | The original repository swap is refused before querying the other repository (`factory/tests/test_records.py:2322-2347`, `factory/records.py:627-650`). | A run started without an origin can acquire its first destination later. The fetched base also has a separate identity problem. |
| 4 | Partly fixed | The original directory aliases, quoted hard-link name and unreadable-directory cases pass (`factory/tests/test_guard.py:897-941`). | Nested directory aliases and a symbolic link followed by `..` still permit protected edits. |
| 5 | Partly fixed | The original working-spec, changed-input and changed-verification cases are covered (`factory/tests/test_records.py:2533-2586`). I also confirmed refusal of changed `verify.md` after the proposal. | A symbolic link for `decision-input.md` permits a persistent change. Changes restored between observations remain invisible. |
| 6 | Partly fixed | The original resumed-builder sequence now escalates. I also reproduced escalation when an earlier conflicting verifier was followed by a different verifier (`factory/records.py:980-1003`, `factory/rules.py:184-206`). | Resume the builder, then end the stage before another stop event. Its known model disappears from the stage. |
| 7 | Partly fixed | The original risk, model, event, diff, nonexistent-base and replaced-spec cases are rejected (`factory/tests/test_rules.py:1211-1219`, `factory/tests/test_records.py:2613-2643`). | Contradictory Git and check evidence still validates. A malformed commit value raises outside the validation wrapper. |
| 8 | Partly fixed | The stop-file, unavailable-policy and late-refusal cases pass (`factory/tests/test_records.py:2382-2420`). | A failed request-marker write, unreadable active marker or missing request marker can preserve earlier green evidence. |
| 9 | Partly fixed | Missing run numbers, duplicate job IDs within an attempt, a moving base and a different PR base ref are caught (`factory/tests/test_records.py:2426-2485`). | Repeated run numbers, contradictory anchor identity, changing conclusions and duplicate identities across workflows still pass. |
| 10 | Fixed | The two destinations differing by an ASCII space are distinguished before publication (`factory/records.py:587-618`, `factory/tests/test_records.py:2350-2360`). | The documented rejection of all whitespace is broader than the implemented ASCII check. |
| 11 | Partly fixed | Missing required jobs now prevent approval, while completed failed jobs permit a return (`factory/tests/test_records.py:2488-2500`). | An unorderable workflow is classified as a finished failure and consumes a return. |
| 12 | Fixed | I exercised an invalid first spec followed by a successful correction and build. The ordinary rewrite and protected hard-link cases also pass (`factory/tests/test_guard.py:944-961`). | None found. |
| 13 | Not fixed | I applied the declared-price-change fixture and ran the original catalog test. It still fails with 14 historical entries and 13 current products (`factory/tests/test_price.py:648-654`). | The new test exercises a helper without the assertion that causes the failure. |
| 14 | Fixed | Both excessive-history cases now fail, including the post-removal listing (`factory/gates/run.py:408-417`, `factory/tests/test_run.py:904-929`). | The documented dependency on complete, timely, timestamped events remains. I confirmed that malformed or disappearing events can still produce success. |
| 15 | Fixed | I started a run with an SSH origin and `--no-fetch`. The supported SSH form no longer triggers the public-data scanner. The normal rewritten-origin test also passes (`factory/tests/test_records.py:2363-2376`). | The PR's public HTML URL remains in the record. The Git transport URL does not. |
| 16 | Partly fixed | The integer/string identity collision now makes the listing incomplete (`factory/records.py:1313-1338`, `factory/tests/test_records.py:2503-2528`). | Two contradictory entries with the same positive integer ID can conceal a failure. |
| 17 | Partly fixed | Removing the workflow-event comparison now fails two of the three corrected F05 cases. The F02 abort test performs the refused publication, and the policy test describes the permitted addition (`factory/tests/test_records.py:1639-1652,1922-1948`, `factory/tests/test_path_gates.py:262-283`). | The new triage still overstates validation coverage and the catalog correction. Several pre-fix failures are interface failures. |

## Part 2: findings

### 1. Unreviewed history can still be published through a newline-bearing filename

- Severity: High
- File(s): `factory/records.py:288-308,688-703,1984-1990`
- Finding: `touched_since` requests NUL-delimited paths but then applies `strip(b"\n")` to each path. I committed a transient file whose name was the run's `verify.md` followed by a newline, then removed it in another commit. The final tree matched the verified tree. `publish` succeeded, the intermediate file was readable from the bare remote, and the run subsequently closed accepted and passed `validate`. The distinct filename is transformed into an allowed record filename.
- Recommendation: Compare the exact nonempty NUL-delimited path bytes against the three permitted paths. Remove the newline stripping. Add transient-filename tests for publication, closure and validation, including leading and trailing newlines.
- Before merge: yes

### 2. The recorded fetched base can be a different commit from the fetched protected branch

- Severity: High
- File(s): `factory/records.py:772-790`, `factory/rules.py:218-222`
- Finding: After fetching `main`, `cmd_new` resolves the abbreviated revision `origin/main`. I created a local tag of that name pointing to a commit containing an additional change to `CLAUDE.md`. The fetch obtained the correct protected-branch commit, but the run started at the tag, recorded `base_source: fetched`, published the extra change and closed accepted against simulated green checks. I also reproduced use of a stale remote-tracking ref with a restricted fetch refspec. The local gates therefore need not compare against the commit just fetched. Actual GitHub gates could independently detect the extra change.
- Recommendation: Resolve and record the commit actually fetched from the fully qualified protected branch, using an explicit fetch refspec and an unambiguous destination ref or the verified `FETCH_HEAD`. Test both a shadowing tag and a stale remote-tracking ref.
- Before merge: yes

### 3. Verification can proceed against a changed contract

- Severity: High
- File(s): `factory/records.py:413-465,920-925,1117-1127,1182-1197`
- Finding: I changed the working `spec.md` after the gates, ran the verifier stage and recorded its passing verdict while that change was present. I restored the spec before committing the verification record. Publication, acceptance and validation all succeeded. The verifier's prompt names the working spec, but the verification checks compare the committed implementation and the diff. Separately, after externally committing and restoring the spec during the build, the record tool's own `commit` successfully extended that invalid history. Publication eventually refused it.
- Recommendation: Check the frozen contract and its history before every post-freeze record commit, before starting verification and when recording the verdict. Bind verification to its actual spec and diff inputs, with the same explicit observation limits as approval.
- Before merge: yes

### 4. A persistent change to the approver's input can escape its digest

- Severity: High
- File(s): `factory/records.py:315-329,928-932,1021-1028,1706-1708,1741-1750`
- Finding: I made the scratch `decision-input.md` a symbolic link before `begin approve`. The tool followed it when writing the inputs. `approver_inputs` instead classified the link as absent and hashed empty content. I changed the target during approval and left it changed. The proposal carried a merge, the final record was pushed and validation succeeded. This requires local filesystem access, but the persistent discrepancy exceeds the documented change-and-restore limitation.
- Recommendation: Require all three inputs to be readable regular files without symbolic links. Create the rendered input atomically without following an existing link. Fail approval on any missing or unidentified input instead of assigning it an empty-content digest.
- Before merge: yes

### 5. An interrupted resumed builder loses its known model

- Severity: High
- File(s): `factory/hooks/stage.py:147-177`, `factory/records.py:965-1020`, `factory/rules.py:184-206,246-252`
- Finding: I stopped a builder reporting `shared`, resumed the same agent ID and ended the build without receiving another stop event. The hook still held `models_seen: ["shared"]`. Because no complete timing pair remained, `cmd_end` skipped model collection and recorded `models_reported: null`. A verifier reporting `shared` then carried an accepted, published and validated run. The live occurrence depends on Claude Code's resume events and an interrupted or missing stop event.
- Recommendation: Collect known models from every involved hook record independently of the timing and token-accounting branches. Preserve incomplete evidence explicitly and add a regression test ending immediately after the resumed start.
- Before merge: yes

### 6. Protected directory aliases are not resolved transitively

- Severity: High
- File(s): `factory/hooks/guard.py:147-210,239-252,340-390`
- Finding: I moved `data/seed` behind the protected directory link, then put a second directory link inside its target pointing to an ordinary directory. The guard denied the protected spelling but allowed `Edit`, `Write` and `NotebookEdit` through the ordinary target, including creation of a new file. Separately, with `docs/link` pointing to `data/seed`, `docs/link/../seed/new` resolved to `data/seed/new` and was allowed. `spellings` collapses `..` before resolving links, and `link_aliases` does not compose the aliases it discovers.
- Recommendation: Resolve the original path with filesystem semantics before lexical normalization. Always judge the fully resolved repository-relative path. Compute reverse aliases transitively with cycle detection and deny calls when the identity cannot be established within a safe bound. Test both existing and nonexistent files.
- Before merge: yes

### 7. The anchor can count for the wrong base branch and commit

- Severity: High
- File(s): `factory/records.py:1345-1390,1489-1548`, `.github/workflows/factory-anchor.yml:15-22`
- Finding: The target-event branch of `workflow_runs` associates the anchor through the last two words of its display title. I supplied an anchor with the correct PR number and head in that title, but `head_branch: release` and a different `head_sha` from the live PR's stable `main` base. All checks passed and the run closed accepted. Even the ordinary canned fixture supplies different SHAs for the anchor and the live base. Whether GitHub supplies these fields with precisely the assumed semantics remains unverified.
- Recommendation: Verify the actual target-event payload against a live trusted run. Bind the anchor to the expected base ref and the base revision it judged, in addition to the PR number and head. If the API cannot establish that association, require an unambiguous trusted run identity carrying it and leave uncertain evidence incomplete.
- Before merge: yes

### 8. Ambiguous or changing workflow evidence can still count as green

- Severity: High
- File(s): `factory/records.py:1367-1405,1445-1456,1519-1548`, `factory/rules.py:118-153`
- Finding: I supplied a failed and a successful CI run with the same `run_number` and different IDs. `newest_run` selected the larger ID, and the run closed accepted. It checks uniqueness of IDs but not run numbers. I also obtained green polls with a job ID shared across required workflows, a run whose conclusion changed to failure on the second read without changing its ID or attempt, and a newer failed run whose PR association omitted the refs. The latter was discarded before ordering. These are simulated responses. I have no evidence that GitHub emits every such combination.
- Recommendation: Reject duplicate run numbers as well as duplicate IDs. Treat incomplete associations for a matching PR as unresolved. Check identity uniqueness across the complete resolved poll and compare the selected run's relevant status, conclusion and association on the second read. Apply equivalent consistency checks to stored evidence.
- Before merge: yes

### 9. A failed poll-request write preserves the earlier green poll

- Severity: High
- File(s): `factory/state.py:100-114,133-157`, `factory/records.py:864-874,1554-1572,1741-1742`
- Finding: After a successful poll and captured proposal, I made the request marker's partial file unwritable. The next `checks` invocation failed with `PermissionError`. Without another successful poll, `record-decision` recorded a merge and the run closed accepted. I reproduced the same result with a temporarily unreadable active marker and, separately, by losing the request marker after a stop-file refusal. `poll_problem` treats a missing marker as permission to use the recorded poll. The ordinary overlap and closed-run refusal protections worked.
- Recommendation: Require a readable, matching request marker for every accepted poll. Refuse decisions while a partial request write exists. Invalidate the prior successful request before attempting its replacement, and define the durable point at which a poll is considered requested. Document the unavoidable interruption window before any durable state change.
- Before merge: yes

### 10. Full-clone validation still accepts contradictory records

- Severity: High
- File(s): `factory/rules.py:118-153,537-585,625-680,736-788`, `factory/records.py:2025-2094,2116-2146`
- Finding: Starting from genuine accepted fixtures, I independently changed the recorded base to the gated commit itself or its immediate predecessor, moved the contract commit to the reviewed commit, removed the destination digest, supplied conflicting spec title and allowed paths, appended a later-round check, recorded a nonempty `changed_by_rule` on the merge and replaced `decision.md` with an escalation. Each passed validation. With the approval evidence digest recomputed, duplicate required job IDs and a gate result naming a nonexistent base also passed. The record already contains enough information to detect several of these contradictions.
- Recommendation: Cross-check the run base against the gates' base, require the contract commit to precede the gated work and contain the recorded contract, parse the checked spec and compare its metadata, and validate every accepted-round identity and decision invariant. Require the destination digest on published records. Bind the final decision file to the recorded decision and reject evidence following the accepted round.
- Before merge: yes

### 11. Malformed commit values can still crash validation

- Severity: Medium
- File(s): `factory/rules.py:588-609`, `factory/records.py:2045-2049,2062-2070,2111-2126`
- Finding: Setting an accepted record's `base_commit` to a JSON string containing a NUL character produced an uncaught `ValueError: embedded null byte` from `subprocess`. The schema validator had already identified the malformed commit, but `cmd_validate` continued into the repository checks. The new exception wrapper covers only the pure record validator.
- Recommendation: Require correctly shaped commit IDs before constructing any Git argument. Skip dependent repository checks when their inputs are invalid and report the affected field. Add malformed-input tests through the actual `validate` command.
- Before merge: yes

### 12. Ambiguous workflow listings can still consume a return

- Severity: Medium
- File(s): `factory/records.py:1419-1430,1471-1475`, `factory/rules.py:390-415,450-460`, `factory/README.md:178-184`
- Finding: I removed the required CI run's number. The resolver produced synthetic completed jobs with ambiguous conclusions. The poll recorded `finished: true`, approval started and a proposed `return` increased the return count to one. The README expressly says unorderable runs and duplicate job IDs leave a poll unfinished. The new tests at `factory/tests/test_records.py:2426-2456` establish that a merge escalates, while permitting approval to start.
- Recommendation: Distinguish an identified completed failure from evidence that cannot be resolved. Mark the latter unfinished and prevent it from consuming a return. Assert both `finished` and the approval precondition in the regression tests.
- Before merge: yes

### 13. The catalog regression still rejects legitimate history growth

- Severity: Medium
- File(s): `factory/tests/test_price.py:634-670`, `docs/reviews/05-agent-factory-remediation.md:503-505`
- Finding: The new helper correctly permits historical entries, but the original catalog test immediately asserts `len(entries) == len(taken["products"])`. I applied `declared-price-change.diff` and confirmed that this exact assertion fails at line 654 with 14 entries and 13 products. The new regression test calls the helper alone. The correction to report 05 therefore describes a fix that is incomplete.
- Recommendation: Remove the equality of total historical and current counts. Exercise the complete catalog invariant on both sides of the declared fixture and retain the append-only and exact-current-digest checks.
- Before merge: no

### 14. Runs without an initial destination can publish later

- Severity: Medium
- File(s): `factory/records.py:627-658,773-799,1237-1266`, `factory/README.md:154-160`
- Finding: I removed origin, started a disposable run with `--start HEAD --no-fetch`, configured an origin afterwards and successfully published the verified round. The initial repository and destination digest were both null. `checked_destination` permits that state and `push_exact` supplies the missing binding. The merge proposal correctly escalated because the base was not fetched. Publication had already occurred.
- Recommendation: Keep runs started without a destination local, or require an explicit binding operation before publication and describe that exception accurately. The ordinary skill already avoids these start options.
- Before merge: no

### 15. Duplicate check-run identities can conceal a failure

- Severity: Low
- File(s): `factory/records.py:1313-1338`, `factory/rules.py:416-435`
- Finding: I supplied two `lint` entries without suite information, both with integer ID 1, first failed and then successful, with `total_count: 1`. The dictionary silently replaced the failure, the unique count matched the reported total and the run closed accepted. This requires contradictory API evidence. The original mixed-type identity case is fixed.
- Recommendation: Mark conflicting duplicate IDs as incomplete before inserting them into the dictionary. Detect inconsistent listing totals and test duplicate identities within and across pages.
- Before merge: no

### 16. The review record still overstates its regression evidence

- Severity: Low
- File(s): `docs/reviews/06-agent-factory-remediation-review.md:223-260`, `factory/tests/test_rules.py:1211-1260`, `factory/tests/test_price.py:648-670`, `factory/README.md:154-183`
- Finding: I reproduced the reported pre-fix failure counts of 9/9, 9/9, 15/15, 7/7, 11/21 and 2/2. However, nine of the eleven rules failures were calls to the old two-argument validator with three arguments. With a compatible call, seven of the eight contradiction cases passed the old validator, while the price-change contradiction was already rejected. The malformed-value test asserts that the result is a list of strings, which an empty list satisfies. In my rerun, 20 of 1,280 different-type substitutions returned no problem, including list-valued PR URLs and published branch names. The review also contains thirteen findings marked before merge and four marked no, despite the triage reporting twelve and five. Finally, the URL filter rejects ASCII whitespace and controls, while an effective destination ending in a nonbreaking space was accepted.
- Recommendation: Separate interface failures from behavioral regressions, assert specific diagnostics for invalid replacements, correct the historical counts and catalog status, and narrow the URL wording or expand the character check. Update the fixed statuses after the remaining defects are addressed.
- Before merge: yes

## Part 3: finding 5's residual risk

The documented change-and-restore limitation is fair within the stated local trust boundary. I reproduced it by changing the rendered input during approval and restoring it before `end approve`. Additional observations at agent start and stop, read-only snapshots and digest checks immediately before recording would narrow the window. No simple sequence of file hashes proves what an agent actually read when another process controls the same filesystem. The persistent symbolic-link discrepancy in finding 4 is separately correctable and should be fixed before merge.

## Claims

| Claim | Verdict | Reason |
|---|---|---|
| A | Does not hold | Record commits can extend changed-and-restored contract history, and verification can use a different working spec (`factory/records.py:461-465,920-925,1182-1197`). |
| B | Does not hold | Newline stripping hides distinct historical paths, and initially unbound runs can later publish (`factory/records.py:288-308,627-658`). |
| C | Does not hold | Ordinary repository binding works, but the literal no-URL claim is false because the PR HTML URL is retained, and initial destination binding is optional (`factory/records.py:773-799,1291-1295`). |
| D | Does not hold | Failure to write the request marker can leave an earlier green poll eligible, although the tested late writes to closed records are prevented (`factory/state.py:133-157`, `factory/records.py:864-874,1577-1599`). |
| E | Does not hold | Anchor base identity, repeated run numbers and contradictory cross-workflow identities remain insufficiently checked (`factory/records.py:1367-1405,1445-1456,1519-1548`). |
| F | Does not hold | Nested aliases and normalization before symbolic-link resolution permit protected edits (`factory/hooks/guard.py:147-210,340-390`). |
| G | Does not hold | A resumed builder without a subsequent stop can lose a model already present in the hook record (`factory/records.py:965-1020`). |
| H | Does not hold | Full-clone validation accepts contradictory base and check evidence and can raise on malformed Git arguments (`factory/records.py:2025-2094,2111-2126`). |
| I | Does not hold | A linked rendered input is hashed as absent while its contents remain readable and changeable (`factory/records.py:315-329,1706-1708`). |
| J | Does not hold | Excessive listings now fail, but a malformed new addition without a valid timestamp can be ignored and the reset can report success (`factory/gates/approval.py:78-93`, `factory/gates/run.py:408-424`). |
| K | Does not hold | The numerical failure counts reproduce, but the catalog correction, validation coverage, fixed statuses and historical before-merge count are overstated (`docs/reviews/06-agent-factory-remediation-review.md:223-260`). |

## Remaining risks after merge

- **Bootstrap trust.** The first PR has no independent anchor. The local gates skipped scope, reported 61 high-risk paths without approval and found identical prices across 36,980 cases. Adding the label authorizes the high-risk changes, including changes to the factory's own controls.
- **Live GitHub behavior.** Checkout identity, API permissions, step-output isolation, target-event execution, run associations, attempt fields and issue-event completeness remain unconfirmed. The workflow findings use simulated API responses.
- **Approval freshness.** Label withdrawal and head changes can occur after the final read. The owner must verify the final pushed head, all applicable checks, current label and current base immediately before merging.
- **Local trust.** Hook records, agent transcripts and stage inputs remain local evidence. Claude Code's actual resume behavior and transcript layout need confirmation in a controlled run.
- **Enforcement.** The shared GitHub identity and absence of branch protection leave the owner responsible for honoring failed checks. A recorded acceptance does not enforce the merge decision.
- **Pricing history.** The existing historical baseline cannot establish what was published outside the repository. Correct the catalog regression before the first legitimate rate-table replacement.

**Recommendation: Request changes. Do not approve `f6ce3be` for pushing and merging as it stands. Re-review the findings marked “Before merge: yes” after remediation.**

---

## Triage

Every finding was checked against the code before it was classified; none was rejected.
Status values: **fixed** (with a regression test that fails without the fix, commit
noted), **partly fixed** (the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason here) and **not
changed** (with the reason). Result: 15 fixed, 1 partly fixed, 0 not changed, 0
rejected. All thirteen findings marked "Before merge: yes" (1 to 12 and 16) were worked
on, and so were the three marked "no" (13 to 15).

The fixes were written by the same coding agent that wrote the code under review, on
17 December 2026, and nobody else has reviewed them. Nothing of the factory has run for
real: no factory run, no live Claude Code session and no live GitHub workflow of the
factory. The tests use canned GitHub answers and synthetic hook events.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | Unreviewed history can still be published through a newline-bearing filename | High | fixed (`f8219ce`) | The history check reads each commit's paths with `git diff-tree -z` and compares the exact bytes git stores; nothing is stripped. A name that differs from a record file by a line break is another file, and is shown quoted. |
| 2 | The recorded fetched base can be a different commit from the fetched protected branch | High | fixed (`f8219ce`) | `new` fetches the protected branch by its full name into its remote-tracking branch, without tags, and requires the base to be the commit that fetch brought (`FETCH_HEAD`). The review's two cases, a shadowing tag and a stale remote-tracking branch under a narrowed refspec, are tests. |
| 3 | Verification can proceed against a changed contract | High | fixed (`d822e42`) | `begin verify` and `record-verify` check the contract and its history; the verdict is bound to a digest of the spec and the diff taken when the verify stage begins and ends; every record commit after `begin build` checks the contract's history first, so none extends a history in which the spec was changed and undone. A change made and undone inside the stage is not seen, the limit the README already names. |
| 4 | A persistent change to the approver's input can escape its digest | High | fixed (`d822e42`) | The tool's work files are written to a new file created without following links and then renamed into place. An input that is a symbolic link or not a regular file gives no digest, and the approver's stage does not begin. |
| 5 | An interrupted resumed builder loses its known model | High | fixed (`d822e42`) | `end` gathers the models of every agent that took part in the stage, whether or not a complete start and stop pair remains. That Claude Code sends these events on a resume is not verified. |
| 6 | Protected directory aliases are not resolved transitively | High | fixed (`ae1a6ff`) | A path is resolved through its links before a `..` is applied, and the aliases a link gives are followed link after link, never using one link twice, within a bound past which the call is denied. Not tried on a case-insensitive file system. The guard remains a best-effort rule. |
| 7 | The anchor can count for the wrong base branch and commit | High | partly fixed (`aec7acc`) | The anchor's run name now carries the pull request, its head and its base commit, and the anchor fails itself when the base moved; a poll counts an anchor run only for the base branch's name and that run name. Partly: it rests on GitHub listing the run with that run name and with the base branch as `head_branch`, which only a live run will show; the README lists it among the assumptions. |
| 8 | Ambiguous or changing workflow evidence can still count as green | High | fixed (`aec7acc`) | Repeated run numbers, a run of the branch whose pull request cannot be read, a run or job id shared by two workflows, and a run whose status or conclusion changes between the two reads leave the poll unfinished. Against canned answers only. |
| 9 | A failed poll-request write preserves the earlier green poll | High | fixed (`aec7acc`) | One note names the poll asked for last; it is replaced, never edited, and a missing, half-written or unreadable note blocks the decision. A `checks` that cannot write the note still records a poll being read, so the earlier poll is no longer the last. Left: a `checks` that can write neither, which the README states. |
| 10 | Full-clone validation still accepts contradictory records | High | fixed (`917246c`) | `validate` now checks each of the review's cases: the gates' base against the run's, the contract commit between the base and the work with only the intent and the spec before it, the spec's title, price change, allowed paths and high-risk paths against the record, the destination digest, no evidence of a later round, no rule's change on a merge, `decision.md` against the digest its decision recorded, and no job or run counted twice. A consistent record written by hand still passes, as the README says. |
| 11 | Malformed commit values can still crash validation | Medium | fixed (`917246c`) | No value from the record reaches a Git command unless it is a commit id; a NUL, an option, a ref name, a number, null and a list in each of four places are tested through the `validate` command. |
| 12 | Ambiguous workflow listings can still consume a return | Medium | fixed (`aec7acc`) | Evidence that cannot be told apart is recorded as pending, so the poll does not finish, the approver does not start and no return is spent. |
| 13 | The catalog regression still rejects legitimate history growth | Medium | fixed (`e4c34ad`) | The count comparison is gone, and the whole catalog test runs on the catalog as committed and after the declared fixture; with the old assertion it fails there (14 == 13). |
| 14 | Runs without an initial destination can publish later | Medium | fixed (`f8219ce`) | A run is bound to its repository and destination only when it starts; a run without them is never published, and `finish` keeps its record local. |
| 15 | Duplicate check-run identities can conceal a failure | Low | fixed (`aec7acc`) | A check-run id listed twice makes the list malformed, and every page must report the same total. |
| 16 | The review record still overstates its regression evidence | Low | fixed (`917246c`, `86246cd`, this commit) | The malformed-value test now requires a named problem for every value that changes, except five an accepted record may hold, listed with reasons; the validator was extended until it did. A URL of origin may hold no whitespace or invisible character of any script. The triage of review 06 gets a section of corrections at its end, and report 05 a line, below. |

Part 1 of the review also found, for review 06's finding 14, that an addition of the
label the reset could not read, or events that were gone after the removal, still gave
success (claim J). The reset now fails in both cases (`8b0b543`). It still relies on
GitHub listing a new addition by the time it looks again, which the README says. Claim
C noted that the record keeps the pull request's web address; the README no longer
says that it keeps no URL.

How each fix was checked: each commit's new tests were run against the code of the
commit before it.

- `f8219ce`: 6 of 6 fail.
- `ae1a6ff`: 9 of 13 fail. The other four (an existing file, and links that loop)
  pass on the old code too: they cover behaviour next to the defect.
- `d822e42`: 5 of 7 fail. The other two (a link put in place during the stage) pass
  on the old code too.
- `aec7acc`: run with the anchor's earlier run name, since the new name is part of
  the fix, 13 of 13 record tests fail; the anchor's own stale-base case in
  `test_run.py` fails as well.
- `917246c`: in `test_records.py`, run as separate cases before they were folded into
  one test per kind, 10 of the 11 contradictions, the `decision.md` case and 5 of the
  24 malformed commits (a NUL in each of the four places, and a ref name as the gated
  commit) fail; the others were already refused. In `test_rules.py` 14 of 14 new
  cases fail, and the stricter malformed-value test fails (the first value it finds
  unnamed is an empty destination digest).
- `86246cd`: 5 of 6 fail by starting a run; the ASCII space was refused before, only
  its message changed.
- `8b0b543`: 5 of 5 fail.
- `e4c34ad` changes a test only; its old assertion fails after the declared fixture.

Part 3 of the review (finding 5's residual risk) judged the stated limit fair. Taking
the digests of the approver's files also when its agent starts and stops would narrow
the window it names; it was not built, because no sequence of digests shows what an
agent read while another process controls the same files.

## Corrections after review 08 (17 December 2026)

[Review 08](08-agent-factory-remediation-review.md) checked this triage against the
code. The text above is kept as written; these points correct it.

- The statuses were too strong. Review 08 judged three findings fixed (2, 14 and 15)
  and the other thirteen partly fixed, each with a variant the fix did not cover; its
  own findings 1 to 15 and the triage of review 08 say how each was answered.
- The README still gave the anchor's earlier run name and did not state the exception
  for closing a run over a changed contract, nor that a poll note which could not be
  removed left the earlier green usable. Fixed in `da66b8f`, `2dc2c98`, `525d7a7` and
  `16f8778`.
- `f8219ce`: of the six failures on the parent, the name with a leading line break was
  already refused; it failed on the message's quoting only.
- `aec7acc`: the 13 record tests were a selection. With the old anchor title, the
  record tests collected 15 new cases, of which 14 failed: the wrong-base title case
  already passed on the parent, and two poll cases failed at setup, because the parent
  kept the poll note elsewhere. The anchor's stale-base case failed as stated.
- `917246c`: of the ten contradictions that failed, nine records were accepted by the
  parent and one (checks of another pull request) was already refused with other
  wording; of the five malformed commits, the four NUL cases raised, and the fifth (a
  ref name as the gated commit) differed in wording only. In `test_rules.py` the new
  cases did not collect on the parent (they use a constant the fix adds); with the
  fixture's earlier value, all fourteen failed, four of them only on wording.
- The malformed-value test's `assert found` accepted any problem: 41 replacements met
  only the catch-all for an unexpected shape, and six only the evidence digest. Fixed
  in `7931a69`.
- The poll test of finding 9 removed the previous valid note before it simulated the
  failed write, so it could not see that a note which cannot be removed leaves the
  earlier green poll usable. Fixed in `2dc2c98`.
