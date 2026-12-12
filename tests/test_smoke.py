"""Smoke tests for the devkit core package (stdlib only, no UI dependencies)."""

from devkit.main import main


def test_main_runs_successfully() -> None:
    """The CLI entrypoint parses empty arguments and exits with code 0."""
    assert main([]) == 0
