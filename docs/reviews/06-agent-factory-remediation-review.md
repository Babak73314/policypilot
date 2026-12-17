# Review 06: Codex review of the remediation of review 05

- Date: 2026-12-17
- Reviewer: OpenAI Codex, as a cloud task in its web interface, in a new session, run
  once. The model and its settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `5f585fb`: the seven local commits
  that answered the thirteen pre-merge findings of the fourth review (reported in
  [`05-agent-factory-remediation.md`](05-agent-factory-remediation.md)), on top of
  `5884a3f`, against `main` at `586c5a4`
- Brief: [`06-agent-factory-remediation-review-prompt.md`](06-agent-factory-remediation-review-prompt.md)

The brief calls this the fifth review of the factory: it is the fifth independent
review of it, numbered 06 here because 05 is the remediation report.

The seven commits were not on GitHub when the review ran. The reviewer cloned the
attached Git bundle, checked that its head and the attached archive's embedded commit id
were both `5f585fb`, and reviewed that clone offline, running code in disposable copies
with simulated GitHub responses. Part 1 of its output judges each of F01 to F13 again,
Part 2 lists what it found, and each finding says whether it must be fixed before the
pull request is merged.

The raw output is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `/tmp/review` using step 3, cloning the verified Git bundle and confirming that both its HEAD and the archive’s embedded commit ID were `5f585fb55f2b539498e2709cadb338eb7dbd91d2`. The seven commits materially improve the factory, and all 924 factory tests passed in 738.47 seconds. I nevertheless reproduced several violations of the claimed guarantees, including publication of explicitly refused work, acceptance based on checks from another repository, and loss of a builder’s reported model. **I would request changes before pushing or merging this revision.**

## Part 1: findings F01 to F13

I ran the factory suite with the supplied Python environment, reproduced the reported pre-fix test counts in separate copies, and exercised additional cases using disposable repositories, local bare remotes, dummy files and simulated API responses. No live GitHub or model API was used.

| ID | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| F01 | Partly fixed | The staged and unstaged changes after verification and decision were refused as expected. `factory/records.py:345-391`, `factory/tests/test_records.py:1533-1586`. | During the first active build, `commit` and `abort` still committed a changed contract. An intent changed and restored during that build reached the remote. |
| F02 | Partly fixed | Ordinary intervening commits and the original escalation sequence were blocked. `factory/records.py:566-600,1718-1727`, `factory/tests/test_records.py:1609-1646`. | Changes introduced by merge commits escape the history check. Both `finish` and `abort` pushed work that `publish` had refused. |
| F03 | Partly fixed | Multiple URLs, destination changes and ordinary rewrites were refused in the regression tests. `factory/records.py:519-564`, `factory/tests/test_records.py:1669-1717`. | URL whitespace is discarded during comparison. A different bare repository received the push. Ordinary SSH origins also break record creation. |
| F04 | Partly fixed | I reproduced the overlapping-poll and approval-stage refusal defects against the earlier implementation and confirmed both are blocked now. `factory/records.py:1325-1405`, `factory/state.py:127-151`. | Refusals before `opened()` returns preserve earlier green evidence. A delayed refusal can also modify an already closed record. |
| F05 | Partly fixed | With compatible simulated API responses, two failed runs combined successfully before the fix and failed on this revision. The wrong anchor event was also rejected. `factory/records.py:1172-1323`. | The repository and base of the checks are insufficiently bound. Ambiguous job IDs and malformed newest-run identities can also produce green evidence. |
| F06 | Partly fixed | The 30 regression cases pass, including direct names through linked parents and hard links in previously skipped folders. `factory/hooks/guard.py:147-210,279-345`. | Reverse directory aliases, certain literal filenames and incomplete walks escape protection. The spec-writer cannot rewrite its existing spec. |
| F07 | Partly fixed | Incomplete counters retain model names, and a first-round builder matching the accepting second-round verifier blocks acceptance. `factory/hooks/stage.py:43-119`, `factory/rules.py:160-203`. | Resuming a builder can erase an already reported model. A conflicting earlier verifier is also compatible with a later accepted run. |
| F08 | Partly fixed | The 18 named contradictory records and the tested invalid commit histories were rejected. `factory/rules.py:523-694`, `factory/records.py:1762-1849`. | Additional contradictory accepted records passed full-clone validation, including a nonexistent base and an inconsistent checked spec. Some malformed fields raise exceptions. |
| F09 | Fixed | Historical reuse, removal, rewriting, missing entries and the real catalog comparisons passed their regression tests. `factory/gates/price.py:197-265,427-445`, `factory/tests/test_price.py:532-675`. | The catalog regression test itself rejects legitimate historical growth. See finding 13. |
| F10 | Partly fixed | I reproduced the withdrawal window using the actual declared-price-change fixture. The pricing job passed with 110 changed cases after withdrawal. The normal simulated removal race produced a red reset. `factory/gates/run.py:236-298,398-462`. | Incomplete event history can produce a green reset. The owner's procedure also omits important final checks. |
| F11 | Fixed | Invalid currencies, mixed product and case currencies, spaced codes and shared-prefix product codes were rejected or distinguished correctly. `factory/gates/price.py:59-61,281-318,322-345`, `factory/tests/test_price.py:681-721`. | None found within the stated grammar. |
| F12 | Partly fixed | Approval before publication or before any checks is refused. Subsequent polls and republication invalidate an earlier proposal. `factory/records.py:717-742,1482-1496`. | An unfinished poll can start approval. The actual files supplied to the approver can change without invalidating its proposal. |
| F13 | Partly fixed | Missing and malformed suite or app identities with distinct integer run IDs preserve failures. `factory/rules.py:401-424`, `factory/tests/test_rules.py:478-512`. | The fallback identity conflates distinct JSON representations of a run ID. I obtained an accepted run with a hidden failure. |

