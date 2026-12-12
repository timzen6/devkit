"""Target-repo discovery and ``[tool.devkit]`` configuration loading."""

import os
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_CONTEXT_DOCS = ["README.md", "docs/structure.md", "docs/adr/decisions.md"]
DEFAULT_OUTPUT_DIR = "llm_inputs"
DEFAULT_PR_DIFF_EXCLUDES = ["uv.lock", "data/*", "llm_inputs/*"]
DEFAULT_BASE_BRANCH = "origin/main"
BASE_BRANCH_ENV_VAR = "BASE_BRANCH"


@dataclass(frozen=True)
class DevkitConfig:
    """Resolved devkit configuration for a target repository."""

    context_docs: list[str] = field(default_factory=lambda: list(DEFAULT_CONTEXT_DOCS))
    output_dir: str = DEFAULT_OUTPUT_DIR
    pr_diff_excludes: list[str] = field(default_factory=lambda: list(DEFAULT_PR_DIFF_EXCLUDES))
    base_branch: str = DEFAULT_BASE_BRANCH


def find_repo_root(start: Path | None = None) -> Path:
    """Resolve the target git repository root.

    Prefers ``git rev-parse --show-toplevel`` run from ``start`` (or cwd); on
    failure walks up looking for ``.git`` or ``pyproject.toml``; else returns
    the starting directory.
    """
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=start,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        root = result.stdout.strip()
        if root:
            return Path(root)
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists() or (candidate / "pyproject.toml").is_file():
            return candidate
    return current


def load_config(repo_root: Path) -> DevkitConfig:
    """Load optional ``[tool.devkit]`` from the repo's ``pyproject.toml``."""
    pyproject = repo_root / "pyproject.toml"
    raw: dict[str, Any] = {}
    if pyproject.is_file():
        with pyproject.open("rb") as fh:
            raw = tomllib.load(fh).get("tool", {}).get("devkit", {})
    return DevkitConfig(
        context_docs=list(raw.get("context_docs", DEFAULT_CONTEXT_DOCS)),
        output_dir=str(raw.get("output_dir", DEFAULT_OUTPUT_DIR)),
        pr_diff_excludes=list(raw.get("pr_diff_excludes", DEFAULT_PR_DIFF_EXCLUDES)),
        base_branch=str(raw.get("base_branch", DEFAULT_BASE_BRANCH)),
    )


def resolve_base_branch(
    config: DevkitConfig,
    cli_base: str | None,
    environ: dict[str, str] | None = None,
) -> str:
    """Base branch precedence: ``--base`` flag > ``BASE_BRANCH`` env > config default."""
    if cli_base:
        return cli_base
    env = os.environ if environ is None else environ
    return env.get(BASE_BRANCH_ENV_VAR) or config.base_branch
