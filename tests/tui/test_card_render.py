from pathlib import Path

from rich.text import Text

from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.settings import BoardSettings, LabelColor
from mytrello.domain.timestamp import Timestamp
from mytrello.domain.worklog import Entry, EntryType, TaskState, Worklog
from mytrello.tui.card_render import CardLook, render_card, title_rows

SETTINGS = BoardSettings(labels={"bug": LabelColor.RED})


def card(title: str = "Fix login timeout", **values: object) -> Card:
    return Card(title=title, lane="Backlog", path=Path("x.yaml"), **values)


def plain(lines: list[Text]) -> list[str]:
    return [line.plain for line in lines]


def test_a_selected_urgent_card_starts_with_the_selection_and_urgent_marks() -> None:
    lines = render_card(card(is_urgent=True), CardLook(25, True, SETTINGS))

    assert plain(lines)[0] == "▶! Fix login timeout".ljust(25)


def test_an_unselected_card_is_indented_by_three_columns() -> None:
    lines = render_card(card(), CardLook(25, False, SETTINGS))

    assert plain(lines) == ["   Fix login timeout".ljust(25)]


def test_long_titles_wrap_instead_of_being_cut() -> None:
    rows = title_rows("Update the user documentation for release 4.2", 22)

    assert rows == ["Update the user", "documentation for", "release 4.2"]


def test_titles_wrap_to_at_most_three_lines_ending_with_an_ellipsis() -> None:
    rows = title_rows("one two three four five six seven eight", 9)

    assert len(rows) == 3
    assert rows[-1].endswith("…")


def test_labels_are_shown_in_their_color() -> None:
    lines = render_card(card(labels=("bug",)), CardLook(25, False, SETTINGS))

    assert lines[1].plain.strip() == "bug"
    assert any(span.style == "red" for span in lines[1].spans)


def test_undefined_labels_are_gray() -> None:
    lines = render_card(card(labels=("idea",)), CardLook(25, False, SETTINGS))

    assert any(span.style == "grey58" for span in lines[1].spans)


def test_open_ai_tasks_and_questions_are_counted() -> None:
    entries = (
        task(1, TaskState.OPEN),
        task(2, TaskState.QUESTION),
        task(3, TaskState.OPEN),
    )
    lines = render_card(card(worklog=Worklog(entries)), CardLook(25, False, SETTINGS))

    assert lines[1].plain.split() == ["ai:2", "?1"]


def task(no: int, state: TaskState) -> Entry:
    at = Timestamp("2026-12-02 10:00")
    return Entry(no, at, Actor.HUMAN, EntryType.AI_TASK, "do", state)
