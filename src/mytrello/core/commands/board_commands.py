"""Board-level commands: init, description, view width, duplicate ids (01, 04 §4.4)."""

from collections import defaultdict
from dataclasses import dataclass
from typing import override

from mytrello.core.pipeline import WriteCommand, WriteContext
from mytrello.core.staging import CardStager, stage_board
from mytrello.domain.card import Card
from mytrello.domain.card_id import CardId
from mytrello.domain.lane import DEFAULT_MEANINGS, FIXED_LANES, is_fixed_lane
from mytrello.domain.names import name_key, validate_lane_name
from mytrello.domain.settings import validate_min_column_width
from mytrello.storage.changeset import MakeDirectory, WriteDocument
from mytrello.storage.lane_document import LaneDocument
from mytrello.storage.yaml_store import YamlDocument


@dataclass(frozen=True)
class InitBoard(WriteCommand):
    """Command: creates what is missing of a board; never overwrites anything."""

    lanes: tuple[str, ...] = ()

    @override
    def _validate(self) -> None:
        for lane in self.lanes:
            validate_lane_name(lane)

    @override
    def _apply(self, context: WriteContext) -> None:
        layout = context.services.board.layout
        if not layout.root.is_dir():
            context.changes.add(MakeDirectory(layout.root))
        lanes = [lane for lane in self.lanes if not is_fixed_lane(lane)]
        existing = self._existing_lanes(context)
        for lane in [*lanes, *FIXED_LANES]:
            if name_key(lane) not in existing:
                context.changes.add(MakeDirectory(layout.lane_directory(lane)))
        self._stage_fixed_meanings(context)
        self._stage_board_file(context, lanes)
        summary = f"board ready at {layout.root}"
        if not context.changes.operations:
            summary = f"board at {layout.root} already complete"
        context.changes.describe(summary)

    @staticmethod
    def _existing_lanes(context: WriteContext) -> set[str]:
        if not context.services.board.layout.root.is_dir():
            return set()
        directories = context.services.board.directories()
        return {name_key(path.name) for path in directories}

    @staticmethod
    def _stage_fixed_meanings(context: WriteContext) -> None:
        layout = context.services.board.layout
        for lane in FIXED_LANES:
            path = layout.lane_file(layout.lane_directory(lane))
            if path.exists():
                continue
            document = LaneDocument(YamlDocument())
            document.set_meaning(DEFAULT_MEANINGS[lane])
            context.changes.add(WriteDocument(path, document.document))

    @staticmethod
    def _stage_board_file(context: WriteContext, lanes: list[str]) -> None:
        board = context.services.board
        configured = list(board.settings().lanes)
        listed = {name_key(lane) for lane in configured}
        missing = [lane for lane in lanes if name_key(lane) not in listed]
        if board.layout.board_file.exists() and not missing:
            return
        document = board.board_document()
        document.set_lanes([*configured, *missing])
        stage_board(context, document)


@dataclass(frozen=True)
class EditBoardDescription(WriteCommand):
    """Command: replaces the board description printed by `mt context`."""

    text: str

    @override
    def _apply(self, context: WriteContext) -> None:
        document = context.services.board.board_document()
        document.set_description(self.text)
        stage_board(context, document)
        context.changes.describe("board description updated")


@dataclass(frozen=True)
class SetMinColumnWidth(WriteCommand):
    """Command: sets the minimum lane width of the board view (at least 16)."""

    width: int

    @override
    def _validate(self) -> None:
        validate_min_column_width(self.width)

    @override
    def _apply(self, context: WriteContext) -> None:
        document = context.services.board.board_document()
        document.set_min_column_width(self.width)
        stage_board(context, document)
        context.changes.describe(f"minimum column width {self.width}")


@dataclass(frozen=True)
class FixDuplicateIds(WriteCommand):
    """Command: gives every newer card of a duplicate id a new id (04 §4.4)."""

    @override
    def _apply(self, context: WriteContext) -> None:
        cards = [card for card in context.services.cards.all_cards() if card.id]
        taken = {card.id for card in cards if card.id}
        newer = [card for group in _by_id(cards).values() for card in _newer(group)]
        for card in newer:
            new_id = context.services.ids.new_id(taken)
            taken.add(new_id)
            document = context.services.cards.document(card)
            document.set_id(new_id)
            CardStager(context).stage(document, card, card.path)
        context.changes.describe(f"{len(newer)} duplicate ids replaced")


def _by_id(cards: list[Card]) -> dict[CardId | None, list[Card]]:
    groups: dict[CardId | None, list[Card]] = defaultdict(list)
    for card in cards:
        groups[card.id].append(card)
    return groups


def _newer(group: list[Card]) -> list[Card]:
    oldest_first = sorted(group, key=lambda card: (str(card.created), card.title))
    return oldest_first[1:]
