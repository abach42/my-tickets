# 03 — Worklog

The worklog is the card's documentation and its comment thread: what was found, decided and done,
by the human and the AI. The human addresses the AI by writing a comment **to the AI** on the card;
the AI's answer is written into the same worklog, directly referring to that comment.

## 3.1 Entry format

`worklog` is the last key of the card file: a list of entries.

```yaml
worklog:
  - no: 1
    at: "2026-12-02 10:20"
    by: human
    type: note
    text: |
      Reproduced on the test system. Session cookie expiry is 300 s.
  - no: 2
    at: "2026-12-02 10:22"
    by: human
    type: ai-task
    state: done
    text: |
      Find where the cookie expiry is set and propose a fix. Do not change code yet.
  - no: 3
    at: "2026-12-02 10:31"
    by: ai
    type: reply
    re: 2
    text: |
      Expiry is hard-coded in `session.py:41`. Proposal: read it from `config.timeout`.
      Should the default stay at 30 minutes?
  - no: 4
    at: "2026-12-02 10:40"
    by: human
    type: ai-task
    state: open
    re: 3
    text: |
      Yes, 30 minutes. Implement it.
```

| Field   | Type    | Required | Notes |
|---------|---------|----------|-------|
| `no`    | integer | yes      | Sequential per card, starting at 1. Identifies the entry. Never reused. |
| `at`    | string  | yes      | `YYYY-MM-DD HH:MM`, local time of writing. |
| `by`    | enum    | yes      | `human` or `ai`. |
| `type`  | enum    | yes      | `note`, `ai-task`, `reply`. |
| `state` | enum    | `ai-task` only | `open`, `question`, `done`, `rejected` (see 3.4). |
| `re`    | integer | `reply`: yes; `ai-task`: optional | `no` of the entry this one answers. Builds the thread. |
| `text`  | string  | yes      | Free text, may contain Markdown; always written as a YAML block scalar (`|`). |

| Type      | Written by | Shown in the TUI as | Meaning |
|-----------|------------|---------------------|---------|
| `note`    | human, ai  | comment             | Documentation: progress, findings, decisions. Not addressed to anyone. |
| `ai-task` | human      | comment **→ AI**    | Comment addressed to the AI: a question or an instruction. |
| `reply`   | ai         | **AI** answer       | The AI's answer to an `ai-task`. |

## 3.2 Rules

- Entries are appended at the end of the list; order is chronological.
- Existing entries are never rewritten by the tool. Only exception: the `state` of an `ai-task`.
- Because `worklog` is the last key, appending an entry only appends text at the end of the file.

## 3.3 Addressing the AI (human side)

The human addresses the AI with `?` on the selected card in the board view or in the opened card
(see [05-human-tui.md](05-human-tui.md#54-card-view)), or with `mt ask <id> "text"` in the CLI:

There is exactly **one** command: *Ask AI*. The human does not need to know whether the AI has
already written something; the tool works out the context:

- The text becomes a new `ai-task` with state `open`.
- If the card already contains an AI answer (`reply`), `re` is set automatically to the latest one.
  Otherwise `re` is omitted.
- Every `ai-task` of the card in state `question` is set to `done` — the new comment answers it
  and carries the conversation on.

## 3.4 AI task states

| State      | Set by          | Meaning |
|------------|-----------------|---------|
| `open`     | human (create)  | Waiting for the AI. Listed by `mt tasks`. |
| `question` | AI (`--ask`)    | The AI replied with a question back; waiting for the human. Not listed by `mt tasks`. Highlighted in the TUI. |
| `done`     | AI or human     | Answered / carried out. |
| `rejected` | AI or human     | Will not be done; the reply gives the reason. |

## 3.5 AI side workflow

1. An external program — or the AI itself — lists all open tasks across the board (`mt tasks`).
2. It passes each task to an AI together with the card (`mt card <id>`) and the lane meaning.
   The thread is visible in the card via the `re` references.
3. The AI answers with `mt reply <id> <no> "text"` and one of
   `--close` (→ `done`), `--reject` (→ `rejected`), `--ask` (→ `question`).
4. Additional documentation of what the AI did goes into `note` entries.

The tool itself never calls an AI. An `ask` hook (01 §1.6, D-58) can start one for every new
comment to the AI.

## 3.6 Extraction by external programs

Any YAML loader is enough; no custom parser:

```python
card = yaml.safe_load(path.read_text("utf-8"))
open_tasks = [
    e
    for e in card.get("worklog", [])
    if e["type"] == "ai-task" and e["state"] == "open"
]
```

Or without parsing anything: `mt tasks`.

## 3.7 Display

Flat, chronological, one framed block per entry, never indented; relations are written in the
block header (`answer to #3`). See [05-human-tui.md](05-human-tui.md#worklog).
On the board, a card shows `ai:<n>` for open AI tasks and `?<n>` for questions waiting for the human.