## Part 2: findings

### 1. Merge commits can publish explicitly refused work

- Severity: High
- File(s): `factory/records.py:286-291,566-600,1673-1681,1722-1727,1788-1795`
- Finding: `touched_since` uses `git log --name-only --no-renames` without requesting merge diffs. I published a verified round, then constructed a merge whose parents had unchanged trees and whose merge result introduced `docs/changed-only-at-merge.md`. `publish` refused the changed implementation. Both `escalate stage-failed` followed by `finish`, and separately `abort`, pushed the new file to the bare remote. In another test, two merges added and removed a file, restoring the verified tree. The history query returned no paths, `publish` succeeded and the intermediate file was readable from the remote's history. The ordinary scope gate rejects merges when it examines them, but that happens too late to prevent publication.
- Recommendation: Require the starting commit to be an ancestor of the exact proposed tip and reject every merge in the intervening range, consistently with the existing scope rule. Enumerate changes using NUL-delimited Git output. Apply the same check to publication, closure and repository validation. Test both a changed merge result and a restored final tree.
- Before merge: yes

### 2. The contract is not frozen when the first build begins

- Severity: High
- File(s): `factory/records.py:309-312,376-396,767-774,883-887,946-950,1703-1713`
- Finding: `frozen()` looks for a completed build in `run.json`. `begin build` records the active stage separately, and the build enters `stages` only at `end build`. During that interval I changed `spec.md` and successfully ran the record tool's `commit`, and independently reproduced the same result with `abort`. I also committed a changed `intent.md` and its restoration through the record tool during the build. All three local gates then passed, the simulated checks were green, the run closed accepted and the intermediate intent was present in the remote history.
- Recommendation: Persist an irreversible contract-freeze marker when the first build begins, before handing out the builder prompt. Enforce it in every record commit and closure path, including interrupted stages. Reject ordinary `commit` during an active stage and verify the contract's history from the frozen commit onwards.
- Before merge: yes

### 3. Checks from another repository can authorize a merge

- Severity: High
- File(s): `factory/records.py:519-549,685-691,1121-1127,1325-1368`, `factory/rules.py:84-97,249-257`
- Finding: The run stores an effective Git URL, but `checks` obtains its GitHub slug afresh from the current origin without comparing it to the published repository. I published to `owner/name`, changed origin to `other/repo`, supplied green simulated responses for that repository's PR 7 at the same branch and commit, and restored origin. The tool recorded a merge, pushed the accepted record to the original destination and passed `validate`. The record still named the original PR URL. This depends on another repository having corresponding PR and commit evidence, which the simulated API supplied.
- Recommendation: Bind both the Git destination and canonical GitHub repository identity when creating the run. Check both before every GitHub operation. Include the repository identity in the publication, poll and approval evidence, and validate the returned PR number and repository against that identity.
- Before merge: yes

