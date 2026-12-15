#!/usr/bin/env python3
"""Record when a factory agent starts and stops (SubagentStart and SubagentStop hooks).

Claude Code passes the event as JSON on standard input. For one of the four factory
agents, while a run is active, this writes a small file under `factory/.work/<run>/agents/`
with the start time, the end time, the agent's final message and the token counts of its
requests. `run_record.py` folds those files into the run record, so times and counts in
a record come from the clock and from Claude Code, never from a model's own account.

Token counts are read from the subagent's transcript, whose path the SubagentStop event
carries. The layout of that file is not documented; if it cannot be read as expected the
counts stay empty and the record says why. Nothing here estimates a number.

This hook only records. It never blocks anything and always exits with code 0.
"""

from __future__ import annotations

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
    """
    if not transcript.is_file():
        return {"tokens": None, "note": "The subagent transcript was not found."}
    if transcript.stat().st_size > _MAX_TRANSCRIPT_BYTES:
        return {"tokens": None, "note": "The subagent transcript is too large to read."}
    requests: dict[str, tuple[str, dict[str, int]]] = {}
    with transcript.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            message = entry.get("message") if isinstance(entry, dict) else None
            if not isinstance(message, dict) or entry.get("type") != "assistant":
                continue
            identity, usage, model = message.get("id"), message.get("usage"), message.get("model")
            if not isinstance(identity, str) or not isinstance(usage, dict):
                continue
            counts = {
                name: value
                for name in _COUNTERS
                if isinstance(value := usage.get(name), int) and not isinstance(value, bool)
            }
            requests[identity] = (model if isinstance(model, str) else "", counts)
    if not requests:
        return {"tokens": None, "note": "The subagent transcript held no usage entries."}
    totals = {
        name: sum(counts.get(name, 0) for _, counts in requests.values()) for name in _COUNTERS
    }
    return {
        "tokens": {"requests": len(requests), **totals},
        "models": sorted({model for model, _ in requests.values() if model}),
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
    agent_id = event.get("agent_id")
    name = re.sub(r"[^A-Za-z0-9_-]", "_", agent_id)[:80] if isinstance(agent_id, str) else "unknown"
    folder = state.run_work(run) / "agents"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    entry: dict[str, object] = {}
    if path.is_file():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        entry = loaded if isinstance(loaded, dict) else {}
    entry.update({"role": role, "agent_id": name, "round": active.get("round")})
    if event.get("hook_event_name") == "SubagentStart":
        entry["started_at"] = state.now()
    elif event.get("hook_event_name") == "SubagentStop":
        entry["ended_at"] = state.now()
        message = event.get("last_assistant_message")
        entry["last_message"] = message[:_MAX_MESSAGE_CHARS] if isinstance(message, str) else None
        transcript = event.get("agent_transcript_path")
        if isinstance(transcript, str) and transcript:
            entry["usage"] = read_usage(Path(transcript))
        else:
            entry["usage"] = {"tokens": None, "note": "The event carried no transcript path."}
    else:
        return
    path.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")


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
