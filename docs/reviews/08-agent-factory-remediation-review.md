# Review 08: Codex review of the remediation of review 07

- Date: 2026-12-17
- Reviewer: OpenAI Codex, as a cloud task in its web interface, in a new session, run
  once. The model and its settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `4afb5c3`: the nine local commits
  that answered the sixteen findings of [review 07](07-agent-factory-remediation-review.md)
  (`f8219ce` to `4afb5c3`), on top of `f6ce3be`, against `main` at `586c5a4`
- Brief: [`08-agent-factory-remediation-review-prompt.md`](08-agent-factory-remediation-review-prompt.md)

The brief calls this the seventh review of the factory: it is the seventh independent
review of it, numbered 08 here because 05 is the remediation report.

The nine commits were not on GitHub when the review ran. The reviewer checked that the
attached archive's embedded commit id was `4afb5c3`, cloned the attached Git bundle,
checked that the 325 archived files matched the bundle's tree, ran the factory's tests
(1,046 passed) and reviewed that clone offline, running code in disposable copies with
simulated GitHub responses and synthetic hook events. Part 1 of its output judges each
finding of review 07 again, Part 2 lists what it found, and each finding says whether
it must be fixed before the pull request is merged.

The raw output is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `/tmp/review` on `factory/phase-1-loop` at `4afb5c3cb97dc69162583415287589e2d7b86fe4`, using step 3 after verifying the archive's embedded commit ID and the self-contained Git bundle. All 325 archived files matched the corresponding bundle tree, and I examined all nine commits since `f6ce3be`. The full factory suite passed **1,046 tests in 875.50 seconds**, Ruff, formatting and mypy passed, and the local price gate found no differences across 36,980 cases. The local risk gate correctly failed without approval for 61 high-risk paths. **I request changes** because independent offline experiments still produced publication of unreviewed history, acceptance on stale evidence, acceptance with conflicting models and publication of records that the factory's own validator rejects.

## Part 1: review 07's findings

All additional experiments used disposable repositories outside the review tree, local bare Git remotes, simulated GitHub responses and synthetic hook events. The review tree remained clean.

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | partly fixed | The three newline cases now refuse publication. I also tried carriage returns, tabs, a Unicode line separator and a non-UTF-8 filename through `abort` after publication. The remote stayed unchanged. `factory/records.py:299-334`, `factory/tests/test_records.py:2678-2697`. | A Git replacement ref conceals a transient commit from the history check. The actual commit reached the remote. |
| 2 | fixed | Both the shadowing-tag and narrowed-refspec cases pass. I additionally created tags named `FETCH_HEAD`, `origin/main`, `refs/remotes/origin/main` and `refs/heads/main` together. The recorded base and initial parent were the fetched commit. `factory/records.py:863-885`, `factory/tests/test_records.py:2704-2727`. | None found for the fetched start. |
| 3 | partly fixed | Changed working specs, a changed spec restored after `end verify`, a changed diff restored after `end verify` and ordinary record commits following a changed-and-restored contract are refused. Retrying verification works. `factory/records.py:519-535,1017-1040,1295-1317`, `factory/tests/test_records.py:2762-2816`. | Closing a nonaccepted run still commits over invalid contract history. Verification output can also change its own inputs. |
| 4 | partly fixed | A pre-existing symbolic link for `decision-input.md` is replaced without touching its target. Substituting a link during approval voids the stage, including with identical contents. `factory/state.py:107-123`, `factory/records.py:352-387`, `factory/tests/test_records.py:2819-2859`. | A hard link from `decision.md` to the input lets the decision writer change the input after checking it. |
| 5 | partly fixed | The original interrupted resume preserves the previously reported model and escalates a conflicting merge. `factory/records.py:1113-1131`, `factory/tests/test_records.py:2862-2880`. | A resumed builder reporting another model just after `end build` loses that model from the decision. |
| 6 | partly fixed | The original nested aliases and link-followed-by-`..` cases are denied for all three editing tools. I also exceeded the 4,096-alias bound and obtained denial. `factory/hooks/guard.py:147-169,193-240`, `factory/tests/test_guard.py:964-1004`. | A chain leaving and re-entering the tree conceals a protected alias. An external `.env` is readable through an ordinary in-tree link. |
| 7 | partly fixed | A lone wrong base branch, wrong or missing base in the title, missing `head_branch` and a stale event base all prevent a satisfactory poll or fail the anchor. `factory/records.py:1532-1538`, `factory/tests/test_records.py:2897-2916`, `factory/tests/test_run.py:527-543`. | A newer unidentifiable anchor can be discarded in favour of an older green one. A same-SHA base retarget escapes the anchor's movement check. |
| 8 | partly fixed | Duplicate run numbers, shared run or job IDs, a changed run conclusion, missing refs on an identified PR and an empty PR list now block a finished poll. `factory/records.py:1507-1568,1689-1745`, `factory/tests/test_records.py:2919-3001`. | A nonempty malformed PR association can hide a newer failure. The returned PR number can change, and jobs are read only once. |
| 9 | partly fixed | Ordinary missing, partial and unreadable notes, corrupt active markers and isolated note-write failures prevent stale acceptance. The overlap and closed-run tests pass. `factory/state.py:139-171`, `factory/tests/test_records.py:1820-1854,3008-3046`. | Failure to remove the old note combined with an early refusal preserves a usable green poll. A leftover partial file also survives a successful retry. |
| 10 | partly fixed | I exercised all eleven supplied contradictions, the replaced decision file and the duplicate-identity cases. They are rejected. `factory/tests/test_records.py:3104-3180`, `factory/tests/test_rules.py:1310-1359`. | Equal or misplaced base commits, conflicting verification evidence, impossible returns and inconsistent poll evidence still validate. `finish` can publish a record that subsequently fails validation. |
| 11 | partly fixed | The 24 malformed commit cases, including embedded NULs and option-like values, are reported without a traceback. `factory/records.py:2260-2273`, `factory/tests/test_records.py:3183-3212`. | Malformed Unicode in another field crashes diagnostic output. Invalid UTF-8 in the intent and deeply nested JSON also raise. |
| 12 | partly fixed | A missing run number now leaves the poll unfinished, prevents approval and costs no return. `factory/rules.py:418-436`, `factory/tests/test_records.py:3049-3059`. | A completed job with no conclusion or an incomplete commit-status listing can still consume a return. |
| 13 | partly fixed | The equality assertion is gone. Both complete catalog cases pass, and reinstating the old assertion reproduces the 14-versus-13 failure. `factory/tests/test_price.py:648-676`. | A different legitimate version addition breaks the new test's fixture application. |
| 14 | fixed | Starting without origin, adding it later and attempting publication now fails. Both `finish` and a separate `abort` remained local without a GitHub call. `factory/records.py:701-725,1360-1368,2179-2187`, `factory/tests/test_records.py:2730-2750`. | None found. |
| 15 | fixed | The original contradictory integer IDs make the listing incomplete. I also repeated an ID across two pages and obtained an unfinished poll. `factory/records.py:1436-1465`, `factory/tests/test_records.py:3062-3086`. | None found. |
| 16 | partly fixed | The historical corrections are substantially supported, and the no-break-space case is refused. I reran parent-commit tests and enumerated the malformed-value replacements. `factory/tests/test_rules.py:1254-1298`, `docs/reviews/07-agent-factory-remediation-review.md:246-275`. | Some counts describe diagnostic or setup failures. The malformed-value test still accepts generic errors, and the invisible-character claim is too broad. |
| J | partly fixed | All five new reset cases pass, including missing timestamps, missing label objects and shorter event lists. `factory/tests/test_run.py:939-988`, `factory/gates/approval.py:96-113`. | An empty label object and disappearing events replaced by newer events can still produce success. |

