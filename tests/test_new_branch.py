"""Tests for new-branch validation, Git sequencing, and CLI wiring.

All Git subprocesses are mocked; expected missing-ref statuses are distinguished
from operational failures so the command's exit-code behavior is verified.
"""

import logging
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

import devkit.main as main_module
from devkit.commands import new_branch as new_branch_cmd
from devkit.config import DevkitConfig

type GitCall = tuple[list[str], dict[str, Any]]


def _completed(cmd: list[str], stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")


def _fake_git(
    calls: list[GitCall],
    *,
    errors: dict[str, int] | None = None,
) -> Any:
    expected_errors = {"show-ref": 1, "ls-remote": 2} if errors is None else errors

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append((cmd, kwargs))
        command = cmd[1]
        if command in expected_errors:
            raise subprocess.CalledProcessError(
                expected_errors[command], cmd, stderr=f"{command} failed"
            )
        return _completed(cmd)

    return fake_run


def _run_new_branch(
    tmp_path: Path,
    fake_run: Any,
    *,
    name: str = "feature/x",
    base: str = "origin/main",
    remote: str = "origin",
    no_push: bool = False,
) -> int:
    with patch("devkit.commands.common.subprocess.run", side_effect=fake_run):
        return new_branch_cmd.run_new_branch(tmp_path, name, base, remote, no_push)


def _commands(calls: list[GitCall]) -> list[list[str]]:
    return [cmd for cmd, _ in calls]


@pytest.mark.parametrize("name", ["", " ", "\t\n"])
def test_rejects_empty_branch_name_without_running_git(
    tmp_path: Path, name: str, caplog: pytest.LogCaptureFixture
) -> None:
    with (
        patch("devkit.commands.common.subprocess.run") as run_mock,
        caplog.at_level(logging.ERROR, logger="devkit"),
    ):
        code = new_branch_cmd.run_new_branch(tmp_path, name, "origin/main", "origin", False)
    assert code == 1
    run_mock.assert_not_called()
    assert "empty or whitespace-only" in caplog.text


@pytest.mark.parametrize("name", [" feature/x", "feature/x ", "\tfeature/x", "feature/x\n"])
def test_rejects_surrounding_whitespace_without_running_git(
    tmp_path: Path, name: str, caplog: pytest.LogCaptureFixture
) -> None:
    with (
        patch("devkit.commands.common.subprocess.run") as run_mock,
        caplog.at_level(logging.ERROR, logger="devkit"),
    ):
        code = new_branch_cmd.run_new_branch(tmp_path, name, "origin/main", "origin", False)
    assert code == 1
    run_mock.assert_not_called()
    assert "leading or trailing whitespace" in caplog.text


def test_rejects_invalid_ref_before_mutating(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    calls: list[GitCall] = []
    fake = _fake_git(calls, errors={"check-ref-format": 1})
    with caplog.at_level(logging.ERROR, logger="devkit"):
        code = _run_new_branch(tmp_path, fake, name="bad..name")
    assert code == 1
    assert _commands(calls) == [["git", "check-ref-format", "--branch", "bad..name"]]
    assert "Invalid branch name" in caplog.text


@pytest.mark.parametrize(
    ("base", "remote", "message"),
    [
        ("", "origin", "Base branch"),
        (" \t", "origin", "Base branch"),
        ("origin/main", "", "Remote"),
        ("origin/main", " \t", "Remote"),
        ("origin/", "origin", "Base branch"),
        ("upstream/main", "origin", "not selected remote"),
        ("origin/main", "upstream", "not selected remote"),
    ],
)
def test_remote_base_rejects_empty_or_mismatched_inputs(
    base: str, remote: str, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        new_branch_cmd._remote_base(base, remote)


def test_allows_dirty_tree_including_untracked_files(tmp_path: Path) -> None:
    calls: list[GitCall] = []
    code = _run_new_branch(tmp_path, _fake_git(calls))
    assert code == 0
    assert ["git", "status", "--porcelain"] not in _commands(calls)
    assert ["git", "checkout", "-b", "feature/x", "origin/main"] in _commands(calls)


def test_preserves_uncommitted_files_when_checking_out_branch(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    subprocess.run(
        ["git", "init", "--initial-branch=main", str(repo)], check=True, capture_output=True
    )
    for key, value in [
        ("user.name", "Test User"),
        ("user.email", "test@example.com"),
    ]:
        subprocess.run(["git", "config", key, value], cwd=repo, check=True, capture_output=True)

    tracked_file = repo / "tracked.txt"
    tracked_file.write_text("committed\n")
    subprocess.run(["git", "add", "tracked.txt"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "remote", "add", "origin", str(remote)], cwd=repo, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "push", "-u", "origin", "main"], cwd=repo, check=True, capture_output=True
    )

    tracked_file.write_text("uncommitted edit\n")
    untracked_file = repo / "untracked.txt"
    untracked_file.write_text("new file\n")

    assert new_branch_cmd.run_new_branch(repo, "feature/x", "origin/main", "origin", True) == 0
    assert (
        subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        == "feature/x"
    )
    assert tracked_file.read_text() == "uncommitted edit\n"
    assert untracked_file.read_text() == "new file\n"


def test_rejects_existing_local_branch_before_remote_check(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    calls: list[GitCall] = []
    fake = _fake_git(calls, errors={"ls-remote": 2})
    with caplog.at_level(logging.ERROR, logger="devkit"):
        code = _run_new_branch(tmp_path, fake)
    assert code == 1
    assert _commands(calls)[-1] == [
        "git",
        "show-ref",
        "--verify",
        "--quiet",
        "refs/heads/feature/x",
    ]
    assert "already exists locally" in caplog.text


@pytest.mark.parametrize("remote", ["origin", "upstream"])
def test_rejects_existing_remote_branch_before_fetch(
    tmp_path: Path, remote: str, caplog: pytest.LogCaptureFixture
) -> None:
    calls: list[GitCall] = []
    fake = _fake_git(calls, errors={"show-ref": 1})
    with caplog.at_level(logging.ERROR, logger="devkit"):
        code = _run_new_branch(tmp_path, fake, base=f"{remote}/main", remote=remote)
    assert code == 1
    assert _commands(calls)[-1] == [
        "git",
        "ls-remote",
        "--exit-code",
        "--heads",
        remote,
        "refs/heads/feature/x",
    ]
    assert not any(cmd[1] == "fetch" for cmd in _commands(calls))
    assert f"already exists on remote {remote!r}" in caplog.text


def test_fetches_checks_out_and_pushes_with_argv_list(tmp_path: Path) -> None:
    calls: list[GitCall] = []
    code = _run_new_branch(tmp_path, _fake_git(calls))
    assert code == 0
    assert _commands(calls) == [
        ["git", "check-ref-format", "--branch", "feature/x"],
        ["git", "show-ref", "--verify", "--quiet", "refs/heads/feature/x"],
        [
            "git",
            "ls-remote",
            "--exit-code",
            "--heads",
            "origin",
            "refs/heads/feature/x",
        ],
        ["git", "fetch", "origin", "main"],
        ["git", "checkout", "-b", "feature/x", "origin/main"],
        ["git", "push", "-u", "origin", "feature/x"],
    ]
    for _, kwargs in calls:
        assert kwargs["cwd"] == tmp_path
        assert kwargs["check"] is True
        assert "shell" not in kwargs


def test_no_push_skips_only_push(tmp_path: Path) -> None:
    calls: list[GitCall] = []
    code = _run_new_branch(tmp_path, _fake_git(calls), no_push=True)
    assert code == 0
    assert _commands(calls)[-2:] == [
        ["git", "fetch", "origin", "main"],
        ["git", "checkout", "-b", "feature/x", "origin/main"],
    ]
    assert not any(cmd[1] == "push" for cmd in _commands(calls))


@pytest.mark.parametrize("base", ["main", "upstream/main"])
def test_custom_remote_fetches_matching_base(tmp_path: Path, base: str) -> None:
    calls: list[GitCall] = []
    code = _run_new_branch(tmp_path, _fake_git(calls), base=base, remote="upstream")
    assert code == 0
    assert _commands(calls)[-3:] == [
        ["git", "fetch", "upstream", "main"],
        ["git", "checkout", "-b", "feature/x", "upstream/main"],
        ["git", "push", "-u", "upstream", "feature/x"],
    ]


@pytest.mark.parametrize("fail_on", ["show-ref", "ls-remote", "fetch", "checkout", "push"])
def test_unexpected_git_errors_propagate_exit_status(
    tmp_path: Path, fail_on: str, caplog: pytest.LogCaptureFixture
) -> None:
    calls: list[GitCall] = []
    errors = {"show-ref": 1, "ls-remote": 2, fail_on: 128}
    with caplog.at_level(logging.WARNING, logger="devkit"):
        code = _run_new_branch(tmp_path, _fake_git(calls, errors=errors))
    assert code == 128
    assert _commands(calls)[-1][1] == fail_on
    assert "exit code 128" in caplog.text
    if fail_on == "push":
        assert "local branch 'feature/x' remains checked out" in caplog.text


def test_missing_git_returns_nonzero(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch("devkit.commands.common.subprocess.run", side_effect=FileNotFoundError),
        caplog.at_level(logging.ERROR, logger="devkit"),
    ):
        code = new_branch_cmd.run_new_branch(tmp_path, "feature/x", "origin/main", "origin", False)
    assert code == 1
    assert "Required tool 'git' not found" in caplog.text


@pytest.mark.parametrize(
    ("extra_args", "expected_base"),
    [([], "origin/from-env"), (["--base", "origin/from-cli"], "origin/from-cli")],
)
def test_cli_wires_base_precedence_remote_and_no_push(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extra_args: list[str],
    expected_base: str,
) -> None:
    monkeypatch.setenv("BASE_BRANCH", "origin/from-env")
    config = DevkitConfig(base_branch="origin/from-config")
    with (
        patch.object(main_module, "find_repo_root", return_value=tmp_path),
        patch.object(main_module, "load_config", return_value=config),
        patch.object(main_module.new_branch_cmd, "run_new_branch", return_value=0) as run_branch,
    ):
        code = main_module.main(
            ["new-branch", "feature/x", "--remote", "upstream", "--no-push", *extra_args]
        )
    assert code == 0
    run_branch.assert_called_once_with(tmp_path, "feature/x", expected_base, "upstream", True)
