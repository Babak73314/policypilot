"""The YAML subset: what it accepts must mean the same to a full YAML parser."""

from __future__ import annotations

import pytest
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from conftest import FIXTURES, REPO
from factory.gates.spec import front_matter
from factory.gates.subset_yaml import SubsetYamlError, parse


def test_the_documented_shapes() -> None:
    text = (
        "# a comment\n"
        "version: 1\n"
        "flag: true\n"
        'title: "Quoted: with # marks"\n'
        "plain: The engine computes every premium.\n"
        "\n"
        "paths:\n"
        "  - docs/\n"
        "  - apps/web/src/**/*.ts\n"
        "high:\n"
        "  - path: data/seed/\n"
        "    reason: Rate tables.\n"
        "  - path: .github/\n"
        "    reason: Workflows.\n"
        "nested:\n"
        "  name: value\n"
    )
    parsed = parse(text)
    assert parsed == yaml.safe_load(text)
    assert parsed["high"] == [
        {"path": "data/seed/", "reason": "Rate tables."},
        {"path": ".github/", "reason": "Workflows."},
    ]


@pytest.mark.parametrize(
    "text",
    [
        "key: yes",  # a boolean in YAML 1.1
        "key: Null",
        "key: 1.5",
        "key: 2026-12-16",
        "key: 0x1F",
        "key: 010",
        "key: 1_000",
        "key: .inf",
        "key: -1",
        "key: a: b",
        "key: value # trailing comment",
        "key: 'single quoted'",
        'key: "with \\" escape"',
        "key: [a, b]",
        "key: {a: b}",
        "key: *alias",
        "key: &anchor value",
        "key: |",
        "key:",
        "key:  two spaces",
        "key: value\nkey: again",
        "\tkey: value",
        "key: value ",
        " key: value",
        "key:\n    - too deep",
        "key:\n  - a\n  - b: c",
        "key:\n  inner:\n    deeper: x",
        "on: value",
        "- item",
        "key: value\n...",
        "<<: value",
        'key: "caf\u00e9"',
        "",
        "\n\n",
        "# only a comment\n",
        'key: "line\u0085break"',
    ],
)
def test_everything_else_is_rejected(text: str) -> None:
    with pytest.raises(SubsetYamlError):
        parse(text)


@pytest.mark.parametrize("text", ["", "\n", "# only a comment\n"])
def test_an_empty_document_is_refused_because_yaml_reads_it_as_null(text: str) -> None:
    assert yaml.safe_load(text) is None
    with pytest.raises(SubsetYamlError, match="empty"):
        parse(text)


def test_the_error_names_the_line() -> None:
    with pytest.raises(SubsetYamlError, match="line 3"):
        parse("a: 1\nb: 2\nc: yes\n")


@pytest.mark.parametrize(
    "path", ["factory/policy.yaml", "factory/templates/spec.md", *sorted(FIXTURES.glob("*.diff"))]
)
def test_the_repositorys_own_files_parse_like_pyyaml(path: object) -> None:
    text = (REPO / str(path)).read_text(encoding="utf-8")
    if str(path).endswith(".md"):
        text = front_matter(text)
    elif str(path).endswith(".diff"):
        spec = text.split("/spec.md\n@@", 1)[1].split("\ndiff --git", 1)[0]
        added = [line[1:] for line in spec.split("\n")[1:] if line.startswith("+")]
        text = front_matter("\n".join(added))
    assert parse(text) == yaml.safe_load(text)


_key = st.from_regex(r"[a-z_][a-z0-9_]{0,8}", fullmatch=True)
_plain = st.text(
    alphabet=st.sampled_from(list("abcxyzABCXYZ0123456789_./*+,;=()'@%&!?<>|[]{}~$^ -eEoOtTfFnN")),
    min_size=1,
    max_size=12,
)
_quoted = st.text(
    alphabet=st.characters(blacklist_characters='"\\', min_codepoint=32, max_codepoint=0x24F),
    max_size=12,
).map(lambda value: f'"{value}"')
_scalar = st.one_of(
    _plain,
    _quoted,
    st.sampled_from(["true", "false", "yes", "No", "null", "~", "0", "7", "42", "1.0", "1e3"]),
)


@st.composite
def _documents(draw: st.DrawFn) -> str:
    lines: list[str] = []
    for key in draw(st.lists(_key, min_size=0, max_size=4, unique=True)):
        shape = draw(st.sampled_from(["scalar", "list", "maps", "map"]))
        if shape == "scalar":
            lines.append(f"{key}: {draw(_scalar)}")
        elif shape == "list":
            lines.append(f"{key}:")
            lines += [f"  - {item}" for item in draw(st.lists(_scalar, min_size=1, max_size=3))]
        elif shape == "maps":
            lines.append(f"{key}:")
            for _ in range(draw(st.integers(1, 2))):
                fields = draw(st.lists(_key, min_size=1, max_size=3, unique=True))
                for position, field in enumerate(fields):
                    lead = "  - " if position == 0 else "    "
                    lines.append(f"{lead}{field}: {draw(_scalar)}")
        else:
            lines.append(f"{key}:")
            for field in draw(st.lists(_key, min_size=1, max_size=3, unique=True)):
                lines.append(f"  {field}: {draw(_scalar)}")
    for _ in range(draw(st.integers(0, 2))):
        filler = draw(st.sampled_from(["", "# a comment", "  # an indented comment"]))
        lines.insert(draw(st.integers(0, len(lines))), filler)
    return "\n".join(lines) + "\n"


@settings(max_examples=600, deadline=None)
@given(_documents())
def test_whatever_is_accepted_means_the_same_to_pyyaml(text: str) -> None:
    try:
        parsed = parse(text)
    except SubsetYamlError:
        return
    assert typed(parsed) == typed(yaml.safe_load(text))


def typed(value: object) -> object:
    """A value with the type of every part beside it, so that True and 1 differ."""
    if isinstance(value, dict):
        return ("dict", sorted(((typed(k), typed(v)) for k, v in value.items()), key=repr))
    if isinstance(value, list):
        return ("list", [typed(item) for item in value])
    return (type(value).__name__, value)


def test_r10_6_a_number_too_long_to_convert_is_a_parse_error() -> None:
    """Review 10, finding 6: Python refuses to convert an integer of more than 4,300
    digits; the parser raised ValueError, which the poll fallback did not expect."""
    with pytest.raises(SubsetYamlError, match="the number is too long"):
        parse("max_returns: " + "9" * 5000 + "\n")
