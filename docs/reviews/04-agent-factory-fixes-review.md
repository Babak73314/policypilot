# Review 04: Codex review of the fixes to the agent factory

- Date: 2026-12-16
- Reviewer: OpenAI Codex, as a cloud task in its web interface, in a new session, run
  once. The model and its settings were not recorded.
- Scope: branch `factory/phase-1-loop` at commit `4f134c2`: the factory after the fixes
  for [review 03](03-agent-factory-review.md), against `main` at `586c5a4`
- Brief: [`04-agent-factory-fixes-review-prompt.md`](04-agent-factory-fixes-review-prompt.md)

As in review 03, the task's checkout did not hold the branch; the reviewer identified
the attached `git archive` of `4f134c2` by its embedded commit id and reviewed that tree
offline, running code in disposable copies. Part 1 of its output judges each finding of
review 03 again, Part 2 lists what it found, including in the fixes themselves.

The raw output is reproduced verbatim below, followed by the triage.

---

## Raw review output

I reviewed `factory/phase-1-loop` at **`4f134c22a209854df0ee6c042c5c055decf589da`**, identified by the attached archive’s `git get-tar-commit-id`, because the checkout was at `586c5a49b8e354540c46c5cf63ee5df354474c11`. All 621 factory tests passed in a disposable copy with the archive files indexed by Git, and all 25 advisory tests passed. I reproduced a successful low-risk run through `finish`, but also obtained accepted records with fabricated stage evidence, missing required checks and a subsequently changed spec. The fixes substantially improve the original implementation, but the triage overstates their completeness, particularly around evidence integrity, pricing and approval. I worked offline using Python 3.12.14, the existing API environment, disposable repositories and simulated GitHub and hook events, so live GitHub behavior, live Claude Code behavior and the individual commits’ history remain unverified.

## Part 1: the findings of review 03

| # | Verdict | Evidence |
|---|---|---|
| 1 | partly fixed | Changing `CLAUDE.md` after the decision now withdraws acceptance, including on a retry after a failed push. Changing the spec after `merge` still produced `closed: accepted` although a fresh scope check failed. `factory/records.py:236–249,1036–1057`. |
| 2 | partly fixed | Missing stages and ordinary stdin fallback no longer produce a merge. I obtained acceptance with zero captured verifier and approver agents by supplying the stage message files separately. `factory/records.py:327–346,536–553`, `factory/hooks/guard.py:402–403`. |
| 3 | partly fixed | One unrelated skipped check, a short check-run response and a missing PR now fail. Duplicate pages, incomplete commit statuses and unrelated jobs with matching names can still turn green. `factory/records.py:793–844`, `factory/rules.py:202–252`. |
| 4 | partly fixed | Wrong-label events, withdrawal before the initial read and a different live SHA are rejected. I reproduced a passing anchor despite withdrawal during evaluation, and a reset deleting a same-second approval. `factory/gates/approval.py:46–85`, `factory/gates/run.py:306–348`. |
| 5 | fixed | I followed the skill's builder-commit, `end build`, `gates` ordering on a full copy. All 36,980 cases ran and the run reached acceptance. The integration test now follows that ordering. `factory/records.py:287–293,624–637`, `factory/tests/test_records.py:275–345`. |
| 6 | partly fixed | The original exceptions, identical failed snapshots and empty snapshots are rejected. Removing the exception refusal broke its regression test. However, a real snapshot with 24,491 eligible outcomes having null premiums passed comparison with itself. `factory/gates/price_snapshot.py:58–75,134–149`, `factory/gates/price.py:87–103`. |
| 7 | partly fixed | The original formatter is protected. I changed `agents/guardrails.py` instead, rendered $76.00 from a $75.00 quote, and all three local gates passed. The documented engine-only boundary is reasonable, but the claimed compensating path coverage is incomplete. `apps/api/src/policypilot/agents/guardrails.py:380–399`, `factory/policy.yaml:50–61`. |
| 8 | partly fixed | Loader-package shadowing is rejected, and the originally named startup, test and lock paths are protected. An unprotected `pytest.toml` displaced the real configuration. Dynamic pricing code also escaped the loaded-file inventory. `factory/policy.yaml:63–85`, `factory/gates/price_snapshot.py:78–98`. |
| 9 | partly fixed | Invalid dates, missing files, incorrect versions and multiple locked versions fail. I reassigned an existing orjson advisory to the locked `filelock==4.3.0` and all four IDs were still emitted. `scripts/audit_exceptions.py:95–126`, `.github/workflows/ci.yml:146–158`. |
| 10 | partly fixed | Short lists, missing commit file lists, invalid renames, broken chains and moved bases now fail. A duplicate file list of the advertised length passed. The checked-out policy remains unbound to the PR base. The stated residual limitation is incomplete and should be resolved before relying on the anchor. `factory/gates/sources.py:333–370,388–433`, `factory/gates/run.py:272–318`. |
| 11 | partly fixed | The original second decision and subsequent verifier commands are rejected. I could still `commit` after `merge`, and `abort` changed an accepted run to stopped while retaining an unwithdrawn merge. `factory/records.py:204–213,617–621,1025–1057`. |
| 12 | partly fixed | The original symlink-to-environment-file and builder hard-link edit cases are denied. A hard link to a dummy `.env` remained readable, and the spec writer could write a hard-linked spec. `factory/hooks/guard.py:90–106,136–185`. |
| 13 | partly fixed | Git now reports ignored submodules, and removing the override broke the regression test. The API source loses the old kind on removal or replacement, unlike Git. `factory/gates/sources.py:61–82,258–283,344–370`. |
| 14 | partly fixed | The original empty accepted record and extra Python file are rejected. I validated a hand-written accepted folder containing only `intent.md` and `run.json`, with empty check results and an invented reviewed commit. `factory/rules.py:323–362`, `factory/records.py:1105–1137`. |
| 15 | partly fixed | The changed-lock test passes and exact import origins are checked. `-I` still included the editable installation, and the CI worktrees, installation and token-bearing gate process share a runner. The local limitation is documented accurately enough for ordinary regression testing. The CI trust boundary is understated. `factory/gates/run.py:149–167`, `.github/workflows/factory-gates.yml:66–104`. |
| 16 | partly fixed | Changing the rate alone failed. Changing the same rate and only the engine version passed with approval, with 110 differences. An effective-date change alone passed with zero differences. The documented seeder limitation is real, but the claimed version protection is insufficient to justify leaving it alone. `factory/gates/price.py:119–129,183–211`, `apps/api/src/policypilot/seed/run.py:102–122`. |
| 17 | partly fixed | Failed fetches, wrong PRs and an ordinary failed final push are handled correctly. I reproduced publication to a different configured push destination and a false “never published” report after a successful push followed by failed PR discovery. `factory/records.py:349–359,739–777,1064–1085`. |
| 18 | fixed | The original stale output-file case is handled by assigning an invocation, unlinking its output, checking identifiers and exit status, and recording failure. The regression test's invocation-number assertion is defective, and malformed result envelopes merit separate attention. `factory/records.py:641–673`, `factory/tests/test_records.py:613–627`. |
| 19 | partly fixed | The original push, `gh`, direct record-tool, MCP merge and file-output examples are denied. All documented checks were permitted. Ordinary alternative invocation and output forms still pass. `factory/hooks/guard.py:377–423,504–604`. |
| 20 | partly fixed | The previous-round prompt is rejected, and removing the prompt comparison broke its regression test. The trusted prompt is mutable, duplicate agent identities can retain old results, and incomplete additional agents are ignored. `factory/hooks/guard.py:188–208`, `factory/hooks/stage.py:112–142`. |
| 21 | partly fixed | The suffix-domain issue, original invalid-spec route and direct external intent paths are fixed. I committed a synthetic matched email through Git's working-tree encoding conversion and recorded a dummy `.env` through a hard-linked intent file. `factory/records.py:256–284,362–379`. |
| 22 | partly fixed | Empty usage, malformed JSON, incomplete counters and inconsistent duplicate counters now yield no total. An assistant entry with a null or absent message was silently omitted and a measured total remained. `factory/hooks/stage.py:57–102`. |
| 23 | fixed | Empty and comments-only documents and `version: true` are rejected. Reversing both fixes caused their regression tests to fail. The generated equality assertion still lacks explicit recursive type comparison. `factory/gates/subset_yaml.py:162–167`, `factory/gates/policy.py:80–82`, `factory/tests/test_subset_yaml.py:88–92,131–165`. |
| 24 | fixed | The revised runtime qualification is supported by the lock, checkpointer and my offline tracing experiment. Tracing off produced zero serializer calls, tracing on produced two containing synthetic input, and mypy used both serialization directions across two runs. The accompanying static tests are weaker than the triage claims. `apps/api/pip-audit-ignore.txt:14–42`, `apps/api/tests/unit/test_audit_exceptions.py:142–164`. |

