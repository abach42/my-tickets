"""Operations of the board view that are not core commands (05 §5.3)."""

from mytrello.domain.card import Card
from mytrello.tui.actions import TuiAction
from mytrello.tui.collectors import NO_CARD
from mytrello.tui.context import ActionContext, Choice
from mytrello.tui.keys import display_key
from mytrello.tui.status_line import UNKNOWN_ID

KEY_COLUMN = 11
NO_TASKS = "No open AI tasks or questions."


async def open_card(context: ActionContext) -> None:
    """Open the selected card."""
    card = context.board.selected_card()
    if card is None:
        context.prompts.tell(NO_CARD)
        return
    context.view.open_card(card)


async def search_cards(context: ActionContext) -> None:
    """Picker over all cards, `Done` included; selects or opens the chosen one."""
    choices = [_card_choice(card) for card in context.board.snapshot.all_cards()]
    card = await context.prompts.pick("Search cards", choices)
    if card is None:
        return
    context.view.show_card(card)


async def filter_by_label(context: ActionContext) -> None:
    """Show only cards with the chosen label."""
    names = list(context.board.snapshot.settings.labels)
    for card in context.board.snapshot.all_cards():
        names.extend(label for label in card.labels if label not in names)
    label = await context.prompts.pick(
        "Filter by label", [Choice(name, name) for name in names]
    )
    if label is None:
        return
    context.view.filter_by(label)


async def clear_filter(context: ActionContext) -> None:
    """Show all cards again."""
    context.view.filter_by(None)


async def ai_tasks(context: ActionContext) -> None:
    """Picker over cards with open AI tasks or questions; opens the chosen card."""
    cards = [
        card
        for card in context.board.snapshot.all_cards()
        if card.open_tasks or card.questions
    ]
    if not cards:
        context.prompts.tell(NO_TASKS)
        return
    choices = [_task_choice(card) for card in cards]
    card = await context.prompts.pick("AI tasks and questions", choices)
    if card is None:
        return
    context.view.open_card(card)


async def reload(context: ActionContext) -> None:
    """Read the board from disk again."""
    context.view.reload()


async def quit_app(context: ActionContext) -> None:
    """Leave the TUI."""
    context.view.quit()


async def command_line(context: ActionContext) -> None:
    """All commands of the screen, fuzzy filtered by name, aliases and help."""
    choices = [_command_choice(action) for action in context.actions]
    action = await context.prompts.pick("Command", choices)
    if action is None:
        return
    await action.run(context)


def _card_choice(card: Card) -> Choice[Card]:
    label = f"{card.id or UNKNOWN_ID}  {card.title}  · {card.lane}"
    return Choice(label, card, " ".join(card.labels))


def _task_choice(card: Card) -> Choice[Card]:
    counters = f"ai:{card.open_tasks} ?{card.questions}"
    return Choice(f"{card.id or UNKNOWN_ID}  {card.title}  · {counters}", card)


def _command_choice(action: TuiAction) -> Choice[TuiAction]:
    key = ""
    if action.info.shortcut is not None:
        key = display_key(action.info.shortcut)
    label = f"{key.ljust(KEY_COLUMN)}{action.info.name}"
    return Choice(label, action, action.info.search_text)
