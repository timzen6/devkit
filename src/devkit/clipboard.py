"""Stdlib-only clipboard copying with a graceful headless fallback."""

import shutil
import subprocess
import sys


def _clipboard_command() -> list[str] | None:
    """Pick a platform clipboard command available on PATH, if any."""
    if sys.platform == "darwin":
        return ["pbcopy"] if shutil.which("pbcopy") else None
    if sys.platform == "win32":
        return ["clip"] if shutil.which("clip") else None
    if shutil.which("wl-copy"):
        return ["wl-copy"]
    if shutil.which("xclip"):
        return ["xclip", "-selection", "clipboard"]
    return None


def copy_to_clipboard(text: str) -> bool:
    """Copy text to the system clipboard.

    Returns False instead of raising when no clipboard mechanism is
    available (headless systems, missing binary, command failure).
    """
    cmd = _clipboard_command()
    if cmd is None:
        return False
    try:
        subprocess.run(cmd, input=text, encoding="utf-8", errors="replace", check=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    return True
