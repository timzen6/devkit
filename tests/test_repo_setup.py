"""Tests for the repo-setup subcommand (stdlib only, gh fully mocked)."""

import json
import logging
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from devkit.commands import repo_setup as repo_setup_cmd

OWNER_REPO = "octocat/repo"


def _completed(cmd: list[str], stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")


def _not_found(cmd: list[str]) -> subprocess.CalledProcessError:
    return subprocess.CalledProcessError(1, cmd, stderr="gh: Not Found (HTTP 404)")


def _make_fake_run(
    rulesets: list[dict[str, Any]],
    calls: list[tuple[list[str], dict[str, Any]]],
    protection: str = "404",
    repo_name: str = OWNER_REPO,
    fail_on: str | None = None,
) -> Any:
    """Dispatch fake for repo_setup's ``run``: read-only GETs answer, mutations record."""

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append((cmd, kwargs))
        path = cmd[2] if len(cmd) > 2 else ""
        if cmd[:3] == ["gh", "repo", "view"]:
            return _completed(cmd, stdout=repo_name + "\n")
        if fail_on is not None and fail_on in path:
            raise subprocess.CalledProcessError(1, cmd, stderr="gh: boom")
        if path == f"/repos/{OWNER_REPO}" and "--jq" in cmd:
            return _completed(cmd, stdout="main\n")
        if path == f"/repos/{OWNER_REPO}/rulesets" and "-X" not in cmd:
            return _completed(cmd, stdout=json.dumps(rulesets))
        if path == f"/repos/{OWNER_REPO}/branches/main/protection":
            if protection == "404":
                raise _not_found(cmd)
            if protection == "error":
                raise subprocess.CalledProcessError(1, cmd, stderr="gh: server error")
            return _completed(cmd, stdout="{}")
        return _completed(cmd)

    return fake_run


def _run_setup(
    tmp_path: Path,
    fake_run: Any,
    **overrides: Any,
) -> int:
    kwargs: dict[str, Any] = {
        "repo": OWNER_REPO,
        "dry_run": False,
        "required_check": "quality-gate",
        "no_required_check": False,
        "no_streamlit": False,
    }
    kwargs.update(overrides)
    with (
        patch("shutil.which", return_value="/usr/bin/gh"),
        patch.object(repo_setup_cmd, "run", side_effect=fake_run),
    ):
        return repo_setup_cmd.run_repo_setup(tmp_path, **kwargs)


def _mutation_calls(
    calls: list[tuple[list[str], dict[str, Any]]],
) -> list[tuple[list[str], dict[str, Any]]]:
    return [c for c in calls if "-X" in c[0]]


def _payload_of(call: tuple[list[str], dict[str, Any]]) -> dict[str, Any]:
    return json.loads(call[1]["input_text"])


# --- repository merge settings ------------------------------------------------


def test_merge_settings_allow_auto_merge() -> None:
    assert repo_setup_cmd._merge_settings_payload()["allow_auto_merge"] is True


# --- ruleset create vs. update -------------------------------------------------


def test_creates_ruleset_when_absent(tmp_path: Path) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    code = _run_setup(tmp_path, _make_fake_run([], calls))
    assert code == 0
    mutations = _mutation_calls(calls)
    methods_paths = [(c[0][c[0].index("-X") + 1], c[0][c[0].index("-X") + 2]) for c in mutations]
    assert ("PATCH", f"/repos/{OWNER_REPO}") in methods_paths
    patch_call = next(c for c in mutations if c[0][c[0].index("-X") + 1] == "PATCH")
    assert _payload_of(patch_call)["allow_auto_merge"] is True
    assert ("POST", f"/repos/{OWNER_REPO}/rulesets") in methods_paths
    assert not any(m == "PUT" for m, _ in methods_paths)
    payload = _payload_of(next(c for c in mutations if "POST" in c[0]))
    assert payload["name"] == "main-protection"
    assert payload["target"] == "branch"
    assert payload["enforcement"] == "active"
    assert payload["bypass_actors"] == []
    assert payload["conditions"] == {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}}
    rule_types = [r["type"] for r in payload["rules"]]
    assert rule_types == ["deletion", "non_fast_forward", "pull_request", "required_status_checks"]
    checks = payload["rules"][-1]["parameters"]["required_status_checks"]
    assert checks == [{"context": "quality-gate"}]


