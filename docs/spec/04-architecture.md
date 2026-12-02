# 04 — Architecture

## 4.1 Structure

```
            +-------------------------------+
            |  core                         |
            |  Board / Lane / Card / Entry  |
            |  read + write YAML            |
            |  command registry             |
            +---------------+---------------+
                            |
          +-----------------+-----------------+
          |                                   |
   +------+-------+                    +------+-------+
   |  mt (CLI)    |                    |  mt ui (TUI) |
   |  AI, scripts |                    |  human       |
   +--------------+                    +--------------+
```

- **core** knows the file format and the rules; it has no terminal I/O.
- **One command registry.** Every operation is defined once: name, aliases, shortcut, screen
  (board / card), parameters, help text, surfaces (TUI, CLI) and allowed actors.
  The TUI generates its command panel and its command line from it; the CLI generates its subcommands
  and `mt help` from it. The core logic of a command is shared; only presentation differs.
- TUI-only commands: *Delete card*, *Delete lane*, view commands (filter, collapse, search).
  CLI-only commands: `mt context`, `mt tasks`, `mt reply`.

## 4.2 File format rules (YAML)

All data files are YAML: `.board.yaml`, `.lane.yaml`, cards `*.yaml`.

- YAML **1.2** semantics (no `yes`/`no`/`on`/`off` booleans, no sexagesimal numbers).
- Dates and times are written as **quoted strings** (`"2026-12-02 10:15"`), never as YAML timestamps.
- Every free text (`description`, `meaning`, worklog `text`) is written as a **literal block scalar** (`|`),
  so line breaks, `:` and `#` in text never need quoting.
- Fixed key order (see each file's spec); unknown keys preserved.
- Comments written by hand are preserved where the library allows it (round-trip mode).
- A file that does not parse is shown with an error marker and is not written until fixed;
  `mt check` reports it with line and column.

## 4.3 File handling

- **No cache, no index file.** The board is read from disk on every CLI call; the TUI re-reads on change.
- **Atomic writes:** write to a temp file in the same directory, then replace the target.
- **Move** = rename across lane directories (same volume → atomic).
- **Encoding:** UTF-8; a BOM is accepted on read and not written.
- **Line endings:** preserved as found; new files use CRLF.
- **Concurrency:** an open TUI, the AI via CLI and hand edits may write at the same time.
  Last write wins. The TUI watches the board directory and reloads.
  Every write re-reads the file immediately before changing it, so the window for lost updates is milliseconds,
  not the time a dialog was open.

## 4.4 Errors

- Duplicate titles (case-insensitive) or duplicate ids across lanes are reported by `mt check`;
  a duplicate id is fixed by regenerating the id of the newer file (command *Board: Fix duplicate ids*, D-41).

## 4.5 Tech stack

- Language: **Python ≥ 3.12** (decided, D-07; aligned with the design pattern reference, D-37).
- Code structure and style: [09-coding-standards.md](09-coding-standards.md).
- TUI: `textual` (built-in fuzzy command palette, box-drawing rendering, `TextArea` for inline editing,
  `Markdown` widget for rendering descriptions).
- CLI: `argparse` or `typer`.
- YAML: `ruamel.yaml` (YAML 1.2, round-trip preserving key order and comments, block scalar control).
- File watching: `watchfiles` or Textual timer-based polling.
- Distribution: `uv tool install` / `pipx` → `mt.exe` launcher on PATH. Optional standalone `mt.exe` via PyInstaller.
- Tests: `pytest`, against temporary board directories.
