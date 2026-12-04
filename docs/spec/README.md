# mytrello — Specification

A minimal, local, file-based Kanban board. No server, no accounts, no database.
The file system is the single source of truth; the tool is the lens on it.

Status: **draft 1.0**. Items marked **[OPEN]** need a decision; all of them are collected in
[open-questions.md](open-questions.md). Decisions already taken are logged in [decisions.md](decisions.md).

## Documents

| File | Content |
|------|---------|
| [README.md](README.md) | Goals, non-goals, glossary (this file) |
| [01-board-and-lanes.md](01-board-and-lanes.md) | Directory layout, lanes, fixed lanes, lane meaning, board file, init |
| [02-card.md](02-card.md) | Card file, title ↔ file name, labels, urgent flag, manual order |
| [03-worklog.md](03-worklog.md) | Worklog entries, AI tasks, extraction by external programs |
| [04-architecture.md](04-architecture.md) | Core, command registry, file format rules, file handling, tech stack |
| [05-human-tui.md](05-human-tui.md) | Human surface: TUI — board view, card view, always-visible commands with shortcuts, command line |
| [06-ai-cli.md](06-ai-cli.md) | CLI `mt`: designed for the AI, usable by a human; actor, AI rules |
| [07-ai-copilot.md](07-ai-copilot.md) | Optional: AI works visibly inside the TUI — shared focus, ghost proposals, lane autonomy, undo, comment to the AI |
| [08-implementation-plan.md](08-implementation-plan.md) | Phases (one session each), status, handover notes |
| [09-coding-standards.md](09-coding-standards.md) | Design patterns, SOLID, guard clauses / no `else`, strict clean code, enforcement |
| [decisions.md](decisions.md) | Decision log |
| [open-questions.md](open-questions.md) | Everything still undecided |

## Goals

- Manage cards in lanes on a local Windows directory tree.
- Every piece of data is a plain-text YAML file; readable and fixable in any editor, but the
  human normally never looks at the files — the tool is the interface.
- Exactly two actors: the **human** (whoever is logged into Windows, anonymous, never logs in —
  they sit in front of the machine) and the **AI** (any AI agent).
- Two control surfaces over the same core:
  - **Human:** a character-based TUI in the terminal: board with lanes side by side like Trello;
    open a card to see and work on it in full. All available commands are always shown on screen with
    their shortcut; alternatively a command line (VS Code style, fuzzy search). Nothing to memorize.
  - **AI:** a terse, token-cheap CLI whose input and output match how an AI reads and writes text.
- The worklog of a card is the card's documentation. Instructions for the AI inside the worklog
  are explicitly marked so an external program can extract them and pass them to an AI.
- Each lane can carry a meaning, so the AI understands what it may do with cards in that lane.
- The state of a card is expressed by the lane it sits in (as in Trello), not by a status field.

## Non-goals

- No users, logins, permissions, sharing or sync. Content lies unprotected in the directory;
  file system access means read and write rights.
- No mouse-driven drag and drop, no graphical window, no web frontend.
- No attachments, checklists, due dates, reminders, follow-up dates.
- No network access of any kind in mt itself; hooks may start the user's own commands (01 §1.6, D-57).

## Glossary

| Term         | Meaning |
|--------------|---------|
| Board        | A root directory containing lanes, marked by a `.board.yaml` file. |
| Lane         | A direct subdirectory of the board. The lane a card sits in is the card's state. |
| Card         | A YAML file (`*.yaml`) inside a lane. |
| Lane meaning | Free text describing what a lane is for; read by humans and the AI. |
| Label        | Freely configurable, colored tag of a card (like Trello labels). A card may have several. |
| Urgent       | The only priority level ("sofort"). A card is either urgent or has no priority. |
| Rank         | Manual position of a card within its lane. |
| Worklog      | Chronological, append-only list of entries on a card; the card's documentation. |
| Entry        | One worklog item, numbered per card, written by `human` or `ai`. |
| AI task      | A worklog entry marked as an instruction for the AI. |
| Actor        | `human` or `ai`. The only two identities that exist. |
| Command      | One operation of the tool, defined once; shown in the TUI (panel + command line) and/or offered by the CLI. |
