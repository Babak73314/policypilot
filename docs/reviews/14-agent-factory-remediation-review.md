# Review 14: Codex targeted verification of the remediation of review 13

- Date: 2026-12-18
- Reviewer: OpenAI Codex, as a cloud task, run once. The model and its settings were
  not recorded.
- Scope: branch `factory/phase-1-loop` at commit `5a5ebb4`: the twelve commits that
  answered the eleven findings of [review 13](13-agent-factory-remediation-review.md)
  (`74b5986` to `5a5ebb4`), on top of `ff5c792`, against `main` at `586c5a4`
- Brief: [`14-agent-factory-remediation-review-prompt.md`](14-agent-factory-remediation-review-prompt.md)

This is a targeted verification, not a general review: the brief asked the reviewer to
check only the fixes for review 13's eleven findings and any regression they
introduced. It is the thirteenth independent review of the factory, numbered 14 here
because 05 is the remediation report. The brief recorded here is the one the author
prepared on 18 December 2026 and left in the review package of `5a5ebb4`. The owner
supplied the review's output in a message that held only that text; the text as sent
to the reviewer was not among it, so whether the brief was sent unchanged is not
recorded. The output below is that text, copied unchanged; it opens with its own
title.

The commits were not on GitHub when the review ran. The reviewer cloned the attached
Git bundle with its whole history (step 3 of the brief) and reviewed that clone
offline: it ran 964 of the factory's tests (every test of `test_guard.py`,
`test_path_gates.py`, `test_run.py` and `test_rules.py`, and 113 selected record-tool
tests; all passed), repeated each fix's parent comparison, and probed the fixes with
disposable repositories, actual pytest, Git and ripgrep, synthetic hook events and
stand-in GitHub responses. Its table judges each of the eleven findings again, its
"Regressions" lists four, its "Documentation" names the README sentences that say more
than the code does, and it ends with what must change before merging.

The review is reproduced verbatim below, followed by the triage, which is the author's
and not part of the review.

---

## Raw review output

# Review 14 — PolicyPilot PR #1

I used **step 3** of the brief. The local checkout was at `586c5a4` and lacked both review commits, so I verified the complete Git bundle and cloned it offline into `/tmp/review` at `5a5ebb469c37c4acf7216f041a8306a49da803ad` on `factory/phase-1-loop`. **Hold the merge.** The history check now stops the reverted change from reaching the receiving repository, but a filtered search still selected the protected test file, and several other checks still fall short of the guarantees made in `ff5c792..5a5ebb4`.

