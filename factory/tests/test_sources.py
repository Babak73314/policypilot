"""Reading a change from git and from the GitHub API (with canned API answers)."""

from __future__ import annotations

import io
import subprocess
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from conftest import commit, git, write
from factory.gates.model import Change
from factory.gates.sources import ApiSource, GitSource, SourceError, UrllibTransport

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


def test_git_reports_symlinks_and_submodules_whatever_the_configuration_says(
    small: Callable[[], Path],
) -> None:
    """A .gitmodules file can tell `git diff` to ignore a submodule. The gates must not."""
    repo = small()
    base = git(repo, "rev-parse", "HEAD")
    (repo / "docs").mkdir()
    (repo / "docs/alias.md").symlink_to("../README.md")
    write(
        repo,
        ".gitmodules",
        '[submodule "vendor/lib"]\n\tpath = vendor/lib\n\turl = ./x\n\tignore = all\n',
    )
    (repo / "vendor/lib").mkdir(parents=True)  # an unpopulated submodule is an empty folder
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{base},vendor/lib")
    first = commit(repo, "add a link and a submodule")
    kinds = {change.path: change.kind for change in GitSource(repo, base, first).changes()}
    assert kinds == {".gitmodules": "file", "docs/alias.md": "symlink", "vendor/lib": "submodule"}

    write(repo, "other.md", "x\n")
    other = commit(repo, "another commit")
    git(repo, "update-index", "--cacheinfo", f"160000,{other},vendor/lib")
    git(repo, "commit", "--quiet", "-m", "move the submodule")
    moved = GitSource(repo, other, "HEAD")
    assert moved.changes() == (Change("vendor/lib", "modified", "submodule"),)
    assert moved.history().commits[0].changes == (Change("vendor/lib", "modified", "submodule"),)


def test_git_reports_a_file_that_becomes_a_symlink(small: Callable[[], Path]) -> None:
    repo = small()
    base = git(repo, "rev-parse", "HEAD")
    (repo / "README.md").unlink()
    (repo / "README.md").symlink_to("factory/policy.yaml")
    commit(repo, "swap a file for a link")
    assert GitSource(repo, base, "HEAD").changes() == (Change("README.md", "modified", "symlink"),)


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


HEAD, BASE = "a" * 40, "b" * 40
PULL = "repos/owner/name/pulls/7"
TREE = f"repos/owner/name/git/trees/{HEAD}"
BASE_TREE = f"repos/owner/name/git/trees/{BASE}"
COMPARE = f"repos/owner/name/compare/{BASE}...{HEAD}"


def tree_of(files: object, side: str) -> dict[str, object]:
    """A tree that holds every path the file list says is on that side, as plain files."""
    paths: set[str] = set()
    for entry in files if isinstance(files, list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("filename"), str):
            continue
        status = entry.get("status")
        if side == "head" and status != "removed":
            paths.add(entry["filename"])
        if side == "base" and status not in ("added", "copied", "renamed"):
            paths.add(entry["filename"])
        if side == "base" and isinstance(entry.get("previous_filename"), str):
            paths.add(entry["previous_filename"])
    entries = [{"path": path, "mode": "100644", "type": "blob"} for path in sorted(paths)]
    return {"tree": entries, "truncated": False}


def api(answers: dict[str, object], **expected: int) -> ApiSource:
    files = answers.get(f"{PULL}/files")
    defaults = {
        TREE: tree_of(files, "head"),
        BASE_TREE: tree_of(files, "base"),
        COMPARE: {"merge_base_commit": {"sha": BASE}},
    }
    return ApiSource(Canned(defaults | answers), "owner/name", 7, BASE, HEAD, **expected)


