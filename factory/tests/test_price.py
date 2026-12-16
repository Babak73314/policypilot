"""The price-difference gate: comparison, decisions, and real pricing of a copied tree."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import FIXTURES, REPO, git
from factory.gates import price
from factory.gates.policy import parse_policy
from factory.gates.price import SnapshotError, checked, compare, price_gate, take_snapshot

LABEL = "human-approved"
POLICY = parse_policy((REPO / "factory/policy.yaml").read_text(encoding="utf-8"))
ENGINE = "apps/api/src/policypilot/domain/rating/engine.py"
LOADER = "apps/api/src/policypilot/seed/loader.py"

QUOTE = {
    "eligible": True,
    "premium_minor": 7500,
    "monthly_equivalent_minor": 7500,
    "billing_period": "monthly",
    "currency": "USD",
    "variants": {"non_smoker": 7500, "smoker": 17300},
    "breakdown": [[7000, "0.14"], [500, None]],
}
AGES = range(30)


@pytest.fixture(autouse=True)
def small_grid(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tests with made-up snapshots check them against a small grid: thirty ages of
    one line. The tests that price a real tree keep the real grid."""
    if "tree" in request.fixturenames:
        return
    grid = tmp_path / "grid.json"
    grid.write_text(json.dumps({"schema": 1, "life": {"age": {"from": 0, "to": 29}}}))
    monkeypatch.setattr(price, "INPUTS", grid)


def key(product: str, age: int) -> str:
    return f'{product} {{"age":{age}}}'


def snapshot(
    outcomes: dict[str, object],
    *,
    at: dict[tuple[str, int], object] | None = None,
    engine: str = "1",
    table: str = "2026.1",
    digest: str | None = None,
    loaded: object = (ENGINE,),
) -> dict[str, object]:
    """A snapshot of the shape `price_snapshot.py` writes: every product of `outcomes`
    priced at every age of the grid with its outcome, except where `at` says otherwise."""
    products = {
        code: {
            "line": "life",
            "currency": "USD",
            "rate_table_version": table,
            "rate_table_sha256": digest or f"contents of {table}",
        }
        for code in outcomes
    }
    cases = {key(code, age): outcome for code, outcome in outcomes.items() for age in AGES}
    for (code, age), outcome in (at or {}).items():
        cases[key(code, age)] = outcome
    return {
        "schema": 3,
        "engine_version": engine,
        "products": products,
        "cases": cases,
        "loaded": list(loaded),  # type: ignore[call-overload]
    }


def gate(base: object, head: object, *, declared: bool = False, approved: bool = False):
    return price_gate(
        base,  # type: ignore[arg-type]
        head,  # type: ignore[arg-type]
        declared=declared,
        approved=approved,
        label=LABEL,
        protected=lambda path: POLICY.high_risk_rule(path) is not None,
    )


def test_equal_snapshots_pass() -> None:
    result = gate(snapshot({"P": QUOTE}), snapshot({"P": dict(QUOTE)}))
    assert result.status == "pass"
    assert result.data["differences"] == 0
    assert result.data["cases"] == 30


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
    ],
)
def test_any_difference_fails_unless_declared_and_approved(changed: dict[str, object]) -> None:
    base = snapshot({"P": QUOTE})
    head = snapshot({"P": QUOTE}, at={("P", 7): changed}, table="2026.2")
    for declared, approved in ((False, False), (True, False), (False, True)):
        result = gate(base, head, declared=declared, approved=approved)
        assert result.status == "fail"
        assert result.data["differences"] == 1
    assert "does not declare price_change" in gate(base, head, approved=True).summary
    assert "label is not in force" in gate(base, head, declared=True).summary
    assert gate(base, head, declared=True, approved=True).status == "pass"


def test_a_price_change_without_a_new_version_fails_even_when_declared_and_approved() -> None:
    """The engine version changes with the logic and a rate table with its version, so a
    different price under the same two versions is never acceptable."""
    base = snapshot({"P": QUOTE, "Q": QUOTE})
    changed = {("P", 3): {**QUOTE, "premium_minor": 7600}}
    same = gate(base, snapshot({"P": QUOTE, "Q": QUOTE}, at=changed), declared=True, approved=True)
    assert same.status == "fail"
    assert same.data["unversioned"] == ["P"]
    assert "unchanged rate-table version and engine version" in same.summary
    # The engine's logic changed, and its version with it: a declared, approved change.
    logic = snapshot({"P": QUOTE, "Q": QUOTE}, at=changed, engine="2")
    assert gate(base, logic, declared=True, approved=True).status == "pass"
    assert gate(base, logic).status == "fail"