## Part 2: findings

### 1. Git replacement refs conceal history that publication actually sends

- Severity: High
- File(s): `factory/records.py:274-323,411-438,1369-1387,2194-2203,2274-2285`
- Finding: After verification I committed `docs/temp.md`, removed it in another commit and created a local replacement graft making the removal appear to descend directly from the pre-addition commit. The history checks saw the shortened graph. `publish` succeeded, the bare remote held the original intermediate commit and its file, and the run closed accepted and passed `validate`. Running validation with `GIT_NO_REPLACE_OBJECTS=1` immediately detected `docs/temp.md`. This requires control of local Git metadata. The exact path comparison is now correct, but it operates on a history that can differ from the history transferred.
- Recommendation: Disable replacement objects consistently for every Git subprocess involved in gates, history, tree digests, validation and publication. Reject repositories using other unsupported history substitutions. Add an end-to-end regression that inspects the receiving repository's actual graph.
- Before merge: yes

### 2. A refused poll can leave the earlier green poll usable

- Severity: High
- File(s): `factory/records.py:959-972,1749-1773,1942-1943,2482-2488`, `factory/state.py:139-171,185-190`
- Finding: After a green poll and captured merge proposal, I made `factory/.work` non-writable while leaving its existing lock usable and the run folder writable. I created `factory/STOP` and called `checks`. Removal of the old note failed, the error was saved temporarily, and `opened()` exited with status 3 before the fallback poll entry was written. After removing STOP and restoring permissions, `record-decision` recorded a merge, `finish` closed accepted and `validate` passed. Removing the policy temporarily instead of creating STOP produced the same result. This exceeds the README's stated exception for inability to write either location. Separately, an orphaned partial request file kept blocking approval even after a subsequent poll reported all green.
- Recommendation: Establish a durable invalidation operation under the record lock before any early refusal, with an independent fallback that does not require opening the run through the normal policy and STOP checks. Preserve STOP's prohibition on run changes. Define the boundary before the first durable operation, and recover obsolete partial files safely under the lock. Test an existing valid note whose removal fails.
- Before merge: yes

### 3. A late builder stop permits a conflicting verifier

- Severity: High
- File(s): `factory/hooks/stage.py:144-177`, `factory/records.py:601-613,1073-1076,1113-1131`, `factory/rules.py:184-227,267-271`
- Finding: I stopped a builder reporting model A, resumed its agent ID, ended the build and then delivered its stop reporting `shared`, before running gates. The hook file contained both A and `shared` and retained the build stage ID. The recorded stage contained only A. A verifier reporting `shared` subsequently carried an accepted, published and validated run with independence recorded as `different`. No hook file or record was edited by hand. Whether this ordering occurs in practice depends on Claude Code's resume, transcript and hook-delivery behaviour.
- Recommendation: Retain model reports against their originating stage even when a stop arrives late. Reconcile them before verification, decision and acceptance, or prevent progression while a started or resumed builder has unresolved completion evidence. Test a stop arriving on both sides of `end build`.
- Before merge: yes

### 4. Record outputs can overwrite the inputs whose digests were just checked

