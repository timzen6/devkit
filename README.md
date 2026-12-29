# devkit

A lightweight, stdlib-first global CLI tool built around [`uv`](https://docs.astral.sh/uv/),
Python 3.12, Ruff, MyPy, and Pytest. No runtime dependencies.

## Stack

- **Package & dependency management:** `uv` (`pyproject.toml` + `uv.lock`)
- **Python:** 3.12 (see `.python-version`) — stdlib only (`argparse`, `pathlib`, `subprocess`, `tomllib`)
- **Lint & format:** Ruff (`line-length = 100`, rules `E, W, F, I, B, UP, N`)
- **Type checking:** MyPy (`strict = true`)
- **Tests:** Pytest (`tests/`)
- **Task runner:** `just` (see `justfile`)

## Installation

Install `devkit` globally on any machine with [`uv`](https://docs.astral.sh/uv/):

```bash
# Global install directly from GitHub
uv tool install git+https://github.com/timzen6/devkit.git

# Update to the latest version later
uv tool upgrade devkit

# Development: editable install from a local clone
uv tool install -e .
```

If `devkit` is not found on `PATH` after installing, run `uv tool update-shell` and
restart your shell (or `source ~/.zshenv`), so uv's tool bin directory is on `PATH`.

## Quickstart

```bash
# Install dependencies (zero runtime deps)
uv sync

# Lint, format check, and type-check
uv run just check

# Run the test suite
uv run just test

# Run the CLI
uv run devkit --help
```

## CLI usage

`devkit` works from anywhere inside a target Git repository (repo root is
discovered via `git rev-parse --show-toplevel`):

```bash
devkit context                      # bundle context docs into llm_inputs/context.md + clipboard
devkit context --files AGENTS.md README.md --no-clipboard
devkit new-branch feat/my-feature   # validate, create from origin/main, and push with upstream
devkit new-branch feat/my-feature --base origin/develop --no-push
devkit pr-diff                      # PR diff report vs origin/main -> llm_inputs/pr_context_report.txt
devkit pr-diff --base origin/develop --no-fetch --no-clipboard
devkit pr-diff --base origin/main --output - --no-fetch --no-clipboard
devkit project-export 2             # GitHub Project items -> llm_inputs/project_items.json
devkit repo-setup                   # configure squash-only merging, auto-merge, and main-protection
devkit repo-setup --dry-run         # print planned gh api payloads without mutating anything
devkit repo-setup --repo o/r --no-required-check --no-streamlit
```

`pr-diff --output -` writes the complete report to stdout without creating a report file or
copying to the clipboard. Diagnostics stay on stderr.

`new-branch` rejects invalid names and branches that already exist locally or on the remote. It
allows staged, unstaged, and untracked files to remain in the working tree; Git still prevents
checkout if it would overwrite conflicting changes. The command fetches the selected base, creates
and checks out the branch from `<remote>/<base>`, then pushes with upstream tracking unless
`--no-push` is given. `--base` accepts either `main` or `origin/main` form; `--remote` selects the
remote (default: `origin`). Unexpected Git and network failures retain their original exit status.

`repo-setup` is idempotent: it PATCHes the repo merge settings to enable **Allow
auto-merge**, squash-only merging, and `delete_branch_on_merge`. Allowing auto-merge
does not enroll individual PRs; it lets users select auto-merge on a PR, which then
merges after required checks pass. The command also creates or updates a single
`main-protection` branch ruleset on the default branch (blocks deletion/force-push,
requires a PR, requires the `quality-gate` status check unless `--no-required-check`).
Duplicate rulesets and legacy branch protection are reported as warnings, never
auto-deleted. `--no-streamlit` strips the template's optional Streamlit scaffolding
(`src/app/`, `.streamlit/`,
`tests/test_app_smoke.py`, `ui` dependency group + `N999` ignore, `--extra ui` in CI,
`app` just recipe) and reminds you to run `uv lock`.

File outputs are written atomically (`.tmp` → rename) with explicit UTF-8;
clipboard copying uses `pbcopy`/`clip`/`wl-copy`/`xclip` and degrades to a
stderr note on headless systems. Status notes go to stderr without log prefixes.

### `[tool.devkit]` configuration

Optional, read from the target repo's `pyproject.toml` (defaults shown):

```toml
[tool.devkit]
context_docs = ["README.md", "docs/structure.md", "docs/adr/decisions.md"]
output_dir = "llm_inputs"
pr_diff_excludes = ["uv.lock", "data/*", "llm_inputs/*"]
base_branch = "origin/main"   # overridable via --base or BASE_BRANCH env var
```

Missing context files are skipped with a note; `--files` overrides `context_docs`.

## Layout

- `src/devkit/` — installable package (`main.py` CLI wiring, `config.py`, `clipboard.py`, `commands/`; `devkit` console script via `[project.scripts]`)
- `tests/` — Pytest suite
- `AGENTS.md` — AI agent conventions & rules (loaded via `opencode.json` instructions)
- `.opencode/commands/` — custom OpenCode slash commands (`/plan-feature`, `/implement-plan`, `/sync-template`)
- `docs/` — documentation: map & lifecycle rules (`docs/README.md`), architecture skeleton (`docs/structure.md`), ADR log (`docs/adr/decisions.md`), transient work docs (`docs/work/`)
- `.github/workflows/ci.yml` — CI quality gate (lint + type-check + tests)
