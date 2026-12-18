#!/usr/bin/env python3
"""Local guard for Claude Code tool calls (a PreToolUse hook; needs Python 3.12).

Claude Code runs this before a tool call and passes the call as JSON on standard input.
The guard prints a deny decision, or nothing to let the call through. Any error exits
with code 2, which also blocks the call: the guard fails closed.

Rules, in this order:

1. No tool reads a `.env` file, in any letter case: under any of its names, through a
   symbolic link to it, as a hard link to one, or as the file a `.env` link points
   at, wherever in the tree that `.env` lies (`.env.example` is fine).
2. While `factory/STOP` exists, no edit, command or subagent runs.
3. A factory agent is started only for the stage the record tool has begun, and only
   with the prompt the tool printed for it, word for word.
4. During a build, no edit to a high-risk path (`factory/policy.yaml`), judged by
   every name the path reaches its file under (as written, through each link on the
   way, and resolved) and by being the same file as a high-risk one; none to a file
   that has a second name (a hard link), and none to a file that cannot be
   identified. "During a build" means the caller is a factory agent, or a run is
   active. The spec-writer writes its run's spec, during the spec stage, only.
5. No command adds a label, pushes to the protected branch or merges a pull request.
   A factory agent pushes nothing, does not use `gh`, does not run the record tool and
   does not rewrite or move the run's history; only the builder runs commands at all.
   During a build no check or gate run writes its output to a high-risk path.

The rules for file tools judge every name a path reaches its file under, and the
file's identity, which takes a walk over the working tree (about 0.1 s on 30,000 files;
the high-risk comparison, made only for edits during a build, adds about 0.2 s). The rules for shell
commands read the command text and are a best effort, not a security boundary: a
command written to get around them can. What slips through is caught afterwards by the
deterministic gates, which do not run on this machine's say-so.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory import state
from factory.gates import patterns
from factory.gates.policy import HighRisk, Policy, load_policy

READ_TOOLS = {"Read", "Grep", "Glob"}
EDIT_TOOLS = {"Edit", "Write", "NotebookEdit", "MultiEdit"}
AGENT_TOOLS = {"Agent", "Task"}
FACTORY_AGENTS = set(state.ROLES)
_ENV_FILE = re.compile(r"\.env(?:$|[.*?\[])", re.IGNORECASE)
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*", re.DOTALL)
_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
_PYTHON = re.compile(r"python[0-9.]*")
_WRAPPERS = {
    "sudo", "env", "time", "nice", "nohup", "command", "builtin", "exec", "stdbuf", "timeout",
    "xargs",
}  # fmt: skip
_KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}", "fi", "done"}
_INTERPRETERS = {"bash", "sh", "zsh", "dash", "node", "perl", "ruby", "php", "deno", "bun"}
_READ_ONLY = {
    "cat", "head", "tail", "grep", "egrep", "fgrep", "ls", "wc", "diff",
    "cmp", "stat", "file", "sort", "uniq", "cut", "nl", "jq", "tree", "sha256sum", "md5sum",
    "test", "[", "echo", "printf", "basename", "dirname", "realpath", "readlink", "du", "cd",
    "pwd", "true", "which",
}  # fmt: skip
# Read-only programs that write a file when given one of these.
_WRITING_OPTIONS = {
    "sort": ("-o", "--output"),
    "tree": ("-o",),
    "rg": ("--pre",),
    "less": ("-o", "-O", "--log-file", "--LOG-FILE"),
}
_GIT_HARMLESS = {
    "diff", "log", "show", "status", "blame", "ls-files", "ls-tree", "grep", "cat-file",
    "rev-parse", "rev-list", "merge-base", "shortlog", "describe", "diff-tree", "add", "commit",
}  # fmt: skip
_GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
_GH_VALUE_OPTIONS = {"-R", "--repo", "--hostname"}
# Options with which a program that otherwise only reads or checks writes a file.
_OUTPUT_OPTIONS = {
    "pytest": (
        "--junitxml", "--junit-xml", "--report-log", "--resultlog", "--basetemp", "-o",
        "--override-ini", "--log-file", "--debug", "--cov-report",
    ),
    "mypy": (
        "--junit-xml", "--cache-dir", "--html-report", "--txt-report", "--xml-report",
        "--linecount-report", "--linecoverage-report", "--lineprecision-report",
        "--cobertura-xml-report", "--any-exprs-report",
    ),
    "ruff": ("--output-file", "-o", "--cache-dir"),
    "factory.gates": ("--json",),
}  # fmt: skip
# Programs that take a long option shortened to any unambiguous start (`--junit-x`).
_SHORTENED_OPTIONS = {"mypy"}
# Output options whose value is optional, and the file written without one.
_DEFAULT_OUTPUT = {"--debug": "pytestdebug.log"}
# The record tool, however it is started.
_RECORD_TOOL_MODULES = ("factory.bin.run_record", "factory.records", "factory.bin")
# Git commands that rewrite or move the history a factory agent is building on.
_GIT_REWRITES = {
    "rebase",
    "reset",
    "update-ref",
    "filter-branch",
    "filter-repo",
    "replace",
    "switch",
}
# Git commands that change refs, configuration, index flags or other metadata of the
# repository, rather than files and commits; refused to a factory agent outright.
_GIT_METADATA = {
    "update-index", "symbolic-ref", "sparse-checkout", "worktree", "submodule", "notes",
    "fetch", "pull", "merge", "gc", "prune", "repack", "pack-refs", "maintenance",
    "init", "clone", "replace", "fast-import",
}  # fmt: skip
# What a subcommand does without changing anything, when only these are given.
_GIT_READ_FORMS = {
    "stash": ("list", "show"),
    "reflog": ("show", "list", "exists"),
    "remote": ("show", "get-url"),
}
# Options of `git branch` and `git tag` that list rather than create.
_GIT_LISTING = (
    "-l", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose",
    "--show-current", "--contains", "--no-contains", "--merged", "--no-merged",
    "--points-at", "--format", "--sort", "--color", "--no-color", "--column",
    "--no-column", "-n",
)  # fmt: skip
# Of those, the options that put the command in its listing mode, in which every other
# word is a pattern or a commit, never a new name; the others only change how a listing
# looks, and a name after them still creates a branch or a tag (review 14, finding 2).
_GIT_LIST_MODE = ("-l", "--list", "--contains", "--no-contains", "--merged", "--no-merged",
                  "--points-at")  # fmt: skip
# Listing options whose value may follow as the next word.
_GIT_LISTING_VALUES = ("--sort", "--format")
# Options that make `git config` read. Those that only change how a value is shown
# (`-z`, `--show-scope` and the like) do not (review 14, finding 2: `git config -z
# example.key value` set a value).
_GIT_CONFIG_READS = ("--get", "--get-all", "--get-regexp", "--get-urlmatch", "--list", "-l")
_GIT_CONFIG_WRITES = (
    "--add", "--unset", "--unset-all", "--replace-all", "--rename-section",
    "--remove-section", "-e", "--edit",
)  # fmt: skip
# The options of a checkout that only restores paths.
_CHECKOUT_PATH_OPTIONS = {
    "-q", "--quiet", "-f", "--force", "-p", "--patch", "--ours", "--theirs", "-m", "--merge",
    "--overlay", "--no-overlay", "--progress", "--no-progress",
}  # fmt: skip
_MERGE = "merging is a person's decision; the factory only records its recommendation."
_PUSH_VALUE_OPTIONS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
_GH_WRITE_FLAGS = {"-f", "-F", "--field", "--raw-field", "--input"}
_LABEL_FLAGS = ("--add-label", "--label", "-l")


# --------------------------------------------------------------------------- paths


def is_env_file(path: str) -> bool:
    name = os.path.basename(path.strip("`'\"").rstrip("/"))
    return bool(_ENV_FILE.match(name)) and name.casefold() != ".env.example"


class UnclearIdentityError(Exception):
    """A file exists but cannot be identified: the guard then refuses, as it does for a
    protected file."""


def _identity(path: str) -> tuple[int, int] | None:
    """The identity (device, inode) of the file `path` names, links followed, or None
    when there is no such file. Any other failure to tell raises UnclearIdentityError."""
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        raise UnclearIdentityError(path) from error
    return (info.st_dev, info.st_ino)


def _root_relative(absolute: str) -> str | None:
    for root in {os.path.normpath(state.ROOT), os.path.realpath(state.ROOT)}:
        if absolute == root:
            return "."
        if absolute.startswith(root + os.sep):
            return Path(absolute[len(root) + 1 :]).as_posix()
    return None


def spellings(raw: str, cwd: Path) -> set[str]:
    """Every repository-relative name under which a path reaches its file.

    The name as given, read without following any link; then, for each leading part in
    turn, that part resolved and the rest kept as written; then the whole path
    resolved; last, every name a link of the tree gives it (a link to the file, or to a
    folder it lies in). A protected directory therefore counts whether it is named
    directly, reached through a link to it, is itself a link to somewhere else, or is
    a link that somewhere else is reached under. The path is taken literally, as the
    file tools take it: quote characters are part of a name.
    """
    given = os.path.join(cwd, os.path.expanduser(raw))
    # The file the system opens: links resolved in order, `..` after a link going to
    # the parent of where the link leads (not of where it stands).
    real = os.path.realpath(given)
    joined = os.path.normpath(given)
    names = {joined, real}
    for parts in (Path(joined).parts, Path(given).parts):
        for index in range(1, len(parts) + 1):
            head = os.path.realpath(os.path.join(*parts[:index]))
            names.add(os.path.normpath(os.path.join(head, *parts[index:])))
    found = {relative for name in names if (relative := _root_relative(name)) is not None}
    return found | link_aliases(real)


class _Walk:
    """The working tree's files and links, read once per guard call."""

    entries: list[tuple[str, str]] | None = None


