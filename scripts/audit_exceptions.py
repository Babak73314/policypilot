#!/usr/bin/env python3
"""Check the list of accepted advisories before the audit uses it (Python 3.12, no dependencies).

    python3 scripts/audit_exceptions.py apps/api/pip-audit-ignore.txt apps/api/uv.lock

The security job runs `pip-audit` on the locked dependencies. An advisory that has no
fixed version can be accepted for a while by listing it in the exceptions file. This
script reads that file completely and checks every entry before a single ID reaches
the audit:

    # one or more comment lines with the reason
    <advisory ID>  <package>==<version>  <review date, YYYY-MM-DD>

- The ID has the shape of a PYSEC, GHSA or CVE identifier.
- The package is locked at exactly that version. After an upgrade the exception no
  longer applies: the new version is assessed again, or the entry is removed.
- The review date is a real date, not in the past and at most 92 days ahead.
- A reason stands directly above the entry.

It prints the accepted IDs, one per line, and exits with 0. On any problem, including
a file that cannot be read, it prints what is wrong and exits with 1, and nothing is
accepted.
"""

from __future__ import annotations

import re
import sys
import tomllib
from datetime import UTC, date, datetime
from pathlib import Path

MAX_DAYS_AHEAD = 92
_ID = re.compile(
    r"PYSEC-[0-9]{4}-[0-9]+|GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}|CVE-[0-9]{4}-[0-9]{4,}"
)
_PINNED = re.compile(
    r"(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)==(?P<version>[A-Za-z0-9][A-Za-z0-9.+!_-]*)"
)
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class ExceptionsError(ValueError):
    """The exceptions file, or the lock it is checked against, is not acceptable."""


def _normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def locked_versions(lock_text: str) -> dict[str, set[str]]:
    """The versions each package is locked at, by normalized name."""
    try:
        packages = tomllib.loads(lock_text).get("package", [])
    except tomllib.TOMLDecodeError as error:
        raise ExceptionsError(f"the lock file is not valid TOML: {error}") from error
    versions: dict[str, set[str]] = {}
    for package in packages if isinstance(packages, list) else []:
        name, version = package.get("name"), package.get("version")
        if isinstance(name, str) and isinstance(version, str):
            versions.setdefault(_normal(name), set()).add(version)
    if not versions:
        raise ExceptionsError("the lock file lists no packages")
    return versions


def accepted(text: str, lock_text: str, today: date) -> list[str]:
    """The advisory IDs the file accepts, or an ExceptionsError naming every problem."""
    versions = locked_versions(lock_text)
    problems: list[str] = []
    ids: list[str] = []
    reason = False
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            reason = False
            continue
        if line.startswith("#"):
            reason = reason or bool(line.lstrip("#").strip())
            continue
        where = f"line {number}"
        fields = line.split()
        has_reason, reason = reason, False
        if len(fields) != 3:
            problems.append(f"{where}: expected '<ID>  <package>==<version>  <review date>'")
            continue
        advisory, pinned, review = fields
        if not _ID.fullmatch(advisory):
            problems.append(f"{where}: the first field is not an advisory ID")
            continue
        if advisory in ids:
            problems.append(f"{where}: {advisory} is listed twice")
        if not has_reason:
            problems.append(f"{where}: {advisory} has no reason in a comment directly above it")
        pin = _PINNED.fullmatch(pinned)
        if pin is None:
            problems.append(f"{where}: {advisory} does not name '<package>==<version>'")
        else:
            locked = versions.get(_normal(pin.group("name")))
            if locked is None:
                problems.append(
                    f"{where}: {advisory} is accepted for {pin.group('name')}, which is no "
                    "longer a locked dependency; remove the entry"
                )
            elif locked != {pin.group("version")}:
                problems.append(
                    f"{where}: {advisory} was accepted for {pinned}, but the lock holds "
                    f"{', '.join(sorted(locked))}; assess that version again"
                )
        try:
            due = date.fromisoformat(review) if _DATE.fullmatch(review) else None
        except ValueError:
            due = None
        if due is None:
            problems.append(f"{where}: {advisory} has no review date that is a real date")
        elif due < today:
            problems.append(f"{where}: the exception for {advisory} was due for review on {due}")
        elif (due - today).days > MAX_DAYS_AHEAD:
            problems.append(
                f"{where}: the review date of {advisory} is more than {MAX_DAYS_AHEAD} days "
                "ahead; an exception is looked at again sooner than that"
            )
        ids.append(advisory)
    if problems:
        raise ExceptionsError("\n".join(problems))
    return ids


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: audit_exceptions.py <exceptions file> <uv.lock>", file=sys.stderr)
        return 1
    try:
        text = Path(argv[0]).read_text(encoding="utf-8")
        lock_text = Path(argv[1]).read_text(encoding="utf-8")
        ids = accepted(text, lock_text, datetime.now(UTC).date())
    except (OSError, UnicodeDecodeError, ExceptionsError) as error:
        print(f"{argv[0]} is not accepted:\n{error}", file=sys.stderr)
        return 1
    print("\n".join(ids))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
