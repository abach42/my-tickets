# Hooks

Commands that boards start through their `hooks` section (`.board.yaml`, spec 01 §1.6).
They are separate projects with their own `pyproject.toml`; mt does not depend on them, and the
coding standards of 09 bind mt only.

| Path | Content |
|---|---|
| [`flow/`](flow/README.md) | `flow`: the incc workflow (Jira, GitLab, headless Claude for comments to the AI) |
| [`incc.board.yaml`](incc.board.yaml) | Copy of the incc board settings (`D:\tasks\incc\.board.yaml`) that wire `flow` in |

`incc.board.yaml` is a copy: the board reads its own `.board.yaml`. After changing one, copy it over.