## Part 2: findings

### 1. A captured verdict can be manufactured without a captured agent

- Severity: High
- File(s): `factory/records.py:305–346,509–553,689–732,921–961`, `factory/hooks/guard.py:377–423,550–604`, `factory/README.md:99–101,120–122`
- Finding: `stage_result` grants eligibility solely because `<stage_id>.message` exists. It never checks the persisted stage's `agents_captured`, result, corresponding hook entry or message digest. In disposable runs I ended both mandatory stages with zero captured agents, supplied their message files separately, and obtained `merge`, `closed: accepted` and successful validation. Direct shell redirection to protected files was denied, but the guard allowed ordinary file-writing forms of programs it considers read-only for every tested evidence path, including agent JSON, the marker, decision inputs, gate outputs and `run.json`. The documented assertion that agents are kept away from these files is false.
- Recommendation: Require exactly one matching and complete hook record, verify its role, identity, stage, round and message against a captured digest, and reject unexpected sidecars. Restrict writes to evidence independently of command-text heuristics. Where the orchestrator retains arbitrary same-user shell access, document the remaining trust assumption explicitly.

### 2. Checks can be reused after publication changes or a failed recheck

- Severity: High
- File(s): `factory/records.py:739–777,809–844,921–971,1036–1057`, `factory/rules.py:80–115`
- Finding: I ran `publish` and successful `checks` before gates and verification, then completed those stages and published again without checking the new PR head. The tool accepted the run with different checked and reviewed SHAs. In another run, a fresh `checks` invocation rejected a now-closed PR, but the earlier successful check still carried a merge. A normally completed failing poll does supersede the earlier success. There is also a race within one poll. I committed a change while the simulated check API was responding and the tool attached the earlier SHA's results to the later implementation digest.
- Recommendation: Require the documented stage ordering, invalidate checks at the start of a replacement publication or check attempt, calculate the digest from the exact queried SHA, and verify the local and remote heads again before storing results and closing. Explicitly distinguish and verify the permitted record-only commit transition.

### 3. A name and GitHub Actions app slug do not identify the required job

- Severity: High
- File(s): `factory/rules.py:197–252`, `factory/records.py:793–844`, `factory/policy.yaml:19–29`, `factory/tests/test_config.py:279–283`
- Finding: `judge_checks` collapses every job with the same display name into one result, choosing by `started_at` and ID. A successful unrelated workflow job can replace the intended failing job. A queued replacement with no start time loses to an earlier success. I reproduced both outcomes. A check-run response of 101 entries containing only 100 distinct IDs was considered complete, and a combined status reporting `state: failure`, `total_count: 101` and 100 successful statuses passed. An empty status object also passed. The check-run query does not explicitly request all attempts. Whether the anchor appears on the head remains unverified. If it does not, the normal loop cannot accept any PR.
- Recommendation: Resolve each required job to its repository, workflow, triggering event, PR, revision, run and attempt. Evaluate the latest relevant attempt, including queued jobs and required matrix members. Reject duplicate or inconsistent pages, page through statuses, check their aggregate state and count, and verify the actual anchor association on GitHub before enabling acceptance.

### 4. The implementation exception allows the reviewed contract to change

- Severity: High
- File(s): `factory/records.py:236–249,461–468,617–621,689–703,1036–1067`, `factory/gates/scope.py:33–54`
- Finding: The digest excludes the entire run folder. After a successful decision I changed the spec to disallow the implementation, used the still-permitted `commit` command, and finished with `accepted`. A new scope evaluation reported both an out-of-scope change and an edited spec. Changing the intent after the decision also closed as accepted, although a later `validate` detected the changed intent. The digest alone also cannot establish that intervening commits respected the spec-history rule.
- Recommendation: Preserve the implementation digest design, but separately freeze the intent, spec and reviewed evidence. Verify their hashes and the intervening commit history at verification, decision and closure. Permit only the expected record files and changes for each transition, and apply full folder validation before committing the final outcome.

### 5. Validation trusts summary flags even when the record contradicts them

