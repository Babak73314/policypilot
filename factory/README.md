# The agent factory

A small loop in which coding agents change this repository from a written intent, while
deterministic checks decide what is acceptable and a person approves anything risky.

> **Status on 16 December 2026: built and reviewed four times, not yet run.** The
> gates, the local guard, the record tool, the four agents and the skill exist, and
> their unit tests pass. Independent reviews on 16 December 2026 found 24, then 30,
> then 5, then 16 problems; the reviews and what was changed for each finding are in
> [review 03](../docs/reviews/03-agent-factory-review.md),
> [review 04](../docs/reviews/04-agent-factory-fixes-review.md) and
> [report 05](../docs/reviews/05-agent-factory-remediation.md), which covers the 13
> findings of the fourth review to be fixed before merging; three more wait for a later
> pull request. Report 05 is written by the author of the fixes, not by a reviewer, and
> the fixes have not been reviewed by anyone else yet. No factory run has taken place,
> the hooks have not been exercised in a live Claude Code session, and the
> base-anchored workflow has never run.
>
> **The base-anchored workflow is allowed, and has not run yet.** Since 2 December
> 2026 GitHub blocks `pull_request_target` in public repositories unless an Actions
> event policy of the repository allows it. On 16 December 2026 the owner allowed it
> for `factory-anchor.yml` only. GitHub runs that workflow from `main`, so its first
> run will be on the pull request after the one that adds it; until a run shows it,
> that it starts and that the record tool finds it are not confirmed.

## The loop

`/factory <intent>` in Claude Code starts one run. The skill in `.claude/skills/factory/`
orchestrates it and keeps all state in git through `factory/bin/run_record.py`.

| Stage | Who | What it may do |
|---|---|---|
| Spec | `spec-writer` agent | Write `spec.md` of the run: the behaviour, the paths the change may touch, and whether a price changes. Nothing else, and no commands. |
| Build | `builder` agent | Edit files inside the spec's paths, run the checks, commit. No high-risk path, no push, no `gh`, no record tool. |
| Gates | code, no model | Scope, risk and price difference (below). |
| Verify | `verifier` agent | Read-only, on a different model from the builder. Starts from the spec and the diff only. |
| Decide | `approver` agent, then code | Propose merge, return (at most twice) or escalate. Fixed rules can only make the proposal more careful. |

A recorded `merge` means "accepted for merging". A person merges. A spec that needs a
high-risk path or declares a price change is not built at all: the run ends with an
escalation before the builder starts.

## The gates

`python3 -m factory.gates --help`. No gate calls a model or needs a configured secret.

- **Scope.** A run's change may touch only the paths its spec lists, and the spec must
  have been committed on its own before the work and not edited since. A run's branch
  holds no merge commit: it is not brought up to date by merging `main` into it. A
  pull request opened by hand has no run folder and skips this gate only.
- **Risk.** A change to a path in `factory/policy.yaml` fails unless a person approved
  it with the `human-approved` label. So does a symbolic link, a submodule (or a path
  that was one), a file in a run folder that is not one of its five, and a change to
  an existing run record. The label counts only in a job that adding it started, and
  only as that job read it: on the pull request and on the head it was added to. A
  push, another label or a re-run after a push does not count it, and a push withdraws
  it. The pull request job reads it once, before anything of the pull request is
  installed or run, by the only step that holds a token, and records when; its answer
  is true for that moment. A withdrawal after that read is not seen by that job, which
  has no token left to ask again: the withdrawal starts a run of its own, which never
  counts the label, and the anchor reads the label again after its gates have run. The
  record tool takes the newest run of each workflow.
- **Price difference.** A fixed grid of about 37,000 inputs is priced with the rating
  engine and seed tables of the base commit and of the head commit. Any difference
  fails unless the spec declares `price_change: true` and the label counts. A rate
  table is published by adding its product code, version and the digest of its
  contents (version, effective date and factors) at the end of
  `factory/gates/published_rate_tables.json`. Every table the head prices must be
  listed there, the list only grows (the base's entries win over a rewritten copy),
  and a listed version never comes back with other contents, even after another
  version was published in between, whatever the engine version, the declaration and
  the label say. A side that cannot be priced completely, every case of the grid for
  every product with a well-formed outcome, fails whatever the label says, and so does
  a pricing run that opened or imported a file of the tree the policy does not
  protect. A currency is three capital letters, each case is priced in its product's
  currency, and a product code is one word.
  The grid lives in `factory/gates/price_inputs.json`, not in the unit tests, so
  editing the golden file cannot hide a change.

The price gate prices what the engine returns for the table each product defines. It
does not exercise the services that pick a rate table and store a quote, the seeding of
the database, the table in force on a given date, or the code that writes an amount in
a reply. Those files are high-risk paths instead, so a change to them needs a person,
and `apps/api/tests/unit/test_quote_text.py` holds the written amount to fixed values.

The gates run three times: locally during a run, in `factory-gates.yml` on the pull
request, and (scope and risk) in `factory-anchor.yml`, which GitHub runs from the base
branch's copy of the workflow, the gate code and the policy. That last copy is what a
pull request cannot edit. It never checks out or runs the pull request's code: it reads
the changed files through the API, checks that the list is as long as the pull request
says, and fails if the pull request moved while it was being read.

The pull request that first adds the factory is the exception, the bootstrap: the base
branch has no gate code and no policy yet, so both steps of `factory-gates.yml` run the
pull request's own copy (the approval step with the job's read-only token), the result
says "Bootstrap", and the anchor does not run. Which copy runs is decided by the base
tree alone, which a pull request cannot change. Only the owner's review stands behind
that pull request; the procedure below says what to look at.