def test_updates_ruleset_when_present_and_is_idempotent(tmp_path: Path) -> None:
    existing = [{"id": 42, "name": "main-protection", "target": "branch"}]
    calls: list[tuple[list[str], dict[str, Any]]] = []
    fake = _make_fake_run(existing, calls)
    assert _run_setup(tmp_path, fake) == 0
    assert _run_setup(tmp_path, fake) == 0  # second run: still an update, no duplicate
    mutations = _mutation_calls(calls)
    puts = [c for c in mutations if "PUT" in c[0]]
    assert len(puts) == 2
    assert all(c[0][c[0].index("-X") + 2] == f"/repos/{OWNER_REPO}/rulesets/42" for c in puts)
    assert not any("POST" in c[0] for c in mutations)


def test_dry_run_prints_payloads_and_mutates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    code = _run_setup(tmp_path, _make_fake_run([], calls), dry_run=True)
    assert code == 0
    assert _mutation_calls(calls) == []
    out = capsys.readouterr().out
    assert '"allow_auto_merge": true' in out
    assert '"allow_squash_merge": true' in out
    assert '"name": "main-protection"' in out
    assert '"context": "quality-gate"' in out


def test_no_required_check_omits_status_check_rule(tmp_path: Path) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    code = _run_setup(tmp_path, _make_fake_run([], calls), no_required_check=True)
    assert code == 0
    payload = _payload_of(next(c for c in _mutation_calls(calls) if "POST" in c[0]))
    rule_types = [r["type"] for r in payload["rules"]]
    assert rule_types == ["deletion", "non_fast_forward", "pull_request"]


def test_custom_required_check_name(tmp_path: Path) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    code = _run_setup(tmp_path, _make_fake_run([], calls), required_check="ci")
    assert code == 0
    payload = _payload_of(next(c for c in _mutation_calls(calls) if "POST" in c[0]))
    checks = payload["rules"][-1]["parameters"]["required_status_checks"]
    assert checks == [{"context": "ci"}]


# --- warnings -------------------------------------------------------------------


