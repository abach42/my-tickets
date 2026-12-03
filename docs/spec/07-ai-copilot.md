# 07 — AI co-pilot in the TUI

Optional mode. Without it, everything in chapters 01–06 works unchanged.

## 7.1 Idea

Today an AI operates software either invisibly through an API/MCP, or by looking at screenshots and
clicking pixels. mytrello does neither. The AI works **inside the running TUI, visibly, next to the
human**, using three properties of this tool:

1. The screen is text → the AI reads exactly what the human sees, at almost no token cost.
2. Every action is a named command from the registry → the AI uses the same commands the human sees
   in the command panel.
3. Lanes have a meaning and an autonomy level → the AI knows what it may do where.

Five building blocks:

| # | Block | In short |
|---|-------|----------|
| 1 | Shared focus | The AI sees the current screen and what the human has selected ("this card"). |
| 2 | Ghost proposals | The AI places faint proposals where they would take effect; `Tab` accepts, `Del` rejects. |
| 3 | Lane autonomy | Per lane: the AI may act, only propose, or not touch. |
| 4 | Visible action + undo | The AI has its own cursor, every AI action is announced, undoable, interruptible. |
| 5 | Summon (`?`) | The human calls the AI to the current screen with a question or a request. |

The tool still never calls an AI (D-11). An AI runs outside (any agent that can execute shell commands)
and talks to the TUI through the CLI.

## 7.2 Session bridge (files, no server)

A running TUI opens a session in `<board-root>\.mt\session\`. The directory starts with `.`, so it is
never a lane. All exchange happens through these files; there is no socket, no server, no network.

| File | Written by | Read by | Content |
|------|-----------|---------|---------|
| `session.yaml` | TUI | CLI | `pid`, `started`, `heartbeat` (every 2 s), `ai_paused` |
| `screen.txt` | TUI | AI via `mt screen` | Current screen as plain text + focus header (7.3) |
| `proposals.yaml` | AI via `mt propose`; TUI updates `state` | both | Ghost proposals (7.4) |
| `actions.yaml` | AI via `mt act`; TUI updates `state` | both | Action queue executed by the TUI (7.6) |
| `requests.yaml` | TUI (`?`); AI via `mt say` | both | Human requests and AI answers (7.7) |

- A session is **alive** if `session.yaml` exists and `heartbeat` is younger than 10 s.
  Session commands (`screen`, `propose`, `act`, `watch`, `say`) fail with
  `ERR: no TUI session` otherwise.
- On normal exit the TUI deletes the session directory. A stale directory (dead heartbeat) is
  removed by the next TUI start.
- Only one TUI session per board. A second `mt ui` on the same board with a live session refuses
  to start.
- Writes use the same atomic replace as all other files (04 §4.3). Every list entry carries a
  unique id (`P1`, `A1`, `R1` …, counting per session), so both sides can update states without conflicts.

## 7.3 Block 1 — Shared focus

The TUI writes `screen.txt` on every visible change (debounced 200 ms).

```
view: card
board: D:\boards\work
selected_lane: Backlog
selected_card: K7Q2
open_card: K7Q2
filter: label=bug
editor: none
ai_cursor: P3XA
----
<the screen exactly as rendered, without colors, 110 × n characters>
```

- Header keys: `view` (`board` / `card`), `selected_lane`, `selected_card`, `open_card`, `filter`,
  `editor` (`none` or the command whose editor is open — the AI must not act while the human types),
  `ai_cursor`.
- Ghost proposals and the AI cursor are rendered into the text with their markers (7.4, 7.6), so the
  AI sees its own proposals as the human sees them.
- Deixis: when the human says "this card", "this lane", "the selected one", the AI resolves it via
  `selected_card` / `open_card` / `selected_lane`.

Lines are stored without trailing blanks; ghost and cursor markers as in 7.4 (D-52).
`mt screen` prints the file. `mt screen --head` prints only the header (cheapest way to know the focus).

## 7.4 Block 2 — Ghost proposals

A proposal is a registry command with arguments that is **not executed yet**, plus a reason.

```yaml
proposals:
  - id: P3
    at: "2026-12-02 14:05"
    state: pending            # pending | accepted | rejected | expired | failed
    command: "Card: Move to lane…"   # registry command name (D-51)
    card: K7Q2
    args:
      lane: Done
    reason: Last comment says the fix is deployed.
    error: ...                # only when failed or expired
