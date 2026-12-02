from dataclasses import replace
from pathlib import Path

from mytrello.domain.actor import Actor
from mytrello.domain.card import Card
from mytrello.domain.card_id import CardId
from mytrello.domain.settings import BoardSettings
from mytrello.domain.timestamp import Timestamp
from mytrello.domain.worklog import Entry, EntryType, TaskState, Worklog
from mytrello.tui.card_page import PageWindow, markdown_lines, render_page

AT = Timestamp("2026-12-02 10:20")
WIDTH = 80


BASE = Card(
    "Fix login timeout", "Backlog", Path("Fix_login_timeout.yaml"), CardId("K7Q2")
)


def card(**fields: object) -> Card:
    return replace(BASE, **fields)


def entries(count: int) -> Worklog:
    notes = (
        Entry(no, AT, Actor.HUMAN, EntryType.NOTE, f"Note {no}.")
        for no in range(1, count + 1)
    )
    return Worklog(tuple(notes))


def test_the_header_shows_title_id_lane_and_urgency() -> None:
    page = render_page(card(is_urgent=True), BoardSettings(), WIDTH)

    header = page.lines[0].plain
    assert header.startswith(" Fix login timeout ")
    assert header.endswith("K7Q2 · Backlog · ! urgent")


def test_labels_follow_the_header() -> None:
    page = render_page(card(labels=("bug", "review")), BoardSettings(), WIDTH)

    assert page.lines[1].plain == " bug  review"


def test_the_description_is_rendered_as_markdown() -> None:
    page = render_page(card(description="Is **bold**."), BoardSettings(), WIDTH)

    lines = [line.plain.rstrip() for line in page.lines]
    assert lines[1:4] == ["═" * WIDTH, " Description", " Is bold."]


def test_a_missing_description_is_said_so() -> None:
    page = render_page(card(), BoardSettings(), WIDTH)

    assert page.lines[3].plain == " (no description)"


def test_the_worklog_heading_counts_the_entries() -> None:
    page = render_page(card(worklog=entries(2)), BoardSettings(), WIDTH)

    assert " Worklog (2)" in [line.plain for line in page.lines]


def test_the_page_opens_at_the_end_of_the_worklog() -> None:
    page = render_page(card(worklog=entries(5)), BoardSettings(), WIDTH)

    window = page.opening(10)

    assert window.offset == len(page.lines) - 10


def test_the_page_opens_at_the_entry_waiting_for_the_human() -> None:
    question = Entry(
        1, AT, Actor.HUMAN, EntryType.AI_TASK, "Do it.", TaskState.QUESTION
    )
    answer = Entry(2, AT, Actor.AI, EntryType.REPLY, "Which one?", re=1)
    worklog = Worklog((question, answer, *entries(5).entries[2:]))
    page = render_page(card(worklog=worklog), BoardSettings(), WIDTH)

    window = page.opening(5)

    assert page.lines[window.offset].plain.startswith("╔ #2 ")


def test_a_short_page_opens_at_the_top() -> None:
    page = render_page(card(), BoardSettings(), WIDTH)

    assert page.opening(50).offset == 0


def test_the_window_stays_inside_the_page() -> None:
    window = PageWindow(0, 10, 25)

    assert window.by(-3).offset == 0
    assert window.by(100).offset == 15


def test_page_down_keeps_one_line_visible() -> None:
    window = PageWindow(0, 10, 100)

    assert window.by(window.page_step).offset == 9


def test_markdown_lines_fit_the_width() -> None:
    lines = markdown_lines("word " * 40, 30)

    assert all(line.cell_len <= 30 for line in lines)
    assert len(lines) > 1
