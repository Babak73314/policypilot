"""The machine-readable head of a run's `spec.md`.

A spec starts with a front matter block in the YAML subset of `subset_yaml`:

    ---
    run: "20261216-0931-short-slug"
    title: "One line that says what changes"
    price_change: false
    allowed_paths:
      - docs/development.md
      - apps/web/src/lib/
    ---

`allowed_paths` is the whole list of paths the change may touch (the run's own folder is
always allowed). `price_change` says whether any premium is meant to change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from factory.gates import patterns
from factory.gates.subset_yaml import SubsetYamlError, parse

RUN_ID = re.compile(r"[0-9]{8}-[0-9]{4}-[a-z0-9]+(?:-[a-z0-9]+)*")
SPEC_FILE = "spec.md"
_KEYS = {"run", "title", "price_change", "allowed_paths"}
_FENCE = "---"


class SpecError(ValueError):
    """The spec's front matter is missing or malformed."""


@dataclass(frozen=True)
class Spec:
    run: str
    title: str
    price_change: bool
    allowed_paths: tuple[str, ...]


def front_matter(text: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0] != _FENCE:
        raise SpecError("the spec must start with a '---' front matter line")
    try:
        end = lines.index(_FENCE, 1)
    except ValueError:
        raise SpecError("the front matter has no closing '---' line") from None
    return "\n".join(lines[1:end])


def parse_spec(text: str) -> Spec:
    try:
        document: dict[str, object] = dict(parse(front_matter(text)))
    except SubsetYamlError as error:
        raise SpecError(f"front matter, {error}") from error
    if set(document) != _KEYS:
        missing = sorted(_KEYS - set(document))
        unknown = sorted(set(document) - _KEYS)
        raise SpecError(f"front matter keys: missing {missing}, unknown {unknown}")
    run, title = document["run"], document["title"]
    price_change, allowed = document["price_change"], document["allowed_paths"]
    if not isinstance(run, str) or not RUN_ID.fullmatch(run):
        raise SpecError("'run' must be a run id such as 20261216-0931-short-slug")
    if not isinstance(title, str) or not title.strip():
        raise SpecError("'title' must be a non-empty string")
    if not isinstance(price_change, bool):
        raise SpecError("'price_change' must be true or false")
    if not isinstance(allowed, list) or not allowed:
        raise SpecError("'allowed_paths' must be a non-empty list of paths")
    checked: list[str] = []
    for entry in allowed:
        if not isinstance(entry, str):
            raise SpecError("'allowed_paths' entries must be paths")
        try:
            checked.append(patterns.validate(entry))
        except patterns.PatternError as error:
            raise SpecError(f"'allowed_paths': {error}") from error
    return Spec(run=run, title=title, price_change=price_change, allowed_paths=tuple(checked))