def test_api_changes_cover_every_status() -> None:
    source = api(
        {
            f"{PULL}/files": [
                {"filename": "a.md", "status": "added"},
                {"filename": "b.md", "status": "removed"},
                {"filename": "c.md", "status": "modified"},
                {"filename": "new.md", "status": "renamed", "previous_filename": "old.md"},
                {"filename": "copy.md", "status": "copied", "previous_filename": "a.md"},
                {"filename": "d.md", "status": "changed"},
            ]
        },
        files=6,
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
    last = [{"filename": "last.md", "status": "added"}]
    source = api(
        {f"{PULL}/files#1": full, f"{PULL}/files#2": last, TREE: tree_of(full + last, "head")},
        files=101,
    )
    assert len(source.changes()) == 101


def test_api_refuses_what_it_cannot_list_completely() -> None:
    full = [{"filename": f"f{index}.md", "status": "added"} for index in range(100)]
    with pytest.raises(SourceError, match="too many"):
        api({f"{PULL}/files": full}).changes()


def test_api_refuses_a_file_list_shorter_than_the_pull_request_reports() -> None:
    """A push during paging, or a truncated answer, shows up as a wrong count."""
    files = [{"filename": "a.md", "status": "added"}]
    with pytest.raises(SourceError, match="listed 1 files, but the pull request reports 2"):
        api({f"{PULL}/files": files}, files=2).changes()


@pytest.mark.parametrize(
    "entry",
    [
        {"filename": "new.md", "status": "renamed"},
        {"filename": "new.md", "status": "renamed", "previous_filename": ""},
        {"filename": "x.md", "status": "something-new"},
        {"filename": "x.md"},
        {"status": "added"},
        "x.md",
    ],
)
def test_api_refuses_a_file_entry_it_cannot_read_with_certainty(entry: object) -> None:
    with pytest.raises(SourceError):
        api({f"{PULL}/files": [entry]}).changes()


def test_api_refuses_a_path_listed_twice_or_missing_from_its_tree() -> None:
    """The review's case: the same path twice, of the length the pull request reports."""
    twice = [{"filename": "a.md", "status": "modified"}] * 2
    with pytest.raises(SourceError, match="same path twice"):
        api({f"{PULL}/files": twice}, files=2).changes()
    for status, side in (("added", TREE), ("modified", TREE), ("removed", BASE_TREE)):
        files = [{"filename": "a.md", "status": status}]
        empty = {"tree": [], "truncated": False}
        with pytest.raises(SourceError, match="trees do not hold"):
            api({f"{PULL}/files": files, side: empty}).changes()


def test_api_takes_a_paths_kind_from_both_sides() -> None:
    """A symbolic link that becomes a file, or is removed, is still a link changing."""
    link = {"truncated": False, "tree": [{"path": "docs/a.md", "mode": "120000", "type": "blob"}]}
    for status in ("modified", "removed"):
        files = [{"filename": "docs/a.md", "status": status}]
        assert api({f"{PULL}/files": files, BASE_TREE: link}).changes() == (
            Change("docs/a.md", status, "symlink"),  # type: ignore[arg-type]
        )


def test_api_marks_symlinks_and_submodules_from_the_head_tree() -> None:
    tree = {
        "truncated": False,
        "tree": [
            {"path": "docs/alias.md", "mode": "120000", "type": "blob"},
            {"path": "vendor/lib", "mode": "160000", "type": "commit"},
            {"path": "README.md", "mode": "100644", "type": "blob"},
        ],
    }
    files = [
        {"filename": "docs/alias.md", "status": "added"},
        {"filename": "vendor/lib", "status": "modified"},
        {"filename": "README.md", "status": "modified"},
    ]
    assert api({f"{PULL}/files": files, TREE: tree}).changes() == (
        Change("docs/alias.md", "added", "symlink"),
        Change("vendor/lib", "modified", "submodule"),
        Change("README.md", "modified"),
    )


@pytest.mark.parametrize("tree", [None, {"tree": [], "truncated": True}, {"truncated": False}, []])
def test_api_refuses_a_tree_it_cannot_read_completely(tree: object) -> None:
    files = [{"filename": "a.md", "status": "added"}]
    with pytest.raises(SourceError, match="tree of the head commit"):
        api({f"{PULL}/files": files, TREE: tree}).changes()


def test_api_base_runs_history_and_files() -> None:
    first = "1" * 40
    source = api(
        {
            "repos/owner/name/contents/factory/runs": [
                {"name": "20261101-0900-earlier", "type": "dir"},
                {"name": ".gitkeep", "type": "file"},
            ],
            f"{PULL}/commits": [
                {"sha": first, "parents": [{"sha": BASE}]},
                {"sha": HEAD, "parents": [{"sha": first}]},
            ],
            f"repos/owner/name/commits/{first}": {
                "files": [{"filename": "s.md", "status": "added"}]
            },
            f"repos/owner/name/commits/{HEAD}": {
                "files": [{"filename": "w.md", "status": "modified"}]
            },
            "repos/owner/name/contents/factory/runs/x y/spec.md": "the spec",
        },
        commits=2,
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
    merge = api({f"{PULL}/commits": [{"sha": HEAD, "parents": [{"sha": "x"}, {"sha": "y"}]}]})
    assert "merge commit" in str(merge.history().problem)
    many = [
        {"sha": f"{index:040x}", "parents": [{"sha": f"{index - 1:040x}"}]} for index in range(100)
    ]
    long = api(
        {f"{PULL}/commits#{page}": many for page in (1, 2, 3)}
        | {f"repos/owner/name/commits/{index:040x}": {"files": []} for index in range(100)}
    )
    assert "250 commits or more" in str(long.history().problem)


def test_api_history_must_start_at_the_merge_base() -> None:
    first = "1" * 40
    commits = [
        {"sha": first, "parents": [{"sha": "9" * 40}]},
        {"sha": HEAD, "parents": [{"sha": first}]},
    ]
    files = {f"repos/owner/name/commits/{sha}": {"files": []} for sha in (first, HEAD)}
    with pytest.raises(SourceError, match="from the merge base"):
        api(files | {f"{PULL}/commits": commits}).history()
    with pytest.raises(SourceError, match="merge base of the pull request"):
        api(files | {f"{PULL}/commits": commits, COMPARE: {}}).history()


def test_api_history_must_be_one_line_that_ends_at_the_head_and_matches_the_count() -> None:
    first, stray = "1" * 40, "2" * 40
    files = {f"repos/owner/name/commits/{sha}": {"files": []} for sha in (first, stray, HEAD)}
    broken = [
        {"sha": first, "parents": [{"sha": BASE}]},
        {"sha": HEAD, "parents": [{"sha": stray}]},
    ]
    with pytest.raises(SourceError, match="not one unbroken line"):
        api(files | {f"{PULL}/commits": broken}).history()
    elsewhere = [{"sha": first, "parents": [{"sha": BASE}]}]
    with pytest.raises(SourceError, match="do not end at the head"):
        api(files | {f"{PULL}/commits": elsewhere}).history()
    with pytest.raises(SourceError, match="listed 1 commits, but the pull request reports 3"):
        api(files | {f"{PULL}/commits": elsewhere}, commits=3).history()


def test_api_refuses_a_commit_without_its_file_list() -> None:
    commits = [{"sha": HEAD, "parents": [{"sha": BASE}]}]
    for answer in ({}, {"files": None}, None):
        with pytest.raises(SourceError, match="could not be read with its files"):
            api({f"{PULL}/commits": commits, f"repos/owner/name/commits/{HEAD}": answer}).history()


def test_api_notices_a_pull_request_that_moved() -> None:
    same = {PULL: {"head": {"sha": HEAD}, "base": {"sha": BASE}}}
    assert api(same).moved() is False
    assert api({PULL: {"head": {"sha": "c" * 40}, "base": {"sha": BASE}}}).moved() is True
    assert api({PULL: {"head": {"sha": HEAD}, "base": {"sha": "c" * 40}}}).moved() is True
    assert api({PULL: {}}).moved() is True


def test_unexpected_api_answers_are_errors() -> None:
    with pytest.raises(SourceError):
        api({f"{PULL}/files": {"message": "Not Found"}}).changes()
    with pytest.raises(SourceError):
        api({}).pull_request()


class Opener:
    """Stands in for the network: records the request and answers with a status."""

    def __init__(self, status: int | None) -> None:
        self.status = status
        self.requests: list[urllib.request.Request] = []

    def open(self, request: urllib.request.Request, timeout: int) -> io.BytesIO:
        self.requests.append(request)
        if self.status is None:
            raise urllib.error.URLError("unreachable")
        if self.status >= 300:
            raise urllib.error.HTTPError(request.full_url, self.status, "", {}, io.BytesIO())  # type: ignore[arg-type]
        return io.BytesIO(b"[]")


def test_the_transport_deletes_one_address_and_reports_what_happened() -> None:
    transport = UrllibTransport("https://api.example.com/", "not-a-real-token")
    path = "repos/owner/name/issues/7/labels/human-approved"

    for status in (200, 204, 404):  # gone now, or already gone
        transport.opener = Opener(status)  # type: ignore[assignment]
        assert transport.delete(path) is True
        (request,) = transport.opener.requests  # type: ignore[attr-defined]
        assert request.get_method() == "DELETE"
        assert request.full_url == f"https://api.example.com/{path}"

    for status in (403, 500, None):  # refused, broken, unreachable
        transport.opener = Opener(status)  # type: ignore[assignment]
        with pytest.raises(SourceError):
            transport.delete(path)

    with pytest.raises(SourceError):
        UrllibTransport("http://api.example.com", "not-a-real-token")


def test_r09_13_git_history_refuses_a_shallow_clone(
    small: Callable[[], Path], tmp_path: Path
) -> None:
    """Review 09, finding 13: in clones of depth one and four, the history listed one and
    four commits where the full clone had seven, and no problem was reported."""
    repo = small()
    base = git(repo, "rev-parse", "HEAD")
    for number in range(6):
        write(repo, f"docs/{number}.md", f"{number}\n")
        commit(repo, f"work {number}")
    assert len(GitSource(repo, base, "HEAD").history().commits) == 6
    for depth in (1, 4):
        shallow = tmp_path / f"depth-{depth}"
        subprocess.run(
            ["git", "clone", "--quiet", f"--depth={depth}", f"file://{repo}", str(shallow)],
            check=True,
        )
        tip = git(shallow, "rev-parse", "HEAD")
        history = GitSource(shallow, f"{tip}~{depth - 1}", "HEAD").history()
        assert history.commits == ()
        assert history.problem is not None
        assert "shallow" in history.problem
