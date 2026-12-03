# 09 — Coding standards

Binding for every line of production and test code. A phase is not done while a rule is violated.

## 9.1 Design patterns

- Reference: `D:\projects\libraries\design-patterns\design-patterns-python` (README = cheat sheet with
  *Use when* / *Avoid when*, `src/designpatterns/` = reference implementations, `tests/` = usage).
- The structure of mytrello is built from GoF patterns as implemented there: same roles, same Python
  idioms (ABCs / protocols, composition, dependency injection).
- A pattern is used only where its *Use when* applies and its *Avoid when* does not. Choosing no pattern
  for a trivial piece is allowed and must be a conscious choice — no over-engineering.
- Class names follow the function, not the pattern role (`MoveCardCommand`, not `ConcreteCommand`);
  the pattern is named in the class docstring (`"""Command: moves a card to another lane."""`).

### Pattern map

| Area | Pattern | Where |
|------|---------|-------|
| Command registry, every operation | **Command** | Each operation is a command object with `execute()`; CLI, TUI panel, command line, proposals and `mt act` all execute command objects (04 §4.1, 07). |
| Core API for CLI and TUI | **Facade** | One `Board` facade over lanes, cards, worklog and storage; surfaces never touch files directly. |
| Write pipeline | **Template Method** | Fixed sequence: validate → authorise → apply (stages file operations) → snapshot → persist → seal → notify (D-38, D-53). Commands implement only *apply*. |
| Checks before a write | **Chain of Responsibility** | Title rules, actor rules, lane autonomy (07 §7.5) as independent handlers. |
| AI undo, trash | **Memento** | Snapshot before every AI write and every card deletion of the human, restore on undo / restore (07 §7.6, D-56). |
| File changes → TUI reload, session updates | **Observer** | File watcher publishes, views subscribe. |
| TUI ↔ AI session bridge | **Mediator** | Proposals, actions and requests go through one session mediator (07 §7.2). |
| Worklog entry rendering, lane autonomy levels, CLI vs. TUI output | **Strategy** | One strategy per entry kind / level / output format instead of branching. |
| AI task states (`open` / `question` / `done` / `rejected`) | **State** or `match` over an enum | Decide per *Avoid when* of State: few states with trivial logic → enum. |
| YAML library | **Adapter** | `ruamel.yaml` behind an own storage interface (exchangeable, testable). |
| Creating entries / cards / ids | **Factory Method** | Entry factory per type, id generator injected. |
| Board → lanes → cards for rendering and `screen.txt` | **Composite** (only if rendering needs a uniform tree) | Otherwise plain iteration. |

Deviations or additions are recorded in `decisions.md`.

## 9.2 SOLID

- **S** — one reason to change per class and module. Storage, rules, commands, rendering and surfaces
  are separate modules.
- **O** — new commands, entry kinds, output formats, autonomy levels are added as new classes and
  registered; existing classes are not edited for that.
- **L** — every implementation of an abstraction is substitutable; no `isinstance` checks on own types.
- **I** — small interfaces (`CardReader`, `CardWriter`, …) instead of one large one.
- **D** — high-level code depends on abstractions; concrete classes are wired in one composition root
  per entry point (`mt` CLI, `mt ui`). No module-level singletons, no hidden globals.

## 9.3 Control flow: guard clauses, no `else`

- **`if` yes, `else` never.** Forbidden everywhere:
  - `else` and `elif`,
  - conditional expressions (`a if c else b`),
  - `for … else`, `while … else`, `try … else`.
- Use **guard clauses**: check the exceptional case first and leave (`return`, `raise`, `continue`).
  The normal path follows unindented.

  ```python
  def move(self, card: Card, target: Lane) -> None:
      if target.is_same_as(card.lane):
          return
      if not target.accepts(card):
          raise LaneRejectsCard(card, target)
      self._storage.move(card, target)
  ```

- Several alternatives → polymorphism / Strategy / dispatch table, not a branch cascade.
- `match` only where the pattern reference recommends it (small enums); a wildcard `case _:` may only
  `raise`.
- Nesting depth inside a function: at most 2 (one loop + one guard, or two guards).

## 9.4 Clean code (strict)

- Functions do one thing; ≤ 15 lines body, ≤ 3 parameters (more → parameter object).
- Classes ≤ 150 lines; modules ≤ 300 lines.
- Names reveal intent; no abbreviations except `id`; booleans read as questions (`is_fixed`, `has_open_tasks`).
- No magic numbers or strings: constants or enums (`Actor.AI`, `TaskState.OPEN`, `RANK_STEP = 1000`).
- No comments explaining *what*; only *why*, and docstrings for public classes and functions.
- No dead code, no commented-out code, no `print` outside the CLI output layer.
- Command–query separation: a method either changes state or returns data.
- Errors as specific exception classes; never `except Exception:` without re-raise; never silence errors.
- Immutable value objects (`@dataclass(frozen=True)`) for titles, ids, entries, timestamps.
- Full type hints; `Any` only at the YAML adapter boundary.
- Tests follow the same rules; one behaviour per test, Arrange–Act–Assert, names state the behaviour.

## 9.5 Enforcement

Set up in phase 1, run in every phase; all must pass:

| Tool | Configuration |
|------|---------------|
| `ruff check` | rule sets `E, F, W, I, N, UP, B, SIM, RET, PL, C90, ARG, PTH, ERA, T20, ANN, D` (docstrings on public API; `D401` off; `D` and `PLR2004` off in `tests/`, D-43); `max-complexity = 5`; `max-args = 3`; `max-branches = 5`; `max-statements = 15` |
| `ruff format` | default style |
| `mypy --strict` | whole `src/` |
| `tests/test_code_rules.py` | AST check over `src/` and `tests/`: fails on any `If.orelse`, `IfExp`, `For.orelse`, `While.orelse`, `Try.orelse`, `match` wildcard not raising, function body > 15 statements, nesting depth > 2, class > 150 lines, module > 300 lines |
| `pytest` | all tests green |
