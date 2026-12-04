# 05 — Human surface: TUI

The human's main surface is the TUI (`mt ui`), a character-based full-screen application in the
terminal. The CLI is designed for the AI but may be used by a human too (see [06-ai-cli.md](06-ai-cli.md)).

## 5.1 Operating concept

1. Start `mt ui` → the **board view** shows all lanes side by side.
2. Select a card and open it (Enter) → the **card view** shows the whole card full-screen.
3. Work inside the card (comment, ask the AI, edit, move, label ...), Esc returns to the board.

On every screen, **all commands available there are always visible** in a command panel, each with
its shortcut. Two equivalent ways to run a command:

- press its **shortcut** (shown next to it, nothing to memorize), or
- open the **command line** (Ctrl+P), type part of the name (e.g. "move", "bewegen", "ki"), pick from
  the fuzzy-filtered list.

Mouse clicks on a command in the panel also run it (optional convenience, never required).

## 5.2 Screens

| Screen | Opened by | Content |
|--------|-----------|---------|
| Board view | start | Lanes side by side, cards, status line, command panel |
| Card view | Enter on a card | Card header, description, worklog, command panel |
| Editor | a text command | Full-width multi-line editor (description, comment, AI comment, lane meaning, board description) |
| Picker | a command needing a choice | Fuzzy-searchable list (lanes, labels, AI tasks, cards) |
| Input | a command needing one line | Single-line input (title, lane name, label name) |
| Command line | Ctrl+P | Fuzzy list of all commands of the current screen |

Editor, picker, input and command line are modal overlays; Esc closes them (the editor asks before
discarding changes, Ctrl+S saves).

## 5.3 Board view

```
┌ Backlog (3) ─────────────┬ In Progress (1) ─────────┬ Review (0) ──────────────┬ Pending (1) ─────────────┬D┐
│▶! Fix login timeout      │  Write release notes     │                          │  Offer from vendor      │o│
│   bug review   ai:1      │   doc   ?1               │                          │                         │n│
│                          │                          │                          │                         │e│
│  Update the user         │                          │                          │                         │ │
│  documentation for       │                          │                          │                         │1│
│  release 4.2             │                          │                          │                         │2│
│   idea                   │                          │                          │                         │ │
└──────────────────────────┴──────────────────────────┴──────────────────────────┴─────────────────────────┴─┘
 K7Q2 · Fix login timeout · Backlog · bug, review · urgent · ai:1
─ Commands ──────────────────────────────────────────────────────────────────────────────────────────────────
 Enter    Open card            m        Move to lane…          Shift+←→   Move card to next lane
 n        New card             d        Mark done              Shift+↑↓   Move card up / down
 r        Rename card          p        Set pending            Shift+Home Move card to top
 l        Labels…              u        Urgent on / off        Shift+End  Move card to bottom
 x        Delete card          /        Search cards…          t          Open AI tasks / questions
 f        Filter by label…     Esc      Clear filter           Ctrl+P     Command line
 Alt+n    New lane             Alt+r    Rename lane            Alt+←→     Move lane left / right
 Alt+m    Edit lane meaning    Alt+c    Collapse / expand lane Alt+x      Delete lane
 g        Edit labels (board)  b        Edit board description w          Minimum column width
 F5       Reload               k        Check board            q          Quit
 ?        Comment to AI        Tab      Accept AI proposal     Del        Reject AI proposal
 .        Next AI proposal     z        Undo last AI action    Alt+a      Lane AI autonomy…
```

