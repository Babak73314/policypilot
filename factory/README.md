# The agent factory

A small loop in which coding agents change this repository from a written intent, while
deterministic checks decide what is acceptable and a person approves anything risky.

> **Status on 16 December 2026: built and reviewed once, not yet run.** The gates, the
> local guard, the record tool, the four agents and the skill exist, and their unit
> tests pass. An independent review on 16 December 2026 found 24 problems; the review
> and what was changed for each finding are in
> [review 03](../docs/reviews/03-agent-factory-review.md). The fixes themselves have
> not been reviewed by anyone else yet. No factory run has taken place, the
> hooks have not been exercised in a live Claude Code session, and the base-anchored
> workflow has never run: GitHub starts it only once it is on `main`. The first runs
> will be recorded under `factory/runs/`.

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
  it with the `human-approved` label. So does a symbolic link, a submodule, a file in
  a run folder that is not one of its five, and a change to an existing run record.
  The label counts only in the job that adding it started, while it is still on the
  pull request and while the head is still the commit it was added to. A push, another
  label or a re-run after a push does not count it, and a push withdraws it.
- **Price difference.** A fixed grid of about 37,000 inputs is priced with the rating
  engine and seed tables of the base commit and of the head commit. Any difference
  fails unless the spec declares `price_change: true` and the label counts, and a rate
  that changes must come as a new rate-table version. A side that cannot be priced
  completely fails, whatever the label says. The grid lives in
  `factory/gates/price_inputs.json`, not in the unit tests, so editing the golden file
  cannot hide a change.

The price gate prices what the engine returns for the seed tables. It does not exercise
the services that pick a rate table and store a quote, the seeding of the database, or
the code that formats an amount. Those files are high-risk paths instead, so a change
to them needs a person.

The gates run three times: locally during a run, in `factory-gates.yml` on the pull
request, and (scope and risk) in `factory-anchor.yml`, which GitHub runs from the base
branch's copy of the workflow, the gate code and the policy. That last copy is what a
pull request cannot edit. It never checks out or runs the pull request's code: it reads
the changed files through the API, checks that the list is as long as the pull request
says, and fails if the pull request moved while it was being read.

The pull request that first adds the factory is the exception: the base branch has no
gate code and no policy yet, so `factory-gates.yml` judges it by its own copy and the
anchor does not run. Only the owner's review stands behind that one.

## Local guardrails

`.claude/settings.json` runs `factory/hooks/guard.py` before tool calls. It denies
reading `.env` files (by name or through a link), adding labels, pushing to `main` and
merging. During a build it denies edits to high-risk paths and to files with a second
name (a hard link). A factory agent pushes nothing, does not use `gh` and does not run
the record tool, and only the builder runs commands. Each agent starts only while the
record tool has begun its stage, and only with the prompt the tool printed, word for
word. While a file named `factory/STOP` exists, no run starts or continues and the hook
denies every edit, command and agent start. A person creates and removes that file.

## Records

One folder per run under `factory/runs/`: `intent.md`, `spec.md`, `verify.md`,
`decision.md` and `run.json` (stages, configured and reported model per stage, start and
end time, rounds, gate results, checks, outcome). Times come from the system clock and
token counts from what Claude Code wrote; no model types them in. A token count is the
total of complete usage entries or it is empty, with the reason. Cost is left empty,
with the reason, because Claude Code reports none per agent.

What a recorded `merge` rests on (`factory/rules.py`):

- The gate results, the verifier's verdict and the pull request's checks each carry a
  digest of the implementation they were taken for: every file of the commit except
  the run's own folder. All three must match the commit under decision. The record
  tool's own commits change only the run folder, so the commit that holds the final
  record comes after the reviewed one and has the same digest; `run.json` names the
  reviewed commit.
- A verdict or a proposal counts only when the stage hook captured it from the one
  agent that ran inside that stage. Text handed over by the orchestrator is recorded,
  marked, and never accepted.
- The checks count only when every check `factory/policy.yaml` requires ended in
  success on the pull request's head, which must be the local commit.
- A final decision is final, and `finish` checks an acceptance once more against what
  is committed.

Before the tool commits a run folder it looks for contact details and credentials
(`factory/public.py`): e-mail addresses, telephone numbers, meeting, messaging and
profile links, and the common shapes of tokens and keys. It is a pattern check. It
does not recognise a name, a bare handle or a secret of an unknown shape.

## Limits

- The agent and the owner share one GitHub identity in this repository, so the
  `human-approved` label is protected by the local rules above, not by GitHub. In a
  team the agent would have its own identity with the least privilege it needs.
- `main` has no branch protection yet, so a failed gate is a red check, not a block.
- The guard's rules for shell commands read the command text. They are a best effort,
  not a security boundary; the gates are what a change cannot talk its way past.
- The hook records that make a verdict count are files on the same machine, kept from
  the agents by the guard. They show that the tool was used as designed; they are not
  proof against someone who controls the machine.
- The price gate runs the change's code and compares what it returns. It detects a
  changed result, not code written to behave differently when observed. The grid covers
  a fixed list of life cover amounts. A local run prices both commits with one set of
  installed dependencies and refuses when the lock differs; the pull request job
  installs each side's own.
- The seeder leaves a rate-table version that a database already holds untouched. The
  price gate therefore refuses a rate that changes under its published version, but
  it does not look at any database.
- How GitHub behaves was written from knowledge of its API, not confirmed by a run:
  that `pull_request_target` takes the workflow from the base branch, which time a
  head change carries, and that the anchor's job is listed among the check runs of the
  pull request's head, which the record tool requires before it records a `merge`.
- The verifier and the builder are different models from one provider. The gates, not
  the verifier, are the independent control.

## Working on the factory itself

```bash
cd apps/api && uv sync --frozen
uv run ruff check ../../factory && uv run ruff format --check ../../factory
uv run mypy --config-file pyproject.toml --exclude 'factory/tests/' ../../factory
uv run pytest ../../factory/tests
```

Every path under `factory/`, `.claude/` and `.github/` is high risk: a change to the
factory goes through the same label as a change to the rating engine.
