# flow – der incc-Ablauf auf dem mt-Board

Ersetzt den Trello-Manager. Arend arbeitet in mt (`D:\tasks\incc`); flow erledigt die Jira-/GitLab-
Schritte, aber **nur** dort, wo das Board sie per Hook auslöst. Sonst passiert nichts automatisch.

## Regeln (Hooks in `D:\tasks\incc\.board.yaml`)

| Auslöser | flow |
|---|---|
| `mt ui` läuft: beim Start und alle 15 min | `flow sync`: Tickets im aktuellen Sprint, mir zugewiesen, Status To Do → Karte nach **Backlog** (liegt sie in Wanted: verschieben; gibt es keine: in Wanted anlegen, dann nach Backlog). Jedes Ticket nur einmal (`.mt/flow-synced.txt`), danach bleibt die Karte, wo Arend sie hinlegt. |
| Karte Backlog → In Progress | `flow start`: Jira → *In Arbeit* |
| Karte Review → Done | `flow handover`: nennt Arends letzte Notiz Gregor, Simon oder Tim → Jira *To Merge* + zugewiesen + Kommentar, MR: Reviewer = Kollege, Draft weg. Ohne Namen: nichts (nur eine Notiz, warum). |
| Kommentar an die KI (`?` in `mt ui` oder `mt ask`, Hook `ask`) | `flow ask`: startet `claude -p` im Hintergrund (als `MT_ACTOR=ai`), aus Kostengründen mit **Haiku** (anderes Modell: Umgebungsvariable `FLOW_ASK_MODEL`, z. B. `sonnet`). Claude liest die Karte und antwortet mit `mt reply` im Worklog (`--close`, bei Rückfragen `--ask`). Eine Unterhaltung pro Karte (`.mt/flow-ask/<id>.session`), der nächste Kommentar setzt sie fort. Jira/GitLab nur nach Freigabe: Claude legt den Entwurf als Rückfrage vor, du antwortest mit einem neuen Kommentar. |
| `/mr`-Skill | `flow review INCA-1234 <MR-URL>`: Karte nach Review, MR-Link als Notiz (Jira *To Merge* setzt der Skill selbst). |

Nur Karten mit Jira-Key im Titel (`INCA-…`, `IATSD-…`) zählen; andere Karten lässt flow in Ruhe.
Was flow getan hat (oder warum nicht), steht als Notiz `flow: …` auf der Karte; die Ausgabe der
Hooks landet in `D:\tasks\incc\.mt\hooks.log`.

```yaml
hooks:
  move:
    - {from: Backlog, to: In Progress, run: flow start}
    - {from: Review, to: Done, run: flow handover}
  every:
    - {minutes: 15, run: flow sync}
  ask:
    - {run: flow ask}
```

## Befehle (auch von Hand)

```
flow sync                       # sofort abgleichen
flow start [INCA-1234]          # ohne Key: die Karte des Hooks (MT_CARD_ID)
flow handover [INCA-1234]
flow review INCA-1234 <MR-URL>
flow ask                        # offene KI-Kommentare der Karte MT_CARD_ID beantworten lassen
```

Board: `--board`, sonst `MT_BOARD`, sonst wie `mt` (aktuelles Verzeichnis aufwärts).

## Zugänge

- Jira: über die `jira`-CLI (`D:\projects\libraries\interfaces\jira`, `~\.jira-credential.xml`).
  flow ruft `jira.py` direkt mit Python auf, nicht `jira.cmd` (cmd.exe zerlegt URLs an `&`).
- GitLab: über die `glab`-CLI (`glab mr …`, Projekt `IAT/ncap-calculator`); angemeldet an iatgit
  (`glab auth status`), Token aus `GITLAB_TOKEN`. Reviewer werden per GitLab-Benutzername gesetzt
  (`flow/config.py`).
- Kein Trello mehr.

## Installation

`uv tool install --editable D:\projects\libraries\interfaces\mytrello\hooks\flow` → `flow.exe` in
`~\.local\bin`. flow liegt im mytrello-Repo und nutzt mytrello von dort (`../..`, editable).
Die Hook-Konfiguration des Boards als Vorlage: `../incc.board.yaml`.
Code-Änderungen wirken sofort. Tests: `uv run pytest`.