def _tree_entries() -> list[tuple[str, str]]:
    """(absolute path, repository-relative path) of every file and link in the working
    tree, dependency and ignored folders included: a protected file there counts too.

    A folder that cannot be read makes the walk incomplete, and an incomplete walk
    cannot say which files are protected: it raises UnclearIdentityError, and the guard
    refuses."""
    if _Walk.entries is not None:
        return _Walk.entries
    entries: list[tuple[str, str]] = []
    root = os.path.normpath(state.ROOT)

    def unreadable(error: OSError) -> None:
        raise UnclearIdentityError(str(error.filename)) from error

    for folder, directories, files in os.walk(root, onerror=unreadable):
        relative_folder = os.path.relpath(folder, root)
        for name in files + [d for d in directories if os.path.islink(os.path.join(folder, d))]:
            relative = name if relative_folder == "." else f"{relative_folder}/{name}"
            entries.append((os.path.join(folder, name), relative.replace(os.sep, "/")))
    _Walk.entries = entries
    return entries


_MAX_ALIASES = 4096
_MAX_OUTSIDE = 10_000


def _inside(path: str, root: str) -> bool:
    return path == root or path.startswith(root + os.sep)


def _links() -> list[tuple[str, str]]:
    """(name, resolved target) of every link a path of the tree can pass through: the
    tree's own links, and the links inside each folder outside the tree that a link of
    the tree leads to, named through that link (`data/seed/back` for a link `back` in
    the folder `data/seed` points at). Folders outside are walked without following
    their links, each once, and their links are named under every name of the tree
    that leads to them; a folder outside that leads to another is walked too. One that
    cannot be read, or more entries or names outside than can be looked at, raises
    UnclearIdentityError, and the guard refuses."""
    root = os.path.realpath(state.ROOT)
    links = [
        (relative, os.path.realpath(absolute))
        for absolute, relative in _tree_entries()
        if os.path.islink(absolute)
    ]
    pending = [
        (relative, target)
        for relative, target in links
        if os.path.isdir(target) and not _inside(target, root)
    ]
    # Each folder outside is walked once, and the links found in it are then named under
    # every name that leads to that folder, whichever was found first: two links to one
    # folder give its links two names each. A chain of names never passes the same folder
    # twice, so links that lead back and forth end.
    inner: dict[str, list[tuple[str, str]]] = {}
    seen = 0
    named_count = 0

    def unreadable(error: OSError) -> None:
        raise UnclearIdentityError(str(error.filename)) from error

    def links_in(folder: str) -> list[tuple[str, str]]:
        nonlocal seen
        if folder not in inner:
            found: list[tuple[str, str]] = []
            for current, directories, files in os.walk(folder, onerror=unreadable):
                for name in files + directories:
                    seen += 1
                    if seen > _MAX_OUTSIDE:
                        raise UnclearIdentityError(folder)
                    absolute = os.path.join(current, name)
                    if os.path.islink(absolute):
                        found.append(
                            (
                                Path(os.path.relpath(absolute, folder)).as_posix(),
                                os.path.realpath(absolute),
                            )
                        )
            inner[folder] = found
        return inner[folder]

    queue = [(named, folder, frozenset({folder})) for named, folder in pending]
    while queue:
        named, folder, passed = queue.pop()
        for relative, target in links_in(folder):
            alias = named + "/" + relative
            links.append((alias, target))
            named_count += 1
            if named_count > _MAX_ALIASES:
                raise UnclearIdentityError(folder)
            if os.path.isdir(target) and not _inside(target, root) and target not in passed:
                queue.append((alias, target, passed | {target}))
    return links