- Severity: High
- File(s): `factory/records.py:337-363,1312-1351,1912-1924,1947-1992`
- Finding: After `end approve`, I made `decision.md` a hard link to `decision-input.md`. The stage digest still matched at entry to `record-decision`. Appending the decision changed the input permanently, and its digest no longer matched. The tool recorded a merge, published the scratch input as part of `decision.md`, closed accepted and passed validation. The corresponding hard link from `verify.md` to `round-1.diff` also allowed a passing verdict, changed the diff and carried an accepted run. A symbolic link from `verify.md` to `spec.md` caused `record-verify` itself to append to the contract and report a pass. These cases need local filesystem access and persist beyond the stage.
- Recommendation: Apply the work-file protections to record outputs. Require an absent output or an identified regular file with the expected previous contents and a single link. Read existing contents without following symbolic links, construct the new record separately and replace it atomically. Recheck the input digests before saving the result.
- Before merge: yes

### 5. Malformed workflow associations can hide a newer failed run

- Severity: High
- File(s): `factory/records.py:1507-1538,1562-1568,1616-1629,1669-1674,1715-1735`, `factory/rules.py:363-382`
- Finding: I supplied a newer failed CI run for the right branch and head containing `pull_requests: [{}]`, followed by an older successful run. The nonempty list passed the completeness test, its matching association list was empty and the newer run disappeared before ordering. The poll was green and the run closed accepted and validated. An empty `base.ref` and two conflicting associations for PR 7 also allowed green. Separately, the second read of `/pulls/7` returned number 8 with otherwise identical data and acceptance succeeded. The job endpoint was called once in a simulated green-then-red sequence, so the second workflow read establishes no job-level stability. These are canned responses. I cannot establish whether GitHub emits these inconsistencies or changes completed attempt jobs.
- Recommendation: Require well-formed positive PR numbers, nonempty refs and consistent associations before excluding a same-head candidate. Compare both live PR numbers with the expected number. Compare the selected attempt's normalized job identities and results on the second read, or establish and document an API guarantee that makes that unnecessary.
- Before merge: yes

### 6. Acceptance can publish a record that immediately fails validation

- Severity: High
- File(s): `factory/records.py:2117-2169,2194-2203,2391-2408`, `factory/tests/test_config.py:380-384`, `factory/tests/test_records.py:3167-3180`
- Finding: After a valid recorded merge I changed `Recorded: merge` to `Recorded: escalate` in `decision.md` and ran `finish`. The record closed accepted and the changed file reached the bare remote. `validate` immediately rejected the decision-file digest. `finish` checks the verification file and calls the pure record validator, leaving the additional filesystem and repository checks to a separate command. The committed-record test also calls only the pure validator. The new decision-file regression changes the file after `finish`, so it cannot detect this publication defect.
- Recommendation: Share a complete accepted-record check between closure and `validate`. Run it before committing and pushing, including the decision digest, spec metadata and repository invariants. Ensure the staged blobs agree with the checked files. Exercise mutations before `finish` and assert that the remote stays unchanged.
- Before merge: yes

### 7. Protected aliases outside the repository escape the guard

- Severity: High
- File(s): `factory/hooks/guard.py:158-169,193-217,243-251,271-280,368-417`
- Finding: I placed a dummy `.env` outside the repository and linked `docs/normal` to it. The guard denied a direct Read of the external `.env` and allowed Read through `docs/normal`. The resolved external name is discarded when collecting repository-relative names. I also linked `data/seed` to an external directory containing another link back to `docs/plain`. The guard denied the protected spelling and allowed `Edit`, `Write` and `NotebookEdit` through the ordinary target, for both existing and new files. The tree walk never discovers the external directory's inner link. These are observed guard decisions. I did not establish whether separate Claude Code permissions would stop the calls.
- Recommendation: Check the resolved basename for sensitive files before discarding external names. Refuse unresolved external alias chains, or include their relevant directories in a bounded traversal that fails closed when identity cannot be established. Add both external and re-entering alias cases.
- Before merge: yes

### 8. The contract boundary is enforced differently at build, close and validation

- Severity: High
- File(s): `factory/records.py:419-438,519-535,1002-1016,2164-2169,2290-2318`, `factory/README.md:172-186`
- Finding: I committed an in-scope `docs/before.md` after committing the spec and before `begin build`. The tool fixed the contract at that later commit. Gates, verification, publication, approval and acceptance succeeded. Full-clone validation then rejected the precontract work. A changed working intent also allowed `begin build` to issue the builder prompt. Separately, after committing and restoring the spec during a build, ordinary record commits were refused, but `abort` and an escalated `finish` created new local commits over the invalid history. The latter exception is explicit in `commit_records` and absent from the stated guarantee.
- Recommendation: Check the working and committed intent, spec and allowed precontract history before fixing the contract. Reuse those checks at publication and acceptance. Leave the closing record uncommitted when contract history is invalid, or explicitly narrow the guarantee to describe the local-only recovery exception and test it.
- Before merge: yes

### 9. Closure treats the current remote tip as proof of earlier publication

- Severity: Medium
- File(s): `factory/records.py:735-745,2194-2203`
- Finding: After a normal publication, I advanced the local and bare remote branches together by an unrelated commit changing `docs/other.txt`. `abort` then pushed its closing record on that commit. The unrelated commit was already on the remote, but the record tool extended a history it would have refused from the recorded publication point. `close` prefers `on_origin` as its history boundary without proving that it is the run's own last publication. Separately, with Git's `push.followTags=true`, `publish` also sent an unrequested annotated tag named `extra` despite its explicit branch refspec.
- Recommendation: Check closure history from the recorded verified and published commits. Treat unexpected remote movement as a reason to keep closure local. Pass `--no-follow-tags` explicitly and test the complete set of remote refs after publication.
- Before merge: yes

