"""The two identities that exist: the human and the AI."""

from enum import StrEnum


class Actor(StrEnum):
    """Who performs a command and is recorded in worklog entries."""

    HUMAN = "human"
    AI = "ai"


ALL_ACTORS = frozenset(Actor)
HUMAN_ONLY = frozenset({Actor.HUMAN})
AI_ONLY = frozenset({Actor.AI})