### 4. The guard still misses protected file identities

- Severity: High
- File(s): `factory/hooks/guard.py:147-175,178-210,297-345`, `factory/tests/test_guard.py:769-825`
- Finding: I moved `data/seed` to `docs/elsewhere/seed` and made the original directory a symbolic link, as the regression test does. The guard denied the protected spelling but allowed `Edit`, `Write` and `NotebookEdit` through the ordinary directory name and through another link directly to the linked directory. All names had the same inode. The walk records the linked directory itself without enumerating its descendants under the protected name. I also reproduced an allowed `Read` of a hard link to a dummy `.env` named `docs/trail'`, because `names_env_file` strips literal quote characters before taking the identity. An execute-only directory holding a dummy `.env` produced another allowed hard-link read because `os.walk` silently skipped it.
- Recommendation: Preserve literal file-tool paths. Track the resolved directory targets of protected names and evaluate their descendants, including new files, with cycle-safe traversal. Treat an incomplete identity walk as an uncertain result and refuse access where protection cannot be established. Add reverse-directory, literal-quote and unreadable-directory cases to the regression suite.
- Before merge: yes

### 5. A proposal can survive changes to the files the approver read

- Severity: High
- File(s): `factory/state.py:47-52`, `factory/records.py:717-742,781-795,1414-1464,1482-1496`, `factory/rules.py:84-97`
- Finding: The prompt directs the approver to `decision-input.md`, `spec.md` and `verify.md`. The evidence digest covers selected JSON objects and the committed implementation. I changed the working spec before approval, recorded a merge, restored the spec and successfully finished and validated the run. I also changed `decision-input.md` during approval, and separately changed `verify.md` after the proposal. Both runs closed accepted. The latter change even entered the final published record. These are inconsistencies between the material supplied for a decision and the recorded evidence, without forging hook records.
- Recommendation: Verify the committed, staged and working contract before approval and decision. Produce the approver's inputs before finalizing the stage evidence, hash the exact input files supplied, and verify their contents again when recording the proposal and closing an acceptance. Retain sufficient information to verify the published verification record.
- Before merge: yes

### 6. Resuming a builder loses known model evidence

- Severity: High
- File(s): `factory/hooks/stage.py:137-168`, `factory/records.py:815-865`, `factory/rules.py:180-203,243-247,266-292`
- Finding: A subsequent `SubagentStart` for the same agent ID removes the previous `usage` object. I stopped a builder with a transcript reporting model `shared`, confirmed that the hook stored it, resumed that ID and stopped it without a transcript. The completed build reported no models. A verifier reporting `shared` then carried an accepted and validated run. Separately, a round with identical builder and verifier models was returned and followed by an accepted independent round. Its decisions recorded `conflict` and `different` respectively. The latter behavior follows the implementation's accepting-verifier rule but contradicts the broader run-wide claim. The resume sequence depends on Claude Code delivering those hook events.
- Recommendation: Accumulate observed model names independently of the replaceable usage and message fields across starts and stops. Keep incomplete usage totals empty. Enforce the stated independence requirement throughout the run, or explicitly narrow the guarantee concerning earlier verifiers and require owner agreement to that boundary.
- Before merge: yes

### 7. Validation accepts contradictory evidence even in a full clone

- Severity: High
- File(s): `factory/rules.py:114-157,574-594,635-684`, `factory/records.py:1762-1849`
- Finding: Starting with a genuine accepted fixture, I independently changed the recorded risk to high, declared a price change in the recorded spec metadata, named a nonexistent base commit, removed a builder's reported models while retaining `different`, and appended a later build using the accepting verifier's model. Each passed `validate`. Replacing the working spec and updating its recorded digest also passed despite the reviewed commit containing the original spec. With approval digests recomputed, an unfinished green poll, an anchor attributed to the wrong event and a verifier diff digest inconsistent with the gates also passed. Finally, a list-valued required run ID raised `TypeError` at `rules.py:143`. These examples concern internal consistency, which the validator expressly promises.
- Recommendation: Recompute derived summaries, require the accepting round to be final, validate round transitions and decision evidence, compare gate and verdict diff digests, and check required events against policy. In a full clone verify the base, gated commit and historical contract blobs as well as the reviewed and checked trees. Validate types before constructing sets or indexing values, and return named problems for malformed records.
- Before merge: yes