### 10. Full-clone validation still accepts impossible accepted records

- Severity: Medium
- File(s): `factory/rules.py:123-181,493-535,565-638,762-852`, `factory/records.py:2274-2318,2391-2408`, `factory/policy.yaml:17`
- Finding: Starting from a genuine accepted run, I independently removed or changed the verifier stage's `inputs_sha256`, inserted an opposing verdict for the same round and stage, and recorded three returns on the same proposal followed by its merge. Each passed full validation without recomputing the approval digest. The policy permits two returns. Using the tests' `rebound` helper, I also obtained successful validation with both base fields equal to the contract commit, both equal to the intent commit, a missing poll ID, a malformed poll base, scope metadata contradicting the spec and an additional failed required job alongside a green summary. Git's ancestor check permits equality. These are contradictions detectable from the record or history, within the stated consistency boundary.
- Recommendation: Require strict ordering where distinct commits are required, establish that the run begins after its base, and check the intent's unique introduction. Link each verdict to its stage's actual input digest. Enforce decision and verdict cardinality, return limits, valid poll identities and bases, exact required-result membership and consistency between gate metadata and the checked spec.
- Before merge: yes

### 11. Anchor selection can fall back to stale green evidence

- Severity: Medium
- File(s): `.github/workflows/factory-anchor.yml:15-24`, `factory/records.py:1532-1538`, `factory/gates/run.py:322-342,356-378`, `factory/gates/sources.py:358-367`
- Finding: A lone anchor with an unexpected branch or title fails closed. With a newer failed anchor naming the correct PR, head and base but lacking `head_branch`, and an older fully identifiable green anchor, the poll was green. An arbitrary title prefix ending in the three expected words also matched. Separately, I simulated a retarget from `main` to `release` at the same SHA during the anchor's API reads and obtained success. The movement checks compare commit IDs alone. The likelihood of the mixed-list case depends on GitHub's unverified listing behaviour.
- Recommendation: Include the event base ref in the trusted run name and match its complete format. Verify that ref against both live PR reads and the event. Distinguish clearly unrelated runs from potentially relevant runs with unreadable identities, leaving the latter unresolved.
- Before merge: yes

### 12. Incomplete check evidence still costs a return

- Severity: Medium
- File(s): `factory/rules.py:418-436,461-480`, `factory/records.py:933-945,1710-1714`
- Finding: I supplied a completed required job with a null conclusion. The resolver converted it to the string `None`, marked the poll finished and allowed a return. A combined-status response with `total_count: 1` and `statuses: []` also consumed one return. A failed sole anchor job whose workflow was still in progress permitted approval to begin. The missing-run-number regression covers a different path through the classifier. The first two cases depend on incomplete or inconsistent GitHub responses.
- Recommendation: Require a recognized terminal conclusion and a completed owning run before classifying a required job as a finished result. Treat incomplete status listings as pending, paginate where necessary, and assert the approval precondition and unchanged return count for every unresolved evidence class.
- Before merge: yes

### 13. The approval reset can still report success after losing a new approval

- Severity: Medium
- File(s): `factory/gates/approval.py:77-113`, `factory/gates/run.py:420-445`, `factory/tests/test_run.py:939-988`
- Finding: In full reset simulations, the deletion occurred and the job returned success when the later listing contained a timestamped `labeled` event with `label: {}` or `label: {"name": null}`. Those mappings are neither recognized additions nor counted as unclear. I also started with one old approval and returned a later listing containing a different, newer approval and its removal, with the old event missing. The final label was absent. The total list had grown and the number of recognized additions was unchanged, so the reset reported success. This depends on malformed or incomplete event delivery. The code already has enough information to detect these examples.
- Recommendation: Treat a labeled event without a valid nonempty label name as unreadable. Compare stable event identities and preserve the earlier listing's membership, including multiplicities where necessary. Identify newly observed approvals individually and fail when the two histories cannot be reconciled.
- Before merge: yes

### 14. Malformed values can still crash the validation command

- Severity: Medium
- File(s): `factory/records.py:2382-2386,2414-2418,2432-2434`, `factory/rules.py:173-178`
- Finding: A JSON-escaped lone surrogate `"\ud800"` in a required check's result or a gate's status caused `UnicodeEncodeError` when `cmd_validate` printed the problem. An invalid UTF-8 byte in `intent.md` produced `UnicodeDecodeError`. A JSON value nested 10,000 levels deep produced `RecursionError` during parsing. The malformed-commit checks work, but the command's parsing, filesystem and reporting boundaries remain exposed.
- Recommendation: Bound record size and nesting, handle decoding and recursion failures at the command boundary, and escape untrusted values in diagnostics. Add subprocess tests that require a useful field or filename, a nonzero result and no traceback.
- Before merge: yes

### 15. The approver cannot see all the identities its proposal binds

- Severity: Medium
- File(s): `factory/records.py:1861-1909,1947-1992`, `factory/README.md:207-211`
- Finding: I inspected the three files and prompt supplied to an approver in a successful run. The rendered decision input showed the verdict, gate summaries and check results, but omitted the repository, PR URL, actual published head, implementation digest and poll ID. Changing the poll after proposal correctly invalidated the decision. The internal digest therefore binds information that the approver cannot independently identify from the supplied evidence.
- Recommendation: Render the repository, PR number and URL, published head, implementation digest, poll identifier and base commit alongside the existing summaries. Test the actual rendered contents against the evidence digest's source fields.
- Before merge: yes

### 16. Invisible characters survive effective-origin URL validation