- Cards in display order (urgent first, then rank — see [02-card.md](02-card.md#25-manual-order-rank)).
  Each card shows: selection marker `▶`, urgent marker `!`, title, labels (in label color),
  `ai:<n>` open AI comments, `?<n>` questions from the AI waiting for the human.
- Titles **wrap** instead of being truncated (up to 3 lines, then `…`).
- Each lane scrolls vertically on its own. Arrow keys move the selection.
- Status line: selected card's id, title, lane, labels, urgent, AI counters.
- The board reloads automatically when files change on disk.
- With the AI co-pilot active: AI cursor `◆`, ghost proposals and an activity line above the command
  panel, see [07-ai-copilot.md](07-ai-copilot.md). The `Tab`, `Del`, `.`, `z` rows are shown only
  while a co-pilot feature is in use (live session or undo entries).

### Width and horizontal scrolling

Reference screen (measured 2026-12-02): Full HD portrait, 1080 × 1920 px, 100 % scaling,
Windows Terminal with the taskbar on the left → about **110 columns × 95 rows** (~9 px per character).

| Expanded lanes (+ Done collapsed) | Width per lane |
|-----------------------------------|----------------|
| 3 | 34 |
| 4 | 25 |
| 5 | 20 |
| 6 | does not fit → horizontal scrolling |

- Expanded lanes **share the available width evenly** but never get narrower than
  `view.min_column_width` from `.board.yaml` (default 20, minimum 16).
- **Collapsed lanes** are a 3-character strip showing the lane name vertically and the card count
  (`view.collapsed`). Selecting a collapsed lane with the arrow keys expands it temporarily.
- `Done` is collapsed by default. Expanded, it shows the **20 most recent** cards, newest on top
  (by `updated`); older ones are found with *Search cards*.
- If the lanes do not fit at minimum width, the board **scrolls horizontally, following the selection**.
  Hidden lanes are indicated at the edges: `◀ 2` / `3 ▶`.
- The command panel adapts its number of columns to the width (3 columns at 110).
- Details (D-48): a collapsed strip shows the lane name and count vertically; the hidden-lane
  indicators `◀ n` / `n ▶` sit in the bottom border. After *Move left / right* and *Move to lane…* the
  selection follows the card; otherwise it stays on its card, or on the same position if the card left
  the lane. *Search cards* selects the chosen card, or opens it if it is not shown (older `Done` card,
  filter). *Open AI tasks / questions* opens the chosen card. Deletions ask for confirmation after
  their parameters are chosen. A deleted card can be restored with *Card: Restore deleted…*
  (command line only; picker over the deleted cards, newest first; the restored card is selected,
  D-56). The board is re-read when a file under the board root changes (polled
  once per second, `.mt/` ignored).

## 5.4 Card view

The card in full ("in der Totalen"): everything on one scrollable page, command panel at the bottom.

```
 Fix login timeout                                                         K7Q2 · Backlog · ! urgent
 bug  review
═════════════════════════════════════════════════════════════════════════════════════════════════════════════
 Description
 Users are logged out after 5 minutes although the timeout is set to 30.
═════════════════════════════════════════════════════════════════════════════════════════════════════════════
 Worklog (4)

┌ #1 · 2026-12-02 10:20 · Comment ────────────────────────────────────────────────────────────────────────────┐
│ Reproduced on the test system. Session cookie expiry is 300 s.                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

┏ #2 · 2026-12-02 10:22 · You → AI ───────────────────────────────────────────────────────────────── done ━━━┓
┃ Find where the cookie expiry is set and propose a fix. Do not change code yet.                              ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

╔ #3 · 2026-12-02 10:31 · AI · answer to #2 ══════════════════════════════════════════════════════════════════╗
║ Expiry is hard-coded in session.py:41. Proposal: read it from config.timeout.                               ║
║ Should the default stay at 30 minutes?                                                                      ║
╚═════════════════════════════════════════════════════════════════════════════════════════════════════════════╝

┏ #4 · 2026-12-02 10:40 · You → AI · answer to #3 ────────────────────────────────────────────────── open ━━━┓
┃ Yes, 30 minutes. Implement it.                                                                              ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
─ Commands ──────────────────────────────────────────────────────────────────────────────────────────────────
 ?        Comment to AI        s        AI comment state…      c          Comment
 e        Edit description     r        Rename card            m          Move to lane…
 d        Mark done            p        Set pending            Shift+←→   Move card to next lane
 u        Urgent on / off      l        Labels…                x          Delete card
 f        Open file            ↑↓ PgUp/Dn Scroll              Home/End   Top / bottom
 Ctrl+P   Command line         Esc      Back to board
 Tab      Accept AI proposal   Del      Reject AI proposal     .          Next AI proposal
 z        Undo last AI action
```

### Header and description
- Title, id, lane, urgent marker, labels in label color.
- Description rendered as Markdown.

### Worklog
- **Flat and chronological, one entry below the other, never indented.**
- **Every entry is its own framed block** with a blank line between blocks. The frame style and color
  identify the kind of entry at a glance:

| Entry | Header text | Frame | Color |
|-------|-------------|-------|-------|
| Comment by the human (`note`, `by: human`) | `Comment` | thin `┌─┐` | gray |
| Comment by the AI (`note`, `by: ai`) | `AI comment` | double `╔═╗` | purple, dimmed |
| Comment to the AI (`ai-task`) | `You → AI` + state at the right | heavy `┏━┓` | blue |
| AI answer (`reply`) | `AI · answer to #n` | double `╔═╗` | purple |

- The relation between entries is written in the header (`answer to #3`), not expressed by indentation.
- State colors on the right of a `You → AI` block: `open` blue, `question` yellow, `done` green, `rejected` red.
  An AI answer that asks back (its task is in state `question`) gets a yellow frame and the header suffix
  `· waiting for you`.
- The card view opens scrolled to the end of the worklog (latest entry visible). If the card has an
  entry waiting for the human (`question`), it opens scrolled to that entry instead.

### Card commands in the card view
- *Ask AI* (`?`, panel: *Comment to AI*; also in the board view on the selected card, D-58): the one
  and only command to talk to the AI, whether or not the AI has written
  anything yet. Editor → new `ai-task`, state `open`; reference to the latest AI answer and closing of
  open questions happen automatically (see [03-worklog.md](03-worklog.md#33-addressing-the-ai-human-side)).
- *AI comment state…* (`s`): picker over the card's `You → AI` entries → set `open` / `done` / `rejected`.
- *Comment* (`c`): editor → new `note`.
- All other commands as in the board view, applied to the open card.

### Details (D-49)
- Every frame uses its own line character throughout, also in the header line (`┏ … ━━ done ━━━┓`).
- No label line when the card has no labels; an empty description shows `(no description)`.
- The opening position (end of the worklog, or the entry waiting for the human) is kept while the
  terminal size changes, until the human scrolls; a new worklog entry places the window again.
- Scrolling keys are shown in the panel but are not commands (not in the command line), like the
  arrow keys of the board view. *Back to board* (Esc) is a command.
- *AI comment state…* picks the AI task (`#n · state · first line`), then the new state among the
  other two of `open` / `done` / `rejected`. The three registry commands (*Close / Reject / Reopen AI
  task*) are in the command line and ask for the task with the same picker.
- Deleting the open card returns to the board view. The card view redraws when files change on disk.

## 5.5 Command line (Ctrl+P)

- Lists all commands of the current screen with their shortcut; typing filters fuzzily by name,
  aliases and description. Enter runs the command.
- Commands are named in English; aliases include German words (e.g. *Mark done*: done, erledigt, fertig;
  *Ask AI*: ai, ki, frage, comment, kommentar).
- Every command in the panel is in the command line — both are generated from the command registry
  ([04-architecture.md](04-architecture.md)). The command line additionally lists the registry commands
  that the panel offers only through a composite key (*Add / Remove label* behind `l`, *Mark / Clear
  urgent* behind `u`, the four label commands behind `g`) and commands without a shortcut
  (*Board: Fix duplicate ids*) (D-46).

## 5.6 Editing text

All editing happens inside the TUI.

- **Single-line input** (title, lane name, label name): input overlay, Enter confirm, Esc cancel.
- **Multi-line text:** full-width editor (Textual `TextArea`) with Markdown syntax highlighting,
  soft wrap, Ctrl+S save, Esc cancel (asks if changed).
- **Worklog comments** (*Comment*, *Comment to AI*): the same editor, but small (10 lines) and docked
  at the bottom over the command panel; the view above stays visible and undimmed, so the human
  sees the card and the latest worklog entries while writing. Ctrl+Enter saves (Windows Terminal
  sends it as Ctrl+J, bound too), Esc cancels (D-59).
- Shortcuts of the board/card view are inactive while an overlay has focus.