| # | Verdict | Evidence | Variant not covered |
|---|---|---|---|
| 1 | partly fixed | Both forms of `--log-file` targeting `factory/README.md` were denied. After a real write, commit, revert and in-scope test commit, scope failed, `publish` exited 1 and the local bare origin lacked the intermediate commit even after `finish`. See `factory/hooks/guard.py:86–90,942–980`, `factory/gates/scope.py:61–100,151–154`, `factory/records.py:1325–1357`. | The long form of pytest's existing `-o` option passed the guard. It emptied the fixture README. The publication defense held. |
| 2 | partly fixed | Write, Edit and NotebookEdit on `.git/info/attributes` were denied before either the binary-diff or CRLF override could be installed. Branch-creating checkout with a trailing separator was denied. A real path checkout, staging and committing remained allowed. See `factory/hooks/guard.py:461–519,721–725,993–1050` and `factory/tests/test_guard.py:1142–1252`. | Git created a branch with a display flag present and added a local remote with a verbosity flag present. The guard allowed both. Neither action needed a variable or script. |
| 3 | partly fixed | Direct Read and the original filter for Grep and Glob `**/.en[v]` were denied. On the same ignored synthetic file, both guard calls allowed a negated character class and case-sensitive ripgrep returned the marker. See `factory/hooks/guard.py:569–590,633–665`, `factory/tests/test_guard.py:1278–1317`. | Lowercasing a negated class changes its exclusions. This was an explicit file filter inside the tree, independent of the accepted unfiltered-search limit. |
| 4 | fixed | Two identical valid Agent prompts were admitted. One missing builder transcript yielded two captured agents, one unreported ID and `not established`. Closing and validation succeeded under the owner's policy. The verifier between stages behaved likewise. Complete reporting gave `different` and a shared model still blocked. See `factory/records.py:931–950,1004–1010,1695–1700`, `factory/rules.py:230–276`, `factory/tests/test_records.py:6911–6969`. | A decision recorded before the field existed can fail revalidation. See regression 3 and the documentation correction. |
| 5 | fixed | A late round-one builder stopped during the next build. Both rounds reported zero open agents and the valid two-round run closed accepted. An unmatched start stayed open, and a shared model blocked. The verifier variant closed both stages too. See `factory/records.py:978–1018,1085–1095`, `factory/tests/test_records.py:6813–6893`. | Also reversed the stop order and omitted the late transcript. Both rounds closed the agent and retained its missing-model ID. Validation passed with `not established`. |
| 6 | fixed | A changed timestamp under one ID and a missing old ID each caused one label deletion and a failing reset. Changing the earlier label or event type did the same. A consistent new addition stayed with exit 0. See `factory/gates/run.py:449–463,499–535`, `factory/gates/approval.py:169–204`, `factory/tests/test_run.py:1393–1440`. | none found |
| 7 | partly fixed | With IDs and counts adjusted on the selected anchor attempt, an IDs-only object and a completed reset job with an undefined conclusion both produced unfinished, non-passing polls. A skipped reset passed. The committed CI controls also cover success and queued jobs. See `factory/records.py:2432–2476`, `factory/tests/test_records.py:7064–7105`. | Whitespace alone counted as a status and the poll was green. An array or object conclusion on a completed extra job raised `TypeError`. |
| 8 | partly fixed | From an accepted record, removing the earlier poll's identities or confirming publication after the merge with an extended end made `validate` exit 1. Earlier self-consistent non-policy or empty lists still passed as documented. See `factory/rules.py:632–650,674–686,983–989`, `factory/tests/test_records.py:7107–7167`. | Explicit JSON `null` passed for each earlier identity separately, all three together, and all three in a compact poll. The accepted poll was left intact. |
| 9 | documented inaccurately | Pausing A after its note, completing B and resuming A left B's note and A's result. Approval was refused and a retry worked. A round-one decision closed accepted with marker round 55. These outcomes match the main limitation. See `factory/records.py:288–316,1530–1550,2798–2828,2876–2915,3355–3373` and `factory/state.py:176–210`. | Pausing A **before** its note inverted invocation order. Also, a marker lagging a recorded return is repaired. Two wording changes suffice. |
| 10 | fixed | Inserting an object or number in `stage_ids`, an object in `stage_id` or a list in `stopped_in` counted one running agent without a traceback, prevented merge and allowed abort. See `factory/records.py:959–965,1041–1082,1685–1697`, `factory/tests/test_records.py:6758–6784`. | none found |
| 11 | documented accurately | The supplied base has no anchor. The bootstrap procedure requires manual removal of a surviving label, a fresh label event and checks for the reviewed head. For later PRs, stale head, changed base SHA and retargeting were refused in canned runs. See `factory/README.md:650–698`, `.github/workflows/factory-anchor.yml:23–54`, `.github/workflows/factory-gates.yml:30–32,94–112`, `factory/gates/run.py:344–359`, `factory/tests/test_run.py:481–507,531–553,1179–1209`. | none found |

## Regressions

