# 02 — Card

## 2.1 Card file

One card = one YAML file in a lane directory. The lane is the card's placement **and its state**
(as in Trello: "In Progress", "Pending", "Done" ... — there is no separate status field).

`Backlog\Fix_login_timeout.yaml`:

```yaml
id: K7Q2
rank: 3000
labels: [bug, review]
urgent: true
created: "2026-12-02 10:15"
updated: "2026-12-02 14:40"
description: |
  Users are logged out after 5 minutes although the timeout is set to 30.
worklog:
  - no: 1
    at: "2026-12-02 10:20"
    by: human
    type: note
    text: |
      Reproduced on the test system. Session cookie expiry is 300 s.
```

### Fields

| Field         | Type      | Required | Notes |
|---------------|-----------|----------|-------|
| `id`          | string    | yes      | 4 chars, Crockford base32, generated, unique per board. Stable across rename and move. |
| `rank`        | integer   | yes      | Manual order within the lane, see 2.5. |
| `labels`      | list      | no       | Names from `labels:` in `.board.yaml`, see 2.3. |
| `urgent`      | bool      | no       | `true` = urgent; absent = no priority, see 2.4. |
| `created`     | string    | yes      | `YYYY-MM-DD HH:MM`, local time, set once. |
| `updated`     | string    | yes      | Set by the tool on every write. |
| `description` | string    | no       | Free text; may contain Markdown, rendered as Markdown in the TUI. |
| `worklog`     | list      | no       | See [03-worklog.md](03-worklog.md). Always the last key. |

- Key order is fixed as above; the tool always writes it in this order. Unknown keys are preserved
  and written before `worklog`.
- An empty `.yaml` file (e.g. created by hand in Explorer) is a valid card: the tool fills in
  `id`, `rank`, `created`, `updated` on the next write and treats it as rank "last" until then.

## 2.2 Title and file name

The file name is the title. There is no title field.

| Rule | Detail |
|------|--------|
| Title → file name | each space → `_`, append `.yaml` |
| File name → title | strip `.yaml`, each `_` → space |
| Forbidden in titles | `_` (reserved for the space mapping) and the Windows-forbidden characters `\ / : * ? " < > |`, control characters |
| Leading/trailing spaces | trimmed; not allowed |
| Trailing `.` | not allowed (Windows) |
| Reserved Windows names | `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9` not allowed |
| Uniqueness | case-insensitive, unique within the **board** (so a move never collides) |
| Length | 1–120 characters |

- Forbidden input is rejected with an error message naming the offending character; it is never silently replaced.
- Rename = rename the file. `id` stays.
- The same rules apply to lane names.

## 2.3 Labels

Labels classify cards, freely configurable like Trello labels. (The card's state is its lane, not a label.)

- Defined in `.board.yaml` under `labels:` as `name: color`.
- Colors: `red`, `orange`, `yellow`, `green`, `blue`, `purple`, `gray`. Fixed palette.
- A card has zero, one or several labels.
- Label names follow the title rules and may not contain spaces (`needs-review`, not `needs review`).
- A label on a card that is not defined in `.board.yaml` is kept and displayed in `gray`.
  Commands only add labels that are defined (D-39).
- Commands: *Card: Add label*, *Card: Remove label*, *Board: Edit labels* (define/rename/delete/recolor;
  in the registry these are *Board: Define / Rename / Recolor / Delete label*, D-40).
  Renaming a label renames it on all cards; deleting removes it from all cards (with confirmation).

## 2.4 Urgent

- Two priority levels only: **urgent** ("sofort") or **none**.
- Stored as `urgent: true`; clearing removes the field.
- Displayed as `!` before the title.
- Urgent cards are **automatically on top** of their lane (see 2.5).
- *Card: Mark urgent* places the card at the top of the lane (`rank = min − 1000`),
  i.e. above the other urgent cards.
- *Card: Clear urgent* keeps the rank; the card therefore lands at the top of the non-urgent cards.

## 2.5 Manual order (rank)

Display order within a lane: **urgent cards first, then the others**, each group by `rank` ascending.
Exception: `Done` is sorted by `updated` descending (newest on top); rank is ignored there.

- *Move up/down/to top/to bottom* act within the card's group: an urgent card cannot be moved below
  a non-urgent one and vice versa. At the edge of the group they change nothing (D-42).

- New and moved-in cards get `rank = max(rank in lane) + 1000` (bottom of the lane).
  Option to place at top: `rank = min − 1000`.
- Reordering assigns the midpoint between the new neighbours.
  If no integer gap is left, the whole lane is renumbered in steps of 1000 (touches all cards of that lane).
- Equal ranks: tie-break by title.
- Commands: *Card: Move up*, *Card: Move down*, *Card: Move to top*, *Card: Move to bottom*.

## 2.6 Card commands

| Command | Effect |
|---------|--------|
| Card: New | Create in selected lane (bottom). Asks for title, optional description. |
| Card: Rename | New title → file rename. |
| Card: Move to lane… | Move file to another lane, placed at bottom. |
| Card: Move left / right | Move to the neighbouring lane. |
| Card: Move up / down / to top / to bottom | Change rank. |
| Card: Mark done | Shortcut for *Move to lane* → `Done`. |
| Card: Set pending | Shortcut for *Move to lane* → `Pending`. |
| Card: Add label / Remove label | Change `labels`. |
| Card: Mark urgent / Clear urgent | Change `urgent`. |
| Card: Edit description | Inline editor, see [05-human-tui.md](05-human-tui.md#56-editing-text). |
| Card: Add note | Worklog entry `note`. |
| Card: Ask AI | Comment addressed to the AI (worklog entry `ai-task`), see [03-worklog.md](03-worklog.md#33-addressing-the-ai-human-side). |
| Card: Close AI task / Reject AI task / Reopen AI task | Change the state of an `ai-task`. |
| Card: Open file | Open the YAML file with the Windows default application (for repairs). |
| Card: Delete | Delete file, with confirmation. Human only. The card goes to `.mt/trash/` and can be brought back with *Card: Restore deleted…* (TUI, D-56). |