- Severity: Low
- File(s): `factory/records.py:94-101,658-692`, `factory/tests/test_records.py:2368-2387`, `docs/reviews/07-agent-factory-remediation-review.md:246`
- Finding: Unicode whitespace and the listed general categories are refused. U+034F COMBINING GRAPHEME JOINER, U+FE0F VARIATION SELECTOR-16 and U+3164 HANGUL FILLER passed the check. With a normal configured GitHub URL rewritten to a local bare destination ending in U+034F, `new` fetched and `publish` delivered the branch to that destination. Byte-for-byte destination binding continued to work. The claim about every invisible character is wider than the implemented policy.
- Recommendation: Restrict effective URLs to a deliberately supported character set, or implement and test a defined exclusion of Unicode default-ignorable characters. State the precise guarantee in the documentation.
- Before merge: no

### 17. A legitimate catalog addition breaks the new regression fixture

- Severity: Low
- File(s): `factory/tests/test_price.py:648-676`, `factory/tests/fixtures/declared-price-change.diff:44-55`
- Finding: I added an independent `Evergreen-Auto-Comprehensive` version `2026.2` with its real digest and appended the corresponding history entry. `history_problems` returned no problems and the committed-catalog parameter passed. The second parameter failed during `git apply` because the fixture assumes a particular final position in `published_rate_tables.json`. The old count defect is corrected. The new regression imposes another constraint on legitimate history growth through its setup.
- Recommendation: Construct the additional version and history entry semantically in the test, or apply the fixture to a fixed baseline and exercise the same catalog invariant separately against the current repository.
- Before merge: no

### 18. The remediation record still overstates what the regressions establish

- Severity: Low
- File(s): `docs/reviews/07-agent-factory-remediation-review.md:231-275`, `docs/reviews/06-agent-factory-remediation-review.md:270-295`, `docs/reviews/05-agent-factory-remediation.md:503-508`, `factory/tests/test_rules.py:1254-1298`, `factory/tests/test_records.py:3004-3046`, `factory/README.md:104-107,172-196`
- Finding: I reproduced the reported parent-commit failure totals for `f8219ce` (6/6), `ae1a6ff` (9/13), `d822e42` (5/7) and `8b0b543` (5/5). For `86246cd`, five cases started a run and the ASCII case failed on wording alone. For `f8219ce`, the leading-newline basename was already blocked and failed on quoting. For `aec7acc`, restoring the ordinary fixture's old anchor title collected 15 new record cases, of which 14 failed. The wrong-base-title case already passed and two poll cases failed at `note.unlink()` because the parent used another location. The stale-base anchor test failed as reported. I could not reproduce the stated 13/13 as the complete collected set. For `917246c`, ten of eleven contradiction assertions failed, but nine bad records were actually accepted and the other PR was already rejected with different wording. The decision-file case failed. Four malformed commits raised on NUL and the fifth failure was diagnostic wording for `HEAD`. The rules tests initially failed collection on the missing `TIME_SOURCES` constant. With the earlier fixture value restored, all fourteen assertions failed, including four earlier refusals with different diagnostics. The stricter malformed-value test fails on the old code, but its current `assert found` permits unrelated messages. Of 1,512 replacements, 41 produced only a generic unexpected-shape error and six only an evidence-digest error. The poll test deletes the previous valid note before simulating its failed replacement, masking finding 2. I confirmed review 06's corrected 13/4 split, the nine signature errors among `dbabf7e`'s eleven failures, seven of eight contradictions accepted with a compatible call, the earlier malformed-value gap and all fourteen `936f904` record tests failing on the old jobs endpoint. Report 05's correction about the old count assertion is accurate. The current README still describes the earlier anchor title and omits the closing and poll exceptions.
- Recommendation: Record the exact parent-test selectors and fixture adaptations. Separate behavioural failures, diagnostic differences and setup failures. Require mutation-specific diagnostics where a named problem is claimed. Correct the outstanding statuses and guarantees while retaining the historical reviews verbatim.
- Before merge: yes

## Part 3: finding 7's residual risk

The partly fixed assessment is fair, although it understates the mixed-list case. If GitHub consistently supplies a different `head_branch` or omits the expected `display_title`, the anchor is missing, the poll remains unfinished and approval cannot start. If an older recognizable success coexists with a newer unrecognizable candidate, the current selection can still succeed. The simplest way to remove the `head_branch` dependency is to put the event's base ref alongside the PR number, head SHA and base SHA in the trusted workflow's run name, verify that ref in the anchor itself and match the complete title. This retains a dependency on GitHub exposing the run name as `display_title`, which requires a live check. I would not require the target workflow's reported `head_sha` to equal the PR base without first establishing its semantics.

## Claims

