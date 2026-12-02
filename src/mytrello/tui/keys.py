"""Display names of Textual keys for the command panel and the command line."""

KEY_SEPARATOR = "+"
MODIFIER_NAMES = {"shift": "Shift", "alt": "Alt", "ctrl": "Ctrl"}
KEY_NAMES = {
    "left": "←",
    "right": "→",
    "up": "↑",
    "down": "↓",
    "home": "Home",
    "end": "End",
    "enter": "Enter",
    "escape": "Esc",
    "delete": "Del",
    "tab": "Tab",
    "pageup": "PgUp",
    "pagedown": "PgDn",
    "slash": "/",
    "question_mark": "?",
    "full_stop": ".",
}
SHOUTED_MODIFIERS = frozenset({"ctrl"})


def display_key(key: str) -> str:
    """`shift+left` → `Shift+←`, `f5` → `F5`, `ctrl+p` → `Ctrl+P`, `n` → `n`."""
    *modifiers, name = key.split(KEY_SEPARATOR)
    words = [MODIFIER_NAMES.get(modifier, modifier.title()) for modifier in modifiers]
    shown = _display_name(name)
    if SHOUTED_MODIFIERS & set(modifiers):
        shown = shown.upper()
    return KEY_SEPARATOR.join([*words, shown])


def display_pair(first: str, second: str) -> str:
    """Two keys that differ in the key name only: `Shift+←→`."""
    return display_key(first) + display_key(second).rsplit(KEY_SEPARATOR, 1)[-1]


def _display_name(name: str) -> str:
    if len(name) == 1:
        return name
    return KEY_NAMES.get(name, name.title())
