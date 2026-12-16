"""Price a fixed grid of inputs with the rating engine of one checked-out tree.

The price gate runs this file twice, once per side of a change, always taking the file
from the base branch:

    python -I price_snapshot.py --root <tree>  < price_inputs.json  > snapshot.json

It imports the tree's own `policypilot.seed.loader` and `policypilot.domain.rating`,
loads the tree's `data/seed`, and prices every product of the catalog against every
combination of the grid for the product's line. The output is plain JSON and depends on
nothing but the tree, so two trees with the same prices give identical output.

It refuses to produce a snapshot, and exits with an error, when

- one of the three modules it prices with was not loaded from its expected file in the
  tree (a package that shadows `seed/loader.py`, for example);
- any project module was loaded from outside the tree;
- the catalog has no product, or any single case raises instead of returning a quote
  or an ineligibility. A pricing failure is never recorded as an outcome.

The snapshot also lists every project file the run loaded, so the gate can check that
each of them is a path the risk policy protects.

It is a regression detector, not a sandbox: it runs the tree's code and reports what that
code returns. Code that behaves differently when it is observed is out of its reach; the
risk gate covers that by path.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from pathlib import Path
from typing import Any

SCHEMA = 2
PACKAGE = "policypilot"
EXPECTED = {
    "policypilot.domain.rating.engine": "apps/api/src/policypilot/domain/rating/engine.py",
    "policypilot.domain.rating.models": "apps/api/src/policypilot/domain/rating/models.py",
    "policypilot.seed.loader": "apps/api/src/policypilot/seed/loader.py",
}


class SnapshotRefusedError(RuntimeError):
    """The tree cannot be priced in a way the gate may trust."""


def _values(spec: Any) -> list[Any]:
    if isinstance(spec, dict):
        return list(range(int(spec["from"]), int(spec["to"]) + 1))
    return list(spec)


def _canonical(outcome: Any) -> dict[str, Any]:
    if not outcome.eligible:
        return {"eligible": False, "reasons": [reason.split(":")[0] for reason in outcome.reasons]}
    return {
        "eligible": True,
        "premium_minor": outcome.premium_minor,
        "monthly_equivalent_minor": outcome.monthly_equivalent_minor,
        "billing_period": outcome.billing_period,
        "currency": outcome.currency,
        "variants": {variant.key: variant.premium_minor for variant in outcome.variants},
        "breakdown": [
            [
                line.amount_minor,
                None if line.factor is None else format(line.factor.normalize(), "f"),
            ]
            for line in outcome.breakdown
        ],
    }


def _loaded_project_files(root: Path) -> list[str]:
    """Repository-relative paths of the files of the tree that this run loaded as code.

    The interpreter's own environment (its installed dependencies) and this script are
    left out: the first comes from the dependency lock, the second from the gate. Raises
    when a module of the project's package came from anywhere but the tree."""
    environment = Path(sys.prefix).resolve()
    this_file = Path(__file__).resolve()
    files: list[str] = []
    for name, module in sorted(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        if origin is None:
            continue
        path = Path(origin).resolve()
        if path == this_file or path.is_relative_to(environment):
            continue
        if path.is_relative_to(root):
            files.append(path.relative_to(root).as_posix())
        elif name == PACKAGE or name.startswith(PACKAGE + "."):
            raise SnapshotRefusedError(f"{name} was loaded from outside the tree under test")
    return files


def snapshot(root: Path, grid: dict[str, Any]) -> dict[str, Any]:
    source = root / "apps" / "api" / "src"
    seed = root / "data" / "seed"
    sys.path.insert(0, str(source))
    os.environ["SEED_DIR"] = str(seed)

    from policypilot.domain.rating import engine, models
    from policypilot.seed import loader
    from pydantic import TypeAdapter

    for module in (engine, models, loader):
        expected = (root / EXPECTED[module.__name__]).resolve()
        if Path(module.__file__ or "").resolve() != expected:
            raise SnapshotRefusedError(
                f"{module.__name__} was not loaded from {EXPECTED[module.__name__]}"
            )

    catalog = loader.load_catalog(seed)
    inputs = TypeAdapter(models.QuoteInputs)
    cases: dict[str, Any] = {}
    products: dict[str, Any] = {}
    failures: list[str] = []
    for product in sorted(catalog.products, key=lambda item: item.code):
        products[product.code] = {
            "line": product.line,
            "currency": product.currency,
            "rate_table_version": product.rate_table.version,
        }
        fields = grid[product.line]
        names = list(fields)
        for combination in itertools.product(*(_values(fields[name]) for name in names)):
            given = dict(zip(names, combination, strict=True))
            key = f"{product.code} {json.dumps(given, sort_keys=True, separators=(',', ':'))}"
            try:
                outcome = engine.rate(
                    inputs.validate_python({"line": product.line, **given}),
                    product.rate_table.factors,
                    currency=product.currency,
                )
                cases[key] = _canonical(outcome)
            except Exception as error:  # every failure is collected and refuses the snapshot
                failures.append(f"{key}: {type(error).__name__}")
    if failures:
        raise SnapshotRefusedError(
            f"{len(failures)} of {len(failures) + len(cases)} cases could not be priced; "
            f"the first is {failures[0]}"
        )
    if not products or not cases:
        raise SnapshotRefusedError("the catalog has no product to price")
    return {
        "schema": SCHEMA,
        "engine_version": str(engine.ENGINE_VERSION),
        "products": products,
        "cases": cases,
        "loaded": _loaded_project_files(root),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, required=True, help="the checked-out tree to price")
    args = parser.parse_args()
    grid = json.load(sys.stdin)
    try:
        result = snapshot(args.root.resolve(), grid)
    except SnapshotRefusedError as refusal:
        print(f"SnapshotRefusedError: {refusal}", file=sys.stderr)
        return 1
    json.dump(result, sys.stdout, sort_keys=True, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