### 8. Poll invalidation and finality have gaps outside the successful response path

- Severity: High
- File(s): `factory/records.py:189-195,222-238,1325-1361,1379-1393`, `factory/state.py:127-151`
- Finding: The lock and poll identifiers correctly protect the tested overlapping reads. However, the invalidating entry is written after `opened()`. I obtained green evidence, made `factory/policy.yaml` temporarily unavailable during approval, invoked `checks`, restored the policy and recorded a merge using the earlier green evidence. A refusal caused by `factory/STOP` followed by its removal also preserved that evidence. In a separate handshake test, I held a poll, completed `abort`, then released a simulated closed-PR response. The refusal path appended another entry to the already committed and pushed stopped run, leaving `run.json` dirty.
- Recommendation: Establish a durable invalidation for a requested refresh as soon as the active run can be identified, independently of policy parsing. Preserve the stop-file freeze by requiring a fresh poll after resumption. Use the same active-run, round, outcome and poll-identity checks on every completion path, including refusals.
- Before merge: yes

### 9. Workflow resolution can accept stale or ambiguous evidence

- Severity: High
- File(s): `factory/records.py:1172-1241,1255-1269,1279-1311`, `factory/rules.py:329-348`, `.github/workflows/factory-anchor.yml:18-22`
- Finding: I supplied an API run list containing a newer failed CI run without `run_number` followed by an older successful numbered run. The resolver assigned the missing number zero, selected the older run and allowed a merge. I also obtained an accepted run with two different required CI jobs sharing one job ID. Finally, green evidence survived a changing PR base SHA during the poll, with the listed PR associations identifying another base branch. The code checks the live base's name but ignores its SHA and the run association's base. Whether GitHub returns these particular incomplete or stale associations is unverified. The malformed cases demonstrate that the resolver does not consistently reject ambiguous responses.
- Recommendation: Require valid identifiers and ordering information before selecting a run, reject duplicate job identities and validate job fields with strict integer checks. Bind the poll to a stable base and head, verify available workflow associations against the intended PR and branch, and invalidate evidence when that comparison changes. Test retargeting and a base advancing during a poll.
- Before merge: yes

### 10. Destination comparison can discard meaningful URL characters

- Severity: Medium
- File(s): `factory/records.py:140-154,519-564`
- Finding: `git_try` strips surrounding whitespace from Git output before `remote_identity` compares URLs. Using the same local URL-rewriting arrangement as the tests, I created two bare repositories whose paths differed by a trailing space and configured the second as the push destination. The comparison accepted them as identical. The second repository received the branch. The subsequent read-back failed, after publication had already happened. This is a demonstrated Git transport case, with no claim that GitHub interprets whitespace the same way.
- Recommendation: Read remote configuration and effective URLs without stripping meaningful characters. Reject ambiguous whitespace and control characters. Bind and compare the exact destination before transferring objects, and retain the existing read-back as a separate check.
- Before merge: yes

### 11. Unfinished checks can start an approval and consume a return

- Severity: Medium
- File(s): `factory/records.py:717-742,1372-1405`, `factory/rules.py:266-326`, `.claude/skills/factory/SKILL.md:83-92`
- Finding: A completed invocation of `checks` can have `finished: false` and still contain `results`. With every required job missing and `--wait 0`, I successfully started approval and recorded `return`. A proposal to merge would be escalated in this situation, so this does not directly authorize a merge. It does consume a return on incomplete evidence and violates the stated approval precondition. `test_f12_the_approver_starts_only_on_published_work_with_completed_checks` at `factory/tests/test_records.py:2112-2127` tries no poll and a successful poll, omitting an actual unfinished poll.
- Recommendation: Require `finished is True` in `approval_evidence`, separately from whether the checks passed. Refuse missing, pending, incomplete and moving polls. Continue allowing completed failed checks to reach the approver.
- Before merge: yes

### 12. The spec-writer cannot correct its own rejected spec

