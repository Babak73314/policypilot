#!/usr/bin/env python3
"""Local guard for Claude Code tool calls (a PreToolUse hook; needs Python 3.12).

Claude Code runs this before a tool call and passes the call as JSON on standard input.
The guard prints a deny decision, or nothing to let the call through. Any error exits
with code 2, which also blocks the call: the guard fails closed.

Rules, in this order:

1. No tool reads a `.env` file (`.env.example` is fine).
2. While `factory/STOP` exists, no edit, command or subagent runs.
3. The verifier is started with the fixed prompt only: a run id, the spec and the diff.
4. During a build, no edit to a high-risk path (`factory/policy.yaml`). "During a
   build" means the caller is a factory agent, or a run is active.
5. No command adds a label, pushes to the protected branch or merges a pull request.

The rules for file tools are exact. The rules for shell commands read the command text
and are a best effort, not a security boundary: a command written to get around them can.
What slips through is caught afterwards by the deterministic gates.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory import state
from factory.gates.policy import HighRisk, Policy, load_policy

READ_TOOLS = {"Read", "Grep", "Glob"}
EDIT_TOOLS = {"Edit", "Write", "NotebookEdit", "MultiEdit"}
AGENT_TOOLS = {"Agent", "Task"}
FACTORY_AGENTS = set(state.ROLES)
VERIFIER_PROMPT = re.compile(
    r"Verify factory run (?P<run>[0-9a-z-]+)\.\n"
    r"Spec: factory/runs/(?P=run)/spec\.md\n"
    r"Diff: factory/\.work/(?P=run)/round-[1-9]\.diff\n?"
)
VERIFIER_PROMPT_SHAPE = (
    "Verify factory run <run>.\nSpec: factory/runs/<run>/spec.md\n"
    "Diff: factory/.work/<run>/round-<n>.diff"
)

_ENV_FILE = re.compile(r"\.env(?:$|[.*?\[])")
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
    "cat", "head", "tail", "less", "more", "grep", "egrep", "fgrep", "rg", "ls", "wc", "diff",
    "cmp", "stat", "file", "sort", "uniq", "cut", "nl", "jq", "tree", "sha256sum", "md5sum",
    "test", "[", "echo", "printf", "basename", "dirname", "realpath", "readlink", "du", "cd",
    "pwd", "true", "which",
}  # fmt: skip
_GIT_HARMLESS = {
    "diff", "log", "show", "status", "blame", "ls-files", "ls-tree", "grep", "cat-file",
    "rev-parse", "rev-list", "merge-base", "shortlog", "describe", "diff-tree", "add", "commit",
}  # fmt: skip
_GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
_PUSH_VALUE_OPTIONS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
_GH_WRITE_FLAGS = {"-f", "-F", "--field", "--raw-field", "--input"}
_LABEL_FLAGS = ("--add-label", "--label", "-l")


# --------------------------------------------------------------------------- paths


def is_env_file(path: str) -> bool:
    name = os.path.basename(path.strip("`'\"").rstrip("/"))
    return bool(_ENV_FILE.match(name)) and name != ".env.example"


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


def read_rule(tool: str, tool_input: dict[str, object]) -> str | None:
    """No reading of .env files: Read's file, and the path or file filter of Grep and Glob."""
    keys = {"Read": ("file_path",), "Grep": ("path", "glob"), "Glob": ("path", "pattern")}[tool]
    for key in keys:
        value = tool_input.get(key)
        if isinstance(value, str) and is_env_file(value):
            return "reading .env files is not allowed; .env.example shows the variable names."
    return None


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
    if is_env_file(raw):
        return "editing .env files is not allowed."
    relative = project_path(raw, cwd)
    if role in ("verifier", "approver"):
        return f"the {role} is read-only and does not edit files."
    if relative is None:
        if role in FACTORY_AGENTS:
            return "factory agents edit files inside the repository only."
        return None
    if role == "spec-writer":
        run = active.get("run") if active else None
        if isinstance(run, str) and relative == f"{policy.records}{run}/spec.md":
            return None
        return "the spec-writer writes the spec.md of the active run and nothing else."
    guarded = role == "builder" or active is not None
    if guarded and (rule := high_risk(policy, relative)) is not None:
        return (
            f"{relative} is a high-risk path ({rule.reason}) and is not edited during a "
            "build. If the spec needs it, stop and say so: a person makes that change."
        )
    return None


