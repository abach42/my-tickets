# 08 — Implementation plan

The implementation is split into phases. **Each phase is one separate working session** with a fresh
context: read `README.md` of the spec, this plan, and the chapters listed for the phase — nothing else
is needed. Each phase ends with running, tested code and an updated status table below.

## Ground rules for every phase

- Python ≥ 3.12, package `mytrello` (src layout), entry point `mt`. Dependency management with `uv`.
- **[09-coding-standards.md](09-coding-standards.md) is binding** in every phase: design patterns from the
  reference repository, SOLID, guard clauses, never `else`, strict clean code. Read it before writing code.
- Tests with `pytest` against temporary board directories; every phase adds its tests.
- The spec is the reference. If the implementation needs a deviation, update the spec chapter and
  add a decision to `decisions.md` in the same phase.
- No feature of a later phase is built ahead, but the seams it needs are respected (see "prepare").
- At the end of a phase: all checks of 09 §9.5 pass (ruff, mypy --strict, AST rule test), all tests green, status table updated, short summary of what is done and
  what the next phase must know (section "Handover notes" below).

## Phases

| Phase | Content | Spec chapters | Done when |
|-------|---------|---------------|-----------|
| 1 | **Core**: project setup incl. all enforcement tools of 09 §9.5 (first commit: the AST rule test); YAML read/write per 04 §4.2 (ruamel, block scalars, quoted timestamps, key order, CRLF, atomic write); board discovery and `init`; lanes incl. fixed lanes and order; cards: title ↔ file name rules, id generation, labels, urgent, rank and display order; worklog entries, numbering, AI task states and the *Ask AI* logic (auto `re`, closing questions); command registry (name, aliases, shortcut, screen, surfaces, actors, params); `check`. | 01, 02, 03, 04, 09 | Unit tests cover every rule in 01–04; registry lists all commands of 01/02/03. |
| 2 | **CLI `mt`**: all commands of 06 generated from the registry; output formats; actor handling (`MT_ACTOR`, `--ai`); `context`, `tasks`, `help`. | 06 | Every command of 06 works end-to-end on a temp board; output matches the formats in 06. |
| 3 | **TUI board view**: Textual app `mt ui`; lanes side by side, width rules, collapse, horizontal scrolling, card rendering (wrap, `!`, labels, counters), status line, command panel generated from the registry, command line (Ctrl+P), all board-view commands incl. pickers and inputs, file watching/reload. | 05 §5.1–5.3, 5.5, 5.6 | All board-view commands usable via key and command line; Textual pilot tests for layout at 110 columns and main commands. |
| 4 | **TUI card view and editor**: full card view, worklog blocks (frames/colors per 05), scroll behaviour, multi-line editor, all card-view commands incl. *Ask AI*. | 05 §5.4, 5.6 | All card-view commands work; pilot tests for worklog rendering and Ask AI. |
| 5a | **Co-pilot, read and propose**: session bridge (`.mt/session`, heartbeat, single session), `screen.txt` writer, `mt screen`, `mt propose`, `mt proposals`, ghost rendering, `Tab`/`Del`/`.`, lane autonomy (`ai:` in `.lane.yaml`) enforced for all AI writes. | 07 §7.1–7.5, 7.8, 7.9 | An AI (e.g. Claude Code in a second terminal) can read the screen and place proposals the human accepts/rejects. |
| 5b | **Co-pilot, act, undo, summon**: `mt act` queue executed visibly, AI cursor, activity line, undo store for all AI writes (`z`, *Undo action…*), interrupt/pause/resume, `?` requests, `mt watch`, `mt say`, AI rules in `mt context`. | 07 §7.6–7.10 | A full loop works: human presses `?`, AI answers with say/proposals/actions, human interrupts and undoes. |

### Prepare (seams for later phases)

- Phase 1: **every write goes through one function** taking actor and command name — phase 5 hooks
  autonomy checks and undo snapshots there. Registry entries already carry `screen` and `shortcut`
  fields even though the TUI comes later.
- Phase 2: CLI write commands call the registry, never the file layer directly (so `mt propose`/`mt act`
  in phase 5 can reuse argument parsing).
