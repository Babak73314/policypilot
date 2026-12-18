# Review 03: Codex review of the agent factory

- Date: 2026-12-16
- Reviewer: OpenAI Codex, as a cloud task in its web interface, run once. The model and its
  settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `a7548fe` against `main` at `586c5a4`: pull
  request 1 (the agent factory) as first opened, with the dependency change of pull request 2
  merged into it
- Brief: [`03-agent-factory-review-prompt.md`](03-agent-factory-review-prompt.md)

How it ran differs from reviews 01 and 02 in two ways. The task's own checkouts did not hold
the branch, so the reviewer was handed a `git archive` of the commit (without `docs/media` and
`docs/images`) and reviewed that tree offline; it had no history, which is why it says that
commit messages remain unverified. And the brief allowed it to run code in disposable copies
under `/tmp`, so several findings come with a reproduction.

The raw output is reproduced verbatim below, followed by the triage.

---

## Raw review output

**I would request changes before merging PR 1.** The most serious problems are that the record tool can accept an unverified change, approval is not reliably tied to the reviewed commit, and the documented loop stops during an ordinary build. All 346 factory tests passed, but I reproduced several of these failures independently in disposable repositories. PR 2's dependency upgrade is present, and its `orjson` rationale is more carefully qualified than the unconditional claim supplied for this review, although the exception mechanism needs tightening. I verified the archive's embedded commit ID as `a7548fe8f6a924b85548dad7040029afa6c4e9b9` and reviewed that tree offline because the Git bundle was unavailable, so commit messages and live GitHub behavior remain unverified.

### 1. A merge decision can use evidence from different commits
- Severity: High
- File(s): `factory/records.py:381-383,572-603,681-714,772-819,853-876`, `factory/tests/test_records.py:250-269`
- Finding: `cmd_record_decision` retrieves the latest gates, verifier verdict and checks by round number alone. It never compares their commit identities with one another or with the current `HEAD`. I ran passing gates, recorded a pass verdict and mocked successful check evidence, then committed a change to the protected `CLAUDE.md`. The tool recorded `merge` for the new commit using the earlier evidence. The existing acceptance test actually supplies `"head_commit": "x"` and an empty results list, and expects acceptance. `finish` also creates another commit after the checks have run.
- Recommendation: Bind every decision to a verified commit and a digest of the implementation tree. Permit subsequent record-only commits through an explicitly checked exception. Invalidate evidence after any other change, and distinguish the reviewed commit from the final published commit in the record.

### 2. The orchestrator can supply its own verifier and approver verdicts
- Severity: High
- File(s): `factory/records.py:340-371,455-468,606-632,772-819`, `factory/hooks/stage.py:82-121`
- Finding: When a hook record is absent, `final_message` accepts unrestricted standard input. Neither `record-verify` nor `record-decision` requires its corresponding stage to have begun or ended. I obtained a recorded merge with neither a verifier nor an approver stage, supplying their two first lines through standard input and using mocked check results. The provenance note in Markdown does not affect eligibility. This defeats the independent-verifier requirement even if every agent obeys its own instructions.
- Recommendation: Allow fallback text for documenting an interrupted run, but make it ineligible for acceptance. Require a completed, matching hook record for each mandatory stage, including the agent identity, round, reviewed revision and expected model role.

### 3. The checks command can report green before required checks exist
- Severity: High
- File(s): `factory/records.py:44,681-714,779-788,949-951`
- Finding: Any nonempty collection of completed checks with conclusions in `success`, `skipped` or `neutral` qualifies. The tool knows no required check names, workflow identities or expected count. Two polls need not even contain the same checks. It ignores `total_count`, reads only 100 results and never queries commit statuses. With `--wait 0`, I supplied a mocked response containing one unrelated skipped check and `total_count: 101`. The command reported `all green`. It also works without a recorded pull request. Depending on GitHub's association of runs with head, merge and base SHAs, the anchor may never appear in this query.
- Recommendation: Define the required checks and their trusted workflow identities. Resolve the actual PR and its current head, collect all relevant check runs and statuses with pagination, and require every mandatory check to finish successfully. Missing checks and timeouts must prevent acceptance even when other checks are green.