def link_aliases(real: str) -> set[str]:
    """The repository-relative names the links of the tree give the resolved path
    `real`, one link after another: the link's own name when it points at the path,
    and the link's name followed by the rest of the path when it points at a folder
    the path lies in; and so on for each name found, so a link inside a folder that
    another link leads to counts too, inside the tree or outside it (`_links`). A chain
    never uses one link twice, so a loop of links ends; a new file counts as well as
    an existing one. More names than can be looked at raise UnclearIdentityError, and
    the guard refuses."""
    root = os.path.realpath(state.ROOT)
    links = _links()
    found: set[str] = set()
    queue: list[tuple[str, frozenset[str]]] = [(real, frozenset())]
    while queue:
        name, used = queue.pop()
        for relative, target in links:
            if relative in used:
                continue
            if name == target:
                alias = relative
            elif name.startswith(target + os.sep):
                alias = relative + "/" + Path(name[len(target) + 1 :]).as_posix()
            else:
                continue
            if alias in found:
                continue
            found.add(alias)
            if len(found) > _MAX_ALIASES:
                raise UnclearIdentityError(real)
            # The alias as a path under the resolved root: its folders are real ones
            # (the walk does not enter linked folders), only the link itself is not.
            queue.append((os.path.join(root, *alias.split("/")), used | {relative}))
    return found


def env_identities() -> set[tuple[int, int]]:
    """The identities of the files every `.env` name of the tree leads to, in any letter
    case, links followed: so a hard link to one, or a file a `.env` link points at,
    is a `.env` file too."""
    found: set[tuple[int, int]] = set()
    for absolute, _ in _tree_entries():
        if is_env_file(os.path.basename(absolute)) and (identity := _identity(absolute)):
            found.add(identity)
    return found


def high_risk_identities(policy: Policy, besides: str | None = None) -> set[tuple[int, int]]:
    """The identities of the files every high-risk name of the tree leads to, except the
    name `besides` itself (the spec-writer's own spec, which lies in a protected folder;
    another protected name of the same file still counts)."""
    combined = re.compile(
        "|".join(f"(?:{patterns.regex(entry.path).pattern})" for entry in policy.high),
        re.IGNORECASE | re.DOTALL,
    )
    found: set[tuple[int, int]] = set()
    for absolute, relative in _tree_entries():
        if relative == besides:
            continue
        if combined.fullmatch(relative) and (identity := _identity(absolute)):
            found.add(identity)
    return found


_MAX_HOPS = 40


def chain_names(path: str) -> set[str]:
    """The last part of every name a path passes through on its way to a file: its own,
    the name of each link it follows, wherever that link stands (inside the tree or
    outside it, and also a link met inside another link's target), and the file it
    ends at. The path is resolved part by part as the system resolves it: a `..` after
    a link goes to the parent of where the link leads, so no link on the way is skipped
    by reading the path as text first. More links than a system follows raise
    UnclearIdentityError."""
    names = {os.path.basename(os.path.normpath(path))}
    parts = list(Path(os.path.abspath(path)).parts)
    resolved = parts.pop(0)  # the root
    hops = 0
    while parts:
        part = parts.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            resolved = os.path.dirname(resolved)
            continue
        candidate = os.path.join(resolved, part)
        if not os.path.islink(candidate):
            resolved = candidate
            continue
        hops += 1
        if hops > _MAX_HOPS:
            raise UnclearIdentityError(path)
        try:
            target = os.readlink(candidate)
        except OSError as error:
            raise UnclearIdentityError(path) from error
        names.add(part)
        names.add(os.path.basename(os.path.normpath(target)))
        if os.path.isabs(target):
            parts = list(Path(target).parts)[1:] + parts
            resolved = Path(target).parts[0]
        else:
            parts = list(Path(target).parts) + parts
    names.add(os.path.basename(resolved))
    return names


def names_env_file(raw: str, cwd: Path) -> bool:
    """Whether a path is a .env file: by any of its names, by any name on the way to it
    (a link to a .env file outside the tree is one), or by being the same file as one of
    the tree, however that came about. Raises UnclearIdentityError for a file that
    cannot be identified."""
    joined = os.path.join(cwd, os.path.expanduser(raw))
    if (
        is_env_file(raw)
        or any(is_env_file(name) for name in spellings(raw, cwd))
        or any(is_env_file(name) for name in chain_names(joined))
    ):
        return True
    # The path as the tool takes it: a quote character is part of the name.
    identity = _identity(joined)  # UnclearIdentityError goes to the caller
    return identity is not None and identity in env_identities()


def lexical_path(raw: str, cwd: Path) -> str | None:
    """`raw` as a repository-relative path by the name it is given: its folder resolved,
    its last part kept, so a link named `conftest.py` is judged by that name too."""
    joined = os.path.join(cwd, os.path.expanduser(raw))
    folder, name = os.path.split(os.path.normpath(joined))
    return _root_relative(os.path.join(os.path.realpath(folder), name))


def has_second_name(raw: str, cwd: Path) -> bool:
    """Whether an existing file is reachable under more than one name (a hard link).

    Resolving a path follows symbolic links, but two hard links are equals: neither
    says that it is also a protected file somewhere else.
    """
    try:
        found = os.stat(os.path.join(cwd, os.path.expanduser(raw)))
    except OSError:
        return False
    return os.path.isfile(os.path.join(cwd, os.path.expanduser(raw))) and found.st_nlink > 1


class _GitDirs:
    """The repository's Git directories, read once per guard call."""

    found: tuple[str, ...] | None = None


def git_directories() -> tuple[str, ...]:
    """The real paths of the repository's Git directory and common directory (they
    differ in a linked worktree), and of `.git` at the root as a fallback."""
    if _GitDirs.found is not None:
        return _GitDirs.found
    found = {os.path.realpath(state.ROOT / ".git")}
    try:
        done = subprocess.run(  # noqa: S603
            ["git", "-C", str(state.ROOT), "rev-parse", "--path-format=absolute",  # noqa: S607
             "--git-dir", "--git-common-dir"],
            capture_output=True,
            timeout=5,
            check=False,
        )  # fmt: skip
        if done.returncode == 0:
            for line in done.stdout.decode("utf-8", errors="surrogateescape").splitlines():
                if line.strip():
                    found.add(os.path.realpath(line.strip()))
    except (subprocess.TimeoutExpired, OSError):
        pass
    _GitDirs.found = tuple(sorted(found))
    return _GitDirs.found