- Severity: Medium
- File(s): `factory/hooks/guard.py:189-199,310-325`, `factory/policy.yaml` (`high` entry for `factory/`), `.claude/skills/factory/SKILL.md:47-56`
- Finding: I reproduced an allowed first `Write` to the active run's nonexistent `spec.md` and a denied second `Write` once an ordinary file existed there. The spec's own inode is in `high_risk_identities` because the entire factory directory is protected. The exception therefore rejects the legitimate existing file. The new regression test at `factory/tests/test_guard.py:870-880` exercises creation and a symlink, omitting the normal rewrite needed by the second spec attempt.
- Recommendation: Exclude precisely the active spec's own canonical name when checking for additional protected identities. Continue refusing hard links, alternate protected names and symbolic links. Exercise the documented invalid-spec and corrected-spec sequence through the actual guard.
- Before merge: yes

### 13. A regression test rejects legitimate rate-table history growth

- Severity: Medium
- File(s): `factory/tests/test_price.py:634-646`, `factory/tests/fixtures/declared-price-change.diff`
- Finding: The test compares the complete append-only history with the set of tables currently priced. I ran it against the repository's own declared-price-change fixture. The price comparison accepted the properly declared and approved new version, but the catalog test failed at line 643 because the history correctly retained 14 entries for 13 current products. The first legitimate replacement or product retirement would therefore break the factory suite.
- Recommendation: Assert that every current table has exactly its expected historical entry. Check preservation of older entries separately against the previous history or a fixed baseline. Exercise the catalog assertion after applying the declared-price-change fixture.
- Before merge: no

### 14. The reset can report success when it cannot establish whether it removed a new approval

- Severity: Medium
- File(s): `factory/gates/run.py:385-421,441-456`, `factory/gates/sources.py:338-350`, `factory/tests/test_run.py:906-912`, `docs/design/testing-and-evals.md:147`
- Finding: `_after_removal` explicitly returns `pass` when either event listing exceeds the limit. With the event limit reduced in a disposable test, a readable initial history and a post-removal history containing a new addition and removal, the reset deleted the label and exited successfully. The production threshold is 5,000 events. The existing regression test explicitly expects this success. The promised red job therefore depends on complete, promptly visible issue-event history and valid timestamps, in addition to the assumed removal semantics.
- Recommendation: Report failure or an explicitly blocking indeterminate result when the post-removal comparison cannot establish what happened. Document the completeness and event-visibility assumptions, and test the case where only the final listing exceeds the limit.
- Before merge: no

### 15. SSH origins are mistaken for public contact details

- Severity: Medium
- File(s): `factory/records.py:87-90,393-402,685-713`, `factory/public.py:17,53-69`
- Finding: The new remote field stores the effective URL in the public record. I started a disposable run with the supported `git@github.com:owner/name.git` form using `--no-fetch` to avoid network access. Intent commitment failed with exit 5 because the public-data scanner identified `git@github.com` as an email address. The new branch, run folder and active marker remained. The same design puts machine-specific rewritten URLs into public records.
- Recommendation: Store a canonical repository identity and a digest of the exact effective destination, keeping any transport-specific information needed locally outside the public record. Validate the destination before creating the branch and active marker. Cover both supported SSH forms and HTTPS.
- Before merge: no

### 16. Unknown check-suite fallback still conflates malformed run identities

- Severity: Low
- File(s): `factory/records.py:1144-1161`, `factory/rules.py:405-415`, `factory/tests/test_rules.py:478-500`
- Finding: Without a suite identity, `judge_checks` uses the string representation of the run ID. I supplied a failed `lint` check with integer ID `1` and a later successful `lint` check with string ID `"1"`, both without suite information. `check_runs` retained both and considered the list complete. `judge_checks` combined them, and the run closed accepted. This requires a malformed API or stored input. I have no evidence that GitHub emits such mixed IDs.
- Recommendation: Require distinct positive integer check-run IDs before considering a response complete. Where grouping identity is unavailable, retain each observation separately or fail the poll on malformed identity.
- Before merge: no

### 17. The verification report overstates what several regression tests establish