```

Created with:

```
mt propose K7Q2 move Done --reason "Last comment says the fix is deployed."
mt propose K7Q2 label +bug --reason "..."
mt propose K7Q2 note - --reason "..."            # draft comment from stdin
mt propose - new "Release notes 4.3" --lane Backlog --reason "..."
```

Any write command of the registry can be proposed (except delete commands). The tool validates
the command when the proposal is created (`ERR:` if it could never run or would change nothing) and
again when it is accepted. `mt propose` prints `OK P3 proposed: move K7Q2 Done`; a call that runs
several registry commands (`label +bug -review`) creates one proposal per command (D-51).

### Rendering (faint, AI color purple, italic where the terminal supports it)

| Proposed command | Ghost |
|------------------|-------|
| `move` / `rank` | Marker on the card: `→ Done?` / `↑ top?` |
| `label` | Faint label chip `+bug?` / struck-through label `-review?` |
| `urgent on` | Faint `!?` before the title |
| `rename` | Faint new title below the current one |
| `new` | Faint card at the target position in the target lane |
| `note`, `desc` | In the card view: faint worklog block / faint description block, header `AI proposal` |
| `lane-meaning` | Faint text in the lane meaning view |

- Exact markers and placement: D-52 (`lane-meaning` has no ghost; *AI: Show proposals* lists it).
- The board status line shows the number of pending proposals: `AI: 3 proposals`.
- The status line of the selected card shows the reason of its proposal.

### Human interaction

| Key | Action |
|-----|--------|
| `Tab` | Accept the proposal on the selected card (if several: the oldest; the panel shows `1/3`) |
| `Del` | Reject it |
| `.` | Jump to the next card with a pending proposal |

- Accepting executes the command through the registry. Text written by an accepted proposal
  (`note`, `desc`) is recorded as `by: ai` — the AI wrote it, the human approved it.
- Accepted/rejected proposals keep their final `state` in `proposals.yaml` for the session, so the AI
  learns from rejections (`mt proposals` lists them).
- A proposal whose card changed meanwhile so that it can no longer run (e.g. card deleted, already in
  the target lane) becomes `expired` and disappears.

## 7.5 Block 3 — Lane autonomy

Each lane declares what the AI may do with its cards, in `.lane.yaml`:

```yaml
meaning: |
  New, unsorted cards. The AI sorts them: labels, urgent, duplicates.
ai: act                     # act | propose | none   (default: act)
```

| Level | Direct AI writes (CLI with actor `ai`, `mt act`) | Proposals |
|-------|--------------------------------------------------|-----------|
| `act` | allowed | allowed |
| `propose` | rejected with `ERR: lane "X" allows proposals only, use mt propose` | allowed |
| `none` | rejected | rejected |

- Applies to **all** AI writes, not only in the co-pilot mode. Default `act` keeps D-14 unchanged.
- The level of the lane the card is in **before** the command counts; for `new` and `move` the target
  lane must also not be `none`. A command without a card (`new`, `lane-meaning`) counts against the
  lane it names, so a direct `new` into a `propose` lane is rejected (D-50). A lane whose `.lane.yaml`
  is broken counts as `none`.
- Always allowed regardless of the level: `reply` to the human's AI tasks, and `task-state` on them
  (the human asked explicitly).
- Accepting a proposal is a human action and is always allowed.
- `mt context` prints the level next to each lane meaning.
- Command *Lane: Set AI autonomy…* (picker act / propose / none).

## 7.6 Block 4 — Visible action, cursor, undo, interrupt

### Acting through the GUI

`mt act <command> …` (same syntax as `mt propose`) does not write the file itself. It appends the
command to `actions.yaml`; the **TUI executes it visibly**:

1. The AI cursor `◆` (purple) moves to the card. The view does not scroll to it: selection and
   scroll position belong to the human (D-55).
2. 400 ms pause, then the command runs through the registry (same code path as a human command).
3. The activity line shows it: `AI ◆ Move to lane → Review · K7Q2 · z undo`.
4. `state` in `actions.yaml` becomes `done` or `failed` (+ `error`).

`mt act` checks the command first (same rules as a direct write, `ERR:` before anything is queued),
then waits until its action is done and prints the normal confirmation line (or `ERR:`). File format
and output details: D-54.
Without a live session, the AI uses the plain CLI write commands instead (same rules, no animation).

### AI cursor

- Shown as `◆` in front of the card the AI last acted on or proposed for (`ai_cursor` in `screen.txt`).
- Independent of the human's selection `▶`; both can be on the same card (`▶◆`).
- Fades after 30 s without AI activity.

### Activity line

One line above the command panel, on both views: the last AI action or `mt say` message.
Esc clears it.

### Undo

Every AI write — through `mt act`, an accepted proposal, or the plain CLI with actor `ai` — is
recorded in `<board-root>\.mt\undo\` (outside the session, survives restarts):

- before the write: copy of the affected file(s) + an entry in `undo.yaml`
  (`id`, `at`, `command`, `card`, `paths before`, `paths after`).
- *Undo last AI action* (`z`) restores the files and paths of the newest entry
  (move back, rename back, delete a card the AI created, restore previous content).
- *AI: Undo action…* (palette) picks any of the last 50 entries; entries newer than the chosen one on
  the same card are undone first (stack order per card).
- If the human changed the file after the AI action, undo asks before overwriting.
- Retention: last 50 entries; older snapshots are deleted.
- Format of `undo.yaml`, the seal step after the write and what "the same card" means: D-53.

### Interrupt

- Any human key press while AI actions are queued cancels the remaining queue
  (`state: cancelled`) and sets `ai_paused: true` in `session.yaml`.
- While paused, `mt act` fails with `ERR: paused by human`; proposals are still accepted.
- Pause ends with the command *AI: Resume* or when the human summons the AI with `?`.
- While an editor or input is open (`editor` ≠ `none`), queued actions wait.

## 7.7 Block 5 — Summon (`?`)

`?` opens a single-line input "Ask AI about this screen". Enter writes a request:

```yaml
- id: R2
  at: "2026-12-02 14:10"
  state: open               # open | answered
  text: What is stuck here?
  screen: |                 # snapshot of screen.txt at the time of the request
    view: board
    ...
  answer:                   # filled by mt say --re R2
