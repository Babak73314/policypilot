"""Turn gate results into text for a terminal, a job summary and a run record.

File names, spec text and error messages come from the change under review, so they are
data: before anything is printed, control characters and backticks are replaced and long
values are cut, and in Markdown the details sit inside a code block where nothing renders.
"""

from __future__ import annotations

from collections.abc import Sequence

from factory.gates.model import GateResult

_MARKS = {"pass": "PASS", "fail": "FAIL", "skipped": "SKIPPED"}
_LIMIT = 400


def clean(text: str) -> str:
    """Make a value from the change safe to print: one line, no markup, bounded length."""
    flat = "".join(ch if ch.isprintable() else "?" for ch in text).replace("`", "'")
    return flat if len(flat) <= _LIMIT else flat[:_LIMIT] + "..."


def passed(results: Sequence[GateResult]) -> bool:
    return all(result.status != "fail" for result in results)


def as_text(results: Sequence[GateResult]) -> str:
    lines: list[str] = []
    for result in results:
        lines.append(f"[{_MARKS[result.status]}] {result.gate}: {clean(result.summary)}")
        lines += [f"    - {clean(detail)}" for detail in result.details]
    lines.append("Result: " + ("no gate failed" if passed(results) else "at least one gate failed"))
    return "\n".join(lines)


def as_markdown(title: str, results: Sequence[GateResult], notes: Sequence[str] = ()) -> str:
    lines = [f"## {title}", "", "| Gate | Result | Summary |", "|---|---|---|"]
    for result in results:
        summary = clean(result.summary).replace("|", "/")
        lines.append(f"| {result.gate} | {_MARKS[result.status]} | {summary} |")
    for result in results:
        if result.details:
            lines += ["", f"**{result.gate}**", "", "```text"]
            lines += [clean(detail) for detail in result.details]
            lines.append("```")
    lines += ["", *[f"- {clean(note)}" for note in notes]]
    return "\n".join(lines) + "\n"


def as_record(
    where: str, base: str, head: str, results: Sequence[GateResult], notes: Sequence[str] = ()
) -> dict[str, object]:
    return {
        "where": where,
        "base_commit": base,
        "head_commit": head,
        "passed": passed(results),
        "notes": list(notes),
        "gates": {result.gate: result.as_dict() for result in results},
    }