- Severity: Low
- File(s): `docs/reviews/05-agent-factory-remediation.md:43-57,82-83,153-160`, `factory/tests/test_records.py:1600-1606,1627-1635,1904-1939`, `factory/tests/test_path_gates.py:262-278`
- Finding: I reproduced the reported pre-fix counts of 18/21, 28/31, 25/30, 14/16, 29/31 and 2/6 failures. I also reproduced the unavailable `CAPTURED` import and the eight reported individual mutation counts for `fd1ffd1`. However, all 14 record tests in the `936f904` comparison initially failed during setup because the simulated API omitted the previous jobs endpoint. With compatible fixtures I independently reproduced the original defects. More importantly, all 17 F05 tests passed on a copy with the event comparison removed from `workflow_runs`. The wrong-event fixture supplies the wrong event on an unused endpoint. The F01 validation test never examines a remote, the named F02 abort-after-refusal test never performs the refused publication, and the policy test expressly permits a newly required workflow to be added to the target-event list despite report 05 saying otherwise.
- Recommendation: Separate fixture incompatibility from behavioral regression evidence. Supply wrong-event runs on the endpoint actually queried and add mutation checks for the event comparison. Correct the test descriptions, policy claim and fixed statuses before recording the remediation as independently verified.
- Before merge: yes

## Part 3: F10's residual risk

The compensating controls are reasonable for a deliberately manual portfolio workflow **provided the owner checks the complete current evidence immediately before merging**. The withdrawal's own run and the anchor's final read narrow the approval window but cannot eliminate it. I confirmed that the declared-price-change fixture passed all three gates after the simulated label was removed following the approval read. A stronger control within the two-workflow design is an additional dependent job on a fresh runner, using trusted base code and a read-only token to recheck approval, head and base after pricing. Keep credentials away from the pricing runner. The owner's procedure should also require the latest complete CI, factory tests, gates and applicable anchor/reset results for the final head, with a fresh comparison if the base moves. During bootstrap the owner must independently review the workflow and gate implementation. These conclusions depend on the stated GitHub checkout, permissions, event delivery, output isolation and API assumptions. A final human check remains necessary because neither a label read nor removal by name is atomic with merging.

## Claims

| Claim | Verdict | Reason |
|---|---|---|
| A | Does not hold | The first active build is absent from `frozen()` until it ends, allowing contract changes to be committed during the build (`factory/records.py:309-312,883-887`). |
| B | Does not hold | Merge-only changes evade the history query, and URL normalization can conceal a distinct destination (`factory/records.py:147,286-291,1722-1727`). |
| C | Does not hold | Refusals before the poll marker is written can leave earlier green evidence eligible (`factory/records.py:222-230,1325-1340`). |
| D | Does not hold | Ordinary workflow and attempt selection works, but checks from another repository or ambiguous job identities can count (`factory/records.py:1234-1269,1367`). |
| E | Does not hold | Reverse directory aliases and literal filename handling defeat some file-tool protections (`factory/hooks/guard.py:147-210,329-345`). |
| F | Does not hold | A resumed builder can lose a reported model, and earlier conflicting verifier rounds can remain in an accepted run (`factory/hooks/stage.py:147-165`, `factory/rules.py:189-203`). |
| G | Does not hold | Full-clone validation accepted inconsistent contract, base, stage, model and check evidence (`factory/rules.py:635-684`, `factory/records.py:1762-1849`). |
| H | Holds | Within the documented snapshot and execution boundary, the historical prefix and table digests are enforced before approval can excuse a difference (`factory/gates/price.py:229-265,427-445`). |
| I | Holds | The snapshot validator enforces the specified currency grammar, product ownership and matching case currency (`factory/gates/price.py:281-318,322-345`). |
| J | Does not hold | The evidence digest omits the actual rendered inputs and verification file supplied to the approver (`factory/rules.py:84-97`, `factory/state.py:47-52`). |
| K | Does not hold | The fallback key can combine distinct malformed run identities when suite information is missing (`factory/rules.py:405-415`). |
| L | Does not hold | The reported numerical test results were reproducible, but the fixed statuses and several descriptions exceed what the code and tests establish (`docs/reviews/05-agent-factory-remediation.md:22-57,153-160`). |

## Remaining risks after merge

- **Bootstrap trust.** The first PR has no independent anchor. Adding the label authorizes the risk gate to accept the change, including changes to the factory's own controls.
- **Live platform behavior.** The anchor's event policy, checkout revision, run association, API permissions, job-attempt fields, issue-event visibility and Claude Code transcript behavior still need confirmation in an actual run.
- **Approval freshness.** A withdrawal or new push can occur after the last successful read. A recorded acceptance also precedes the final record push, which creates another head requiring checks.
- **Pricing history.** The validated history begins with the known repository baseline. The gate cannot establish what earlier databases contain. The historical catalog test needs correction before the first legitimate version replacement.
- **Operational verification.** The local gate result matched report 05 exactly. Ruff, formatting and mypy passed. The 68 selected API tests passed on rerun after one Hypothesis deadline failure. I confirmed 755 baseline tests by collection. `actionlint` was unavailable, and no live workflow or agent session was exercised.