1. **Low · #2 · Read-only Git listing refused.** With the builder active, `git branch -avv` was allowed at `ff5c792` and denied at the reviewed head. Git produced the same listing with `git branch -a -vv`, which remains allowed. The guard treats this combined short option as unknown at `factory/hooks/guard.py:1037–1042`. The split form is an adequate workaround. **Before merge: no**.
2. **Low · #3 · A scoped search can be refused.** With only a root `.env` and a marker in `docs/note.md`, a repository-root search filtered by `docs/**/*` changed from allowed to denied. Ripgrep returned only the note. The comparison at `factory/hooks/guard.py:643–664` discards the directory part. Setting the search path to `docs` works. Retain the conservative refusal if necessary. **Before merge: no**.
3. **Low · #4 · Legacy accepted records can fail validation.** I generated and closed a genuinely accepted fixture with the pre-field implementation at `dcba64e`. Its original validator passed. The new reader recomputed `not established` for the same saved `different` decision and rejected it at `factory/rules.py:245–249,1344–1349`. Only `.gitkeep` exists under `factory/runs/` at this head. Keep the conservative result, document the compatibility consequence and avoid a migration for this PR. **Before merge: no** for changing the validator.
4. **Medium · #7 · A malformed extra job aborts the poll.** Add a correctly identified extra completed job whose conclusion is a JSON array or object, increment the count and read checks. Parent `9d612e4` returned the listing. At this head, direct membership in the frozen set at `factory/records.py:2465–2471` raised an unhandled exception. The command exited 1 and left the interim `being read` entry. No false approval resulted. This was a simulated response, with no evidence that GitHub emits it. Require a string before membership testing and leave the workflow unresolved. **Before merge: yes**.

The four regressions above were compared across versions. The remaining failures in the table concern incomplete fixes or documentation.

## Documentation

I compared all 24 changed hunks in `git diff ff5c792 5a5ebb4 -- factory/README.md` against the relevant code, tests and reproduced behavior. The items below identify the specific statements that need correction. A code change that makes a statement accurate closes that point.

1. **#1 · Lines 158–161.** “It denies a check or gate run that writes its output to a high-risk path” overstates output handling. Both spellings of the long pytest override were allowed. In the disposable build, `--override-ini log_file=factory/README.md` reduced the file from 54,071 bytes to zero. Recognize the long alias wherever the short form is checked, including its equals form. Test both denials and a benign output. Keep the history protections at lines 65–70 and 221–224. **Before merge: yes**.
2. **#2 · Lines 161–172 and 199–201.** The guarantees about branch listing and read-only remote operations are too broad. On a local fixture, `git branch --no-color example` created a ref and `git remote -v add review-fixture ../dummy` changed local configuration. Neither changed the active branch, contacted a remote or reproduced the attribute override. A display flag alone does not establish that an operation is read-only. Check the operation and operands together, retain listing controls and leave the documented shell-indirection limitation in place. **Before merge: yes**.
3. **#3 · Lines 150–158, 533–536 and 642–643.** “A filter that can select one is denied” fails for a filtered search. In the fixture the final class in `**/.en[^V]` excludes uppercase V. The guard folds it to lowercase before matching, while ripgrep's default case-sensitive matching includes the lowercase filename. Preserve the original case-sensitive comparison alongside any conservative checks, or refuse uncertain patterns. Add a synthetic ignored-file test that confirms selection as well as the guard decision. The documented reliance on the search client's defaults for absent filters and Grep type searches is a separate, accurately stated limitation. **Before merge: yes** for the explicit filter only.
4. **#4 · Lines 239–245 and 646–647.** The phrase “whatever its agents reported” is false. A known shared model wins even when the list is missing or nonempty. Suggested wording follows. “A known shared model gives `conflict` and blocks merge. Otherwise, incomplete reporting or a missing list gives `not established`. Revalidating a legacy decision saved as `different` can therefore fail.” **Before merge: yes** for wording only.
5. **#7 · Lines 389–392.** The promise that any unusable job leaves the workflow unresolved is too strong. A status of three spaces with a null conclusion passed in a synthetic extra job, and regression 4 aborted the command. Require a nonblank status and handle non-string completed conclusions without raising. Preserve the valid queued and skipped controls. This finding makes no claim about actual GitHub response frequency. **Before merge: yes**.
6. **#8 · Lines 473–477.** “A judged poll, whole or compact, names its poll id, head commit and base commit” is false for explicit nulls. The value checks skip `None` and the presence checks test only the keys. Require valid strings for all three on judged polls. Test nulls individually in both representations and retain refused-poll controls. The earlier-policy exception at lines 463–466 and 639–641 and the confirmation ordering at lines 487–490 match observed behavior. **Before merge: yes** for judged identities only.
7. **#9 · Lines 344–354, 371–381 and 636–638.** “Polls are noted in the order they are asked for” is unsafe if read as invocation order. The process that writes the last note wins that ordering. With A paused after the fallback count but before the note, B completed, A then wrote the last note and result, and approval succeeded. This differs from the original pause after A's note where approval correctly failed. Also, `opened()` repairs a marker still pointing to an already returned round before rejecting any remaining mismatch. I reproduced recovery from 1 to 2. Suggested wording follows. “Request order is the order notes are written under the poll lock. Invocations can overlap before that point. If the latest result and note disagree, repeat checks. Commands using `opened()` first complete an interrupted return and reject any remaining round mismatch. Closing uses the recorded decision and run state.” **Before merge: yes** for wording only. No locking change is needed.