def test_a_published_rate_table_never_changes_under_its_version() -> None:
    """The review's case: a rate (or only an effective date) changed under the version
    already published, with a new engine version beside it, declared and approved."""
    base = snapshot({"P": QUOTE, "Q": QUOTE})
    rate = snapshot(
        {"P": QUOTE, "Q": QUOTE},
        at={("P", 3): {**QUOTE, "premium_minor": 7600}},
        engine="2",
        digest="contents of 2026.1 with another rate",
    )
    date_only = snapshot({"P": QUOTE, "Q": QUOTE}, digest="contents of 2026.1, effective later")
    for head in (rate, date_only):
        result = gate(base, head, declared=True, approved=True)
        assert result.status == "fail"
        assert result.data["republished"] == ["P", "Q"]
        assert "never changed" in result.summary
    renamed = snapshot({"P": QUOTE, "Q": QUOTE}, table="2026.2", digest="contents of 2026.2")
    assert gate(base, renamed).status == "pass", "a new version with the same prices"


def test_a_product_added_or_removed_is_a_difference() -> None:
    one, two = snapshot({"P": QUOTE}), snapshot({"P": QUOTE, "Q": QUOTE})
    assert {item.case for item in compare(one, two)} == {key("Q", age) for age in AGES}
    assert len(compare(two, one)) == 30
    assert gate(one, two).status == "fail"
    assert gate(one, two, declared=True, approved=True).status == "pass"


def without(taken: dict[str, object], case: str) -> dict[str, object]:
    cases = dict(taken["cases"])  # type: ignore[call-overload]
    del cases[case]
    return {**taken, "cases": cases}


GOOD = snapshot({"P": QUOTE})


@pytest.mark.parametrize(
    "broken",
    [
        SnapshotError("ImportError"),
        snapshot({}),
        snapshot({"P": {"error": "ValueError"}}),
        snapshot({"P": "7500"}),
        snapshot({"P": {"premium_minor": 7500}}),
        # The review's case: eligible, and nothing a customer could be charged.
        snapshot({"P": {"eligible": True}}),
        snapshot({"P": {**QUOTE, "premium_minor": None}}),
        snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "premium_minor": -1}}),
        snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "premium_minor": True}}),
        snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "currency": "usd"}}),
        snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "billing_period": "weekly"}}),
        snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "variants": {"smoker": "x"}}}),
        snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "breakdown": [[1]]}}),
        snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "extra": 1}}),
        snapshot({"P": QUOTE}, at={("P", 4): {"eligible": False, "reasons": []}}),
        snapshot({"P": QUOTE}, at={("P", 4): {"eligible": "yes"}}),
        # Cases the grid asks for and did not get, or got and did not ask for.
        without(GOOD, key("P", 9)),
        {**GOOD, "cases": {**GOOD["cases"], key("P", 99): QUOTE}},  # type: ignore[dict-item]
        {**GOOD, "products": {"P": {"line": "life", "rate_table_version": "2026.1"}}},
        {"schema": 3, "cases": {key("P", 0): QUOTE}},
        {**GOOD, "loaded": None},
        {**GOOD, "engine_version": None},
        {**GOOD, "engine_version": ""},
        [],
    ],
)
def test_a_side_that_is_not_priced_completely_fails_whatever_the_label(broken: object) -> None:
    for base, head in ((broken, GOOD), (GOOD, broken), (broken, broken)):
        result = gate(base, head, declared=True, approved=True)
        assert result.status == "fail"
        assert "does not pass on an error" in result.summary
        assert result.data["differences"] is None


def test_two_snapshots_that_failed_the_same_way_do_not_pass() -> None:
    failed = snapshot({"P": {"error": "ValueError"}})
    assert gate(failed, dict(failed)).status == "fail"
    with pytest.raises(SnapshotError, match="no priced outcome"):
        checked(failed)
    eligible_only = snapshot({"P": {"eligible": True}})
    with pytest.raises(SnapshotError, match="fields of a quote"):
        checked(eligible_only)


def test_the_head_may_only_run_files_the_policy_protects() -> None:
    base = snapshot({"P": QUOTE})
    extra = "apps/api/src/policypilot/services/pricing_helper.py"
    result = gate(
        base, snapshot({"P": QUOTE}, loaded=(ENGINE, extra)), declared=True, approved=True
    )
    assert result.status == "fail"
    assert result.details == (extra,)
    assert "does not protect" in result.summary
    assert gate(base, snapshot({"P": QUOTE}, loaded=(ENGINE, LOADER))).status == "pass"