- Severity: High
- File(s): `factory/rules.py:80–115,255–362`, `factory/records.py:1055–1057,1105–1137`, `factory/tests/test_rules.py:35–57,347–383`
- Finding: I changed only `checks[-1].passed` from false to true after a poll with one unrelated skipped job. The record still listed all eight required names as missing. `record-decision`, `finish` and `validate` accepted it. Separately, a hand-written folder containing only a valid intent and a JSON record passed with no check results, `reviewed.commit` equal to `"x"`, an approver proposal of `escalate` and a withdrawal marker on its purported final merge. The positive validation fixture itself has no check results or stage provenance for the decision.
- Recommendation: Recompute check eligibility from complete individual results and the applicable policy. Validate unique ordered stages, matching rounds and stage IDs, proposal and verdict provenance, commit and digest formats, unwithdrawn final decisions, required files and their hashes. Distinguish record consistency from authenticity, which cannot be established from self-asserted JSON alone.

### 6. The approval check can finish successfully after approval is withdrawn

- Severity: High
- File(s): `factory/gates/approval.py:39–63`, `factory/gates/run.py:233–248,281–318`, `factory/gates/sources.py:333–342`, `.github/workflows/factory-anchor.yml:16–18,43–59`
- Finding: The event name, label and current SHA checks solve the original unrelated-label case. However, my simulated anchor read an approved PR initially and an unapproved PR on its final read, then returned success for a protected change. `moved()` compares only SHAs. The PR job reads approval before pricing and never checks it again. The original labeled event is also indistinguishable from an older attempt replayed after removal and reapplication, or after the head moves away and back to the same SHA. The overlap between jobs and any later replacement of their conclusions depend on GitHub scheduling.
- Recommendation: Tie eligibility to the specific approval occurrence and workflow attempt. Recheck the live approval and head at the end of both evaluations, invalidate superseded attempts, and ensure withdrawal produces an authoritative negative result. Test delayed approval jobs against a newer withdrawal.

### 7. The reset can delete a fresh approval and can leave an uncertain one in place

- Severity: High
- File(s): `factory/gates/approval.py:66–85`, `factory/gates/run.py:321–350`, `factory/gates/sources.py:198–218`, `factory/tests/test_run.py:568–628`
- Finding: Equal-second timestamps always cause deletion, even if the label was actually added later in that second. Reaching the events limit also deletes a potentially newer approval. Between reading the events and deleting by label name, a person can remove and reapply the label, causing the reset to delete the new occurrence. Conversely, a transport error reading events fails the job without deleting, malformed live labels look absent, and a DELETE 404 is treated as success. `updated_at` being earlier than the real push can also preserve an older label. The timestamp, permissions and token-generated-event consequences depend on unverified GitHub behavior.
- Recommendation: Recheck the head and latest label occurrence immediately before removal, avoid claiming an atomic guarantee the API cannot provide, and fail the authoritative approval check when chronology or deletion cannot be established. Document the ambiguity of same-second events and the need to reapprove after uncertain resets.

### 8. Customer-facing quote text remains an unprotected pricing path

- Severity: High
- File(s): `apps/api/src/policypilot/agents/guardrails.py:380–399`, `apps/api/src/policypilot/db/models.py:380–381`, `factory/policy.yaml:50–61`, `factory/README.md:55–58`
- Finding: I added 100 minor units to the amount passed by `render_quote` to the protected formatter. The displayed monthly premium changed from $75.00 to $76.00. Scope passed for a spec naming that file, risk reported low, and all 36,980 engine cases remained identical. The policy also leaves the persistence model and some consumers of the protected components outside its coverage. Protecting the formatter alone does not protect its arguments.
- Recommendation: Protect the quote-rendering and monetary persistence paths, including their relevant package entry points. Add deterministic tests that carry a fixed quote through serialization and rendering. The demonstrated text-rendering test needs no database. Keeping the main price gate at the engine remains defensible with adequate compensating coverage.

### 9. Eligible quotes without usable premiums can still pass the price gate

- Severity: High
- File(s): `factory/gates/price.py:87–103,145–187`, `factory/gates/price_snapshot.py:58–75,118–156`, `factory/tests/test_price.py:103–138`
- Finding: `checked` requires an `eligible` key but does not validate its type or the fields it implies. Two snapshots containing only `{"eligible": true}` as an outcome passed. In the full engine experiment, returning quote copies with null premiums produced 24,491 invalid eligible cases. Identical broken snapshots passed without approval, and comparison with a healthy snapshot passed with a version change, declaration and approval. Removing one product is also explicitly treated as an approvable difference by the test, contrary to the triage's unconditional missing-product claim.
- Recommendation: Validate the snapshot schema and all outcome fields, including the monetary integers, billing period, currency, variant and breakdown values, and ineligibility reasons. Derive the expected case inventory independently from the catalog and grid. Define intentional product removal separately from incomplete pricing.

### 10. An engine version change excuses reuse of a published rate-table version

- Severity: High
- File(s): `factory/gates/price.py:119–129,183–211`, `factory/gates/price_snapshot.py:123–129`, `apps/api/src/policypilot/seed/run.py:102–122`, `apps/api/src/policypilot/services/catalog.py:148–164`, `factory/tests/test_price.py:89–100`
- Finding: Changing the Kestrel rate from `0.140` to `0.150` under table version `2026.1` correctly failed. Changing only the engine version in addition made the 110 differences approvable. Moving an effective date into 2027 without changing the version produced zero differences and passed unconditionally. The seeder still preserves any existing row with that version. The revised fixture itself publishes a future-effective table whose rate the snapshot uses immediately. The version rule in the README and triage therefore exceeds what the code enforces.
- Recommendation: Compare canonical factors and effective dates independently of price outcomes and engine versions. Reject changes to the contents of an existing table version, require a distinct version for changed data, and test reseeding and table selection at dates before and after publication. The existing seeder limitation is defensible only with an effective immutable-table check.

### 11. File-tool alias protection remains incomplete

- Severity: High
- File(s): `factory/hooks/guard.py:85–117,136–185`, `factory/records.py:362–379`, `.claude/settings.json:5–17`
- Finding: The guard permitted `Read` on an ordinary hard-link name for a dummy `.env`. The spec writer's early return also permitted `Write` on the active spec when that file was a hard link to the policy. A protected lexical name such as `docs/conftest.py` pointing to an ordinary file was editable because only the resolved high-risk path is evaluated. The intent-file command independently accepted a hard-linked environment-file alias and committed its dummy contents. The `.env` filename check also remains case-sensitive. Actual Claude Code write mechanics and case-insensitive filesystems remain untested.
- Recommendation: Check both lexical and resolved paths, compare file identities for sensitive reads, apply multiply linked file restrictions before the spec-writer exception, and require that exception to occur during the active spec stage. Apply equivalent checks to intent-file input, preferably requiring a tracked ordinary input file.

### 12. The guard still permits ordinary operations prohibited by the agent contract

