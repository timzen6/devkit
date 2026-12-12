# Project Architecture & Structure

Living skeleton of devkit. Keep this file in sync with the actual layout when
the structure changes. Project-specific modules extend this skeleton — document
them in the **Project-Specific Rules** section of `AGENTS.md` and, for significant
choices, in `adr/decisions.md`.

## Layout

```text
devkit/
├── AGENTS.md                  # AI agent rules (generic conventions + project-specific section)
├── opencode.json              # OpenCode config: instructions + permission allowlists
├── .opencode/commands/        # Custom OpenCode slash commands (plan-feature, implement-plan, sync-template)
├── pyproject.toml             # uv project, zero runtime deps, Ruff/MyPy/Pytest config
├── justfile                   # task runner: just check / just test / just pc
├── src/
│   └── devkit/                # installable package (native uv_build src-layout)
│       ├── __init__.py
│       └── main.py            # CLI entrypoint (argparse subcommand skeleton, console script `devkit`)
├── tests/                     # Pytest suite
└── docs/                      # this documentation (see docs/README.md)
```

## Core Principles

- **Stdlib-first:** the CLI runs on the Python 3.12 standard library only (`argparse`,
  `pathlib`, `subprocess`, `tomllib`); `dependencies = []` in `pyproject.toml`. Add a
  runtime dependency only when the stdlib genuinely cannot do the job.
- **CLI structure:** `src/devkit/main.py` builds an `argparse` parser with subcommands;
  each subcommand gets its own module under `src/devkit/` in follow-up issues.
- **Storage:** all file writes are atomic (write `.tmp` → rename) using `pathlib.Path`.
