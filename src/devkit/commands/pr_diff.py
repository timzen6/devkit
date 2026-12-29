"""``devkit pr-diff`` — structured PR diff report against a base branch."""

import subprocess
import sys
from pathlib import Path

from devkit.clipboard import copy_to_clipboard
from devkit.commands.common import atomic_write_text, logger, resolve_output, run, utc_timestamp
from devkit.config import DevkitConfig


def _parse_remote_base(base: str) -> tuple[str, str] | None:
    """Split a 'remote/branch' base into (remote, branch); None for local branches."""
    if "/" in base:
        remote, _, branch = base.partition("/")
        return remote, branch
    return None


def run_pr_diff(
    repo_root: Path,
    config: DevkitConfig,
    base: str,
    output: Path | None,
    no_fetch: bool,
    no_clipboard: bool,
) -> int:
    """Generate a structured PR diff report. Returns the exit code."""
    try:
        if not no_fetch:
            parsed = _parse_remote_base(base)
            if parsed is not None:
                remote, branch = parsed
                logger.info(f"Fetching latest {remote}/{branch}...")
                run(["git", "fetch", remote, branch], cwd=repo_root)
            else:
                logger.info(f"Base {base!r} has no remote prefix; skipping fetch")
        merge_base = run(["git", "merge-base", base, "HEAD"], cwd=repo_root).stdout.strip()
        log = run(["git", "log", "--format=- %s", f"{merge_base}..HEAD"], cwd=repo_root).stdout
        excludes = [f":(exclude){pattern}" for pattern in config.pr_diff_excludes]
        stat = run(
            ["git", "diff", "--stat", f"{merge_base}..HEAD", "--", ".", *excludes],
            cwd=repo_root,
        ).stdout
        diff = run(
            ["git", "diff", f"{merge_base}..HEAD", "--", ".", *excludes],
            cwd=repo_root,
        ).stdout
    except FileNotFoundError:
        logger.error("Required tool 'git' not found on PATH. Install it and retry.")
        return 1
    except subprocess.CalledProcessError as e:
        logger.error(f"git command failed with exit code {e.returncode}: {e.stderr.strip()}")
        return 1
    report = "\n".join(
        [
            "# PR Context Report",
            f"Generated on: {utc_timestamp()}",
            "",
            "## 1. Commit History (unique to Branch)",
            log,
            "",
            "## 2. Code Change Stats (unique to Branch)",
            stat,
            "",
            "## 3. Code Diff (unique to Branch)",
            diff,
            "",
        ]
    )
    if output == Path("-"):
        sys.stdout.write(report)
        return 0
    out = resolve_output(repo_root, config.output_dir, output, "pr_context_report.txt")
    atomic_write_text(out, report)
    if not no_clipboard and not copy_to_clipboard(report):
        logger.warning(f"Clipboard unavailable; report written to {out}")
    logger.info(f"PR context report saved to {out} (base: {base}, merge-base: {merge_base})")
    return 0
