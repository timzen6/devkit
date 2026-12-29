"""Tests for the context, pr-diff, and project-export subcommands.

Ported and adapted from depot-dashboard's tests/test_dev_commands.py.
"""

import json
import logging
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from devkit.commands import context as context_cmd
from devkit.commands import pr_diff as pr_diff_cmd
from devkit.commands import project_export as project_export_cmd
from devkit.config import DevkitConfig


def _completed(cmd: list[str], stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")


# --- context ---------------------------------------------------------------


def test_context_builds_payload_and_writes_atomically(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("hello", encoding="utf-8")
    out = tmp_path / "llm_inputs" / "context.md"
    with patch.object(context_cmd, "copy_to_clipboard", return_value=True) as clip:
        code = context_cmd.run_context(
            tmp_path, DevkitConfig(), ["README.md"], None, no_clipboard=False
        )
    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Project Context")
    assert "Generated on: " in text
    assert "## README.md" in text
    assert "hello" in text
    clip.assert_called_once_with(text)
    assert not (tmp_path / "llm_inputs" / "context.md.tmp").exists()


def test_context_missing_file_is_skipped_not_fatal(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "README.md").write_text("hi", encoding="utf-8")
    out = tmp_path / "ctx.md"
    with caplog.at_level(logging.WARNING, logger="devkit"):
        code = context_cmd.run_context(
            tmp_path, DevkitConfig(), ["README.md", "nope.md"], out, no_clipboard=True
        )
    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert "## README.md" in text
    assert "## nope.md" not in text
    assert "Skipped 1 missing file(s): nope.md" in caplog.text


def test_context_no_clipboard_skips_copy(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("hi", encoding="utf-8")
    with patch.object(context_cmd, "copy_to_clipboard") as clip:
        code = context_cmd.run_context(
            tmp_path, DevkitConfig(), ["README.md"], None, no_clipboard=True
        )
    assert code == 0
    clip.assert_not_called()


def test_context_clipboard_fallback_still_succeeds(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("hi", encoding="utf-8")
    with patch.object(context_cmd, "copy_to_clipboard", return_value=False):
        code = context_cmd.run_context(
            tmp_path, DevkitConfig(), ["README.md"], None, no_clipboard=False
        )
    assert code == 0


# --- pr-diff ---------------------------------------------------------------


def _fake_git(calls: list[list[str]]) -> Any:
    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if cmd[:2] == ["git", "merge-base"]:
            return _completed(cmd, stdout="abc123\n")
        return _completed(cmd, stdout="some output\n")

    return fake_run


def test_pr_diff_fetches_remote_base_and_excludes(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    out = tmp_path / "llm_inputs" / "report.txt"
    with (
        patch.object(pr_diff_cmd, "run", side_effect=_fake_git(calls)),
        patch.object(pr_diff_cmd, "copy_to_clipboard", return_value=True) as clip,
    ):
        code = pr_diff_cmd.run_pr_diff(
            tmp_path, DevkitConfig(), "origin/main", out, no_fetch=False, no_clipboard=False
        )
    assert code == 0
    assert ["git", "fetch", "origin", "main"] in calls
    assert ["git", "merge-base", "origin/main", "HEAD"] in calls
    diff_calls = [c for c in calls if c[:2] == ["git", "diff"]]
    assert len(diff_calls) == 2
    for c in diff_calls:
        assert ":(exclude)uv.lock" in c
        assert ":(exclude)llm_inputs/*" in c
        assert not any("'" in part for part in c)
    report = out.read_text(encoding="utf-8")
    assert report.startswith("# PR Context Report")
    assert "## 1. Commit History (unique to Branch)" in report
    assert "## 2. Code Change Stats (unique to Branch)" in report
    assert "## 3. Code Diff (unique to Branch)" in report
    clip.assert_called_once_with(report)
    assert not (tmp_path / "llm_inputs" / "report.txt.tmp").exists()


def test_pr_diff_local_base_skips_fetch(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    with patch.object(pr_diff_cmd, "run", side_effect=_fake_git(calls)):
        pr_diff_cmd.run_pr_diff(
            tmp_path, DevkitConfig(), "main", tmp_path / "r.txt", no_fetch=False, no_clipboard=True
        )
    assert not any(c[:2] == ["git", "fetch"] for c in calls)


def test_pr_diff_no_fetch_flag(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    with patch.object(pr_diff_cmd, "run", side_effect=_fake_git(calls)):
        pr_diff_cmd.run_pr_diff(
            tmp_path,
            DevkitConfig(),
            "upstream/feature/x",
            tmp_path / "r.txt",
            no_fetch=True,
            no_clipboard=True,
        )
    assert not any(c[:2] == ["git", "fetch"] for c in calls)


def test_pr_diff_stdout_skips_file_clipboard_and_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[list[str]] = []
    with (
        patch.object(pr_diff_cmd, "run", side_effect=_fake_git(calls)),
        patch.object(pr_diff_cmd, "resolve_output") as resolve,
        patch.object(pr_diff_cmd, "atomic_write_text") as write,
        patch.object(pr_diff_cmd, "copy_to_clipboard") as clip,
    ):
        code = pr_diff_cmd.run_pr_diff(
            tmp_path,
            DevkitConfig(),
            "origin/main",
            Path("-"),
            no_fetch=True,
            no_clipboard=False,
        )

    assert code == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("# PR Context Report\n")
    assert "## 1. Commit History (unique to Branch)" in captured.out
    assert "## 2. Code Change Stats (unique to Branch)" in captured.out
    assert "## 3. Code Diff (unique to Branch)" in captured.out
    assert captured.out.count("some output\n") == 3
    assert "PR context report saved" not in captured.err
    resolve.assert_not_called()
    write.assert_not_called()
    clip.assert_not_called()
    assert not any(c[:2] == ["git", "fetch"] for c in calls)
    assert list(tmp_path.iterdir()) == []


def test_pr_diff_git_failure_returns_1(tmp_path: Path) -> None:
    def failing_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(128, cmd, stderr="boom")

    with patch.object(pr_diff_cmd, "run", side_effect=failing_run):
        code = pr_diff_cmd.run_pr_diff(
            tmp_path, DevkitConfig(), "main", tmp_path / "r.txt", no_fetch=True, no_clipboard=True
        )
    assert code == 1


def test_pr_diff_custom_excludes_from_config(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    config = DevkitConfig(pr_diff_excludes=["*.lock", "dist/*"])
    with patch.object(pr_diff_cmd, "run", side_effect=_fake_git(calls)):
        pr_diff_cmd.run_pr_diff(
            tmp_path, config, "main", tmp_path / "r.txt", no_fetch=True, no_clipboard=True
        )
    diff_calls = [c for c in calls if c[:2] == ["git", "diff"]]
    for c in diff_calls:
        assert ":(exclude)*.lock" in c
        assert ":(exclude)dist/*" in c


# --- project-export --------------------------------------------------------


def test_project_export_transforms_items(tmp_path: Path) -> None:
    gh_payload = {
        "items": [
            {"title": "Task A", "status": "Todo", "content": {"number": 3, "body": "do it"}},
            {"title": "Task B", "status": "Done", "content": {"number": 4, "body": None}},
        ]
    }
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return _completed(cmd, stdout=json.dumps(gh_payload))

    out = tmp_path / "llm_inputs" / "project_items.json"
    with (
        patch("shutil.which", return_value="/usr/bin/gh"),
        patch.object(project_export_cmd, "run", side_effect=fake_run),
        patch.object(project_export_cmd, "copy_to_clipboard", return_value=True),
    ):
        code = project_export_cmd.run_project_export(
            tmp_path, DevkitConfig(), 1, "timzen6", None, no_clipboard=False
        )
    assert code == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data == [
        {"number": 3, "title": "Task A", "status": "Todo", "body": "do it"},
        {"number": 4, "title": "Task B", "status": "Done", "body": None},
    ]
    assert calls == [["gh", "project", "item-list", "1", "--owner", "timzen6", "--format", "json"]]


def test_project_export_requires_gh(tmp_path: Path) -> None:
    with patch("shutil.which", return_value=None):
        code = project_export_cmd.run_project_export(
            tmp_path, DevkitConfig(), 1, "owner", tmp_path / "x.json", no_clipboard=True
        )
    assert code == 1


def test_project_export_owner_falls_back_to_gh_user(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if cmd[:2] == ["gh", "api"]:
            return _completed(cmd, stdout="octocat\n")
        return _completed(cmd, stdout=json.dumps({"items": []}))

    with (
        patch("shutil.which", return_value="/usr/bin/gh"),
        patch.object(project_export_cmd, "run", side_effect=fake_run),
        patch.object(project_export_cmd, "copy_to_clipboard", return_value=True),
    ):
        code = project_export_cmd.run_project_export(
            tmp_path, DevkitConfig(), 2, None, tmp_path / "x.json", no_clipboard=True
        )
    assert code == 0
    export_call = calls[-1]
    assert export_call == [
        "gh",
        "project",
        "item-list",
        "2",
        "--owner",
        "octocat",
        "--format",
        "json",
    ]
