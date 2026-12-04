# mytrello (`mt`)

A local, file-based Kanban board for Windows. No server, no accounts, no database: lanes are
directories, cards are YAML files. Two surfaces over the same core:

- **`mt ui`**: a Textual TUI for the human, with a Trello-like board, a full card view and every
  command shown on screen with its shortcut.
- **`mt …`**: a short, token-cheap CLI made for an AI (Claude Code and others) that a human can use too.

The worklog of a card is its documentation. Comments addressed to the AI are marked in the worklog,
so an AI can pick them up and answer in the same place.

## Install

Requires Python ≥ 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv tool install --editable D:\projects\libraries\interfaces\mytrello
```

This puts `mt.exe` into `~\.local\bin`. With `--editable`, code changes take effect right away.

## Quick start

```
mt init D:\boards\work --lanes "Backlog,In Progress,Review"   # new board
cd D:\boards\work
mt ui                                                        # open the TUI
```

`mt` finds the board through `--board <path>`, then `MT_BOARD`, then the current directory and its
parents (the first one that contains `.board.yaml`).

### TUI keys (the most important ones)

| Key | Board view | Card view |
|---|---|---|
| `Enter` / `Esc` | open card | back to board |
| `n` / `m` / `d` / `p` | new card / move… / done / pending | |
| `Shift+←→` / `Shift+↑↓` | move card to next lane / up-down | |
| `c` | | comment (Ctrl+Enter saves) |
| `?` | comment to the AI | comment to the AI |
| `/`, `f` | search, filter by label | |
| `Ctrl+P` | command line (fuzzy, also German aliases) | same |
| `q` | quit | |

All commands are listed on screen, so there is nothing to memorize.

### CLI (for the AI, usable by hand)

```
mt context                 # board description, lanes + meanings, labels, AI rules
mt board [--lane X]        # one card per line
mt card K7Q2 [--tail 5]    # one card as YAML
mt new "Title" --lane Backlog [--label bug] [--urgent]
mt move K7Q2 "In Progress"
mt note K7Q2 "text"        # comment
mt ask K7Q2 "text"         # comment to the AI (human)
mt tasks                   # open comments to the AI
mt reply K7Q2 2 "text" --close|--ask|--reject   # AI answer (MT_ACTOR=ai)
mt check                   # broken files, duplicates, unknown labels
mt help                    # all commands
```

The CLI writes as `human`. An AI sets `MT_ACTOR=ai` (or passes `--ai`).

## Hooks

mt never talks to other systems itself. The `hooks` section of `.board.yaml` starts your own
commands in the background (output goes to `.mt/hooks.log`):

```yaml
hooks:
  move:                     # a card moves from one lane to another
    - {from: Backlog, to: In Progress, run: flow start}
  every:                    # when mt ui starts, then every n minutes while it runs
    - {minutes: 15, run: flow sync}
  ask:                      # a new comment to the AI (? in the TUI, mt ask)
    - {run: flow ask}
```

The hooks get the card in the environment: `MT_BOARD`, `MT_CARD_ID`, `MT_CARD_TITLE`, and also
`MT_FROM`/`MT_TO` (move) or `MT_ENTRY_NO`/`MT_TEXT` (ask).

[`hooks/`](hooks/) holds the hooks in use: [`hooks/flow`](hooks/flow/README.md) (Jira/GitLab
steps and a headless Claude that answers comments to the AI) and the board configuration that
starts them, [`hooks/incc.board.yaml`](hooks/incc.board.yaml).

## Development

```
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy
```

- Specification: [`docs/spec/README.md`](docs/spec/README.md) (chapters 01–09)
- Decisions: [`docs/spec/decisions.md`](docs/spec/decisions.md)
- Coding standards (binding): [`docs/spec/09-coding-standards.md`](docs/spec/09-coding-standards.md)