### 4. Approval is a property of an event and label list, not the reviewed revision
- Severity: High
- File(s): `factory/gates/run.py:46,59-66,195-220,264-291`, `.github/workflows/factory-anchor.yml:22-54`, `.github/workflows/factory-gates.yml:17-25`, `factory/tests/test_run.py:134-150`
- Finding: `approval_in_force` accepts either `labeled` or `unlabeled` whenever the approval label is present. It ignores which label changed. After a push, an unrelated label event can therefore count a leftover approval before the reset finishes. The PR job uses the original event's labels, so rerunning an old labeled event can reproduce approval after withdrawal. The anchor reads live labels but has its own timing window. Conversely, a delayed or rerun reset can remove a legitimate approval added after the latest push. The test explicitly treats an unrelated unlabel event as approval. These races depend on GitHub event scheduling, and can leave misleading results if token-generated label removal starts no replacement workflow.
- Recommendation: Bind approval to the reviewed head SHA using trusted GitHub-side evidence. Check the actual label event, current label state and revision together, and verify that the approval postdates the most recent head change. Make reset operations revision-aware and idempotent. Test interleaved push, approval, removal and rerun events.

### 5. The documented build sequence always leaves the working tree dirty
- Severity: High
- File(s): `.claude/skills/factory/SKILL.md:54-64`, `factory/records.py:471-520,572-578`, `factory/tests/test_records.py:232-236`
- Finding: The builder commits its changes and leaves a clean tree. The skill then calls `end build`, which updates tracked `run.json`, followed immediately by `gates`, which rejects any dirty tree. I reproduced the failure with an ordinary documentation change. The test reverses the important ordering by ending the build stage before committing the builder's work, so its commit also picks up the updated record.
- Recommendation: Commit the completed build-stage metadata before invoking `gates`, or have the record tool perform that commit itself. Add an integration test that follows the skill's exact sequence, including the builder's commit before `end build`.

### 6. The price gate passes snapshots containing pricing failures
- Severity: High
- File(s): `factory/gates/price_snapshot.py:70-91`, `factory/gates/price.py:64-70,101-138`, `factory/tests/test_price.py:72-79,93-110,131-135`
- Finding: Exceptions from input validation and `engine.rate` are converted into ordinary `{"error": ...}` outcomes. The comparison then treats them like prices. I made every rating call raise `ValueError` in a disposable tree. All 36,980 cases failed to price, yet comparing that snapshot with a healthy one passed when declaration and approval were present. Comparing two failed snapshots passed without approval. Two empty case dictionaries also passed. The existing failure tests cover subprocess and import failures, which take a different code path.
- Recommendation: Reject snapshots with zero cases, missing expected products, invalid outcomes or any unexpected pricing exception before comparing prices. Approval must never override a computation failure. Add regression tests for identical failures, one-sided failures and empty snapshots.

### 7. Customer-visible premiums can change with all three gates green
- Severity: High
- File(s): `factory/policy.yaml:23-51`, `factory/gates/price_snapshot.py:55-90`, `apps/api/src/policypilot/services/quoting.py:89-118,181-218`, `apps/api/src/policypilot/services/catalog.py:148-168`, `apps/api/src/policypilot/i18n/formatting.py:21-29,51-65`, `apps/web/src/components/QuoteCard.tsx:28-42`, `CLAUDE.md:51-53,66-69`
- Finding: The snapshot calls the engine directly with YAML factors. It does not exercise database rate selection, quote persistence, API serialization, currency conversion or display. None of those service and formatting paths is high risk. I changed the formatting calculation in a disposable copy so a $75.00 premium was displayed as $76.00. The risk gate classified the path as low and the price gate reported zero differences across 36,980 cases. A spec allowing that file satisfies scope. This contradicts the documented promise concerning customer premiums and goes beyond the acknowledged limitation about fixed coverage amounts.
- Recommendation: Extend the high-risk policy to the premium-bearing service, persistence and formatting paths. Add deterministic regression cases that compare stored and rendered quote artifacts as well as engine results.

### 8. Protected Python modules and test configuration can be shadowed by unprotected paths
- Severity: High
- File(s): `factory/policy.yaml:24-43`, `factory/gates/policy.py:33-38`, `factory/gates/price_snapshot.py:55-68`, `.github/workflows/factory-gates.yml:44-55,76-94`
- Finding: The policy protects `seed/loader.py` individually. I added a sibling `seed/loader/__init__.py` containing the same loader in a disposable copy. Python imported the new package instead, the risk gate classified it as low, and the snapshot accepted it because its origin was somewhere under `src`. Other unprotected inputs include `apps/api/tests/unit/conftest.py`, `apps/api/pytest.ini`, `apps/api/src/sitecustomize.py` and `apps/api/uv.lock`. These can affect test discovery, interpreter initialization or dependencies without changing the individually protected files.
- Recommendation: Protect the entire seed package, relevant Python startup files, test configuration and nested `conftest.py` files, and the dependency lock. Verify the exact expected origin of protected imports. Add tests that introduce competing package directories and alternate test configuration.

