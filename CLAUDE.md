# mytrello

Local, file-based Kanban board (Python, YAML files, Textual TUI, CLI `mt`, optional AI co-pilot).

- Specification: `docs/spec/README.md` (start there; chapters 01–09).
- Implementation is done in phases, one session per phase: `docs/spec/08-implementation-plan.md`.
  Check its status table, work only on the next open phase, update the table and the handover notes at the end.
- Decisions: `docs/spec/decisions.md`. A deviation from the spec needs a spec update plus a new decision entry.
- **Coding standards are binding: `docs/spec/09-coding-standards.md`** — GoF design patterns as in
  `D:\projects\libraries\design-patterns\design-patterns-python`, SOLID, strict clean code,
  guard clauses, `if` yes / `else` never (also no `elif`, no `x if c else y`, no loop/try `else`).
- Communicate with the user in German; code, UI texts and spec in English.
