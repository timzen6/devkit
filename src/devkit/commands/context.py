"""``devkit context`` — bundle project docs into a single Markdown payload."""

from pathlib import Path

from devkit.clipboard import copy_to_clipboard
from devkit.commands.common import atomic_write_text, logger, resolve_output, utc_timestamp
from devkit.config import DevkitConfig


def run_context(
    repo_root: Path,
    config: DevkitConfig,
    files: list[str] | None,
    output: Path | None,
    no_clipboard: bool,
) -> int:
    """Bundle context docs into one Markdown payload. Returns the exit code."""
    docs = files if files else config.context_docs
    parts = ["# Project Context", f"Generated on: {utc_timestamp()}", ""]
    included: list[str] = []
    skipped: list[str] = []
    for doc in docs:
        path = repo_root / doc
        if not path.is_file():
            skipped.append(doc)
            continue
        rel = Path(doc).as_posix()
        parts += [f"## {rel}", "", path.read_text(encoding="utf-8"), ""]
        included.append(rel)
    payload = "\n".join(parts)
    out = resolve_output(repo_root, config.output_dir, output, "context.md")
    atomic_write_text(out, payload)
    logger.info(f"Context written to {out}")
    if skipped:
        logger.warning(f"Skipped {len(skipped)} missing file(s): {', '.join(skipped)}")
    if not no_clipboard and not copy_to_clipboard(payload):
        logger.warning(f"Clipboard unavailable; payload written to {out}")
    logger.info(f"Project context ready with {len(included)} file(s): {', '.join(included)}")
    return 0
