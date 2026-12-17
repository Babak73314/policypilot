# Report 05: remediation of the fourth review of the agent factory

**This is the author's report, not an independent review.** The fixes below were made
and tested by the same author (Claude Code, working for Babak) who wrote the code under
review. An independent review of these commits has not taken place yet.

| | |
|---|---|
| Date | 16 December 2026 |
| Reviewed baseline | `5884a3f6e794baa1bdf17f983bdd54c8b2ee15f5` (`factory/phase-1-loop`, pull request 1) |
| Actual starting commit | the same, `5884a3f`, with a clean working tree |
| Target branch | `main` at `586c5a4` |
| Fix commits | `99e93cd`, `936f904`, `13fb5c8`, `fd1ffd1`, `af96596`, `e102ac3`, and the documentation commit that adds this report |
| Findings | 16 from the fourth independent review: F01 to F13 fixed here, before merging; findings 14 to 16 deferred to a later pull request |

The fourth review was made by an independent reviewer on `5884a3f`, from a prompt the
author prepared and the owner ran; that prompt and the reviewer's own text are not
recorded in this repository. Its findings reached the author as a remediation brief that names each finding, its severity, the files involved and the
regression tests it expects; the descriptions under "Defect" below follow that brief.
The previous review records (`01` to `04`) are unchanged.

## Summary

| ID | Severity | Status | Commit |
|---|---|---|---|
| F01 | High | Fixed and tested | `99e93cd` |
| F02 | High | Fixed and tested | `99e93cd` |
| F03 | High | Fixed and tested | `99e93cd` |
| F04 | High | Fixed and tested | `936f904` |
| F05 | High | Fixed and tested (against simulated API answers) | `936f904` |
| F06 | High | Fixed and tested | `13fb5c8` |
| F07 | High | Fixed and tested | `fd1ffd1` |
| F08 | High | Fixed and tested | `fd1ffd1` |
| F09 | High | Fixed and tested | `af96596` |
| F10 | Medium | Partially fixed: two platform limits remain, documented with their compensating controls | `e102ac3` |
| F11 | Medium | Fixed and tested | `af96596` |
| F12 | Medium | Fixed and tested | `fd1ffd1` |
| F13 | Medium | Fixed and tested | `936f904` |

## How each finding was handled

For every finding the author read the code, reproduced the defect through a regression
test, fixed it, and checked that the test passes. "Fails before the fix" below was
measured, not assumed: for each fix commit, a separate worktree took that commit,
put the implementation files it changed back to the version before it, and ran the
commit's new tests. Tests that still pass on the old code are the ones that check
behaviour that already worked and must keep working (the normal accepted run, an
ordinary file, a legitimate retry).

