# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`createmodule` creates Lmod Lua modulefiles for software installed by hand on ASU's Sol and Phoenix HPC clusters. RC admins share it, so changes affect the whole team. `PLAN.md` holds the agreed roadmap, the handoffs table, and a decisions log. Check it before starting work.

The code is a uv project in `src/createmodule/` (Python ≥ 3.11, Jinja2). It installs as the `createmodule` command and is deployed as the Lmod module `createmodule/<ver>` in `/packages/apps/createmodule/<ver>` (handoff 03). The module is restricted to `grp_rcadmins` plus the `software` user by a managed `.modulerc.lua`, and `~software/.local/bin/createmodule` links to the current version (handoff 06).

`scripts/fix_blame.py` is the exception: `software` runs it with Sol's **system Python 3.6.8** (`/usr/bin/python3`), so keep it 3.6-compatible (no dataclasses, walrus, `capture_output`, or `from __future__ import annotations`). Version 1 (`create_module.py` + `module.tmpl`) was removed after handoff 04 and is in git history up to `v2.0.0`.

## Commands

```sh
uv sync
uv run pytest                          # all tests
uv run pytest tests/test_cli.py -k force   # one test
uv run pytest --update-golden          # rewrite tests/golden/*.lua after an intended template change, then review the diff
uv run ruff check && uv run ruff format --check
uv run createmodule -n foo -v 1 -d "Foo." -a acchapm1 --stdout --yes
```

The `justfile` wraps these (`just test`, `just lint`, `just update-golden`, `just render-example`), plus `just stage-handoffs`, which rsyncs `handoffs/` to the Sol transfer dir. CI (`.github/workflows/ci.yml`) runs ruff and pytest on Python 3.11–3.13 with `luac -p` on the golden files (`tests/test_lua_syntax.py`, skipped locally without luac), `py_compile` of `scripts/fix_blame.py` in a Python 3.6 container, and shellcheck on `handoffs/*.sh`.

Ruff excludes `scripts/fix_blame.py`.

## Architecture

`cli.run()` builds a `ModuleSpec` (`render.py`), renders it with `templates/module.lua.j2`, optionally checks it with Lmod, then writes it. `cli.main()` handles output formats and the editor prompt.

- **`config.py`:** layered `Config`: packaged `site.json`, then `~/.config/createmodule/config.json` (XDG), then `$CREATEMODULE_CONFIG`, then CLI flags. It accepts the legacy `{"Settings": {...}}` wrapper and `module_template` key. Unknown keys raise `ConfigError`.
- **`identity.py`:** the author is the full name from GECOS. Sol's form is `[ First Last - University Staff - … ]`. `--author` or `author_name` overrides it. Privileged users (`root`, `software`) must pass `-a/--user`.
- **`detect.py`:** emits `prepend_path` only for subdirs that exist under the prefix. A missing prefix falls back to bin/lib/include with a warning.
- **`render.py`:** all validation lives in `ModuleSpec.validate()`. Name and version become path components. Free text goes inside Lua `[===[ ]===]` long strings, so `]===]` is rejected. Anything in a `"..."` literal goes through the `lua` filter. Decision 5: the `LmodMessage` load banner is emitted only when `--message` or `--alias` is given (`spec.banner`).
- **`lmod.py`:** used only when `$LMOD_CMD` is set. `check_modulefile` runs `$LMOD_CMD bash show` against a temp `MODULEPATH`. Use `show`, not `--raw show`: `--raw` only prints the file and misses Lua errors. `module_exists` uses `spider`, which exits 0 with **empty** output for a missing module, so "found" means it printed something.
- **`--json`** returns `{ok, path, written, content, warnings, checked, config}` or `{ok: false, error}`. The `create-module` skill and the sol-mcp `render_modulefile` tool call the CLI this way (`--stdout --json --check`) rather than duplicating the template.

## Agent skill and plugin

`skills/create-module/SKILL.md` is agent-neutral: it names tools for both Claude Code (`mcp__sol__…`) and opencode (`sol_…`), with an ssh fallback. The repo is also a Claude Code plugin marketplace: `.claude-plugin/marketplace.json` (marketplace `asu-rc`) lists this repo root (`"source": "./"`) as plugin `rc-create-module`, whose `plugin.json` has a version to keep in step with `pyproject.toml`. Check with `claude plugin validate .`. Its two warnings (CLAUDE.md isn't plugin context, and there's no icon) are expected. opencode users link the skill with `just install-skill`. When changing CLI flags, update the skill's option table too.

## `/packages` belongs to `software`

**Everything under `/packages` on Sol and Phoenix is changed only by Alan, as `software`.** Never write there. Stage a dry-run-by-default handoff script in `/scratch/acchapm1/transfer/createmodule/`, give the command to run, and track it in PLAN.md's handoffs table. Dry runs may run as `acchapm1`, but must not write under `/packages` (use a temp clone and `GIT_OPTIONAL_LOCKS=0`).

Handoff scripts live in `handoffs/NN-slug.sh`. Each one is a dry run unless given `--apply`, refuses `--apply` unless run as `software`, is idempotent, and backs up or archives before removing anything. Handoff 03's dry run is a full trial install into a temp dir. Set `REF=<branch>` to test an unmerged branch before the tag exists. Handoff 03 checks that the ref exists and, after `--apply`, runs handoff 06 from the same directory. When releasing a new version: bump `pyproject.toml`, merge, `git tag -a vX.Y.Z` and push the tag, then stage and run handoff 03 with `VERSION=X.Y.Z`. Lmod rc keys are version-specific: Lmod 9.4 uses `notGroupA`/`notUserA` (not `notUserGroups`), and handoff 06 checks the rules with the cluster's Lmod before writing.

## Testing on Sol

```sh
rsync -a --exclude .venv --exclude .git ./ sol:/scratch/acchapm1/transfer/createmodule/<test>/src/
ssh sol 'cd …/src && module load uv/0.13.7 && UV_CACHE_DIR=/scratch/acchapm1/.cache/uv uv run pytest -q'
```

On Sol, `--check` exercises the real Lmod. To load a generated module, use `module use <dir>` and do not pipe `module load` (a pipe runs it in a subshell).

## Git

The remote is `git@github.com:ASU-KE/rc-create-module.git` (public). The `github.com` ssh alias uses Alan's work key (`acchapm1`). The active `gh` account may be `acchapdev`, so run gh commands as `GH_TOKEN=$(gh auth token -u acchapm1) gh …`. Alan is the only committer. Work in a `wt` worktree, and open a PR for each phase.
