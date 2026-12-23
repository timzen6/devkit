"""Smoke tests for the devkit CLI entrypoint (stdlib only)."""

import pytest

from devkit.main import main


def test_main_runs_successfully() -> None:
    """The CLI entrypoint parses empty arguments and exits with code 0."""
    assert main([]) == 0


@pytest.mark.parametrize(
    "command", ["context", "new-branch", "pr-diff", "project-export", "repo-setup"]
)
def test_subcommand_help_exits_zero(command: str) -> None:
    """Each subcommand's --help prints usage and exits with code 0."""
    with pytest.raises(SystemExit) as exc_info:
        main([command, "--help"])
    assert exc_info.value.code == 0