| Fix commit | Findings | The commit's new tests, run against the code before it |
|---|---|---|
| `99e93cd` | F01, F02, F03 | 18 of 21 fail |
| `936f904` | F04, F05, F13 | 28 of 31 fail |
| `13fb5c8` | F06 | 25 of 30 fail |
| `fd1ffd1` | F07, F08, F12 | `test_records.py`: 14 of 16 fail. `test_rules.py` cannot be loaded against the old `factory/rules.py` (it uses names the fix added), so there each new rule was taken out one at a time instead: the comparison with every builder (4 tests fail), the hook that keeps models (4), the pull request check (1), judging the other checks (2), binding the decision (1), the approval's preconditions (1), recording a stale proposal (4), the history check of `validate` (1) |
| `af96596` | F09, F11 | 29 of 31 fail |
| `e102ac3` | F10 | 2 of 6 fail (the read time and the reset's look after removal). The other 4 check behaviour that was already right and is now tested: taking out the bootstrap note, or making the workflow prefer the pull request's copy, makes one of them fail each |

## Findings

### F01: changes to the accepted specification (High) — Fixed and tested

- **Defect.** `publish` and `finish` compared the implementation digest before they
  committed the whole run folder, so an uncommitted change to `spec.md` or `intent.md`
  could enter the published or accepted commit.
- **Root cause.** The record tool committed the run folder as a whole; the digest
  excludes the run folder by design, so nothing compared the contract files at commit
  time.
- **Fix** (`99e93cd`, `factory/records.py`). Once the build has begun the intent and the
  spec are frozen. `contract_problems` checks both in `HEAD`, in the index and in the
  working tree against the digests the run stored; `refuse_contract_changes` lets a
  record commit change only `verify.md`, `decision.md` and `run.json`, staged or not;
  `publication_problems` recomputes the implementation digest of the actual commit and
  compares it with what the verifier read; a contract committed after a decision
  withdraws the acceptance and keeps the record local. `validate` compares `spec.md`
  with its digest.
- **Regression tests** (`factory/tests/test_records.py`):
  `test_f01_a_changed_contract_is_not_published` (spec and intent, staged and not),
  `test_f01_a_contract_changed_after_merge_is_never_committed_or_pushed`,
  `test_f01_a_contract_committed_after_merge_withdraws_and_stays_local`,
  `test_f01_a_record_only_commit_after_merge_is_still_accepted`,
  `test_f01_validate_finds_a_spec_that_is_not_the_one_checked`. Each checks the bare
  remote as well: nothing rejected reaches it.

### F02: publication through closure and recovery (High) — Fixed and tested

- **Defect.** After `publish` refused changed work, an escalation followed by `finish`
  could still push that work, and commits made and then undone after the verified
  commit could be published when the final tree matched.
- **Root cause.** `publish`, `finish` and `abort` each pushed in their own way, and the
  checks compared trees, not the history between them.
- **Fix** (`99e93cd`). Every push goes through `push_exact`. `unreviewed_since` reads
  every commit after the verified one and refuses when any of them touched more than the
  three record files, even if a later commit undid it. `finish` and `abort` push the
  closing record only when nothing but the record changed since the last publication;
  otherwise the record stays on the local branch and the tool says so. An escalation no
  longer deletes a spec once the build has begun.
- **Regression tests** (`test_records.py`):
  `test_f02_a_refused_publication_cannot_leave_through_escalation_or_abort`,
  `test_f02_abort_after_a_refused_publication_pushes_nothing_unreviewed`,
  `test_f02_content_added_and_undone_after_the_gates_is_not_published`,
  `test_f02_an_interrupted_publication_can_be_run_again`; a second round published after
  fresh verification is exercised by
  `test_f07_a_returned_run_is_accepted_after_an_independent_second_round`.

### F03: every publication destination validated (High) — Fixed and tested

- **Defect.** `close()` pushed without the destination check that `publish` used, so it
  could push to several places.
- **Root cause.** Two push paths, one of them unchecked.
- **Fix** (`99e93cd`). `remote_identity` requires exactly one fetch URL and one push URL
  for `origin`, the same after Git's URL rewriting (`git remote get-url --all` and
  `--push`). The URL is bound to the run when it starts (`run.json` `remote`) and
  `checked_destination` compares it before every push; `push_exact` pushes the one
  checked commit and reads it back from the remote.
- **Regression tests** (`test_records.py`):
  `test_f03_finish_validates_the_destination_before_it_pushes` (a second push URL, a
  second fetch URL, a `pushInsteadOf` rewrite, another destination; each checks that the
  other bare repository received nothing), `test_f03_abort_validates_the_destination_too`,
  `test_f03_an_unreachable_destination_fails_safely_and_can_be_retried`. A second push URL
  before `publish` was already refused and tested since review 04.

### F04: stale and overlapping checks polls (High) — Fixed and tested

- **Defect.** An older successful poll could overwrite a newer failed one, and a refused
  `checks` during the approval could leave an earlier green poll eligible.
- **Root cause.** Polls had no identity and wrote the record without a lock, after a
  long wait on the API.
- **Fix** (`936f904`, `factory/state.py`, `factory/records.py`). Every command that
  writes takes `state.RecordLock`. A poll gets a number and marks the round as "being
  read" before anything can refuse it, which ends any earlier green result; it releases
  the lock while it asks GitHub and records its result only if it is still the latest
  poll of the round and the run has not moved on. A poll that does not finish leaves a
  failure.
