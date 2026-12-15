"""Reading a change from git and from the GitHub API (with canned API answers)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from conftest import commit, git, write
from factory.gates.model import Change
from factory.gates.sources import ApiSource, GitSource, SourceError

RUN = "20261201-0900-add-note"


def test_git_changes_runs_and_files(small: Callable[[], Path]) -> None:
    repo = small()
    write(repo, "factory/runs/20261101-0900-earlier/run.json", "{}\n")
    write(repo, "docs/old.md", "old\n")
    base = commit(repo, "earlier run")
    write(repo, f"factory/runs/{RUN}/spec.md", "spec\n")
    commit(repo, "spec")
    git(repo, "mv", "docs/old.md", "docs/new.md")
    write(repo, "README.md", "# Changed\n")
    write(repo, "odd name\twith tab.md", "x\n")
    head = commit(repo, "work")

    source = GitSource(repo, base, head)
    assert set(source.changes()) == {
        Change(f"factory/runs/{RUN}/spec.md", "added"),
        Change("docs/old.md", "removed"),
        Change("docs/new.md", "added"),
        Change("README.md", "modified"),
        Change("odd name\twith tab.md", "added"),
    }
    assert source.base_runs("factory/runs/") == {"20261101-0900-earlier"}
    assert source.head_text(f"factory/runs/{RUN}/spec.md") == "spec\n"
    assert source.head_text("missing.md") is None
    assert source.base_text("docs/old.md") == "old\n"
    history = source.history()
    assert history.problem is None
    assert [len(item.changes) for item in history.commits] == [1, 4]


def test_git_history_refuses_a_merge_commit(small: Callable[[], Path]) -> None:
    repo = small()
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "--quiet", "-c", "side")
    write(repo, "side.md", "side\n")
    commit(repo, "side")
    git(repo, "switch", "--quiet", "main")
    write(repo, "main.md", "main\n")
    commit(repo, "main")
    git(repo, "merge", "--quiet", "--no-ff", "-m", "merge", "side")
    history = GitSource(repo, base, "HEAD").history()
    assert history.problem is not None
    assert "merge commit" in history.problem


def test_git_history_of_a_merge_ref_follows_the_pull_request_side(
    small: Callable[[], Path],
) -> None:
    repo = small()
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "--quiet", "-c", "work")
    write(repo, "a.md", "a\n")
    first = commit(repo, "a")
    write(repo, "b.md", "b\n")
    tip = commit(repo, "b")
    git(repo, "switch", "--quiet", "main")
    git(repo, "merge", "--quiet", "--no-ff", "-m", "test merge", "work")
    source = GitSource(repo, base, "HEAD", history_head=tip)
    assert [item.sha for item in source.history().commits] == [first, tip]
    assert {change.path for change in source.changes()} == {"a.md", "b.md"}


def test_an_unknown_revision_is_an_error(small: Callable[[], Path]) -> None:
    with pytest.raises(SourceError):
        GitSource(small(), "no-such-revision", "HEAD")


class Canned:
    """A transport that answers from a table, and records what was asked."""

    def __init__(self, answers: dict[str, object]) -> None:
        self.answers = answers
        self.asked: list[str] = []

    def _answer(self, path: str, query: Mapping[str, str | int] | None) -> object:
        page = (query or {}).get("page", 1)
        key = f"{path}#{page}" if f"{path}#{page}" in self.answers else path
        self.asked.append(key)
        return self.answers.get(key)

    def json(self, path: str, query: Mapping[str, str | int] | None = None) -> object:
        return self._answer(path, query)

    def text(self, path: str, query: Mapping[str, str | int] | None = None) -> str | None:
        answer = self._answer(path, query)
        return answer if isinstance(answer, str) else None


def api(answers: dict[str, object]) -> ApiSource:
    return ApiSource(Canned(answers), "owner/name", 7, "b" * 40, "a" * 40)


def test_api_changes_cover_every_status() -> None:
    source = api(
        {
            "repos/owner/name/pulls/7/files": [
                {"filename": "a.md", "status": "added"},
                {"filename": "b.md", "status": "removed"},
                {"filename": "c.md", "status": "modified"},
                {"filename": "new.md", "status": "renamed", "previous_filename": "old.md"},
                {"filename": "copy.md", "status": "copied", "previous_filename": "a.md"},
                {"filename": "d.md", "status": "changed"},
            ]
        }
    )
    assert source.changes() == (
        Change("a.md", "added"),
        Change("b.md", "removed"),
        Change("c.md", "modified"),
        Change("old.md", "removed"),
        Change("new.md", "added"),
        Change("copy.md", "added"),
        Change("d.md", "modified"),
    )


def test_api_changes_are_read_page_by_page() -> None:
    full = [{"filename": f"f{index}.md", "status": "added"} for index in range(100)]
    source = api(
        {
            "repos/owner/name/pulls/7/files#1": full,
            "repos/owner/name/pulls/7/files#2": [{"filename": "last.md", "status": "added"}],
        }
    )
    assert len(source.changes()) == 101


def test_api_refuses_what_it_cannot_list_completely() -> None:
    full = [{"filename": f"f{index}.md", "status": "added"} for index in range(100)]
    source = api({"repos/owner/name/pulls/7/files": full})
    with pytest.raises(SourceError, match="too many"):
        source.changes()


def test_api_base_runs_history_and_files() -> None:
    first, second = "1" * 40, "2" * 40
    source = api(
        {
            "repos/owner/name/contents/factory/runs": [
                {"name": "20261101-0900-earlier", "type": "dir"},
                {"name": ".gitkeep", "type": "file"},
            ],
            "repos/owner/name/pulls/7/commits": [
                {"sha": first, "parents": [{"sha": "b" * 40}]},
                {"sha": second, "parents": [{"sha": first}]},
            ],
            f"repos/owner/name/commits/{first}": {
                "files": [{"filename": "s.md", "status": "added"}]
            },
            f"repos/owner/name/commits/{second}": {
                "files": [{"filename": "w.md", "status": "modified"}]
            },
            "repos/owner/name/contents/factory/runs/x y/spec.md": "the spec",
        }
    )
    assert source.base_runs("factory/runs/") == {"20261101-0900-earlier"}
    history = source.history()
    assert history.problem is None
    assert [item.changes for item in history.commits] == [
        (Change("s.md", "added"),),
        (Change("w.md", "modified"),),
    ]
    assert source.head_text("factory/runs/x y/spec.md") == "the spec"
    assert source.head_text("missing") is None
    assert api({}).base_runs("factory/runs/") == frozenset()


def test_api_history_reports_merges_and_long_pull_requests() -> None:
    merge = api(
        {
            "repos/owner/name/pulls/7/commits": [
                {"sha": "1" * 40, "parents": [{"sha": "x"}, {"sha": "y"}]}
            ]
        }
    )
    assert "merge commit" in str(merge.history().problem)
    many = [{"sha": f"{index:040x}", "parents": [{"sha": "p"}]} for index in range(100)]
    long = api(
        {f"repos/owner/name/pulls/7/commits#{page}": many for page in (1, 2, 3)}
        | {f"repos/owner/name/commits/{index:040x}": {"files": []} for index in range(100)}
    )
    assert "250 commits or more" in str(long.history().problem)


def test_unexpected_api_answers_are_errors() -> None:
    with pytest.raises(SourceError):
        api({"repos/owner/name/pulls/7/files": {"message": "Not Found"}}).changes()
    with pytest.raises(SourceError):
        api({"repos/owner/name/pulls/7/files": [{"status": "added"}]}).changes()
    with pytest.raises(SourceError):
        api({}).pull_request()