def _names_dot_git(part: str) -> bool:
    """Whether one part of a path is, or as a shell pattern can be, `.git`, in any
    letter case. A pattern part matches only when it starts with a dot itself, as a
    shell matches names that start with one; `{a,b}` is expanded first."""
    for each in expand_braces(part):
        folded = each.casefold()
        if folded == ".git" or (folded.startswith(".") and fnmatch.fnmatchcase(".git", folded)):
            return True
    return False


def names_git_metadata(raw: str, cwd: Path) -> bool:
    """Whether a path leads into Git's own directory: a part of it named `.git`, or the
    path, links followed, inside the repository's Git directory wherever that lies."""
    raw = raw.strip("`'\"")
    if not raw or "://" in raw:
        return False
    if any(_names_dot_git(part) for part in Path(raw).parts):
        return True
    joined = os.path.join(cwd, os.path.expanduser(raw))
    for candidate in {os.path.normpath(joined), os.path.realpath(joined)}:
        for directory in git_directories():
            if _inside(candidate, directory):
                return True
    return False


def expand_braces(text: str) -> list[str]:
    """`text` with each `{a,b}` group expanded, as a shell and a search filter do; at
    most 256 results, beyond which the rest is kept unexpanded."""
    results = [text]
    for _ in range(8):
        grown: list[str] = []
        changed = False
        for item in results:
            found = re.search(r"\{([^{}]*,[^{}]*)\}", item)
            if found is None:
                grown.append(item)
                continue
            changed = True
            grown += [
                item[: found.start()] + option + item[found.end() :]
                for option in found.group(1).split(",")
            ]
        results = grown[:256]
        if not changed:
            break
    return results


def project_path(raw: str, cwd: Path) -> str | None:
    """`raw` as a repository-relative POSIX path, or None when it is outside the repository."""
    absolute = os.path.realpath(os.path.join(cwd, os.path.expanduser(raw)))
    root = os.path.realpath(state.ROOT)
    if absolute == root:
        return "."
    if not absolute.startswith(root + os.sep):
        return None
    return Path(absolute[len(root) + 1 :]).as_posix()


def high_risk(policy: Policy, relative: str) -> HighRisk | None:
    return policy.high_risk_rule(relative)


def holds_high_risk(policy: Policy, relative: str) -> HighRisk | None:
    """A high-risk entry inside the directory `relative`, if there is one."""
    prefix = "" if relative == "." else relative.casefold() + "/"
    for entry in policy.high:
        if entry.path.casefold().startswith(prefix):
            return entry
    return None


# --------------------------------------------------------------------------- file tools


def read_rule(tool: str, tool_input: dict[str, object], cwd: Path) -> str | None:
    """No reading of .env files: Read's file, and the path or file filter of Grep and Glob.
    A path is also judged by what it resolves to, so a link to a .env file is one, and a
    filter by the .env files it can select in the folder searched."""
    keys = {"Read": ("file_path",), "Grep": ("path", "glob"), "Glob": ("path", "pattern")}[tool]
    root = tool_input.get("path")
    searched = os.path.join(cwd, os.path.expanduser(root)) if isinstance(root, str) else str(cwd)
    for key in keys:
        value = tool_input.get(key)
        if not isinstance(value, str):
            continue
        pattern = key in ("glob", "pattern")
        try:
            env = (
                is_env_file(value) or selects_env_file(value, searched)
                if pattern
                else names_env_file(value, cwd)
            )
        except UnclearIdentityError:
            return f"{value} cannot be identified, so it is not read."
        if env:
            return "reading .env files is not allowed; .env.example shows the variable names."
    return None


# Names a filter is tried against where the guard does not list the folder searched.
_ENV_NAMES = (".env", ".env.local", ".env.development", ".env.production", ".env.test")


def filter_patterns(value: str) -> list[str]:
    """The patterns of a search filter: Grep's `glob` takes several, apart by blanks or
    by commas outside braces, each with its `{a,b}` groups expanded."""
    parts: list[str] = []
    current, depth = "", 0
    for ch in value:
        if ch in "{}":
            depth = max(depth + (1 if ch == "{" else -1), 0)
        if (ch.isspace() or (ch == "," and depth == 0)) and current:
            parts.append(current)
            current = ""
        elif not ch.isspace() and not (ch == "," and depth == 0):
            current += ch
    if current:
        parts.append(current)
    return [each for part in parts for each in expand_braces(part)]


def _as_fnmatch(pattern: str) -> str:
    """A ripgrep glob part in `fnmatch` form: `[^...]` is `[!...]` and `\\x` is `x`."""
    out, index = "", 0
    while index < len(pattern):
        ch = pattern[index]
        if ch == "\\" and index + 1 < len(pattern):
            out += "[" + pattern[index + 1] + "]"
            index += 2
            continue
        if ch == "[" and pattern[index + 1 : index + 2] == "^":
            out += "[!"
            index += 2
            continue
        out += ch
        index += 1
    return out


def selects_env_file(value: str, searched: str) -> bool:
    """Whether a search filter (Grep's `glob`, Glob's `pattern`) can select a protected
    .env file of the folder searched, whatever its spelling (review 13, finding 3: the
    filter `**/.en[v]` named no .env file and selected one). A filter selects by the
    last part of a path; `*` and `?` match a leading dot, as ripgrep's do, and it is
    tried as written and with letter case folded (review 14, finding 3). In the working
    tree the filter is tried against the names of its .env files under the folder
    searched; outside it, against the common .env names. A filter that excludes
    (`!...`) selects nothing."""
    real = os.path.realpath(searched)
    root = os.path.realpath(state.ROOT)
    names: set[str] = set() if _inside(real, root) else set(_ENV_NAMES)
    if _inside(real, root) or _inside(root, real):
        names |= {
            os.path.basename(absolute)
            for absolute, relative in _tree_entries()
            if is_env_file(relative)
            and (
                _inside(absolute, real)
                or _inside(os.path.realpath(os.path.dirname(absolute)), real)
            )
        }
    if not names:
        return False
    for each in filter_patterns(value):
        if each.startswith("!"):
            continue
        last = each.rstrip("/").rsplit("/", 1)[-1]
        if not last:
            continue
        # As written, as a case-sensitive search reads it, and with both cases folded,
        # as a case-insensitive one may (review 14, finding 3: folded alone, `[^V]`
        # became `[^v]` and excluded the `.env` that ripgrep selected).
        form = _as_fnmatch(last)
        if any(
            fnmatch.fnmatchcase(name, form) or fnmatch.fnmatchcase(name.casefold(), form.casefold())
            for name in names
        ):
            return True
    return False


