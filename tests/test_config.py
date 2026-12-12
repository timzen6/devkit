"""Tests for repo-root discovery and [tool.devkit] configuration loading."""

import subprocess
from pathlib import Path

import pytest

from devkit.config import (
    DEFAULT_BASE_BRANCH,
    DEFAULT_CONTEXT_DOCS,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_PR_DIFF_EXCLUDES,
    DevkitConfig,
    find_repo_root,
    load_config,
    resolve_base_branch,
)


def test_load_config_defaults_without_pyproject(tmp_path: Path) -> None:
    config = load_config(tmp_path)
    assert config.context_docs == DEFAULT_CONTEXT_DOCS
    assert config.output_dir == DEFAULT_OUTPUT_DIR
    assert config.pr_diff_excludes == DEFAULT_PR_DIFF_EXCLUDES
    assert config.base_branch == DEFAULT_BASE_BRANCH


def test_load_config_reads_tool_devkit(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[tool.devkit]\n"
        'context_docs = ["AGENTS.md"]\n'
        'output_dir = "out"\n'
        'pr_diff_excludes = ["*.lock"]\n'
        'base_branch = "origin/develop"\n',
        encoding="utf-8",
    )
    config = load_config(tmp_path)
    assert config.context_docs == ["AGENTS.md"]
    assert config.output_dir == "out"
    assert config.pr_diff_excludes == ["*.lock"]
    assert config.base_branch == "origin/develop"


def test_load_config_ignores_unrelated_pyproject(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    assert load_config(tmp_path) == DevkitConfig()


def test_find_repo_root_via_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert cmd == ["git", "rev-parse", "--show-toplevel"]
        return subprocess.CompletedProcess(cmd, 0, stdout=f"{tmp_path}\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert find_repo_root(tmp_path / "sub") == tmp_path


def test_find_repo_root_walks_up_to_pyproject(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(128, cmd)

    monkeypatch.setattr(subprocess, "run", failing_run)
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert find_repo_root(nested) == tmp_path


def test_find_repo_root_falls_back_to_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(128, cmd)

    monkeypatch.setattr(subprocess, "run", failing_run)
    monkeypatch.setattr("pathlib.Path.exists", lambda self: False)
    monkeypatch.setattr("pathlib.Path.is_file", lambda self: False)
    assert find_repo_root(tmp_path) == tmp_path


def test_resolve_base_branch_precedence() -> None:
    config = DevkitConfig(base_branch="origin/develop")
    assert resolve_base_branch(config, "feature/x", {}) == "feature/x"
    assert resolve_base_branch(config, None, {"BASE_BRANCH": "origin/release"}) == "origin/release"
    assert resolve_base_branch(config, None, {}) == "origin/develop"
    assert resolve_base_branch(DevkitConfig(), None, {}) == DEFAULT_BASE_BRANCH
