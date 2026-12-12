"""``devkit project-export`` — export GitHub Project items to an LLM-friendly JSON file."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from devkit.clipboard import copy_to_clipboard
from devkit.commands.common import atomic_write_text, logger, resolve_output, run
from devkit.config import DevkitConfig

DEFAULT_PROJECT_OWNER = "timzen6"


def _gh_authenticated_user() -> str | None:
    """Resolve the authenticated GitHub user via gh, or None on failure."""
    try:
        result = run(["gh", "api", "user", "--jq", ".login"])
        login = result.stdout.strip()
        return login or None
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


def run_project_export(
    repo_root: Path,
    config: DevkitConfig,
    project_number: int,
    owner: str | None,
    output: Path | None,
    no_clipboard: bool,
) -> int:
    """Export GitHub Project items to JSON. Returns the exit code."""
    if shutil.which("gh") is None:
        logger.error(
            "GitHub CLI 'gh' not found on PATH. Install it from https://cli.github.com/ and retry."
        )
        return 1
    resolved_owner = owner or _gh_authenticated_user() or DEFAULT_PROJECT_OWNER
    try:
        result = run(
            [
                "gh",
                "project",
                "item-list",
                str(project_number),
                "--owner",
                resolved_owner,
                "--format",
                "json",
            ],
            cwd=repo_root,
        )
    except FileNotFoundError:
        logger.error("Required tool 'gh' not found on PATH. Install it and retry.")
        return 1
    except subprocess.CalledProcessError as e:
        logger.error(f"gh command failed with exit code {e.returncode}: {e.stderr.strip()}")
        return 1
    raw: dict[str, Any] = json.loads(result.stdout)
    items = [
        {
            "number": (item.get("content") or {}).get("number"),
            "title": item.get("title"),
            "status": item.get("status"),
            "body": (item.get("content") or {}).get("body"),
        }
        for item in raw.get("items", [])
    ]
    payload = json.dumps(items, indent=2, ensure_ascii=False) + "\n"
    out = resolve_output(repo_root, config.output_dir, output, "project_items.json")
    atomic_write_text(out, payload)
    if not no_clipboard and not copy_to_clipboard(payload):
        logger.warning(f"Clipboard unavailable; export written to {out}")
    logger.info(f"Exported {len(items)} project item(s) to {out}")
    return 0
