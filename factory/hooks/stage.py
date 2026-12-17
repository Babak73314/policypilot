#!/usr/bin/env python3
"""Record when a factory agent starts and stops (SubagentStart and SubagentStop hooks).

Claude Code passes the event as JSON on standard input. For one of the four factory
agents, while a run is active, this writes a small file under `factory/.work/<run>/agents/`
with the start time, the end time, the agent's final message and the token counts of its
requests. `run_record.py` folds those files into the run record, so times and counts in
a record come from the clock and from Claude Code, never from a model's own account.

Token counts are read from the subagent's transcript, whose path the SubagentStop event
carries. The layout of that file is not documented; if any part of it cannot be read as
expected the counts stay empty and the record says why. Nothing here estimates a number,
and a partial sum is not given.

Each record names the stage the record tool had begun when the agent started and when it
stopped. An agent that runs outside its stage is recorded, and its result is not used.

A record is read, changed and written back under the run's lock of its hook records
(`factory/.work/<run>/agents.lock`), which the record tool also takes to read them, so
two hooks of one agent that overlap never write over each other's start, stop or model.
The transcript is read before the lock is taken.

This hook only records. It never blocks anything and always exits with code 0.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory import state

_MAX_TRANSCRIPT_BYTES = 256 * 1024 * 1024
_MAX_MESSAGE_CHARS = 200_000
_COUNTERS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)


def read_usage(transcript: Path) -> dict[str, object]:
    """Sum the token counts of a subagent transcript, one entry per model request.

    A request can span several lines of the transcript (one per content block), each
    repeating the same message id and usage, so requests are counted by message id.
    A total is given only when every line can be read and every request carries all
    four counters, the same on each of its lines. Otherwise there is no total, and
    the note says what was missing: a partial sum would look like a measurement. The
    models the lines name are given either way: whether the counts are complete says
    nothing about which model ran.
    """
    if not transcript.is_file():
        return {"tokens": None, "note": "The subagent transcript was not found."}
    if transcript.stat().st_size > _MAX_TRANSCRIPT_BYTES:
        return {"tokens": None, "note": "The subagent transcript is too large to read."}
    requests: dict[str, tuple[str, dict[str, int]]] = {}
    # Every model an assistant line names, kept apart from the counts: a model that was
    # used is known even when the counts are not complete.
    models: set[str] = set()
    unreadable = incomplete = 0
    with transcript.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                unreadable += 1
                continue
            if not isinstance(entry, dict) or entry.get("type") != "assistant":
                continue
            message = entry.get("message")
            if not isinstance(message, dict):
                incomplete += 1
                continue
            identity, usage, model = message.get("id"), message.get("usage"), message.get("model")
            if isinstance(model, str) and model:
                models.add(model)
            counts = {
                name: value
                for name in _COUNTERS
                if isinstance(usage, dict)
                and isinstance(value := usage.get(name), int)
                and not isinstance(value, bool)
                and value >= 0
            }
            if not isinstance(identity, str) or not identity or len(counts) != len(_COUNTERS):
                incomplete += 1
                continue
            seen = requests.setdefault(identity, (model if isinstance(model, str) else "", counts))
            if seen != (model if isinstance(model, str) else "", counts):
                incomplete += 1
    if unreadable or incomplete:
        return {
            "tokens": None,
            "models": sorted(models),
            "note": (
                f"The subagent transcript could not be read completely ({unreadable} "
                f"unreadable line(s), {incomplete} assistant line(s) without a complete, "
                "consistent request id, model and usage), so no total is given."
            ),
        }
    if not requests:
        return {
            "tokens": None,
            "models": sorted(models),
            "note": "The subagent transcript held no usage entries.",
        }
    totals = {name: sum(counts[name] for _, counts in requests.values()) for name in _COUNTERS}
    return {
        "tokens": {"requests": len(requests), **totals},
        "models": sorted(models),
        "note": (
            "Summed from the subagent transcript that Claude Code wrote (its layout is not "
            "documented), one entry per request."
        ),
    }


def record(event: dict[str, object]) -> None:
    role = state.role_of(event.get("agent_type"))
    active = state.active_run()
    run = active.get("run") if active else None
    if role not in state.ROLES or not isinstance(run, str) or active is None:
        return
    kind = event.get("hook_event_name")
    if kind not in ("SubagentStart", "SubagentStop"):
        return
    agent_id = event.get("agent_id")
    if not isinstance(agent_id, str) or not agent_id:
        agent_id = "unknown"
    # One file per agent id, named by a digest so that two ids never share a file.
    shown = re.sub(r"[^A-Za-z0-9_-]", "_", agent_id)[:80]
    name = hashlib.sha256(agent_id.encode("utf-8", errors="replace")).hexdigest()[:32]
    folder = state.run_work(run) / "agents"
    path = folder / f"{name}.json"
    # An agent belongs to a stage only if the record tool had begun that stage for its
    # role. The stage's id is written at the start and again at the stop; the record
    # tool takes a result only when both name the stage it is ending.
    in_stage = active.get("stage") == state.ROLES[role] and isinstance(active.get("stage_id"), str)
    stage_id = active.get("stage_id") if in_stage else None
    usage: dict[str, object] | None = None
    if kind == "SubagentStop":
        # The transcript is read before the record is: reading it can take a while,
        # and another start or stop of the same agent may be recorded meanwhile.
        transcript = event.get("agent_transcript_path")
        if isinstance(transcript, str) and transcript:
            usage = read_usage(Path(transcript))
        else:
            usage = {"tokens": None, "note": "The event carried no transcript path."}
    # The record is read, changed and written back under the run's lock of its hook
    # records, which every hook and the record tool take: two hooks of one agent never
    # write over each other's start, stop or model.
    with state.agents_lock(run):
        folder.mkdir(parents=True, exist_ok=True)
        entry: dict[str, object] = {}
        if path.is_file():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            entry = loaded if isinstance(loaded, dict) else {}
        entry.update({"role": role, "agent_id": shown, "round": active.get("round")})
        # Every stage the agent started or stopped in, kept across restarts: a model it
        # reports later, even after its stage ended, is still a model of that stage.
        known = entry.get("stage_ids")
        entry["stage_ids"] = sorted(
            {item for item in (known if isinstance(known, list) else []) if isinstance(item, str)}
            | ({stage_id} if isinstance(stage_id, str) else set())
        )
        if kind == "SubagentStart":
            # An agent started again (resumed) is not a fresh result of a stage: what it
            # left before is dropped, and the count of starts shows it. The models it
            # reported stay: a model that ran is known whatever happens after.
            for key in ("ended_at", "stopped_in", "last_message", "usage"):
                entry.pop(key, None)
            starts = entry.get("starts")
            entry["starts"] = (starts if isinstance(starts, int) else 0) + 1
            entry["started_at"] = state.now()
            entry["stage_id"] = stage_id
        else:
            # Starts and stops are counted apart: two starts of one id can overlap, and a
            # stop does not say which of them ended.
            stops = entry.get("stops")
            entry["stops"] = (stops if isinstance(stops, int) else 0) + 1
            entry["ended_at"] = state.now()
            entry["stopped_in"] = stage_id
            message = event.get("last_assistant_message")
            entry["last_message"] = (
                message[:_MAX_MESSAGE_CHARS] if isinstance(message, str) else None
            )
            entry["usage"] = usage
            seen = entry.get("models_seen")
            reported = usage.get("models") if isinstance(usage, dict) else None
            entry["models_seen"] = sorted(
                {m for m in (seen if isinstance(seen, list) else []) if isinstance(m, str) and m}
                | {
                    m
                    for m in (reported if isinstance(reported, list) else [])
                    if isinstance(m, str) and m
                }
            )
        state.write_atomically(path, json.dumps(entry, indent=2) + "\n")


def main() -> int:
    try:
        event = json.load(sys.stdin)
        if isinstance(event, dict):
            record(event)
    except Exception as error:  # recording must never get in the way
        print(f"factory stage hook: {type(error).__name__}: {error}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
