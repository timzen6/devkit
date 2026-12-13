# Template Drift Report — 2026-12-13

Comparison of `devkit` against upstream template `../py-project-template` (local sibling).
Read-only scan; no files were modified.

## Missing (present in template, absent here)

- `.opencode/commands/ship.md` — template slash command; genuinely absent, candidate for sync.
- `.env.example` — template placeholder for env vars; devkit is stdlib-only with no settings module, so absence is likely by design (see below).
- `data/.gitkeep` — template `data/` scaffold; devkit has no `data/` directory.
- Streamlit skeleton: `src/main.py`, `src/settings.py`, `src/app/`, `.streamlit/config.toml`, `tests/test_app_smoke.py` — removed via `repo-setup --no-streamlit`; see Intentionally Project-Specific.

## Outdated (present here, differing from template)

- `AGENTS.md` — template added two generic git rules devkit lacks: "Always branch from fresh `origin/main`" and "Stay on the existing branch for follow-ups". Candidate for sync (generic rules only; the Project-Specific Rules section must stay).
- `opencode.json` — template now pins `model` / `small_model`, adds a `build` agent with `edit`/`write` permissions, and allows `git fetch origin main`. Devkit's copy lacks all of these. Candidate for sync.
- `.opencode/commands/implement-plan.md` — template evolved to a direct-to-PR flow (no mid-flight checkpoints, plan file deleted + embedded in PR body before opening the PR, branch from `origin/main`). Devkit still has the older step-by-step variant.
- `.opencode/commands/plan-feature.md` — template no longer requires routine checkpoints (only high-risk decisions); devkit still asks for explicit checkpoints.
- `docs/README.md` — template's plan-lifecycle wording matches the new `implement-plan` behavior; devkit has the older wording.
- `.github/workflows/ci.yml`, `justfile`, `.gitignore`, `pyproject.toml`, `uv.lock`, `README.md`, `docs/structure.md`, `llm_inputs/pr_context_report.txt` — differ, but the deltas are project-driven (see below).

## Intentionally Project-Specific (do NOT change)

- `AGENTS.md` — **Project-Specific Rules** section documents devkit (stdlib-only, no Polars/pydantic/loguru/Streamlit, subcommands).
- `pyproject.toml` — name `devkit`, `dependencies = []`, `[project.scripts] devkit`, no `ui` extra, no `src`-layout build backend, mypy path differences.
- `uv.lock` — regenerated for zero runtime dependencies.
- `justfile` — `mypy src/devkit` instead of `mypy src`; no `app` recipe.
- `.github/workflows/ci.yml` — `uv sync --frozen` without `--extra ui`.
- `.gitignore` — no `data/` or `.streamlit/secrets.toml` entries (no such dirs).
- `README.md`, `docs/structure.md` — rewritten for the devkit CLI layout and install flow.
- `src/devkit/` package, `tests/test_*.py`, `llm_inputs/context.md` — project code, not template-owned.
- Removed Streamlit skeleton (`src/app/`, `src/main.py`, `src/settings.py`, `.streamlit/`, `tests/test_app_smoke.py`) and `.env.example` — deliberate per the stdlib-only, no-UI project rules.

## Suggested sync candidates

1. `AGENTS.md`: add the two new generic git rules (keep Project-Specific section untouched).
2. `opencode.json`: add model pins, `build` agent permissions, `git fetch origin main` permission.
3. `.opencode/commands/implement-plan.md` + `plan-feature.md` + `docs/README.md`: adopt template's direct-to-PR wording.
4. Add `.opencode/commands/ship.md`.
