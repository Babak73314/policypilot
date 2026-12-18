"""When the approval label counts, and when a change of the head commit withdraws it.

A person approves the commit they reviewed. The label itself cannot say which commit
that was, so two rules tie it to one:

- The label counts only in the run that was started by adding that very label, only
  while the label is still on the pull request, and only while the pull request's head
  is still the commit the label was added to. A run started by a push, by another label
  or by a re-run after the head moved never counts it.
- When the head changes, the label is removed, unless it was added after that change.

Both rules read the pull request's live state; the event that started a run can be old.
A read is true at the moment it is made, not afterwards. The pull request job reads the
label once, before anything of the pull request runs, and judges with that answer; a
label withdrawn after that read is not seen by that job, but the withdrawal starts a run
of its own (`unlabeled`), which never counts the label, and the anchor reads the label
again when its gates are done. The record tool takes the newest run of each workflow.

The reset reads the events, looks once more, and then removes the label by name. A
person who adds the label again between that last look and the removal loses that
addition too: the API removes a label by name, not one particular addition. The reset
reads the events once more after removing it and fails, so that its workflow shows red,
when it sees such an addition and the label gone; a person then adds it again. It tells
the events of the two listings apart by GitHub's event id (by their whole content where
an event has none), so a new approval cannot stand in for an old event that went
missing, and it also fails when the listings cannot be reconciled: an event that cannot
be read, or one listed before and missing after.
"""

from __future__ import annotations

import json
import re
from collections import Counter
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


def _added_at(events: Sequence[object], label: str) -> list[str]:
    """The times at which `label` was added, from the well-formed events only."""
    return [
        entry["created_at"]
        for entry in events
        if isinstance(entry, Mapping)
        and entry.get("event") == "labeled"
        and isinstance(entry.get("label"), Mapping)
        and entry["label"].get("name") == label
        and isinstance(entry.get("created_at"), str)
        and _TIME.fullmatch(entry["created_at"])
    ]


def additions(events: Sequence[object], label: str) -> int:
    """How many times the events record `label` being added."""
    return len(_added_at(events, label))


def _named(entry: Mapping[str, object]) -> str | None:
    """A label event's label name, or None when it has none that is more than blanks."""
    label = entry.get("label")
    name = label.get("name") if isinstance(label, Mapping) else None
    return name if isinstance(name, str) and name.strip() else None


def unclear_additions(events: Sequence[object], label: str) -> int:
    """How many events cannot be read as what they are: an entry that is not an object,
    an id that is there but is not a whole number above zero, an addition of a label
    whose name cannot be read (no label object, or no name that is more than blanks), or
    an addition of `label` without a time in GitHub's form. Such an event cannot be
    placed before or after anything, nor told apart from an approval."""
    return sum(
        1
        for entry in events
        if not isinstance(entry, Mapping)
        # An id given in another form would make the event an anonymous one, told apart
        # by its content alone.
        or ("id" in entry and not (type(entry["id"]) is int and entry["id"] > 0))
        # An event without a readable type could be an addition of any label.
        or not isinstance(entry.get("event"), str)
        or not entry["event"].strip()
        or entry["event"] != entry["event"].strip()
        or (
            entry.get("event") == "labeled"
            and (
                _named(entry) is None
                or (
                    _named(entry) == label
                    and not (
                        isinstance(entry.get("created_at"), str)
                        and _TIME.fullmatch(entry["created_at"])
                    )
                )
            )
        )
    )


def _identity(entry: object) -> str:
    """An event's identity: GitHub's id where it has one, otherwise all of its content."""
    if isinstance(entry, Mapping):
        number = entry.get("id")
        if type(number) is int and number > 0:
            return f"id {number}"
    return "content " + json.dumps(entry, sort_keys=True, default=repr)


def _stable(entry: object) -> str:
    """What an event is, apart from its id: its type, its time and its label. GitHub
    does not change these for an existing event; a listing in which they changed under
    one id cannot be reconciled with the one before it."""
    if not isinstance(entry, Mapping):
        return json.dumps(entry, sort_keys=True, default=repr)
    return json.dumps([entry.get("event"), entry.get("created_at"), _named(entry)], default=repr)


def unreadable_listing(events: Sequence[object], label: str) -> bool:
    """Whether one listing of events cannot be read as one answer: an event that cannot
    be read (`unclear_additions`), or one id given to two entries."""
    ids = Counter(_identity(entry) for entry in events)
    return bool(unclear_additions(events, label)) or any(
        identity.startswith("id ") and count > 1 for identity, count in ids.items()
    )


def new_additions(earlier: Sequence[object], later: Sequence[object], label: str) -> int | None:
    """How many additions of `label` the later listing holds that the earlier one did
    not, telling events apart by identity, not by count. None when the two listings
    cannot be reconciled: an event of the earlier listing (counted as often as it was
    listed) is missing from the later one, an event listed again under its id is not
    the same event (another type, time or label), or the later one holds an event that
    cannot be read (`unclear_additions`). A count of events alone would let a new
    approval stand in for an old event that went missing."""
    if unclear_additions(later, label):
        return None
    # Within each listing, an id names one event: listed twice, or with two
    # descriptions, the listing is not one answer.
    for listing in (earlier, later):
        ids = Counter(_identity(entry) for entry in listing)
        if any(identity.startswith("id ") and count > 1 for identity, count in ids.items()):
            return None
    remaining = Counter(_identity(entry) for entry in earlier)
    seen: dict[str, set[str]] = {}
    for entry in earlier:
        seen.setdefault(_identity(entry), set()).add(_stable(entry))
    added = 0
    for entry in later:
        identity = _identity(entry)
        if identity in seen and _stable(entry) not in seen[identity]:
            return None
        if remaining[identity] > 0:
            remaining[identity] -= 1
        elif (
            isinstance(entry, Mapping)
            and entry.get("event") == "labeled"
            and _named(entry) == label
        ):
            added += 1
    if any(count > 0 for count in remaining.values()):
        return None
    return added


def is_stale(events: Sequence[object], label: str, head_changed_at: object) -> bool:
    """Whether the label on a pull request is older than the change of its head.

    `events` are the pull request's issue events and `head_changed_at` the time GitHub
    gives for the head change, both in GitHub's own timestamps. Anything that cannot be
    read counts as stale: withdrawing an approval is the careful side.
    """
    if not isinstance(head_changed_at, str) or not _TIME.fullmatch(head_changed_at):
        return True
    added = _added_at(events, label)
    return not added or max(added) <= head_changed_at