- **Regression tests** (`test_records.py`):
  `test_f04_a_green_poll_then_a_failed_read_carries_no_merge`,
  `test_f04_a_poll_refused_during_the_approval_still_ends_the_earlier_green`,
  `test_f04_an_interrupted_poll_is_recovered_by_the_next_one`,
  `test_f04_an_older_green_poll_never_overwrites_a_newer_failed_one` and
  `test_f04_a_poll_does_not_write_over_what_another_command_recorded_meanwhile`. The two
  concurrency tests order the two polls by a handshake: the fake `gh` writes a file
  when it is waiting and goes on only when the test creates another, so the order is
  set by the test, not by timing.

### F05: required jobs bound to one workflow run (High) — Fixed and tested against simulated responses

- **Defect.** Required jobs were resolved one by one, so successful jobs of different,
  failed workflow runs could combine into a green result, and the anchor's run could be
  taken from the wrong event.
- **Root cause.** The lookup went from job names to check runs, not from a workflow run
  to its jobs.
- **Fix** (`936f904`, `records.py`, `rules.py`, `factory/gates/policy.py`,
  `factory/policy.yaml`). Each required workflow is resolved once per poll to its newest
  run for the pull request's head, from the event its file runs on: the new policy key
  `pull_request_target_workflows` names `factory-anchor.yml`, every other required
  workflow must be a `pull_request` run, and a pull request cannot add to that list. Its
  jobs are read from that run attempt (`total_count`, run id and attempt checked); a job
  counts only if its run also succeeded. The runs and the pull request are read again at
  the end of the poll; anything that moved leaves it unfinished. The record names
  workflow, run, attempt, event and job of each required check.
- **Regression tests**: in `test_records.py`
  `test_f05_jobs_of_two_failed_runs_are_never_combined`,
  `test_f05_a_new_attempt_during_the_poll_leaves_it_unfinished`,
  `test_f05_a_run_of_another_file_or_event_is_not_the_required_one` (another file with the
  same job name, the anchor from `pull_request`, another pull request at the same
  commit), `test_f05_jobs_that_cannot_be_read_as_one_attempt_never_count` (missing,
  duplicate and incomplete jobs),
  `test_f05_the_record_names_the_run_attempt_and_job_of_each_required_check`; in
  `test_rules.py` `test_f05_a_successful_job_of_a_run_that_failed_or_runs_on_does_not_count`;
  in `test_config.py` and `test_path_gates.py` the event of each required workflow.
- **Assumption.** The response shapes of the Actions API (workflow runs by head commit
  and event, jobs of an attempt) are written from GitHub's documentation and the tests
  use canned answers in those shapes. No live run has confirmed them.

### F06: file-tool alias protection (High) — Fixed and tested

- **Defect.** The file-tool guard missed protected names reached through a linked parent
  folder, a reverse link, hard links in folders it skipped, and `.env` names in other
  letter cases.
- **Root cause.** The guard judged one resolved path, pruned dependency and ignored
  folders from its walk, and relied on the link count to find hard links.
- **Fix** (`13fb5c8`, `factory/hooks/guard.py`). A path is judged by every name it has:
  as written without following links, with each leading part resolved in turn, and
  fully resolved. The guard also walks the whole working tree, dependency, ignored and
  `.git` folders included, and compares the file's identity (device and inode) with the
  files every `.env` name (any letter case) and every high-risk name lead to. A file
  that exists but cannot be identified is refused. The spec-writer's exception now needs
  every name of the file to be the spec's own. `.env.example` stays readable. On this
  repository (about 32,500 files with `node_modules` and `.venv`) one walk takes about
  0.13 s.