### 9. The advisory exception file can weaken security CI without high-risk review
- Severity: High
- File(s): `apps/api/pip-audit-ignore.txt:1-39`, `.github/workflows/ci.yml:146-165`, `factory/policy.yaml:23-51`, `docs/design/testing-and-evals.md:135`
- Finding: The exception file is outside the high-risk policy. A change can add another advisory ID and a future-looking date without a reason, package restriction or version restriction. The shell forwards the ID directly to `pip-audit`. I executed the parsing portion offline and confirmed that `2027-99-99` is accepted. A missing exceptions file also produces a `grep` error that the loop does not propagate, although in that case the audit runs without exceptions. The mechanism cannot detect that an existing waiver has become invalid because the dependency version or its use changed.
- Recommendation: Make both the exceptions file and lock high risk. Validate actual calendar dates, advisory identifiers, package names, locked versions and nonempty reasons. Require an explicit reassessment when a dependency changes. Read and validate the complete file before invoking the audit, failing on read errors.

### 10. The anchor can combine evidence from different repository and PR revisions
- Severity: High
- File(s): `.github/workflows/factory-anchor.yml:52-68`, `factory/gates/run.py:264-292`, `factory/gates/sources.py:250-328`, `factory/tests/test_run.py:269-312`
- Finding: The anchor checks the event head against the live head once. It does not verify that its checked-out policy corresponds to the live base SHA. The files and commits endpoints are queried by PR number without an immutable revision, while the spec uses a fixed SHA. A push during pagination can mix revisions. A mocked response with a changed base and fewer files than `changed_files` still produced a passing anchor. The code conservatively rejects lists reaching 3,000 files, 250 commits or 1,000 directory entries, but silently trusts shorter responses. `_commit_files` treats missing `files` as an empty change, and a rename without `previous_filename` loses the source path. The practical frequency depends on GitHub's API and checkout semantics, including fork visibility.
- Recommendation: Verify the checked-out trusted revision, event base and head, advertised file and commit counts, commit-chain continuity and final tip. Re-read the PR after gathering evidence and fail if it moved. Reject incomplete file entries and ambiguous API responses. Add tests for truncated, inconsistent and fork-originated responses.

### 11. Terminal decisions can be overwritten or contradicted before finishing
- Severity: High
- File(s): `factory/records.py:139-163,455-468,772-819,853-876`
- Finding: Recording `merge` sets `outcome` to `accepted`, but leaves the run open to further commands. A subsequent `return` increments the round without clearing that outcome. I recorded `merge`, then `return`, then `finish`, and obtained `closed: accepted`. In another experiment I recorded a failing verifier verdict after a merge decision and still finished with `accepted`. Both records passed validation. The return branch of `decide` also ignores a verifier escalation, high risk and price differences.
- Recommendation: Enforce explicit legal stage transitions and one decision per round. Make terminal decisions immutable unless the run is explicitly reopened with its evidence invalidated. Recompute acceptance at `finish` and require consistency between the last decision, current round, latest evidence and outcome.

### 12. File-tool protections do not cover filesystem aliases
- Severity: High
- File(s): `factory/hooks/guard.py:80-93,112-152`, `.claude/settings.json:5-17`, `factory/tests/test_guard.py:75-93,166-185`
- Finding: The environment-file rule examines the supplied basename without resolving it. A harmlessly named symlink to a dummy `.env` was allowed by both the read and edit hooks. High-risk paths are resolved with `realpath`, which handles symlinks but cannot identify hard links. I created a second hard link to the policy file under an ordinary name, and the guard allowed Edit, Write and NotebookEdit inputs for that name. An in-place write through that alias modifies the same underlying file. The existing symlink test covers only a symlink pointing to a high-risk path. Actual Claude Code write behavior and any additional permission checks remain untested.
- Recommendation: Check both lexical and resolved names for environment and protected files. Reject multiply linked editable files during a factory run, or compare filesystem identities with protected targets. Test both directions of symlink aliasing, hard links and applicable case-insensitive filesystem behavior.

