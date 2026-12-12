"""Tests for the stdlib clipboard helper and its headless fallback."""

import subprocess
from unittest.mock import patch

from devkit import clipboard


def test_macos_uses_pbcopy() -> None:
    with (
        patch("sys.platform", "darwin"),
        patch("shutil.which", return_value="/usr/bin/pbcopy"),
        patch("subprocess.run") as run,
    ):
        assert clipboard.copy_to_clipboard("payload") is True
    run.assert_called_once_with(
        ["pbcopy"], input="payload", encoding="utf-8", errors="replace", check=True
    )


def test_linux_prefers_wl_copy() -> None:
    with (
        patch("sys.platform", "linux"),
        patch("shutil.which", side_effect=lambda name: f"/usr/bin/{name}"),
        patch("subprocess.run") as run,
    ):
        assert clipboard.copy_to_clipboard("payload") is True
    run.assert_called_once_with(
        ["wl-copy"], input="payload", encoding="utf-8", errors="replace", check=True
    )


def test_linux_xclip_fallback_uses_selection_clipboard() -> None:
    with (
        patch("sys.platform", "linux"),
        patch(
            "shutil.which",
            side_effect=lambda name: "/usr/bin/xclip" if name == "xclip" else None,
        ),
        patch("subprocess.run") as run,
    ):
        assert clipboard.copy_to_clipboard("payload") is True
    run.assert_called_once_with(
        ["xclip", "-selection", "clipboard"],
        input="payload",
        encoding="utf-8",
        errors="replace",
        check=True,
    )


def test_headless_returns_false_without_raising() -> None:
    with (
        patch("sys.platform", "linux"),
        patch("shutil.which", return_value=None),
        patch("subprocess.run") as run,
    ):
        assert clipboard.copy_to_clipboard("payload") is False
    run.assert_not_called()


def test_command_failure_returns_false() -> None:
    with (
        patch("sys.platform", "darwin"),
        patch("shutil.which", return_value="/usr/bin/pbcopy"),
        patch(
            "subprocess.run",
            side_effect=subprocess.CalledProcessError(1, ["pbcopy"]),
        ),
    ):
        assert clipboard.copy_to_clipboard("payload") is False
