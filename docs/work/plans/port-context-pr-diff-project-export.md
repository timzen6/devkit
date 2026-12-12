# Plan: Port `context`, `pr-diff` & `project-export` subcommands (Issue 2.2)

GitHub issue: https://github.com/timzen6/devkit/issues/2 (verified open, scope matches)

Reference (read-only, never modify): `../depot-dashboard/src/dev_commands.py` + `../depot-dashboard/tests/test_dev_commands.py`.

## 1. Goal & Scope

Port the three developer-workflow subcommands from `depot-dashboard`'s `dev_commands.py` into devkit as `devkit context`, `devkit pr-diff`, and `devkit project-export` — stdlib-only (no `pyperclip`/`loguru`), configurable via optional `[tool.devkit]` in the target repo's `pyproject.toml`, with repo-root discovery so `devkit` works from anywhere inside a target Git repo.

**Out of scope:** any changes inside `../depot-dashboard/`; new subcommands beyond these three; changing the generic AGENTS.md rules; `gh` auth flow changes beyond porting the fallback.

## 2. Affected Files

**Create:**
- `src/devkit/config.py` — repo-root discovery (`git rev-parse --show-toplevel`, fallback: walk up to `.git`/`pyproject.toml`, else cwd), `[tool.devkit]` loading via stdlib `tomllib`, defaults (`context_docs`, `output_dir="llm_inputs"`, `pr_diff_excludes`, `base_branch="origin/main"`), base resolution precedence `--base` flag > `BASE_BRANCH` env > config > default
- `src/devkit/clipboard.py` — stdlib `subprocess` clipboard helper (`pbcopy` macOS / `clip` Windows / `wl-copy` then `xclip` Linux), headless fallback: no crash, print note (optionally write payload file + print path)
- `src/devkit/commands/__init__.py`, `src/devkit/commands/context.py`, `src/devkit/commands/pr_diff.py`, `src/devkit/commands/project_export.py` — ported command logic; shared helpers (`_run` argv-list subprocess w/ `encoding="utf-8"`, atomic `.tmp` → `Path.replace()` writes, UTC timestamp) in `src/devkit/commands/common.py`; loguru → stdlib `logging`
- `tests/test_config.py`, `tests/test_clipboard.py`, `tests/test_commands.py` — ported/adapted from `test_dev_commands.py` (`tmp_path`, `monkeypatch`, patched `subprocess.run`/`shutil.which`)

**Modify:**
- `src/devkit/main.py` — wire `argparse` subparsers: `context [--files ...] [--output ...] [--no-clipboard]`, `pr-diff [--base ...] [--output ...] [--no-fetch] [--no-clipboard]`, `project-export <project_number> [--owner ...] [--output ...] [--no-clipboard]`; return command exit codes from `main()`
- `tests/test_smoke.py` — keep, plus subcommand help smoke (`main(["context", "--help"])` raises SystemExit 0 via argparse)
- `README.md` — CLI usage section + `[tool.devkit]` example block
- `docs/structure.md` — updated module tree (`config.py`, `clipboard.py`, `commands/`)
- `AGENTS.md` Project-Specific Rules — one line noting the three subcommands (optional, keep short)

**Delete:** nothing.

## 3. Implementation Steps & Checkpoints

1. **`config.py`:** repo-root discovery + `tomllib` load of `[tool.devkit]` with the documented defaults; skip-absent-`pyproject.toml` gracefully; base-branch precedence chain. Unit tests first or alongside.
2. **`clipboard.py`:** platform detection via `sys.platform`/`shutil.which`, argv-list `subprocess.run`, headless fallback never raises. Unit tests with mocked `subprocess.run`/`shutil.which`.
3. **`commands/` package:** port `dev_context` → `context.py` (missing context files are **skipped with a printed note**, not fatal — per issue; `--files` overrides `context_docs`), `dev_pr_diff` → `pr_diff.py` (excludes from config as `:(exclude)<pattern>` pathspecs, fetch only for `remote/branch` bases unless `--no-fetch`), `dev_project_export` → `project_export.py` (`gh project item-list`, owner via `--owner` > `gh api user --jq .login` > fallback). Shared hardening in `common.py`: argv lists only (never `shell=True`), `encoding="utf-8"`, atomic writes.
4. **`main.py` wiring:** subparsers per command above, dispatch to command modules, `main()` returns int exit code. **Checkpoint:** run `devkit context --help`, `devkit pr-diff --help`, `devkit project-export --help` and a real `devkit context --no-clipboard` inside this repo; user reviews output.
5. **Tests:** port `test_dev_commands.py` cases to `tests/test_commands.py` (payload content, missing-file skip, clipboard skip, `gh` transform + argv assertion, `gh`-missing exit, fetch/no-fetch/local-base, exclude pathspecs present without quotes, atomic write) + new `test_config.py` (defaults, `[tool.devkit]` overrides, env/flag precedence, missing pyproject) + `test_clipboard.py` (each platform binary, headless fallback). **Checkpoint:** `uv run just test` fully green, user reviews coverage.
6. **Docs:** README usage + `[tool.devkit]` example; `docs/structure.md` tree. **Checkpoint:** user reviews diff, then PR.

## 4. Verification

```bash
uv run just check                 # ruff + mypy strict on src/devkit
uv run just test                  # full suite incl. ported tests
uv run devkit --help              # lists context, pr-diff, project-export
uv run devkit context --no-clipboard --output /tmp/ctx.md   # inside this repo
cat /tmp/ctx.md                   # contains README.md, docs/structure.md sections
uv run devkit pr-diff --no-clipboard --base origin/main --output /tmp/pr.txt
uv run devkit project-export 1 --no-clipboard --output /tmp/items.json   # needs gh auth
```

Manual checks: run `devkit context` from a subdirectory of a repo (root discovery works); run outside any git repo (cwd fallback + note); headless clipboard fallback prints a note and exits 0; `grep -rn "pyperclip\|loguru\|shell=True" src/ tests/` returns nothing.
