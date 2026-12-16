"""Plain data shared by the gates."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Op = Literal["added", "modified", "removed"]
Kind = Literal["file", "symlink", "submodule"]
Status = Literal["pass", "fail", "skipped"]


@dataclass(frozen=True)
class Change:
    """One changed file. A rename is two changes: the old path removed, the new one added.

    `kind` is what the path is in git: an ordinary file, a symbolic link or a submodule
    link. The gates read ordinary files; the other two need a person."""

    path: str
    op: Op
    kind: Kind = "file"


@dataclass(frozen=True)
class Commit:
    sha: str
    changes: tuple[Change, ...]


@dataclass(frozen=True)
class History:
    """The commits of a change, oldest first. `problem` is set when they cannot be trusted
    to be complete (a merge commit, or more commits than the source can list)."""

    commits: tuple[Commit, ...]
    problem: str | None = None


@dataclass(frozen=True)
class GateResult:
    gate: str
    status: Status
    summary: str
    details: tuple[str, ...] = ()
    data: dict[str, object] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        return {
            "gate": self.gate,
            "status": self.status,
            "summary": self.summary,
            "details": list(self.details),
            "data": self.data,
        }