The anchor's runs are listed for the base branch's commit, not for the pull request's
head, so they do not appear among the head's checks. Its run name ends with the pull
request's number and the head it judged; the record tool finds it by that name, so a
run for another pull request at the same commit is not taken for it.

## Local guardrails

`.claude/settings.json` runs `factory/hooks/guard.py` before tool calls. It denies
reading `.env` files (in any letter case, by name, through a link or as a hard link to
one), adding labels, pushing to `main` and merging. During a build it denies edits to
high-risk paths, judged by the name given and by the file it resolves to, and to files
with a second name (a hard link), and it denies a check or gate run that writes its
output to a high-risk path. A factory agent pushes nothing, does not use `gh`, does not
run the record tool and does not rewrite or move its branch, and only the builder runs
commands. Each agent starts only while the record tool has begun its stage, and only
with the prompt the tool printed, word for word. While a file named `factory/STOP`
exists, no run starts or continues and the hook denies every edit, command and agent
start. A person creates and removes that file, and runs
`python3 factory/bin/run_record.py abort` in a terminal outside Claude Code if a run has
to be closed meanwhile.

## Records

One folder per run under `factory/runs/`: `intent.md`, `spec.md`, `verify.md`,
`decision.md` and `run.json` (stages, configured and reported model per stage, start and
end time, rounds, gate results, checks, outcome). Times come from the system clock and
token counts from what Claude Code wrote; no model types them in. A token count is the
total of complete usage entries or it is empty, with the reason. Cost is left empty,
with the reason, because Claude Code reports none per agent.

What a recorded `merge` rests on (`factory/rules.py`):

- The gate results, the verifier's verdict and the pull request's checks each carry a
  digest of what was reviewed: every file of the commit, the intent and the spec
  included, except the three files the record tool keeps writing (`verify.md`,
  `decision.md`, `run.json`). All three must match the commit under decision, and
  `finish` refuses commits after the gates that touched anything else. `run.json`
  names the reviewed commit.
- A verdict or a proposal counts only when exactly one agent touched its stage, started
  once and stopped inside it, and the stage hook captured its message; the stage keeps
  a digest of that message. Text handed over by the orchestrator is recorded, marked,
  and never counts, for a `merge` or a `return`.
- The checks count only when every job `factory/policy.yaml` requires (`<workflow
  file>/<job>`) ended in success in the latest run of its workflow for the pull
  request's head, which must be the local commit, and when no other check or commit
  status failed (runs of one name in different check suites are different checks).
  They are read from the individual results, not from a summary; publishing again
  makes earlier checks count for nothing, and a poll that does not finish leaves a
  failure, not the earlier result.
- `publish` sends only what the verifier read: it refuses, before pushing, when the
  work or the spec changed after the verdict. Origin must fetch from and push to one
  and the same place.
- The run started from the protected branch as fetched from origin.
- The verifier did not run on a model any builder of the run used, in any round. A
  reported model is kept whether or not its token counts were complete; when no model
  was reported, independence is recorded as "not established", never as confirmed.
- Once the build has begun, the intent and the spec are fixed: a record commit may
  change only `verify.md`, `decision.md` and `run.json`, staged or not, and `publish`
  and `finish` refuse anything else. Every push (`publish`, `finish`, `abort`) goes
  through one check: the exact commit, to the one place the run is bound to, and
  nothing whose history since the verified commit touched more than those three
  files, even if a later commit undid it. A run that cannot be published safely
  keeps its record local.
- A poll of the checks has a number and holds the record's lock; an older poll that
  finishes after a newer one is dropped. A required workflow is resolved once per
  poll to one run and attempt, with the event its file runs on
  (`pull_request_target` for the anchor, `pull_request` otherwise), and its jobs are
  read from that attempt; a run or head that changes while it is read leaves the
  poll unfinished.
- The approver starts only on published work with a completed poll, and its
  proposal is bound to a digest of what it was given: the work, the gate results, the
  verdict, the pull request and its checks. A decision is recorded only while that
  evidence is current; otherwise the approver is asked again, or the round ends with
  the escalation `evidence-incomplete`.