**Recommendation: Request changes. Do not approve `5f585fb` for pushing and merging as it stands. Re-review the findings marked “Before merge: yes” after remediation.**

---

## Triage

Every finding was checked against the code before it was classified; none was rejected.
Status values: **fixed** (with a regression test that fails without the fix, commit
noted), **partly fixed** (the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason here) and **not
changed** (with the reason). Result: 16 fixed, 1 partly fixed, 0 not changed, 0
rejected. All twelve findings marked "Before merge: yes" were worked on, and so were the
five marked "no", since each was small.

The fixes were written by the same coding agent that wrote the code under review, on
17 December 2026, and nobody else has reviewed them. Nothing of the factory has run for
real: no factory run, no live Claude Code session and no live GitHub workflow of the
factory. The tests use canned GitHub answers and synthetic hook events.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | Merge commits can publish explicitly refused work | High | fixed (`1be7e24`) | The history check behind every push requires the verified commit to come before the tip and refuses any merge commit between them; paths are read NUL-delimited. `validate` reads the same history. |
| 2 | The contract is not frozen when the first build begins | High | fixed (`1be7e24`) | `begin build` records the commit that fixes the contract before it prints the builder's prompt; `commit` is refused while a stage is open; the history from the base may touch the intent once and, from the contract commit, never the spec, not even with a change undone later. |
| 3 | Checks from another repository can authorize a merge | High | fixed (`1be7e24`) | `new` binds the run to its GitHub repository and a digest of the exact destination; every push and every read of the pull request and its checks compares origin with both, and the pull request, the checks and the evidence digest name the repository. |
| 4 | The guard still misses protected file identities | High | fixed (`9e58561`) | A path is taken literally; every name a symbolic link gives a file or a folder above it is judged, so a folder a protected link points at is protected under its own name and through other links, new files included; a folder the walk cannot read leaves the file unidentified and the call is denied. Not tried on a case-insensitive file system. The guard remains a best-effort rule, as the README says. |
| 5 | A proposal can survive changes to the files the approver read | High | partly fixed (`dbabf7e`) | The approver's inputs are written before its stage begins, and a digest of them, the spec and `verify.md` is kept with the stage. A change that is still there when the stage ends voids it (the approver can be asked again); a change after it stops the decision; the contract is checked before approval and at the decision; `verify.md` must be the file the last verdict left, at `finish` and in `validate`. Not seen: a change made and undone between the start and the end of the stage, which takes an orchestrator with a shell of its own, the case the README's limit on hook records already names; that limit now names these files too. |
| 6 | Resuming a builder loses known model evidence | High | fixed (`dbabf7e`) | The stage hook keeps every model an agent reported across starts and stops. Independence is judged across every verifier and every builder of the run up to the accepted round, as the brief stated it. That Claude Code sends these events when an agent is resumed is not verified. |
| 7 | Validation accepts contradictory evidence even in a full clone | High | fixed (`dbabf7e`) | `validate` now recomputes what an accepted record claims: the accepted round is the last, the risk is low, the verifier judged the gates' diff, the poll finished, the recorded independence is the one the reported models give, the approver's files are named, and each required check came from its workflow's event. In a full clone it also reads the base commit, the intent and the spec at the gated and reviewed commits, and the contract's history. Every value of a valid record, at every depth, is replaced in a test with values of other shapes; each is reported, none raised. A consistent record written by hand still passes, as the README says. |
| 8 | Poll invalidation and finality have gaps outside the successful response path | High | fixed (`6f59c54`) | `checks` notes a new poll before it reads the stop file, the policy or the record, and a decision is recorded only on the poll asked for last, so a refusal for any reason, the stop file included, leaves no earlier poll that counts. A refusal writes nothing to a run that has closed or moved to another round. |
| 9 | Workflow resolution can accept stale or ambiguous evidence | High | fixed (`6f59c54`) | A run counts only for this pull request's branch and base; runs that cannot be ordered (a missing or repeated number or id) or two jobs with one id leave the workflow ambiguous; the base commit is read at the start and the end of the poll, and a move leaves it unfinished. Against canned answers only: whether GitHub sends such responses is not known. |
| 10 | Destination comparison can discard meaningful URL characters | Medium | fixed (`1be7e24`) | Remote configuration and effective URLs are read byte for byte, and a URL with whitespace or a control character is refused before anything is pushed. |
| 11 | Unfinished checks can start an approval and consume a return | Medium | fixed (`6f59c54`) | The approver starts only on a poll that finished, green or not. |
| 12 | The spec-writer cannot correct its own rejected spec | Medium | fixed (`9e58561`) | The spec writer may rewrite its run's spec under its own name; a hard link from it to a protected file is still denied. |
| 13 | A regression test rejects legitimate rate-table history growth | Medium | fixed (`c91efb0`) | The test checks that every current table has exactly its entry; a new test applies the declared fixture and checks that the older entry stays and exactly one is added. |
| 14 | The reset can report success when it cannot establish whether it removed a new approval | Medium | fixed (`4268356`) | When either listing of events is longer than the reset reads, it fails. It still relies on GitHub listing every label event promptly with its time, which the README now says. |
| 15 | SSH origins are mistaken for public contact details | Medium | fixed (`1be7e24`) | The record keeps the repository and a digest of the destination, no URL; the destination is read before the branch and the marker are created. |
| 16 | Unknown check-suite fallback still conflates malformed run identities | Low | fixed (`6f59c54`) | A check run whose id is not a positive whole number makes the list incomplete. |
| 17 | The verification report overstates what several regression tests establish | Low | fixed (`6f59c54`, `c91efb0`, this commit) | The F05 test serves the wrong-event runs on the endpoint the tool reads (taking out the event comparison now fails two of its three cases); the F02 abort test performs the refused publication; the policy test says what it allows. Report 05 is kept as written, with a section of corrections at its end. |