def edit_rule(
    tool_input: dict[str, object],
    cwd: Path,
    role: str | None,
    active: dict[str, object] | None,
    policy: Policy,
) -> str | None:
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(raw, str) or not raw:
        return "the edit names no file."
    try:
        env = names_env_file(raw, cwd)
    except UnclearIdentityError:
        return f"{raw} cannot be identified, so it is not edited."
    if env:
        return "editing .env files is not allowed."
    if role in ("verifier", "approver"):
        return f"the {role} is read-only and does not edit files."
    try:
        names = spellings(raw, cwd)
    except UnclearIdentityError:
        return f"{raw} cannot be placed in the working tree, so it is not edited."
    relative = project_path(raw, cwd)
    if relative is None:
        if role in FACTORY_AGENTS:
            return "factory agents edit files inside the repository only."
        if not names:
            return None
        # It lands outside, but one of its names lies inside: it is judged by that.
        relative = sorted(names)[0]
    try:
        identity = _identity(os.path.join(cwd, os.path.expanduser(raw)))
    except UnclearIdentityError:
        return f"{relative} cannot be identified, so it is not edited."
    if role == "spec-writer":
        run = active.get("run") if active else None
        own = f"{policy.records}{run}/spec.md"
        in_stage = active is not None and active.get("stage") == "spec"
        if (
            isinstance(run, str)
            and in_stage
            and names == {own}
            and not has_second_name(raw, cwd)
            and (identity is None or identity not in high_risk_identities(policy, besides=own))
        ):
            return None
        return (
            "the spec-writer writes the spec.md of the active run, during the spec stage, "
            "and nothing else."
        )
    guarded = role == "builder" or active is not None
    if not guarded:
        return None
    if names_git_metadata(raw, cwd) or any(names_git_metadata(name, state.ROOT) for name in names):
        return (
            f"{relative} lies in Git's own directory (its configuration, attributes, refs "
            "and hooks), which is not edited during a run."
        )
    for path in sorted(names):
        if (rule := high_risk(policy, path)) is not None:
            return (
                f"{path} is a high-risk path ({rule.reason}) and is not edited during a "
                "build. If the spec needs it, stop and say so: a person makes that change."
            )
    if has_second_name(raw, cwd):
        return (
            f"{relative} has a second name (a hard link), so an edit here would also change "
            "a file somewhere else. It is not edited during a build."
        )
    if identity is not None and identity in high_risk_identities(policy):
        return (
            f"{relative} is the same file as a high-risk path (a link points to it), so it is "
            "not edited during a build."
        )
    return None


def agent_rule(tool_input: dict[str, object], active: dict[str, object] | None) -> str | None:
    """A factory agent starts for the stage the record tool has begun, with the prompt
    the tool printed for that stage and round, and nothing more."""
    role = state.role_of(tool_input.get("subagent_type"))
    if role not in FACTORY_AGENTS:
        return None
    stage = state.ROLES[role]
    expected = active.get("prompt") if active else None
    if active is None or active.get("stage") != stage or not isinstance(expected, str):
        return (
            f"the {role} is started by the factory skill, after the record tool has begun "
            f"the {stage} stage ('run_record.py begin {stage}')."
        )
    prompt = tool_input.get("prompt")
    if not isinstance(prompt, str) or prompt.rstrip("\n") != expected:
        return (
            f"the {role} starts from the prompt the record tool printed for this stage and "
            "round, word for word, never from a summary or an addition. Use exactly this "
            f"prompt:\n{expected}"
        )
    return None


def mcp_rule(tool: str, tool_input: dict[str, object], policy: Policy) -> str | None:
    del policy
    name = tool.casefold()
    if "merge" in name:
        return _MERGE
    writes = any(word in name for word in ("add", "create", "set", "update", "write", "edit"))
    if writes and ("label" in name or '"labels"' in json.dumps(tool_input)):
        return "adding labels is a person's decision; do it in the GitHub interface."
    return None


# --------------------------------------------------------------------------- commands


def _one_line_per_command(text: str) -> str:
    """Replace each newline outside quotes with `;`, so commands on separate lines stay
    separate while a quoted message may span lines. A comment ends at the end of its
    line, so it is dropped here: it cannot hide the commands on the lines after it."""
    out: list[str] = []
    quote = ""
    escaped = False
    comment = False
    for ch in text:
        if comment:
            if ch == "\n":
                comment = False
                out.append(" ; ")
            continue
        if escaped:
            out.append(" " if ch == "\n" else ch)
            escaped = False
        elif ch == "\\" and quote != "'":
            out.append(ch)
            escaped = True
        elif quote:
            out.append(ch)
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            out.append(ch)
            quote = ch
        elif ch == "#" and (not out or out[-1][-1:] in (" ", "\t", ";", "&", "|", "(", ")")):
            comment = True
        else:
            out.append(" ; " if ch == "\n" else ch)
    return "".join(out)


def _tokens(text: str) -> list[str] | None:
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""  # comments were dropped line by line before
    try:
        return list(lexer)
    except ValueError:
        return None


def split_command(command: str) -> tuple[list[list[str]], list[tuple[list[str], str]], bool]:
    """Split a shell command into simple commands.

    Returns the simple commands, the heredoc bodies with the command each one feeds, and
    whether the text could be parsed. Text that cannot be parsed comes back as one
    command of whitespace-separated words.
    """
    heredocs: list[tuple[str, str]] = []
    kept: list[str] = []
    lines = command.replace("\r", "").split("\n")
    index = 0
    while index < len(lines):
        line = lines[index]
        found = _HEREDOC.search(line)
        index += 1
        if found is None:
            kept.append(line)
            continue
        body: list[str] = []
        while index < len(lines) and lines[index].strip() != found.group(2):
            body.append(lines[index])
            index += 1
        index += 1
        head = line[: found.start()] + line[found.end() :]
        kept.append(head)
        heredocs.append((head, "\n".join(body)))

    fed = [(_tokens(head) or head.split(), body) for head, body in heredocs]
    tokens = _tokens(_one_line_per_command("\n".join(kept)))
    if tokens is None:
        return [command.split()], fed, False
    segments: list[list[str]] = []
    current: list[str] = []
    for token in tokens:
        if token and set(token) <= set("();&|"):
            if current:
                segments.append(current)
            current = []
        else:
            current.append(token)
    if current:
        segments.append(current)
    return segments, fed, True


