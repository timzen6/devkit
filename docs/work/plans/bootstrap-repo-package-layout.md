# Plan: Bootstrap repo from template & switch to package layout (Issue 2.1)

GitHub issue: https://github.com/timzen6/devkit/issues/1

## 1. Goal & Scope

Turn the Streamlit-flavored `py-project-template` into a lean, stdlib-only `devkit` global CLI: strip all optional UI scaffolding and heavy runtime deps, and switch from the flat `src/` module layout to the standard installable `src/devkit/` package layout with an `argparse` subcommand skeleton.

**Out of scope:** any actual subcommand implementations (follow-up issues), changes to `.opencode/`, `opencode.json`, `.pre-commit-config.yaml`, ADR log, and the generic rules in `AGENTS.md` (only its Project-Specific Rules section changes).

## 2. Affected Files

**Delete:**
- `src/app/` (entire Streamlit MVC skeleton)
- `.streamlit/`
- `tests/test_app_smoke.py`
- `data/`
- `src/settings.py` (only consumer was `tests/test_smoke.py`; becomes unused once pydantic-settings is removed)
- `src/__init__.py` (flat-layout package marker; superseded by `src/devkit/__init__.py`)
- `.env.example` (orphaned once `settings.py` is gone — only documented `APP_ENV`/`LOG_LEVEL`)

**Create:**
- `src/devkit/__init__.py`
- `src/devkit/main.py` (moved from `src/main.py`, rewritten as subcommand skeleton)

**Modify:**
- `pyproject.toml` — see step 3
- `justfile` — drop `app` recipe, point mypy at `src/devkit`
- `.github/workflows/ci.yml` — drop `--extra ui` from `uv sync`
- `tests/test_smoke.py` — import from `devkit.main`, drop settings test
- `README.md` — rename project, drop UI/Streamlit mentions, update layout
- `docs/structure.md` — update layout tree and core principles (stdlib-first)
- `AGENTS.md` — fill in Project-Specific Rules (devkit = lightweight stdlib-first global CLI, overriding generic Polars/Pydantic/Loguru defaults)
- `uv.lock` — regenerate via `uv lock` after `pyproject.toml` changes (CI uses `uv sync --frozen`)

**Minor cleanups (same diff):** remove the `src/app/00_Startpage.py` per-file-ignore from `[tool.ruff.lint.per-file-ignores]`; optionally drop the `data/*` block from `.gitignore`.

## 3. Implementation Steps & Checkpoints

1. **Strip UI scaffolding:** delete `src/app/`, `.streamlit/`, `tests/test_app_smoke.py`, `data/`, `src/settings.py`, `src/__init__.py`, `.env.example`; remove `ui` optional-dependency group, the Ruff per-file-ignore, and the `app` recipe from `justfile`; remove `--extra ui` from `ci.yml`.
2. **Trim dependencies in `pyproject.toml`:** set `dependencies = []`, remove `[project.optional-dependencies]`, remove `[tool.uv.build-backend]`, rename project to `name = "devkit"`, update description, add `[project.scripts] devkit = "devkit.main:main"`.
3. **Switch to package layout:** `git mv src/main.py src/devkit/main.py`, create `src/devkit/__init__.py`, rewrite `main.py` as a clean `argparse` skeleton: `build_parser()` with `prog="devkit"` and a `subparsers` placeholder (no subcommands yet), `main(argv) -> int` returning 0, `if __name__ == "__main__": raise SystemExit(main())`. Stdlib only.
4. **Update tooling & tests:** `justfile` `check` recipe → `mypy src/devkit`; rewrite `tests/test_smoke.py` to `from devkit.main import main` with a single test asserting `main([]) == 0`; run `uv lock` to regenerate the lockfile.
5. **Update docs:** `README.md` (name, stack without Streamlit/Polars/Pydantic/Loguru, quickstart without `--extra ui`/`just app`, layout pointing at `src/devkit/`); `docs/structure.md` (new tree, stdlib-first core principles); `AGENTS.md` Project-Specific Rules section documenting devkit as a stdlib-first global CLI and explicitly overriding the generic Polars/Pydantic/Loguru conventions.
6. **Checkpoint:** pause here — user reviews the diff and runs the verification commands below before the PR is opened.

## 4. Verification

```bash
uv lock                       # regenerate lockfile after pyproject changes
uv sync --frozen              # must succeed with zero runtime deps
uv run just check             # ruff + mypy clean against src/devkit
uv run just test              # smoke test passes (imports devkit.main)
uv run devkit --help          # prints usage with subcommand placeholder
uv run python -c "import devkit.main; print(devkit.main.main([]))"   # 0
uv build                      # wheel builds via native uv_build src/devkit convention
```

Manual checks: `git status` shows only intended deletions/additions; no remaining references to `streamlit`, `polars`, `pydantic`, `loguru`, `src.main`, or `src/settings` anywhere (`grep -ri` over the repo excluding `.venv`/`.git`).
