import pytest

from mytrello.domain.actor import Actor
from mytrello.domain.entries import plan_ask
from mytrello.domain.errors import NotAllowedError, NotFoundError
from mytrello.domain.lane import arrange_lanes
from mytrello.domain.timestamp import Timestamp
from mytrello.domain.worklog import Entry, EntryType, TaskState, Worklog

AT = Timestamp("2026-12-02 10:20")


def note(no: int) -> Entry:
    return Entry(no, AT, Actor.HUMAN, EntryType.NOTE, "text")


def task(no: int, state: TaskState) -> Entry:
    return Entry(no, AT, Actor.HUMAN, EntryType.AI_TASK, "do it", state)


def reply(no: int, re: int) -> Entry:
    return Entry(no, AT, Actor.AI, EntryType.REPLY, "done", re=re)


def test_numbering_starts_at_one() -> None:
    assert Worklog().next_no() == 1


def test_numbers_are_never_reused() -> None:
    assert Worklog((note(1), note(5))).next_no() == 6


def test_ask_without_ai_answer_has_no_reference() -> None:
    plan = plan_ask(Worklog((note(1),)), AT, "question")

    assert plan.task.re is None
    assert plan.task.state is TaskState.OPEN
    assert plan.task.no == 2


def test_ask_refers_to_the_latest_ai_answer() -> None:
    worklog = Worklog((task(1, TaskState.DONE), reply(2, 1), reply(3, 1), note(4)))

    plan = plan_ask(worklog, AT, "follow-up")

    assert plan.task.re == 3


def test_ask_answers_all_open_questions() -> None:
    worklog = Worklog((task(1, TaskState.QUESTION), task(2, TaskState.OPEN)))

    plan = plan_ask(worklog, AT, "answer")

    assert plan.answered_questions == (1,)


def test_ask_is_written_by_the_human() -> None:
    assert plan_ask(Worklog(), AT, "text").task.by is Actor.HUMAN


def test_missing_entry_is_reported() -> None:
    with pytest.raises(NotFoundError, match="#7"):
        Worklog((note(1),)).entry(7)


def test_note_is_not_an_ai_task() -> None:
    with pytest.raises(NotAllowedError, match="not an AI task"):
        Worklog((note(1),)).ai_task(1)


def test_counters_count_tasks_by_state() -> None:
    worklog = Worklog((task(1, TaskState.OPEN), task(2, TaskState.QUESTION)))

    assert worklog.count_in(TaskState.OPEN) == 1
    assert worklog.count_in(TaskState.QUESTION) == 1


def test_lanes_follow_the_configured_order() -> None:
    order = arrange_lanes(
        ["Review", "Backlog"], ["Backlog", "Review", "Done", "Pending"]
    )

    assert order == ["Review", "Backlog", "Pending", "Done"]


def test_unlisted_lanes_are_appended_alphabetically() -> None:
    order = arrange_lanes(["Review"], ["Zeta", "alpha", "Review"])

    assert order == ["Review", "alpha", "Zeta", "Pending", "Done"]


def test_fixed_lanes_are_always_last() -> None:
    order = arrange_lanes(["Done", "Backlog", "Pending"], ["Backlog"])

    assert order == ["Backlog", "Pending", "Done"]


def test_listed_lanes_missing_on_disk_are_skipped() -> None:
    assert arrange_lanes(["Gone", "Backlog"], ["Backlog"]) == [
        "Backlog",
        "Pending",
        "Done",
    ]