- **Regression tests** (`factory/tests/test_guard.py`, 30 cases over Read, Edit, Write
  and NotebookEdit): `test_f06_a_protected_folder_that_is_itself_a_link_stays_protected`,
  `test_f06_a_chain_of_links_through_a_protected_folder_is_seen`,
  `test_f06_the_file_an_env_link_points_at_is_an_env_file`,
  `test_f06_the_file_a_protected_link_points_at_is_protected`,
  `test_f06_an_env_file_in_a_folder_the_guard_used_to_skip_still_counts`,
  `test_f06_a_hard_link_is_judged_by_identity_whatever_its_link_count_shows`,
  `test_f06_a_file_that_cannot_be_identified_is_not_edited`,
  `test_f06_ordinary_files_stay_usable`,
  `test_f06_the_spec_writer_writes_its_spec_only_by_its_own_name`. Only dummy files are
  used.

### F07: model independence across the run (High) — Fixed and tested

- **Defect.** Independence was checked within the current round only, and an incomplete
  usage record dropped the models it named.
- **Root cause.** `merge_blockers` compared the round's builder with its verifier, and
  `read_usage` returned the models only with a complete total.
- **Fix** (`fd1ffd1`, `factory/hooks/stage.py`, `records.py`, `rules.py`). The stage hook
  keeps every model a transcript names, whatever the completeness of its counters; an
  incomplete total stays empty with its note. `model_independence` compares the
  accepting verifier with every builder of the run up to that round and answers
  "conflict", "different" or "not established"; a conflict blocks the merge, and "not
  established" is recorded as such, never as independence. The decision records which.
- **Regression tests**: in `test_records.py`
  `test_f07_one_model_on_both_sides_blocks_even_when_its_usage_is_incomplete`,
  `test_f07_round_ones_builder_model_cannot_judge_round_two`,
  `test_f07_a_returned_run_is_accepted_after_an_independent_second_round`,
  `test_f07_the_models_are_kept_whether_or_not_the_counts_are_complete`,
  `test_f07_a_missing_transcript_names_no_model`,
  `test_f07_a_verifier_without_a_readable_transcript_leaves_independence_unestablished`;
  in `test_rules.py` `test_f07_the_verifier_is_compared_with_every_builder_of_the_run`
  (7 cases, several builder models across rounds),
  `test_f07_a_known_model_blocks_even_when_its_usage_was_incomplete`,
  `test_f07_missing_evidence_is_never_recorded_as_independence`,
  `test_f07_an_accepted_second_round_rests_on_both_builders`.

### F08: contradictory run evidence (High) — Fixed and tested

- **Defect.** `validate_run` accepted records whose parts contradicted each other.
- **Root cause.** Validation checked fields one by one and trusted summary flags.
- **Fix** (`fd1ffd1`, `rules.py`, `records.py`). Every check and commit status is judged
  from its own result; a required check is recorded once and tied to one run, attempt
  and job; the checks name the run's pull request and its published commit; a captured
  verdict or proposal comes from exactly one agent with a matching message digest; the
  intent and spec digests are digests; stages are in order; an accepted run's decision
  names the reviewed commit and the evidence it was taken on. In a full clone,
  `validate` reads the Git history the record names: the gated, published, checked and
  reviewed commits exist, follow one another, differ only in the three record files and
  hold the implementations the record names. Each rejection names what is wrong. The
  rules show consistency, not authenticity; the README says so.
- **Regression tests**: `test_rules.py`
  `test_f08_a_contradiction_in_an_accepted_record_is_named` (18 changes to a valid
  accepted record: another pull request, an unrelated checked or reviewed commit, a
  failed check or status under a green summary, a missing required result, duplicate
  contradictory results, required jobs of two runs, a result tied to no run, no agent
  captured for an eligible verdict, a capture status against its verdict, an eligible
  verdict no stage holds, invalid spec and intent digests, a stage ending before it
  started, stages out of order, a verdict without a build, a stage id used twice), `test_f08_a_green_summary_over_a_failed_result_is_not_believed`;
  `test_records.py` `test_f08_validate_reads_the_history_an_accepted_record_names`.

### F09: historical rate-table version reuse (High) — Fixed and tested

- **Defect.** Table versions were compared only between the base and the head of one
  change, so a version published earlier could come back with other contents after an
  intervening version.