- A final decision is final: nothing is recorded after it, `finish` checks it once
  more against what is committed, and `abort` withdraws it.

`validate` checks an accepted record against these rules: the checks against their
summary (each required check once, from one run), the stages and their captured
results, the digests, and the decision against its evidence; in a full clone also the
commits the record names and that only record files changed between them. These rules
show that a record is consistent, not that it is authentic: a record can be written by
hand, and the files a verdict rests on are local.

Before the tool commits a run folder it looks, in what git stages, for contact details
and credentials (`factory/public.py`): e-mail addresses, telephone numbers with a
country code, meeting, messaging and profile links, and the common shapes of tokens and
keys. It refuses the intent and the spec when they hold one; in the verifier's and the
approver's messages it replaces them with `[removed]`. It is a pattern check. It does
not recognise a name, a bare handle, a telephone number without a country code or a
secret of an unknown shape.

## Limits

- The agent and the owner share one GitHub identity in this repository, so the
  `human-approved` label is protected by the local rules above, not by GitHub. In a
  team the agent would have its own identity with the least privilege it needs.
- `main` has no branch protection yet, so a failed gate is a red check, not a block.
- The guard's rules for shell commands read the command text. They are a best effort,
  not a security boundary; the gates are what a change cannot talk its way past.
- The hook records that make a verdict count are files on the same machine. The guard
  keeps the agents from them by its best-effort rules; an orchestrator that runs its
  own shell commands could still write them. They show that the tool was used as
  designed; they are not proof against someone who controls the machine.
- The price gate runs the change's code and compares what it returns. It detects a
  changed result, not code written to behave differently when observed, and it sees
  only the files the interpreter opens, not what a native library reads. The grid
  covers a fixed list of life cover amounts. A local run prices both commits with one
  set of installed dependencies and refuses before pricing when the lock differs; the
  pull request job installs each side's own, in one job whose trees the pull request's
  code can write to. A change to the lock or the build configuration is a high-risk
  path, judged by the anchor from the base branch.
- The seeder leaves a rate-table version that a database already holds untouched and
  compares no checksum. The price gate therefore refuses a table that changes under a
  listed version, but it does not look at any database. The list of published tables
  was started on 16 December 2026 from `data/seed/products.yaml` as committed in
  `a456c65`, that file's only revision in this repository; what was published before
  is not visible here. Its digest uses the seeder's own serialization of a table, so a
  change to that serialization counts as a change to every table, and needs new
  versions.
- The anchor applies the policy and gate code of the base branch's tip when its job
  runs (it records which commit), not of the base commit the pull request names.
- The approval reset withdraws a label added in the same second as a push: GitHub's
  times cannot order the two. It removes the label by name, so an addition made
  between its last look and the removal is removed too; it looks once more afterwards
  and fails, which shows red, when it sees that. In both cases a person adds the label
  again.
- An answer about the label is true when it was read. The pull request job does not
  read it again after the pull request's code has run, because that step has no token
  on purpose; the run a withdrawal starts, the anchor and the person who merges do.
- How GitHub behaves was written from knowledge of its API, not confirmed by a run:
  that `pull_request_target` takes the workflow from the base branch, which time a
  head change carries, that a step output cannot be changed by a later step, that the
  Actions API lists the anchor's run with the run name it was given, newest first, with
  its attempts and the event that started it, and that a check run names its check
  suite and app. The tests use canned answers in those shapes; they show what the code
  does with them, not that GitHub sends them.
- The verifier and the builder are different models from one provider. The gates, not
  the verifier, are the independent control.

## Before merging a pull request (the owner)

The gates and the record tool can show that a change was judged; the merge button is a
person's. Before pressing it:

1. Review the pull request at its latest head commit, and note that commit.
2. Add `human-approved` only after the last push. A push afterwards withdraws it.
3. Wait for the runs that adding the label starts, for that head: `factory-gates` and
   `factory-anchor <number> <head>` (the anchor's run is listed under the base
   branch's commit). Both must be green, and `factory-approval-reset` must not be red.
4. Just before merging, check that the head is still the commit you reviewed and the
   label is still on. If either changed, start again at step 1.
5. For the bootstrap pull request, which adds the factory, the anchor cannot run and
   `factory-gates` runs the pull request's own gate code. Read the workflows, the gate
   code and the policy yourself; its green check is the pull request's own claim.

## Working on the factory itself

```bash
cd apps/api && uv sync --frozen
uv run ruff check ../../factory && uv run ruff format --check ../../factory
uv run mypy --config-file pyproject.toml --exclude 'factory/tests/' ../../factory
uv run pytest ../../factory/tests
```

Every path under `factory/`, `.claude/` and `.github/` is high risk: a change to the
factory goes through the same label as a change to the rating engine.
