"""A pattern check for what must not reach a public record.

This repository is public, and run records are written by agents and committed. Before
the record tool commits a file, it looks for contact details and for strings shaped like
credentials, and refuses the commit when it finds one.

It is a pattern check, not a guarantee. It finds e-mail addresses, international
telephone numbers, links to meeting, messaging and social-media services, and the
common shapes of access tokens and private keys. It cannot recognise a person's name, a
bare handle or a secret of an unknown shape; a person reads the pull request.
"""

from __future__ import annotations

import re

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@(?P<host>[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
# A leading "+" and at least eight more digits; a "+" that starts a date or a diff line
# of digits (`+2026-12-16`, `+20 000`) is not a number to call.
_PHONE = re.compile(r"(?<![0-9A-Za-z])\+(?![0-9]{4}-[0-9]{2}-[0-9]{2}\b)[0-9][0-9 ().-]{7,}[0-9]")
# Reserved for documentation and tests, or addresses that deliver to nobody.
_SAFE_HOSTS = ("example.com", "example.org", "example.net", "test", "example", "noreply.github.com")
# The trailer of a commit written with Claude Code; it is nobody's way to be reached.
_SAFE_ADDRESSES = ("noreply@anthropic.com",)
_SERVICES = (
    r"zoom\.us|meet\.google\.com|teams\.microsoft\.com|calendly\.com|cal\.com|t\.me|"
    r"telegram\.me|wa\.me|whatsapp\.com|linkedin\.com|twitter\.com|x\.com|instagram\.com|"
    r"facebook\.com|discord\.gg|discord\.com|signal\.me|signal\.group"
)
# A service's documentation and API hosts are not a way to reach a person.
_DOCUMENTATION = re.compile(
    r"(?:https?://)?(?:developers|graph|docs|api|business|help|faq|support)\.", re.IGNORECASE
)
_LINK = re.compile(
    rf"(?<![A-Za-z0-9.-])(?:[a-z0-9-]+\.)*(?:{_SERVICES})(?![A-Za-z0-9-])(?:/[^\s)>\]]*)?",
    re.IGNORECASE,
)
# A shape counts only at the start of a word: "task-internationalization" is not a key.
_SECRET = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    r"gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|sk-ant-[A-Za-z0-9_-]{10,}"
    r"|sk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}"
    r"|sk-[A-Za-z0-9]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"
    r"|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\."
    r")|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)


def _safe(match: re.Match[str]) -> bool:
    if match.group(0).lower() in _SAFE_ADDRESSES:
        return True
    host = match.group("host").lower()
    return any(host == safe or host.endswith("." + safe) for safe in _SAFE_HOSTS)


def found(text: str) -> list[tuple[str, str]]:
    """Each finding as (kind, the text that matched), in the order of the kinds below."""
    hits = [("an e-mail address", m.group(0)) for m in _EMAIL.finditer(text) if not _safe(m)]
    hits += [("a telephone number", m.group(0)) for m in _PHONE.finditer(text)]
    hits += [
        ("a meeting, messaging or social-media link", m.group(0))
        for m in _LINK.finditer(text)
        if not _DOCUMENTATION.match(m.group(0))
    ]
    hits += [("something shaped like a credential", m.group(0)) for m in _SECRET.finditer(text)]
    return hits


def contact_details(text: str) -> list[str]:
    """E-mail addresses and international telephone numbers in `text`."""
    return [
        value for kind, value in found(text) if kind in ("an e-mail address", "a telephone number")
    ]


def kinds(text: str) -> list[str]:
    """What was found, without the values: a refusal must not repeat what it refuses."""
    seen: dict[str, int] = {}
    for kind, _ in found(text):
        seen[kind] = seen.get(kind, 0) + 1
    return [f"{kind} ({count})" if count > 1 else kind for kind, count in seen.items()]


def redact(text: str) -> str:
    """The text with every finding replaced, longest first so that none is cut in half."""
    for value in sorted({value for _, value in found(text)}, key=len, reverse=True):
        text = text.replace(value, "[removed]")
    return text
