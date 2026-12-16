"""The price-difference gate: no premium may change unless the change says so.

The gate prices one fixed grid of inputs (`price_inputs.json`) with the rating engine and
the seed tables of the base commit and of the head commit, and compares every money
figure and every eligibility outcome. The grid lives with the gate, not with the unit
tests, so editing the golden file cannot hide a change from it.

The gate fails, whatever the label says, when

- either side cannot be priced, completely and without a single error;
- the head ran a project file that the risk policy does not protect, because then the
  result would rest on code nobody had to review;
- a product prices differently although neither its rate-table version nor the engine
  version changed (the repository's rule is that a published rate table is immutable and
  the engine version changes with the logic).

Any other difference fails unless the run's spec declares `price_change: true` and the
approval label is in force.

Limits, stated plainly: the gate prices what the engine returns for the seed tables. It
does not exercise the database, the quoting service or the way a premium is displayed;
those paths are protected by the risk policy instead. The grid covers every whole age in
a wide range and every listed band and class, but only a fixed list of life cover
amounts. And the gate runs the code of the change, so it detects a changed result, not
code written to hide one.
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Callable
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

    @property
    def product(self) -> str:
        return self.case.split(" ", 1)[0]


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
    return checked(result)


def checked(result: object) -> dict[str, object]:
    """Return the snapshot if it is complete and well-formed; raise SnapshotError if not."""
    if not isinstance(result, dict):
        raise SnapshotError("the output is not a snapshot")
    cases, products, loaded = result.get("cases"), result.get("products"), result.get("loaded")
    if not isinstance(cases, dict) or not cases:
        raise SnapshotError("the snapshot has no priced case")
    if not isinstance(products, dict) or not products:
        raise SnapshotError("the snapshot has no product")
    if not isinstance(loaded, list) or not all(isinstance(path, str) for path in loaded):
        raise SnapshotError("the snapshot does not say which project files it loaded")
    if not isinstance(result.get("engine_version"), str):
        raise SnapshotError("the snapshot has no engine version")
    for case, outcome in cases.items():
        if not isinstance(outcome, dict) or "error" in outcome or "eligible" not in outcome:
            raise SnapshotError(f"the case {case[:120]} holds no priced outcome")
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


def same_version(base: dict[str, object], head: dict[str, object], product: str) -> bool:
    """Whether `product` exists on both sides with an unchanged rate-table version, under
    an unchanged engine version."""
    before, after = base["products"], head["products"]
    assert isinstance(before, dict)
    assert isinstance(after, dict)
    if product not in before or product not in after:
        return False
    return base.get("engine_version") == head.get("engine_version") and before[product].get(
        "rate_table_version"
    ) == after[product].get("rate_table_version")


def _show(outcome: object) -> str:
    if not isinstance(outcome, dict):
        return str(outcome)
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
    protected: Callable[[str], bool] | None = None,
) -> GateResult:
    """`protected` tells whether the risk policy covers a repository path."""
    data: dict[str, object] = {"declared": declared, "approved": approved, "differences": None}
    sides: list[dict[str, object]] = []
    for side, taken in (("base", base), ("head", head)):
        try:
            if isinstance(taken, SnapshotError):
                raise taken
            sides.append(checked(taken))
        except SnapshotError as error:
            summary = (
                f"The {side} commit could not be priced, so no comparison was made. "
                "The gate does not pass on an error, and the label does not change that."
            )
            return GateResult(GATE, "fail", summary, (f"{side}: {error}",), data)
    before, after = sides
    cases = before["cases"]
    loaded = after["loaded"]
    assert isinstance(cases, dict)
    assert isinstance(loaded, list)
    data["cases"] = len(cases)

    unprotected = sorted(path for path in loaded if protected is not None and not protected(path))
    if unprotected:
        summary = (
            "The pricing run loaded project files that the risk policy does not protect, so "
            "its result rests on code nobody has to review. Add them to factory/policy.yaml."
        )
        return GateResult(GATE, "fail", summary, tuple(unprotected), data)

    differences = compare(before, after)
    data["differences"] = len(differences)
    if not differences:
        summary = f"No price difference: {len(cases)} fixed cases priced the same on both commits."
        return GateResult(GATE, "pass", summary, data=data)
    details = [
        f"{item.case}: {_show(item.base)} -> {_show(item.head)}" for item in differences[:SHOWN]
    ]
    if len(differences) > SHOWN:
        details.append(f"... and {len(differences) - SHOWN} more")

    unversioned = sorted(
        {item.product for item in differences if same_version(before, after, item.product)}
    )
    data["unversioned"] = unversioned
    if unversioned:
        summary = (
            f"{len(differences)} of {len(cases)} fixed cases price differently, and "
            f"{len(unversioned)} product(s) do so under an unchanged rate-table version and "
            "engine version. A price change comes with a new version of one of them; the "
            "label does not change that."
        )
        return GateResult(GATE, "fail", summary, (*unversioned, *details), data)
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
