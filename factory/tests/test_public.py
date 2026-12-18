"""The pattern check for what must not reach a public record.

Every example that the check should find is built from parts, so that this file itself
holds nothing that looks like a contact detail or a credential.
"""

from __future__ import annotations

import pytest

from factory import public

MADE_UP = "someone" + "@" + "mail.invalid"
NUMBER = "+" + "00 000 0000 000"


def host(*parts: str) -> str:
    return ".".join(parts)


def test_contact_details_are_found_and_test_addresses_are_not() -> None:
    assert public.contact_details(f"write to {MADE_UP} or call {NUMBER}") == [MADE_UP, NUMBER]
    for harmless in (
        "agent@policypilot.test logs in",
        "user@example.com and ops@mail.example.com",
        "Co-Authored-By: Claude <noreply@anthropic.com>",
        "12345+name@users.noreply.github.com",
        "run 20261216-0931-fix, cover 50,000,000, clause 4.1, +5 points",
        "the @dataclass decorator",
        "uses: astral-sh/setup-uv@v10.3.3 and actions/checkout@v7",
        "the pull request at https://github.com/owner/name/pull/7",
        "linux.com, max.com and box.community are not listed services",
        "the task-internationalization branch and the risk-assessment note",
        # The review's false alarms: dates, diff lines of digits, documentation hosts.
        "from 2026-12-01 to 2026-12-16, changed +2026-12-16",
        "+20 000 and a line +2026-12-16 in a diff",
        "see "
        + host("developers", "facebook", "com")
        + "/docs/whatsapp and https://"
        + host("graph", "facebook", "com")
        + "/v27.0",
    ):
        assert public.found(harmless) == [], harmless


@pytest.mark.parametrize(
    "address",
    [
        # A reserved name counts only as a whole domain, not as the end of another.
        "someone" + "@" + "notexample.com",
        "someone" + "@" + "example.com.evil.invalid",
        "someone" + "@" + "mytest.dev",
        "someone" + "@" + "contest.io",
        # One address of that vendor is the commit trailer; any other is an address.
        "sales" + "@" + "anthropic.com",
        "someone" + "@" + "github.com",
    ],
)
def test_an_address_is_safe_only_on_a_reserved_domain(address: str) -> None:
    assert public.found(f"mail {address} now") == [("an e-mail address", address)]


@pytest.mark.parametrize(
    "link",
    [
        "https://" + host("calendly", "com") + "/someone/30min",
        host("t", "me") + "/someone",
        host("wa", "me") + "/000000000",
        "https://" + host("www", "linkedin", "com") + "/in/someone",
        "https://" + host("x", "com") + "/someone",
        host("meet", "google", "com") + "/abc-defg-hij",
        "https://" + host("eu01", "zoom", "us") + "/j/000",
        host("signal", "me") + "/#p/someone",
    ],
)
def test_meeting_messaging_and_profile_links_are_found(link: str) -> None:
    assert public.kinds(f"reach me at {link}.") == ["a meeting, messaging or social-media link"]
    assert link not in public.redact(f"reach me at {link} today")


@pytest.mark.parametrize(
    "shape",
    [
        "ghp" + "_" + "a" * 36,
        "github" + "_pat_" + "a" * 30,
        "sk" + "-ant-" + "api03-" + "a" * 20,
        "sk" + "-" + "a" * 32,
        "sk" + "-proj-" + "a" * 40,
        "AKIA" + "A" * 16,
        "xox" + "b-" + "0" * 12,
        "-----BEGIN " + "RSA PRIVATE KEY-----",
        "eyJ" + "a" * 12 + "." + "eyJ" + "b" * 12 + ".sig",
    ],
)
def test_strings_shaped_like_credentials_are_found(shape: str) -> None:
    assert public.kinds(f"token: {shape}") == ["something shaped like a credential"]
    assert public.redact(f"token: {shape}").startswith("token: [removed]")


def test_a_refusal_names_kinds_and_counts_never_the_values() -> None:
    text = f"mail {MADE_UP} or {MADE_UP.replace('someone', 'other')}, call {NUMBER}"
    kinds = public.kinds(text)
    assert kinds == ["an e-mail address (2)", "a telephone number"]
    assert "mail.invalid" not in " ".join(kinds)
    assert public.redact(text) == "mail [removed] or [removed], call [removed]"
    assert public.kinds("nothing here") == []
