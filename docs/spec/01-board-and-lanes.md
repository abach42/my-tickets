# 01 — Board and lanes

## 1.1 Directory layout

```
<board-root>\
  .board.yaml               board settings (marks the directory as a board)
  Backlog\
    .lane.yaml              lane meaning                                   [optional]
    Fix_login_timeout.yaml  card "Fix login timeout"
  In_Progress\
    .lane.yaml
    Write_release_notes.yaml
  Pending\                  fixed lane (see 1.3)
  Done\                     fixed lane (see 1.3)
  .mt\                      tool data: AI undo store, live TUI session (see 07)
```

- Every direct subdirectory of the board root is a lane.
- Lane directory names follow the same rule as card titles: `_` in the name = space in the display
  (`In_Progress` → "In Progress"). See [02-card.md](02-card.md#22-title-and-file-name).
- Names starting with `.` are never lanes or cards (`.board.yaml`, `.lane.yaml`, `.git`, ...).
- Nested subdirectories inside a lane are ignored; `mt check` reports them.
- Files in a lane that are not `*.yaml` are ignored.

## 1.2 Lane order

Lanes are displayed **side by side**, left to right, in the order given by `lanes:` in `.board.yaml`.
Lanes that exist on disk but are missing from the list are appended alphabetically.
`Pending` and `Done` are always the last two lanes, in that order, regardless of the list.

## 1.3 Fixed lanes

| Directory | Display | Semantics |
|-----------|---------|-----------|
| `Pending` | Pending | Follow-up ("Wiedervorlage"): the card waits for an action of a person **outside** the user's own sphere of influence. No waiting-for person, no follow-up date — cards may sit there indefinitely. |
| `Done`    | Done    | The card is finished ("Erledigt"). Final lane. |

- Both are created by `init` and are always present. If one is missing on disk, the tool recreates it.
- They cannot be renamed or deleted through the tool.
- Their meaning text is predefined (written to their `.lane.yaml` at `init`) and may be extended by the user.

Default meanings:

```
Pending: Waiting for an action of a person outside the user's sphere of influence.
         Nothing can be done here until that person acts.
Done:    Finished. Do not work on these cards any more unless asked to.
```

## 1.4 Lane meaning (`.lane.yaml`)

Optional file in each lane directory. The meaning is the lane's contract for the AI —
what the lane is for and what may be done with its cards.

```yaml
meaning: |
  Cards the human is actively working on. The AI documents progress in the worklog
  and proposes next steps.
ai: propose                 # AI autonomy in this lane: act | propose | none (default act), see 07 §7.5
```

- Unknown keys are preserved.
- Shown in the TUI (lane detail) and printed by `mt context` and `mt lane`.
- Editable via the command *Lane: Edit meaning*.

## 1.5 Lane commands

| Command | Effect |
|---------|--------|
| Lane: New | Create directory (+ `.lane.yaml`), append to `lanes:` in `.board.yaml`. |
| Lane: Rename | Rename directory and the entry in `lanes:`. Not allowed for fixed lanes. |
| Lane: Move left / right | Change position in `lanes:`. Fixed lanes stay last. |
| Lane: Collapse / Expand | Show the lane as a narrow strip, see [05-human-tui.md](05-human-tui.md#width-and-horizontal-scrolling). |
| Lane: Delete | Only if empty. Not allowed for fixed lanes. Human only. |
| Lane: Edit meaning | Edit `meaning` in `.lane.yaml`. |
| Lane: Set AI autonomy… | Set `ai` in `.lane.yaml` (act / propose / none), see [07-ai-copilot.md](07-ai-copilot.md#75-block-3--lane-autonomy). |

## 1.6 Board file (`.board.yaml`)

```yaml
description: |
  Free text: what this board is about. Printed by `mt context`.
lanes: [Backlog, In Progress]        # display order; Pending and Done are always last
labels:                              # freely configurable labels, see 02-card.md
  bug: red
  review: yellow
  idea: blue
view:
  min_column_width: 20               # lanes share the width but never get narrower, see 05
  collapsed: [Done]                  # lanes shown as narrow strips (default: Done)
hooks:                               # optional, D-57, D-58
  move:                              # started when a card moves from one lane to another
    - from: Backlog
      to: In Progress
      run: flow start                # any shell command line
  every:                             # started when `mt ui` starts, then every n minutes
    - minutes: 15
      run: flow sync
  ask:                               # started for every new comment to the AI
    - run: flow ask                  # e.g. a script that lets an AI answer it
```

Unknown keys are preserved untouched.

### Hooks

mt itself never talks to other systems; hooks let the user connect it to them.

- A **move hook** starts when a write moves a card from lane `from` to lane `to` — from any surface
  and any actor (TUI, `mt move`, `mt act`, an accepted proposal). The environment carries
  `MT_BOARD`, `MT_CARD_ID`, `MT_CARD_TITLE`, `MT_FROM`, `MT_TO`.
- A **timer hook** starts when `mt ui` starts and then every `minutes` while it runs (`MT_BOARD`
  only). Without a running TUI nothing periodic happens.
- An **ask hook** starts when a write adds a comment to the AI (`ai-task`, 03 §3.3) — `?` in the
  TUI or `mt ask`. The environment carries `MT_BOARD`, `MT_CARD_ID`, `MT_CARD_TITLE`,
  `MT_ENTRY_NO` (the new entry) and `MT_TEXT`. It lets the user bring up an AI that answers with
  `mt reply` into the same worklog (03 §3.5).
- Hooks run through the shell in the background; mt does not wait for them. Their output is
  appended to `.mt/hooks.log`. A hook that wants to report back writes to the board with `mt`.
- An invalid `hooks` section makes the board settings invalid; `mt check` reports it.

## 1.7 Finding the board

The board root is resolved in this order:

1. `--board <path>` option
2. environment variable `MT_BOARD`
3. current directory and its parents, up to the first directory containing `.board.yaml`

Exactly one board per invocation. Several boards on disk are possible (each with its own `.board.yaml`).
The TUI works on one board per start; there is no board switching inside the TUI.

## 1.8 Initialisation

```
mt init [<path>] [--lanes "Backlog,In Progress"]
```

Creates `.board.yaml`, the given lanes and the fixed lanes `Pending` and `Done` with their default
`.lane.yaml`. Existing files and directories are never overwritten. Running `init` on an existing
board only adds what is missing.
