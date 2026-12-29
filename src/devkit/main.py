"""Command-line entrypoint for devkit."""

import argparse
import logging
import sys
from collections.abc import Callable
from pathlib import Path

from devkit.commands import context as context_cmd
from devkit.commands import new_branch as new_branch_cmd
from devkit.commands import pr_diff as pr_diff_cmd
from devkit.commands import project_export as project_export_cmd
from devkit.commands import repo_setup as repo_setup_cmd
from devkit.commands.repo_setup import DEFAULT_REQUIRED_CHECK
from devkit.config import find_repo_root, load_config, resolve_base_branch


def _cmd_context(args: argparse.Namespace) -> int:
    repo_root = find_repo_root()
    config = load_config(repo_root)
    return context_cmd.run_context(repo_root, config, args.files, args.output, args.no_clipboard)


def _cmd_new_branch(args: argparse.Namespace) -> int:
    repo_root = find_repo_root()
    config = load_config(repo_root)
    base = resolve_base_branch(config, args.base)
    return new_branch_cmd.run_new_branch(repo_root, args.name, base, args.remote, args.no_push)


def _cmd_pr_diff(args: argparse.Namespace) -> int:
    repo_root = find_repo_root()
    config = load_config(repo_root)
    base = resolve_base_branch(config, args.base)
    return pr_diff_cmd.run_pr_diff(
        repo_root, config, base, args.output, args.no_fetch, args.no_clipboard
    )


def _cmd_project_export(args: argparse.Namespace) -> int:
    repo_root = find_repo_root()
    config = load_config(repo_root)
    return project_export_cmd.run_project_export(
        repo_root, config, args.project_number, args.owner, args.output, args.no_clipboard
    )


def _cmd_repo_setup(args: argparse.Namespace) -> int:
    repo_root = find_repo_root()
    return repo_setup_cmd.run_repo_setup(
        repo_root,
        args.repo,
        args.dry_run,
        args.required_check,
        args.no_required_check,
        args.no_streamlit,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog="devkit",
        description="devkit — lightweight stdlib-first global CLI tool.",
    )
    sub = parser.add_subparsers(dest="command", title="subcommands")

    p_context = sub.add_parser("context", help="Bundle project docs into a single Markdown payload")
    p_context.add_argument(
        "--files",
        nargs="+",
        metavar="FILE",
        default=None,
        help="Override the configured context_docs files",
    )
    p_context.add_argument(
        "--output", type=Path, default=None, help="Output path (default: <output_dir>/context.md)"
    )
    p_context.add_argument(
        "--no-clipboard", action="store_true", help="Do not copy the payload to the clipboard"
    )
    p_context.set_defaults(handler=_cmd_context)

    p_new_branch = sub.add_parser(
        "new-branch", help="Validate, create, and push a branch from a remote base"
    )
    p_new_branch.add_argument("name", help="Name of the branch to create")
    p_new_branch.add_argument(
        "--base",
        default=None,
        help="Base branch (default: --base > BASE_BRANCH env > config > origin/main)",
    )
    p_new_branch.add_argument(
        "--no-push", action="store_true", help="Create the local branch without pushing it"
    )
    p_new_branch.add_argument(
        "--remote", default="origin", help="Remote to fetch from and push to (default: origin)"
    )
    p_new_branch.set_defaults(handler=_cmd_new_branch)

    p_pr_diff = sub.add_parser(
        "pr-diff", help="Generate a structured PR diff report against a base branch"
    )
    p_pr_diff.add_argument(
        "--base",
        default=None,
        help="Base branch (default: --base > BASE_BRANCH env > config > origin/main)",
    )
    p_pr_diff.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output path, or - for stdout (default: <output_dir>/pr_context_report.txt)",
    )
    p_pr_diff.add_argument("--no-fetch", action="store_true", help="Skip 'git fetch' of the base")
    p_pr_diff.add_argument(
        "--no-clipboard", action="store_true", help="Do not copy the report to the clipboard"
    )
    p_pr_diff.set_defaults(handler=_cmd_pr_diff)

    p_export = sub.add_parser(
        "project-export", help="Export GitHub Project items to an LLM-friendly JSON file"
    )
    p_export.add_argument("project_number", type=int, help="GitHub Project number")
    p_export.add_argument(
        "--owner", default=None, help="Project owner (default: gh authenticated user)"
    )
    p_export.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output path (default: <output_dir>/project_items.json)",
    )
    p_export.add_argument(
        "--no-clipboard", action="store_true", help="Do not copy the export to the clipboard"
    )
    p_export.set_defaults(handler=_cmd_project_export)

    p_setup = sub.add_parser(
        "repo-setup",
        help="Idempotently harden a GitHub repo (merge settings + main-protection ruleset)",
    )
    p_setup.add_argument(
        "--repo",
        default=None,
        metavar="OWNER/REPO",
        help="Target repo (default: auto-detect from the current repo's GitHub remote)",
    )
    p_setup.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned changes (full JSON payloads) without mutating GitHub or local files",
    )
    check_group = p_setup.add_mutually_exclusive_group()
    check_group.add_argument(
        "--required-check",
        default=DEFAULT_REQUIRED_CHECK,
        metavar="NAME",
        help=f'Required status check context (default: "{DEFAULT_REQUIRED_CHECK}")',
    )
    check_group.add_argument(
        "--no-required-check",
        action="store_true",
        help="Omit the required status check rule (for repos without CI yet)",
    )
    p_setup.add_argument(
        "--no-streamlit",
        action="store_true",
        help="Strip the template's optional Streamlit UI scaffolding locally",
    )
    p_setup.set_defaults(handler=_cmd_repo_setup)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI entrypoint.

    Args:
        argv: Argument list to parse; defaults to ``sys.argv[1:]``.

    Returns:
        The process exit code.
    """
    # Bare-message format: notes go to stderr without "WARNING:root:" prefixes.
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    parser = build_parser()
    args = parser.parse_args(argv)
    handler: Callable[[argparse.Namespace], int] | None = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 0
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
