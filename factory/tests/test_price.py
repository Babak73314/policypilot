"""The price-difference gate: comparison, decisions, and real pricing of a copied tree."""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import subprocess
import sys
from decimal import Decimal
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


def digest_of(contents: str) -> str:
    """The digest a made-up rate table with these contents has."""
    return hashlib.sha256(contents.encode()).hexdigest()


OWN = "the tables of this snapshot"


def history_of(*tables: tuple[str, str, str], about: str = "") -> dict[str, object]:
    """A history of published rate tables: (product, version, contents) in order."""
    history: dict[str, object] = {
        "schema": 1,
        "tables": [
            {"product": code, "version": version, "sha256": digest_of(contents)}
            for code, version, contents in tables
        ],
    }
    if about:
        history["about"] = about
    return history


def snapshot(
    outcomes: dict[str, object],
    *,
    at: dict[tuple[str, int], object] | None = None,
    engine: str = "1",
    table: str = "2026.1",
    digest: str | None = None,
    loaded: object = (ENGINE,),
    currency: str = "USD",
    history: object = OWN,
) -> dict[str, object]:
    """A snapshot of the shape `price_snapshot.py` writes: every product of `outcomes`
    priced at every age of the grid with its outcome, except where `at` says otherwise.

    Its history records its own tables unless one is given; `gate()` puts the base's
    history in front of such a history, as a change that publishes a table would."""
    contents = digest or f"contents of {table}"
    products = {
        code: {
            "line": "life",
            "currency": currency,
            "rate_table_version": table,
            "rate_table_sha256": digest_of(contents),
        }
        for code in outcomes
    }
    cases = {key(code, age): outcome for code, outcome in outcomes.items() for age in AGES}
    for (code, age), outcome in (at or {}).items():
        cases[key(code, age)] = outcome
    if history == OWN:
        history = history_of(*((code, table, contents) for code in outcomes), about=OWN)
    return {
        "schema": 3,
        "engine_version": engine,
        "products": products,
        "cases": cases,
        "loaded": list(loaded),  # type: ignore[call-overload]
        "history": history,
    }


def grown(base: object, head: object) -> object:
    """The head as a change leaves it that adds its new tables to the base's history and
    leaves the recorded ones alone."""
    if not isinstance(head, dict) or not isinstance(base, dict):
        return head
    own = head.get("history")
    if not isinstance(own, dict) or own.get("about") != OWN:
        return head
    recorded = base.get("history")
    tables = list(recorded["tables"]) if isinstance(recorded, dict) else []  # type: ignore[call-overload]
    known = {(entry["product"], entry["version"]) for entry in tables}
    tables += [e for e in own["tables"] if (e["product"], e["version"]) not in known]  # type: ignore[union-attr]
    return {**head, "history": {"schema": 1, "tables": tables}}