- Phase 3: rendering of a card and of the board is a pure function of model + view state
  (so phase 5 can write `screen.txt` and draw ghosts without touching the widgets' logic).

## Status

| Phase | Status | Date | Notes |
|-------|--------|------|-------|
| 1 | done | 2026-12-02 | Core, storage, registry, `check`; 274 tests; ruff, mypy --strict, AST rule test green. D-38–D-43. |
| 2 | done | 2026-12-02 | CLI `mt` generated from the registry; 340 tests; ruff, mypy --strict, AST rule test green. D-44, D-45. |
| 3 | done | 2026-12-02 | TUI board view `mt ui` (Textual); 469 tests incl. pilot tests at 110 columns; ruff, mypy --strict, AST rule test green. D-46–D-48. |
| 4 | done | 2026-12-02 | TUI card view and editor; 514 tests incl. pilot tests for worklog rendering and Ask AI; ruff, mypy --strict, AST rule test green. D-49. |
| 5a | done | 2026-12-03 | Session bridge, `screen.txt`, `mt screen/propose/proposals`, ghosts, `Tab`/`Del`/`.`, lane autonomy for all AI writes; 593 tests; ruff, mypy --strict, AST rule test green. D-50–D-52. |
| 5b | done | 2026-12-03 | `mt act` queue run visibly by the TUI, AI cursor, activity line, undo store for all AI writes (`z`, *Undo action…*), interrupt/pause/resume, `?` requests, `mt watch`, `mt say`, co-pilot rules in `mt context`; 679 tests; ruff, mypy --strict, AST rule test green. D-53–D-55. |

## Handover notes

(Each phase appends what the next one must know: module layout, deviations, known gaps.)

### After phase 1

**Setup.** `uv` is the package manager (`python -m uv sync`, `python -m uv run …`; on this machine uv
was installed with `pip install --user uv`, so call it as `python -m uv`). Checks of 09 §9.5:
`python -m uv run ruff format --check`, `… ruff check`, `… mypy`, `… pytest`. No git repository
exists yet; the "first commit" of the plan is still to be made by the user.

**Module layout** (`src/mytrello/`):

| Package / module | Content |
|------------------|---------|
| `domain/` | Pure values and rules, no I/O: `names` (title/lane/label rules as Chain of Responsibility, file-name mapping), `card_id` (Crockford ids, `IdGenerator`), `timestamp` (`Timestamp`, `Clock`), `worklog` (`Entry`, `Worklog`, `TaskState` enum), `entries` (entry factories, `plan_ask` = *Ask AI* logic, `ReplyOutcome`), `card`, `lane` (`Lane`, `Autonomy`, `Side`, fixed lanes, `arrange_lanes`), `settings` (`BoardSettings`, `LabelColor`), `ranking` (orderings as Strategy, rank placement, neighbour finding), `checks` (generic Chain of Responsibility), `errors`. |
| `storage/` | Adapter over ruamel.yaml: `yaml_store` (`DocumentStore`, BOM, CRLF/LF, atomic write, `preserve_quotes`), `values` (block scalars, quoted timestamps, flow lists), `card_document` / `card_parser` / `board_document` / `lane_document` (typed views that edit the round-trip mapping in place → comments and unknown keys survive), `changeset` (staged `FileOperation`s), `layout` (paths). |
| `core/` | `repository` (`BoardRepository`: settings, lanes), `cards` (`CardRepository`: cards, lookup by id/title, `writable()` re-reads before a write), `pipeline` (`Invocation`, `Services`, `WriteCommand` Template Method, `ActorCheck`, `Snapshotter` hook, `ProblemReport` / `FileOpener` ports), `staging` (`CardStager` fills id/rank/created, sets updated, key order), `events` (Observer), `inspection` (`check`), `registry` (`CommandSpec`, `Param`, `Arguments`, `CommandRegistry`), `catalog/` (all entries), `commands/` (one class per operation), `board` (`Board` facade), `discovery` (`locate_board`). |
| `wiring.py` | Composition root: `Ports` (report, opener, clock, ids, snapshots), `board_at(root, ports)` (also for `init`), `open_board(root, ports)` (recreates missing fixed lanes). |

**How a command runs.** `Board.run(name, Arguments, actor)` → registry spec → `spec.build(arguments)` →
`command.execute(Invocation(actor, name, spec.actors), services)`. This is the single write path of
"prepare": phase 5 plugs lane autonomy into the check chain (`Services.checks`, built in
`wiring.board_at`) and the undo store into `Ports.snapshots`; `Changeset.operations[*].paths` tells the
snapshotter which files a write touches. Every completed write publishes a `WriteEvent(actor, command,
summary)`; the summary is the text after `OK ` of the CLI confirmation line (06 §6.1).

**For phase 2 (CLI).**
- Each CLI-capable spec has `cli=CliBinding(name, value)`. Specs sharing a CLI name form one subcommand;
  `value` is the selector: `rank up|down|top|bottom`, `urgent on|off`, `task-state open|done|rejected|question`,
  `label +x -y` (`+` → *Card: Add label*, `-` → *Card: Remove label*; run both for a mixed call).
  `mt move <card> Done` covers *Mark done* / *Set pending* (those two are TUI-only).
- `Arguments` takes `str | bool | tuple[str, ...]`; `items()` also splits comma-separated text;
  `number()` parses entry numbers; `choice()` parses enums. `Reply` needs `outcome` = `close|reject|ask`
  (map `--close/--reject/--ask`).
- `Board: Init` runs on `wiring.board_at(path, ports)` (path need not exist); all other commands on
  `open_board(locate_board(option, os.environ, Path.cwd()), ports)`.
- `check` output goes through the `ProblemReport` port (`Problem(location, message)`; location is
  `path:line:column` for parse errors). Errors are `MytrelloError` subclasses → `ERR: <message>`.
- Read commands of 06 (`context`, `board`, `card`, `lane`, `tasks`, `help`) are not in the registry yet;
  `Board` offers `lanes()`, `cards(lane)`, `card(ref)`, `settings()`, `problems()`; counters are
  `Card.open_tasks` / `Card.questions`. `Done` shows the last 20 is a presentation rule (not in core).

**For phase 3/4 (TUI).** Registry entries carry `screens`, `shortcut` (Textual key names such as
`shift+left`, `alt+n`) and German `aliases`. Composite keys still to build on top of registry commands
(D-40): `l` Labels… (Add/Remove label), `u` Urgent on/off (Mark/Clear urgent), `s` AI comment state…
(Close/Reject/Reopen AI task), `g` Edit labels (Define/Rename/Recolor/Delete label). View commands
(Enter, `/`, `f` filter, `t`, Esc, F5, `q`, Ctrl+P) are not in the core registry.

**Known gaps / notes.**
- `Card.error` / `Lane.error` hold a `FileProblem`; broken files are listed but `writable()` refuses them.
  A broken `.lane.yaml` yields `Autonomy.ACT` as fallback — phase 5 should treat lanes with an error as
  `none` when enforcing autonomy.
- A new card created with `--urgent` gets the bottom rank (it is shown in the urgent group anyway);
  *Mark urgent* places at `min − 1000` as specified.
- *Lane: New* materialises the current lane order into `lanes:` and appends the new lane, so it always
  appears right before `Pending`.

### After phase 2

**Running it.** `python -m uv run mt …` (entry point `mytrello.cli.main:main`). Tests drive the CLI
in-process through `tests/mt_runner.py` (`Mt` runner: in-memory streams, fixed clock and ids);
`tests/cli/conftest.py` gives a board with lanes `Backlog`, `In Progress` and labels `bug`, `review`.

**Module layout** (`src/mytrello/cli/`):

| Module | Content |
|--------|---------|
| `main.py` | Composition root of `mt`: `main()` (real terminal), `run(argv, console, ports)` (errors → one `ERR:` line on stderr, exit 1), `cli_commands()`. |
| `console.py` | `Console`: stdin/stdout/stderr, environment, cwd; UTF-8 on the real terminal; the only place that writes output. |
| `session.py` | `Session` (actor, `board()` = `open_board(locate_board(…))`, `run`, `run_at` for `init`, `confirm`), `resolve_actor` (`--ai`, `MT_ACTOR`), `Confirmation` (Observer of `WriteEvent`s → one `OK` line), `TextProblemReport` (`check`). |
| `command.py` | `CliCommand` (Command): `name`, `summary`, `arguments`, `run`, `usage`, `details`. |
| `arguments.py` | `CliArgument` strategies: `Positional`, `Option`, `Flag`, `OneOfFlags` (`--close\|--reject\|--ask`), `Rest`; `collect` turns parsed values into registry `Arguments` (`-` → stdin for text). |
| `registry_commands.py` | Generated write commands: `cli_argument` (Param → CliArgument), `SingleCommand`, `InitCommand`, `SelectorCommand` (`rank … up`), `PrefixCommand` (`label … +a -b`), `registry_commands(registry)`. |
| `read_commands.py` | `context`, `board`, `card`, `lane`, `tasks` (`ReadCommand` subclasses) and the AI rules text of 06 §6.5. |
| `help_command.py` | `mt help [<command>]`. |
| `listing.py` | Pure text formats: `card_line`, `card_lines` (Done cut to 20, `RECENT_LIMIT`), `task_line`, `CardFilter`. |
| `parser.py` | argparse parser generated from the commands; `CliParser` raises `UsageError`; `hoist_global_options`. |

**Core additions.** `CliBinding.is_prefix` and `CliBinding.options` (D-45); `DocumentStore.render`;
`CardDocument.excerpt(card, tail)`; `Board.card_text(reference, tail)` for `mt card`.

**For phase 3/4 (TUI).**
- The *Done* limit of 20 (D-20) lives in `cli/listing.py` (`RECENT_LIMIT`, `card_lines`); move it to
  the domain when the TUI needs the same rule, rather than duplicating it.
- `card_line` is the CLI format of a card; the TUI renders cards on its own (05), but the counters come
  from `Card.open_tasks` / `Card.questions` as in the CLI.

**For phase 5 (co-pilot).**
- New CLI commands (`screen`, `propose`, `proposals`, `act`, `watch`, `say`) are `CliCommand`
  subclasses added to `cli_commands()` in `main.py`. `propose`/`act` can reuse the registry
  subcommands' argument handling: `registry_commands(registry)` + `collect(...)` turn a command line
  into a registry command name and `Arguments` without running it.
- `mt context` prints lanes without autonomy yet; 5a adds `ai:` per lane, 5b the extra AI rules
  (`AI_RULES` in `read_commands.py`).
- AI writes reach the core only through `Session.run` → `Board.run`, so autonomy checks and undo
  snapshots plugged into `wiring.board_at` apply to the CLI automatically.

**Known gaps / notes.**
- Labels cannot be defined via the CLI (06 has no such command; *Board: Define label* is TUI-only).
  Until phase 3, labels are defined by editing `.board.yaml`.
- `check` exits 0 even when it reports problems (06 does not ask for a failing code).
- A word that is exactly `--ai` or `--board` is always taken as the global option, even as a note
  text; such a text has to come from stdin (`-`).

### After phase 3

**Running it.** `python -m uv run mt ui` (board located like every `mt` call). New dependencies:
`textual[syntax]` (Markdown highlighting in the editor) and, for tests, `pytest-asyncio`
(`asyncio_mode = "auto"`). Pilot tests drive the app through `tests/ui_driver.py` (`running_ui(root)`
→ `Ui.press/type/lines/status`); never await workers there — an action waits inside its worker for
its overlay.

**Module layout** (`src/mytrello/tui/`):

| Module | Content |
|--------|---------|
| `app.py` | Composition root of `mt ui`: `MytrelloApp`, `UiSession`, `ui_session(root, ports, report)`, `run_ui(root)`; CSS; polling timer. |
| `snapshot.py` | `BoardSnapshot` / `LaneView` (taken from the `Board` facade), `card_key`, `card_reference`. |
| `view_state.py` | Immutable `ViewState` (selected lane, `Selection` per lane by key + index, `CardFilter`, scroll offsets) and pure transitions (`step_lane`, `step_card`, `focus_card`, `filtered_by`, `shown_cards`). |
| `layout.py` | `lane_window`: widths per 05 §5.3, collapse, horizontal scrolling following the selection. |
| `card_render.py`, `board_render.py`, `status_line.py`, `panel.py` | **Pure rendering** to Rich `Text` from snapshot + view state + size (`render_board`, `scrolled`, `render_status`, `render_panel`, `panel_entries`). Phase 5 builds `screen.txt` and ghosts from these. |
| `actions.py` | `TuiAction` (Command) with `ActionInfo`; `RegistryAction` (collects params, confirms, runs, follows), `ViewAction`, `MenuAction` (`g`), `SwitchAction` (`u`), `LabelToggleAction` (`l`). |
| `collectors.py`, `request.py`, `prefills.py` | One `ParamCollector` per `ParamKind` (Strategy); `PREFILLS` = start text per command. `entry` has no collector yet. |
| `board_actions.py` | The board view's action list: view actions, composites, registry commands, panel titles/order/pairs, `CONFIRMED`, `FOLLOWING`. |
| `view_actions.py` | Open, search, filter, clear filter, AI tasks, reload, quit, command line. |
| `context.py` | Ports for actions: `Prompts`, `BoardAccess`, `Navigation`, `ActionContext`, `Choice`. |
| `controller.py` | `BoardController` (snapshot, state, `run` as human → reload → show `check` problems), `CollectedProblems` (the TUI's `ProblemReport`). |
| `board_screen.py` | `BoardScreen` (keys → actions in workers, arrows → navigation; implements `Navigation` structurally), `BoardCanvas`, `ScreenContext`. |
| `overlays.py`, `picker.py`, `editor.py`, `prompts.py` | Input, confirm, message, fuzzy picker, Markdown editor; `OverlayPrompts` adapts them to `Prompts` (`push_screen_wait`). |
| `watcher.py` | `BoardWatcher` (Observer subject, polls a fingerprint; `.mt/` ignored). |
| `card_screen.py` | **Stub** card view: header, labels, description, worklog count, `Esc`. |

**Other changes.** `CardFilter` moved to `domain/card_filter.py`; the `Done` limit is
`domain.ranking.RECENT_LIMIT` / `recent_cards`. `Session.root()`; `cli/ui_command.py` (`UiCommand`,
`launch_ui` imports Textual lazily). *Board: Define label* takes a `name` parameter (D-47).

**For phase 4 (card view).**
- Replace `CardScreen` by the real card view; build its actions like `board_actions` from
  `registry.for_screen(Screen.CARD)`. Add an `ENTRY` collector (picker over the card's AI tasks) and the
  `s` composite (*AI comment state…* over *Close / Reject / Reopen AI task*). `CardScreen` currently
  gets the `Card` and `BoardSettings`; it will need the controller (or a card controller) to run
  commands and reload.
- `SelectedCard` reads `context.board.selected_card()`; on the card screen that must be the open card.
- `PREFILLS` already has *Card: Edit description*.

**For phase 5 (co-pilot).**
- `render_board(snapshot, state, area)` + `render_status` + `render_panel` give the full screen text for
  `screen.txt`; ghosts can be drawn by adding them to the snapshot/state before rendering.
- The `?`, `Tab`, `Del`, `.`, `z` actions go into `board_actions` (panel shows them only while a
  co-pilot feature is in use — add a visibility predicate to `ActionInfo`).
- `BoardWatcher` already ignores `.mt/`; the session bridge can subscribe to it or poll on its own.

**Known gaps / notes.**
- Mouse clicks on panel entries are not implemented (optional in 05 §5.1).
- Label colors map to Rich colors in `card_render.LABEL_STYLES`.
- `Lane: Collapse / expand` on the selected lane shows no change until another lane is selected (the
  selected lane is always shown expanded, 05 §5.3).

### After phase 4

**Module layout** (new or changed in `src/mytrello/tui/`):

| Module | Content |
|--------|---------|
| `frames.py` | `Frame` (`THIN`, `HEAVY`, `DOUBLE`), `BlockLook`, `framed_block` (header with optional right part, wrapped body, bottom), `wrap_text`. |
| `worklog_render.py` | `EntryLook` strategies per `EntryType` (`CommentLook` by actor, `TaskLook`, `AnswerLook`), `render_worklog` → `RenderedWorklog(lines, starts)`, `is_waiting`, `waiting_entry`. |
| `card_page.py` | **Pure rendering** of the card view: `render_page(card, settings, width)` → `CardPage(lines, anchor)`, `markdown_lines` (Rich Markdown → `Text` lines), `PageWindow` (offset/height/total; `by`, `to`, `resized`, `visible`, `page_step`). |
| `card_controller.py` | `CardController` (`BoardAccess` for the open card, by `card_key`; writes and reloads go through the shared `BoardController`). |
| `card_actions.py` | `card_actions(registry, collectors)`, panel order of 05 §5.4, `BACK`, `with_scroll_hints`. |
| `composites.py` | `TaskStateAction` (`s`) and the factories `label_toggle`, `urgent_switch`, `task_state` (board and card view share `l` / `u`). |
| `card_screen.py` | `PageView` (page + window, opening position), `PageCanvas`, `CardScreen` (implements `Navigation` structurally), `CardViewParts`, `CardScreens` (factory, injected into `BoardScreen` via `BoardViewParts`). |
| `collectors.py` | `EntryPick` (`ParamKind.ENTRY`), `task_choices`, `card_collectors()`. |
| `context.py` | `ScreenContext` moved here (shared by both screens). |
| `watcher.py` | `ChangeSource` protocol; `BoardWatcher.unsubscribe` (card views follow changes while mounted). |

Tests: `tests/tui/test_worklog_render.py`, `test_card_page.py`, `test_pilot_card_view.py`;
`ui_driver.Ui` has `page()`, `card_panel()`, `card_screen()`, `session` and `opener`.

**For phase 5 (co-pilot).**
- `screen.txt` of the card view: `render_page(...)` + `PageWindow.visible` + `render_panel(with_scroll_hints(...))`.
- The co-pilot rows of the card panel (`?`, `Tab`, `Del`, `.`, `z`) go into `card_actions` with the same
  visibility predicate as on the board view.
- Both screens run all writes through `BoardController.run` (actor human); AI writes come from the CLI.

**Known gaps / notes.**
- The editor prompt shows the registry help of `text` (`text; '-' reads it from stdin`), which is
  CLI wording; a TUI-specific prompt text per parameter would be nicer.
- The panel key column is 9 cells; `↑↓ PgUp/Dn` is one cell wider and shifts its title by one.

### After phase 5a

**Module layout** (new or changed):

| Module | Content |
|--------|---------|
| `core/pipeline.py` | `Mode` (`run` / `propose` / `approved`), `Target` (card and lane of the arguments), `Invocation.target/mode/is_answer`; `Command.rehearse` (validate, authorise, stage — nothing written); `WriteCommand.execute` = rehearse + snapshot + persist + notify. Queries derive from `Query`. |
| `core/autonomy.py` | `LaneAutonomyCheck` (Chain of Responsibility, wired after `ActorCheck` in `wiring.board_at`), `AutonomyLevel` strategies `ActLevel` / `ProposeLevel` / `NoneLevel`, `autonomy_of(lane)` (broken lane → `none`). |
| `core/board.py` | `Board.approve(name, args)` (accepted proposal: actor `ai`, mode approved), `Board.try_out(name, args, mode)` (rehearsal; raises `NoChangeError` if nothing would change). `CommandSpec.is_answer` marks `reply` / `task-state`. |
| `session/` | `proposal` (`Proposal`, `ProposedCommand`, `ProposalState`, ids `P<n>`), `heartbeat` (`SessionInfo`, `Ticker`, 2 s / 10 s), `documents` (YAML adapter of `session.yaml` / `proposals.yaml`), `files` (`SessionFiles`), `bridge` (`SessionBridge`, Mediator: open/beat/close/publish_screen for the TUI, screen/propose/proposals for the AI, `settle(Verdict)`), `proposal_text` (`proposal_line`). |
| `wiring.py` | `Ports.ticker`; `session_bridge(root, ports)`. |
| `cli/copilot_commands.py` | `screen`, `propose`, `proposals`; `ensure_ai`; `propose` parses the inner command with the generated registry subcommands and a `RecordingSession` (`cli/session.py`, `Session.recorder()`), resolves the card to its id, `try_out` as `propose`. |
| `tui/ghosts.py` | `CardGhost` and the ghost per registry command (dispatch table), `card_proposals`, `lane_proposals`, `new_cards`, `proposal_blocks` (card view). `card_render.CardLook.ghosts`, `card_render.new_card_lines`; `board_render._Painter.look` / `new_card_ghosts`. |
| `tui/proposal_desk.py` | `ProposalDesk`: pending, `expire_stale`, accept (failed → `failed` + error), reject. |
| `tui/copilot_actions.py` | `Tab` / `Del` (`DecideAction`, scope `board_scope` / `card_scope`), `.` (`NextProposalAction`), *AI: Show proposals*. `TuiAction.offered(board)` hides actions from the panel (`panel.offered_actions`); `RetitledAction` shows `1/3`. |
| `tui/screen_text.py` | `Focus` (header), `screen_text`, `ScreenPublisher` (200 ms poll, writes on change); both screens implement `screen_text()` and register with `publisher.show(self)` on mount/resume. |
| `tui/controller.py` | `BoardModel(board, report, desk)`; `BoardController` is also `ProposalAccess` (accept/reject), `focus(editor)`, `root`; reload expires stale proposals and puts pending ones into `BoardSnapshot.proposals`. |
| `tui/app.py` | `UiSession.bridge`; timers for watcher (1 s), heartbeat (2 s), screen (0.2 s); `run_ui` opens the session (refuses a live one) and closes it in `finally`. `BoardWatcher(root, extra)` also watches `proposals.yaml`. |

Tests: `tests/core/test_lane_autonomy.py`, `tests/cli/test_cli_copilot.py`, `tests/session/test_bridge.py`,
`tests/tui/test_pilot_copilot.py`; helpers `FixedTicker`, `bridge_of`; `ui_driver.running_ui` opens and
closes the session; `Mt.ticker`.

**For phase 5b.**
- `mt act` can reuse `proposed_commands(line, session)` from `cli/copilot_commands.py` (same parsing,
  card resolution) and then queue the commands in `actions.yaml` through `SessionBridge` (add the queue
  there; ids `A<n>`). The TUI runs them with `Board.run(..., Actor.AI)` — autonomy applies (mode `run`).
- `SessionInfo.is_ai_paused` already exists in `session.yaml` (always `false` so far).
- The AI cursor: `Focus.ai_cursor` is in the header (always `none`); `CardLook` needs a cursor flag
  next to `is_selected` (`▶◆`), set from the last proposal/action card.
- Undo: plug a `Snapshotter` into `Ports.snapshots`; it gets the `Invocation` (actor `ai`, any mode
  incl. `approved`) and the staged `Changeset`.
- `?`, `z`, *Undo action…*, *Resume* go into `copilot_actions`; use `offered()` for their panel visibility.
- The 7.10 AI rules for `mt context` are not added yet.

**Known gaps / notes.**
- `.` jumps only to cards; card-less proposals (`new`, `lane-meaning`) are reached by selecting the lane
  (`Tab` takes them when the selected card has none) or via *AI: Show proposals*.
- A broken `proposals.yaml` (hand-edited) raises on reload; the tool itself always writes it valid.
- Killing the TUI leaves `.mt/session/`; the next start replaces it once the heartbeat is older than 10 s.

### After phase 5b

All phases of the plan are done. What a later change needs to know:

**Module layout** (new or changed):

| Module | Content |
|--------|---------|
| `core/pipeline.py` | `Snapshotter.seal` — the step after persist (D-53); `WriteCommand.execute` = rehearse, snapshot, persist, seal, notify. |
| `core/board.py` | `Board.rehearse(name, args)`: a direct AI command checked without writing (`mt act` before queueing). |
| `domain/numbering.py` | `next_id(prefix, ids)` for `P` / `A` / `R` / `M` / `U` ids. |
| `undo/` | `entry` (`PathKind`, `PathState`, `TouchedPath`, `UndoEntry`, `chain_of`, `state_of`), `documents` (YAML adapter of `undo.yaml`), `files` (`UndoFiles`: index + copies per entry), `restore` (`restore`, `changed_since`), `store` (`UndoStore`: Memento caretaker = the `Snapshotter` of every board, `entries/entry/chain/changed/undo`, 50 kept). Wired in `wiring.board_at` via `undo_store(root, ports)`; `Ports.snapshots` is gone. |
| `session/` | `action` (`Action`, `ActionState`, `Outcome`), `action_queue` (`ActionQueue`, `Liveness`), `request` (`Request`, `Message`, `Conversation`), `summons` (`Summons`), `queue_documents` (YAML of `actions.yaml` / `requests.yaml`). `SessionBridge.queue` / `.summons` / `.watched_files` / `pause` / `resume` / `is_paused`. `Ticker.wait(seconds)` (the CLI waits for the TUI). |
| `cli/action_commands.py` | `act`, `watch`, `say`; `copilot_commands.resolved_commands` parses a command line into registry commands with card ids (shared by `propose` and `act`). `read_commands.COPILOT_RULES` (07 §7.10) are added to `mt context` while a session is alive. |
| `tui/presence.py` | `AiPresence` (AI cursor with 30 s fade, activity line), `Stopwatch` / `MonotonicStopwatch`. |
| `tui/action_player.py` | `ActionPlayer` (stage → 400 ms → run as AI → settle; Observer of the watcher), `CommandRunner`, `Stage`, `Playback`. |
| `tui/copilot.py` | `TuiCopilot` (`CopilotSide`: ask, resume, interrupt, announce, activity, cursor; Observer of `mt say` messages), `CopilotParts`. |
| `tui/ai_actions.py` | `?` (`SummonAction`), `z` (`UndoLastAction`), *AI: Undo action…*, *AI: Resume*; `undo_entry`, `entry_line`. Added to both views by `copilot_actions`. |
| `tui/activity.py` | Activity line widget helpers and `handle_human_key` (interrupt, Esc clears the line). |
| `tui/action_screen.py` | `ActionScreen`: base of `BoardScreen` and `CardScreen` (key → co-pilot → `_moved` hook → action; `_perform`, `_editor`). |
| `tui/page_view.py` | `PageView`, `PageCanvas`, `SCROLLS` (moved out of `card_screen.py`). |
| `tui/context.py` | `Summoning`, `CopilotSide`, `UndoAccess`; `ActionContext.copilot` / `.undo`. |
| `tui/app.py` | `UiSession.undo/clock/stopwatch`; `AppStage`; `MytrelloApp.player` / `.copilot`; player tick every 0.1 s; the watcher also watches `actions.yaml`, `requests.yaml`, `undo.yaml`. |

Rendering: `ViewState.ai_cursor`, `CardLook.has_ai_cursor` (`▶◆`), `BoardSnapshot.undo_count`.
`BoardModel` carries `undo` and `presence`; `Focus.ai_cursor` is filled on both views.

Tests: `tests/undo/test_undo_store.py`, `tests/session/test_queue_and_summons.py`,
`tests/cli/test_cli_act_watch_say.py` (the TUI side is simulated through `FixedTicker.hooks`),
`tests/tui/test_pilot_actions.py`, `tests/tui/test_pilot_undo.py`; helpers `FixedStopwatch`,
`ui_driver.activity`, `Ui.stopwatch`; tests drive the player directly (`ui.app.player.tick()`).

**Fixed on the way.** Multi-line arguments of proposals (and now actions) were read back with a
trailing line break; `session/documents._value` now strips it like every other text.

**Known gaps / notes.**
- The view does not scroll to the AI cursor (D-55); a card in a scrolled-away lane shows the cursor
  only once the human scrolls there (the header `ai_cursor` always names it).
- `mt act` waits without a timeout while the human keeps an overlay open; it ends when the action
  runs, is cancelled by a key press, or the session dies (heartbeat).
- Undo writes files directly (not through the registry), as the human; it does not appear in the
  CLI. A broken `undo.yaml` (hand-edited) makes AI writes fail at the seal step after writing.
- The cursor fade (30 s) is checked when the view is drawn; an idle screen keeps showing `◆` until
  the next redraw, while `screen.txt` already says `ai_cursor: none`.

### Later changes

- 2026-12-03, D-56: *Card: Delete* is reversible. `undo/policy.py` (`RecordPolicy`, `AiWrites`,
  `HumanCardDeletions`), `UndoStore(files, clock, policy)`, `UndoFiles(root, directory, store)`,
  `wiring.trash_store`, `core.pipeline.Snapshotters` (Composite), `tui/restore_action.py`
  (*Card: Restore deleted…*, injected into `board_actions(registry, collectors, trash)`),
  `UiSession.trash`. Tests: `tests/undo/test_trash.py`, `tests/tui/test_pilot_restore.py`.
- 2026-12-04: card view stayed black until the first redraw (`PageCanvas.on_resize` now refreshes);
  pilot tests can check the drawn terminal with `Ui.drawn()`.
- 2026-12-04, D-57: hooks. `domain/hooks.py` (`CardMove`, `MoveHook`, `TimerHook`, `Hooks`),
  `storage/hook_values.py`, `BoardSettings.hooks`, `Changeset.record_move` (set in `stage_move`),
  `WriteEvent.move`, `core/hooks.py` (`Launch`, `Launcher`, `MoveHooks`, `TimerHooks`),
  `wiring.ProcessLauncher`, `Ports.launcher`, `wiring.timer_hooks`, `UiSession.timers`. Tests:
  `tests/core/test_hooks.py`; helpers `RecordingLauncher`, `launcher` fixture, `Ui.launcher`.
- 2026-12-04, D-58: comments to the AI replace the `?` screen requests. `?` = shortcut of
  *Ask AI* in both views (`worklog_catalog`), `SummonAction` removed; `session/request.py` and
  `mt watch` removed, `session/message.py` (`Message`, `with_message`) and `session/messenger.py`
  (`Messenger`, `SessionBridge.messages`) keep `mt say` (`messages.yaml`). Ask hooks:
  `domain/hooks.py` (`AiComment`, `AskHook`, `Hooks.asks`), `storage/hook_values.py` (`ask`),
  `Changeset.record_comment`, `WriteEvent.comment`, `core/hooks.py` (`AskHooks`), wired in
  `wiring.board_at`. `TuiCopilot.on_write` ends a pause on a comment to the AI; `tui/context`
  `Summoning` → `AiControl`; `UiSession.clock` removed. Tests: `tests/core/test_hooks.py`,
  `tests/tui/test_pilot_actions.py`, `tests/cli/test_cli_act_say.py`,
  `tests/session/test_queue_and_messages.py`.
- 2026-12-04, D-59: small comment editor. `ParamKind.COMMENT`, `registry.TEXT_KINDS`,
  `catalog.params.COMMENT`, `tui/editor.CommentEditorOverlay` (`EditorOverlay.FRAME_ID`),
  `Prompts.comment`, `collectors.CommentInput`; CSS `#comment-editor` in `tui/app.py`.
  Test: `tests/tui/test_pilot_card_view.py`.
