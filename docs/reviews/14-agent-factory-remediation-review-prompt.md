You are an independent reviewer (Python, Git, GitHub Actions, coding-agent configuration). This is a TARGETED verification, not a general review. It checks only the fixes made for the eleven findings of review 13 of the "agent factory" in this repository, and whether those fixes introduced a regression, before the owner decides whether to merge its first pull request. You are running as a Codex cloud task in a disposable container. Today is 2026-12-18.

Answer in English, in Markdown. Your answer will be recorded in the repository word for word.

## The commit under review

Branch `factory/phase-1-loop` of `Babak73314/policypilot`, at commit `5a5ebb469c37c4acf7216f041a8306a49da803ad` (short `5a5ebb4`). Review 13 reviewed `ff5c792`; this round's commits are `ff5c792..5a5ebb4`.

Set up the tree before anything else, without the network:

1. In your checkout, run `git rev-parse HEAD`, `git rev-parse --is-shallow-repository` and `git cat-file -e '5a5ebb469c37c4acf7216f041a8306a49da803ad^{commit}'`, `git cat-file -e 'ff5c792^{commit}'`, `git cat-file -e '586c5a4^{commit}'`.
2. If the checkout holds all three and is not shallow: `git clone --quiet --no-hardlinks <checkout> /tmp/review` and `git -C /tmp/review checkout --quiet --detach 5a5ebb469c37c4acf7216f041a8306a49da803ad`.
3. Otherwise, if `policypilot-phase1-5a5ebb4.bundle` is attached and `git bundle verify` succeeds: `git clone --quiet <bundle> /tmp/review`, then check `git -C /tmp/review rev-parse HEAD` prints `5a5ebb469c37c4acf7216f041a8306a49da803ad`.
4. Otherwise, if only `policypilot-phase1-5a5ebb4.tar.gz` is attached, `gzip -dc <archive> | git get-tar-commit-id` must print `5a5ebb469c37c4acf7216f041a8306a49da803ad`; put its tree on top of `ff5c792` in a clone of your checkout (`reset` to `ff5c792`, extract, `git add -A -- . ':(exclude)docs/media' ':(exclude)docs/images'`) and do not commit.
5. If none works, stop and say what you found. Review `/tmp/review` only, and say in your first paragraph which step you used.

Rules: do not change the checkout, commit, push, comment on GitHub or add a label; do not call any model API; do not use the network. Set `PYTHONDONTWRITEBYTECODE=1` and build test repositories under `/tmp`, outside `/tmp/review`. To run tests, if `<checkout>/apps/api/.venv` exists: `cd /tmp/review/apps/api && <checkout>/apps/api/.venv/bin/python -m pytest ../../factory/tests -q -p no:cacheprovider -k <selector>`. The new tests are selected by `-k r13_<n>`; the whole suite (1,493 tests) takes about 40 minutes serially and you need not run all of it.

## What review 13 found and what was done

Review 13's output and the author's triage are in `docs/reviews/13-agent-factory-remediation-review.md`. The triage (its section "Triage", after the verbatim output) gives for each finding the owner's classification, the disposition, the commit, the files, the tests and the residual limitation, and, under "How each fix was checked", how each fix's tests fail on the commit before it. These are the author's claims, not evidence.

| Commit | Review 13 finding | Disposition claimed |
|---|---|---|
| `74b5986` | 10 | fixed in code |
| `dcba64e` | 5 | fixed in code |
| `06d5657` | 4 (adds the stage field `models_unreported`) | fixed in code |
| `3ca52bd` | 2 | fixed in code |
| `95dc864` | 3 | fixed in code; unfiltered search stated as a limit |
| `608375c` | 1 (the guard's check outputs) | fixed in code |
| `4ecf630` | 1 (the run's history in the scope gate and `publish`) | fixed in code |
| `9d612e4` | 6 | fixed in code |
| `0adc60d` | 7 | fixed in code |
| `9579cad` | 8 | fixed in code; earlier polls against the policy stated as a limit |
| `57a9927` | 9 and 11, and the README for all | documented |
| `5a5ebb4` | the record of review 13 and its brief | documentation |

The owner's scope for this round: the eleven findings only, with no new lock, state file, service, dependency or record format beyond `models_unreported`. Nothing of the factory has run for real: no factory run, no live Claude Code session, no live GitHub workflow of the factory.

## What you are asked to do

1. **For each of the eleven findings**, repeat the sequence review 13 describes (its Part 2) against this tree and say whether it is still possible. Then try the nearest variant of the same finding: another argument form, another file tool, another order of the same steps, another field of the same object. Stay within the finding.
2. **For each fix, check its regression tests**: that they fail on the commit before the fix for the reason the triage gives, and whether a wrong implementation would still pass them.
3. **Check for regressions introduced by these commits**: run the existing tests of the modules each commit changed, and look for legitimate behaviour the new rules now refuse (an ordinary check run, an ordinary search, staging and committing, a run whose spec file is changed and changed back, a run where every agent reported its model, a legitimate extra job, a genuine accepted record with several rounds, republication, retries and entries in one second).
4. **Check the documentation of these findings**: every sentence of `factory/README.md` that this round changed (`git -C /tmp/review diff ff5c792 5a5ebb469c37c4acf7216f041a8306a49da803ad -- factory/README.md`) must say what the code does. For the documented limitations (findings 3, 8 and 9) and the owner's procedure (finding 11), say whether the statement is accurate and complete.

Do not review anything outside these eleven findings and their fixes. If you notice something else, list it in one line under "Outside this verification" without investigating it.

## Output format

Start with a 2-4 sentence assessment that names the tree you reviewed.

Then a table with one row per finding, 1 to 11, with the columns `#`, `Verdict` (fixed, partly fixed, not fixed, documented accurately, documented inaccurately), `Evidence` (what you ran or read, with file and line) and `Variant not covered` (or "none found").

Then "Regressions", a numbered list of regressions these commits introduced, each with severity, file, the sequence that shows it, and "Before merge: yes | no". Then "Documentation", a list of sentences of this round's README changes that are false, if any. Then "Outside this verification" (one line each, or "none").

Mark "Before merge: yes" only for a fix that does not hold for the sequence of its finding, a regression introduced by these commits, or a statement in this round's documentation that is false. A variant that needs a same-user process outside Claude Code, or GitHub answers its documentation does not promise, and that the README already states, is "no".

End with one line: whether `5a5ebb4` can be merged once the owner's procedure is followed, or which items marked "Before merge: yes" must be fixed first.
