# Template Drift Report — 2026-12-18

- **Template compared:** local sibling `../py-project-template` @ `d7e1549` (clean, on `main`, remote `timzen6/py-project-template`)
- **Target repo:** `devkit` @ `2b3e58c` on `main` (clean working tree)
- **Method:** `git ls-files` of both repos + `diff -u` on every shared template-owned file

## Missing (in template, absent here)

| File | Delta |
| :--- | :--- |
| `.opencode/commands/fix-ci.md` | New template slash command: inspect latest failing `ci.yml` run via `gh run list` / `gh run view --log-failed`, fix root cause, verify with `uv run just check && uv run just test`. |
| `.opencode/commands/review.md` | New template slash command: read-only review of the branch diff vs `origin/main` (plan agent), severity-grouped findings. |
| `opencode.jsonc` (as a rename) | Template migrated `opencode.json` → `opencode.jsonc` (JSONC, comments allowed). devkit still has `opencode.json`. See Outdated for content delta. |

## Outdated (present here, differs from template)

| File | Delta summary |
| :--- | :--- |
| `.opencode/commands/sync-template.md` | Template now presents the Step 1 report **in the conversation** and embeds it in the PR body in a `<details>` block, deleting any committed `template-drift-*.md` (Step 2 item 4). devkit's copy instead **writes the report to `docs/work/reviews/template-drift-<YYYY-MM-DD>.md` and commits it with the applied changes**. Note: the current session's instructions match devkit's version, not the template's. |
| `opencode.json` (vs template `opencode.jsonc`) | Template: renamed to `.jsonc` with explanatory comments; default models changed to `mistral/mistral-5-flash` + `mistral/mistral-5-nano`; added `gh run list*` / `gh run view*` bash allowlist (powers `/fix-ci`) and keeps `"uv run just check*"` with the wildcard. devkit keeps the old name, its own models (`mistral-large-4` / `mistral-small-2603`), lacks the `gh run *` entries, and has `"uv run just check"` without the wildcard. Model choice is project-specific; the rename, comments, and allowlist entries are drift. |
| `AGENTS.md` | Template added a generic rule: **"Clean bash commands"** (never prepend `cd <path> &&`; no `&&`/`;` chaining or `tail`/`head` pipes). devkit's copy lacks this bullet. The filled-in **Project-Specific Rules** section is intentional (see below). |
| `docs/README.md` | Template updated the `work/reviews/` row ("template sync reports are PR-only") and the drift-report lifecycle paragraph: report shown in conversation, embedded in PR body, committed report file deleted before the sync PR. devkit's copy describes the write-and-commit flow. |

## Intentionally Project-Specific (do NOT change)

- `README.md` — fully rewritten for the devkit CLI (install via `uv tool`, subcommand docs, `[tool.devkit]` config).
- `pyproject.toml` — `name = "devkit"`, `dependencies = []`, `[project.scripts] devkit`, native uv_build src-layout (no `module-root`/`module-name = "src"`), no `ui` extra, no `N999` per-file-ignore.
- `uv.lock` — regenerated for the zero-dependency package (same lockfile mechanics/format; content driven by `pyproject.toml`).
- `justfile` — `mypy src/devkit` instead of `mypy src`; no `app` (Streamlit) recipe.
- `.github/workflows/ci.yml` — `uv sync --frozen` without `--extra ui` (no UI extra exists).
- `.gitignore` — lacks the template's `data/*` and `.streamlit/secrets.toml` entries (no data dir / no Streamlit scaffolding).
- `docs/structure.md` — documents the devkit layout (`src/devkit/…`) instead of the template skeleton; drops the Streamlit MVC section.
- `tests/test_smoke.py` — tests the devkit CLI entrypoint and subcommand `--help` instead of template `src.main` / `src.settings`.
- `AGENTS.md` → Project-Specific Rules section — filled in with devkit rules (stdlib-only, no Streamlit, subcommands).
- Absent **by design** (skeleton stripped via `repo-setup --no-streamlit` / zero-dep choice): `src/main.py`, `src/settings.py`, `src/__init__.py`, `src/app/**`, `.streamlit/config.toml`, `data/.gitkeep`, `.env.example`, `tests/test_app_smoke.py`, `.opencode/skills/streamlit-mvc/SKILL.md`.
- devkit-only files outside template scope: `src/devkit/**`, `tests/test_clipboard.py`, `tests/test_commands.py`, `tests/test_config.py`, `tests/test_repo_setup.py`.

## No drift (identical to template)

`.github/dependabot.yml`, `.opencode/commands/implement-plan.md`, `.opencode/commands/plan-feature.md`, `.opencode/commands/ship.md`, `.pre-commit-config.yaml`, `.python-version`, `LICENSE`, `docs/adr/decisions.md`, `docs/work/{ideas,plans,reviews}/.gitkeep`.
