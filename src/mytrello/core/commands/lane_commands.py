"""Lane commands (01 §1.5)."""

from dataclasses import dataclass
from typing import override

from mytrello.core.commands.rules import ensure_unique_lane
from mytrello.core.pipeline import WriteCommand, WriteContext
from mytrello.core.staging import stage_board, stage_lane_file
from mytrello.domain.errors import NotAllowedError
from mytrello.domain.lane import Autonomy, Lane, Side
from mytrello.domain.names import name_key, validate_lane_name
from mytrello.storage.changeset import (
    DeleteFile,
    MakeDirectory,
    MovePath,
    RemoveDirectory,
    WriteDocument,
)
from mytrello.storage.lane_document import LaneDocument
from mytrello.storage.layout import LANE_FILE
from mytrello.storage.yaml_store import YamlDocument


@dataclass(frozen=True)
class NewLane(WriteCommand):
    """Command: creates a lane directory with `.lane.yaml`, placed before Pending."""

    name: str
    meaning: str = ""

    @override
    def _validate(self) -> None:
        validate_lane_name(self.name)

    @override
    def _apply(self, context: WriteContext) -> None:
        board = context.services.board
        ensure_unique_lane(board, self.name)
        directory = board.layout.lane_directory(self.name)
        context.changes.add(MakeDirectory(directory))
        lane_document = LaneDocument(YamlDocument())
        lane_document.set_meaning(self.meaning)
        lane_file = board.layout.lane_file(directory)
        context.changes.add(WriteDocument(lane_file, lane_document.document))
        stage_lane_order(context, [*movable_lanes(context), self.name])
        context.changes.describe(f"lane {self.name} created")


@dataclass(frozen=True)
class RenameLane(WriteCommand):
    """Command: renames a lane directory and its entries in `.board.yaml`."""

    lane: str
    name: str

    @override
    def _validate(self) -> None:
        validate_lane_name(self.name)

    @override
    def _apply(self, context: WriteContext) -> None:
        board = context.services.board
        lane = movable_lane(context, self.lane)
        if name_key(lane.name) != name_key(self.name):
            ensure_unique_lane(board, self.name)
        target = board.layout.lane_directory(self.name)
        context.changes.add(MovePath(lane.directory, target))
        settings = board.settings()
        document = board.board_document()
        document.set_lanes(_renamed(movable_lanes(context), lane.name, self.name))
        document.set_collapsed(_renamed(settings.collapsed, lane.name, self.name))
        stage_board(context, document)
        context.changes.describe(f"lane {lane.name} renamed to {self.name}")


@dataclass(frozen=True)
class MoveLane(WriteCommand):
    """Command: moves a lane one position left or right; fixed lanes stay last."""

    lane: str
    side: Side

    @override
    def _apply(self, context: WriteContext) -> None:
        lane = movable_lane(context, self.lane)
        order = movable_lanes(context)
        index = order.index(lane.name)
        target = index + self.side
        if not 0 <= target < len(order):
            message = f"lane {lane.name} cannot move further {self.side.name.lower()}"
            raise NotAllowedError(message)
        order[index], order[target] = order[target], order[index]
        stage_lane_order(context, order)
        context.changes.describe(f"lane {lane.name} moved {self.side.name.lower()}")


@dataclass(frozen=True)
class ToggleLaneCollapse(WriteCommand):
    """Command: shows a lane as a narrow strip, or expands it again."""

    lane: str

    @override
    def _apply(self, context: WriteContext) -> None:
        board = context.services.board
        lane = board.lane(self.lane)
        settings = board.settings()
        collapsed = [
            name for name in settings.collapsed if name_key(name) != name_key(lane.name)
        ]
        state = "expanded"
        if not settings.is_collapsed(lane.name):
            collapsed.append(lane.name)
            state = "collapsed"
        document = board.board_document()
        document.set_collapsed(collapsed)
        stage_board(context, document)
        context.changes.describe(f"lane {lane.name} {state}")


@dataclass(frozen=True)
class DeleteLane(WriteCommand):
    """Command: deletes an empty lane (human only); fixed lanes cannot be deleted."""

    lane: str

    @override
    def _apply(self, context: WriteContext) -> None:
        lane = movable_lane(context, self.lane)
        contents = [path for path in lane.directory.iterdir() if path.name != LANE_FILE]
        if contents:
            raise NotAllowedError(f"lane {lane.name} is not empty")
        lane_file = context.services.board.layout.lane_file(lane.directory)
        if lane_file.exists():
            context.changes.add(DeleteFile(lane_file))
        context.changes.add(RemoveDirectory(lane.directory))
        remaining = [name for name in movable_lanes(context) if name != lane.name]
        stage_lane_order(context, remaining)
        context.changes.describe(f"lane {lane.name} deleted")


@dataclass(frozen=True)
class EditLaneMeaning(WriteCommand):
    """Command: replaces the meaning of a lane, its contract for the AI."""

    lane: str
    text: str

    @override
    def _apply(self, context: WriteContext) -> None:
        lane = context.services.board.lane(self.lane)
        document = context.services.board.lane_document(lane)
        document.set_meaning(self.text)
        stage_lane_file(context, lane, document)
        context.changes.describe(f"lane {lane.name} meaning updated")


@dataclass(frozen=True)
class SetLaneAutonomy(WriteCommand):
    """Command: sets how far the AI may go in a lane (act / propose / none)."""

    lane: str
    autonomy: Autonomy

    @override
    def _apply(self, context: WriteContext) -> None:
        lane = context.services.board.lane(self.lane)
        document = context.services.board.lane_document(lane)
        document.set_autonomy(self.autonomy)
        stage_lane_file(context, lane, document)
        context.changes.describe(f"lane {lane.name} AI autonomy {self.autonomy}")


def movable_lane(context: WriteContext, reference: str) -> Lane:
    """A lane that may be renamed, moved or deleted, i.e. not a fixed lane."""
    lane = context.services.board.lane(reference)
    if lane.is_fixed:
        raise NotAllowedError(f"{lane.name} is a fixed lane")
    return lane


def movable_lanes(context: WriteContext) -> list[str]:
    """Current display order of the lanes without the fixed lanes."""
    return [lane.name for lane in context.services.board.lanes() if not lane.is_fixed]


def stage_lane_order(context: WriteContext, order: list[str]) -> None:
    """Stage writing the lane order to `.board.yaml`."""
    document = context.services.board.board_document()
    document.set_lanes(order)
    stage_board(context, document)


def _renamed(names: tuple[str, ...] | list[str], old: str, new: str) -> list[str]:
    return [_rename_one(name, old, new) for name in names]


def _rename_one(name: str, old: str, new: str) -> str:
    if name_key(name) == name_key(old):
        return new
    return name