| Claim | Verdict | Evidence |
|---|---|---|
| A | does not hold | Nonaccepted closure extends changed-and-restored contract history, and verification output can alter its checked inputs (`factory/records.py:519-535,1312-1351`). |
| B | does not hold | A replacement graph concealed a transferred commit, and closure can adopt an unverified remote tip as its boundary (`factory/records.py:299-323,2194-2203`). |
| C | holds | The normal fetched start uses an explicit protected-branch refspec and cross-checks `FETCH_HEAD`, while explicit alternative starts are classified separately (`factory/records.py:863-885`). |
| D | does not hold | An unsuccessful note removal followed by an early STOP or policy refusal leaves the preceding green poll usable (`factory/records.py:1749-1773`). |
| E | does not hold | Unreadable associations can hide newer failures, jobs lack a second read and incomplete results can consume returns (`factory/records.py:1507-1538,1616-1629,1715-1735`, `factory/rules.py:418-476`). |
| F | does not hold | External sensitive targets and protected aliases through external directories escape the guard's collected spellings (`factory/hooks/guard.py:158-169,193-217`). |
| G | does not hold | A builder model reported after stage closure is absent from the independence decision despite remaining in the hook record (`factory/hooks/stage.py:157-177`, `factory/records.py:1113-1131`). |
| H | does not hold | Contradictory accepted stages, returns, bases and checks validate, and malformed Unicode can crash reporting (`factory/rules.py:565-638,762-852`, `factory/records.py:2290-2308,2432-2434`). |
| I | does not hold | Appending through a hard-linked decision output changes the approver's input after its digest comparison, and the rendered evidence omits several bound identities (`factory/records.py:1861-1924,1947-1992`). |
| J | does not hold | Unreadable label names and substitution of earlier events with later ones can escape both reset checks (`factory/gates/approval.py:96-113`, `factory/gates/run.py:420-445`). |
| K | does not hold | Several invisible Unicode characters survive effective URL validation, including U+034F in a destination successfully fetched and pushed (`factory/records.py:94-101,658-692`). |
| L | does not hold | The earlier corrections are substantially supported, but current guarantees, the named-problem assertion and the parent-test accounting remain overstated (`docs/reviews/07-agent-factory-remediation-review.md:231-275`, `factory/tests/test_rules.py:1287-1298`). |

## Remaining risks after merge

- **Bootstrap trust.** PR 1 executes its own proposed gate code and policy. The trusted anchor is unavailable until the base branch contains it. Adding `human-approved` does not supply an independent assessment of that code.
- **Live GitHub behaviour.** The workflow source and checkout, token permissions, step-output isolation, event ordering and completeness, label removal semantics and Actions response identities still require a controlled live exercise.
- **Live Claude Code behaviour.** Resume identity, stop delivery, transcript layout and reported model identities remain unverified. The local stage files and digests provide consistency evidence within their documented observation limits.
- **Human approval and final head.** The owner and agent share an identity, `main` lacks branch protection and label checks are not atomic with merging. The owner must inspect the final head after `finish`, wait for its checks and verify that the label and base are still current.
- **CI duration.** The local serial suite took 14 minutes 35 seconds against a 15-minute workflow job limit that also includes installation, linting and type checking (`.github/workflows/factory-gates.yml:46-69`). Actual runner performance remains unknown.
- **Deferred work.** The effective-URL character policy and catalog fixture resilience can follow in a later pull request. Neither removes the need to resolve the acceptance and publication defects first.

**Request changes before pushing or merging `4afb5c3`.**

---

## Triage

Every finding was checked against the code before it was classified; none was rejected.
Status values: **fixed** (with a regression test that fails without the fix, commit
noted), **partly fixed** (the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason here) and **not
changed** (with the reason). Result: 17 fixed, 1 partly fixed, 0 not changed, 0
rejected. All sixteen findings marked "Before merge: yes" (1 to 15 and 18) were worked
on, and so were the two marked "no" (16 and 17).

