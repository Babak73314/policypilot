# The agent factory

A small loop in which coding agents change this repository from a written intent, while
deterministic checks decide what is acceptable and a person approves anything risky.

> **Status on 18 December 2026: built and reviewed eleven times, not yet run.** The
> gates, the local guard, the record tool, the four agents and the skill exist, and
> their unit tests pass. Independent reviews on 16 December 2026 found 24, then 30,
> then 5, then 16 problems, on 17 December 2026 17 more in the fixes for the
> fourth, 16 more in the fixes for the fifth, 18 more in the fixes for the sixth,
> 18 more in the fixes for the seventh, 16 more in the fixes for the eighth and 16
> more in the fixes for the ninth, and on 18 December 2026 16 more in the fixes for
> the tenth;
> the reviews and what was changed for each finding are in
> [review 03](../docs/reviews/03-agent-factory-review.md),
> [review 04](../docs/reviews/04-agent-factory-fixes-review.md),
> [report 05](../docs/reviews/05-agent-factory-remediation.md), which covers the 13
> findings of the fourth review to be fixed before merging (three more wait for a later
> pull request), [review 06](../docs/reviews/06-agent-factory-remediation-review.md),
> [review 07](../docs/reviews/07-agent-factory-remediation-review.md),
> [review 08](../docs/reviews/08-agent-factory-remediation-review.md),
> [review 09](../docs/reviews/09-agent-factory-remediation-review.md),
> [review 10](../docs/reviews/10-agent-factory-remediation-review.md),
> [review 11](../docs/reviews/11-agent-factory-remediation-review.md) and
> [review 12](../docs/reviews/12-agent-factory-remediation-review.md). Report 05
> and the triages of reviews 06 to 12 are written by the author of the fixes, and
> the fixes for review 12 have not been reviewed by anyone else yet. Review 12's round
> is the last of this pull request: its aim is that this file claims what the code
> does, and the findings left are listed under Limits for a later pull request. No
> factory run has taken place, the hooks have not been exercised in a live Claude
> Code session, and the base-anchored workflow has never run.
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
head, so they do not appear among the head's checks. Its run name is
`factory-anchor <number> <head> <base branch> <base commit>`; the record tool finds it
by matching that whole name, so a run for another pull request at the same commit, or
against another base, is not taken for it. The anchor fails when the head, the base
commit or the base branch it reads differs from the event's, or changes while it reads.

## Local guardrails