- Severity: High
- File(s): `factory/hooks/guard.py:225–300,303–346,377–423,479–604`, `.claude/agents/builder.md:33–38`
- Finding: I tested command strings without executing the external operations. The builder was allowed the module invocation of `factory.bin.run_record`, `git commit --amend`, pytest's JUnit output option and Ruff's output-file option targeting protected paths. The factory gate's own JSON-output argument is exempt from write checks. A normal inline shell comment followed by a new command can hide the latter from the lexer because newlines are replaced before comment processing. The main conversation's `gh` parser also misses attached short label and field options and GraphQL mutations. These are ordinary syntax gaps beyond the documented inability to interpret arbitrary shell programs.
- Recommendation: Recognize both record-tool entry points, process comments before losing command boundaries, reject history rewriting for builders, validate output destinations for test and factory commands, and restrict `gh` to explicitly permitted operations during a run. Keep the existing documented checks as positive regression tests.

### 13. Stage identity and model independence are not established by the captured result

- Severity: High
- File(s): `factory/hooks/stage.py:106–142`, `factory/records.py:305–324,493–554`, `factory/hooks/guard.py:188–208`, `factory/tests/test_records.py:64–88,451–481`
- Finding: Two completed agents are rejected, but I started two, stopped one, ended the stage and stopped the other late. The first result remained eligible. Starting an already completed agent ID again in the same stage retained its previous stop and message, so an unfinished invocation yielded the old verdict. The hook uses a sanitized, truncated filename and overwrites the same entry on repeated events. The record tests also accept the same reported `model-a` for builder and verifier. The guard compares the prompt to the editable marker and does not independently bind a launch or its model to the tool's original request. Whether particular resume or model-override inputs are available depends on the live CLI.
- Recommendation: Allocate a fresh invocation identity per launch and enforce exactly one start and matching stop, including incomplete and duplicate attempts. Clear or reject prior completion state, retain raw agent identity safely, bind the launch to the canonical prompt and reviewed inputs, and check reported model independence when available. Treat unestablished provenance as ineligible.

### 14. The anchor does not establish a complete, consistent change set

- Severity: High
- File(s): `factory/gates/sources.py:258–283,313–370,388–433`, `factory/gates/run.py:272–318`, `.github/workflows/factory-anchor.yml:34–41,52–59`
- Finding: A mocked file list containing the same ordinary path twice passed with an advertised count of two. The head-tree response may omit that path entirely and it still defaults to an ordinary file. The API source consults only head modes, so removing a symlink or changing it to an ordinary file is low risk where the Git source reports high risk. The first commit's parent is not anchored to the PR comparison point, individual commit file pages have no completeness check beyond their length, and the checked-out trusted revision is never compared with the PR base. Short lists and ordinary head/base movement now fail. Actual endpoint limits, fork visibility and checkout revision are unverified.
- Recommendation: Validate unique file identities, mandatory modes and consistent tree membership, consulting both sides for removed and type-changed paths. Bind the trusted checkout and comparison to identified revisions and verify the PR's merge base and history against them. Add realistic fork, duplicate-page, old-mode and changing-base fixtures.

### 15. The pricing job shares writable trusted inputs and an execution environment with the PR

- Severity: High
- File(s): `.github/workflows/factory-gates.yml:62–104`, `factory/gates/price.py:61–84`, `factory/gates/run.py:149–167,218–248`, `factory/tests/test_price.py:221–234`
- Finding: The head `uv sync` step does not receive the explicit `GITHUB_TOKEN` environment variable. The subsequent gate process does, including the PR's own gate code during bootstrap. The pricing child receives `PATH` and `LANG` directly, then sets `SEED_DIR`. The existing test verifies that environment filtering. These processes still share a runner, writable worktrees and prior installation state, so the filtering does not isolate the token-bearing parent, trusted gate files or base results from head-controlled execution. Locally, the lock check also runs only after both snapshots have executed, and `python -I` retained the installed editable source path in my environment. The read-only permissions constrain the consequences, subject to GitHub's actual token behavior.
- Recommendation: Read approval in a trusted step or job isolated from head installation and pricing. Keep trusted gate code, grid and base result immutable across head execution. Run the head without a token, verify the evidence transfer, and check local dependency inputs before invoking either engine. Explicitly document bootstrap and installation trust.

### 16. Alternate test configuration remains low risk

- Severity: High
- File(s): `factory/policy.yaml:63–94`, `apps/api/pyproject.toml`, `.github/workflows/ci.yml:57–59`
- Finding: In a disposable copy, I added `apps/api/pytest.toml` selecting only the rating tests. Installed pytest 9.2.0 reported that it was ignoring the pytest configuration in `pyproject.toml` and selected the reduced test path. The risk policy classified the new configuration as low. `.pytest.toml`, `.pytest.ini` and package-form startup modules such as `sitecustomize/__init__.py` are also uncovered. The original individual `conftest.py` and `pytest.ini` cases are now handled.
- Recommendation: Cover every supported higher-precedence configuration filename in the relevant trees, including hidden variants and package-form startup modules. Explicitly select trusted test configuration in CI and assert the expected suites were collected.

### 17. The loaded-file inventory misses code that actually determines a premium

- Severity: Medium
- File(s): `factory/gates/price_snapshot.py:78–98,101–155`, `factory/gates/price.py:168–181`, `factory/tests/test_price.py:193–202,277–285`
- Finding: The inventory is a final enumeration of `sys.modules`, excluding the interpreter prefix, and the protection check is applied only to the head. I had the engine obtain a zero adjustment from an ordinary unprotected Python helper loaded through `runpy.run_path`. The full comparison passed with zero differences and the helper absent from `loaded`. Changing that helper's adjustment affected 1,493 cases. This required no conditional behavior based on observation. The existing test enumerates only what the reporting function already found.
- Recommendation: Enforce protected execution origins during the snapshot, covering dynamically executed project code and both sides, or restrict project code resolution to a prepared set of protected files. Add an independently observed execution fixture. Narrow the inventory claim where complete observation cannot be guaranteed.

### 18. Publication can reach the wrong destination or lose its recovery state

- Severity: Medium
- File(s): `factory/records.py:349–359,739–777,1064–1085`, `factory/tests/test_records.py:107–132,677–722`
- Finding: `repository_slug` examines the configured fetch URL with an unanchored suffix search. It does not check the effective push URL, and PR discovery occurs after pushing. With two disposable bare repositories, the push reached the second configured destination before the tool detected that the fetch origin had not moved. In another test the initial push succeeded, PR discovery failed, and a subsequent remote-read failure caused `finish` to clear the marker and report that the run had never been published. The remote branch demonstrably existed. `remote_head` conflates an absent branch with a failed read.
- Recommendation: Verify the complete effective fetch and push identities before the first push, persist publication progress immediately, distinguish absence from read failure, and retain the marker until publication state is positively established. Check the local branch before committing the final record.

