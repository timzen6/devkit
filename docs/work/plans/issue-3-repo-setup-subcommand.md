# Plan: Issue #3 — idempotent `devkit repo-setup` subcommand

## 1. Goal & Scope

Add `devkit repo-setup`, a single idempotent command that hardens a GitHub repository via
`gh api` (repo merge-settings `PATCH` + `main-protection` branch ruleset create-or-update),
with `--dry-run`, `--required-check` / `--no-required-check`, and an optional `--no-streamlit`
flag that cleanly strips the py-project-template Streamlit scaffolding locally.

**Out of scope:** auto-deleting unknown rulesets or legacy branch protection (warn only);
creating/modifying a GitHub Issue (Issue #3 already exists); workflow or secret changes;
any runtime dependency (`dependencies = []` stays).

## 2. Affected Files

| File | Change |
|---|---|
| `src/devkit/commands/common.py` | Extend `run()` with `input_text: str | None = None` (feeds `gh api --input -`) |
| `src/devkit/commands/repo_setup.py` | **Create** — all repo-setup logic |
| `src/devkit/main.py` | Wire `repo-setup` subparser + `_cmd_repo_setup` handler |
| `tests/test_repo_setup.py` | **Create** — unit tests (mock `subprocess.run` / `shutil.which`, `tmp_path` fixtures) |
| `tests/test_smoke.py` | Add `"repo-setup"` to the `--help` parametrize list |
| `README.md` | Document `repo-setup` in CLI usage |
| `docs/structure.md` | Add `repo_setup.py` + updated subcommand list |
| `AGENTS.md` | Mention `repo-setup` in the Project-Specific Rules subcommand list |

## 3. Implementation Steps & Checkpoints

1. **`common.py`:** add `input_text: str | None = None` to `run()`; pass `input=input_text`
   to `subprocess.run` (argv-list only, never shell interpolation).
2. **`repo_setup.py`** — `run_repo_setup(repo_root, repo, dry_run, required_check,
   no_required_check, no_streamlit) -> int`:
   - `shutil.which("gh")` is None → error, return 1.
   - Resolve `<owner>/<repo>`: `--repo` wins; else
     `gh repo view --json nameWithOwner --jq .nameWithOwner` (cwd=repo_root).
     `FileNotFoundError`/`CalledProcessError` → clear error, return 1 (decided: hard error).
   - Default branch via `gh api repos/{o}/{r} --jq .default_branch` (for the legacy
     protection check).
   - **Merge settings:** `gh api -X PATCH /repos/{o}/{r} --input -` with fixed payload
     (`allow_squash_merge: true`, `allow_merge_commit: false`, `allow_rebase_merge: false`,
     `delete_branch_on_merge: true`, `squash_merge_commit_title: "PR_TITLE"`,
     `squash_merge_commit_message: "PR_BODY"`).
   - **Ruleset:** `GET /repos/{o}/{r}/rulesets`; find `"main-protection"` → absent: `POST`,
     present: `PUT /repos/{o}/{r}/rulesets/{id}`. Payload builder
     `_ruleset_payload(required_check: str | None)` emits `deletion`, `non_fast_forward`,
     `pull_request` (all review params `false`/`0`), and `required_status_checks`
     (`do_not_enforce_on_create: true`, `strict_required_status_checks_policy: false`,
     one `required_status_checks` entry with `context=<required_check>`) — the last rule is
     omitted when `--no-required-check`. `bypass_actors: []`,
     `conditions.ref_name.include: ["~DEFAULT_BRANCH"]`, `enforcement: "active"`.
   - **Warnings (stderr, never auto-delete):** any other branch rulesets (name + id), and
     legacy protection via `GET /repos/{o}/{r}/branches/{default_branch}/protection`
     (`CalledProcessError` → treat as none/404).
   - **`--dry-run`:** print planned actions (PATCH payload, ruleset create-vs-update +
     full JSON payload, planned local removals) and mutate nothing — no gh mutations, no
     local file changes.
   - **`--no-streamlit`:** `_strip_streamlit(repo_root, dry_run) -> list[str]` removes, if
     present: `src/app/`, `.streamlit/`, `tests/test_app_smoke.py`; regex/line-edits
     (stdlib `re`, tomllib can't write) `pyproject.toml` (drop `ui` optional-dependency
     group + `N999` per-file-ignore), `.github/workflows/ci.yml` (drop `--extra ui`),
     `justfile` (drop `app` recipe). Print a concise removed-items summary; skip cleanly
     (note "already absent") when nothing matches.
3. **`main.py`:** add `repo-setup` subparser — `--repo`, `--dry-run`, mutually exclusive
   `--required-check <name>` (default `"quality-gate"`) / `--no-required-check`,
   `--no-streamlit`; handler resolves `find_repo_root()` and calls `run_repo_setup`.
4. **`tests/test_repo_setup.py`:** mock `subprocess.run` + `shutil.which`; cover create vs.
   update idempotency (assert POST vs PUT on second run), `--dry-run` (assert no mutating
   gh call), `--no-required-check` (rule absent from payload), duplicate-ruleset warning,
   legacy-protection warning, `gh` missing → 1, `gh` `CalledProcessError` → 1,
   `--no-streamlit` against a `tmp_path` fixture mimicking py-project-template (and the
   already-stripped case).
5. **Docs:** `test_smoke.py` parametrize, `README.md`, `docs/structure.md`, `AGENTS.md`.
6. **Checkpoint:** run the full verification suite (section 4) and review diff before
   handing off — pause here for user feedback.

## 4. Verification

```bash
uv run just check          # ruff + mypy strict
uv run just test           # full pytest suite
uv run pytest tests/test_repo_setup.py -v
uv run devkit repo-setup --help
# Manual (against a scratch clone of py-project-template, not this repo):
uv run devkit repo-setup --dry-run                 # full payloads, no mutations
uv run devkit repo-setup --dry-run --no-streamlit  # planned local removals listed
uv run devkit repo-setup --repo <owner>/<scratch> --no-streamlit   # real run, then re-run to confirm idempotency
```
