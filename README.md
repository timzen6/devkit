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

## Layout

- `src/devkit/` — installable package (`devkit.main` CLI entrypoint, `devkit` console script via `[project.scripts]`)
- `tests/` — Pytest suite
- `AGENTS.md` — AI agent conventions & rules (loaded via `opencode.json` instructions)
- `.opencode/commands/` — custom OpenCode slash commands (`/plan-feature`, `/implement-plan`, `/sync-template`)
- `docs/` — documentation: map & lifecycle rules (`docs/README.md`), architecture skeleton (`docs/structure.md`), ADR log (`docs/adr/decisions.md`), transient work docs (`docs/work/`)
- `.github/workflows/ci.yml` — CI quality gate (lint + type-check + tests)
