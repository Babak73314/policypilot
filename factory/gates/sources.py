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

from factory.gates.model import Change, Commit, History, Kind, Op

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


_SPECIAL_MODES: dict[str, Kind] = {"120000": "symlink", "160000": "submodule"}
# Never let repository configuration (.gitmodules, diff.ignoreSubmodules) hide a change.
_DIFF = ("--raw", "--no-abbrev", "--no-renames", "--ignore-submodules=none", "-z")


def _raw_changes(raw: bytes) -> tuple[Change, ...]:
    """Parse `--raw -z` output: ':oldmode newmode oldsha newsha status', NUL, path, NUL, ..."""
    fields = raw.decode("utf-8", errors="surrogateescape").split("\0")
    changes: list[Change] = []
    for meta, path in zip(fields[0::2], fields[1::2], strict=False):
        if not meta:
            continue
        parts = meta.lstrip(":").split(" ")
        if len(parts) != 5 or not path:
            raise SourceError("git returned a change line the gates do not understand")
        old_mode, new_mode, _, _, status = parts
        op: Op = {"A": "added", "D": "removed"}.get(status[:1], "modified")  # type: ignore[assignment]
        kind: Kind = next(
            (_SPECIAL_MODES[mode] for mode in (new_mode, old_mode) if mode in _SPECIAL_MODES),
            "file",
        )
        changes.append(Change(path, op, kind))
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
        return _raw_changes(_git(self.repo, "diff", *_DIFF, self.base, self.head))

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
            raw = _git(self.repo, "diff-tree", "--root", "-r", "--no-commit-id", *_DIFF, sha)
            commits.append(Commit(sha, _raw_changes(raw)))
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
    """Calls to the GitHub REST API with a token (the workflow's GITHUB_TOKEN).

    Everything is a read except `delete`, which only the approval reset uses, to take
    a label off a pull request.
    """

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

    def delete(self, path: str) -> bool:
        """Delete a resource. True when it is gone afterwards (deleted now, or not there)."""
        request = urllib.request.Request(  # noqa: S310 (https only, checked above)
            f"{self.api_url}/{_url(path, None)}",
            method="DELETE",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "factory-gates",
            },
        )
        try:
            with self.opener.open(request, timeout=30):
                return True
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return True
            raise SourceError(f"the API answered {error.code} for a delete") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise SourceError("the API could not be reached") from error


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


_STATUSES: dict[str, Op] = {
    "added": "added",
    "copied": "added",
    "removed": "removed",
    "modified": "modified",
    "changed": "modified",
}


def _file_changes(files: object, modes: Mapping[str, Kind] | None = None) -> list[Change]:
    """Turn the API's file entries into changes (a rename is a removal and an addition).

    An entry the gates cannot read with certainty is an error, never a guess."""
    if not isinstance(files, list):
        raise SourceError("the API returned an unexpected file list")
    kinds = modes or {}
    changes: list[Change] = []
    for entry in files:
        if not isinstance(entry, dict) or not isinstance(entry.get("filename"), str):
            raise SourceError("the API returned an unexpected file entry")
        status, name, previous = (
            entry.get("status"),
            entry["filename"],
            entry.get("previous_filename"),
        )
        kind = kinds.get(name, "file")
        if status == "renamed":
            if not isinstance(previous, str) or not previous:
                raise SourceError("the API reported a rename without the old path")
            changes += [Change(previous, "removed"), Change(name, "added", kind)]
        elif isinstance(status, str) and status in _STATUSES:
            changes.append(Change(name, _STATUSES[status], kind))
        else:
            raise SourceError("the API reported a file status the gates do not know")
    return changes


