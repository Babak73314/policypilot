"""The price-difference gate: no premium may change unless the change says so.

The gate prices one fixed grid of inputs (`price_inputs.json`) with the rating engine and
the seed tables of the base commit and of the head commit, and compares every money
figure and every eligibility outcome. The grid lives with the gate, not with the unit
tests, so editing the golden file cannot hide a change from it.

The gate fails, whatever the label says, when

- either side cannot be priced, completely and without a single error: every case of
  the grid for every product, each with a well-formed outcome;
- the head opened or imported a file of the tree that the risk policy does not protect,
  because then the result would rest on code nobody had to review;
- the head's history of published rate tables (`published_rate_tables.json`) is not
  the base's history with entries added at its end, or a table the head prices is not
  recorded there with exactly its contents: a version once published is never changed,
  removed from the history or published again with other contents, even after the
  product was removed and restored or the version was replaced in between;
- a rate table changed under a version that both sides publish (the repository's rule
  is that a published rate table is immutable: a change comes as a new version);
- a product prices differently although neither its rate-table version nor the engine
  version changed (the engine version changes with the logic).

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

import itertools
import json
import os
import re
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
# The history of published rate tables, kept in each tree beside the gate. It only grows:
# one entry (product code, rate-table version, digest of the table) per table published.
HISTORY_FILE = "factory/gates/published_rate_tables.json"
# A product code is one word: a case key is "<code> <inputs>", so a code with a space in
# it would make the product of a case ambiguous. A rate-table version follows the same
# grammar; a currency is three capital letters.
PRODUCT_CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
TABLE_VERSION = PRODUCT_CODE
CURRENCY = re.compile(r"[A-Z]{3}")
_HEX64 = re.compile(r"[0-9a-f]{64}")


class SnapshotError(RuntimeError):
    """One side of the change could not be priced."""


def _values(spec: object) -> list[object]:
    if isinstance(spec, dict):
        return list(range(int(spec["from"]), int(spec["to"]) + 1))
    assert isinstance(spec, list)
    return list(spec)


def expected_cases(line: str) -> list[str]:
    """The case keys the grid asks for, for one product line, as the snapshot writes
    them after the product code."""
    grid = json.loads(INPUTS.read_text(encoding="utf-8"))
    fields = grid.get(line)
    if not isinstance(fields, dict):
        raise SnapshotError(f"the grid has no inputs for the line {line!r}")
    names = list(fields)
    return [
        json.dumps(
            dict(zip(names, combination, strict=True)), sort_keys=True, separators=(",", ":")
        )
        for combination in itertools.product(*(_values(fields[name]) for name in names))
    ]


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def outcome_problem(outcome: object) -> str | None:
    """What is wrong with one priced outcome, or None when it is well-formed."""
    if not isinstance(outcome, dict) or "error" in outcome:
        return "holds no priced outcome"
    eligible = outcome.get("eligible")
    if eligible is False:
        reasons = outcome.get("reasons")
        if (
            set(outcome) != {"eligible", "reasons"}
            or not isinstance(reasons, list)
            or not (reasons and all(isinstance(reason, str) and reason for reason in reasons))
        ):
            return "is ineligible without its reasons"
        return None
    if eligible is not True:
        return "does not say whether it is eligible"
    expected = {
        "eligible", "premium_minor", "monthly_equivalent_minor", "billing_period",
        "currency", "variants", "breakdown",
    }  # fmt: skip
    if set(outcome) != expected:
        return "does not hold exactly the fields of a quote"
    variants, breakdown = outcome["variants"], outcome["breakdown"]
    if not (
        _whole(outcome["premium_minor"])
        and _whole(outcome["monthly_equivalent_minor"])
        and outcome["billing_period"] in ("monthly", "annual")
        and isinstance(outcome["currency"], str)
        and CURRENCY.fullmatch(outcome["currency"]) is not None
        and isinstance(variants, dict)
        and all(isinstance(key, str) and _whole(value) for key, value in variants.items())
        and isinstance(breakdown, list)
        and all(
            isinstance(line, list)
            and len(line) == 2
            and isinstance(line[0], int)
            and not isinstance(line[0], bool)
            and (line[1] is None or isinstance(line[1], str))
            for line in breakdown
        )
    ):
        return (
            "has a premium, a currency, a period, a variant or a breakdown line that is not usable"
        )
    return None


@dataclass(frozen=True)
class Difference:
    """One case whose outcome differs, with the product it belongs to (as the snapshot
    that holds the case lists it, not as parsed from the case's text)."""

    product: str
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
    taken = checked(result)
    # Read by the gate, not by the code under test: the history of the tree as committed.
    taken["history"] = read_history(root)
    return taken


def read_history(root: Path) -> object:
    """The history of published rate tables a tree holds, parsed; None when the tree has
    none (a base from before the history existed)."""
    path = root / HISTORY_FILE
    if not path.exists() and not path.is_symlink():
        return None
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {"unreadable": HISTORY_FILE}


def history_entries(raw: object, side: str) -> list[tuple[str, str, str]]:
    """The entries of a history, in order: (product code, rate-table version, digest).
    Raises SnapshotError when it is malformed or records one table twice."""
    if (
        not isinstance(raw, dict)
        or raw.get("schema") != 1
        or not set(raw) <= {"schema", "about", "tables"}
        or not isinstance(raw.get("tables"), list)
    ):
        raise SnapshotError(f"the {side}'s {HISTORY_FILE} is not a history of rate tables")
    entries: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(raw["tables"]):
        if not (
            isinstance(item, dict)
            and set(item) == {"product", "version", "sha256"}
            and all(isinstance(value, str) for value in item.values())
            and PRODUCT_CODE.fullmatch(item["product"])
            and TABLE_VERSION.fullmatch(item["version"])
            and _HEX64.fullmatch(item["sha256"])
        ):
            raise SnapshotError(f"entry {index} of the {side}'s {HISTORY_FILE} is malformed")
        identity = (item["product"], item["version"])
        if identity in seen:
            raise SnapshotError(
                f"the {side}'s {HISTORY_FILE} records {identity[0]} {identity[1]} twice"
            )
        seen.add(identity)
        entries.append((item["product"], item["version"], item["sha256"]))
    return entries


def history_problems(base: dict[str, object], head: dict[str, object]) -> list[str]:
    """Why the head's rate tables break the history of published tables.

    The base's history is the record of what was published; the head's must be the same
    entries followed by new ones, and every table the head prices must be recorded there
    with exactly its contents. A base without a history (before it existed) starts it."""
    try:
        before = [] if base.get("history") is None else history_entries(base["history"], "base")
        if head.get("history") is None:
            return [f"the head has no {HISTORY_FILE}"]
        after = history_entries(head["history"], "head")
    except SnapshotError as error:
        return [str(error)]
    problems: list[str] = []
    if after[: len(before)] != before:
        problems.append(
            f"an entry of the base's {HISTORY_FILE} was removed, reordered or rewritten; "
            "the history only grows at its end"
        )
    published = {(code, version): digest for code, version, digest in after}
    # What the base recorded stands, whatever the head's copy says.
    published.update({(code, version): digest for code, version, digest in before})
    products = head["products"]
    assert isinstance(products, dict)
    for code, product in sorted(products.items()):
        version = product["rate_table_version"]
        digest = published.get((code, version))
        if digest is None:
            problems.append(
                f"{code} {version} is not recorded in {HISTORY_FILE}; a rate table is "
                "published by adding its entry there"
            )
        elif digest != product["rate_table_sha256"]:
            problems.append(
                f"{code} {version} differs from the table once published under that version"
            )
    return problems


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
    if not isinstance(result.get("engine_version"), str) or not result["engine_version"]:
        raise SnapshotError("the snapshot has no engine version")
    expected: dict[str, str] = {}
    for code, product in products.items():
        if not (
            isinstance(code, str)
            and PRODUCT_CODE.fullmatch(code)
            and isinstance(product, dict)
            and isinstance(product.get("line"), str)
            and isinstance(product.get("currency"), str)
            and CURRENCY.fullmatch(product["currency"])
            and isinstance(product.get("rate_table_version"), str)
            and TABLE_VERSION.fullmatch(product["rate_table_version"])
            and isinstance(product.get("rate_table_sha256"), str)
            and _HEX64.fullmatch(product["rate_table_sha256"])
        ):
            raise SnapshotError(
                f"the product {str(code)[:60]!r} is not described completely (a one-word "
                "code, a line, a three-letter currency, a rate-table version and its digest)"
            )
        expected.update({f"{code} {case}": code for case in expected_cases(product["line"])})
    if set(cases) != set(expected):
        missing, extra = len(set(expected) - set(cases)), len(set(cases) - set(expected))
        raise SnapshotError(
            f"the snapshot does not hold exactly the grid's cases for its products "
            f"({missing} missing, {extra} not asked for)"
        )
    for case, outcome in cases.items():
        if (problem := outcome_problem(outcome)) is not None:
            raise SnapshotError(f"the case {case[:120]} {problem}")
        currency = products[expected[case]]["currency"]
        if (
            isinstance(outcome, dict)
            and outcome.get("eligible")
            and outcome["currency"] != currency
        ):
            raise SnapshotError(
                f"the case {case[:120]} is priced in {outcome['currency']}, its product in "
                f"{currency}"
            )
    return result


def product_of(snapshot: dict[str, object], case: str) -> str | None:
    """The product a case of a snapshot belongs to: the listed product whose code, and a
    space, the case begins with. Product codes are one word, so there is at most one."""
    products = snapshot["products"]
    assert isinstance(products, dict)
    owners = [code for code in products if case.startswith(f"{code} ")]
    return owners[0] if len(owners) == 1 else None


def compare(base: dict[str, object], head: dict[str, object]) -> list[Difference]:
    """Every case whose outcome differs, including cases only one side has."""
    before, after = base["cases"], head["cases"]
    assert isinstance(before, dict)
    assert isinstance(after, dict)
    missing = "(no such product or case)"
    differences: list[Difference] = []
    for case in sorted(set(before) | set(after)):
        if before.get(case, missing) == after.get(case, missing):
            continue
        owner = product_of(head, case) if case in after else product_of(base, case)
        if owner is None:
            raise SnapshotError(f"the case {case[:120]} belongs to no single product")
        differences.append(
            Difference(owner, case, before.get(case, missing), after.get(case, missing))
        )
    return differences


def republished(base: dict[str, object], head: dict[str, object]) -> list[str]:
    """Products whose rate table changed under a version that both sides publish."""
    before, after = base["products"], head["products"]
    assert isinstance(before, dict)
    assert isinstance(after, dict)
    return sorted(
        code
        for code in set(before) & set(after)
        if before[code].get("rate_table_version") == after[code].get("rate_table_version")
        and before[code].get("rate_table_sha256") != after[code].get("rate_table_sha256")
    )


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

    history = history_problems(before, after)
    data["history"] = history
    if history:
        summary = (
            "The history of published rate tables does not allow this change. A published "
            "rate table is never changed, removed from the history or published again with "
            "other contents, and the label does not change that."
        )
        return GateResult(GATE, "fail", summary, tuple(history[:SHOWN]), data)

    changed_tables = republished(before, after)
    data["republished"] = changed_tables
    if changed_tables:
        summary = (
            f"{len(changed_tables)} rate table(s) changed under a version that is already "
            "published. A published table is never changed: a change comes as a new "
            "version, and the label does not change that."
        )
        return GateResult(GATE, "fail", summary, tuple(changed_tables), data)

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
