"""``devkit repo-setup`` — idempotently harden a GitHub repo via ``gh api``.

Applies repo-level merge settings (including allowing auto-merge) and a single
``main-protection`` branch ruleset (create or update), warns about duplicate/legacy
protection, and can optionally strip the py-project-template Streamlit scaffolding
locally (``--no-streamlit``).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from devkit.commands.common import atomic_write_text, logger, run

DEFAULT_REQUIRED_CHECK = "quality-gate"
RULESET_NAME = "main-protection"

STREAMLIT_DIRS = ("src/app", ".streamlit")
STREAMLIT_FILES = ("tests/test_app_smoke.py",)


def _gh_api(
    args: list[str], cwd: Path | None = None, input_text: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run ``gh api <args>`` through the shared argv-list helper."""
    return run(["gh", "api", *args], cwd=cwd, input_text=input_text)


def _resolve_repo(repo_flag: str | None, repo_root: Path) -> str | None:
    """Resolve ``<owner>/<repo>`` from the flag or the current repo's GitHub remote."""
    if repo_flag:
        return repo_flag
    try:
        result = run(
            ["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"],
            cwd=repo_root,
        )
    except FileNotFoundError:
        logger.error("Required tool 'gh' not found on PATH. Install it and retry.")
        return None
    except subprocess.CalledProcessError as e:
        logger.error(
            "Could not auto-detect the GitHub repo from the current directory's remote "
            f"(gh exit {e.returncode}: {e.stderr.strip()}). Pass --repo <owner>/<repo> explicitly."
        )
        return None
    owner_repo = result.stdout.strip()
    if not owner_repo:
        logger.error("gh repo view returned an empty nameWithOwner; pass --repo <owner>/<repo>.")
        return None
    return owner_repo


def _merge_settings_payload() -> dict[str, Any]:
    """Enforce squash-only merging and allow, but do not enroll PRs in, auto-merge."""
    return {
        "allow_auto_merge": True,
        "allow_squash_merge": True,
        "allow_merge_commit": False,
        "allow_rebase_merge": False,
        "delete_branch_on_merge": True,
        "squash_merge_commit_title": "PR_TITLE",
        "squash_merge_commit_message": "PR_BODY",
    }


def _ruleset_payload(required_check: str | None) -> dict[str, Any]:
    """The ``main-protection`` ruleset payload; omits the status-check rule when None."""
    rules: list[dict[str, Any]] = [
        {"type": "deletion"},
        {"type": "non_fast_forward"},
        {
            "type": "pull_request",
            "parameters": {
                "required_approving_review_count": 0,
                "dismiss_stale_reviews_on_push": False,
                "require_code_owner_review": False,
                "require_last_push_approval": False,
                "required_review_thread_resolution": False,
            },
        },
    ]
    if required_check is not None:
        rules.append(
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "do_not_enforce_on_create": True,
                    "required_status_checks": [{"context": required_check}],
                },
            }
        )
    return {
        "name": RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "bypass_actors": [],
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "rules": rules,
    }


def _warn_other_branch_rulesets(rulesets: list[dict[str, Any]]) -> None:
    """Warn about branch rulesets devkit does not manage (never auto-delete)."""
    others = [r for r in rulesets if r.get("name") != RULESET_NAME and r.get("target") == "branch"]
    if others:
        listing = ", ".join(f"{r.get('name')} (id={r.get('id')})" for r in others)
        logger.warning(
            f"Found other branch ruleset(s) not managed by devkit: {listing}. "
            "Review them manually; devkit will not modify or delete them."
        )


def _has_legacy_protection(owner_repo: str, default_branch: str) -> bool:
    """True if legacy branch protection exists; 404 means none, other errors just warn."""
    try:
        _gh_api([f"/repos/{owner_repo}/branches/{default_branch}/protection"])
        return True
    except subprocess.CalledProcessError as e:
        stderr = e.stderr or ""
        if "Not Found" in stderr or "HTTP 404" in stderr:
            return False
        logger.warning(
            f"Could not check legacy branch protection on '{default_branch}' "
            f"(gh exit {e.returncode}): {stderr.strip()}"
        )
        return False


def _strip_streamlit_from_pyproject(text: str) -> str:
    """Drop the ``ui`` dependency group and the ``N999`` per-file-ignore from pyproject."""
    text = re.sub(r"(?m)^ui\s*=\s*\[[^\]]*\]\n?", "", text)
    text = re.sub(r"(?m)^[^\n]*N999[^\n]*\n?", "", text)
    # Drop the per-file-ignores header if the section is now empty.
    text = re.sub(r"(?ms)^\[tool\.ruff\.lint\.per-file-ignores\]\s*(?=(\[|\Z))", "", text)
    return text


def _strip_streamlit_from_ci_yml(text: str) -> str:
    """Drop ``--extra ui`` from CI workflow commands."""
    return re.sub(r"\s*--extra[ =]ui\b", "", text)


def _strip_streamlit_from_justfile(text: str) -> str:
    """Drop the ``app`` recipe block (header at column 0 plus indented body)."""
    return re.sub(r"(?m)^app[^\n]*\n(?:[ \t][^\n]*\n?)*", "", text)