### 19. A caller can choose a base that excludes pre-existing risky work

- Severity: Medium
- File(s): `factory/records.py:396–445,633–647,1152–1161`, `.claude/skills/factory/SKILL.md:36–44`
- Finding: The normal fetch failure is handled, but `new --start HEAD` and `--no-fetch` remain unrestricted. I started from a commit containing a prior `CLAUDE.md` change. All three local gates passed for the subsequent docs run. Comparing the same branch to the real disposable `origin/main` failed both scope and risk. Correctly operating independent PR checks should catch this, but the record's local evidence no longer means what the skill says it means.
- Recommendation: Require the fetched protected revision for publishable runs. Record and visibly distinguish any alternate-base or offline diagnostic mode, and prevent its evidence from supporting acceptance against a different base.

### 20. The spec overlap test misses exact paths with directory syntax

- Severity: Medium
- File(s): `factory/gates/patterns.py:38–53,67–103`, `factory/records.py:590–614`, `factory/tests/test_path_gates.py:89–128`
- Finding: `check-spec` returned success for `CLAUDE.md/`, which the actual matcher accepts for the existing file `CLAUDE.md`. It also accepted `docs/conftest.py/`, which matches the protected new filename, and the literal `factory`, which is matched by `factory/`. `may_overlap` and `reaches` disagree with the actual directory matcher. The subsequent file guard and risk gate still independently protect these paths. Allowing `docs/` without escalating for every hypothetical future `conftest.py` is a reasonable design.
- Recommendation: Check existing paths using the same matching semantics for every policy entry, and evaluate the directory pattern's own path without its trailing slash when checking explicitly named new files. Add both directions of the file/directory boundary to regression tests.

### 21. The implementation digest is not byte-exact for Git filenames

- Severity: Medium
- File(s): `factory/records.py:121–129,236–249`
- Finding: The digest reads NUL-delimited `git ls-tree` through `subprocess` with `text=True`. Universal newline translation occurs before hashing. I renamed a file containing a carriage return in its filename to the otherwise identical filename containing a newline. Git reported the rename, but both implementation digests were identical. Arbitrary non-UTF-8 filenames can also cause decoding errors before the later `surrogateescape` encoding is reached.
- Recommendation: Read and hash raw bytes throughout the tree listing, filtering only the exact byte prefix of the run directory. Test control characters, non-UTF-8 filenames, modes and moves into and out of the excluded folder.

### 22. The public-information check scans different bytes from those Git may commit

- Severity: Medium
- File(s): `factory/records.py:256–284,362–379,707–719,939–947`, `factory/public.py:17–43,79–83`, `factory/README.md:107–110`
- Finding: The scanner reads working files as UTF-8 with replacement before staging. In a disposable repository with Git working-tree encoding conversion, a synthetic email went undetected in the working file, was committed as UTF-8, and matched `public.py` when read from the commit. Common `sk-proj-` credentials, Signal links and domestic telephone formats also escaped the scanner. A normal date range, the reviewed SHA and repository URL passed. Lines such as `+2026-12-16` and `+123456789` were classified as telephone numbers. Intent and spec inputs are refused, whereas verifier and approver messages are redacted and truncated despite their descriptions as verbatim.
- Recommendation: Strictly decode and scan the actual staged blobs, then verify the committed tree corresponds to those blobs. Expand credential and contact patterns, add realistic diff and date fixtures, document redaction and truncation, and avoid treating an entire API documentation host as a personal contact link.

### 23. A public-information refusal can leave a run impossible to close

- Severity: Medium
- File(s): `factory/records.py:256–273,834–844,1025–1077`, `factory/state.py:90–107`, `factory/hooks/guard.py:610–627`, `.claude/skills/factory/SKILL.md:97–100`
- Finding: A simulated optional check whose name contained a synthetic email was copied into `run.json`. Both `finish` and `abort` then exited 5, leaving the marker active. A truncated marker separately caused `preflight` to report an active run while `abort` reported no active run. The guard continues restricting protected edits in this state. It also intentionally denies all Bash calls while STOP exists, so the CLI's special STOP-aware `abort` cannot be invoked through that hook. A person can recover outside Claude Code by preserving the scratch state, repairing the marker or offending record, and retrying closure, or by retiring the marker after determining the run is abandoned.
- Recommendation: Sanitize external metadata before persistence, write markers and records atomically, and provide a documented human recovery operation for malformed markers and uncommittable records. Preserve evidence and avoid publishing unsafe material during recovery.

### 24. Terminal decisions and returns have inconsistent transition rules

- Severity: Medium
- File(s): `factory/records.py:617–621,921–971,1025–1057`, `factory/rules.py:118–172,329–362`, `factory/tests/test_records.py:526–542`
- Finding: `commit` bypasses `opened`, and `abort` assigns `stopped` even after `merge` without withdrawing that decision. I obtained a stopped record with a live merge decision which passed validation. An unhooked verifier and unhooked approver also produced a recorded `return`, followed by a genuinely eligible second-round merge. This matches the narrower merge-only fallback rule but contradicts the broader requirement that a proposal count only when captured. The terminal-command test omits `commit` and `abort`. Updates to the marker and record on a return are separate writes, leaving an interruption window.
- Recommendation: Define one transition table for all modifying commands, including abort, commit and retry. Record explicit withdrawal for superseded decisions, require captured evidence for substantive returns, and make round advancement recoverable after interruption.

### 25. Advisory IDs are validated against a package chosen by the exception author

- Severity: Medium
- File(s): `scripts/audit_exceptions.py:47–64,67–126`, `apps/api/pip-audit-ignore.txt:44–57`, `.github/workflows/ci.yml:146–158`
- Finding: The checker correctly normalizes package names, requires a singleton locked version, enforces genuine UTC calendar dates through the inclusive 92-day boundary and rejects malformed IDs. Bash's assignment propagates the checker's nonzero exit under `-e`, and the accepted ID grammar prevents wildcard or option injection during word splitting. I confirmed that a missing file exited 1 before the simulated audit step. However, changing the first orjson advisory's pin to `filelock==4.3.0` still emitted that advisory ID. The subsequent global `--ignore-vuln` loses the package association entirely. An unrelated pin can therefore survive an orjson upgrade. The runner's actual Python version remains unverified, although Ubuntu 24.04 and the configured Python 3.12 are compatible with the standard-library imports.
- Recommendation: Match exceptions against the audit's actual findings by advisory, alias, normalized package and exact version before suppressing them. Reject unmatched or ambiguous waivers. Retain the existing complete-file validation and explicit shell failure handling.

### 26. A returned CI failure is absent from the next builder's assigned inputs