def program(tokens: list[str]) -> tuple[str, list[str]]:
    """The program a simple command runs and its arguments, past wrappers such as
    `env`, `timeout`, `uv run` and `python -m`."""
    index = 0
    while index < len(tokens):
        token = tokens[index]
        name = os.path.basename(token)
        if _ASSIGNMENT.fullmatch(token) or name in _KEYWORDS:
            index += 1
        elif name in _WRAPPERS:
            index += 1
            while index < len(tokens) and (
                tokens[index].startswith("-")
                or (name == "timeout" and re.fullmatch(r"[0-9.]+[smhd]?", tokens[index]))
                or (name == "env" and _ASSIGNMENT.fullmatch(tokens[index]))
            ):
                index += 1
        else:
            break
    if index >= len(tokens):
        return "", []
    name, rest = os.path.basename(tokens[index]), tokens[index + 1 :]
    if name == "uv" and rest[:1] == ["run"]:
        rest = rest[1:]
        while rest and rest[0].startswith("-"):
            takes_value = rest[0] in (
                "--project",
                "--with",
                "--python",
                "-p",
                "--directory",
                "--group",
            )
            rest = rest[2:] if takes_value else rest[1:]
        return program(rest)
    if _PYTHON.fullmatch(name):
        while rest and rest[0].startswith("-") and rest[0] not in ("-m", "-c", "-"):
            rest = rest[2:] if rest[0] in ("-X", "-W") else rest[1:]
        if rest[:1] == ["-m"] and len(rest) > 1:
            return rest[1], rest[2:]
        if rest[:1] == ["-c"] or rest[:1] == ["-"] or not rest:
            return "python-inline", rest[1:]
        return f"python:{rest[0]}", rest[1:]
    return name, rest


def argument_values(arguments: list[str]) -> list[str]:
    """The arguments that can name a file: plain words and the value of `--option=value`."""
    values: list[str] = []
    for argument in arguments:
        if not argument.startswith("-"):
            values.append(argument)
        elif "=" in argument:
            values.append(argument.partition("=")[2])
    return values


def is_factory_tool(name: str, cwd: Path) -> bool:
    if name == "factory.gates":
        return True
    return is_record_tool(name, cwd)


def is_record_tool(name: str, cwd: Path) -> bool:
    """The record tool, run as a script or as a module."""
    if name in _RECORD_TOOL_MODULES:
        return True
    if name.startswith("python:"):
        return project_path(name[len("python:") :], cwd) == "factory/bin/run_record.py"
    return False


def output_targets(name: str, arguments: list[str]) -> list[str]:
    """The files a check or a gate run is told to write to (`--junitxml=x`, `-o x`,
    `--log-file x`, `--cov-report=xml:x`, mypy's `--junit-x=x`). An option whose value
    is optional writes its default file when none follows (`pytest --debug`)."""
    options = _OUTPUT_OPTIONS.get(name, ())
    targets: list[tuple[str, str]] = []
    for position, argument in enumerate(arguments):
        given, equals, value = argument.partition("=")
        for option in options:
            shortened = (
                name in _SHORTENED_OPTIONS
                and given.startswith("--")
                and len(given) > 3
                and option.startswith(given)
            )
            if given == option or shortened:
                if equals:
                    targets.append((option, value))
                elif position + 1 < len(arguments) and (
                    option not in _DEFAULT_OUTPUT or not arguments[position + 1].startswith("-")
                ):
                    targets.append((option, arguments[position + 1]))
                elif option in _DEFAULT_OUTPUT:
                    targets.append((option, _DEFAULT_OUTPUT[option]))
            elif len(option) == 2 and argument.startswith(option) and len(argument) > 2:
                targets.append((option, argument[2:]))
    # `pytest -o cache_dir=x` sets an option, and `--cov-report=xml:x` names a report
    # type: the file is the part after `=` or after `:`.
    found: list[str] = []
    for option, target in targets:
        if option in ("-o", "--override-ini") and "=" in target:
            target = target.partition("=")[2]
        elif option == "--cov-report":
            if ":" not in target:
                continue
            target = target.partition(":")[2]
        found.append(target)
    return found


def history_rule(arguments: list[str]) -> str | None:
    """A factory agent builds on its branch; it does not rewrite or move it."""
    sub, rest = git_subcommand(arguments)
    reason = (
        f"'git {sub}' rewrites or moves the run's history; a factory agent adds commits "
        "and nothing else."
    )
    if sub in _GIT_REWRITES:
        return reason
    if sub == "commit" and any(arg == "--amend" or arg.startswith("--amend") for arg in rest):
        return reason
    if sub == "checkout" and not path_checkout(rest):
        return reason
    if sub == "branch" and any(
        arg in ("-f", "-d", "-D", "-m", "-M", "-c", "-C", "--force", "--delete", "--move", "--copy")
        for arg in rest
    ):
        return reason
    return metadata_rule(sub, rest)


def path_checkout(rest: list[str]) -> bool:
    """Whether `git checkout` only restores files: a `--` with at least one path after
    it, and before it only a tree to restore from and options that do not create,
    detach or move a branch (review 13, finding 2: `git checkout -b side --` was taken
    for one)."""
    if "--" not in rest:
        return False
    split = rest.index("--")
    before, paths = rest[:split], rest[split + 1 :]
    options = [arg for arg in before if arg.startswith("-")]
    return (
        bool(paths)
        and all(arg in _CHECKOUT_PATH_OPTIONS or arg.startswith("--conflict=") for arg in options)
        and len(before) - len(options) <= 1
    )


def metadata_rule(sub: str, rest: list[str]) -> str | None:
    """A factory agent changes files and adds commits; it does not create or move a
    branch or a tag, nor change Git's configuration, index flags, stash, notes, remotes
    or other metadata (review 13, finding 2). Reading them stays allowed."""
    reason = (
        f"'git {sub}' here changes Git's own metadata (refs, configuration, index flags "
        "and the like); a factory agent changes files and adds commits only."
    )
    positional = [arg for arg in rest if not arg.startswith("-")]
    if sub in _GIT_METADATA:
        return reason
    if sub in _GIT_READ_FORMS:
        # A bare `git stash` saves and clears the changes; a bare reflog or remote lists.
        # `git remote -v` only makes the listing verbose: the word after it still decides
        # (review 14, finding 2: `git remote -v add review-fixture ../dummy` added one).
        words = [arg for arg in rest if arg not in ("-v", "--verbose")] if sub == "remote" else rest
        first = words[0] if words else None
        if first is None:
            return reason if sub == "stash" else None
        return None if first in _GIT_READ_FORMS[sub] else reason
    if sub in ("branch", "tag"):
        return None if lists_only(sub, rest) else reason
    if sub == "config":
        if any(arg.split("=", 1)[0] in _GIT_CONFIG_WRITES for arg in rest):
            return reason
        if any(arg.split("=", 1)[0] in _GIT_CONFIG_READS for arg in rest):
            return None
        if positional[:1] in (["get"], ["list"]):
            return None
        return None if len(positional) == 1 else reason
    return None


