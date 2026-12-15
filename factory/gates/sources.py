"""Where the gates read a change from: a local git repository or the GitHub API.

Both sources answer the same four questions: which files changed, which run folders
exist on the base, what the commits of the change touched, and what a file holds at the
head. The API source never needs a checkout of the pull request, so it can run in a job
that only has the base branch on disk.
"""

from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from factory.gates.model import Change, Commit, History, Op

MAX_API_FILES = 3000
MAX_API_COMMITS = 250
_PAGE = 100


class SourceError(RuntimeError):
    """The change could not be read. A gate that cannot read its input fails."""


class TooManyError(SourceError):
    """The API lists no more than a fixed number of entries, and that number was reached."""


class Source(Protocol):
    def changes(self) -> tuple[Change, ...]: ...

    def base_runs(self, records: str) -> frozenset[str]: ...

    def history(self) -> History: ...

    def head_text(self, path: str) -> str | None: ...


# --------------------------------------------------------------------------- git


def _git(repo: Path, *args: str) -> bytes:
    try:
        done = subprocess.run(  # noqa: S603
            ["git", "-C", str(repo), *args],  # noqa: S607
            check=True,
            capture_output=True,
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        raise SourceError(f"git {args[0]} failed") from error
    return done.stdout


def _name_status(raw: bytes) -> tuple[Change, ...]:
    """Parse `--name-status -z --no-renames` output: status, NUL, path, NUL, ..."""
    fields = raw.decode("utf-8", errors="surrogateescape").split("\0")
    ops: dict[str, Op] = {"A": "added", "D": "removed"}
    changes = [
        Change(path, ops.get(status[:1], "modified"))
        for status, path in zip(fields[0::2], fields[1::2], strict=False)
        if status
    ]
    return tuple(changes)


class GitSource:
    """A change between two commits of a local repository."""

    def __init__(
        self, repo: Path, base: str, head: str, *, history_head: str | None = None
    ) -> None:
        """`history_head` is the last commit of the change when `head` is a merge commit
        that GitHub built to test it."""
        self.repo = repo
        self.base = self._commit(base)
        self.head = self._commit(head)
        self.history_tip = self.head if history_head is None else self._commit(history_head)

    def _commit(self, revision: str) -> str:
        return _git(self.repo, "rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip()

    def changes(self) -> tuple[Change, ...]:
        raw = _git(self.repo, "diff", "--name-status", "--no-renames", "-z", self.base, self.head)
        return _name_status(raw)

    def base_runs(self, records: str) -> frozenset[str]:
        raw = _git(self.repo, "ls-tree", "-d", "-z", "--name-only", self.base, records)
        names = raw.decode("utf-8", errors="surrogateescape").split("\0")
        return frozenset(name[len(records) :] for name in names if name.startswith(records))

    def history(self) -> History:
        span = f"{self.base}..{self.history_tip}"
        if _git(self.repo, "rev-list", "--merges", "--max-count=1", span).strip():
            return History((), "it contains a merge commit; rebase the branch instead")
        shas = _git(self.repo, "rev-list", "--reverse", "--topo-order", span).decode().split()
        commits = []
        for sha in shas:
            raw = _git(
                self.repo, "diff-tree", "--root", "-r", "--no-commit-id",
                "--name-status", "--no-renames", "-z", sha,
            )  # fmt: skip
            commits.append(Commit(sha, _name_status(raw)))
        return History(tuple(commits))

    def _text(self, commit: str, path: str) -> str | None:
        listed = _git(self.repo, "ls-tree", "-z", "--name-only", commit, "--", path)
        if not listed.strip(b"\0"):
            return None
        return _git(self.repo, "show", f"{commit}:{path}").decode("utf-8", errors="replace")

    def head_text(self, path: str) -> str | None:
        return self._text(self.head, path)

    def base_text(self, path: str) -> str | None:
        return self._text(self.base, path)


# --------------------------------------------------------------------------- GitHub API


class Transport(Protocol):
    def json(self, path: str, query: Mapping[str, str | int] | None = None) -> object: ...

    def text(self, path: str, query: Mapping[str, str | int] | None = None) -> str | None: ...


def _url(path: str, query: Mapping[str, str | int] | None) -> str:
    quoted = urllib.parse.quote(path, safe="/")
    return quoted if not query else f"{quoted}?{urllib.parse.urlencode(query)}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so the token is never sent to an address the API points to."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


class UrllibTransport:
    """Read-only calls to the GitHub REST API with a token (the workflow's GITHUB_TOKEN)."""

    def __init__(self, api_url: str, token: str) -> None:
        if not api_url.startswith("https://"):
            raise SourceError("the API address must use https")
        self.api_url = api_url.rstrip("/")
        self.token = token
        self.opener = urllib.request.build_opener(_NoRedirect)

    def _get(self, path: str, query: Mapping[str, str | int] | None, accept: str) -> bytes | None:
        request = urllib.request.Request(  # noqa: S310 (https only, checked above)
            f"{self.api_url}/{_url(path, query)}",
            headers={
                "Accept": accept,
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "factory-gates",
            },
        )
        try:
            with self.opener.open(request, timeout=30) as response:
                body: bytes = response.read()
                return body
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise SourceError(f"the API answered {error.code} for a read") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise SourceError("the API could not be reached") from error

    def json(self, path: str, query: Mapping[str, str | int] | None = None) -> object:
        body = self._get(path, query, "application/vnd.github+json")
        return None if body is None else json.loads(body)

    def text(self, path: str, query: Mapping[str, str | int] | None = None) -> str | None:
        body = self._get(path, query, "application/vnd.github.raw+json")
        return None if body is None else body.decode("utf-8", errors="replace")


class GhCliTransport:
    """The same reads through the `gh` command, for trying the API source by hand."""

    def _get(self, path: str, query: Mapping[str, str | int] | None, accept: str) -> bytes | None:
        try:
            done = subprocess.run(  # noqa: S603
                ["gh", "api", "-H", f"Accept: {accept}", _url(path, query)],  # noqa: S607
                capture_output=True,
                timeout=60,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError) as error:
            raise SourceError("gh could not be run") from error
        if done.returncode == 0:
            return done.stdout
        if b"HTTP 404" in done.stderr:
            return None
        raise SourceError("gh api failed for a read")

    def json(self, path: str, query: Mapping[str, str | int] | None = None) -> object:
        body = self._get(path, query, "application/vnd.github+json")
        return None if body is None else json.loads(body)

    def text(self, path: str, query: Mapping[str, str | int] | None = None) -> str | None:
        body = self._get(path, query, "application/vnd.github.raw+json")
        return None if body is None else body.decode("utf-8", errors="replace")


def _file_changes(files: object) -> list[Change]:
    """Turn the API's file entries into changes (a rename is a removal and an addition)."""
    if not isinstance(files, list):
        raise SourceError("the API returned an unexpected file list")
    changes: list[Change] = []
    for entry in files:
        if not isinstance(entry, dict) or not isinstance(entry.get("filename"), str):
            raise SourceError("the API returned an unexpected file entry")
        status, name, previous = (
            entry.get("status"),
            entry["filename"],
            entry.get("previous_filename"),
        )
        if status == "renamed" and isinstance(previous, str):
            changes += [Change(previous, "removed"), Change(name, "added")]
        elif status in ("added", "copied"):
            changes.append(Change(name, "added"))
        elif status == "removed":
            changes.append(Change(name, "removed"))
        else:
            changes.append(Change(name, "modified"))
    return changes


class ApiSource:
    """A pull request read through the GitHub REST API."""

    def __init__(
        self, transport: Transport, repository: str, number: int, base_sha: str, head_sha: str
    ) -> None:
        self.transport = transport
        self.repository = repository
        self.number = number
        self.base_sha = base_sha
        self.head_sha = head_sha

    def _pages(self, path: str, limit: int) -> list[object]:
        items: list[object] = []
        page = 1
        while True:
            batch = self.transport.json(path, {"per_page": _PAGE, "page": page})
            if not isinstance(batch, list):
                raise SourceError("the API returned an unexpected page")
            items += batch
            if len(items) >= limit:
                raise TooManyError(f"{limit} entries or more: too many to check")
            if len(batch) < _PAGE:
                return items
            page += 1

    def pull_request(self) -> dict[str, object]:
        data = self.transport.json(f"repos/{self.repository}/pulls/{self.number}")
        if not isinstance(data, dict):
            raise SourceError("the pull request could not be read")
        return data

    def changes(self) -> tuple[Change, ...]:
        files = self._pages(f"repos/{self.repository}/pulls/{self.number}/files", MAX_API_FILES)
        return tuple(_file_changes(files))

    def base_runs(self, records: str) -> frozenset[str]:
        listing = self.transport.json(
            f"repos/{self.repository}/contents/{records.rstrip('/')}", {"ref": self.base_sha}
        )
        if listing is None:
            return frozenset()
        if not isinstance(listing, list) or len(listing) >= 1000:
            raise SourceError("the records folder could not be listed")
        return frozenset(
            entry["name"]
            for entry in listing
            if isinstance(entry, dict)
            and entry.get("type") == "dir"
            and isinstance(entry.get("name"), str)
        )

    def history(self) -> History:
        try:
            listed = self._pages(
                f"repos/{self.repository}/pulls/{self.number}/commits", MAX_API_COMMITS
            )
        except TooManyError:
            return History((), f"it has {MAX_API_COMMITS} commits or more")
        commits: list[Commit] = []
        for entry in listed:
            if not isinstance(entry, dict) or not isinstance(entry.get("sha"), str):
                raise SourceError("the API returned an unexpected commit entry")
            sha = entry["sha"]
            parents = entry.get("parents")
            if not isinstance(parents, list) or len(parents) != 1:
                return History((), "it contains a merge commit; rebase the branch instead")
            commits.append(Commit(sha, tuple(self._commit_files(sha))))
        return History(tuple(commits))

    def _commit_files(self, sha: str) -> list[Change]:
        changes: list[Change] = []
        page = 1
        while True:
            data = self.transport.json(
                f"repos/{self.repository}/commits/{sha}", {"per_page": _PAGE, "page": page}
            )
            if not isinstance(data, dict):
                raise SourceError("a commit could not be read")
            batch = data.get("files") or []
            changes += _file_changes(batch)
            if len(changes) >= MAX_API_FILES:
                raise SourceError("a commit changes too many files to check")
            if not isinstance(batch, list) or len(batch) < _PAGE:
                return changes
            page += 1

    def head_text(self, path: str) -> str | None:
        return self.transport.text(
            f"repos/{self.repository}/contents/{path}", {"ref": self.head_sha}
        )