- Severity: Medium
- File(s): `factory/state.py:50–65`, `factory/records.py:853–903,939–966`, `.claude/agents/builder.md:23–24`, `.claude/agents/approver.md:28–30,46–48`
- Finding: I ran passing local gates and verification, supplied a failing `api` check, and recorded a return with a specific corrective instruction. The next builder prompt named only `verify.md` and the previous local gate report. Neither contained the CI failure or the requested fix. The instruction was in `decision.md`, which the builder is not directed to read, and the builder is explicitly told to fix only the named findings. The existing return test exercises a verifier failure, which avoids this problem.
- Recommendation: Include a round-specific decision and CI findings file in `BUILD_AGAIN`, containing the actionable return list and relevant failed checks. Exercise a CI-only return through the actual skill sequence.

### 27. Malformed assistant entries can yield a partial token total

- Severity: Medium
- File(s): `factory/hooks/stage.py:42–102`, `factory/records.py:509–527`, `factory/rules.py:311–319`, `factory/tests/test_records.py:908–972`
- Finding: Appending `{"type":"assistant","message":null}` or an assistant record without `message` to the test transcript left the measured two-request total unchanged. The code skips these entries before incrementing the incomplete counter. Empty IDs are also accepted, different models under one ID are not checked, and record validation accepts arbitrary nonnegative counter names. The actual transcript layout remains undocumented, but this failure occurs with the parser's own recognized assistant type.
- Recommendation: Classify missing or malformed assistant messages as incomplete, require nonempty request identities and consistent model and usage metadata, and validate the exact token schema. Refuse a measured stage total whenever a participating invocation is incomplete.

### 28. The tests for the advisory rationale do not establish runtime behavior

- Severity: Low
- File(s): `apps/api/tests/unit/test_audit_exceptions.py:133–164`, `apps/api/pip-audit-ignore.txt:19–42`, `apps/api/src/policypilot/agents/runner.py:249–270`
- Finding: The two tests search selected source files for literal strings. I added a programmatic LangChain `tracing_v2_enabled()` path in a copy and both tests still passed. In a separate offline experiment using the actual graph interrupted before its first node and a mocked transport, tracing produced two `orjson.dumps` calls containing the synthetic conversation input. With tracing disabled there were none. The configured mypy run produced 8,101 dumps on a fresh cache and used loads on the next run. These results support the rewritten boundary, but the tests do not enforce it. Advisory exploitability, release currency and availability of fixes were not checked offline.
- Recommendation: Add a mocked-transport serialization regression test covering the default runtime and a tracing-enabled control. Keep the static tests as early warnings, and describe their limited coverage accurately.

### 29. Several regression tests allow materially incorrect implementations

- Severity: Low
- File(s): `factory/tests/test_records.py:28–60,95–132,613–627`, `factory/tests/test_config.py:103–121,279–303`, `factory/tests/test_subset_yaml.py:158–165`, `factory/records.py:658–685`
- Finding: `assert first["invocation"], second["invocation"] == (1, 2)` checks only the truthiness of the first invocation. I changed every invocation to 9 and this regression test still passed. The fake `gh` substitutes the local HEAD into its own responses, masking independent remote movement. The bare remote does not exercise GitHub workflow association, fork behavior or permissions. The ordinary record tests reduce the grid to 1,064 cases, although the important end-to-end test uses the complete grid. The job-name test checks YAML job keys, and the committed-record test currently iterates no real records. The YAML equality test also treats Python-equal booleans and integers as equal. Separately, a gate envelope with `passed: false` and three passing subresults has no merge blocker.
- Recommendation: Assert the invocation tuple explicitly, add independent remote-head and workflow-attempt fixtures, validate the envelope against its component results, add committed-record fixtures that exercise the real folder validator, and use recursive type-sensitive YAML comparisons. Retain the full-grid integration test and add the demonstrated failure cases.

### 30. The repository still contains the owner's full name

- Severity: Low
- File(s): `LICENSE:3`, `CLAUDE.md:42–48`
- Finding: The copyright notice contains the owner's full name despite the instruction to use only the first name. This predates the factory changes. I found no apparent live credential or personal contact destination in the reviewed factory files. The broader tree's pattern matches were principally fictional telephone fixtures and public WhatsApp API documentation or service endpoints.
- Recommendation: Have the owner decide whether the existing copyright attribution is an intentional exception and reconcile the written rule with that decision. Preserve any legally required attribution.

## Claims

| Claim | Verdict | Evidence |
|---|---|---|
| A | **Does not hold** | An accepted run can use manufactured stage messages, stale check evidence or a changed spec, as reproduced through `factory/records.py:327–346,809–844,1036–1057`. |
| B | **Holds for the documented fallback** | A consumed stdin fallback is marked ineligible and cannot directly support a merge, although an existing captured file takes precedence over stdin and an unhooked return can advance the run under `factory/records.py:327–346` and `factory/rules.py:159–172`. |
| C | **Does not hold** | The label can disappear after the initial live read or an old occurrence can be replayed against an indistinguishable current state under `factory/gates/approval.py:46–63` and `factory/gates/run.py:306–318`. |
| D | **Does not hold** | Equal timestamps, excessive event counts and concurrent reapplication can remove a fresh label, while an unreadable events API can leave it in place under `factory/gates/run.py:332–348`. |
| E | **Does not hold** | Missing monetary values in eligible outcomes pass snapshot validation and can survive comparison under `factory/gates/price.py:87–103,183–211`. |
| F | **Does not hold** | A dynamically executed unprotected helper affecting 1,493 cases escaped the final module inventory in `factory/gates/price_snapshot.py:78–98`. |
| G | **Does not hold** | `CLAUDE.md/` and `docs/conftest.py/` both passed `check-spec` despite matching protected filenames under `factory/gates/patterns.py:38–53,84–103`. |
| H | **Does not hold** | Hard-linked environment-file reads and the spec-writer hard-link exception bypass the file-tool protections in `factory/hooks/guard.py:136–185`. |
| I | **Does not hold** | The comparison enforces the stored marker's prompt, with trailing newline normalization, but the marker is writable through permitted shell operations under `factory/hooks/guard.py:188–208,377–423`. |
| J | **Does not hold** | The tool scans working-tree text before Git conversion, allowing a matched committed blob, and its documented pattern coverage is broader than its implementation in `factory/records.py:256–284` and `factory/public.py:17–43`. |
| K | **Does not hold** | Complete-file parsing and ordinary error propagation work, but a real advisory can be accepted against an unrelated locked dependency under `scripts/audit_exceptions.py:95–126` and `.github/workflows/ci.yml:153–158`. |
| L | **Does not hold** | Malformed assistant messages can be omitted from a measured total by `factory/hooks/stage.py:66–83`. |
| M | **Does not hold** | A hand-written accepted record with contradictory decision evidence, empty check results and missing record files passed `factory/rules.py:338–360` and `factory/records.py:1105–1137`. |
| N | **Holds** | Under the stated GitHub assumption, I followed the documented sequence through an accepted final record with the full grid, a disposable origin and simulated successful checks, consistent with `.claude/skills/factory/SKILL.md:36–95` and `factory/tests/test_records.py:275–370`. |

