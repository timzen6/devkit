"""Command-line entrypoint for devkit."""

import argparse


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser with subcommand placeholders."""
    parser = argparse.ArgumentParser(
        prog="devkit",
        description="devkit — lightweight stdlib-first global CLI tool.",
    )
    # Subcommands are registered here in follow-up issues.
    parser.add_subparsers(dest="command", title="subcommands")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI entrypoint.

    Args:
        argv: Argument list to parse; defaults to ``sys.argv[1:]``.

    Returns:
        The process exit code.
    """
    build_parser().parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