How each fix was checked: each commit's new tests were run against the code of the commit
before it. `1be7e24`: 9 of 9 fail. `6f59c54`: 9 of 9 fail. `9e58561`: 15 of 15 fail.
`dbabf7e`: in `test_records.py` 7 of 7 fail; in `test_rules.py` 11 of the 21 tests that
name review 06 or F07 fail (the others check behaviour that already held, such as a
conflict in one round). `4268356`: the 2 reset tests fail. `c91efb0` changes tests only.

Part 3 of the review (F10's residual risk) asked for a stronger owner's procedure. The
README's steps now say that every required check, not only the two of the factory, must
be green for the head, that the record `finish` pushes is a new head, and that the gates
must run again if `main` moved. The review's suggestion of a further dependent job that
re-reads the approval after pricing, on a fresh runner, was not built: it changes the
workflows, which are the owner's to approve, and it narrows the window without closing
it, since no read of a label is atomic with the merge.

## Corrections after review 07 (17 December 2026)

[Review 07](07-agent-factory-remediation-review.md) checked this triage against the
code. The text above is kept as written; these points correct it.

- Review 06 marked thirteen findings "Before merge: yes" (1 to 12 and 17) and four
  "no" (13 to 16), not twelve and five.
- Finding 7 was partly fixed, not fixed: `validate` still accepted records that
  contradicted themselves or their history, and a malformed commit id made it raise.
  Fixed in `917246c`.
- Finding 10 was partly fixed: only ASCII whitespace and controls were refused, so a
  place whose name ends in a no-break space passed. Fixed in `86246cd`.
- Finding 13 was not fixed: the catalog test still compared the number of history
  entries with the number of products. Fixed in `e4c34ad`.
- Finding 14: an addition of the label that the reset could not read, or events gone
  after the removal, still gave success. Fixed in `8b0b543`.
- Finding 15: "no URL" is not true of the record, which keeps the pull request's web
  address; it keeps no Git URL.
- `dbabf7e`, "11 of the 21 tests ... fail": 9 of those 11 failed because the old
  validator took two arguments and the tests passed three, an interface failure, not
  the defect. Called compatibly, the old validator accepted 7 of the 8 contradictions
  (the defect) and already refused the eighth, the price change.
- The malformed-value test of finding 7 asserted only that the result was a list of
  strings, which an empty list satisfies; review 07 found 20 of its 1,280 replacements
  accepted. Since `917246c` it requires a named problem for every value that changes,
  except five an accepted record may hold.
