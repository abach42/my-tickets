"""Catalog: the registry entries of all commands of 01, 02 and 03."""

from mytrello.core.catalog.board_catalog import BOARD_COMMANDS
from mytrello.core.catalog.card_catalog import CARD_COMMANDS
from mytrello.core.catalog.lane_catalog import LANE_COMMANDS
from mytrello.core.catalog.worklog_catalog import WORKLOG_COMMANDS
from mytrello.core.registry import CommandRegistry


def build_registry() -> CommandRegistry:
    """The registry with every command of the core."""
    return CommandRegistry(
        (*CARD_COMMANDS, *WORKLOG_COMMANDS, *LANE_COMMANDS, *BOARD_COMMANDS)
    )
