from mytrello.domain.actor import Actor
from mytrello.domain.timestamp import Timestamp
from mytrello.domain.worklog import Entry, EntryType, TaskState, Worklog
from mytrello.tui.frames import wrap_text
from mytrello.tui.worklog_render import render_worklog, waiting_entry

AT = Timestamp("2026-12-02 10:20")
WIDTH = 60


def note(no: int, by: Actor, text: str = "Text.") -> Entry:
    return Entry(no, AT, by, EntryType.NOTE, text)


def task(no: int, state: TaskState, re: int | None = None) -> Entry:
    return Entry(no, AT, Actor.HUMAN, EntryType.AI_TASK, "Do it.", state, re)


def reply(no: int, re: int) -> Entry:
    return Entry(no, AT, Actor.AI, EntryType.REPLY, "Done so.", re=re)


def plain(entries: tuple[Entry, ...], width: int = WIDTH) -> list[str]:
    return [line.plain for line in render_worklog(Worklog(entries), width).lines]


def test_a_human_comment_is_a_thin_frame() -> None:
    lines = plain((note(1, Actor.HUMAN),))

    assert lines[1].startswith("┌ #1 · 2026-12-02 10:20 · Comment ─")
    assert lines[1].endswith("┐")
    assert lines[2] == "│ Text." + " " * 52 + "│"
    assert lines[3] == "└" + "─" * 58 + "┘"


def test_an_ai_comment_is_a_double_frame() -> None:
    lines = plain((note(1, Actor.AI),))

    assert lines[1].startswith("╔ #1 · 2026-12-02 10:20 · AI comment ═")


def test_a_comment_to_the_ai_is_a_heavy_frame_with_its_state_on_the_right() -> None:
    lines = plain((task(1, TaskState.DONE),))

    assert lines[1].startswith("┏ #1 · 2026-12-02 10:20 · You → AI ━")
    assert lines[1].endswith(" done ━━━┓")


def test_an_ai_answer_names_the_task_it_answers() -> None:
    lines = plain((task(1, TaskState.DONE), reply(2, 1)))

    assert lines[5].startswith("╔ #2 · 2026-12-02 10:20 · AI · answer to #1 ═")


def test_an_answer_that_asks_back_waits_for_the_human() -> None:
    lines = plain((task(1, TaskState.QUESTION), reply(2, 1)), 80)

    assert "answer to #1 · waiting for you ═" in lines[5]


def test_the_state_color_of_a_question_is_yellow() -> None:
    rendered = render_worklog(Worklog((task(1, TaskState.QUESTION),)), WIDTH)

    styles = {str(span.style) for span in rendered.lines[1].spans}
    assert "yellow" in styles


def test_every_block_is_preceded_by_a_blank_line_and_never_indented() -> None:
    lines = plain((note(1, Actor.HUMAN), task(2, TaskState.OPEN, re=1)))

    assert lines[0] == ""
    assert lines[4] == ""
    assert all(len(line) == WIDTH for line in lines if line)


def test_the_start_line_of_each_block_is_known() -> None:
    rendered = render_worklog(Worklog((note(1, Actor.HUMAN), note(2, Actor.AI))), 40)

    assert rendered.starts == {1: 1, 2: 5}


def test_long_texts_wrap_and_keep_their_line_breaks() -> None:
    rows = wrap_text("one two three\n\nfour", 8)

    assert rows == ["one two", "three", "", "four"]


def test_the_waiting_entry_is_the_answer_that_asks_back() -> None:
    worklog = Worklog((task(1, TaskState.QUESTION), reply(2, 1), note(3, Actor.HUMAN)))

    assert waiting_entry(worklog) == 2


def test_nothing_waits_when_no_task_is_a_question() -> None:
    worklog = Worklog((task(1, TaskState.OPEN), reply(2, 1)))

    assert waiting_entry(worklog) is None
