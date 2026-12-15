"""The price-difference gate: no premium may change unless the change says so.

The gate prices one fixed grid of inputs (`price_inputs.json`) with the rating engine and
the seed tables of the base commit and of the head commit, and compares every money
figure and every eligibility outcome. The grid lives with the gate, not with the unit
tests, so editing the golden file cannot hide a change from it.

Any difference fails the gate unless the run's spec declares `price_change: true` and the
approval label is in force. A side that cannot be priced also fails: the gate never
passes on an error.

Limits, stated plainly: the grid covers every whole age in a wide range and every listed
band and class, but only a fixed list of life cover amounts; and the gate runs the code
of the change, so it detects a changed result, not code written to hide one.
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from factory.gates.model import GateResult

GATE = "price"
INPUTS = Path(__file__).with_name("price_inputs.json")
SNAPSHOT_SCRIPT = Path(__file__).with_name("price_snapshot.py")
SHOWN = 20
_TIMEOUT_SECONDS = 300


class SnapshotError(RuntimeError):
    """One side of the change could not be priced."""


@dataclass(frozen=True)
class Difference:
    case: str
    base: object
    head: object


def take_snapshot(root: Path, python: str) -> dict[str, object]:
    """Price the grid with the tree at `root`, using that tree's interpreter."""
    environment = {"PATH": os.environ.get("PATH", ""), "LANG": "C.UTF-8"}
    try:
        with INPUTS.open("rb") as grid:
            done = subprocess.run(  # noqa: S603
                [python, "-I", str(SNAPSHOT_SCRIPT), "--root", str(root)],
                stdin=grid,
                capture_output=True,
                timeout=_TIMEOUT_SECONDS,
                env=environment,
                cwd=str(root),
                check=False,
            )
    except (subprocess.TimeoutExpired, OSError) as error:
        raise SnapshotError(type(error).__name__) from error
    if done.returncode != 0:
        lines = done.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise SnapshotError(lines[-1][:300] if lines else f"exit code {done.returncode}")
    try:
        result = json.loads(done.stdout)
    except ValueError as error:
        raise SnapshotError("the output was not JSON") from error
    if not isinstance(result, dict) or not isinstance(result.get("cases"), dict):
        raise SnapshotError("the output has no cases")
    return result


def compare(base: dict[str, object], head: dict[str, object]) -> list[Difference]:
    """Every case whose outcome differs, including cases only one side has."""
    before, after = base["cases"], head["cases"]
    assert isinstance(before, dict)
    assert isinstance(after, dict)
    missing = "(no such product or case)"
    return [
        Difference(case, before.get(case, missing), after.get(case, missing))
        for case in sorted(set(before) | set(after))
        if before.get(case, missing) != after.get(case, missing)
    ]


def _show(outcome: object) -> str:
    if not isinstance(outcome, dict):
        return str(outcome)
    if "error" in outcome:
        return f"error {outcome['error']}"
    if not outcome.get("eligible"):
        return f"ineligible {outcome.get('reasons')}"
    text = (
        f"{outcome.get('premium_minor')} {outcome.get('currency')} {outcome.get('billing_period')}"
    )
    if outcome.get("variants"):
        text += f", variants {outcome['variants']}"
    return text


def price_gate(
    base: dict[str, object] | SnapshotError,
    head: dict[str, object] | SnapshotError,
    *,
    declared: bool,
    approved: bool,
    label: str,
) -> GateResult:
    data: dict[str, object] = {"declared": declared, "approved": approved}
    for side, taken in (("base", base), ("head", head)):
        if isinstance(taken, SnapshotError):
            summary = (
                f"The {side} commit could not be priced, so no comparison was made. "
                "The gate does not pass on an error."
            )
            data["differences"] = None
            return GateResult(GATE, "fail", summary, (f"{side}: {taken}",), data)
    assert isinstance(base, dict)
    assert isinstance(head, dict)
    differences = compare(base, head)
    cases = base["cases"]
    assert isinstance(cases, dict)
    data["cases"] = len(cases)
    data["differences"] = len(differences)
    if not differences:
        summary = f"No price difference: {len(cases)} fixed cases priced the same on both commits."
        return GateResult(GATE, "pass", summary, data=data)
    details = [
        f"{item.case}: {_show(item.base)} -> {_show(item.head)}" for item in differences[:SHOWN]
    ]
    if len(differences) > SHOWN:
        details.append(f"... and {len(differences) - SHOWN} more")
    if declared and approved:
        summary = (
            f"{len(differences)} of {len(cases)} fixed cases price differently. The spec "
            f"declares a price change and the '{label}' label is in force."
        )
        return GateResult(GATE, "pass", summary, tuple(details), data)
    missing = [
        text
        for text, present in (
            ("the run's spec does not declare price_change: true", declared),
            (f"the '{label}' label is not in force", approved),
        )
        if not present
    ]
    summary = (
        f"{len(differences)} of {len(cases)} fixed cases price differently, and "
        f"{' and '.join(missing)}. A price change needs both."
    )
    return GateResult(GATE, "fail", summary, tuple(details), data)
