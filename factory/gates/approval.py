"""When the approval label counts, and when a change of the head commit withdraws it.

A person approves the commit they reviewed. The label itself cannot say which commit
that was, so two rules tie it to one:

- The label counts only in the run that was started by adding that very label, only
  while the label is still on the pull request, and only while the pull request's head
  is still the commit the label was added to. A run started by a push, by another label
  or by a re-run after the head moved never counts it.
- When the head changes, the label is removed, unless it was added after that change.

Both rules read the pull request's live state; the event that started a run can be old.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

HEAD_CHANGES = ("opened", "reopened", "synchronize")
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def labels(pull_request: Mapping[str, object]) -> list[str]:
    raw = pull_request.get("labels")
    if not isinstance(raw, list):
        return []
    return [
        item["name"] for item in raw if isinstance(item, dict) and isinstance(item.get("name"), str)
    ]


def head_sha(pull_request: object) -> str | None:
    head = pull_request.get("head") if isinstance(pull_request, Mapping) else None
    sha = head.get("sha") if isinstance(head, Mapping) else None
    return sha if isinstance(sha, str) and sha else None


def started_by_label(event: Mapping[str, object], label: str) -> bool:
    """Whether the run was started by adding this very label."""
    changed = event.get("label")
    name = changed.get("name") if isinstance(changed, Mapping) else None
    return event.get("action") == "labeled" and name == label


def in_force(
    event: Mapping[str, object], live: Mapping[str, object] | None, label: str
) -> tuple[bool, str]:
    """Whether the approval label counts for this run, and the reason.

    `event` is what started the run; `live` is the pull request as it is now, or None
    when it could not be read (which never counts as approved).
    """
    if not started_by_label(event, label):
        return False, f"this run was not started by adding the '{label}' label"
    if live is None:
        return False, "the pull request's current state could not be read"
    if label not in labels(live):
        return False, f"the '{label}' label is no longer on the pull request"
    reviewed = head_sha(event.get("pull_request"))
    if reviewed is None or reviewed != head_sha(live):
        return False, "the pull request has a new head commit since the label was added"
    return True, f"the '{label}' label was added to this head commit and is still on it"


def is_stale(events: Sequence[object], label: str, head_changed_at: object) -> bool:
    """Whether the label on a pull request is older than the change of its head.

    `events` are the pull request's issue events and `head_changed_at` the time GitHub
    gives for the head change, both in GitHub's own timestamps. Anything that cannot be
    read counts as stale: withdrawing an approval is the careful side.
    """
    if not isinstance(head_changed_at, str) or not _TIME.fullmatch(head_changed_at):
        return True
    added = [
        entry["created_at"]
        for entry in events
        if isinstance(entry, Mapping)
        and entry.get("event") == "labeled"
        and isinstance(entry.get("label"), Mapping)
        and entry["label"].get("name") == label
        and isinstance(entry.get("created_at"), str)
        and _TIME.fullmatch(entry["created_at"])
    ]
    return not added or max(added) <= head_changed_at