### 13. Git configuration can hide submodule changes from the gates
- Severity: High
- File(s): `factory/gates/sources.py:89-110`, `factory/gates/model.py:8-17`, `factory/policy.yaml:23-51`
- Finding: `GitSource` invokes `git diff` and `git diff-tree` without overriding submodule ignore settings. In a disposable repository I configured a test submodule with `ignore = all`. The gate's change list omitted the added gitlink, and a later gitlink revision change produced an empty change list. Git reported the change when explicitly instructed not to ignore submodules. The API implementation may report it differently. Neither source records file modes, preventing a consistent distinction between ordinary files, symlinks and gitlinks.
- Recommendation: Pass `--ignore-submodules=none` to all relevant Git comparisons. Preserve object modes and classify new or changed gitlinks, symlinks and `.gitmodules` as high risk unless explicitly supported. Test both sources against equivalent changes.

### 14. Run records can assert acceptance without containing any evidence
- Severity: Medium
- File(s): `factory/records.py:189-236,295-308,894-915`, `factory/gates/risk.py:23-32,53-58`, `factory/gates/scope.py:46-54,96-105`, `factory/tests/test_config.py:255-259`
- Finding: `validate_run` accepts a record with outcome `accepted`, zero stages, zero rounds, empty gate, check, verification and decision lists, empty commit identifiers and an invented creation time. I verified this directly. New run folders also receive unrestricted exemptions from ordinary risk and scope checks. I added an arbitrary Python file alongside a new spec and both path gates passed. Conversely, an approved deletion of an existing record passes the risk gate despite the README's unconditional append-only statement. The committed-record test checks little beyond the same permissive validator.
- Recommendation: Validate required evidence and cross-field invariants by outcome. Restrict new run folders to the expected files and regular-file modes, verify the intent digest and stage provenance, and make the existing-record immutability rule unconditional if that is the intended contract.

### 15. Pricing environments are only partially isolated
- Severity: Medium
- File(s): `factory/gates/run.py:107-158,214-218`, `factory/gates/price.py:45-58`, `factory/gates/price_snapshot.py:55-68`, `.github/workflows/factory-gates.yml:68-94`
- Finding: Local pricing uses the same interpreter and installed dependencies for both revisions, even when the lock changes. Python's `-I` still processes the virtual environment's site-packages and editable installation. I confirmed that the existing interpreter retained the original checkout's `apps/api/src` on `sys.path` under `-I`. The origin checks cover three modules, leaving transitive imports outside their protection. CI creates separate environments, but both trees and the trusted gate files remain writable in the same job, and head dependency installation happens before pricing. The documentation overstates the independence of the two results.
- Recommendation: Detect lock or build-configuration differences locally and require separately prepared environments for them. Use dependency-only installations for snapshot execution where possible, check protected import origins, and separate trusted inputs and base results from writable head-side installation and execution.

### 16. Rate-table version reuse breaks correspondence between snapshots and deployed data
- Severity: Medium
- File(s): `apps/api/src/policypilot/seed/run.py:102-123`, `apps/api/src/policypilot/services/catalog.py:148-164`, `factory/tests/fixtures/declared-price-change.diff`, `factory/gates/price_snapshot.py:70-86`
- Finding: The declared-price-change fixture edits a rate without changing its table version. The snapshot immediately sees the new rate. The actual seeder checks only whether that product and version already exist, and silently leaves an existing row untouched. The checksum is calculated on insertion but never compared on reseeding. A previously seeded database and a fresh database can therefore charge different premiums from the same source revision. Effective dates and the selection of the currently published table are also absent from the snapshot.
- Recommendation: Reject changed factors or effective dates under an already published version. Add a deterministic version-consistency check and a reseeding integration test. Update the declared-change fixture to represent a rate change that can actually be published.

### 17. Publishing and closing can misidentify the PR or lose recoverable state
- Severity: Medium
- File(s): `factory/records.py:374-378,416-421,635-664,853-876`, `.claude/skills/factory/SKILL.md:66-81`
- Finding: `new` ignores a failed fetch and can start from stale remote-tracking data. `publish` pushes before confirming the remote identity, reuses the first open PR matching the branch without checking its base or head SHA, and never revalidates a stored PR on subsequent rounds. `close` clears the active marker before committing, ignores push failure and infers success from a second Git command whose own failure also returns empty output. An early escalation on a newly created branch normally has no upstream and is never published, contrary to the skill's general description of `finish`.
- Recommendation: Fail on unsuccessful fetches, verify the expected repository, branch, base and remote head before publication, and revalidate the PR each round. Preserve the active marker until the final commit and requested publication succeed. Verify the remote SHA directly and document local-only escalation explicitly.

### 18. A failed gate invocation can reuse an old successful result
- Severity: Medium
- File(s): `factory/records.py:572-603`
- Finding: The gate result filename is fixed per round. `cmd_gates` neither removes an existing result before execution nor verifies the subprocess return code or the identity of the returned revision. If a successful invocation is followed by one that fails before rewriting its JSON output, the previous file still satisfies `output.is_file()`. Its results are appended again with a new timestamp.
- Recommendation: Use a unique output file for every invocation. Validate its revision, schema and agreement with the subprocess exit status before recording it. Record an explicit execution failure when fresh results are unavailable.

