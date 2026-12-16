"""The text a customer reads for a quote, from fixed amounts.

The price gate compares what the engine returns. Between the engine and the customer a
premium is stored on a quote and written out by `render_quote`; these cases hold that
last step to fixed strings, so a change to how an amount is written fails here.
"""

from __future__ import annotations

import pytest

from policypilot.agents.guardrails import render_quote
from policypilot.db.models import Quote


def quote(premium: int, monthly: int, period: str, currency: str = "USD", **variants: int) -> Quote:
    items = [{"key": key, "premium_minor": amount} for key, amount in variants.items()]
    return Quote(
        premium_minor=premium,
        monthly_equivalent_minor=monthly,
        currency=currency,
        billing_period=period,
        variants={"items": items},
    )


@pytest.mark.parametrize(
    ("given", "text"),
    [
        (quote(7500, 7500, "monthly"), "$75.00 per month (estimate)"),
        (quote(1, 1, "monthly"), "$0.01 per month (estimate)"),
        (quote(96000, 8000, "annual"), "$960.00 per year (about $80.00 per month, estimate)"),
        (
            quote(123456, 10288, "annual", "EUR"),
            "€1,234.56 per year (about €102.88 per month, estimate)",
        ),
        (
            quote(4250, 4250, "monthly", non_smoker=4250, smoker=9875),
            "$42.50 per month (estimate) for non-smokers ($98.75 per month for smokers)",
        ),
    ],
)
def test_a_quote_is_written_with_exactly_its_stored_amounts(given: Quote, text: str) -> None:
    assert render_quote(given, "en") == text
