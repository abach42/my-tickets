from pathlib import Path

import pytest

from helpers import START, raw
from mytrello.domain.actor import Actor
from mytrello.domain.errors import UnparsableFileError
from mytrello.domain.worklog import Entry, EntryType, TaskState
from mytrello.storage.card_document import CardDocument
from mytrello.storage.yaml_store import RuamelDocumentStore, YamlDocument

STORE = RuamelDocumentStore()


def write_card(path: Path, document: CardDocument) -> None:
    document.normalise()
    STORE.write(path, document.document)


def test_new_file_uses_crlf(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    document = CardDocument(YamlDocument())
    document.set_rank(1000)

    write_card(path, document)

    assert path.read_bytes() == b"rank: 1000\r\n"


def test_existing_lf_line_endings_are_preserved(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_bytes(b"rank: 1000\n")
    document = CardDocument(STORE.read(path))
    document.set_rank(2000)

    write_card(path, document)

    assert path.read_bytes() == b"rank: 2000\n"


def test_bom_is_accepted_and_not_written(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_bytes(b"\xef\xbb\xbfrank: 1000\r\n")
    document = CardDocument(STORE.read(path))

    write_card(path, document)

    assert path.read_bytes() == b"rank: 1000\r\n"


def test_free_text_is_a_literal_block_scalar(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    document = CardDocument(YamlDocument())
    document.set_description("Line one: with colon\n# not a comment")

    write_card(path, document)

    expected = "description: |\n  Line one: with colon\n  # not a comment\n"
    assert raw(path) == expected


def test_timestamps_are_quoted_strings(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    document = CardDocument(YamlDocument())
    document.set_created(START)

    write_card(path, document)

    assert raw(path) == 'created: "2026-12-02 10:15"\n'


def test_yaml_1_2_reads_yes_as_text(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_text("answer: yes\n", encoding="utf-8")

    assert STORE.read(path).data["answer"] == "yes"


def test_unparsable_file_reports_line_and_column(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_text("rank: 1000\nlabels: [bug\n", encoding="utf-8")

    with pytest.raises(UnparsableFileError) as caught:
        STORE.read(path)

    assert caught.value.details.location.line == 3


def test_top_level_list_is_unparsable(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_text("- a\n- b\n", encoding="utf-8")

    with pytest.raises(UnparsableFileError, match="top level must be a mapping"):
        STORE.read(path)


def test_empty_file_is_an_empty_mapping(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_bytes(b"")

    assert dict(STORE.read(path).data) == {}


def test_write_leaves_no_temporary_file(tmp_path: Path) -> None:
    write_card(tmp_path / "Card.yaml", CardDocument(YamlDocument()))

    assert [path.name for path in tmp_path.iterdir()] == ["Card.yaml"]


def test_comments_written_by_hand_are_preserved(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_text("# my note\nrank: 1000  # keep\n", encoding="utf-8")
    document = CardDocument(STORE.read(path))
    document.set_rank(2000)

    write_card(path, document)

    assert raw(path) == "# my note\nrank: 2000  # keep\n"


def test_keys_are_written_in_fixed_order_unknown_before_worklog(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    path.write_text("worklog: []\ncustom: 1\nrank: 5\nid: K7Q2\n", encoding="utf-8")
    document = CardDocument(STORE.read(path))
    document.set_labels(["bug", "review"])

    write_card(path, document)

    assert list(STORE.read(path).data) == ["id", "rank", "labels", "custom", "worklog"]


def test_labels_are_written_inline(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    document = CardDocument(YamlDocument())
    document.set_labels(["bug", "review"])

    write_card(path, document)

    assert raw(path) == "labels: [bug, review]\n"


def test_worklog_entry_is_written_in_spec_format(tmp_path: Path) -> None:
    path = tmp_path / "Card.yaml"
    document = CardDocument(YamlDocument())
    entry = Entry(4, START, Actor.HUMAN, EntryType.AI_TASK, "Do it.", TaskState.OPEN, 3)
    document.append_entry(entry)

    write_card(path, document)

    assert raw(path) == (
        "worklog:\n"
        "  - no: 4\n"
        '    at: "2026-12-02 10:15"\n'
        "    by: human\n"
        "    type: ai-task\n"
        "    state: open\n"
        "    re: 3\n"
        "    text: |\n"
        "      Do it.\n"
    )
