"""Price a fixed grid of inputs with the rating engine of one checked-out tree.

The price gate runs this file twice, once per side of a change, always taking the file
from the base branch:

    python -I price_snapshot.py --root <tree>  < price_inputs.json  > snapshot.json

It imports the tree's own `policypilot.seed.loader` and `policypilot.domain.rating`,
loads the tree's `data/seed`, and prices every product of the catalog against every
combination of the grid for the product's line. The output is plain JSON and depends on
nothing but the tree, so two trees with the same prices give identical output.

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


def snapshot(root: Path, grid: dict[str, Any]) -> dict[str, Any]:
    source = root / "apps" / "api" / "src"
    seed = root / "data" / "seed"
    sys.path.insert(0, str(source))
    os.environ["SEED_DIR"] = str(seed)

    from policypilot.domain.rating import engine, models
    from policypilot.seed import loader
    from pydantic import TypeAdapter

    for module in (engine, models, loader):
        origin = Path(module.__file__ or "").resolve()
        if not origin.is_relative_to(source.resolve()):
            raise RuntimeError(f"{module.__name__} was not loaded from the tree under test")

    catalog = loader.load_catalog(seed)
    inputs = TypeAdapter(models.QuoteInputs)
    cases: dict[str, Any] = {}
    products: dict[str, Any] = {}
    for product in sorted(catalog.products, key=lambda item: item.code):
        products[product.code] = {"line": product.line, "currency": product.currency}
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
            except Exception as error:  # the error's type is the recorded outcome
                cases[key] = {"error": type(error).__name__}
            else:
                cases[key] = _canonical(outcome)
    return {"schema": 1, "products": products, "cases": cases}


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, required=True, help="the checked-out tree to price")
    args = parser.parse_args()
    grid = json.load(sys.stdin)
    json.dump(
        snapshot(args.root.resolve(), grid), sys.stdout, sort_keys=True, separators=(",", ":")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
