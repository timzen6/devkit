"""``devkit new-branch`` — validate and create a branch from a remote base."""

import subprocess
from pathlib import Path

from devkit.commands.common import logger, run


def _remote_base(base: str, remote: str) -> tuple[str, str]:
    """Return the fetch branch and start point for an unambiguous remote base."""
    if not base.strip():
        raise ValueError("Base branch must not be empty or whitespace-only.")
    if not remote.strip():
        raise ValueError("Remote must not be empty or whitespace-only.")

    remote_prefix = f"{remote}/"
    if base.startswith(remote_prefix):
        branch = base[len(remote_prefix) :]
    elif "/" in base:
        base_remote = base.split("/", 1)[0]
        raise ValueError(
            f"Base {base!r} uses remote {base_remote!r}, not selected remote {remote!r}."
        )
    else:
        branch = base

    if not branch.strip():
        raise ValueError("Base branch must not be empty or whitespace-only.")
    return branch, f"{remote}/{branch}"


def run_new_branch(
    repo_root: Path,
    name: str,
    base: str,
    remote: str,
    no_push: bool,
) -> int:
    """Create and check out a validated branch. Returns the process exit code."""
    if not name.strip():
        logger.error("Branch name must not be empty or whitespace-only.")
        return 1
    if name != name.strip():
        logger.error("Branch name must not have leading or trailing whitespace.")
        return 1

    try:
        base_branch, start_point = _remote_base(base, remote)
        try:
            run(["git", "check-ref-format", "--branch", name], cwd=repo_root)
        except subprocess.CalledProcessError as e:
            detail = e.stderr.strip() or "git check-ref-format rejected the name"
            logger.error(f"Invalid branch name {name!r} (exit {e.returncode}): {detail}")
            return e.returncode

        status = run(["git", "status", "--porcelain"], cwd=repo_root)
        if status.stdout.strip():
            logger.error(
                "Working tree is not clean, including untracked files; "
                f"commit or stash changes first:\n{status.stdout.strip()}"
            )
            return 1

        try:
            run(
                ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{name}"],
                cwd=repo_root,
            )
        except subprocess.CalledProcessError as e:
            if e.returncode != 1:
                raise
        else:
            logger.error(f"Branch {name!r} already exists locally.")
            return 1

        try:
            run(
                [
                    "git",
                    "ls-remote",
                    "--exit-code",
                    "--heads",
                    remote,
                    f"refs/heads/{name}",
                ],
                cwd=repo_root,
            )
        except subprocess.CalledProcessError as e:
            if e.returncode != 2:
                raise
        else:
            logger.error(f"Branch {name!r} already exists on remote {remote!r}.")
            return 1

        logger.info(f"Fetching {start_point}...")
        run(["git", "fetch", remote, base_branch], cwd=repo_root)
        run(["git", "checkout", "-b", name, start_point], cwd=repo_root)
        logger.info(f"Created and checked out {name!r} from {start_point}.")

        if no_push:
            logger.info("Skipping push (--no-push).")
            return 0

        logger.info(f"Pushing {name!r} to {remote!r}...")
        try:
            run(["git", "push", "-u", remote, name], cwd=repo_root)
        except subprocess.CalledProcessError:
            logger.warning(f"Push failed; local branch {name!r} remains checked out.")
            raise
        logger.info(f"Branch {name!r} pushed to {remote!r} with upstream tracking.")
        return 0
    except ValueError as e:
        logger.error(str(e))
        return 1
    except FileNotFoundError:
        logger.error("Required tool 'git' not found on PATH. Install it and retry.")
        return 1
    except subprocess.CalledProcessError as e:
        detail = e.stderr.strip() or "no error output"
        logger.error(f"Git command failed with exit code {e.returncode}: {detail}")
        return e.returncode
