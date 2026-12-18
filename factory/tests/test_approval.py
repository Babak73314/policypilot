"""When the approval label counts, and when a new head commit withdraws it."""

from __future__ import annotations

import pytest

from factory.gates import approval

LABEL = "human-approved"
HEAD = "a" * 40
OTHER = "c" * 40


def started_by(action: object, label: object = None, head: object = HEAD) -> dict[str, object]:
    event: dict[str, object] = {"action": action, "pull_request": {"head": {"sha": head}}}
    if label is not None:
        event["label"] = {"name": label} if isinstance(label, str) else label
    return event


def now(labels: list[str], head: str = HEAD) -> dict[str, object]:
    return {"head": {"sha": head}, "labels": [{"name": name} for name in labels]}


def test_the_label_counts_in_the_run_that_adding_it_started() -> None:
    approved, reason = approval.in_force(started_by("labeled", LABEL), now([LABEL]), LABEL)
    assert approved
    assert "still on it" in reason


@pytest.mark.parametrize(
    ("event", "live", "why"),
    [
        # A leftover label and an event that has nothing to do with it.
        (started_by("labeled", "documentation"), now([LABEL, "documentation"]), "not started"),
        (started_by("unlabeled", "documentation"), now([LABEL]), "not started"),
        (started_by("unlabeled", LABEL), now([LABEL]), "not started"),
        (started_by("synchronize"), now([LABEL]), "not started"),
        (started_by("opened"), now([LABEL]), "not started"),
        (started_by("reopened"), now([LABEL]), "not started"),
        (started_by("edited"), now([LABEL]), "not started"),
        (started_by(None), now([LABEL]), "not started"),
        (started_by("labeled", ["human-approved"]), now([LABEL]), "not started"),
        (started_by("labeled", {"name": 7}), now([LABEL]), "not started"),
        # A re-run of the event that added the label, after the label was withdrawn.
        (started_by("labeled", LABEL), now([]), "no longer on"),
        (started_by("labeled", LABEL), now(["documentation"]), "no longer on"),
        # A re-run after a push: the label was added to another commit.
        (started_by("labeled", LABEL), now([LABEL], OTHER), "new head commit"),
        (started_by("labeled", LABEL, None), now([LABEL]), "new head commit"),
        (started_by("labeled", LABEL, ""), {"labels": [{"name": LABEL}]}, "new head commit"),
        # What cannot be read is not an approval.
        (started_by("labeled", LABEL), None, "could not be read"),
        (started_by("labeled", LABEL), {"head": {"sha": HEAD}, "labels": "all"}, "no longer on"),
    ],
)
def test_the_label_does_not_count(
    event: dict[str, object], live: dict[str, object] | None, why: str
) -> None:
    approved, reason = approval.in_force(event, live, LABEL)
    assert not approved
    assert why in reason


def labeled(name: object, at: object) -> dict[str, object]:
    return {"event": "labeled", "label": {"name": name}, "created_at": at}


PUSHED = "2026-12-16T10:00:00Z"


@pytest.mark.parametrize(
    ("events", "head_changed_at", "stale"),
    [
        ([labeled(LABEL, "2026-12-16T09:59:59Z")], PUSHED, True),
        ([labeled(LABEL, "2026-12-16T10:00:01Z")], PUSHED, False),
        # The same second cannot be ordered: withdrawn.
        ([labeled(LABEL, PUSHED)], PUSHED, True),
        # Added, removed and added again after the push: the last addition counts.
        (
            [
                labeled(LABEL, "2026-12-16T09:00:00Z"),
                {"event": "unlabeled", "label": {"name": LABEL}, "created_at": PUSHED},
                labeled(LABEL, "2026-12-16T10:05:00Z"),
            ],
            PUSHED,
            False,
        ),
        # Another label added after the push says nothing about this one.
        (
            [labeled(LABEL, "2026-12-16T09:00:00Z"), labeled("docs", "2026-12-16T11:00:00Z")],
            PUSHED,
            True,
        ),
        # Removing it after the push is not adding it.
        (
            [
                labeled(LABEL, "2026-12-16T09:00:00Z"),
                {
                    "event": "unlabeled",
                    "label": {"name": LABEL},
                    "created_at": "2026-12-16T11:00:00Z",
                },
            ],
            PUSHED,
            True,
        ),
        # Nothing readable: withdrawn.
        ([], PUSHED, True),
        ([labeled(LABEL, "2026-12-16T10:00:01Z")], None, True),
        ([labeled(LABEL, "2026-12-16T10:00:01Z")], "today", True),
        ([labeled(LABEL, "2026-12-16T10:00:01+00:00")], PUSHED, True),
        ([labeled(LABEL, 1797415201), "labeled", None, {"event": "labeled"}], PUSHED, True),
    ],
)
def test_a_label_older_than_the_head_commit_is_stale(
    events: list[object], head_changed_at: object, stale: bool
) -> None:
    assert approval.is_stale(events, LABEL, head_changed_at) is stale


def test_reading_a_pull_requests_labels_and_head() -> None:
    assert approval.labels({"labels": [{"name": "a"}, {"name": 3}, "b", {"id": 1}]}) == ["a"]
    assert approval.labels({}) == []
    assert approval.head_sha({"head": {"sha": HEAD}}) == HEAD
    assert approval.head_sha({"head": {"sha": 7}}) is None
    assert approval.head_sha({"head": HEAD}) is None
    assert approval.head_sha(None) is None