def _strip_streamlit(repo_root: Path, dry_run: bool) -> list[str]:
    """Remove Streamlit scaffolding; returns human-readable descriptions of removals.

    In ``dry_run`` nothing is deleted or written — planned removals are only reported.
    Text files are rewritten via ``atomic_write_text`` only when content actually changed.
    """
    removed: list[str] = []
    for rel in STREAMLIT_DIRS:
        path = repo_root / rel
        if path.is_dir():
            if not dry_run:
                shutil.rmtree(path)
            removed.append(f"{rel}/")
    for rel in STREAMLIT_FILES:
        path = repo_root / rel
        if path.is_file():
            if not dry_run:
                path.unlink()
            removed.append(rel)

    pyproject = repo_root / "pyproject.toml"
    if pyproject.is_file():
        original = pyproject.read_text(encoding="utf-8")
        stripped = _strip_streamlit_from_pyproject(original)
        if stripped != original:
            if not dry_run:
                atomic_write_text(pyproject, stripped)
                logger.info("pyproject.toml modified — run `uv lock` to refresh uv.lock.")
            removed.append("pyproject.toml (ui dependency group + N999 per-file-ignore)")

    ci_yml = repo_root / ".github" / "workflows" / "ci.yml"
    if ci_yml.is_file():
        original = ci_yml.read_text(encoding="utf-8")
        stripped = _strip_streamlit_from_ci_yml(original)
        if stripped != original:
            if not dry_run:
                atomic_write_text(ci_yml, stripped)
            removed.append(".github/workflows/ci.yml (--extra ui)")

    justfile = repo_root / "justfile"
    if justfile.is_file():
        original = justfile.read_text(encoding="utf-8")
        stripped = _strip_streamlit_from_justfile(original)
        if stripped != original:
            if not dry_run:
                atomic_write_text(justfile, stripped)
            removed.append("justfile (app recipe)")

    return removed


def run_repo_setup(
    repo_root: Path,
    repo: str | None,
    dry_run: bool,
    required_check: str | None,
    no_required_check: bool,
    no_streamlit: bool,
) -> int:
    """Harden a GitHub repo idempotently. Returns the exit code."""
    if shutil.which("gh") is None:
        logger.error(
            "GitHub CLI 'gh' not found on PATH. Install it from https://cli.github.com/ and retry."
        )
        return 1

    owner_repo = _resolve_repo(repo, repo_root)
    if owner_repo is None:
        return 1

    required = None if no_required_check else (required_check or DEFAULT_REQUIRED_CHECK)

    try:
        default_branch = _gh_api([f"/repos/{owner_repo}", "--jq", ".default_branch"]).stdout.strip()
        rulesets = json.loads(_gh_api([f"/repos/{owner_repo}/rulesets"]).stdout)
    except FileNotFoundError:
        logger.error("Required tool 'gh' not found on PATH. Install it and retry.")
        return 1
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to inspect {owner_repo} (gh exit {e.returncode}): {e.stderr.strip()}")
        return 1
    except json.JSONDecodeError:
        logger.error(f"Could not parse ruleset list for {owner_repo} as JSON.")
        return 1

    existing = next((r for r in rulesets if r.get("name") == RULESET_NAME), None)
    _warn_other_branch_rulesets(rulesets)
    if _has_legacy_protection(owner_repo, default_branch):
        logger.warning(
            f"Legacy branch protection is enabled on '{default_branch}' of {owner_repo}. "
            "devkit uses rulesets instead and will not remove it; review it manually."
        )

    settings_payload = _merge_settings_payload()
    ruleset_payload = _ruleset_payload(required)

    if dry_run:
        action = "update (PUT)" if existing else "create (POST)"
        ruleset_id = existing.get("id") if existing else None
        logger.info(f"[dry-run] Target repo: {owner_repo} (default branch: {default_branch})")
        logger.info(f"[dry-run] Would PATCH /repos/{owner_repo} with:")
        print(json.dumps(settings_payload, indent=2))
        logger.info(f"[dry-run] Would {action} ruleset '{RULESET_NAME}' (id={ruleset_id}) with:")
        print(json.dumps(ruleset_payload, indent=2))
        if no_streamlit:
            planned = _strip_streamlit(repo_root, dry_run=True)
            if planned:
                logger.info(f"[dry-run] Would remove Streamlit scaffolding: {', '.join(planned)}")
            else:
                logger.info("[dry-run] No Streamlit scaffolding present (already absent).")
        logger.info("[dry-run] No changes were made.")
        return 0

    try:
        _gh_api(
            ["-X", "PATCH", f"/repos/{owner_repo}", "--input", "-"],
            input_text=json.dumps(settings_payload),
        )
        if existing:
            ruleset_id = existing.get("id")
            _gh_api(
                ["-X", "PUT", f"/repos/{owner_repo}/rulesets/{ruleset_id}", "--input", "-"],
                input_text=json.dumps(ruleset_payload),
            )
        else:
            _gh_api(
                ["-X", "POST", f"/repos/{owner_repo}/rulesets", "--input", "-"],
                input_text=json.dumps(ruleset_payload),
            )
    except FileNotFoundError:
        logger.error("Required tool 'gh' not found on PATH. Install it and retry.")
        return 1
    except subprocess.CalledProcessError as e:
        logger.error(f"gh api failed (exit {e.returncode}): {e.stderr.strip()}")
        return 1

    logger.info(
        f"{owner_repo}: merge settings applied; ruleset '{RULESET_NAME}' "
        f"{'updated' if existing else 'created'}."
    )

    if no_streamlit:
        removed = _strip_streamlit(repo_root, dry_run=False)
        if removed:
            logger.info(f"Removed Streamlit scaffolding: {', '.join(removed)}")
        else:
            logger.info("No Streamlit scaffolding found (already absent).")

    return 0