def agent_rule(tool_input: dict[str, object], active: dict[str, object] | None) -> str | None:
    if state.role_of(tool_input.get("subagent_type")) != "verifier":
        return None
    prompt = tool_input.get("prompt")
    match = VERIFIER_PROMPT.fullmatch(prompt) if isinstance(prompt, str) else None
    run = active.get("run") if active else None
    if match is None or match.group("run") != run:
        return (
            "the verifier starts from the spec and the diff of the active run only, never "
            f"from a summary. Use exactly this prompt:\n{VERIFIER_PROMPT_SHAPE}"
        )
    return None


def mcp_rule(tool: str, tool_input: dict[str, object], policy: Policy) -> str | None:
    del policy
    name = tool.casefold()
    writes = any(word in name for word in ("add", "create", "set", "update", "write", "edit"))
    if writes and ("label" in name or '"labels"' in json.dumps(tool_input)):
        return "adding labels is a person's decision; do it in the GitHub interface."
    return None


# --------------------------------------------------------------------------- commands


def _one_line_per_command(text: str) -> str:
    """Replace each newline outside quotes with `;`, so commands on separate lines stay
    separate while a quoted message may span lines."""
    out: list[str] = []
    quote = ""
    escaped = False
    for ch in text:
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
        else:
            out.append(" ; " if ch == "\n" else ch)
    return "".join(out)


def _tokens(text: str) -> list[str] | None:
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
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
    if name.startswith("python:"):
        return project_path(name[len("python:") :], cwd) == "factory/bin/run_record.py"
    return False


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
    if name in _READ_ONLY:
        return True
    if name == "find":
        changing = ("-delete", "-exec", "-execdir", "-ok", "-okdir")
        return not any(arg in changing or arg.startswith("-fprint") for arg in arguments)
    if name == "sed":
        return not any(re.fullmatch(r"-[A-Za-z]*i.*|--in-place.*", arg) for arg in arguments)
    if name == "git":
        return git_subcommand(arguments)[0] in _GIT_HARMLESS
    if name in ("pytest", "mypy"):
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
    lowered = text.casefold()
    for entry in policy.high:
        if entry.path.casefold() in lowered:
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
    words = [argument for argument in arguments if not argument.startswith("-")]
    if words[:1] == ["label"]:
        return labels
    labelled = any(
        a == flag or a.startswith(flag + "=") for a in arguments for flag in _LABEL_FLAGS
    )
    if (
        len(words) > 1
        and words[0] in ("pr", "issue")
        and words[1] in ("edit", "create")
        and labelled
    ):
        return labels
    if words[:2] == ["pr", "merge"]:
        return "merging is a person's decision; the factory only records its recommendation."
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
            a in _GH_WRITE_FLAGS or a.startswith(("--field=", "--raw-field=", "--input="))
            for a in arguments
        )
        writes = method not in ("", "GET") or (fields and not method)
        if "labels" in text and writes:
            return labels
        if re.search(r"pulls/[0-9]+/merge\b|/merges\b", text) and writes:
            return "merging is a person's decision; the factory only records its recommendation."
    return None


def command_rule(
    command: str, cwd: Path, role: str | None, active: dict[str, object] | None, policy: Policy
) -> str | None:
    guarded = role in FACTORY_AGENTS or active is not None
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
            if sub == "push" and (reason := push_rule(rest, cwd, policy)) is not None:
                return reason
        if name == "gh" and (reason := gh_rule(arguments)) is not None:
            return reason
        if not guarded or writes_nothing(name, arguments, tokens, cwd):
            continue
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
    tool = event.get("tool_name")
    tool_input = event.get("tool_input")
    if not isinstance(tool, str) or not isinstance(tool_input, dict):
        raise ValueError("the hook input has no tool call")
    if tool in READ_TOOLS:
        return read_rule(tool, tool_input)
    if state.stopped():
        return (
            "factory/STOP exists, so the factory neither starts nor continues. Only a "
            "person removes that file, outside Claude Code."
        )
    policy = load_policy(state.ROOT)
    if policy is None:
        raise ValueError("factory/policy.yaml is missing")
    cwd_value = event.get("cwd")
    cwd = Path(cwd_value) if isinstance(cwd_value, str) and cwd_value else state.ROOT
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