The fixes were written by the same coding agent that wrote the code under review, on
17 December 2026, and nobody else has reviewed them. Nothing of the factory has run for
real: no factory run, no live Claude Code session and no live GitHub workflow of the
factory. The tests use canned GitHub answers, synthetic hook events, disposable
repositories and local bare remotes.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | Git replacement refs conceal history that publication actually sends | High | fixed (`46b2856`) | Every Git command of the factory (gates, history, digests, validation, publication) runs with `GIT_NO_REPLACE_OBJECTS=1` and an empty grafts file, so the history it checks is the history a push sends. A shallow clone is refused as incomplete history. The review's replacement graft and a grafts file are tests; in both, nothing reaches the receiving repository. |
| 2 | A refused poll can leave the earlier green poll usable | High | fixed (`2dc2c98`) | When the old request note cannot be removed, the new one is written over it in place; when even that fails, the run's own record gets a "being read" entry before the stop file or a missing policy can refuse the command. A partial note left by an interrupted poll is cleared by the next poll. Left, as before and stated: a `checks` that can write neither the note nor the record. |
| 3 | A late builder stop permits a conflicting verifier | High | fixed (`2dc2c98`) | A model a resumed builder reports after its stage ended is added to that stage the next time the run is opened and at closing, and withdraws an acceptance that a conflicting verifier carried. Both orders of the stop around `end build` are tested. That Claude Code sends these events this way is not verified. |
| 4 | Record outputs can overwrite the inputs whose digests were just checked | High | fixed (`2dc2c98`) | `verify.md` and `decision.md` are appended to only as ordinary files with one link; a symbolic or hard link to an input is refused, and the inputs' digests are checked again after the record is written. The review's three cases are tests. |
| 5 | Malformed workflow associations can hide a newer failed run | High | fixed (`da66b8f`) | A `pull_request` run is left out only when every pull request it lists is a well-formed object with a whole number and this one is not among them, or is named once with both refs readable and another base. Anything else leaves the workflow unresolved. Both reads of the pull request must give its number; the selected attempt's jobs are read twice and must agree. Against canned answers only. |
| 6 | Acceptance can publish a record that immediately fails validation | High | fixed (`46b2856`) | `finish` holds an accepted record to everything `validate` checks, the Git history included, before it commits it; a record that would not validate is withdrawn, never committed or pushed as accepted. A record commit is refused when Git would store other bytes than the files the record's digests are of. |
| 7 | Protected aliases outside the repository escape the guard | High | partly fixed (`09f091c`) | The guard follows links that leave the tree: it walks each folder outside that a link leads to, once and without following links, and names the links it finds there through the outer link, so a chain that leaves and re-enters the tree is seen. A link to a `.env` file outside the tree is an `.env` file. Past 10,000 entries, or for a folder it cannot read, the call is denied. Partly: a hard link to a `.env` file outside the tree is not recognised (its inode is not known without walking the whole file system); the README states it. The guard remains a best-effort rule. |
| 8 | The contract boundary is enforced differently at build, close and validation | High | fixed (`46b2856`, `16f8778`) | `begin build` fixes the contract only when the commits after the base hold the intent and the spec alone and the intent is the same in HEAD, the index and the working tree; publication and acceptance check the same history. The one commit made over a changed contract is the final record of a run that is not accepted, so that it can close; it is never pushed. That exception is now stated in the README, and tested. |
| 9 | Closure treats the current remote tip as proof of earlier publication | Medium | fixed (`46b2856`) | The publication is recorded before its push; the closing push goes only on top of that commit, with the branch on origin still at it, the verified work, and an intact contract history. Otherwise the final record stays local. Every push passes `--no-follow-tags`; the test with `push.followTags=true` checks every ref of the receiving repository. |
| 10 | Full-clone validation still accepts impossible accepted records | Medium | fixed (`7e8f0f3`) | An eligible verdict must name its own verify stage's input digest; one verdict per verify stage and one decision per approve stage; at most one return per round, none in or after the last decision's round, and no more than the policy allows; the accepted poll has the tool's id and a base commit; the scope gate judged the run's own spec; a job recorded as required is one the policy requires. In a full clone the base comes strictly before the contract, does not already hold the intent, and exactly one commit between them added it. A consistent record written by hand still passes, as the README says. |
| 11 | Anchor selection can fall back to stale green evidence | Medium | fixed (`da66b8f`) | As Part 3 proposed: the anchor's run name now carries the pull request, its head, its base branch and its base commit; the anchor checks the base branch itself and fails when it changed since its event; a poll counts an anchor run only when the whole name reads as this one, and a newer run that may be this one but cannot be read as it leaves the workflow unresolved instead of being passed over. It still rests on GitHub listing the run name as `display_title`, which only a live run will show; the README lists it among the assumptions. |
| 12 | Incomplete check evidence still costs a return | Medium | fixed (`da66b8f`) | A job or check run without a conclusion GitHub's API defines, a required job whose run has not ended (a failed one included), commit statuses that cannot all be read (they are now read page by page) or that disagree with their combined state leave the poll unfinished, which neither starts the approver nor costs a return. |
| 13 | The approval reset can still report success after losing a new approval | Medium | fixed (`3d943d9`) | A `labeled` event without a non-empty label name is unreadable. The reset tells events apart by GitHub's event id (by their whole content where one has none) and fails when an event listed before the removal is missing after it, so a new approval cannot stand in for an old one that went missing. It still relies on GitHub listing every label event promptly, which the README says. |
| 14 | Malformed values can still crash the validation command | Medium | fixed (`01bfbe5`) | `validate` reads a `run.json` of at most 2,000,000 bytes, as UTF-8 text nested at most 64 levels deep, and the intent as UTF-8 text; each failure is a problem that names the file. A check that raises reports the folder, and every printed diagnostic escapes what is not printable. The review's four cases and three more are subprocess tests. |
| 15 | The approver cannot see all the identities its proposal binds | Medium | fixed (`2dc2c98`) | The approver's input shows the repository, the pull request, the published commit, the base, the implementation digest, the gated commit and the poll; the test looks for each of those values, as the record holds them, in the rendered file. |
| 16 | Invisible characters survive effective-origin URL validation | Low | fixed (`7bda7f7`) | A URL of origin may hold printable ASCII without the space and nothing else; another character can be percent-encoded. U+034F, U+FE0F, U+3164 and an accented letter are tests. |
| 17 | A legitimate catalog addition breaks the new regression fixture | Low | fixed (`2eaf1da`) | The catalog tests build a new version from the files (the rate table and the history entry) instead of applying a diff that assumes a position in the history file; a test adds another legitimate version first. |
| 18 | The remediation record still overstates what the regressions establish | Low | fixed (`7931a69`, `525d7a7`, this commit) | The malformed-value test now requires a problem of its own for every value it changes: not the catch-all alone and, unless the value replaced is an evidence digest, not the digest messages alone; the validator names the 47 values that met only those. Whether the problem names the very field is not checked, and the test says so. The README states this round's guarantees, including the closing and poll exceptions and the anchor's run name. Below, each commit's parent run is classified; the record of review 07 gets a section of corrections at its end. |

How each fix was checked: each commit's new tests were run against the code of the
commit before it (the "parent"), and each failure is classified as **behavioural**
(the defect happens on the parent), **diagnostic** (the parent refused too, with other
wording) or **setup** (the test cannot run on the parent, for example because it uses
a name the fix adds).

- `46b2856` (findings 1, 6, 8, 9), selector `-k r08` in `test_records.py`, 9 cases:
  7 behavioural (the replacement graft was published; an accepted record that would
  not validate was closed and pushed; a commit with other bytes than the digests was
  made; `begin build` gave the builder its prompt after an in-scope commit before the
  build and after a changed intent; the closing record was pushed on a branch moved on
  origin; a tag followed the push). One refused for another reason: with a grafts file
  the parent's push failed outright, so it published nothing either. One diagnostic:
  closing over a changed contract, the parent kept the record local too, giving
  another reason.
