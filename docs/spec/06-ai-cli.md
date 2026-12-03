# 06 — CLI `mt`

The CLI is designed for the AI (terse, token-cheap), but a human may use it as well — in a
shell, a script or a shortcut. The human's main surface is the TUI.
The AI may read and edit the YAML files directly, but the CLI makes the common operations cheap in
tokens and safe (validation, ids, ranks, entry numbers, timestamps are handled by the tool).

## 6.1 Design rules

- Plain text, no colors, no padding, no box drawing. One record per line.
- Cards are addressed by `id`. A title is also accepted if it matches exactly one card.
- Lanes are addressed by display name or directory name, case-insensitive.
- Worklog entries are addressed by their number `no`.
- Every write command prints exactly one confirmation line, e.g. `OK K7Q2 moved Backlog -> In Progress`.
- Errors print one line starting with `ERR:` to stderr and exit with code 1; nothing goes to stdout.
  Usage errors (missing or unknown arguments) are errors like any other (D-44).
- A call that runs several registry commands (`mt label K7Q2 +bug -review`) still prints one
  confirmation line: the one of its last write, which shows the resulting labels.
- The global options `--board <path>` and `--ai` may stand anywhere on the command line.
- Long texts are passed via stdin with `-` as the text argument.
- `mt help` lists all commands in ≤ 30 lines; `mt help <command>` shows one command.

## 6.2 Read commands

```
mt context                     # board description, lanes with meanings, labels, AI rules — for priming
mt board                       # all lanes and cards, one card per line
  # Backlog
  K7Q2 ! Fix login timeout | bug,review | ai:1
  P3XA Update the user documentation for release 4.2 | idea
  # Pending
  M8RT Offer from vendor |
mt board --lane Backlog        # one lane; also --label <name>, --urgent
mt card K7Q2                   # card as YAML, with "lane:" and "title:" added at the top
mt card K7Q2 --tail 5          # same, worklog limited to the last 5 entries
mt lane "In Progress"          # lane meaning + its cards
mt tasks                       # all open AI tasks: card id, entry no, first line of the task
  K7Q2 2 Find where the cookie expiry is set and propose a fix.
mt check                       # problems: unparsable files, duplicates, undefined labels
mt ui                          # not a read command: opens the board in the TUI (human surface, 05)
```

Cards are listed in display order (urgent first, then rank; `Done`: newest first, last 20 unless `--all`).
Line format of `mt board`: `<id> [!] <title> | <labels comma-separated>[ | ai:<open tasks>][ ?<questions waiting for the human>]`.
A card whose file does not parse is listed as `???? <title> | | broken, see mt check`. When `Done` is cut
to 20 cards, a last line `+<n> more, use --all` follows.

Output of the other read commands (D-44):

```
mt context
  actor: ai
  board: D:\boards\work
  # Description
  <board description>
  # Lanes
  ## Backlog (ai: act)                 # lane autonomy, 07 §7.5
  <lane meaning>
  ...
  # Labels
  bug: red
  # AI rules
  1. Read the lane meaning before working on a card; ...
mt lane Pending [--all]
  # Pending
  <lane meaning>
  ## Cards
  M8RT Offer from vendor |
mt check
  <path>:<line>:<column>: <problem>      # one line per problem; "OK no problems" if there are none
mt help
  mt new <title> --lane <lane> [--label <labels>] [--urgent] [--top] [--desc <description>]  # Create a card ...
```

## 6.3 Write commands

```
mt new "Fix login timeout" --lane Backlog [--label bug] [--urgent] [--top] [--desc -]
mt rename K7Q2 "New title"
mt move K7Q2 "In Progress" [--top]
mt rank K7Q2 up|down|top|bottom
mt label K7Q2 +bug -review
mt urgent K7Q2 on|off
mt desc K7Q2 -                 # replace description from stdin
mt note K7Q2 "text"
mt ask K7Q2 "text"             # comment to the AI, same logic as "Ask AI" in the TUI; human only
mt reply K7Q2 2 "text" --close|--reject|--ask   # AI answer to entry 2; ai only
mt task-state K7Q2 2 open|question|done|rejected
mt lane-meaning "In Progress" -
mt init [<path>] [--lanes "..."]
```

Not in the CLI: deleting cards and lanes (TUI only, with confirmation).

## 6.4 Actor

- Every worklog entry records its actor in `by`.
- The TUI always writes as `human`.
- The CLI writes as **`human` by default**. It writes as `ai` only if `MT_ACTOR=ai` is set
  (or `--ai` is given).
- Setup: nothing for the human. The AI's environment (agent config, wrapper script) sets `MT_ACTOR=ai` once.
- `ask` requires actor `human`, `reply` requires actor `ai`; otherwise the command fails with `ERR:`.
- `mt context` prints the current actor in its first line (`actor: ai`), so the AI notices a missing setup.

## 6.4a Co-pilot commands

`mt screen`, `mt propose`, `mt proposals`, `mt act`, `mt watch`, `mt say` — see
[07-ai-copilot.md](07-ai-copilot.md#78-cli-commands-for-the-co-pilot). Lane autonomy (07 §7.5) applies
to all write commands with actor `ai`; every AI write is recorded for undo (07 §7.6).

## 6.5 AI rules

Printed by `mt context`:

1. Read the lane meaning before working on a card; act according to it. The lane is the card's state.
2. You may create cards and move cards between all lanes, including `Pending` and `Done`.
3. Never delete cards or lanes. Never rewrite or remove existing worklog entries.
4. Answer AI tasks with `mt reply` and `--close`, `--reject`, or `--ask` if you need a decision from the human.
   Read the whole thread (`re` references) before answering a follow-up.
5. Document what you did as a `note` on the card.
6. Never use `_` in titles.
7. Prefer the CLI. If you edit a file directly, keep it valid YAML and follow the format rules
   (quoted timestamps, `|` block scalars, `worklog` last, next free `no`).