The remaining changed operational statements checked out within this scope. For #10, the hook legitimately uses null for an absent individual stage outside that stage (`factory/hooks/stage.py:147–148,184–191`). The rejection applies to non-text entries in the ID list and malformed populated individual IDs. For #6, the already stated unreadable-first-listing exception remains. For #11, the bootstrap distinction and new-event requirement agree with `pr1-description.md:23–30` and `pr1-comment.md:12`. The owner must review the final head, remove a surviving old label, add it after that push and inspect fresh checks. A moved base needs a new event. The bootstrap PR has no anchor or reset to wait for. Later PRs require the anchor identifying the current base and reviewed head.

## Verification evidence

### Tests against the immediate parents

I extracted each parent from the verified clone into a separate temporary directory and overlaid only the test files from the corresponding fix. Counts below use the literal committed assertions. The last column records what those assertions establish and where an incorrect implementation could still pass.

| Finding | Fix on parent | Failed / passed | Failure reason and test sensitivity |
|---|---|---:|---|
| 10 | `74b5986` on `ff5c792` | 4 / 0 | Three unhashable values raised and the numeric element counted zero. The running count, no merge and successful abort exclude merely swallowing the exception. |
| 5 | `dcba64e` on `74b5986` | 3 / 1 | Two stale open counts and a missing model. The unmatched control and conflict check catch clearing all open records or discarding late evidence. |
| 4 | `06d5657` on `dcba64e` | 12 / 1 | Three unit and three integration cases misclassified independence. Four malformed lists passed. Two integration cases accessed the absent new field. Count-only assertions could miss a wrong ID. I also checked the late ID across rounds. |
| 2 | `3ca52bd` on `06d5657` | 56 / 26 | All 21 file-tool cases and 35 commands were allowed. The old checkout denial and controls passed. A parser treating any display flag as proof of listing still passes. |
| 3 | `95dc864` on `3ca52bd` | 16 / 9 | Fifteen selecting filters and the outside-tree case were allowed. The tests use literal decisions and cannot establish equivalence with ripgrep's matching. |
| 1, guard | `608375c` on `95dc864` | 9 / 8 | Nine commands were allowed. The short override and seven controls already passed. A parser omitting its long alias passes. |
| 1, history | `4ecf630` on `608375c` | 5 / 3 | Three gate and two end-to-end cases passed scope incorrectly. The end-to-end tests inspect the receiving repository, so simply changing the gate message cannot suffice. They simulate the write. I also used actual pytest. |
| 6 | `9d612e4` on `4ecf630` | 2 / 1 | Both contradictions kept the label. The consistent addition prevents unconditional deletion from passing. The label and type changes were separate probes. |
| 7 | `0adc60d` on `9d612e4` | 4 / 3 | Four invalid extra jobs produced green polls. A truthiness check on status and unguarded set membership still pass. |
| 8 | `9579cad` on `0adc60d` | 5 / 1 | Four unit cases returned no problems. CLI validation accepted both damaged records in the fifth test. A keys-only implementation passes these examples. |