def test_warns_on_other_branch_rulesets(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    rulesets = [
        {"id": 42, "name": "main-protection", "target": "branch"},
        {"id": 7, "name": "release-lock", "target": "branch"},
    ]
    calls: list[tuple[list[str], dict[str, Any]]] = []
    with caplog.at_level(logging.WARNING, logger="devkit"):
        code = _run_setup(tmp_path, _make_fake_run(rulesets, calls))
    assert code == 0
    assert "release-lock (id=7)" in caplog.text
    # The unknown ruleset is never modified.
    assert not any("/rulesets/7" in c[0][-1] for c in _mutation_calls(calls))


def test_warns_on_legacy_branch_protection(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    with caplog.at_level(logging.WARNING, logger="devkit"):
        code = _run_setup(tmp_path, _make_fake_run([], calls, protection="present"))
    assert code == 0
    assert "Legacy branch protection" in caplog.text


def test_legacy_protection_404_is_silent(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    with caplog.at_level(logging.WARNING, logger="devkit"):
        code = _run_setup(tmp_path, _make_fake_run([], calls, protection="404"))
    assert code == 0
    assert "Legacy branch protection" not in caplog.text


def test_legacy_protection_other_error_warns(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    with caplog.at_level(logging.WARNING, logger="devkit"):
        code = _run_setup(tmp_path, _make_fake_run([], calls, protection="error"))
    assert code == 0
    assert "Could not check legacy branch protection" in caplog.text


# --- gh missing / errors / repo resolution ---------------------------------------


def test_requires_gh(tmp_path: Path) -> None:
    with patch("shutil.which", return_value=None):
        code = repo_setup_cmd.run_repo_setup(
            tmp_path, OWNER_REPO, False, "quality-gate", False, False
        )
    assert code == 1


def test_repo_resolution_failure_is_hard_error(tmp_path: Path) -> None:
    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(1, cmd, stderr="no GitHub remote")

    with (
        patch("shutil.which", return_value="/usr/bin/gh"),
        patch.object(repo_setup_cmd, "run", side_effect=fake_run),
    ):
        code = repo_setup_cmd.run_repo_setup(tmp_path, None, False, "quality-gate", False, False)
    assert code == 1


def test_auto_detects_repo_from_remote(tmp_path: Path) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    code = _run_setup(tmp_path, _make_fake_run([], calls), repo=None)
    assert code == 0
    assert any(c[0][:3] == ["gh", "repo", "view"] for c in calls)


def test_gh_api_mutation_error_returns_1(tmp_path: Path) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    code = _run_setup(tmp_path, _make_fake_run([], calls, fail_on="-X"))
    assert code == 1


# --- --no-streamlit ---------------------------------------------------------------


def _make_template_repo(root: Path) -> None:
    """Mimic a fresh py-project-template checkout with the optional Streamlit UI."""
    (root / "src" / "app").mkdir(parents=True)
    (root / "src" / "app" / "00_Startpage.py").write_text("import streamlit\n", encoding="utf-8")
    (root / ".streamlit").mkdir()
    (root / ".streamlit" / "config.toml").write_text("[server]\n", encoding="utf-8")
    (root / "tests").mkdir()
    smoke = root / "tests" / "test_app_smoke.py"
    smoke.write_text("def test_app():\n    pass\n", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        "[project]\n"
        'name = "demo"\n'
        "dependencies = []\n"
        "\n"
        "[dependency-groups]\n"
        'dev = ["pytest"]\n'
        "ui = [\n"
        '    "streamlit",\n'
        '    "plotly",\n'
        "]\n"
        "\n"
        "[tool.ruff.lint]\n"
        'select = ["E", "N"]\n'
        "\n"
        "[tool.ruff.lint.per-file-ignores]\n"
        '"src/app/**" = ["N999"]\n',
        encoding="utf-8",
    )
    workflows = root / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(
        "steps:\n  - run: uv sync --extra ui\n  - run: uv run pytest\n", encoding="utf-8"
    )
    (root / "justfile").write_text(
        "check:\n    ruff check .\n\napp:\n    streamlit run src/app/00_Startpage.py\n",
        encoding="utf-8",
    )


def test_no_streamlit_strips_template(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    _make_template_repo(tmp_path)
    calls: list[tuple[list[str], dict[str, Any]]] = []
    with caplog.at_level(logging.INFO, logger="devkit"):
        code = _run_setup(tmp_path, _make_fake_run([], calls), no_streamlit=True)
    assert code == 0
    assert not (tmp_path / "src" / "app").exists()
    assert not (tmp_path / ".streamlit").exists()
    assert not (tmp_path / "tests" / "test_app_smoke.py").exists()
    pyproject = (tmp_path / "pyproject.toml").read_text(encoding="utf-8")
    assert "ui = [" not in pyproject
    assert "N999" not in pyproject
    assert "per-file-ignores" not in pyproject
    assert 'dev = ["pytest"]' in pyproject
    ci = (tmp_path / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "--extra ui" not in ci
    assert "uv run pytest" in ci
    just = (tmp_path / "justfile").read_text(encoding="utf-8")
    assert "app:" not in just
    assert "streamlit" not in just
    assert "check:" in just
    assert "Removed Streamlit scaffolding" in caplog.text
    assert "uv lock" in caplog.text


def test_no_streamlit_skips_cleanly_when_absent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
    calls: list[tuple[list[str], dict[str, Any]]] = []
    with caplog.at_level(logging.INFO, logger="devkit"):
        code = _run_setup(tmp_path, _make_fake_run([], calls), no_streamlit=True)
    assert code == 0
    assert "already absent" in caplog.text
    # Unrelated pyproject.toml content is left untouched.
    assert (tmp_path / "pyproject.toml").read_text(encoding="utf-8") == '[project]\nname = "demo"\n'


def test_dry_run_does_not_strip_streamlit(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    _make_template_repo(tmp_path)
    calls: list[tuple[list[str], dict[str, Any]]] = []
    with caplog.at_level(logging.INFO, logger="devkit"):
        code = _run_setup(tmp_path, _make_fake_run([], calls), dry_run=True, no_streamlit=True)
    assert code == 0
    assert (tmp_path / "src" / "app" / "00_Startpage.py").exists()
    assert "N999" in (tmp_path / "pyproject.toml").read_text(encoding="utf-8")
    assert "[dry-run] Would remove Streamlit scaffolding" in caplog.text
