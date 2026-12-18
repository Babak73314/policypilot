"""A strict parser for the small part of YAML the factory's files use.

`factory/policy.yaml` and the front matter of a run's `spec.md` are read by the gates in
CI and by a hook on every tool call, so they are parsed with the standard library only.
The parser accepts a deliberately small subset and rejects everything else with the line
number. Whatever it accepts means the same to a full YAML parser; a test checks that
against PyYAML on generated documents.

The subset:

    key: scalar
    key:
      - scalar
      - other scalar
    key:
      - name: scalar          # a list of flat mappings
        other: scalar
    key:
      name: scalar            # one nested flat mapping

Indentation is two spaces and the text is printable ASCII. A comment is a whole line that
starts with `#`. A scalar is `true`, `false`, a non-negative integer, a double-quoted
string without a double quote or a backslash inside, or a plain string. A plain string
starts with a letter, a digit, `_`, `.` or `/`, contains no `:` and no `#`, and is not
something YAML would read as another type (`yes`, `null`, `1.5`, `2026-12-16` and so
on): quote those.
"""

from __future__ import annotations

import re

Scalar = str | int | bool
Value = Scalar | list[Scalar] | list[dict[str, Scalar]] | dict[str, Scalar]

_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_INT = re.compile(r"0|[1-9][0-9]*")
_PLAIN = re.compile(r"[A-Za-z0-9_./][A-Za-z0-9_./*+,;=()'@%&!?<>|\[\]{}~$^ -]*")
_QUOTED = re.compile(r'"([^"\\]*)"')
# Words YAML 1.1 resolves to a boolean or to null, in any of their spellings.
_RESERVED_WORDS = frozenset({"y", "n", "yes", "no", "on", "off", "true", "false", "null"})
# A plain string that starts like a number must hold a character no number, date or
# time can contain; otherwise it has to be quoted.
_NUMBER_START = re.compile(r"[0-9.]")
_NOT_NUMERIC = re.compile(r"[g-wyzG-WYZ/*]")
_SPECIAL_FLOATS = frozenset({".inf", ".nan"})


class SubsetYamlError(ValueError):
    """The text is outside the accepted subset (or is not valid YAML at all)."""

    def __init__(self, line: int, message: str) -> None:
        super().__init__(f"line {line}: {message}")
        self.line = line


def _scalar(text: str, line: int) -> Scalar:
    if quoted := _QUOTED.fullmatch(text):
        return quoted.group(1)
    if text in ("true", "false"):
        return text == "true"
    if _INT.fullmatch(text):
        try:
            return int(text)
        except ValueError:  # more digits than Python converts
            raise SubsetYamlError(line, "the number is too long") from None
    if not _PLAIN.fullmatch(text):
        raise SubsetYamlError(line, f"unsupported value {text!r}; put it in double quotes")
    lowered = text.lower()
    if lowered in _RESERVED_WORDS or lowered in _SPECIAL_FLOATS:
        raise SubsetYamlError(line, f"{text!r} is not a plain string in YAML; quote it")
    if _NUMBER_START.match(text) and not _NOT_NUMERIC.search(text):
        raise SubsetYamlError(line, f"{text!r} could be read as a number or a date; quote it")
    return text


def _key_value(text: str, line: int) -> tuple[str, str | None]:
    """Split `key: value` or `key:`; the value is None when a block follows."""
    key, colon, rest = text.partition(":")
    if not colon or not _KEY.fullmatch(key):
        raise SubsetYamlError(line, f"expected 'key: value', found {text!r}")
    if key.lower() in _RESERVED_WORDS:
        raise SubsetYamlError(line, f"the key {key!r} is a reserved word in YAML")
    if not rest:
        return key, None
    if not rest.startswith(" ") or not rest[1:] or rest[1:] != rest[1:].strip():
        raise SubsetYamlError(line, "exactly one space must follow the colon")
    return key, rest[1:]


def _lines(text: str) -> list[tuple[int, int, str]]:
    """Return (line number, indent, content) for each line that is not blank or a comment."""
    rows: list[tuple[int, int, str]] = []
    for number, raw in enumerate(text.split("\n"), start=1):
        line = raw.removesuffix("\r")
        if "\t" in line:
            raise SubsetYamlError(number, "tab characters are not allowed")
        if any(not 32 <= ord(ch) < 127 for ch in line):
            raise SubsetYamlError(number, "only printable ASCII characters are allowed")
        stripped = line.strip(" ")
        if not stripped or stripped.startswith("#"):
            continue
        if line != line.rstrip(" "):
            raise SubsetYamlError(number, "trailing spaces are not allowed")
        rows.append((number, len(line) - len(line.lstrip(" ")), stripped))
    return rows


def _block(rows: list[tuple[int, int, str]], start: int, key: str, line: int) -> tuple[Value, int]:
    """Parse the indented block under `key:`; return the value and the next row index."""
    if start >= len(rows) or rows[start][1] != 2:
        raise SubsetYamlError(line, f"the key {key!r} has no value")
    if rows[start][2].startswith("- ") or rows[start][2] == "-":
        return _sequence(rows, start)
    mapping: dict[str, Scalar] = {}
    index = start
    while index < len(rows) and rows[index][1] > 0:
        number, indent, content = rows[index]
        if indent != 2:
            raise SubsetYamlError(number, "unexpected indentation")
        name, value = _key_value(content, number)
        if value is None:
            raise SubsetYamlError(number, "mappings may be nested one level only")
        if name in mapping:
            raise SubsetYamlError(number, f"duplicate key {name!r}")
        mapping[name] = _scalar(value, number)
        index += 1
    return mapping, index


def _sequence(rows: list[tuple[int, int, str]], start: int) -> tuple[Value, int]:
    scalars: list[Scalar] = []
    mappings: list[dict[str, Scalar]] = []
    index = start
    while index < len(rows) and rows[index][1] > 0:
        number, indent, content = rows[index]
        if indent != 2 or not content.startswith("- ") or content[2:] != content[2:].strip():
            raise SubsetYamlError(number, "expected a list item ('  - value')")
        item = content[2:]
        index += 1
        if _QUOTED.fullmatch(item) or ":" not in item:
            scalars.append(_scalar(item, number))
            continue
        entry: dict[str, Scalar] = {}
        name, value = _key_value(item, number)
        while True:
            if value is None:
                raise SubsetYamlError(number, "a list item's fields must be plain values")
            if name in entry:
                raise SubsetYamlError(number, f"duplicate key {name!r}")
            entry[name] = _scalar(value, number)
            if index >= len(rows) or rows[index][1] != 4:
                break
            number, _, content = rows[index]
            name, value = _key_value(content, number)
            index += 1
        mappings.append(entry)
    if scalars and mappings:
        raise SubsetYamlError(rows[start][0], "a list holds either values or mappings, not both")
    if mappings:
        return mappings, index
    return scalars, index


def parse(text: str) -> dict[str, Value]:
    """Parse a document of the subset into a dictionary. Raises SubsetYamlError otherwise."""
    rows = _lines(text)
    if not rows:
        # A full YAML parser reads an empty document as null, not as an empty mapping.
        raise SubsetYamlError(1, "the document is empty")
    document: dict[str, Value] = {}
    index = 0
    while index < len(rows):
        number, indent, content = rows[index]
        if indent != 0:
            raise SubsetYamlError(number, "unexpected indentation")
        key, value = _key_value(content, number)
        if key in document:
            raise SubsetYamlError(number, f"duplicate key {key!r}")
        index += 1
        if value is None:
            document[key], index = _block(rows, index, key, number)
        else:
            document[key] = _scalar(value, number)
    return document