The literal parent runs produced **114 behavioral failures, two setup failures and 53 passes**. I found no failure explained solely by wording. For #4 I separately removed only the three assertions reading the new field in a temporary copy of the integration tests. The adapted run produced three behavioral failures and two passes. The existing unit helper changes populate the list for fully reported stages. No prior assertion was removed. Findings 9 and 11 changed documentation and had no new code tests to transplant.

### Head coverage and limits

At `5a5ebb4`, **964 distinct tests passed**, including **all 169 new `r13_` cases**. This was a targeted run. I used Python 3.12.14 from the checkout's API virtual environment, pytest 9.2.0, Git 2.56.1 and ripgrep 15.2.0. I set `PYTHONDONTWRITEBYTECODE=1`, disabled the pytest cache and used isolated temporary repositories. The 851 cases across `test_guard.py`, `test_path_gates.py`, `test_run.py` and `test_rules.py` ran in full. The 113 selected `test_records.py` cases covered the affected paths, including repeat publication, interrupted polls, retry after failed closing push, multiple rounds, approval races and genuine accepted records. The same-second control is at `factory/tests/test_rules.py:1769–1789`.

The record-test selections below are independent pytest `-k` expressions. Each ran from `apps/api` against `../../factory/tests/test_records.py` with `-q -p no:cacheprovider`.

```text
r13_10 or r13_4 or r13_5 or r13_8
r13_1_a or r13_7 or r12_2 or r12_3 or r12_8 or r12_9 or r12_11 or r11_9 or r11_10
f07 or f02 or f04 or f05 or publishing_again or skills_own_order or r10_2 or r09_2 or r11_6 or r11_3 or r06_2 or r10_8
return_interrupted or f03_an_unreachable or r11_2_ or r12_6_ or r10_6_ or r08_5_the_jobs or r07_7_ or r12_4_
```

The additional probes in the findings table are separate from the pytest totals. Git operations and the pytest log write used disposable local fixtures. The hook received simulated events. The search comparison used a synthetic marker, and Actions responses came from the repository's test doubles. These checks cannot establish live Claude Code behavior, GitHub event delivery or CI status. I made no change to either checkout and performed no network operation.

### Bounded completion criteria

Retest only the five affected code paths against the specific failing variants above, with their neighboring passing controls. Check the two wording corrections for #4 and #9. Preserve the documented limits for unfiltered searches, earlier policies and overlapping polls. No new storage, policy redesign, historical migration or general audit is needed for this decision.

## Outside this verification

None.

**HOLD — Before merging `5a5ebb4`, fix #1, #2, #3, #7 (including regression 4) and #8, correct the wording for #4 and #9, then apply the bootstrap owner procedure to the resulting head.**

---

## Triage

This section is the author's remediation and triage. It is not part of the review.

The review asked, before merging, for code fixes to findings 1, 2, 3, 7 (with
regression 4) and 8 and for the wording of findings 4 and 9 to be corrected, and set
its own bound: retest only those code paths, with their neighbouring controls; no new
storage, policy redesign, historical migration or general audit. This round kept to
that. Each code fix starts from the review's failing variant, written as a test that
fails on the commit before the fix; the fixes change existing functions only and add
no state, lock, record field or dependency. Result: five findings and two regressions
fixed in code, two findings and one regression resolved in the documentation, one
regression kept as a stated conservative refusal, none rejected, none unresolved.
Findings 5, 6, 10 and 11, which the review judged fixed or accurately documented, were
not changed.