## Top 5 to fix

1. **Protect and authenticate the evidence that makes a decision count** — findings 1, 5 and 13.
2. **Bind CI evidence to the intended revision, workflow and attempt** — findings 2 and 3.
3. **Freeze the reviewed contract and enforce terminal transitions** — findings 4, 19, 21 and 24.
4. **Close approval races and establish trustworthy anchor inputs** — findings 6, 7 and 14.
5. **Enforce complete pricing and immutable rate data across the customer-price paths** — findings 8–10, 15 and 17.

**Request changes. I would not approve `4f134c2` for merging as it stands.**

---

## Triage

Every finding was checked against the code before it was classified; none was rejected.
Part 1 of the output showed that the triage of review 03 called several findings fixed
that were only partly fixed; the findings of Part 2 cover each of them, so the table
below answers Part 2. Status values: **fixed** (with a regression test that fails
without the fix, commit noted), **partly fixed** (the rest is stated as a limit in
[`factory/README.md`](../../factory/README.md), with the reason here) and **not
changed** (with the reason). Result: 22 fixed, 7 partly fixed, 1 not changed, 0
rejected.

The fixes were written by the same coding agent that wrote the code under review, on the
same day, and nobody else has reviewed them. Nothing of the factory has run for real.

One fact this review did not raise changes what the factory can do now. GitHub has
blocked `pull_request_target` in public repositories by default since 2 December 2026,
unless an Actions event policy of the repository allows it; the official changelog of
2 November 2026 says so, and it was found while this triage was written. The anchor
workflow therefore starts no job in this repository until the owner allows it for
`factory-anchor.yml`, and until then the record tool records no `merge`.

| # | Finding | Severity | Status | Reason |
|---|---|---|---|---|
| 1 | A captured verdict can be manufactured without a captured agent | High | partly fixed (`21c87f5`, `fb8d8ec`) | A verdict counts only when the stage itself, at `end`, captured exactly one agent that started once and stopped inside it, and stored a digest of its message; a message file written afterwards, or changed, does not count. Still possible: an orchestrator with a shell of its own writes a hook record before `end`. The README says the guard keeps agents from those files by best effort, not that it is a boundary. |
| 2 | Checks can be reused after publication changes or a failed recheck | High | fixed (`21c87f5`) | `publish` needs the verdict and makes earlier checks count for nothing; a refused or interrupted `checks` is recorded as a failure; the digest comes from the commit that was queried, and a commit made while reading is refused. |
| 3 | A name and GitHub Actions app slug do not identify the required job | High | fixed (`21c87f5`) | A required check is `<workflow file>/<job>`, found as the job of the latest run of that workflow for the head through the Actions API; check runs count once each; commit statuses are read in full against their combined state. Not verified on GitHub: the Actions API's fields, and that the anchor's run carries the run name it was given. |
| 4 | The implementation exception allows the reviewed contract to change | High | fixed (`21c87f5`) | The digest covers the intent and the spec; only `verify.md`, `decision.md` and `run.json` are left out, and `finish` refuses commits after the gates that touched anything else. `commit` refuses after a final decision. |
| 5 | Validation trusts summary flags even when the record contradicts them | High | fixed (`21c87f5`) | `merge` and `validate` read the checks from the individual results against the policy's list, and need captured digests for every `merge` and `return`. A hand-written record that is consistent still passes: the README says the rules show consistency, not authenticity. |
| 6 | The approval check can finish successfully after approval is withdrawn | High | partly fixed (`70fc4b2`) | The anchor reads the label again after its gates and fails when it was withdrawn. The pull request job reads it once, before any code of the pull request runs, and has no token after that; the anchor is the check that reads it last. A re-run of the event that added the label, while the label is on and the head unchanged, still counts: that is the state a person approved. |
| 7 | The reset can delete a fresh approval and can leave an uncertain one in place | High | partly fixed (`70fc4b2`) | The reset looks again just before it removes the label, and leaves it when the head moved on again or the label was added anew. A label added in the same second as the push is still withdrawn (the times cannot order them). A label the reset leaves in place cannot count for a later head: it counts only in the job its own event started, for the head that event names. |
| 8 | Customer-facing quote text remains an unprotected pricing path | High | fixed (`bd1750e`) | `agents/guardrails.py`, `db/models.py`, the migrations and the entry points of those packages are high-risk paths, and `apps/api/tests/unit/test_quote_text.py` holds the written amount to fixed values without a database. |
| 9 | Eligible quotes without usable premiums can still pass the price gate | High | fixed (`8434728`) | Every outcome must hold exactly the fields of a quote with usable values, or an ineligibility with reasons, and the snapshot exactly the grid's cases for each product. A whole product added or removed stays a difference that needs a declared, approved price change. |
| 10 | An engine version change excuses reuse of a published rate-table version | High | fixed (`8434728`) | The snapshot records a digest of each table's contents; a table that changes under a version both sides publish fails whatever the engine version and the label. The seeder is unchanged: it is product code in a high-risk path and the owner's to change. |
| 11 | File-tool alias protection remains incomplete | High | fixed (`fb8d8ec`, `21c87f5`) | `.env` by file identity and in any case, protected names judged as given, the spec-writer only for its run's spec in the spec stage under that name, and the intent file must be an ordinary tracked file with one name. Not tried on a case-insensitive file system. |
| 12 | The guard still permits ordinary operations prohibited by the agent contract | High | fixed (`fb8d8ec`) | The record tool as a module, history rewrites, output options of the check tools, comments that hid the next line, `gh` attached options and GraphQL mutations. Every command CLAUDE.md documents is allowed to the builder, by test. The rules for shell commands remain a best effort. |
| 13 | Stage identity and model independence are not established by the captured result | High | fixed (`21c87f5`) | Every agent that touched a stage counts; a restarted agent drops what it left before; files are named by a digest of the id; a verifier on a model the builder used blocks `merge` where the hooks reported models. The prompt was already compared with the one the tool printed. |
| 14 | The anchor does not establish a complete, consistent change set | High | partly fixed (`a02c00c`, `70fc4b2`) | Each path once, present in the tree of its side, with its kind taken from both sides; the commits one line from the merge base. Not done: the anchor applies the base branch's tip (it records which), not the base commit the pull request names, and no test uses a response from a fork. |
| 15 | The pricing job shares writable trusted inputs and an execution environment with the PR | High | partly fixed (`70fc4b2`) | The token is now read in a step before anything of the pull request is installed or run, and the pricing step has none. A local run refuses a changed lock before running either side. Not changed: both trees are writable in one job. A change to the lock or the build configuration is a high-risk path, which the anchor judges from the base branch. |
| 16 | Alternate test configuration remains low risk | High | partly fixed (`bd1750e`) | Every file pytest reads its configuration from, in any folder, and `sitecustomize` and `usercustomize` as packages are high-risk paths. Not done: CI does not pin its configuration with `-c` or count the tests it collected. |
| 17 | The loaded-file inventory misses code that actually determines a premium | Medium | fixed (`8434728`) | An audit hook, installed before anything of the tree runs, lists every file the interpreter opens or imports; the review's `runpy` helper is caught. What a native library reads is out of its reach. |
| 18 | Publication can reach the wrong destination or lose its recovery state | Medium | fixed (`21c87f5`) | Origin must push where it fetches from; the slug is matched in full; a successful push is recorded at once; a remote that cannot be asked is not taken for one without the branch; the branch is checked before the final commit. |
| 19 | A caller can choose a base that excludes pre-existing risky work | Medium | fixed (`21c87f5`) | A run started with `--start` or `--no-fetch` is recorded and never accepted. |
| 20 | The spec overlap test misses exact paths with directory syntax | Medium | fixed (`a02c00c`) | A pattern without wildcards is matched as the path it names, as a file and as a folder; existing files with the gates' own matching. |
| 21 | The implementation digest is not byte-exact for Git filenames | Medium | fixed (`21c87f5`) | The tree listing is read and hashed as bytes. |
| 22 | The public-information check scans different bytes from those Git may commit | Medium | fixed (`21c87f5`, `f556330`) | The tool scans what git stages; dates and diff digits are no longer telephone numbers; documentation hosts are not contact links; `sk-proj-` keys and Signal links are found; verify.md and decision.md say what is replaced and cut. Domestic telephone formats are not recognised. |
| 23 | A public-information refusal can leave a run impossible to close | Medium | fixed (`21c87f5`) | Names from the GitHub API are recorded with matches removed; `abort` closes a run whose record cannot be committed and removes a marker that cannot be read; marker and record are written atomically; the README says how to abort while `factory/STOP` exists. |
| 24 | Terminal decisions and returns have inconsistent transition rules | Medium | fixed (`21c87f5`) | `commit` refuses after a final decision, `abort` withdraws a merge, a `return` needs captured evidence, and an interrupted return is finished by the next command. |
| 25 | Advisory IDs are validated against a package chosen by the exception author | Medium | fixed (`9458238`) | pip-audit ignores nothing; the script accepts a finding only by an entry for that advisory, package and version, and fails on an entry that accepts nothing. |
| 26 | A returned CI failure is absent from the next builder's assigned inputs | Medium | fixed (`21c87f5`) | A return writes the approver's reasons and the failed checks to a file that the next build prompt names. |
| 27 | Malformed assistant entries can yield a partial token total | Medium | fixed (`21c87f5`) | An assistant line without a message, an empty id or two models under one id leave the total empty; a total has exactly the five counts. |
| 28 | The tests for the advisory rationale do not establish runtime behavior | Low | partly fixed (`9458238`) | A test now builds the assistant's graph with no tracing variables and checks that tracing stays off with no fallback in code, with a control. Not done: a serialization test of a real turn, which needs the database and the model path; the exceptions file says what the tests show and what they do not. |
| 29 | Several regression tests allow materially incorrect implementations | Low | partly fixed (`21c87f5`, `26a76c4`) | The invocation assertion is real, a gate run that did not pass as a whole blocks `merge`, the YAML comparison is type-sensitive, and the job test checks names. Not done: a stand-in GitHub that moves on its own; the committed-record test still has no record to read until the first run. |
| 30 | The repository still contains the owner's full name | Low | not changed | `LICENSE` stays as it is by the owner's instruction. `CLAUDE.md` now says that the naming rule applies to what an agent writes and that `LICENSE` stays. |