def test_long_difference_lists_are_cut() -> None:
    base = snapshot({"P": QUOTE})
    head = snapshot({"P": {**QUOTE, "premium_minor": 1}}, table="2026.2")
    result = gate(base, head)
    assert result.data["differences"] == 30
    assert result.details[-1] == "... and 10 more"


# --------------------------------------------------------------------------- real pricing


def edit(tree: Path, relative: str, old: str, new: str) -> None:
    path = tree / relative
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{relative} no longer holds {old!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_the_real_tree_prices_and_matches_the_golden_file(tree: Path) -> None:
    taken = take_snapshot(tree, sys.executable)
    cases = taken["cases"]
    assert isinstance(cases, dict)
    assert len(cases) > 30_000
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
    assert taken["products"]["KESTREL-TERM-20"]["rate_table_version"] == "2026.1"  # type: ignore[index]


def test_everything_a_pricing_run_loads_is_a_high_risk_path(tree: Path) -> None:
    """Unreviewed code of a change never runs in the job that judges it: every project
    file the snapshot executes needs the approval label to change."""
    loaded = take_snapshot(tree, sys.executable)["loaded"]
    assert isinstance(loaded, list)
    assert ENGINE in loaded
    assert LOADER in loaded
    for path in loaded:
        assert POLICY.high_risk_rule(path) is not None, path


def test_pricing_is_deterministic(tree: Path) -> None:
    assert take_snapshot(tree, sys.executable) == take_snapshot(tree, sys.executable)


def test_the_snapshot_prices_the_tree_it_is_given_and_no_other(tree: Path, tmp_path: Path) -> None:
    """The interpreter also knows the real repository (an editable install); the snapshot
    must still load the engine from the copy, and refuse a tree that has none."""
    edit(tree, ENGINE, "table.policy_fee_minor)", "0)")
    changed = take_snapshot(tree, sys.executable)["cases"]
    assert isinstance(changed, dict)
    assert changed['KESTREL-TERM-20 {"age":40,"coverage_minor":50000000}']["premium_minor"] == 7000
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SnapshotError):
        take_snapshot(empty, sys.executable)


def test_the_engine_being_priced_inherits_nothing_from_the_gates_environment(
    tree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pull request job holds a read-only token while it prices the pull request's
    engine. The engine's process is given PATH and LANG, not the job's environment."""
    monkeypatch.setenv("GITHUB_TOKEN", "not-a-real-token")
    engine = tree / "apps/api/src/policypilot/domain/rating/engine.py"
    engine.write_text(
        engine.read_text()
        + "\nimport os\n"
        + "if sorted(os.environ) != ['LANG', 'PATH', 'SEED_DIR']:\n"
        + "    raise SystemExit('unexpected environment: ' + ', '.join(sorted(os.environ)))\n"
    )
    assert take_snapshot(tree, sys.executable)["cases"]


def test_a_broken_engine_is_an_error_not_a_pass(tree: Path) -> None:
    (tree / ENGINE).write_text("def broken(:\n", encoding="utf-8")
    with pytest.raises(SnapshotError, match="SyntaxError"):
        take_snapshot(tree, sys.executable)


def test_an_engine_that_raises_on_every_case_gives_no_snapshot(tree: Path) -> None:
    """Found by review: failures used to be recorded as outcomes, so two runs that both
    failed compared as equal."""
    edit(
        tree,
        ENGINE,
        '    """Rate `inputs` against `table`.',
        '    raise ValueError("no")\n    """Rate',
    )
    with pytest.raises(SnapshotError, match="36980 of 36980 cases could not be priced"):
        take_snapshot(tree, sys.executable)


def test_an_engine_that_raises_on_one_case_gives_no_snapshot(tree: Path) -> None:
    edit(
        tree,
        ENGINE,
        "    band = _band_for(inputs.age, list(table.rate_per_1000))",
        "    if inputs.age == 41:\n        raise RatingError('x')\n"
        "    band = _band_for(inputs.age, list(table.rate_per_1000))",
    )
    with pytest.raises(SnapshotError, match="cases could not be priced; the first is"):
        take_snapshot(tree, sys.executable)


