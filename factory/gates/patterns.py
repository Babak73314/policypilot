"""Path patterns used by the policy file and by a spec's `allowed_paths`.

A pattern is a repository-relative POSIX path:

- `docs/` (trailing slash) matches every path under that directory;
- `docs/roadmap.md` matches that one file;
- `*` matches inside one path segment, `**` matches across segments (`docs/**/*.md`).
"""

from __future__ import annotations

import re
from functools import lru_cache

_WILDCARDS = re.compile(r"[*?]")


class PatternError(ValueError):
    """The pattern is not a clean repository-relative path pattern."""


def validate(pattern: str) -> str:
    """Return the pattern unchanged, or raise PatternError with the reason."""
    if not pattern or pattern != pattern.strip():
        raise PatternError("a path pattern must not be empty or padded with spaces")
    if pattern.startswith("/") or pattern.startswith("./") or "\\" in pattern:
        raise PatternError(f"{pattern!r}: use a repository-relative path with forward slashes")
    segments = pattern.rstrip("/").split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        raise PatternError(f"{pattern!r}: empty, '.' and '..' segments are not allowed")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in pattern):
        raise PatternError("a path pattern must not hold control characters")
    return pattern


@lru_cache(maxsize=1024)
def _regex(pattern: str, casefold: bool) -> re.Pattern[str]:
    flags = re.IGNORECASE if casefold else 0
    if pattern.endswith("/"):
        return re.compile(re.escape(pattern) + r".*|" + re.escape(pattern[:-1]), flags | re.DOTALL)
    parts: list[str] = []
    segments = pattern.split("/")
    for index, segment in enumerate(segments):
        last = index == len(segments) - 1
        if segment == "**":
            parts.append(r".*" if last else r"(?:[^/]+/)*")
            continue
        piece = "".join(
            r"[^/]*" if ch == "*" else r"[^/]" if ch == "?" else re.escape(ch) for ch in segment
        )
        parts.append(piece if last else piece + "/")
    return re.compile("".join(parts), flags | re.DOTALL)


def matches(pattern: str, path: str, *, casefold: bool = False) -> bool:
    """Whether `path` (a file path) is covered by `pattern`."""
    return _regex(pattern, casefold).fullmatch(path) is not None


def literal_prefix(pattern: str) -> str:
    """The part of the pattern before its first wildcard."""
    found = _WILDCARDS.search(pattern)
    return pattern if found is None else pattern[: found.start()]


def may_overlap(pattern: str, other: str) -> bool:
    """Whether some path could match both patterns. Errs on the side of yes.

    Used to stop a spec from granting itself a high-risk path: the comparison only looks
    at the literal prefixes, so `apps/**/*.md` overlaps `apps/api/evals/`.
    """
    first = literal_prefix(pattern).casefold()
    second = literal_prefix(other).casefold()
    first_open = pattern.endswith("/") or first != pattern.casefold()
    second_open = other.endswith("/") or second != other.casefold()
    if first_open and second.startswith(first):
        return True
    if second_open and first.startswith(second):
        return True
    return first == second


def covers_parent(pattern: str, directory: str) -> bool:
    """Whether `directory` (ending in '/') contains paths that `pattern` could match."""
    return literal_prefix(pattern).casefold().startswith(directory.casefold())