### 19. The local guard permits ordinary operations that its documentation forbids
- Severity: Medium
- File(s): `factory/hooks/guard.py:155-175,316-359,409-519`, `.claude/agents/builder.md:18-39`, `factory/README.md:50-55`
- Finding: I tested the guard directly with command strings, without executing those commands. It allowed a builder to push an ordinary topic branch, invoke the record tool's `publish` command and request PR creation. A GitHub CLI merge using its global repository option was also allowed. The MCP rule checks labels only and allowed a merge tool invocation. Commands considered harmless include Git operations with file-output options. Conversely, the documented `cd apps/api && uv run python -m evals` was blocked because `evals` names a protected directory. The later gates cannot undo an externally visible action.
- Recommendation: Apply explicit role-based restrictions to publication, merging and record-tool commands. Parse GitHub CLI global options before identifying its operation, deny equivalent MCP mutations, and review writing options on otherwise read-only commands. Add positive coverage for every documented local check.

### 20. The verifier's fixed prompt can point to the wrong round
- Severity: Medium
- File(s): `factory/hooks/guard.py:41-45,155-166`, `factory/hooks/stage.py:82-111`, `factory/records.py:340-367,455-468,487-506`, `factory/tests/test_guard.py:387-404`
- Finding: The guard verifies that the run name matches but accepts any single-digit round in the diff path. I supplied the round-one verifier prompt while round two was active and received permission. The stage hook assigns the active round when recording the event, so a review of the earlier diff can be associated with the later round. Agent starts are not restricted to the currently begun stage, and the record tool chooses the most recently completed matching agent without an invocation identifier.
- Recommendation: Generate and compare the exact expected prompt from the active stage and round. Bind the invocation to its agent ID, a fresh stage identifier and the reviewed diff digest. Reject late, duplicate and out-of-stage results.

### 21. Record publication does not enforce the stated public-information policy
- Severity: Medium
- File(s): `CLAUDE.md:42-50`, `factory/records.py:49-51,103-123,317-328,409-428,523-538,606-625`, `.claude/skills/factory/SKILL.md:44-52`
- Finding: Contact checking covers limited email and international telephone patterns. The domain allowlist uses unrestricted suffix matching, so an unrelated domain ending in `example.com` is exempt. Names, handles, meeting links and credentials are unchecked. A spec rejected for contact details takes the same exit path as any invalid spec, and the skill instructs the orchestrator to commit it after a second failure. The intent-file option also reads an arbitrary supplied path and records its contents. I found no apparent live credential in the reviewed factory files, but the code and tests include a real vendor's no-reply address despite the absolute wording of the repository rule.
- Recommendation: Validate every public record before staging or publication, including rejected specs and intent-file inputs. Require exact domain boundaries, reject secret-bearing and private paths, and separate deliberate public attribution exceptions from the general contact-information prohibition.

### 22. Token reporting silently converts missing evidence into measured zeros
- Severity: Medium
- File(s): `factory/hooks/stage.py:38-79`, `factory/records.py:487-514`, `factory/README.md:59-63`
- Finding: A transcript entry with a message ID and an empty usage dictionary is considered a valid request. I tested this and received one request with zero input, output and cache tokens and a note stating that the figures were summed from the transcript. Malformed lines are skipped, missing counters default to zero, and later entries with the same message ID replace earlier ones. Repeated `end` cycles can also aggregate the same hook records again. The documented promise that unsupported transcript layouts leave counts empty does not hold.
- Recommendation: Require complete, valid, nonnegative usage fields for every counted request. Mark incomplete or inconsistent transcripts as unavailable or partial, preserve the reason, and associate usage with one unique stage invocation.

### 23. The YAML equivalence claim has a counterexample
- Severity: Low
- File(s): `factory/gates/subset_yaml.py:88-103,162-179`, `factory/gates/policy.py:65-71`, `factory/tests/test_subset_yaml.py:121-152`
- Finding: The subset parser accepts an empty or comments-only document as `{}`, while the installed PyYAML parser returns `None`. I verified both cases. The property-test generator always generates at least one key, so it cannot discover this discrepancy. Separately, the policy parser accepts `version: true` because Python considers `True == 1`, despite explicitly rejecting booleans for `max_returns`. The empty-document discrepancy is contained by required-key validation in current consumers.
- Recommendation: Reject empty documents, require an exact integer type for the version, and extend the equivalence tests to empty documents, comments-only documents and type-sensitive comparisons.