def lists_only(sub: str, rest: list[str]) -> bool:
    """Whether `git branch` or `git tag` only lists (review 14, finding 2: `git branch
    --no-color example` created a branch). Every option must list or change how a
    listing looks, and either one puts the command in its listing mode (`--list`,
    `--contains` and the like; for a tag also `-n` with its count, and `-v`, which
    verifies) or no name is given. A combined short option of `git branch` (`-avv`) is
    read letter by letter, and the value of `--sort` or `--format` may be the next word."""
    words: list[str] = []
    for arg in rest:
        if sub == "branch" and re.fullmatch(r"-[alrv]{2,}", arg):
            words += ["-" + letter for letter in arg[1:]]
        else:
            words.append(arg)
    list_mode, named, index = False, False, 0
    while index < len(words):
        arg = words[index]
        index += 1
        if arg == "--":
            named = named or index < len(words)
            break
        if not arg.startswith("-"):
            named = True
            continue
        option = arg.split("=", 1)[0]
        if option in _GIT_LIST_MODE or (sub == "tag" and re.fullmatch(r"-n\d*|-v", arg)):
            list_mode = True
        elif option not in _GIT_LISTING:
            return False
        if option in _GIT_LISTING_VALUES and "=" not in arg:
            index += 1
    return list_mode or not named


def git_subcommand(arguments: list[str]) -> tuple[str, list[str]]:
    index = 0
    while index < len(arguments) and arguments[index].startswith("-"):
        index += 2 if arguments[index] in _GIT_VALUE_OPTIONS else 1
    if index >= len(arguments):
        return "", []
    return arguments[index], arguments[index + 1 :]


def writes_nothing(name: str, arguments: list[str], tokens: list[str], cwd: Path) -> bool:
    """Whether a simple command is known not to change files (reading, listing, the test
    and lint tools, staging and committing, and the factory's own tools)."""
    for position, token in enumerate(tokens):
        if ">" in token and set(token) <= set("<>&|"):
            target = tokens[position + 1] if position + 1 < len(tokens) else ""
            if target not in ("/dev/null", "1", "2") and token not in (">&", "<&"):
                return False
    if is_factory_tool(name, cwd):
        return True
    if name in _WRITING_OPTIONS:
        return not any(
            arg == option
            or arg.startswith(option + "=")
            or (len(option) == 2 and arg.startswith(option))
            for arg in arguments
            for option in _WRITING_OPTIONS[name]
        )
    if name == "uniq":
        return len([arg for arg in arguments if not arg.startswith("-")]) < 2
    if name in _READ_ONLY:
        return True
    if name == "find":
        changing = ("-delete", "-exec", "-execdir", "-ok", "-okdir")
        return not any(arg in changing or arg.startswith("-fprint") for arg in arguments)
    if name == "sed":
        return not any(re.fullmatch(r"-[A-Za-z]*i.*|--in-place.*", arg) for arg in arguments)
    if name == "git":
        # `-c` can turn any subcommand into a program, and `--output` writes a file.
        sub, rest = git_subcommand(arguments)
        options = arguments[: len(arguments) - len(rest) - 1] if sub else arguments
        if any(option in ("-c", "--config-env", "--exec-path") for option in options):
            return False
        if any(arg == "--output" or arg.startswith("--output=") for arg in rest):
            return False
        return sub in _GIT_HARMLESS
    if name in ("pytest", "mypy", "evals"):
        # The repository's own checks. `python -m evals` writes its report into a folder
        # that git ignores.
        return True
    if name == "ruff":
        if arguments[:1] == ["check"]:
            return not any(arg.startswith(("--fix", "--unsafe-fixes")) for arg in arguments)
        return arguments[:1] == ["format"] and any(
            arg in ("--check", "--diff") for arg in arguments
        )
    return False


def mentioned_high_risk(tokens: list[str], cwd: Path, policy: Policy) -> HighRisk | None:
    """A high-risk entry that a simple command names, directly or through a parent directory."""
    for token in tokens:
        candidate = token.strip("`'\"")
        if candidate.startswith("-"):
            _, equals, value = candidate.partition("=")
            if not equals:
                continue
            candidate = value
        if not candidate or "://" in candidate:
            continue
        wildcard = re.search(r"[*?\[]", candidate)
        if wildcard is not None:
            candidate = candidate[: wildcard.start()] or "."
        relative = project_path(candidate, cwd)
        if relative is None:
            continue
        rule = (
            holds_high_risk(policy, ".") if relative == "." else high_risk(policy, relative)
        ) or holds_high_risk(policy, relative)
        if rule is not None:
            return rule
    return in_text(" ".join(tokens), policy)


def in_text(text: str, policy: Policy) -> HighRisk | None:
    """A high-risk entry whose path appears in the text. An entry that protects a file
    name wherever it lies (`**/conftest.py`) is looked for by that name."""
    lowered = text.casefold()
    for entry in policy.high:
        needle = entry.path.casefold()
        if re.search(r"[*?]", needle):
            needle = needle.rsplit("/", 1)[-1]
            if re.search(r"[*?]", needle):
                continue
        if needle in lowered:
            return entry
    return None


