"""Shared helpers for devkit subcommands: subprocess, atomic writes, logging."""

import logging
import subprocess
from datetime import UTC, datetime
from pathlib import Path

logger = logging.getLogger("devkit")


def utc_timestamp() -> str:
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(UTC).isoformat()


def run(
    cmd: list[str], cwd: Path | None = None, input_text: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell, decoding output as UTF-8.

    ``input_text`` is piped to the process's stdin (e.g. for ``gh api --input -``).
    """
    return subprocess.run(
        cmd,
        cwd=cwd,
        input=input_text,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )


def atomic_write_text(path: Path, text: str) -> None:
    """Write text to path atomically: write to a .tmp file, then rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def resolve_output(
    repo_root: Path, output_dir: str, output: Path | None, default_name: str
) -> Path:
    """Resolve an output path: explicit ``--output`` (relative to repo root) or the default."""
    if output is None:
        return repo_root / output_dir / default_name
    if output.is_absolute():
        return output
    return repo_root / output