### 24. The advisory rationale needs an explicit runtime boundary
- Severity: Low
- File(s): `apps/api/pip-audit-ignore.txt:8-39`, `apps/api/uv.lock:474-479,1001-1007,1030-1037,1045-1052,1426-1427`, `apps/api/src/policypilot/agents/checkpoint.py:8-42`, `apps/api/src/policypilot/agents/runner.py:251-266`, `.github/workflows/ci.yml:46-48`
- Finding: The lock upgrades `filelock` from 4.2.12 to 4.3.0 and retains `orjson` 3.13.0 through the three named dependencies. I found no direct application import of `orjson`. The application uses the Postgres checkpointer, and I found no repository setting enabling LangSmith tracing. With a mocked transport and execution stopped before the first graph node, tracing disabled produced zero serializer calls. Enabling tracing produced two calls, including serialization of synthetic conversation input, as the exception file itself anticipates. Separately, the configured mypy run called `orjson.dumps` 8,059 times on its first successful run and used `loads` on the next. These observations establish reachability, without establishing that any advisory's specific triggering conditions occur. I could not independently verify advisory status or the new `filelock` release offline.
- Recommendation: Keep the exception rationale explicitly scoped to the default application runtime, add a regression test for its serialization assumptions, and separately assess CI cache processing. Reassess the exceptions on dependency changes or when tracing, the Postgres store or another serializer is enabled.

## Claims

| Claim | Verdict | Evidence |
|---|---|---|
| A | **Holds** | In the supplied local and PR gate dispatcher, absence of a new run skips scope while risk and price still execute, as confirmed by `factory/gates/run.py:69-84` and `factory/tests/test_run.py:79-96`. |
| B | **Does not hold** | The bootstrap PR supplies its own workflow, gate code and policy, while the subsequent base-policy union is correctly implemented but depends on an independently operating anchor (`.github/workflows/factory-gates.yml:82-90`, `factory/gates/policy.py:99-121`). |
| C | **Cannot tell** | Static inspection found no PR-controlled shell interpolation or explicit head checkout, but the implicit checkout revision and workflow-selection guarantees depend on unverified GitHub behavior (`.github/workflows/factory-anchor.yml:29-68`). |
| D | **Does not hold** | I reproduced acceptance using stale evidence, omitted verifier and approver stages, and a subsequently failing verdict (`factory/records.py:772-819,853-876`). |
| E | **Does not hold** | The guard permits hard-link aliases of protected files, and its actual protection depends on additional filesystem and tool behavior (`factory/hooks/guard.py:85-93,122-152`). |
| F | **Does not hold** | Empty and comments-only documents return `{}` instead of PyYAML's `None` (`factory/gates/subset_yaml.py:162-179`). |
| G | **Does not hold** | The normal collection code reads clocks, configuration and transcripts, but arbitrary stage metadata passes record validation and missing usage is reported as zero (`factory/records.py:189-236`, `factory/hooks/stage.py:58-78`). |
| H | **Does not hold** | Per-case exceptions become comparable outcomes, allowing even an entirely failed pricing run to pass (`factory/gates/price_snapshot.py:81-90`, `factory/gates/price.py:120-138`). |
| I | **Does not hold** | The default-runtime rationale is plausible, but LangSmith tracing reaches `orjson.dumps` and the project's CI type checker uses both serialization functions, so the unconditional claim is false (`apps/api/pip-audit-ignore.txt:8-24`, `apps/api/src/policypilot/agents/runner.py:265`). |

## Top 5 to fix

1. **Bind acceptance to the reviewed revision and enforce terminal-state consistency** — findings **1, 11 and 18**.
2. **Require genuine verifier, approver and complete CI evidence** — findings **2, 3 and 20**.
3. **Make human approval revision-specific and harden the anchor's input consistency** — findings **4 and 10**.
4. **Repair the normal build-to-gates sequence and test the actual skill end to end** — finding **5**.
5. **Fail closed on pricing errors and protect the complete customer-price and security-check paths** — findings **6–9**.

---

## Triage

Every finding was checked against the code before it was classified; none was rejected. Status
values: **fixed** (with a regression test, commit noted) and **partly fixed** (the part that
belongs to the factory is fixed; the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason given here). Result: 20 fixed,
4 partly fixed, 0 rejected. The regression tests are in `factory/tests/` (`test_rules.py`,
`test_records.py`, `test_guard.py`, `test_approval.py`, `test_price.py`, `test_sources.py`,
`test_public.py`) and in `apps/api/tests/unit/test_audit_exceptions.py`.