def gate(base: object, head: object, *, declared: bool = False, approved: bool = False):
    return price_gate(
        base,  # type: ignore[arg-type]
        grown(base, head),  # type: ignore[arg-type]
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
        assert result.details == (
            "P 2026.1 differs from the table once published under that version",
            "Q 2026.1 differs from the table once published under that version",
        )
        assert "never changed" in result.summary
        # Before the history existed, the comparison of the two sides found it too.
        bootstrap = gate({**base, "history": None}, head, declared=True, approved=True)
        assert bootstrap.status == "fail"
        assert bootstrap.data["republished"] == ["P", "Q"]
    renamed = snapshot({"P": QUOTE, "Q": QUOTE}, table="2026.2", digest="contents of 2026.2")
    assert gate(base, renamed).status == "pass", "a new version with the same prices"


def test_a_product_added_or_removed_is_a_difference() -> None:
    one, two = snapshot({"P": QUOTE}), snapshot({"P": QUOTE, "Q": QUOTE})
    assert {item.case for item in compare(one, two)} == {key("Q", age) for age in AGES}
    assert len(compare(two, one)) == 30
    assert gate(one, two).status == "fail"
    assert gate(one, two, declared=True, approved=True).status == "pass"


CONFLICT = "{} differs from the table once published under that version"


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
    unit = rating_tests(tree)
    assert unit.returncode == 0, unit.stdout + unit.stderr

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
    unit = rating_tests(tree)
    assert unit.returncode != 0, unit.stdout + unit.stderr


def test_a_new_rate_table_version_is_a_difference_that_can_be_approved(tree: Path) -> None:
    before = take_snapshot(tree, sys.executable)
    git(tree, "apply", "--exclude=factory/runs/*", str(FIXTURES / "declared-price-change.diff"))
    unit = rating_tests(tree)
    assert unit.returncode == 0, unit.stdout + unit.stderr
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
    assert result.details == (CONFLICT.format("KESTREL-TERM-20 2026.1"),)
    # The review's case: a new engine version beside it does not make it acceptable.
    edit(tree, ENGINE, 'ENGINE_VERSION = "', 'ENGINE_VERSION = "9.')
    result = gate(before, take_snapshot(tree, sys.executable), declared=True, approved=True)
    assert result.status == "fail"
    assert result.details == (CONFLICT.format("KESTREL-TERM-20 2026.1"),)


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
    assert len(result.data["history"]) == 1
    assert "differs from the table once published" in result.data["history"][0]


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


# --------------------------------------------------------------------------- the fourth review: F09


A = ("P", "2026.1", "contents of 2026.1")
B = ("P", "2026.2", "contents of 2026.2")
CHANGED = {**QUOTE, "premium_minor": 7600}


def test_f09_a_published_version_restored_with_other_contents_is_refused() -> None:
    """The review's case: A, then B, then A again with other contents. The two sides
    of the change publish different versions, so only the history can see it."""
    base = snapshot({"P": QUOTE}, table="2026.2", history=history_of(A, B))
    head = snapshot(
        {"P": CHANGED}, table="2026.1", digest="contents of 2026.1, changed", engine="2"
    )
    for declared, approved in ((False, False), (True, True)):
        result = gate(base, head, declared=declared, approved=approved)
        assert result.status == "fail"
        assert result.details == (CONFLICT.format("P 2026.1"),)
        assert "label does not change that" in result.summary


def test_f09_a_published_version_restored_unchanged_is_an_ordinary_difference() -> None:
    base = snapshot({"P": QUOTE}, table="2026.2", history=history_of(A, B))
    head = snapshot({"P": CHANGED}, table="2026.1")
    assert gate(base, head).status == "fail"
    result = gate(base, head, declared=True, approved=True)
    assert result.status == "pass"
    assert result.data["history"] == []


def test_f09_a_product_removed_and_restored_keeps_its_history() -> None:
    history = history_of(A, ("Q", "2026.1", "contents of 2026.1"))
    base = snapshot({"Q": QUOTE}, history=history)  # P was removed earlier
    changed = snapshot({"P": QUOTE, "Q": QUOTE}, digest="contents of 2026.1")
    changed["products"]["P"]["rate_table_sha256"] = digest_of("P's table, other contents")  # type: ignore[index]
    result = gate(base, changed, declared=True, approved=True)
    assert result.status == "fail"
    assert result.details == (CONFLICT.format("P 2026.1"),)
    same = snapshot({"P": QUOTE, "Q": QUOTE})
    assert gate(base, same).status == "fail", "the restored product is a difference"
    assert gate(base, same, declared=True, approved=True).status == "pass"


@pytest.mark.parametrize(
    ("history", "problem"),
    [
        pytest.param(history_of(B), "was removed, reordered or rewritten", id="an entry removed"),
        pytest.param(history_of(B, A), "was removed, reordered or rewritten", id="reordered"),
        pytest.param(
            history_of(("P", "2026.1", "rewritten"), B),
            "was removed, reordered or rewritten",
            id="an entry rewritten",
        ),
        pytest.param(history_of(A, B, A), "records P 2026.1 twice", id="an entry twice"),
        pytest.param(history_of(A), "P 2026.2 is not recorded", id="the new table unrecorded"),
        pytest.param(None, "the head has no", id="no history"),
        pytest.param({"unreadable": "x"}, "is not a history", id="unreadable"),
        pytest.param({**history_of(A, B), "schema": 2}, "is not a history", id="another schema"),
        pytest.param({**history_of(A, B), "extra": 1}, "is not a history", id="an unknown key"),
        pytest.param(
            {"schema": 1, "tables": [{"product": "P", "version": "2026.1", "sha256": "x"}]},
            "is malformed",
            id="a digest that is not one",
        ),
        pytest.param(
            {"schema": 1, "tables": [{"product": "P Q", "version": "2026.1", "sha256": "0" * 64}]},
            "is malformed",
            id="a product code with a space",
        ),
    ],
)
def test_f09_the_history_only_grows_and_holds_every_priced_table(
    history: object, problem: str
) -> None:
    base = snapshot({"P": QUOTE}, history=history_of(A))
    head = snapshot({"P": CHANGED}, table="2026.2", history=history)
    result = gate(base, head, declared=True, approved=True)
    assert result.status == "fail"
    assert any(problem in line for line in result.details), result.details


def test_f09_a_history_rewritten_to_match_a_changed_table_does_not_hide_it() -> None:
    """The head rewrites the recorded digest of 2026.1 to the contents it now prices
    under that version: the base's record stands, and both are reported."""
    base = snapshot({"P": QUOTE}, history=history_of(A))
    rewritten = ("P", "2026.1", "contents of 2026.1, changed")
    head = snapshot(
        {"P": CHANGED}, digest="contents of 2026.1, changed", history=history_of(rewritten)
    )
    result = gate(base, head, declared=True, approved=True)
    assert result.status == "fail"
    assert result.details == (
        f"an entry of the base's {price.HISTORY_FILE} was removed, reordered or rewritten; "
        "the history only grows at its end",
        CONFLICT.format("P 2026.1"),
    )


def test_f09_a_new_version_recorded_at_the_end_is_accepted() -> None:
    base = snapshot({"P": QUOTE}, history=history_of(A))
    head = snapshot({"P": CHANGED}, table="2026.2", history=history_of(A, B))
    assert gate(base, head).status == "fail"
    result = gate(base, head, declared=True, approved=True)
    assert result.status == "pass"
    assert result.data["history"] == []
    # The same version again, with the same prices and contents: nothing to approve.
    assert gate(base, snapshot({"P": QUOTE}, history=history_of(A, B))).status == "pass"


def give_kestrel_a_new_version(tree: Path) -> None:
    """What the declared fixture does to the catalog, built from what the files hold
    rather than applied as a diff at fixed lines: a new version of Kestrel Term Life 20
    with one rate raised, and its entry appended to the history, wherever the history
    ends. A legitimate entry added to the history later does not disturb it (review 08,
    finding 17), and neither does a version of Kestrel itself that is no longer 2026.1:
    the version, its date and the rate are read from the product's own block and the
    new version is one the history does not hold yet (review 09, finding 17)."""
    products = tree / "data/seed/products.yaml"
    text = products.read_text(encoding="utf-8")
    start = text.index("  - code: KESTREL-TERM-20\n")
    end = text.find("\n  - code: ", start + 1)
    end = len(text) if end < 0 else end
    block = text[start:end]
    version = re.search(r'\n      version: "([^"\n]*)"', block)
    effective = re.search(r'\n      effective_from: "(\d{4})-(\d{2}-\d{2})"', block)
    rate = re.search(r'"40-49": \{non_smoker: "(\d+\.\d{3})"', block)
    assert version, "the Kestrel block has no version"
    assert effective, "the Kestrel block has no date"
    assert rate, "the Kestrel block has no rate for 40-49"
    assert price.TABLE_VERSION.fullmatch(version.group(1)), version.group(1)
    taken = set(kestrel_versions(tree))
    following = next_free_version(version.group(1), taken)
    raised = f"{Decimal(rate.group(1)) + Decimal('0.010'):.3f}"
    later = a_year_later(f"{effective.group(1)}-{effective.group(2)}")
    for old, new in (
        (version.group(0), f'\n      version: "{following}"'),
        (effective.group(0), f'\n      effective_from: "{later}"'),
        (rate.group(0), f'"40-49": {{non_smoker: "{raised}"'),
    ):
        block = block.replace(old, new, 1)
    products.write_text(text[:start] + block + text[end:], encoding="utf-8")
    append_history(tree, "KESTREL-TERM-20")


def next_free_version(current: str, taken: set[str]) -> str:
    """A version after `current` that `taken` does not hold, in the gate's grammar for
    a rate-table version (`price.TABLE_VERSION`), whatever form `current` has: a number
    at its end is counted on ("2026.1" gives "2026.2", "2026.2-rc1" gives "2026.2-rc2"),
    and a version that does not end in a number gets one ("2026.2-final" gives
    "2026.2-final-1"). Review 11, finding 15: the helper read only a year and a number.
    Review 12, finding 15: the number is counted on as text, so a version the gate
    accepts with thousands of digits is past no conversion limit."""
    ending = re.fullmatch(r"(.*?)(\d+)", current)
    stem, number = (ending.group(1), ending.group(2)) if ending else (f"{current}-", "0")
    number = plus_one(number)
    while f"{stem}{number}" in taken or f"{stem}{number}" == current:
        number = plus_one(number)
    following = f"{stem}{number}"
    assert price.TABLE_VERSION.fullmatch(following), following
    return following


def plus_one(digits: str) -> str:
    """A decimal number written as text, plus one, never converted to an integer."""
    kept = digits.rstrip("9")
    carried = "0" * (len(digits) - len(kept))
    return (kept[:-1] + str(int(kept[-1]) + 1) if kept else "1") + carried


def test_r11_15_the_next_version_keeps_the_form_of_the_current_one() -> None:
    assert next_free_version("2026.1", {"2026.1"}) == "2026.2"
    assert next_free_version("2026.1", {"2026.1", "2026.2"}) == "2026.3"
    assert next_free_version("2026.2-rc1", {"2026.1", "2026.2-rc1"}) == "2026.2-rc2"
    assert next_free_version("2026.2-final", {"2026.2-final"}) == "2026.2-final-1"
    assert next_free_version("v9", set()) == "v10"


def test_r12_15_a_version_with_thousands_of_digits_gets_a_next_one() -> None:
    """Review 12, finding 15: a version the price gate accepts, `v` and 4,301 nines,
    made the helper raise Python's integer conversion error."""
    long_version = "v" + "9" * 4301
    assert price.TABLE_VERSION.fullmatch(long_version)
    assert next_free_version(long_version, {long_version}) == "v1" + "0" * 4301
    assert next_free_version("v" + "1" * 4400, set()) == "v" + "1" * 4399 + "2"
    assert plus_one("0") == "1"
    assert plus_one("199") == "200"


def a_year_later(day: str) -> str:
    """The same day a year later, or 28 February for a leap day."""
    date = datetime.date.fromisoformat(day)
    try:
        return date.replace(year=date.year + 1).isoformat()
    except ValueError:
        return date.replace(year=date.year + 1, day=28).isoformat()


def test_r10_15_a_year_later_is_a_real_date() -> None:
    assert a_year_later("2026-01-01") == "2027-01-01"
    assert a_year_later("2028-02-29") == "2029-02-28"
    assert a_year_later("2027-12-31") == "2028-12-31"


def kestrel_versions(tree: Path) -> list[str]:
    history = json.loads((tree / price.HISTORY_FILE).read_text(encoding="utf-8"))
    return [
        entry["version"] for entry in history["tables"] if entry["product"] == "KESTREL-TERM-20"
    ]


def append_history(tree: Path, code: str) -> None:
    """Append the entry of the table `code` is priced with now to the history."""
    taken = take_snapshot(tree, sys.executable)
    product = taken["products"][code]  # type: ignore[index]
    path = tree / price.HISTORY_FILE
    history = json.loads(path.read_text(encoding="utf-8"))
    history["tables"].append(
        {
            "product": code,
            "version": product["rate_table_version"],
            "sha256": product["rate_table_sha256"],
        }
    )
    path.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")


def current_tables_are_recorded(taken: dict[str, object]) -> list[tuple[str, str, str]]:
    """Every table the catalog prices now has exactly its entry in the history; the
    history may hold older entries besides. Returns the history's entries."""
    entries = list(price.history_entries(taken["history"], "head"))
    recorded: dict[tuple[str, str], set[str]] = {}
    for code, version, digest in entries:
        recorded.setdefault((code, version), set()).add(digest)
    products = taken["products"]
    assert isinstance(products, dict)
    for code, item in products.items():
        assert recorded.get((code, item["rate_table_version"])) == {item["rate_table_sha256"]}
    return entries


@pytest.mark.parametrize("declared", [False, True], ids=["as committed", "after a new version"])
def test_f09_the_committed_history_holds_every_table_of_the_real_catalog(
    tree: Path, declared: bool
) -> None:
    """The whole check, on the catalog as committed and after a table gets a new version
    (as the declared fixture does). Review 07 found that this test compared the number
    of history entries with the number of products, which the first legitimate new
    version breaks: the history keeps the older entry as well."""
    if declared:
        give_kestrel_a_new_version(tree)
    taken = take_snapshot(tree, sys.executable)
    assert price.history_problems(taken, taken) == []
    entries = current_tables_are_recorded(taken)
    # Each product and version once in the history, whatever older entries it holds.
    assert len({(code, version) for code, version, _ in entries}) == len(entries)


def test_r06_13_the_catalog_check_holds_after_a_declared_new_version(tree: Path) -> None:
    """The review's case: after the declared fixture the history keeps the old version
    as well (14 entries for 13 products), which is right, and the check said it was not."""
    first = take_snapshot(tree, sys.executable)
    give_kestrel_a_new_version(tree)
    second = take_snapshot(tree, sys.executable)
    assert price.history_problems(first, second) == []
    before = current_tables_are_recorded(first)
    after = current_tables_are_recorded(second)
    # Every older entry is kept, and exactly one is added.
    assert set(before) < set(after)
    assert len(after) == len(before) + 1


def test_f09_on_the_real_catalog_a_version_cannot_come_back_with_other_contents(
    tree: Path,
) -> None:
    """Version 2026.1 of Kestrel Term Life 20, then 2026.2 (the declared fixture), then
    2026.1 again with 2026.2's rate: the history refuses it, with the label."""
    first = take_snapshot(tree, sys.executable)
    give_kestrel_a_new_version(tree)
    second = take_snapshot(tree, sys.executable)
    assert gate(first, second, declared=True, approved=True).status == "pass"
    products = "data/seed/products.yaml"
    edit(
        tree,
        products,
        'version: "2026.2"\n      effective_from: "2027-01-01"',
        'version: "2026.1"\n      effective_from: "2026-01-01"',
    )
    again = take_snapshot(tree, sys.executable)
    result = gate(second, again, declared=True, approved=True)
    assert result.status == "fail"
    assert result.details == (CONFLICT.format("KESTREL-TERM-20 2026.1"),)
    # 2026.1 as it was published is not a conflict: an ordinary, approvable difference.
    edit(tree, products, '"40-49": {non_smoker: "0.150"', '"40-49": {non_smoker: "0.140"')
    restored = take_snapshot(tree, sys.executable)
    result = gate(second, restored, declared=True, approved=True)
    assert result.status == "pass"
    assert result.data["history"] == []


# --------------------------------------------------------------------------- the fourth review: F11


@pytest.mark.parametrize("currency", ["U1D", "U$D", "usd", "Usd", "US", "USDT", " US", ""])
def test_f11_a_currency_is_three_capital_letters(currency: str) -> None:
    outcome = {**QUOTE, "currency": currency}
    assert price.outcome_problem(outcome) is not None
    with pytest.raises(SnapshotError, match="not usable"):
        checked(snapshot({"P": QUOTE}, at={("P", 4): outcome}))
    with pytest.raises(SnapshotError, match="three-letter currency"):
        checked(snapshot({"P": outcome}, currency=currency))
    result = gate(
        GOOD, snapshot({"P": QUOTE}, at={("P", 4): outcome}), declared=True, approved=True
    )
    assert result.status == "fail"
    assert "does not pass on an error" in result.summary


def test_f11_a_case_is_priced_in_its_products_currency() -> None:
    mixed = snapshot({"P": QUOTE}, at={("P", 4): {**QUOTE, "currency": "EUR"}})
    with pytest.raises(SnapshotError, match="priced in EUR, its product in USD"):
        checked(mixed)
    assert gate(GOOD, mixed, declared=True, approved=True).status == "fail"
    # A product that moves to another currency as a whole, under a new table, is an
    # ordinary difference.
    euro = snapshot({"P": {**QUOTE, "currency": "EUR"}}, currency="EUR", table="2026.2")
    assert gate(GOOD, euro).status == "fail"
    assert gate(GOOD, euro, declared=True, approved=True).status == "pass"


def test_f11_a_product_code_is_one_word() -> None:
    with pytest.raises(SnapshotError, match="one-word code"):
        checked(snapshot({"KESTREL TERM": QUOTE}))
    result = gate(GOOD, snapshot({"KESTREL TERM": QUOTE}), declared=True, approved=True)
    assert result.status == "fail"


@pytest.mark.parametrize("changed", ["P-1", "P-10"])
def test_f11_codes_that_share_a_prefix_are_told_apart(changed: str) -> None:
    base = snapshot({"P-1": QUOTE, "P-10": QUOTE})
    head = snapshot({"P-1": QUOTE, "P-10": QUOTE}, at={(changed, 3): CHANGED})
    differences = compare(base, head)
    assert [item.product for item in differences] == [changed]
    result = gate(base, head, declared=True, approved=True)
    assert result.status == "fail"
    assert result.data["unversioned"] == [changed]


def test_r08_17_the_catalog_tests_hold_after_another_legitimate_version(tree: Path) -> None:
    """Review 08, finding 17: a new version of another table, with its entry appended to
    the history, made the catalog test fail while applying the declared fixture, whose
    history hunk expects the history to end where it ends today."""
    products = tree / "data/seed/products.yaml"
    text = products.read_text(encoding="utf-8")
    start = text.index("  - code: EVERGREEN-AUTO-COMPREHENSIVE\n")
    rest = text[start:].replace('version: "2026.1"', 'version: "2026.2"', 1)
    products.write_text(text[:start] + rest, encoding="utf-8")
    append_history(tree, "EVERGREEN-AUTO-COMPREHENSIVE")
    first = take_snapshot(tree, sys.executable)
    assert price.history_problems(first, first) == []
    give_kestrel_a_new_version(tree)
    second = take_snapshot(tree, sys.executable)
    assert price.history_problems(first, second) == []
    before = current_tables_are_recorded(first)
    after = current_tables_are_recorded(second)
    assert set(before) < set(after)
    assert len(after) == len(before) + 1


@pytest.mark.parametrize("start", ["the catalog as committed", "a catalog already upgraded"])
def test_r09_17_the_catalog_tests_hold_after_a_legitimate_kestrel_upgrade(
    tree: Path, start: str
) -> None:
    """Review 09, finding 17: after a legitimate Kestrel 2026.2 with its history entry,
    the helper still looked for version 2026.1 and the rate 0.140, so the catalog test
    failed. It now reads them from the product's block and takes the next free version."""
    if start.startswith("a catalog already"):
        # Review 10, finding 15: the test assumed the catalog started at 2026.1.
        give_kestrel_a_new_version(tree)
    history = json.loads((tree / price.HISTORY_FILE).read_text(encoding="utf-8"))
    known = kestrel_versions(tree)
    give_kestrel_a_new_version(tree)
    first = take_snapshot(tree, sys.executable)
    one = first["products"]["KESTREL-TERM-20"]["rate_table_version"]  # type: ignore[index]
    give_kestrel_a_new_version(tree)
    second = take_snapshot(tree, sys.executable)
    two = second["products"]["KESTREL-TERM-20"]["rate_table_version"]  # type: ignore[index]
    # Two new versions the history did not hold, recorded in order after what it held,
    # whatever version the catalog started from (review 10, finding 15).
    assert one not in known
    assert two not in known
    assert one != two
    assert kestrel_versions(tree) == [*known, one, two]
    after = json.loads((tree / price.HISTORY_FILE).read_text(encoding="utf-8"))
    assert after["tables"][: len(history["tables"])] == history["tables"]
    assert price.history_problems(first, second) == []
    before = current_tables_are_recorded(first)
    after = current_tables_are_recorded(second)
    assert set(before) < set(after)
    assert len(after) == len(before) + 1


def set_kestrel_version(tree: Path, version: str) -> None:
    """Give Kestrel Term Life 20 the version `version` and record its table in the
    history, as a legitimate release of that version would."""
    products = tree / "data/seed/products.yaml"
    text = products.read_text(encoding="utf-8")
    start = text.index("  - code: KESTREL-TERM-20\n")
    end = text.find("\n  - code: ", start + 1)
    end = len(text) if end < 0 else end
    block, found = re.subn(
        r'\n      version: "[^"\n]*"', f'\n      version: "{version}"', text[start:end], count=1
    )
    assert found == 1
    products.write_text(text[:start] + block + text[end:], encoding="utf-8")
    append_history(tree, "KESTREL-TERM-20")


@pytest.mark.parametrize(
    ("start", "expected"),
    [
        ("2026.2-rc1", ["2026.2-rc2", "2026.2-rc3"]),
        ("2026.2-final", ["2026.2-final-1", "2026.2-final-2"]),
    ],
)
def test_r11_15_the_catalog_fixture_starts_from_any_version_the_gate_accepts(
    tree: Path, start: str, expected: list[str]
) -> None:
    """Review 11, finding 15: from a Kestrel version that the gate accepts but that is
    not a year and a number ("2026.2-rc1"), with its history entry, the price gate
    passed and the catalog fixture failed ("the Kestrel block has no version"). The
    fixture now reads any version in the gate's grammar; the versions it gives are
    written out here, not computed by it."""
    set_kestrel_version(tree, start)
    first = take_snapshot(tree, sys.executable)
    assert price.history_problems(first, first) == []
    known = kestrel_versions(tree)
    assert known[-1] == start
    give_kestrel_a_new_version(tree)
    one = take_snapshot(tree, sys.executable)
    give_kestrel_a_new_version(tree)
    two = take_snapshot(tree, sys.executable)
    versions = [
        taken["products"]["KESTREL-TERM-20"]["rate_table_version"]  # type: ignore[index]
        for taken in (one, two)
    ]
    assert versions == expected
    assert kestrel_versions(tree) == [*known, *expected]
    assert price.history_problems(first, one) == []
    assert price.history_problems(one, two) == []
    current_tables_are_recorded(two)