The fixes were written by the same coding agent that wrote the code under review, on
18 December 2026, and nobody else has reviewed them. Nothing of the factory has run for
real: no factory run, no live Claude Code session and no live GitHub workflow of the
factory. The tests use canned GitHub answers, synthetic hook events, a synthetic
marker in place of any secret, disposable repositories and local bare remotes; one
test also runs ripgrep where it is installed.

| Item | Review 14 | Severity | Before merge | Disposition | Commit |
|---|---|---|---|---|---|
| Finding 1 | partly fixed: `--override-ini` passed | (High in review 13) | yes | Fixed in code | `e17bdee` |
| Finding 2 | partly fixed: display options taken as reading | (High in review 13) | yes | Fixed in code | `982f233` |
| Finding 3 | partly fixed: `**/.en[^V]` passed | (High in review 13) | yes, the explicit filter | Fixed in code | `221331a` |
| Finding 4 | fixed; one README phrase false | (High in review 13) | yes, wording only | Documented limitation (wording corrected) | `d99c437` |
| Finding 5 | fixed | (Medium in review 13) | no | Already addressed, with evidence (the review's) | none |
| Finding 6 | fixed | (Medium in review 13) | no | Already addressed, with evidence (the review's) | none |
| Finding 7 | partly fixed: a status of blanks passed | (Medium in review 13) | yes | Fixed in code | `0ffd9c5` |
| Finding 8 | partly fixed: null identities passed | (Medium in review 13) | yes, judged identities | Fixed in code | `4d06b5e` |
| Finding 9 | documented inaccurately | (Medium in review 13) | yes, wording only | Documented limitation (wording corrected) | `d99c437` |
| Finding 10 | fixed | (Medium in review 13) | no | Already addressed, with evidence (the review's) | none |
| Finding 11 | documented accurately | (Medium in review 13) | no | Already addressed, with evidence (the review's) | none |
| Regression 1 | `git branch -avv` refused | Low | no | Fixed in code | `982f233` |
| Regression 2 | a scoped filter refused | Low | no | Documented limitation (the conservative refusal stays) | `d99c437` |
| Regression 3 | a legacy "different" fails revalidation | Low | no, for the validator | Documented limitation (no migration) | `d99c437` |
| Regression 4 | a non-text job conclusion raised | Medium | yes | Fixed in code | `0ffd9c5` |

### Each item

**Finding 1. Fixed in code.** Files: `factory/hooks/guard.py` (`_OUTPUT_OPTIONS`,
`output_targets`), tests in `test_guard.py`. `--override-ini`, the long form of
pytest's `-o`, is now an output option of pytest, and its value is read like `-o`'s:
the file is the part after `=`, in both spellings (`--override-ini log_file=PATH` and
`--override-ini=log_file=PATH`). Tests: the four spellings the review used, from the
repository root and from `apps/api`, refused as writing to a high-risk path; controls
for a log file outside the tree, an ini option that names no file, a cache folder
outside the tree and the short form to an allowed file. pytest does not accept a
shortened long option (`--override-in` is an error), so no shortened form was added.
Residual: the command rules read the command text, as before.

**Finding 2 and regression 1. Fixed in code.** Files: `factory/hooks/guard.py`
(`metadata_rule`, the new helper `lists_only`, `_GIT_READ_FORMS`, `_GIT_CONFIG_READS`
and two constants beside `_GIT_LISTING`), tests in `test_guard.py`. `git branch` and
`git tag` now pass only when every option lists or changes how a listing looks and
either an option puts the command in its listing mode (`--list`, `-l`, `--contains`,
`--no-contains`, `--merged`, `--no-merged`, `--points-at`; for a tag also `-n` with or
without its count and `-v`, which verifies) or no name is given; the value of `--sort`
or `--format` may be the next word. A combined short option of `git branch` made of
`a`, `l`, `r` and `v` is read letter by letter, which lets `git branch -avv` (refused
since review 13, regression 1) and `git branch -rv` list again. `git remote` passes only
bare or with `show` or `get-url`, a `-v` or `--verbose` anywhere not deciding. `git
config`'s display options (`--show-origin`, `--show-scope`, `--name-only`, `--null`,
`-z`) no longer count as reading; the existing rule (a write option refuses, a read
option or a `get` or `list` subcommand reads, otherwise one key and no value) decides.
The helper is a function over the argument list the guard already splits, not a
parser. Each refused command was run in a disposable repository with Git 2.43 first:
`git branch --no-color example`, `-v`, `-vv`, `--sort refname`, `--sort=refname`,
`--format X` and `--column` each created a branch; `git tag --no-color`, `--sort=` and
`--column` each created a tag; `git remote -v add`, `--verbose add`, `-v set-url` and
`-v remove` changed the remotes; `git config -z`, `--null` and `--show-scope` with a
key and a value set it. Tests: those 17 commands refused; 31 controls allowed (listing
forms of `branch` and `tag` with and without patterns, `git branch -avv`, `-a -vv`,
`-rv`, `git tag -n3`, `git tag -v v1`, `git remote`, `-v`, `show`, `-v show`,
`get-url`, and reads of `git config` with display options). Residual: a listing in a
form these rules do not read is refused though it only lists (Limits).

**Finding 3. Fixed in code.** Files: `factory/hooks/guard.py` (`selects_env_file`),
tests in `test_guard.py`. A filter's last part is now matched against the names of the
tree's `.env` files both as written (as a case-sensitive search reads it) and with both
cases folded (as a case-insensitive one may), and the search is refused if either
matches; before, only the folded form was tried, so `[^V]` became `[^v]` and excluded
`.env`. Tests: four negated-class filters refused for Grep and Glob, among them the
review's `**/.en[^V]`; a test that runs ripgrep on a synthetic ignored `.env` file and
checks that `**/.en[^V]` does return its marker and is refused, and that `**/*.md` does
not return it and is allowed (it is skipped where ripgrep is not installed; it ran
here, with ripgrep 14.1); three controls that exclude the name in its own case.
Residual: the filter is still judged by its last part, so a scoped filter such as
`docs/**/*` over the whole tree is refused when the tree has a `.env` (regression 2,
kept); a search without a filter relies on Claude Code's search, as before; the
matching was compared with ripgrep's, not with Claude Code's own search.

**Finding 4 and regression 3. Documented limitation (wording corrected).** File:
`factory/README.md`. The review found the code right and one phrase false: a model
known on both sides gives "conflict" even where an agent reported none. The README now
says that first, then that incomplete reporting or a missing list gives "not
established", and that revalidating a decision saved as "different" by a record
written before `models_unreported` existed therefore fails. No such record is in the
repository (`factory/runs/` holds only `.gitkeep`); no migration is made, as the review
advised. No code changed.

**Findings 5, 6, 10 and 11. Already addressed.** The review judged each fixed (5, 6,
10) or accurately documented (11), found no uncovered variant, and repeated each fix's
parent comparison with the triage's result. Nothing was changed.

**Finding 7 and regression 4. Fixed in code.** Files: `factory/records.py`
(`_readable_job`), tests in `test_records.py`. A listed job's status must now be text
that is not blank, and a completed job's conclusion text that the API defines; the
membership test runs only on text, so a list or an object no longer raises. Such a job
leaves the workflow unresolved and the poll unfinished, as a missing status did.
Tests, end to end through `checks`: a status of three blanks, a conclusion that is a
list and one that is an object, each leaving the poll unfinished with no approval and
no return spent; controls for a skipped and a queued extra job, which finish green and
close accepted. The review's other controls (a successful job, the earlier missing
fields) stay in review 13's test.

**Finding 8. Fixed in code.** Files: `factory/rules.py` (`_poll_problems`), tests in
`test_rules.py` and `test_records.py`. A judged poll's `poll`, `head_commit` and
`base_commit` must now be present and not null (the value checks above them already
require text of the right form when a value is given). Tests: each of the three made
null, and all three together, in a whole and in a compact earlier poll, refused by
`validate_run`; end to end, `validate` exits 1 for each of the three made null in a
whole and in a compact earlier poll of a genuine accepted record, and exits 0 for the
same earlier poll with its identities. Controls: refused polls as the record tool
writes them (one without a poll id, one being read) and an earlier judged poll, whole
and compact, still validate. The earlier-policy exception and the confirmation order
the review found accurate are unchanged.

**Finding 9. Documented limitation (wording corrected).** File: `factory/README.md`.
The README now says that request order is the order the notes are written under the
poll lock, that two `checks` can overlap before that point, that the record's latest
poll may then not be the one the note names and approval is refused until another poll
(a usable result can be lost, never taken over), what to do (run `checks` again), and
that the commands that open the run through its marker first complete an interrupted
return before refusing a remaining round mismatch, while closing goes by the recorded
decision and the run's state. No code changed; the owner's decision for review 13
(documentation before another concurrency mechanism) stands.

**Regression 2. Documented limitation.** The review advised keeping the conservative
refusal if necessary. It stays: judging a filter by its folder part would need the
guard to list what a filter selects under the folder searched, which is more than this
round's bound. The README states it, with the workaround (search from the folder).

### How each fix was checked

Each commit's new tests were run against the code of the commit immediately before it
(the "parent"), keeping the new tests, and each failure is classified as
**behavioural** (the defect happens on the parent), **diagnostic** (the parent refused
too, with other wording) or **setup** (the test cannot run on the parent). No test of
this round needed an adaptation to run on its parent (no new field or helper is read
by a test), so the literal comparison is the only one; no failure below is diagnostic
or setup.

- `e17bdee` (finding 1), against `5a5ebb4`, `test_guard.py -k r14_1`: 4 behavioural
  (each `--override-ini` spelling was allowed), 4 controls pass.
- `982f233` (finding 2, regression 1), against `e17bdee`, `test_guard.py -k r14_2`: 21
  behavioural, 27 pass. 17 of the commands that change a ref, a remote or a value were
  allowed; 4 listings were refused (`git branch -avv`, `git branch -rv`, `git tag -n3`
  and `git tag -n3 'v*'`); the other 27 controls pass.
- `221331a` (finding 3), against `982f233`, `test_guard.py -k r14_3`: 5 behavioural (the
  four negated-class filters were allowed; in the ripgrep test, ripgrep returned the
  marker and the guard allowed the search), 3 controls pass.
- `0ffd9c5` (finding 7, regression 4), against `221331a`, `test_records.py -k r14_7`: 3
  behavioural. With a status of blanks the poll finished green (`(True, True) ==
  (False, False)`); with a list or an object as the conclusion `checks` exited 1 with
  `TypeError: unhashable type`. The skipped and queued controls pass.
- `4d06b5e` (finding 8), against `0ffd9c5`, `-k r14_8`: in `test_rules.py`, 8
  behavioural (`validate_run` found no problem), the control passes; in
  `test_records.py`, the end-to-end test is behavioural: all six null cases exited 0,
  "1 run record(s) are well-formed", while its two controls validated as expected.

In all, 79 new tests: 42 behavioural failures and 37 passes on their parents.

Changes to existing tests: none. The three test files gain tests and one import
(`shutil`, for the ripgrep test); no existing line was changed or removed.

### Deferred to a later pull request

- Regression 2 and the other conservative refusals of this round: a Git listing in a
  form the rules do not read (an option they do not know, a combined short option of
  `git tag`), and a filter whose last part could select a `.env` name though its folder
  part rules out every `.env` file. Each has a form that passes. Listed under Limits as
  "Left for a later pull request (review 14)".
- Regression 3: a record written before `models_unreported` existed fails revalidation
  of a "different" decision; none exists.
- The ripgrep test is skipped where ripgrep is not installed; whether GitHub's runner
  image has it was not checked.
- Found during this round, outside the review's items: nothing. No case of the owner's
  exception B (a high-severity problem reachable by a factory agent through its tools)
  was found.