class ApiSource:
    """A pull request read through the GitHub REST API.

    The files and commits endpoints are addressed by pull request number, not by commit,
    so what they return is checked against the pull request itself: the number of files
    and commits it reports, an unbroken line of commits that ends at the head under
    review, and (see `moved`) a head and base that are still the same afterwards."""

    def __init__(
        self,
        transport: Transport,
        repository: str,
        number: int,
        base_sha: str,
        head_sha: str,
        *,
        files: int | None = None,
        commits: int | None = None,
    ) -> None:
        self.transport = transport
        self.repository = repository
        self.number = number
        self.base_sha = base_sha
        self.head_sha = head_sha
        self.expected_files = files
        self.expected_commits = commits

    def pages(self, path: str, limit: int) -> list[object]:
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

    def moved(self) -> bool:
        """Whether the pull request's head or base changed since this source was made."""
        now = self.pull_request()
        head, base = now.get("head"), now.get("base")
        return (
            not isinstance(head, dict)
            or not isinstance(base, dict)
            or head.get("sha") != self.head_sha
            or base.get("sha") != self.base_sha
        )

    def _special_paths(self) -> dict[str, Kind]:
        """Paths of the head tree that are symbolic links or submodule links."""
        tree = self.transport.json(
            f"repos/{self.repository}/git/trees/{self.head_sha}", {"recursive": 1}
        )
        if not isinstance(tree, dict) or tree.get("truncated") is not False:
            raise SourceError("the tree of the head commit could not be read completely")
        entries = tree.get("tree")
        if not isinstance(entries, list):
            raise SourceError("the tree of the head commit has no entries")
        special: dict[str, Kind] = {}
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                raise SourceError("the tree of the head commit holds an unexpected entry")
            mode = entry.get("mode")
            if isinstance(mode, str) and mode in _SPECIAL_MODES:
                special[entry["path"]] = _SPECIAL_MODES[mode]
        return special

    def changes(self) -> tuple[Change, ...]:
        files = self.pages(f"repos/{self.repository}/pulls/{self.number}/files", MAX_API_FILES)
        if self.expected_files is not None and len(files) != self.expected_files:
            raise SourceError(
                f"the API listed {len(files)} files, but the pull request reports "
                f"{self.expected_files}"
            )
        return tuple(_file_changes(files, self._special_paths()))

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
            listed = self.pages(
                f"repos/{self.repository}/pulls/{self.number}/commits", MAX_API_COMMITS
            )
        except TooManyError:
            return History((), f"it has {MAX_API_COMMITS} commits or more")
        if self.expected_commits is not None and len(listed) != self.expected_commits:
            raise SourceError(
                f"the API listed {len(listed)} commits, but the pull request reports "
                f"{self.expected_commits}"
            )
        commits: list[Commit] = []
        previous: str | None = None
        for entry in listed:
            if not isinstance(entry, dict) or not isinstance(entry.get("sha"), str):
                raise SourceError("the API returned an unexpected commit entry")
            sha = entry["sha"]
            parents = entry.get("parents")
            if not isinstance(parents, list) or len(parents) != 1:
                return History((), "it contains a merge commit; rebase the branch instead")
            parent = parents[0].get("sha") if isinstance(parents[0], dict) else None
            if previous is not None and parent != previous:
                raise SourceError("the commits the API listed are not one unbroken line")
            commits.append(Commit(sha, tuple(self._commit_files(sha))))
            previous = sha
        if previous is not None and previous != self.head_sha:
            raise SourceError("the commits the API listed do not end at the head under review")
        return History(tuple(commits))

    def _commit_files(self, sha: str) -> list[Change]:
        changes: list[Change] = []
        page = 1
        while True:
            data = self.transport.json(
                f"repos/{self.repository}/commits/{sha}", {"per_page": _PAGE, "page": page}
            )
            if not isinstance(data, dict) or not isinstance(data.get("files"), list):
                raise SourceError("a commit could not be read with its files")
            batch = data["files"]
            changes += _file_changes(batch)
            if len(changes) >= MAX_API_FILES:
                raise SourceError("a commit changes too many files to check")
            if len(batch) < _PAGE:
                return changes
            page += 1

    def head_text(self, path: str) -> str | None:
        return self.transport.text(
            f"repos/{self.repository}/contents/{path}", {"ref": self.head_sha}
        )