- `2dc2c98` (findings 2, 3, 4, 15), selector `-k "r08_2 or r08_3 or r08_4 or r08_15"`,
  10 of 10 fail, all behavioural: the earlier note still named the green poll (with a
  stop file, and with no policy), nothing recorded the refused poll when the note could
  not be written, a partial note survived an all-green poll, the late model was not in
  the stage and the run closed accepted (both orders), the three link cases wrote
  through the link, and the identities were not shown.
- `3d943d9` (finding 13), selector `-k r08_13` in `test_run.py`: 4 of 5 cases
  behavioural (the reset deleted the label and exited 0 for a label `{}`, a null name,
  an empty name, and a new approval in place of the old one). The fifth, an event
  listed twice and then once, was already refused by the earlier length comparison and
  is kept as a guard; the positive control passes on both.
- `da66b8f` (findings 5, 11, 12), selector `-k "r08_5 or r08_12 or r08_11"` in
  `test_records.py` and `test_run.py`, with the test's stand-in anchor title and status
  path set back to the parent's formats, since both are part of the fix: 13 of 14
  fail, all behavioural (four malformed associations, a second pull-request read
  giving number 8, and jobs that changed between reads all gave a finished green poll;
  five kinds of unresolved evidence and the paged statuses gave a finished failure, or
  no green, that let a return be spent; the anchor passed after a retarget at the same
  base commit). The control, a newer run of another pull request, passes on both.
- `09f091c` (finding 7), selector `-k r08_7` in `test_guard.py`: 8 fail; 7 behavioural
  (a read through a link to an outside `.env`, and six edits through a link back from
  outside a protected folder); the bound test is setup (the parent has no bound).
- `2eaf1da` (finding 17) changes tests only: the new test fails at `git apply` with the
  old setup and passes with the new one.
- `7e8f0f3` (finding 10), selector `-k r08_10` in `test_rules.py` and
  `test_records.py`: 8 of 9 record cases behavioural (accepted with no problem), the
  returns-per-policy case setup (the parameter is new), and the full-clone base case
  behavioural (`validate` said the record was well-formed).
- `01bfbe5` (finding 14), selector `-k r08_14`, 7 cases: the review's four raise on the
  parent (two `UnicodeEncodeError`, one `UnicodeDecodeError`, one `RecursionError`);
  a value nested one level too deep validated (behavioural, a new bound); a record over
  the size bound and a record that is not UTF-8 were refused as "not JSON"
  (diagnostic).
- `7bda7f7` (finding 16), selector `-k r08_16`: 4 of 4 behavioural (the run started).
- `7931a69` (finding 18): the stricter malformed-value test fails on the parent at the
  first value met only by the evidence digest (`checks[0].missing` as `null`). A
  census of the replacements that change a value, before and after: 41 met only the
  catch-all and 6 only the evidence digest before, none after (the review counted
  1,512 replacements; 1,577 now, because the fixture gained fields).

Changes to existing tests, none of them made to let a test pass:

- `da66b8f`: four commit-status cases in `test_rules.py` move from failed to pending
  (still not green), because finding 12 asks that evidence that cannot be read is
  unresolved, not a failure; in `test_r07_7`, an anchor listed under another branch and
  an unreadable title are held as pending instead of missing. The stand-in anchor
  titles use the new run name, and the anchor fixtures carry the base branch, as
  GitHub's events do.
- `7e8f0f3`, `7931a69`: the accepted record of `test_rules.py` gets the fields the
  record tool writes (the scope gate's data, the verify input digest, the poll's id and
  base, the spec's allowed paths), and a minimal judged poll gets the four lists the
  tool writes; the cases still test what they tested.
- `e50ae23`: the factory test job's limit goes from 15 to 30 minutes. The review timed
  the suite at 14 minutes 35 seconds on its machine; on GitHub's runner the job took
  3 minutes 48 seconds on 16 December 2026.

Part 3 of the review (finding 7 of review 07) proposed carrying the base branch in the
anchor's run name and checking it in the anchor itself; that is what `da66b8f` built.

## Corrections after review 09 (17 December 2026)

[Review 09](09-agent-factory-remediation-review.md) checked this triage against the
code. The text above is kept as written; these points correct it.

- The statuses were too strong. Review 09 judged one finding fixed (4) and the other
  seventeen partly fixed, each with a variant the fix did not cover; its own findings
  1 to 18 and the triage of review 09 say how each was answered.
- `01bfbe5`: the literal selector gives seven failures on the parent, but two of them
  are setup failures (`AttributeError`: the parent has neither `MAX_RECORD_DEPTH` nor
  `MAX_RECORD_BYTES`). The classification above was made with those two bounds written
  into the tests as numbers, and that adaptation was not stated.
- `01bfbe5`: the case of a record over the size bound wrote spaces only, which is not
  JSON, so the parent refused it as "not JSON" and the case said nothing about a size
  bound. The case now writes a valid record over the bound (`32a5a67`). Run against the
  record tool of the commit before `01bfbe5`, with the bound written as a number,
  `validate` reported that record well-formed: behavioural.
- `7931a69`: the census counted 1,611 replacements at `af9b2d9`, of which 1,590 change
  a value and 1,577 are held to a problem of their own (the other 13 put a value an
  accepted record may hold in that place). "1,577 replacements that change a value"
  named the last number for the second.
- The README and this triage gave guarantees that review 09 showed were too broad: an
  accepted record could be published without a record file an ignore rule left out, or
  larger than `validate` reads; a closing command could create the branch on origin;
  the poll fallback needed the policy; a shallow clone validated with status 0. The
  README now states what the fixes for review 09 do, and its Limits say what they do
  not.