The fixes were written by the same coding agent that wrote the code under review. As of this
commit nobody else has reviewed them, and nothing of the factory has run for real: what the
table calls fixed is fixed in code and in unit tests.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | A merge decision can use evidence from different commits | High | fixed (`5cb70c1`) | Gate results, the verdict and the checks each carry a digest of the implementation they were taken for (every file of the commit except the run's own folder) and must match the commit under decision. `finish` checks an acceptance again and records an escalation when it no longer holds. The reviewer's scenario (a protected file committed after `merge`) is a test. |
| 2 | The orchestrator can supply its own verifier and approver verdicts | High | fixed (`5cb70c1`, `642af7c`) | A verdict or a proposal counts only when the stage hook captured it from the one agent that ran inside the stage the tool had begun. Text on standard input is recorded, marked, and never accepted. The hook records are local files that the guard keeps from the agents: evidence that the tool was used as designed, not proof against whoever controls the machine. |
| 3 | The checks command can report green before required checks exist | High | fixed (`72ef07d`, `5cb70c1`) | The policy lists the required checks. The tool needs the run's pull request at the local commit, pages through all check runs, reads the commit statuses, and passes only when every required check ended in success as a workflow job. Not confirmed: that GitHub lists a `pull_request_target` job among the check runs of the pull request's head, which `factory-anchor` needs. |
| 4 | Approval is a property of an event and label list, not the reviewed revision | High | fixed (`341d31b`) | The label counts only in the run started by adding that very label, while it is still on the pull request and while the head is the commit the event names; both jobs read the live pull request. The reset moved into base-branch code and withdraws only a label that is not newer than the head change. Not confirmed on GitHub. |
| 5 | The documented build sequence always leaves the working tree dirty | High | fixed (`5cb70c1`) | `gates` commits the tool's own records first and refuses only other uncommitted work. A test runs every command in the order `SKILL.md` gives, with the builder's commit before `end build`. |
| 6 | The price gate passes snapshots containing pricing failures | High | fixed (`a6fdc06`) | Any pricing error, an empty snapshot or a missing product is a failure before prices are compared, and approval does not override it. |
| 7 | Customer-visible premiums can change with all three gates green | High | partly fixed (`72ef07d`, `da34c30`) | The quoting and catalog services, the amount formatter and the web quote card and money formatter are high-risk paths, and the documents say what the price gate reaches. Not done: deterministic cases that compare stored and rendered quotes; they would need the database, and the gate stays at the engine. |
| 8 | Protected Python modules and test configuration can be shadowed by unprotected paths | High | fixed (`a6fdc06`, `72ef07d`) | The snapshot checks the exact origin of the modules it imports and reports every file of the tree it ran; each must be a protected path. The whole seed package, any `conftest.py`, `pytest.ini`, `sitecustomize.py` or `usercustomize.py`, and the dependency locks are high risk. |
| 9 | The advisory exception file can weaken security CI without high-risk review | High | fixed (`72ef07d`, `d7f5d42`) | The file, the lock and the new checker are high-risk paths. `scripts/audit_exceptions.py` reads the whole file first and fails the job unless every entry has a reason, names the locked version, and has a real review date that has not passed and is at most 92 days ahead. A missing file fails. |
| 10 | The anchor can combine evidence from different repository and PR revisions | High | partly fixed (`7d3f95c`) | The anchor compares the file and commit lists with the counts the pull request reports, requires an unbroken commit chain that ends at the head, refuses an entry or a commit it cannot read completely, and fails if the pull request moved while it was read. Not done: the policy it applies is the base branch's tip at the time of the job, not the base commit the pull request records, and no test uses a response from a fork. |
| 11 | Terminal decisions can be overwritten or contradicted before finishing | High | fixed (`5cb70c1`) | After a final decision every command but `finish` refuses. Stages follow a fixed order, one of each per round. `return` stands only when nothing calls for a person: a verifier escalation, a high-risk path or a price difference do. |
| 12 | File-tool protections do not cover filesystem aliases | High | fixed (`642af7c`) | A path is a `.env` file by its own name or by the name it resolves to. During a build a file with a second name (a hard link) is not edited. High-risk paths were already matched without regard to case; that was not tried on a case-insensitive file system, and Claude Code's own write behaviour remains untested. |
| 13 | Git configuration can hide submodule changes from the gates | High | fixed (`7d3f95c`) | Every comparison passes `--ignore-submodules=none` and reads the file modes; a symbolic link or a submodule is high risk wherever it lies, in the git source and in the API source. |
| 14 | Run records can assert acceptance without containing any evidence | Medium | fixed (`7d3f95c`, `5cb70c1`, `da34c30`) | `validate` checks that an outcome is carried by the evidence the record holds and that `intent.md` is the intent the record was made for. A run folder holds its five files and nothing else. Deleting an existing record stays possible with the label; the README no longer says otherwise. |
| 15 | Pricing environments are only partially isolated | Medium | partly fixed (`a6fdc06`) | A local run refuses to compare when the lock or the build configuration differs, and the snapshot checks where its modules come from. Not changed: in the pull request job both trees are writable and the head's dependencies are installed before pricing. A change to the lock or the build configuration is a high-risk path, and the anchor judges that from the base branch. |
| 16 | Rate-table version reuse breaks correspondence between snapshots and deployed data | Medium | partly fixed (`a6fdc06`) | The price gate refuses a rate that changes under its published version, and the fixture now publishes a new one. Not changed: the seeder still leaves a version that a database already holds untouched and compares no checksum. That is product behaviour in a high-risk path and the owner's change to make. |
| 17 | Publishing and closing can misidentify the PR or lose recoverable state | Medium | fixed (`5cb70c1`) | `new` fails when the protected branch cannot be fetched. `publish` confirms the push on origin and checks the pull request (open, this branch, this commit, the protected base) each time. `finish` keeps the run open until the record reached origin, and says so when a run was never published. |
| 18 | A failed gate invocation can reuse an old successful result | Medium | fixed (`5cb70c1`) | Each invocation writes its own result file. No result, a result for other commits, or one that disagrees with the exit status is recorded as a failure of that round. |
| 19 | The local guard permits ordinary operations that its documentation forbids | Medium | fixed (`642af7c`) | A factory agent pushes nothing, does not use `gh` and does not run the record tool; only the builder runs commands. `gh` is read past options such as `-R`, an MCP tool with "merge" in its name is refused, and writing options of read-only programs are recognised. `uv run python -m evals` is allowed again. |
| 20 | The verifier's fixed prompt can point to the wrong round | Medium | fixed (`642af7c`, `5cb70c1`) | The tool keeps the prompt it printed in the run's marker, and the guard starts each of the four agents only in its stage and only with that text. A result is taken only from an agent that started and stopped inside the stage. |
| 21 | Record publication does not enforce the stated public-information policy | Medium | fixed (`5cb70c1`, `da34c30`) | `factory/public.py` checks every file of a run folder before a commit: e-mail addresses (a reserved domain only as a whole domain), telephone numbers, meeting, messaging and profile links, credential shapes. A refused spec is never committed and the intent file must be an ordinary file of the repository. It is a pattern check: names and bare handles are not recognised. The no-reply address in the commit trailer stays by the owner's decision, and `CLAUDE.md` now words the rule as what it is: no way to reach a person. |
| 22 | Token reporting silently converts missing evidence into measured zeros | Medium | fixed (`5cb70c1`) | A count is the total of complete usage entries or it is empty, with the reason; one stage's hook records are not counted twice. |
| 23 | The YAML equivalence claim has a counterexample | Low | fixed (`1adecb5`) | An empty or comments-only document and `version: true` are refused; the comparison with PyYAML covers both. |
| 24 | The advisory rationale needs an explicit runtime boundary | Low | fixed (`d7f5d42`) | The rationale covers the application as this repository runs it and says where it ends: tracing switched on from the environment, and the type checker's own use of `orjson`. Two tests hold its assumptions. The advisories were read, not reproduced. |

### The nine claims

| Claim | Reviewer's verdict | Now |
|---|---|---|
| A | holds | unchanged |
| B | does not hold | Stated instead of claimed: the pull request that first adds the factory is judged by its own copy, with only the owner's review behind it. From the next pull request on, the anchor judges from the base branch. |
| C | cannot tell | Still unconfirmed; it depends on how GitHub runs `pull_request_target`. |
| D | does not hold | Findings 1, 2, 3, 11 and 18. |
| E | does not hold | Finding 12. |
| F | does not hold | Finding 23. |
| G | does not hold | Findings 14 and 22. |
| H | does not hold | Finding 6. |
| I | does not hold | The claim was too broad and is withdrawn; finding 24. |

### Checked again

[Review 04](04-agent-factory-fixes-review.md) tested each row of this table against the
fixes and found most of them only partly fixed. Its triage records what was changed
after that, finding by finding.
