"""Fuzzy filtering of the command line and the pickers (05 §5.5)."""

from collections.abc import Callable, Sequence

WHOLE = 0
SCATTERED = 1


def fuzzy_filter[T](
    query: str, items: Sequence[T], text_of: Callable[[T], str]
) -> list[T]:
    """Items matching every word of the query; direct hits first, order kept.

    A word matches if it is part of the item text, or if its letters appear
    in the text in the same order ("mvln" matches "move to lane").
    """
    words = query.casefold().split()
    scored: list[tuple[int, int, T]] = []
    for index, item in enumerate(items):
        score = _score(words, text_of(item).casefold())
        if score is None:
            continue
        scored.append((score, index, item))
    return [item for _score_, _index, item in sorted(scored, key=_order)]


def _order[T](entry: tuple[int, int, T]) -> tuple[int, int]:
    return entry[0], entry[1]


def _score(words: Sequence[str], text: str) -> int | None:
    total = 0
    for word in words:
        score = _word_score(word, text)
        if score is None:
            return None
        total += score
    return total


def _word_score(word: str, text: str) -> int | None:
    if word in text:
        return WHOLE
    if _is_scattered_in(word, text):
        return SCATTERED
    return None


def _is_scattered_in(word: str, text: str) -> bool:
    rest = iter(text)
    return all(char in rest for char in word)