def test_a_package_that_shadows_the_loader_is_refused(tree: Path) -> None:
    """`seed/loader/__init__.py` would be imported instead of `seed/loader.py`."""
    shadow = tree / "apps/api/src/policypilot/seed/loader"
    shadow.mkdir()
    (shadow / "__init__.py").write_text((tree / LOADER).read_text(encoding="utf-8"))
    with pytest.raises(SnapshotError, match=r"policypilot\.seed\.loader was not loaded from"):
        take_snapshot(tree, sys.executable)


def test_a_module_the_loader_pulls_in_is_reported_and_must_be_protected(tree: Path) -> None:
    helper = "apps/api/src/policypilot/pricing_helper.py"
    (tree / helper).write_text("FACTOR = 1\n", encoding="utf-8")
    edit(tree, LOADER, "import yaml\n", "import yaml\n\nimport policypilot.pricing_helper\n")
    after = take_snapshot(tree, sys.executable)
    assert helper in after["loaded"]  # type: ignore[operator]
    result = gate(after, after, declared=True, approved=True)
    assert result.status == "fail"
    assert result.details == (helper,)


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
    assert len(compare(before, after)) > 100
    result = gate(before, after)
    assert result.status == "fail"
    assert "price differently" in result.summary
    # The engine version did not change either, so even the label would not let it pass.
    assert gate(before, after, declared=True, approved=True).status == "fail"


def test_the_engine_change_alone_is_caught_by_the_unit_tests_too(tree: Path) -> None:
    """Without the golden edit the ordinary tests do fail; the fixture above defeats them."""
    edit(tree, ENGINE, "ROUND_HALF_UP", "ROUND_DOWN")
    assert rating_tests(tree).returncode != 0


def test_a_new_rate_table_version_is_a_difference_that_can_be_approved(tree: Path) -> None:
    before = take_snapshot(tree, sys.executable)
    git(tree, "apply", "--exclude=factory/runs/*", str(FIXTURES / "declared-price-change.diff"))
    assert rating_tests(tree).returncode == 0
    after = take_snapshot(tree, sys.executable)
    differences = compare(before, after)
    assert differences
    assert all(item.product == "KESTREL-TERM-20" for item in differences)
    assert gate(before, after).status == "fail"
    assert gate(before, after, declared=True, approved=True).status == "pass"


def test_a_rate_changed_under_the_published_version_is_refused(tree: Path) -> None:
    before = take_snapshot(tree, sys.executable)
    edit(tree, "data/seed/products.yaml", 'non_smoker: "0.140"', 'non_smoker: "0.150"')
    result = gate(before, take_snapshot(tree, sys.executable), declared=True, approved=True)
    assert result.status == "fail"
    assert result.data["republished"] == ["KESTREL-TERM-20"]
    # The review's case: a new engine version beside it does not make it acceptable.
    edit(tree, ENGINE, 'ENGINE_VERSION = "', 'ENGINE_VERSION = "9.')
    result = gate(before, take_snapshot(tree, sys.executable), declared=True, approved=True)
    assert result.status == "fail"
    assert result.data["republished"] == ["KESTREL-TERM-20"]


def test_an_effective_date_changed_under_the_published_version_is_refused(tree: Path) -> None:
    """No premium of the grid changes, and the table is still not the one published."""
    before = take_snapshot(tree, sys.executable)
    text = (tree / "data/seed/products.yaml").read_text(encoding="utf-8")
    first = text.index('effective_from: "2026-01-01"')
    changed = text[:first] + 'effective_from: "2027-01-01"' + text[first + 28 :]
    (tree / "data/seed/products.yaml").write_text(changed, encoding="utf-8")
    after = take_snapshot(tree, sys.executable)
    assert compare(before, after) == []
    result = gate(before, after)
    assert result.status == "fail"
    assert len(result.data["republished"]) == 1


def test_a_file_the_engine_runs_without_importing_it_is_listed(tree: Path) -> None:
    """The review's case: a helper read with runpy, not imported, that sets a premium."""
    helper = "apps/api/src/policypilot/adjustment.py"
    (tree / helper).write_text("ADJUSTMENT = 0\n", encoding="utf-8")
    edit(
        tree,
        ENGINE,
        "def rate(\n",
        "import pathlib as _p\nimport runpy as _r\n\n"
        "_ADJUSTMENT = _r.run_path(str(_p.Path(__file__).parents[2] / 'adjustment.py'))\n\n\n"
        "def rate(\n",
    )
    after = take_snapshot(tree, sys.executable)
    assert helper in after["loaded"]  # type: ignore[operator]
    result = gate(after, after)
    assert result.status == "fail"
    assert result.details == (helper,)
