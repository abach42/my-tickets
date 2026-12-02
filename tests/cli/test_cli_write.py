from pathlib import Path

from helpers import raw
from mt_runner import Mt

CARD = Path("Backlog") / "Login.yaml"


def test_new_prints_one_confirmation_line(mt: Mt) -> None:
    assert mt.ok("new", "Login", "--lane", "Backlog") == ["OK T001 created in Backlog"]


def test_new_takes_labels_urgency_top_and_description(mt: Mt, root: Path) -> None:
    mt.ok("new", "Other", "--lane", "Backlog")

    mt.ok(
        "new",
        "Login",
        "--lane",
        "backlog",
        "--label",
        "bug,review",
        "--urgent",
        "--top",
        "--desc",
        "-",
        stdin="Logged out after 5 minutes.\nTimeout is 30.\n",
    )

    text = raw(root / CARD)
    assert "labels: [bug, review]\nurgent: true\n" in text
    assert "description: |\n  Logged out after 5 minutes.\n  Timeout is 30.\n" in text


def test_rename_and_move_address_the_card_by_id(mt: Mt, root: Path) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")

    mt.ok("rename", "t001", "Login timeout")
    lines = mt.ok("move", "T001", "in_progress")

    assert lines == ["OK T001 moved Backlog -> In Progress"]
    assert (root / "In_Progress" / "Login_timeout.yaml").is_file()


def test_rank_moves_the_card_within_its_lane(mt: Mt) -> None:
    mt.ok("new", "First", "--lane", "Backlog")
    mt.ok("new", "Second", "--lane", "Backlog")

    mt.ok("rank", "Second", "top")

    assert mt.ok("board", "--lane", "Backlog")[1:] == ["T002 Second |", "T001 First |"]


def test_urgent_on_and_off(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")

    on = mt.ok("urgent", "T001", "on")
    off = mt.ok("urgent", "T001", "off")

    assert (on, off) == (["OK T001 urgent"], ["OK T001 not urgent"])


def test_label_adds_and_removes_with_one_confirmation_line(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog", "--label", "review")

    lines = mt.ok("label", "T001", "+bug", "-review")

    assert lines == ["OK T001 labels: bug"]


def test_label_without_sign_fails_without_writing(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")

    result = mt("label", "T001", "+bug", "review")

    assert (result.code, result.out) == (1, "")
    assert result.err.startswith("ERR: label: use one of +, -, not 'r'")
    assert mt.ok("board", "--lane", "Backlog")[1] == "T001 Login |"


def test_global_options_may_follow_the_command(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog", "--label", "bug")

    result = mt("label", "T001", "-bug", "--ai", "--board", str(mt.cwd))

    assert result.lines == ["OK T001 labels: -"]


def test_desc_reads_the_text_from_stdin(mt: Mt, root: Path) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")

    mt.ok("desc", "T001", "-", stdin="Line: one\n# two\n")

    assert "description: |\n  Line: one\n  # two\n" in raw(root / CARD)


def test_note_is_written_by_the_acting_actor(mt: Mt, root: Path) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")
    mt.environment["MT_ACTOR"] = "ai"

    assert mt.ok("note", "T001", "Checked") == ["OK T001 note #1 added"]
    assert "    by: ai\n    type: note\n" in raw(root / CARD)


def test_ask_is_refused_for_the_ai(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")

    result = mt("--ai", "ask", "T001", "Do it")

    assert (result.code, result.out) == (1, "")
    assert result.err == "ERR: Card: Ask AI is not allowed for actor ai\n"


def test_reply_closes_the_ai_task(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")
    mt.ok("ask", "T001", "Fix it")

    lines = mt.ok("--ai", "reply", "T001", "1", "Fixed", "--close")

    assert lines == ["OK T001 reply #2 to #1, done"]
    assert mt.ok("tasks") == []


def test_reply_is_refused_for_the_human(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")
    mt.ok("ask", "T001", "Fix it")

    result = mt("reply", "T001", "1", "Fixed", "--reject")

    assert result.err == "ERR: Card: Reply is not allowed for actor human\n"


def test_task_state_sets_the_state(mt: Mt) -> None:
    mt.ok("new", "Login", "--lane", "Backlog")
    mt.ok("ask", "T001", "Fix it")

    assert mt.ok("task-state", "T001", "1", "rejected") == [
        "OK T001 AI task #1 rejected"
    ]


def test_lane_meaning_reads_the_text_from_stdin(mt: Mt) -> None:
    mt.ok("lane-meaning", "In Progress", "-", stdin="Active work.\n")

    assert mt.ok("lane", "In Progress")[1] == "Active work."


def test_init_creates_a_board_in_the_given_directory(mt: Mt, tmp_path: Path) -> None:
    mt.cwd = tmp_path

    lines = mt.ok("init", "second", "--lanes", "Ideas")

    assert lines == [f"OK board ready at {tmp_path / 'second'}"]
    assert (tmp_path / "second" / "Ideas").is_dir()


def test_init_on_a_complete_board_changes_nothing(mt: Mt, root: Path) -> None:
    assert mt.ok("init") == [f"OK board at {root} already complete"]