### The fourteen claims

| Claim | Reviewer's verdict | Now |
|---|---|---|
| A | does not hold | Findings 1, 2 and 4. Still open: a hook record written by hand before `end` (finding 1). |
| B | holds for the documented fallback | Unchanged; a stored message now also has to match the stage's digest. |
| C | does not hold | Finding 6: the anchor reads the label again at the end. |
| D | does not hold | Finding 7: still withdraws in the same second, by design; looks again before removing. |
| E | does not hold | Finding 9. |
| F | does not hold | Finding 17, except for what a native library reads. |
| G | does not hold | Finding 20. |
| H | does not hold | Finding 11, on this file system. |
| I | does not hold | The guard compares the agent's prompt with the text the tool keeps in the marker, which a shell of the orchestrator's own could rewrite. |
| J | does not hold | Finding 22; the README now says what the check covers and does not. |
| K | does not hold | Finding 25. |
| L | does not hold | Finding 27. |
| M | does not hold | Finding 5, for consistency; not for authenticity. |
| N | holds | Still holds in the tests. On GitHub it does not, until the owner allows `pull_request_target` for the anchor. |

### Third pass

Codex checked the fixes once more, at `f649a77`, on 16 December 2026, and again asked
for changes. That pass answered in Persian, as a summary rather than a list of findings,
so it is not reproduced here; this repository is written in English. It reproduced five
problems in disposable repositories, with simulated GitHub answers, and found no
evidence that they had happened in this repository. It also confirmed that the Actions
policy the owner set for `factory-anchor.yml` is right.

| Problem | Severity given | Status |
|---|---|---|
| A green poll of the checks stood in for a later one that GitHub could not answer | High | fixed (`8cafd66`, `2a21b21`): a poll records "being read" before anything else, so a poll that is refused or cannot finish leaves a failure |
| A green `factory-anchor` run of another pull request at the same commit counted | High | fixed (`8cafd66`): `pull_request` runs must list this pull request; the anchor's run name carries its number |
| With several push URLs, git pushed to a second place as well | High | fixed (`8cafd66`): exactly one fetch URL and one push URL, the same |
| A failed check was hidden by a newer check of the same name | Medium | fixed (`8cafd66`): grouped by name and check suite |
| Work changed after the review could be published before the change was noticed | Medium | fixed (`8cafd66`): `publish` refuses unless the work and spec are what the verifier read |

Each fix has a test that fails when the fix is undone. As with the rest of this
triage, the fixes were written by the coding agent and have not been reviewed by
anyone else.
