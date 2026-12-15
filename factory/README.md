# The agent factory

A small loop in which coding agents change this repository from a written intent, while
deterministic checks decide what is acceptable and a person approves anything risky.

> **Status on 15 December 2026: built, not yet run.** The gates, the local guard, the
> record tool, the four agents and the skill exist, and their unit tests pass. No
> factory run has taken place, the hooks have not been exercised in a live Claude Code
> session, and the base-anchored workflow only takes effect once it is on `main`. The
> first runs will be recorded under `factory/runs/`.

## The loop

`/factory <intent>` in Claude Code starts one run. The skill in `.claude/skills/factory/`
orchestrates it and keeps all state in git through `factory/bin/run_record.py`.

| Stage | Who | What it may do |
|---|---|---|
| Spec | `spec-writer` agent | Write `spec.md` of the run: the behaviour, the paths the change may touch, and whether a price changes. Nothing else. |
| Build | `builder` agent | Edit files inside the spec's paths, run the checks, commit. No high-risk path, no push. |
| Gates | code, no model | Scope, risk and price difference (below). |
| Verify | `verifier` agent | Read-only, on a different model from the builder. Starts from the spec and the diff only. |
| Decide | `approver` agent, then code | Propose merge, return (at most twice) or escalate. Fixed rules can only make the proposal more careful. |

A recorded `merge` means "accepted for merging". A person merges.

## The gates

`python3 -m factory.gates --help`. No gate calls a model or needs a secret.

- **Scope.** A run's change may touch only the paths its spec lists, and the spec must
  have been committed on its own before the work and not edited since. A pull request
  opened by hand has no run folder and skips this gate only.
- **Risk.** A change to a path in `factory/policy.yaml` fails unless the pull request
  carries the `human-approved` label, added after the last push. Existing run records
  may not be edited or deleted.
- **Price difference.** A fixed grid of about 37,000 inputs is priced with the rating
  engine and seed tables of the base commit and of the head commit. Any difference
  fails unless the spec declares `price_change: true` and the label is present. The
  grid lives in `factory/gates/price_inputs.json`, not in the unit tests, so editing
  the golden file cannot hide a change.

The gates run three times: locally during a run, in `factory-gates.yml` on the pull
request, and (scope and risk) in `factory-anchor.yml`, which GitHub runs from the base
branch's copy of the workflow, the gate code and the policy. That last copy is what a
pull request cannot edit; it never checks out or runs the pull request's code.

## Local guardrails

`.claude/settings.json` runs `factory/hooks/guard.py` before tool calls. It denies
reading `.env` files, adding labels, pushing to `main` and merging; during a build it
denies edits to high-risk paths; and it starts the verifier only with the fixed
three-line prompt. While a file named `factory/STOP` exists, no run starts or continues
and the hook denies every edit, command and agent start. A person creates and removes
that file.

## Records

One folder per run under `factory/runs/`: `intent.md`, `spec.md`, `verify.md`,
`decision.md` and `run.json` (stages, configured and reported model per stage, start and
end time, rounds, gate results, checks, outcome). Times come from the system clock and
token counts from what Claude Code wrote; no model types them in. Cost is left empty,
with the reason, because Claude Code reports none per agent.

## Limits

- The agent and the owner share one GitHub identity in this repository, so the
  `human-approved` label is protected by the local rules above, not by GitHub. In a
  team the agent would have its own identity with the least privilege it needs.
- `main` has no branch protection yet, so a failed gate is a red check, not a block.
- The guard's rules for shell commands read the command text. They are a best effort,
  not a security boundary; the gates are what a change cannot talk its way past.
- The price gate runs the change's code and compares what it returns. It detects a
  changed result, not code written to behave differently when observed. The grid covers
  a fixed list of life cover amounts.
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