```

- The AI waits for requests with `mt watch` (blocks until a new open request appears, then prints its
  id, text and screen snapshot; `--timeout <s>` optional). A request printed once is marked
  `delivered` and not printed again (D-54).
- The AI answers with any mix of: proposals, actions, and a text answer `mt say --re R2 "text"`.
  `mt say` shows the text in the activity line (multi-line answers in a small overlay, Esc closes)
  and sets the request to `answered`.
- `mt say "text"` without `--re` is an unsolicited message (e.g. "3 proposals for Backlog ready").

### `?` versus *Ask AI* (`a`)

| | `?` Summon | `a` Ask AI |
|---|-----------|------------|
| About | the current screen | one card |
| Lifetime | session only | permanent, in the card's worklog |
| Needs a running AI | yes (`mt watch`) | no, picked up any time via `mt tasks` |
| Typical | "tidy this lane", "what is stuck?" | "find the cause of this bug" |

If a summon conversation produces something worth keeping, the AI writes a `note` on the card.

## 7.8 CLI commands for the co-pilot

```
mt screen [--head]                         # current screen (+ focus header)
mt propose <card|-> <command> <args…> --reason "…"
mt proposals [--all]                       # pending (or all) proposals with state
mt act <card|-> <command> <args…>          # executed visibly by the TUI, waits for the result
mt watch [--timeout <s>]                   # wait for the next ? request
mt say [--re <R-id>] "text"                # message to the human
```

All require a live session (7.2) and actor `ai` (except `mt screen`, `mt proposals`: read-only).

## 7.9 TUI commands added

| Command | Key | Screen |
|---------|-----|--------|
| AI: Ask about this screen | `?` | board, card |
| AI: Accept proposal | `Tab` | board, card |
| AI: Reject proposal | `Del` | board, card |
| AI: Next proposal | `.` | board, card |
| AI: Undo last action | `z` | board, card |
| AI: Undo action… | — (command line) | board, card |
| AI: Show proposals | — (command line) | board, card |
| AI: Resume | — (command line) | board, card |
| Lane: Set AI autonomy… | `Alt+a` | board |

## 7.10 AI rules (added to `mt context` when a session is live)

1. Start with `mt screen --head`; "this/that card" means `selected_card` or `open_card`.
2. Never act while `editor` is not `none`.
3. Prefer proposals; act directly only where the lane allows it and the intent is clear.
4. Give every proposal a short, concrete reason.
5. Read rejected proposals (`mt proposals --all`) and do not repeat them.
6. Stop when paused; resume only after a new `?` request.
