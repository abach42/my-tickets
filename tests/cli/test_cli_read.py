from pathlib import Path

from helpers import START, FixedClock
from mt_runner import Mt
from mytrello.domain.timestamp import Timestamp


def test_board_lists_every_lane_with_its_cards_in_display_order(mt: Mt) -> None:
    mt.ok("new", "Second", "--lane", "Backlog")
    mt.ok("new", "First", "--lane", "Backlog", "--urgent")
    mt.ok("new", "Working", "--lane", "In Progress")

    assert mt.ok("board") == [
        "# Backlog",
        "T002 ! First |",
        "T001 Second |",
        "# In Progress",
        "T003 Working |",
        "# Pending",
        "# Done",
    ]


def test_board_line_shows_labels_open_tasks_and_questions(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog", "--label", "bug", "--label", "review")
    mt.ok("ask", "T001", "First question")
    mt.ok("--ai", "reply", "T001", "1", "Which system?", "--ask")
    mt.ok("ask", "T001", "Test system")
    mt.ok("ask", "T001", "And another one")

    assert mt.ok("board", "--lane", "Backlog")[1] == "T001 Login | bug,review | ai:2"


def test_board_line_shows_questions_waiting_for_the_human(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")
    mt.ok("ask", "T001", "First question")
    mt.ok("--ai", "reply", "T001", "1", "Which system?", "--ask")

    assert mt.ok("board", "--lane", "Backlog")[1] == "T001 Login | ?1"


def test_board_marks_broken_card_files(mt: Mt, root: Path) -> None:
    (root / "Backlog" / "Broken.yaml").write_text("id: [", encoding="utf-8")

    assert (
        mt.ok("board", "--lane", "Backlog")[1] == "???? Broken | | broken, see mt check"
    )


def test_board_filters_by_lane_label_and_urgency(mt: Mt) -> None:
    mt.ok("new", "Plain", "--lane", "Backlog")
    mt.ok("new", "Tagged", "--lane", "Backlog", "--label", "bug")
    mt.ok("new", "Urgent", "--lane", "Backlog", "--urgent", "--label", "bug")

    lines = mt.ok("board", "--lane", "backlog", "--label", "BUG", "--urgent")

    assert lines == ["# Backlog", "T003 ! Urgent | bug"]


def test_board_shows_the_newest_20_done_cards_unless_all(
    mt: Mt, clock: FixedClock
) -> None:
    for minute in range(22):
        clock.current = Timestamp(f"2026-12-02 11:{minute:02d}")
        mt.ok("new", f"Card {minute}", "--lane", "Done")

    shown = mt.ok("board", "--lane", "Done")
    everything = mt.ok("board", "--lane", "Done", "--all")

    assert (shown[1], shown[-1], len(shown)) == (
        "T022 Card 21 |",
        "+2 more, use --all",
        22,
    )
    assert len(everything) == 23


def test_card_prints_the_file_with_lane_and_title_on_top(mt: Mt) -> None:
    mt.ok("new", "Login #1", "--lane", "In Progress", "--label", "bug")

    assert mt.ok("card", "T001") == [
        "lane: In Progress",
        "title: 'Login #1'",
        "id: T001",
        "rank: 1000",
        "labels: [bug]",
        f'created: "{START}"',
        f'updated: "{START}"',
    ]


def test_card_tail_keeps_only_the_last_worklog_entries(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")
    for text in ("one", "two", "three"):
        mt.ok("note", "T001", text)

    lines = mt.ok("card", "Login", "--tail", "1")

    assert lines[-7:] == [
        "worklog:",
        "  - no: 3",
        f'    at: "{START}"',
        "    by: human",
        "    type: note",
        "    text: |",
        "      three",
    ]
    assert len(lines) == 13


def test_card_tail_must_not_be_negative(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")

    result = mt("card", "T001", "--tail", "-1")

    assert (result.code, result.err) == (
        1,
        "ERR: tail must not be negative, found -1\n",
    )


def test_lane_prints_meaning_and_cards(mt: Mt) -> None:
    mt.ok("new", "Offer", "--lane", "Pending")

    assert mt.ok("lane", "pending") == [
        "# Pending",
        "Waiting for an action of a person outside the user's sphere of influence.",
        "Nothing can be done here until that person acts.",
        "## Cards",
        "T001 Offer |",
    ]


def test_tasks_lists_open_ai_tasks_with_their_first_line(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")
    mt.ok("new", "Docs", "--lane", "In Progress")
    mt.ok("ask", "T001", "Find the cause.\nThen propose a fix.")
    mt.ok("ask", "T002", "Write it")
    mt.ok("--ai", "reply", "T002", "1", "Done", "--close")

    assert mt.ok("tasks") == ["T001 1 Find the cause."]


def test_context_starts_with_the_actor(mt: Mt) -> None:
    mt.environment["MT_ACTOR"] = "ai"

    assert mt.ok("context")[0] == "actor: ai"


def test_context_lists_lanes_labels_and_ai_rules(mt: Mt) -> None:
    lines = mt.ok("context")

    assert {
        "## Backlog (ai: act)",
        "## Done (ai: act)",
        "bug: red",
        "# AI rules",
    } <= set(lines)
    assert lines[-1].startswith("7. Prefer the CLI.")


def test_check_reports_no_problems(mt: Mt) -> None:
    assert mt.ok("check") == ["OK no problems"]


def test_check_reports_one_line_per_problem(mt: Mt, root: Path) -> None:
    (root / "Backlog" / "nested").mkdir()

    lines = mt.ok("check")

    assert len(lines) == 1
    assert lines[0].startswith(str(root / "Backlog" / "nested"))


def test_help_lists_every_command_in_at_most_30_lines(mt: Mt) -> None:
    lines = mt.ok("help")

    words = {line.split()[1] for line in lines[1:]}
    assert len(lines) <= 30
    assert {"context", "board", "card", "lane", "tasks", "check", "reply"} <= words
    assert {"new", "label", "rank", "task-state", "lane-meaning", "init"} <= words


def test_without_a_command_help_is_shown(mt: Mt) -> None:
    assert mt.ok() == mt.ok("help")


def test_help_explains_one_command(mt: Mt) -> None:
    lines = mt.ok("help", "reply")

    assert lines[0] == "mt reply <card> <no> <text> --close|--reject|--ask"
    assert lines[-1] == "actor: ai only"


def test_help_explains_the_choices_of_a_selector_command(mt: Mt) -> None:
    lines = mt.ok("help", "rank")

    assert lines[0] == "mt rank <card> up|down|top|bottom"
    assert "up: Move the card up within its lane." in lines


def test_help_of_an_unknown_command_fails(mt: Mt) -> None:
    result = mt("help", "fly")

    assert result.code == 1
    assert result.err.startswith("ERR: unknown command 'fly'")