- **Root cause.** The gate had no memory beyond the two snapshots it compares.
- **Fix** (`af96596`, `factory/gates/price.py`, `factory/gates/run.py`). Published tables
  are listed, by product code, version and the digest of their contents (version,
  effective date and factors, in the seeder's own serialization), in the new high-risk
  file `factory/gates/published_rate_tables.json`. Every table the head prices must be
  listed; the head's list must start with the base's entries, unchanged and in order
  (the base's entries win over a rewritten copy); a listed version never comes back
  with other contents. None of this yields to the engine version, the declaration or
  the label. The local and CI runs export the list with the priced trees. No database,
  no change to seeding.
- **Baseline.** The list was taken on 16 December 2026 from `data/seed/products.yaml` as
  committed in `a456c65`, that file's only revision in this repository's history; a
  snapshot at `a456c65` was identical to the current one (13 tables, 36,980 cases).
  What was published before that commit is not visible here and cannot be checked.
  Because the digest follows the seeder's serialization, a change to that serialization
  counts as a change to every table and needs new versions.
- **Regression tests** (`test_price.py`):
  `test_f09_a_published_version_restored_with_other_contents_is_refused` (with an
  engine-version bump, the declaration and the label),
  `test_f09_a_published_version_restored_unchanged_is_an_ordinary_difference`,
  `test_f09_a_product_removed_and_restored_keeps_its_history`,
  `test_f09_the_history_only_grows_and_holds_every_priced_table` (11 cases: an entry
  removed, reordered, rewritten or listed twice, an unlisted table, no list, an
  unreadable or malformed list),
  `test_f09_a_history_rewritten_to_match_a_changed_table_does_not_hide_it`,
  `test_f09_a_new_version_recorded_at_the_end_is_accepted`,
  `test_f09_the_committed_history_holds_every_table_of_the_real_catalog`,
  `test_f09_on_the_real_catalog_a_version_cannot_come_back_with_other_contents` (real
  snapshots: `2026.1`, then `2026.2`, then `2026.1` with a changed rate refused and with
  the original rate accepted); `test_run.py`
  `test_f09_a_historical_rate_table_conflict_blocks_with_the_label` (the pull request job
  on a real merge commit, label present: risk passes, price fails). An
  effective-date-only change under a published version is refused by
  `test_an_effective_date_changed_under_the_published_version_is_refused`.

### F10: approval guarantees and bootstrap (Medium) — Partially fixed

- **Defect.** The pull request job prices with an approval read earlier, which can be
  withdrawn after that read, and the bootstrap approval step runs the pull request's own
  gate code because `main` has no factory yet.
- **Root cause.** By design the only step with a token reads the label before any code
  of the pull request runs, and nothing reads it again in that job; the bootstrap has no
  trusted copy to run.
- **Fix** (`e102ac3`, `factory/gates/run.py`, `factory/gates/approval.py`,
  `.github/workflows/factory-gates.yml`, `factory/README.md`).
  - Token isolation is unchanged: no token reaches the step that installs or runs the
    pull request's code, and no later read was added, because it would need one.
  - The approval step records when it read the label and which event started the run;
    the gates step's note says its answer was true at that read and that a withdrawal
    after it is seen by the run the withdrawal starts (`unlabeled`, which never counts
    the label) and by the anchor, which reads the label again at its end. The record
    tool takes the newest run of each workflow.
  - The reset removes the label by name, so an addition made between its last look and
    the removal is removed too. It now reads the events once more after the removal
    and fails, so that its workflow shows red, when it sees an addition made meanwhile
    and the label gone.
  - The workflow states the bootstrap where it happens: both steps run the pull
    request's own copy only when the base tree has no gate code, which a pull request
    cannot change; the token stays read-only and in the approval step only.
  - The README gives the owner a procedure for the last check before merging.
- **Why "partially".** Two platform limits remain and are documented with their
  compensating controls: a run's answer about the label is a snapshot (compensated by
  the withdrawal's own run, the anchor and the owner's check just before merging), and
  the reset's race between its last look and the removal is made visible, not removed
  (GitHub removes a label by name). The bootstrap pull request is judged only by its own
  gate code and by the owner's review.
- **Regression tests**: `test_run.py`
  `test_f10_the_approval_step_answers_for_the_moment_it_read`,
  `test_f10_a_base_without_the_factory_is_judged_by_the_policy_the_change_brings`,
  `test_f10_an_approval_added_during_the_removal_does_not_vanish_silently`;
  `test_config.py` `test_f10_which_gate_code_runs_is_decided_by_the_base_tree_alone`
  (runs the two workflow steps' own shell text with a stand-in interpreter). Existing
  tests cover the other cases the brief lists: approval removed before the read, a
  changed head and an unrelated label event
  (`test_the_pull_request_job_counts_the_label_only_for_the_commit_it_was_added_to`),
  removal during the anchor (`test_the_anchor_fails_when_the_label_is_withdrawn_while_it_runs`),
  a stale reset (`test_a_new_head_commit_withdraws_an_older_approval`), an approval
  added again before the reset (`test_an_approval_added_after_the_push_survives_a_late_or_repeated_reset`,
  `test_the_reset_looks_again_before_it_removes_the_label`), the same second
  (`test_approval.py`) and token separation
  (`test_the_gates_workflow_needs_no_secret_and_reads_no_pull_request_text`).

### F11: malformed pricing values and ambiguous product identities (Medium) — Fixed and tested

- **Defect.** A currency such as `U1D` passed, and a product code with a space was split
  when a difference was traced back to its product, which weakened the version checks.
- **Root cause.** The currency check tested length and letters loosely, and the product
  of a difference was recovered by splitting the case text.
- **Fix** (`af96596`, `price.py`). A currency is `[A-Z]{3}`; each eligible case is priced
  in its product's currency; a product code and a table version follow a one-word
  grammar; a difference carries its product as a field, and a case that could belong to
  two products is an error. Malformed outcomes fail with or without the label. A
  priced outcome in another currency than its product, formerly an ordinary
  difference, is now an error.
- **Regression tests** (`test_price.py`): `test_f11_a_currency_is_three_capital_letters`
  (8 cases), `test_f11_a_case_is_priced_in_its_products_currency`,
  `test_f11_a_product_code_is_one_word`, `test_f11_codes_that_share_a_prefix_are_told_apart`.
  A changed premium under unchanged engine and table versions
  (`test_a_price_change_without_a_new_version_fails_even_when_declared_and_approved`) and
  missing or malformed fields were covered by earlier tests, which still pass; the
  real-snapshot comparisons run in `test_f09_on_the_real_catalog_*` and the fixture
  tests of `test_run.py`.

### F12: approval proposals bound to their evidence (Medium) — Fixed and tested

- **Defect.** An approval proposal captured before publication and checks could be reused
  once successful evidence arrived.
- **Root cause.** The approve stage had no precondition on the evidence and no record of
  what the approver had been given.
- **Fix** (`fd1ffd1`, `records.py`, `rules.py`, `.claude/agents/approver.md`,
  `.claude/skills/factory/SKILL.md`). `begin approve` needs a verdict, the published work
  and a completed poll of its checks for that work and that pull request. The stage
  keeps `evidence_digest`, a digest of the implementation, the latest gates, verdict and
  checks of the round and the pull request number; `record-decision` refuses when it
  changed, and the approver can be asked again on new evidence (not twice on the same).
  A round whose evidence cannot be completed ends with the new escalation
  `evidence-incomplete`. Return and escalation for failed checks are unchanged.
- **Regression tests**: `test_records.py`
  `test_f12_the_approver_starts_only_on_published_work_with_completed_checks`,
  `test_f12_a_proposal_does_not_outlive_the_evidence_it_was_given` (a new green poll, a
  failed poll, a republication, a new commit),
  `test_f12_the_same_evidence_is_not_put_to_the_approver_twice`; `test_rules.py`
  `test_f12_a_decision_counts_only_for_the_evidence_its_approver_was_given`,
  `test_f12_evidence_added_after_the_decision_makes_the_merge_stale`,
  `test_f12_the_evidence_digest_covers_each_input`.

### F13: missing check-suite identities (Medium) — Fixed and tested

- **Defect.** Check runs without a `check_suite.id` were grouped under one identity, so a
  newer success could hide an unrelated failure.
- **Root cause.** The grouping key used a default for a missing suite id.
- **Fix** (`936f904`, `rules.judge_checks`). Check runs are grouped as attempts at one
  check only when the name, a positive integer suite id and a positive integer app id
  are all known; otherwise each run counts on its own.
- **Regression tests** (`test_rules.py`):
  `test_f13_without_a_known_suite_and_app_a_failure_is_never_hidden` (absent, null and
  malformed suite ids), `test_f13_one_name_in_two_apps_is_two_checks`, and
  `test_of_two_runs_of_one_check_the_later_one_counts_and_a_queued_one_is_latest` for the
  legitimate retry.

## Cross-cutting scenarios

The twelve scenarios of the brief run on disposable repositories with a local bare
remote and canned GitHub answers, and check exit codes, the record, the local tree and
what reached the remote:

| # | Scenario | Test |
|---|---|---|
| 1 | A legitimate low-risk run is accepted | `test_records.py::test_a_run_in_the_skills_own_order_ends_accepted` |
| 2 | A returned run, accepted after an independent second round | `test_records.py::test_f07_a_returned_run_is_accepted_after_an_independent_second_round` |
| 3 | A changed spec reaches neither publication nor acceptance | `test_f01_a_changed_contract_is_not_published`, `test_f01_a_contract_changed_after_merge_is_never_committed_or_pushed` |
| 4 | A refused publication is not circumvented by closing | `test_f02_a_refused_publication_cannot_leave_through_escalation_or_abort` |
| 5 | A changed destination receives no push | `test_f03_finish_validates_the_destination_before_it_pushes` |
| 6 | An interrupted or overlapping poll restores no stale evidence | `test_f04_an_older_green_poll_never_overwrites_a_newer_failed_one`, `test_f04_an_interrupted_poll_is_recovered_by_the_next_one` |
| 7 | Incompatible workflow runs give no acceptance | `test_f05_jobs_of_two_failed_runs_are_never_combined` |
| 8 | A stale proposal carries no merge | `test_f12_a_proposal_does_not_outlive_the_evidence_it_was_given` |
| 9 | A failed or incomplete pricing comparison blocks | `test_price.py` (empty, failed and incomplete snapshots) and `test_run.py::test_an_error_is_a_failure` |
| 10 | A historical rate-table conflict blocks with the label | `test_run.py::test_f09_a_historical_rate_table_conflict_blocks_with_the_label` |
| 11 | An interrupted final push can be recovered | `test_f03_an_unreachable_destination_fails_safely_and_can_be_retried`, `test_f02_an_interrupted_publication_can_be_run_again` |
| 12 | Abort withdraws an acceptance that no longer stands | `test_records.py::test_abort_after_a_merge_withdraws_it` |

## Verification

Run on 16 December 2026 in a Linux container with Python 3.12 and uv, on `e102ac3` with
the documentation changes of the final commit (the test run does not read this report).
No model was called, no GitHub API was used and nothing was pushed.

| Command (from `apps/api` unless stated) | Exit | Result |
|---|---|---|
| `uv run pytest ../../factory/tests -q` | 0 | 924 passed in 566 s (755 at `5884a3f`) |
| `uv run pytest tests/unit/test_audit_exceptions.py tests/unit/test_quote_text.py tests/unit/rating -q` | 0 | 68 passed. The brief gives 42 for this selection at its baseline; no file under `apps/` changed between `5884a3f` and this commit |
| `uv run ruff check ../../factory` | 0 | all checks passed |
| `uv run ruff format --check ../../factory` | 0 | 37 files already formatted |
| `uv run mypy --config-file pyproject.toml --exclude 'factory/tests/' ../../factory` | 0 | no issues in 23 source files |
| `actionlint` on `factory-gates.yml` and `factory-anchor.yml` (repository root) | 0 | no findings |
| `python3 -m factory.gates local --repo . --base 586c5a4 --head HEAD` (repository root) | 1 | scope skipped (no run folder in this change); risk **fail**: 61 high-risk paths changed and no label, which is the expected result for this pull request until the owner approves it; price **pass**: 36,980 cases priced the same on both commits, and the history of published tables raised nothing (the base has none: the bootstrap) |

Two notes on these runs. The first local gate run used a relative `--python` path; the
pricing subprocess runs in the exported tree, so the interpreter was not found and the
gate failed on that error, as it should. With the default (absolute) path it ran as
above. The full suite is serial and takes about ten minutes.

Not run here: the API's database tests and the offline evals (no file under `apps/`
changed, and CI runs them on every push), the web checks, and anything on GitHub.

## Remaining limits

Implementation:

- The record's evidence files are local, and the guard's rules for shell commands are a
  best effort; an orchestrator that runs its own shell commands could still write hook
  records. `validate` shows consistency, not authenticity.
- The list of published rate tables begins on 16 December 2026; earlier publications are
  not visible. The seeder still leaves an existing version untouched in a database.
- `validate` reads the Git history only in a full clone and assumes a merge commit.
- The guard walks the whole working tree for each identity check (about 0.13 s here); a
  much larger tree would cost more.

Platform behaviour not verified (all tested against canned answers or local Git only):

- the Actions API shapes the record tool relies on: workflow runs by head commit and
  event, newest first, run attempts and their jobs, check suites and apps of check runs;
- that the anchor's run is listed with the run name it was given, that
  `pull_request_target` runs the base branch's copy, and that the owner's Actions policy
  of 16 December 2026 lets it start;
- the order and timestamps of issue events around a push and a label change, and what
  a removal by name does to an addition made at the same moment;
- the Claude Code hook payloads in a live session (`agent_id`, the transcript path, the
  last message), and the transcript's usage and model fields.

Deferred to a later pull request (the review's findings 14 to 16): not addressed here,
named in the brief as not needed before merging. Their text was not part of the
remediation brief the author received, so it is not repeated here.

## For the next independent review

Look first at: the lock and the poll numbering in `factory/records.py` (`cmd_checks`), the
history rules in `factory/gates/price.py` (`history_problems`), the evidence digest and
its use in `begin approve` and `record-decision`, the reset's look after removal in
`factory/gates/run.py` (`_after_removal`), and whether the README's procedure and limits
match what the code does.

## Corrections after review 06 (17 December 2026)

[Review 06](06-agent-factory-remediation-review.md) checked this report against the
code. The text above is kept as written on 16 December 2026; these points correct it.

- The statuses in the summary are the author's. Review 06 judged F09 and F11 fixed and
  the other eleven partly fixed; its findings and their triage are in that record.
- F01: "Each checks the bare remote as well" is not true of
  `test_f01_validate_finds_a_spec_that_is_not_the_one_checked`, which publishes
  nothing and looks at no remote.
- F02: `test_f02_abort_after_a_refused_publication_pushes_nothing_unreviewed` did not
  perform the refused publication its name describes. It does since `c91efb0`.
- F05: "a pull request cannot add to that list" is wrong. A pull request can name, for
  `pull_request_target`, a workflow that it adds itself; it cannot move a workflow the
  base branch already requires. That only makes its own judgement stricter: no
  `pull_request_target` run of a workflow the base branch does not hold can exist
  before the merge, so the check stays missing. The wrong-event test served its runs
  on an endpoint the tool did not read, so it passed without the event comparison; it
  does not since `6f59c54`.
- The table of tests run against the code before each fix: for `936f904`, the 14 new
  tests of `test_records.py` failed during setup, because the canned API answers lacked
  the endpoint the old code read, not because of the defects. The reviewer reproduced
  the defects themselves with compatible answers. "28 of 31 fail" therefore counts
  fixture failures as behaviour.
- F09: `test_f09_the_committed_history_holds_every_table_of_the_real_catalog` held the
  history to the current tables only, so the first legitimate new version would have
  failed it. It was corrected in `c91efb0`.
- (Added after review 07, 17 December 2026.) The F09 point above is not true either:
  after `c91efb0` the test still compared the number of history entries with the
  number of products. It was corrected in `e4c34ad`.