def current_branch(cwd: Path) -> str | None:
    try:
        done = subprocess.run(  # noqa: S603
            ["git", "-C", str(cwd), "symbolic-ref", "--short", "HEAD"],  # noqa: S607
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    return done.stdout.decode("utf-8", errors="replace").strip() if done.returncode == 0 else None


def push_rule(arguments: list[str], cwd: Path, policy: Policy) -> str | None:
    branch = policy.protected_branch
    reason = f"pushing to '{branch}' is not allowed; open a pull request and a person merges it."
    positional: list[str] = []
    index = 0
    while index < len(arguments):
        argument = arguments[index]
        if argument in ("--all", "--mirror"):
            return reason
        if argument.startswith("-"):
            index += 2 if argument in _PUSH_VALUE_OPTIONS else 1
            continue
        positional.append(argument)
        index += 1
    refspecs = positional[1:]
    if not refspecs:
        return reason if current_branch(cwd) in (branch, None) else None
    for refspec in refspecs:
        source, colon, target = refspec.lstrip("+").partition(":")
        name = (target if colon else source).removeprefix("refs/heads/")
        if name == branch or (name in ("HEAD", "@") and current_branch(cwd) in (branch, None)):
            return reason
    return None


def gh_rule(arguments: list[str]) -> str | None:
    labels = "adding labels is a person's decision; do it in the GitHub interface."
    # The command words, past options such as `-R owner/name` that may come first.
    words: list[str] = []
    skip = False
    for argument in arguments:
        if skip or argument.startswith("-"):
            skip = not skip and argument in _GH_VALUE_OPTIONS
            continue
        words.append(argument)
    if words[:1] == ["label"]:
        return labels
    labelled = any(
        a == flag or a.startswith(flag + "=") or (flag == "-l" and a.startswith("-l"))
        for a in arguments
        for flag in _LABEL_FLAGS
    )
    if (
        len(words) > 1
        and words[0] in ("pr", "issue")
        and words[1] in ("edit", "create")
        and labelled
    ):
        return labels
    if words[:1] == ["pr"] and "merge" in words:
        return _MERGE
    if words[:1] == ["api"]:
        text = " ".join(arguments)
        method = ""
        for position, argument in enumerate(arguments):
            if argument in ("-X", "--method") and position + 1 < len(arguments):
                method = arguments[position + 1].upper()
            elif argument.startswith("--method="):
                method = argument[len("--method=") :].upper()
            elif argument.startswith("-X") and len(argument) > 2:
                method = argument[2:].upper()
        fields = any(
            a in _GH_WRITE_FLAGS
            or a.startswith(("--field=", "--raw-field=", "--input=", "-f", "-F"))
            for a in arguments
        )
        if words[1:2] == ["graphql"]:
            # Every GraphQL call is a POST; only a mutation changes anything.
            if not re.search(r"\bmutation\b", text, re.IGNORECASE):
                return None
            if re.search(r"label", text, re.IGNORECASE):
                return labels
            if re.search(r"merge", text, re.IGNORECASE):
                return _MERGE
            return None
        writes = method not in ("", "GET") or (fields and not method)
        if "labels" in text and writes:
            return labels
        if re.search(r"pulls/[0-9]+/merge\b|/merges\b", text) and writes:
            return _MERGE
    return None


def command_rule(
    command: str, cwd: Path, role: str | None, active: dict[str, object] | None, policy: Policy
) -> str | None:
    guarded = role in FACTORY_AGENTS or active is not None
    if role in FACTORY_AGENTS and role != "builder":
        return f"the {role} runs no commands."
    label = policy.approval_label
    if label in command and "api.github.com" in command:
        return "adding labels is a person's decision; do it in the GitHub interface."
    segments, heredocs, parsed = split_command(command)
    if guarded and not parsed and (rule := in_text(command, policy)) is not None:
        return (
            f"this command could not be parsed and names a high-risk path ({rule.path}: "
            f"{rule.reason}). High-risk paths are not changed during a build."
        )
    for tokens in segments:
        name, arguments = program(tokens)
        if name == "cd" and arguments:
            target = Path(os.path.join(cwd, os.path.expanduser(arguments[0])))
            cwd = target if target.is_dir() else cwd
            continue
        if any(is_env_file(value) for value in argument_values(tokens[1:])):
            return "reading or changing .env files is not allowed."
        if name == "git":
            sub, rest = git_subcommand(arguments)
            if sub == "push" and role in FACTORY_AGENTS:
                return "a factory agent pushes nothing; the record tool publishes the run."
            if sub == "push" and (reason := push_rule(rest, cwd, policy)) is not None:
                return reason
        if name == "gh" and role in FACTORY_AGENTS:
            return "a factory agent does not use gh; the record tool talks to GitHub."
        if name == "gh" and (reason := gh_rule(arguments)) is not None:
            return reason
        if role in FACTORY_AGENTS and is_record_tool(name, cwd):
            return "only the orchestrator runs the record tool, never a factory agent."
        if role in FACTORY_AGENTS and name == "git" and (reason := history_rule(arguments)):
            return reason
        if guarded and (
            rule := next(
                (
                    found
                    for target in output_targets(name, arguments)
                    if (found := mentioned_high_risk([target], cwd, policy)) is not None
                ),
                None,
            )
        ):
            return (
                f"this command writes its output to a high-risk path ({rule.path}: "
                f"{rule.reason}). High-risk paths are not changed during a build."
            )
        if guarded and any(
            names_git_metadata(target, cwd) for target in output_targets(name, arguments)
        ):
            return (
                "this command writes into Git's own directory, which is not changed during a run."
            )
        if not guarded or writes_nothing(name, arguments, tokens, cwd):
            continue
        if any(names_git_metadata(token, cwd) for token in argument_values(tokens[1:])):
            return (
                "this command is not known to be read-only and names Git's own directory "
                "(its configuration, attributes, refs and hooks), which is not changed "
                "during a run."
            )
        if (rule := mentioned_high_risk(tokens, cwd, policy)) is not None:
            return (
                f"this command is not known to be read-only and names a high-risk path "
                f"({rule.path}: {rule.reason}). High-risk paths are not changed during a build."
            )
    for head, body in heredocs:
        name, _ = program(head)
        code = name in _INTERPRETERS or name == "python-inline" or name.startswith("python:")
        if not code:
            continue
        if re.search(r"(?<![\w.])\.env(?![\w.]*example)\b", body):
            return "reading or changing .env files is not allowed."
        if guarded and (rule := in_text(body, policy)) is not None:
            return (
                f"this script names a high-risk path ({rule.path}: {rule.reason}). "
                "High-risk paths are not changed during a build."
            )
    return None


# --------------------------------------------------------------------------- entry


def decide(event: dict[str, object]) -> str | None:
    """The reason to deny the tool call, or None to let it through."""
    _Walk.entries = None  # each call reads the tree as it is now
    _GitDirs.found = None
    tool = event.get("tool_name")
    tool_input = event.get("tool_input")
    if not isinstance(tool, str) or not isinstance(tool_input, dict):
        raise ValueError("the hook input has no tool call")
    cwd_value = event.get("cwd")
    cwd = Path(cwd_value) if isinstance(cwd_value, str) and cwd_value else state.ROOT
    if tool in READ_TOOLS:
        return read_rule(tool, tool_input, cwd)
    if state.stopped():
        return (
            "factory/STOP exists, so the factory neither starts nor continues. Only a "
            "person removes that file, outside Claude Code."
        )
    policy = load_policy(state.ROOT)
    if policy is None:
        raise ValueError("factory/policy.yaml is missing")
    role = state.role_of(event.get("agent_type"))
    active = state.active_run()
    if tool in EDIT_TOOLS:
        return edit_rule(tool_input, cwd, role, active, policy)
    if tool in AGENT_TOOLS:
        return agent_rule(tool_input, active)
    if tool == "Bash":
        command = tool_input.get("command")
        if not isinstance(command, str):
            raise ValueError("the command is not text")
        return command_rule(command, cwd, role, active, policy)
    if tool.startswith("mcp__"):
        return mcp_rule(tool, tool_input, policy)
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict):
            raise ValueError("the hook input is not an object")
        reason = decide(event)
    except Exception as error:  # fail closed on anything unexpected
        print(f"factory guard failed ({type(error).__name__}: {error}); blocking.", file=sys.stderr)
        return 2
    if reason is not None:
        decision = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"Factory guard: {reason}",
        }
        print(json.dumps({"hookSpecificOutput": decision}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
