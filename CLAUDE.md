# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`create_module.py` creates Lmod Lua modulefiles for applications installed by hand on ASU's Sol and Phoenix HPC clusters. It fills in `module.tmpl` and writes `<output_dir>/<name>/<version>.lua`. RC admins share it, so changes affect the whole team. `PLAN.md` holds the agreed roadmap (fixes, uv restructure, Claude/opencode skill, sol-mcp tool) and a decisions log. Check it before starting work.

## Deployment and the `/packages` rule

The live copy is a git checkout at `/packages/modulefiles/apps/template` on Sol (Phoenix has the same layout), and `config.json` points at that path. **Everything under `/packages` is owned by the `software` user and changed only by Alan, as `software`.** Never write there. For any change that has to land there, stage a dry-run-by-default handoff script in `/scratch/acchapm1/transfer/createmodule/` and give the command to run. Handoffs are tracked in `PLAN.md`.

## Running

There is no build, lint config, or test suite yet (Phase 7 of the plan adds them). Use uv rather than calling `python` directly, and pass `-o` to a scratch directory:

```sh
uv run create_module.py -n NAME -v VERSION -d "description" -u URL -a USERNAME -o /tmp/modtest
```

Any of `-n/-v/-d/-u` that you leave out is asked for interactively. After writing the file the script prompts to open it in an editor, unless you pass `-e`, which opens it right away. The username given with `-a` must exist locally (it is looked up with `pwd.getpwnam`). For local testing, override `module_template` with a relative path, because `config.json` points at the Sol path.

**The deployed script runs on Sol's system Python 3.6.8.** Until the uv restructure (Phase 3) ships, keep `create_module.py` 3.6-compatible: no dataclasses, walrus, `capture_output`, or `from __future__ import annotations`.

## How it works

1. It reads `config.json` (key `Settings`) from the script's own directory (`realpath(__file__)`). The `output_dir`, `domain`, `module_template`, `editor`, and `privileged_users` settings act as defaults, and CLI args override `output_dir` and `domain`.
2. It collects name, version, description, and URL, then wraps the description at 78 columns with a 2-space indent.
3. It works out the author. If the login user is in `privileged_users` (`root`, `software`), it asks for a personal username. It then takes the author name from GECOS, which on Sol looks like `[ First Last - University Staff - … ]`.
4. It replaces the `{{placeholder}}` strings in the template by plain string substitution, then writes `<output_dir>/<name>/<version>.lua`.

`module.tmpl` assumes installs live in `/packages/apps/<name>/<version>` and builds in `/packages/apps/build/<name>/<version>`. It prepends `bin`, `lib`, and `include` (as `CPATH`) and prints an `LmodMessage` banner on load.

## Known bugs (Phase 1 of PLAN.md fixes these)

- `{{asurite}}` is expanded to `user@domain`, and the template appends `@asu.edu` again. This has already produced about 63 live modulefiles with `@asu.edu@asu.edu`.
- The author name is `full_name.split()[1]`, which yields the first name only because Sol's GECOS starts with `[`. The decision is to use the full name.
- `{{version}}}` (an extra brace) in the commented-out `source_sh` example.
- No overwrite protection, and no validation of name or version, both of which become path components.

## Git

The remote is `git@github.com:ASU-KE/rc-create-module.git`. The `github.com` ssh alias uses Alan's work key (`acchapm1`). The active `gh` account may be `acchapdev`, so run gh commands as `GH_TOKEN=$(gh auth token -u acchapm1) gh …`. Alan is the only committer. Work in a `wt` worktree, and open a PR for each phase.
