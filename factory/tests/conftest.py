"""Shared helpers for the factory's tests.

The tests never touch this repository's own git state. A test that needs commits builds
a small repository in a temporary folder from a copy of the files the gates read.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(REPO))

# What a pricing run and the rating unit tests need, and the factory itself.
_TREES = (
    "apps/api/src/policypilot/domain",
    "apps/api/src/policypilot/seed",
    "apps/api/tests/unit/rating",
    "data/seed",
    "factory",
    ".claude",
)
_FILES = (
    "apps/api/src/policypilot/__init__.py",
    "apps/api/tests/__init__.py",
    "apps/api/pyproject.toml",
)
_SKIPPED = shutil.ignore_patterns("__pycache__", ".work", "runs", ".pytest_cache", ".hypothesis")


# A test machine may have no git identity; the record tool commits like any other user.
IDENTITY = {
    "GIT_AUTHOR_NAME": "fixture",
    "GIT_AUTHOR_EMAIL": "fixture",
    "GIT_COMMITTER_NAME": "fixture",
    "GIT_COMMITTER_EMAIL": "fixture",
}


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=fixture", "-c", "user.email=fixture", *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def commit(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "--quiet", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def write(repo: Path, relative: str, text: str) -> None:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def apply_fixture(repo: Path, name: str, *, with_run: bool = True) -> str:
    """Apply a fixture diff the way a factory run would have committed it: the run folder
    first, on its own, then the rest. Returns the head commit."""
    diff = FIXTURES / f"{name}.diff"
    try:
        git(repo, "apply", "--check", str(diff))
    except subprocess.CalledProcessError as error:
        pytest.fail(
            f"fixture {name}.diff no longer applies to the tree; regenerate it "
            f"({error.stderr.strip()})"
        )
    if with_run:
        git(repo, "apply", "--include=factory/runs/*", str(diff))
        commit(repo, "run folder")
    git(repo, "apply", "--exclude=factory/runs/*", str(diff))
    return commit(repo, "the change")


SPEC = """---
run: "{run}"
title: "A test change"
price_change: {price_change}
allowed_paths:
{paths}
---

# Spec
"""


def spec_text(run: str, paths: list[str], *, price_change: bool = False) -> str:
    listed = "\n".join(f"  - {path}" for path in paths)
    return SPEC.format(run=run, price_change=str(price_change).lower(), paths=listed)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A git repository holding a copy of the engine, the seed, the rating tests and the
    factory, committed once on `main`."""
    root = tmp_path / "tree"
    for relative in _TREES:
        if (REPO / relative).is_dir():
            shutil.copytree(REPO / relative, root / relative, ignore=_SKIPPED)
    for relative in _FILES:
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / relative, root / relative)
    write(root, "factory/runs/.gitkeep", "")
    write(root, ".gitignore", "factory/.work/\n__pycache__/\n.hypothesis/\n.pytest_cache/\n")
    git(root, "init", "--quiet", "-b", "main")
    commit(root, "base")
    return root


@pytest.fixture
def small(tmp_path: Path) -> Callable[[], Path]:
    """A factory for tiny repositories with only a policy file, for the path-based gates."""

    def build() -> Path:
        root = tmp_path / f"small-{len(list(tmp_path.iterdir()))}"
        write(root, "factory/policy.yaml", (REPO / "factory/policy.yaml").read_text("utf-8"))
        write(root, "README.md", "# Test\n")
        git(root, "init", "--quiet", "-b", "main")
        commit(root, "base")
        return root

    return build