`.claude/settings.json` runs `factory/hooks/guard.py` before tool calls. It denies
reading `.env` files (in any letter case, by name, by any name on a chain of links to
it, inside the working tree or outside it, or as a hard link to one of the tree), adding
labels, pushing to `main` and merging. During a build it denies edits to high-risk
paths, judged by the name given (taken literally, quote characters included), by every
name a symbolic link gives the file or a folder above it (links inside folders outside
the tree that a link of the tree leads to included: those folders are walked once, up to
10,000 entries, and their links are named under every name of the tree that leads
there), and by the file it resolves to (the names on the way collected part by part as
the system resolves the path, so a `..` in a link's target skips no link), and to files
with a second name (a hard link); when a folder cannot be read, or there is more outside to
walk than that, a file's names cannot be told and the edit is denied. A hard link to a
`.env` file outside the tree is not recognised: nothing in the tree names it. Three
prepared layouts are not accounted for either (review 10, finding 11, and review 11,
finding 11): a `..` after a link in the path the tool is given, which the guard removes
as text before it follows the links, so it does not collect the names the system passes
on the way; a protected name reached through a cycle of links outside the tree; and a
link outside the tree named `.env` that points to an ordinary file, inside the tree or
outside it, which is denied when read through that link but allowed when read through
another name that reaches the same file without passing the link (review 12, finding
14). It denies
a check or gate run that writes its output to a high-risk path. The spec writer may
write and rewrite its run's spec, and nothing else. A factory agent pushes nothing, does
not use `gh`, does not run the record tool and does not rewrite or move its branch, and
only the builder runs commands. Each agent starts only while the record tool has begun
its stage, and only with the prompt the tool printed, word for word. While a file named
`factory/STOP` exists, no run starts or continues and the hook denies every edit,
command and agent start. A person creates and removes that file, and runs `python3
factory/bin/run_record.py abort` in a terminal outside Claude Code if a run has to be
closed meanwhile.

## Records

One folder per run under `factory/runs/`: `intent.md`, `spec.md`, `verify.md`,
`decision.md` and `run.json` (stages, configured and reported model per stage, start and
end time, rounds, gate results, checks, outcome). Times come from the system clock and
token counts from what Claude Code wrote; no model types them in. A token count is the
total of complete usage entries or it is empty, with the reason. Cost is left empty,
with the reason, because Claude Code reports none per agent.

What a recorded `merge` rests on (`factory/rules.py`). Each check below reads the
working tree, the index, Git's settings and attributes, the run's work folder or the
hook records at one moment, as this machine's Git and file system show them. Unless a
sentence says otherwise, it holds when no other process of the same user changes those
files, that metadata or the free space between that moment and the step that relies on
it; what such a process can do is listed under Limits.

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
  and the same place, read byte for byte (a URL holding anything but printable ASCII
  without the space is refused: whitespace of any script, controls, and every
  character outside ASCII, such as a combining grapheme joiner or a variation
  selector; a configured push URL is held to the same rule as written, before Git
  rewrites it). The run is bound to that place when it starts: the record names its
  GitHub repository and keeps a digest of the Git URL, not the URL itself (it keeps
  the pull request's web address, which GitHub gives). Every push and every read of
  the pull request and its checks goes to that repository and place only. A run
  started without an `origin` is never bound later: it keeps its record local.
- The run started from the protected branch as fetched from origin: the fetch names
  the branch in full, and the base is the commit that fetch brought, not whatever a
  tag or a stale remote-tracking branch of that name points to.
- No verifier of the run ran on a model that a builder of the run used, up to the
  accepted round. A reported model is kept whether or not its token counts were
  complete, and when the agent is started again; when a builder or a verifier reported
  none, independence is recorded as "not established", never as confirmed. A model
  that a resumed builder reports after its stage ended is added to that stage the
  next time the run is opened, and at closing, where it can withdraw an acceptance
  that a conflicting verifier carried. No merge stands while a builder or verifier of
  the run has been started or resumed and has not stopped, since the models it uses
  are not all known yet. The stage hook counts an agent's starts and stops apart, so
  two overlapping starts and one stop leave it running, and a hook record that cannot
  be read, or lacks the fields the hook always writes, counts as a running agent of
  every build and verify stage. A record counts its agent running when its counts show
  more starts than stops, or a count that is not a whole number, whatever its times
  say, and when it has a start time with no end after it; a record with no sign of a
  start (no start time and no start counted) is not counted running. A builder or
  verifier record that names no stage (an agent started between stages) counts for
  every build and verify stage of the run: whether it runs, and the models it
  reported. The hook reads, changes and writes a record under the
  run's lock of its hook records (`factory/.work/<run>/agents.lock`), which the record
  tool takes to read them, so two hook processes for one agent never write over each
  other's starts, stops or models. A build or verify stage names the agents it ended
  with running (`agents_open`); each stays running until a hook record shows it
  stopped, so a removed or emptied record does not close it.
- From `begin build`, before the builder is given its prompt, the intent and the spec
  are fixed: the record names the commit that fixed them, a record commit may change
  only `verify.md`, `decision.md` and `run.json`, staged or not, and no commit after
  that may touch the spec, nor any commit after the first the intent. Every push
  (`publish`, `finish`, `abort`) goes through one check: the exact commit, to the one
  place the run is bound to, and nothing whose history since the verified commit
  touched more than those three files, even if a later commit undid it. Paths are
  compared byte for byte (a name that differs from a record file by a line break is
  another file). A merge commit in that history is refused, since its own changes are
  not listed commit by commit. A run that cannot be published safely keeps its record
  local. Every record commit after `begin build` checks the contract's history first,
  so a record commit never extends a history in which the spec was changed and undone,
  with one exception: the final record of a run that is not accepted is committed
  over such a history, so that the run can close, and that commit is never pushed.
  `begin build` itself fixes the contract only when the commits after the base hold
  the intent and the spec alone and the intent and the spec are the same in HEAD, the
  index and the working tree as the intent the run started with and the spec
  `check-spec` accepted (an index flag that hides a difference from `git status` does
  not hide it there), and every record commit after it checks the same, as does every
  later `begin build`. `check-spec` reads the spec once and keeps the digest of the
  bytes it parsed and scanned; before then a
  record commit may hold the intent, the spec and `run.json` only, so no verdict or
  decision text comes before the build.
- A record commit holds the run folder and nothing else staged, submodule paths
  included whatever Git's settings say. Every record file is staged as itself whatever
  an ignore rule says; Git must store the bytes the file holds, and a checkout must
  write them back: a filter, an encoding setting, an index flag such as
  assume-unchanged, or an attribute such as `eol` that would make either differ
  refuses the commit (`.gitattributes` is a high-risk path, so a spec cannot allow
  it). That is a checkout by this machine's Git, with its settings and attributes: an
  override in `.git/info/attributes` or the configuration that hides a conversion the
  committed `.gitattributes` asks for is not seen, and a clone elsewhere may then write
  the files otherwise and fail `validate` (review 12, finding 10). Each record file must be an ordinary file (mode 100644, no conflict) in the
  index and in the commit, whatever an index flag hides. What Git stores is scanned
  for public data, and the commit and its paths are read back. `verify.md` and
  `decision.md` are appended to only when they hold what the tool last wrote into them
  (or do not exist yet), and are committed, published and carried by the closing push
  only then, so text the tool did not write is never carried into a verdict or a
  decision, nor onto origin. The tool reads the file once, through a descriptor that
  follows no link, and records the digest of the text it wrote, not of the file read
  again. Every commit a publication or a closing push would send that holds
  `verify.md` or `decision.md` must hold a version whose digest an entry of the record
  gives, so text committed by hand and then restored is not published in an earlier
  commit either; `run.json` is not checked commit by commit. The tool keeps a copy of its own last text in the run's
  work folder (`factory/.work/<run>/`). An escalation, and the closing of a run
  whatever its outcome, move other text aside into that folder, put back the tool's
  own last text, and say so; on an accepted run that withdraws the acceptance. While
  the stop file exists nothing is moved, and the record commit refuses such text
  instead. An escalation appends onto what it put back, never onto text written after
  it looked. Before the contract, `decision.md` is committed only when the record
  holds a decision.
- `run.json` stays within what `validate` reads: the record tool refuses to write a
  record that `validate` would refuse, keeps the results of only the latest poll of
  each round (an earlier poll keeps their number and digest), and does not record a
  judged poll larger than 250,000 bytes; such a poll counts for nothing, and a person
  reads the checks on GitHub.
- The closing push (`finish`, `abort`) goes only on top of the commit the run last
  published: the publication is recorded before its push and confirmed after it (a
  merge stands only on a confirmed publication, and so does the closing push: a push
  that arrived but could not be confirmed is confirmed by running `publish` again
  before the run is closed), the branch on origin must exist and still be at that
  commit, it must be the verified work, and the contract's history
  must be intact; the commit checked is resolved once and pushed by its id, as in
  `publish`, so a commit added locally after the check is not sent; the push itself is conditional on origin still holding that commit
  (`--force-with-lease`, a compare-and-swap: the new head descends from it, so nothing
  is overwritten). A closing command never creates the branch on origin, whether its
  publication failed or the branch was removed. Otherwise the final record stays
  local, and the tool says so. No
  tag follows a push. Every Git command of the factory runs without replacement
  objects and without a grafts file, so the history it checks is the history a push
  sends; a shallow clone is refused as incomplete history, by publication and by the
  local gates' history (the scope gate fails).
- The verifier starts only on an unchanged contract, and its verdict is bound to a
  digest of the spec and the diff it was given, taken when its stage begins and ends;
  the verdict is recorded only if they are still the same.
- `checks` notes a new poll (`factory/.work/poll-requested.json`) before it takes the
  record lock and before it reads the stop file, the policy or the record, so a poll
  refused for any reason, a lock that cannot be taken included, leaves no earlier poll
  that counts: a decision is recorded only on the poll asked for last, and only when
  that note can be read and names it. The note is written under its own lock
  (`factory/.work/poll.lock`), which `record-decision` holds from its look at the note
  until the decision is saved, so a poll asked for while a decision is being recorded
  is noted after it, and one noted before the look stops it. The note is replaced, not
  edited; where the old note cannot be removed it is written over in place. An
  unreadable, half-written or missing note counts as a request for a new poll, and a
  partial note an interrupted poll left is cleared by the next one. A `checks` that
  can write no note records the poll as being read in the run's record before the stop
  file or a missing policy can refuse it, so the earlier poll is no longer the last.
  It finds the record without the policy and without the marker: in the records folder
  of the working policy, of the committed policy and the default `factory/runs/`, for
  the marker's run and every open run, whatever the marker says, and no failure to
  read a policy or the marker, nor one candidate that cannot be read, stops it. It
  writes the entry into the round the record is in (one more than its returns), and
  only under the record lock. A note names how many such entries the record held when
  it was written, and a poll counts only while the record still holds that many, so a
  request that could only mark the record outranks a note written before it. Two gaps
  are left, and neither leaves a trace that a poll was asked for: a `checks` that can
  neither write the note nor take the record lock, and one that takes the record lock
  but cannot replace the record (a run folder it cannot write, a full disk; review 12,
  finding 7). A command refuses a marker whose round is not the record's round. No command changes a
  record without the lock. A poll holds the record's lock; an older poll that finishes
  after a newer one is dropped, and none writes to a run that has closed.
- A required workflow is resolved once per poll to one run and attempt of this pull
  request's branch into its base, with the event its file runs on
  (`pull_request_target` for the anchor, `pull_request` otherwise), and its jobs are
  read from that attempt, twice, against the run's head commit as each read gives it,
  which must be a commit id and the same both times. A branch is read only as a branch
  name Git accepts (not `HEAD` or `@`, no `..`, no `@{`, no control character, and the
  rest of `git check-ref-format`'s rules), wherever a run, an association or the
  anchor's run name gives one. A listing of jobs must hold jobs only, before they are
  counted. Before
  any entry of a listing is passed over as another pull request's or another branch's,
  the listing must not give one run id or one run number twice; an association that
  names this pull request at another head commit than its run, and a job that names
  another commit than its run, leave the workflow unresolved. The anchor's whole run
  name must read as this pull request, its head, the protected branch and the base
  commit, and the run must be listed for the protected branch; a run that may be this
  one (its name holds the head, or names the pull request) but cannot be read as
  exactly this one leaves the workflow unresolved instead of being passed over for an
  older run. A `pull_request` run at this head is left out only when every pull
  request it lists is well formed (an object with a whole number) and this one is not
  among them, or is named once with both branches readable and another base (a run
  from before a retarget); named twice, without a readable branch, with another head
  branch than the run's, or a run without a readable event, path, head commit or head
  branch, it cannot be told. A listing with an entry that is not a run, a run listed
  for this commit that names another commit, and a run on another branch whose pull
  requests name this one leave the workflow unresolved too. An anchor run whose name
  cannot be read is passed over only when it is older than the anchor run found (a run
  with the same number, or another attempt of the same run, is not) or listed for
  another branch. Evidence that cannot be told apart leaves the poll unfinished, never
  a finished failure: runs that cannot be ordered (a missing or repeated number or
  id), such a run, a run or job id shared by two workflows, two jobs with one id, a
  run, a job, a conclusion, the pull request's number, head or base that changes
  between the two reads, a job or check run that ended without a conclusion GitHub's
  API defines, a required job whose run has not ended (a failed one included), and
  commit statuses that cannot all be read (they are read page by page and every page
  must give the same total, a whole number of the integer type, and the same state,
  and every page and status that names a commit must name this one), that name one
  context twice (two names that differ only in letter case count as one) or none, hold
  a state GitHub does not define, or disagree with their combined state. A failed
  status counts as a failure only in a listing that holds together. A poll that did
  not finish neither starts the approver nor costs a return.
- The approver starts only on published work with a poll that finished, green or not,
  and its proposal is bound to a digest of what it was given: the work, the gate
  results, the verdict, the pull request and its checks, and the three files it reads
  (its inputs, the spec and `verify.md`, as written before it starts). A change to
  them during its stage voids the stage; after it, the decision is not recorded. A
  decision is recorded only while that evidence is current; otherwise the approver
  is asked again, or the round ends with the escalation `evidence-incomplete`. Its
  input file shows what the proposal is bound to, and the proposal is bound to all it
  shows: the repository, the pull request and its address, the published commit, the
  run's base, the implementation digest, the gated commit, the poll with the commit
  and the base commit it was read for, and the run, attempt and job of each required
  check. The proposal is also bound to what the input says the rules will do with a
  merge and with a return: if that changes before the decision is recorded (an agent
  stops or is started again, a model is reported), nothing is recorded and the approver
  decides again. `verify.md` and `decision.md` are appended to only as ordinary files
  with one link (a link or a hard link to an input is refused), and the inputs' digests
  are checked again after the record is written.
- A final decision is final: nothing is recorded after it, `finish` checks it once
  more against what is committed, and `abort` withdraws it. `finish` holds an accepted
  record to everything `validate` checks, the Git history included, before it commits
  it: a record that would not validate in this clone is withdrawn, never committed or
  pushed as accepted (a clone elsewhere reads the same commits, except where this
  machine's Git settings hide a conversion; see Limits).

`validate` checks an accepted record against these rules: the checks against their
summary (each required check once, from one run, from the event its workflow runs on, in
a poll that finished, no job or run counted for two checks or workflows, for the
published commit and pull request), the stages and their captured results, the digests,
the decision against its evidence and its approver's files, that no rule changed the
merge, that no evidence of a later round follows it, that the risk is low, that the
gates judged the run's own base, that the verifier judged the diff the gates wrote, that
the publication names the run's repository, destination and branch, and that the
recorded independence is the one the reported models give; `verify.md` and `decision.md`
must be the files the last verdict and the last decision left, and the record's title,
price change and allowed paths those of its spec. Each verdict names the input digest of
its own verify stage; one verdict rests on one verify stage and one decision on one
approve stage; a round has at most one return, none is recorded in or after the round of
the last decision, and there are no more than the policy allows; the accepted poll has
the id the tool gives and its base commit; the scope gate judged the run's own spec; and
a job recorded as required is one the policy requires. Each stage's reported models are
names, its late models among them, and its count of running agents a count; a captured
result comes from a stage the hooks timed, and a stage that captured no agent gives
neither the hooks' times nor token counts; no stage starts before the run was created
or ends after it ended, the run does not end before it was created, and the
publication is made and confirmed, in that order, within the run; a round has at most
one verdict; and each poll carries a poll id, commit ids and result objects, and either
results or an error (never both, and an error never passes), so the accepted poll is a
judged one. Only a poll that a later poll of its round superseded keeps, in place of its
results, exactly their count and digest. Every time is a date and time that exist; every
gate result, verdict, poll and decision (and a withdrawal) is dated within the run; a
publication gives its time. A close run again after its push failed can withdraw a merge
or record an escalation after the end the first attempt wrote; the run's end then moves
to that step. A judged poll holds together whether it keeps its results or only their
count, and gives its four lists (required, missing, pending, failed) either way: one
that passed finished and names nothing missing, pending or failed, and an earlier poll
that passed and kept its results holds none that did not succeed; a finished one has at
least as many results as the checks it requires, and a result for each when it keeps
them; a finished one that did not pass names a failure. The contract is dated within
the run, and the accepted round's evidence comes in the order the tool writes it: the
contract, the gates, the verdict, the last publication, the poll the merge rests on,
the merge (entries of the same second are in order).
Each kept result gives a name, a result and whether it is required, and its workflow,
event, run, attempt and job are of the right kind. What the approver was told the rules
would do (`rules_shown_sha256`) is a digest, and only on an approve stage; `validate`
cannot rebuild what the approver was shown, so a digest of other text passes. In a full
clone also the
commits the record names and that only record files changed between them, that the base
commit comes strictly before the commit that fixed the contract, does not already hold
the run's intent, and that exactly one commit in between added the intent and only the
intent and the spec changed, that the contract commit comes before the work, that the
contract, the gated and the reviewed commits hold the intent and the spec the record
names, that the spec's allowed paths reach no high-risk path in the files of the
contract commit, and that no commit touched them after the contract was fixed. A value
of an unexpected shape is reported, not raised: no value reaches a Git command unless it
is a commit id. `validate` reads a `run.json` of at most 2,000,000 bytes, as UTF-8 text
nested at most 64 levels deep, and the intent as UTF-8 text; anything else is a problem
that names the file. A value it prints is escaped where it is not printable (a control
character, a lone surrogate) or where standard output cannot encode it. In a shallow
clone it checks the records' own rules, says that the history was not checked and exits
with status 3, not 0; `--shape-only` accepts that, and says so. These rules show that a
record is consistent, not that it is authentic: a record can be written by hand, and the
files a verdict rests on are local.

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
  not a security boundary; the gates are what a change cannot talk its way past. Its
  file rules follow links (see Local guardrails), with the stated gaps: a hard link to
  a `.env` file outside the tree, a `..` after a link in the path the tool is given, a
  protected name reached through a cycle of links outside the tree, and a file, inside
  the tree or outside it, that a link named `.env` outside the tree points to, read by
  a name that does not pass that link.
- The stage hook and the record tool take one lock for the hook records, so what a
  hook process wrote is not lost to another. A builder or verifier started or resumed
  and not yet stopped holds up a merge. A start that `finish` cannot see yet (one that
  Claude Code delivers after the last look at the hook records) is outside the record,
  as is any agent the orchestrator starts after the run closed: nothing shows that
  Claude Code delivered every event before the run closed.
- The hook records that make a verdict count are files on the same machine. The guard
  keeps the agents from them by its best-effort rules; an orchestrator that runs its
  own shell commands could still write them. The same holds for the files the
  approver reads: their digests are taken when its stage begins and ends, so a change
  made and undone in between is not seen. They show that the tool was used as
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
  and fails, which shows red, when it sees that, and also when it cannot tell: more
  events than it reads (5,000), an addition of a label it cannot read (no label
  object, no non-empty name, or, for this label, no time in GitHub's form), or an
  event listed in an earlier look and missing from a later one, an event listed again
  under its id with another type, time or label, an id listed twice in one listing, or
  an event without a type (or one of blanks), in any of its three looks: the first, the
  one just before the removal and the one after it. It tells
  events apart by GitHub's event id (by their whole content where an event has none),
  so a new approval cannot stand in for an old event that went missing. It still relies on
  GitHub listing every label event promptly: an addition not yet listed when it looks
  again is not seen. In each case a person adds the label again.
- An answer about the label is true when it was read. The pull request job does not
  read it again after the pull request's code has run, because that step has no token
  on purpose; the run a withdrawal starts, the anchor and the person who merges do.
- How GitHub behaves was written from knowledge of its API, not confirmed by a run:
  that `pull_request_target` takes the workflow from the base branch, which time a
  head change carries, that a step output cannot be changed by a later step, that the
  Actions API lists the anchor's run with the run name it was given (as
  `display_title`), newest first, with its attempts and the event that started it,
  under the base branch's name as `head_branch`, that a pull request run lists its
  pull request with both refs, and that a check run names its check suite and app. The
  tests use canned answers in those shapes; they show what the code does with them,
  not that GitHub sends them.
- The verifier and the builder are different models from one provider. The gates, not
  the verifier, are the independent control.
- Left for a later pull request (review 12). Each needs a process of the same user, or
  an answer from GitHub that its documentation does not promise; none is known to be
  reachable by a factory agent through its tools within the guard's rules:
  - A `checks` that takes the record lock but cannot replace the record (a run folder
    it cannot write, a full disk), and cannot write its note either, leaves no trace
    that a poll was asked for: a decision can then still be recorded on the earlier
    poll (finding 7). A durable sign of such a failure needs storage that this case
    lacks by definition.
  - A record commit checks a checkout with this machine's Git settings and attributes.
    A local override that hides a conversion the committed `.gitattributes` asks for
    lets a record be pushed that a clone elsewhere writes otherwise and refuses
    (finding 10). Checking it with Git's settings isolated is a new mechanism.
  - The guard's reverse search loses a link named `.env` outside the tree when another
    name reaches its target directly, wherever that target is (finding 14).
  - `validate` checks `rules_shown_sha256` only as a digest on an approve stage; it
    cannot rebuild what the approver was shown (finding 9).
  - A hook record with no sign of a start (no start time and no start counted) is not
    counted running; an agent an earlier count found running stays open until a
    record shows it stopped (finding 11).
  - A publication and a closing push check every version of `verify.md` and
    `decision.md` in the commits they send, but not of `run.json`: an earlier commit
    of a hand-edited `run.json` that a later commit put back is sent with them.
  - The checks above read local files and Git metadata at a moment (see Records): a
    process of the same user that changes them between that moment and the step that
    relies on it, as the review did by pausing a command, is outside what they show.
    Where a value is read once and passed on (the commit a push sends, the spec's bytes,
    the text appended to an evidence file), that gap is closed; elsewhere it is not.
  - The approval reset reads each listing whole before it uses it. When its first
    listing cannot be read and the look just before the removal reads cleanly with a
    later approval, the label stays and the job passes on that second listing.
  - What the record tool and the reset do with workflow runs, jobs and label events
    that contradict each other was tested with canned answers only (findings 3, 4 and
    13); whether GitHub ever sends such answers is not known.

## Before merging a pull request (the owner)

The gates and the record tool can show that a change was judged; the merge button is a
person's. Before pressing it:

1. Review the pull request at its latest head commit, and note that commit.
2. Add `human-approved` only after the last push. A push afterwards withdraws it.
3. Wait for the runs that adding the label starts, for that head: `factory-gates` and
   `factory-anchor <number> <head> main <base commit>` (the anchor's run is listed
   under the base branch's commit). Both must be green, every other required check must be green for
   the same head, and `factory-approval-reset` must not be red. A run's `finish` pushes
   the final record as a new head, so its checks are the ones to read.
4. Just before merging, check that the head is still the commit you reviewed, the
   label is still on, and `main` has not moved since the checks ran (if it has, the
   gates compared against the older `main`: run them again). If the head or the label
   changed, start again at step 1. No label read is atomic with the merge; this look
   is the last control.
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
