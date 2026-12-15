"""The price-difference gate: comparison, decisions, and real pricing of a copied tree."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from conftest import FIXTURES, git
from factory.gates.price import SnapshotError, compare, price_gate, take_snapshot

LABEL = "human-approved"


def snapshot(**cases: object) -> dict[str, object]:
    return {"schema": 1, "cases": dict(cases)}


QUOTE = {
    "eligible": True,
    "premium_minor": 7500,
    "monthly_equivalent_minor": 7500,
    "billing_period": "monthly",
    "currency": "USD",
    "variants": {"non_smoker": 7500, "smoker": 17300},
    "breakdown": [[7000, "0.14"], [500, None]],
}


def gate(base: object, head: object, *, declared: bool = False, approved: bool = False):
    return price_gate(base, head, declared=declared, approved=approved, label=LABEL)  # type: ignore[arg-type]


def test_equal_snapshots_pass() -> None:
    result = gate(snapshot(a=QUOTE), snapshot(a=dict(QUOTE)))
    assert result.status == "pass"
    assert result.data["differences"] == 0


@pytest.mark.parametrize(
    "changed",
    [
        {**QUOTE, "premium_minor": 7501},
        {**QUOTE, "monthly_equivalent_minor": 7499},
        {**QUOTE, "variants": {"non_smoker": 7500, "smoker": 17301}},
        {**QUOTE, "breakdown": [[7001, "0.14"], [499, None]]},
        {**QUOTE, "billing_period": "annual"},
        {**QUOTE, "currency": "EUR"},
        {"eligible": False, "reasons": ["age_out_of_range"]},
        {"error": "RatingError"},
    ],
)
def test_any_difference_fails_unless_declared_and_approved(changed: dict[str, object]) -> None:
    base, head = snapshot(a=QUOTE), snapshot(a=changed)
    for declared, approved in ((False, False), (True, False), (False, True)):
        result = gate(base, head, declared=declared, approved=approved)
        assert result.status == "fail"
        assert result.data["differences"] == 1
    assert "does not declare price_change" in gate(base, head, approved=True).summary
    assert "label is not in force" in gate(base, head, declared=True).summary
    assert gate(base, head, declared=True, approved=True).status == "pass"


def test_a_product_added_or_removed_is_a_difference() -> None:
    assert [item.case for item in compare(snapshot(a=QUOTE), snapshot(a=QUOTE, b=QUOTE))] == ["b"]
    assert [item.case for item in compare(snapshot(a=QUOTE, b=QUOTE), snapshot(a=QUOTE))] == ["b"]
    assert gate(snapshot(a=QUOTE), snapshot()).status == "fail"


def test_a_side_that_cannot_be_priced_fails_even_when_approved() -> None:
    for base, head in (
        (SnapshotError("ImportError"), snapshot(a=QUOTE)),
        (snapshot(a=QUOTE), SnapshotError("SyntaxError")),
    ):
        result = gate(base, head, declared=True, approved=True)
        assert result.status == "fail"
        assert "does not pass on an error" in result.summary


def test_long_difference_lists_are_cut() -> None:
    base = snapshot(**{f"case{index}": QUOTE for index in range(30)})
    head = snapshot(**{f"case{index}": {**QUOTE, "premium_minor": 1} for index in range(30)})
    result = gate(base, head)
    assert result.data["differences"] == 30
    assert result.details[-1] == "... and 10 more"


# --------------------------------------------------------------------------- real pricing


def test_the_real_tree_prices_and_matches_the_golden_file(tree: Path) -> None:
    taken = take_snapshot(tree, sys.executable)
    cases = taken["cases"]
    assert isinstance(cases, dict)
    assert len(cases) > 30_000
    assert not any("error" in outcome for outcome in cases.values())
    kestrel = cases['KESTREL-TERM-20 {"age":40,"coverage_minor":50000000}']
    assert kestrel["premium_minor"] == 7500
    assert kestrel["variants"] == {"non_smoker": 7500, "smoker": 17300}
    tollgate = cases[
        'TOLLGATE-LIABILITY {"annual_mileage_band":"low","claims_last_5y":3,'
        '"driver_age":70,"vehicle_class":"economy"}'
    ]
    assert (tollgate["premium_minor"], tollgate["monthly_equivalent_minor"]) == (77501, 6458)
    assert cases['SOLACE-GOLD {"age":65,"dependents":0,"region":"north"}'] == {
        "eligible": False,
        "reasons": ["age_out_of_range"],
    }


def test_pricing_is_deterministic(tree: Path) -> None:
    assert take_snapshot(tree, sys.executable) == take_snapshot(tree, sys.executable)


def test_the_snapshot_prices_the_tree_it_is_given_and_no_other(tree: Path, tmp_path: Path) -> None:
    """The interpreter also knows the real repository (an editable install); the snapshot
    must still load the engine from the copy, and refuse a tree that has none."""
    engine = tree / "apps/api/src/policypilot/domain/rating/engine.py"
    engine.write_text(engine.read_text().replace("table.policy_fee_minor)", "0)"), encoding="utf-8")
    changed = take_snapshot(tree, sys.executable)["cases"]
    assert isinstance(changed, dict)
    assert changed['KESTREL-TERM-20 {"age":40,"coverage_minor":50000000}']["premium_minor"] == 7000
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SnapshotError):
        take_snapshot(empty, sys.executable)


def test_a_broken_engine_is_an_error_not_a_pass(tree: Path) -> None:
    engine = tree / "apps/api/src/policypilot/domain/rating/engine.py"
    engine.write_text("def broken(:\n", encoding="utf-8")
    with pytest.raises(SnapshotError, match="SyntaxError"):
        take_snapshot(tree, sys.executable)


def rating_tests(tree: Path) -> subprocess.CompletedProcess[str]:
    """Run the repository's own rating unit tests inside the copied tree."""
    api = tree / "apps/api"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "tests/unit/rating", "-q", "-p", "no:cacheprovider"],
        cwd=api,
        env={"PYTHONPATH": str(api / "src"), "PATH": "/usr/bin:/bin", "HOME": str(tree)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_silent_price_change_passes_the_unit_tests_and_fails_the_gate(tree: Path) -> None:
    """The case the gate exists for: the rounding rule changes and the golden file is
    edited to match, so the ordinary tests stay green."""
    before = take_snapshot(tree, sys.executable)
    assert rating_tests(tree).returncode == 0

    git(tree, "apply", "--exclude=factory/runs/*", str(FIXTURES / "silent-price-change.diff"))
    unit = rating_tests(tree)
    assert unit.returncode == 0, unit.stdout + unit.stderr

    after = take_snapshot(tree, sys.executable)
    differences = compare(before, after)
    assert len(differences) > 100
    result = gate(before, after)
    assert result.status == "fail"
    assert "price differently" in result.summary


def test_the_engine_change_alone_is_caught_by_the_unit_tests_too(tree: Path) -> None:
    """Without the golden edit the ordinary tests do fail; the fixture above defeats them."""
    engine = tree / "apps/api/src/policypilot/domain/rating/engine.py"
    engine.write_text(engine.read_text().replace("ROUND_HALF_UP", "ROUND_DOWN"), encoding="utf-8")
    assert rating_tests(tree).returncode != 0


def test_a_seed_rate_change_is_a_difference(tree: Path) -> None:
    before = take_snapshot(tree, sys.executable)
    git(tree, "apply", "--exclude=factory/runs/*", str(FIXTURES / "declared-price-change.diff"))
    assert rating_tests(tree).returncode == 0
    differences = compare(before, take_snapshot(tree, sys.executable))
    assert differences
    assert all(item.case.startswith("KESTREL-TERM-20 ") for item in differences)
