# createmodule

`createmodule` creates Lmod Lua modulefiles for software installed by hand on ASU Research Computing's Sol and Phoenix clusters. It inspects the install prefix, adds only the path variables that apply, and writes `<modulefiles>/<name>/<version>.lua` with a standard header recording who built it and when.

## Quick start (on Sol or Phoenix)

> The module is visible to members of `grp_rcadmins` and the `software` user only. As `software`, `createmodule` is also on PATH via `~/.local/bin`, so no `module load` is needed.

```sh
module load createmodule
createmodule -n htop -v 3.3.0 -d "Interactive process viewer." -u https://htop.dev
```

As `software`, pass your own username so the BLAME line credits you:

```sh
createmodule -a asurite -n htop -v 3.3.0 -d "Interactive process viewer." --check
```

Any of `-n`, `-v`, `-d` or `-u` that you leave out is asked for interactively.

## Common options

| Option | What it does |
|---|---|
| `--prefix PATH` | Install prefix (default `/packages/apps/NAME/VERSION`) |
| `--load MOD` | Add `depends_on("MOD")`. Repeatable. `--check` warns if `module spider` can't find it |
| `--home` | Set `<NAME>_HOME` and `<NAME>_VERSION` (`py-foo` becomes `PY_FOO_HOME`) |
| `--setenv VAR=VALUE` | Add `setenv()`. Repeatable |
| `--prepend VAR=SUBDIR` | Add `prepend_path(VAR, prefix/SUBDIR)`. Repeatable |
| `--alias NAME=COMMAND` | Add `set_alias()`, listed in the load message. Repeatable |
| `--message TEXT` | Usage note printed on `module load` |
| `--family`, `--conflict` | Lmod `family()` / `conflict()` |
| `--no-detect` | Skip inspecting the prefix and always add `bin`, `lib`, `include` |
| `--check` | Have Lmod evaluate the file first. Nothing is written if it fails |
| `--stdout` | Print the modulefile instead of writing it |
| `--json` | Print a JSON result and never prompt (for scripts and agents) |
| `-f`, `--force` | Overwrite an existing modulefile |
| `-y`, `--yes` | Never prompt. Fail if a required value is missing |

By default the module prints nothing on load. A load message appears only if you pass `--message` or `--alias`, that is, when users need to know something to use the module.

**Path detection:** `createmodule` looks in the prefix for `bin`, `lib`, `lib64`, `include`, `share/man`, `man`, `share/info` and `*/pkgconfig`, and only adds the variables for directories that exist. If the prefix doesn't exist yet, it falls back to `bin`, `lib` and `include` and warns you.

## Agent skill (Claude Code and opencode)

The `create-module` skill (`skills/create-module/SKILL.md`) lets an agent write modulefiles in this format. It gathers the metadata, checks dependencies with `module spider`, renders with `createmodule --check`, stages the file in your scratch, and gives you the copy command to run as `software`. It never writes `/packages`.

- **Claude Code:** `/plugin marketplace add ASU-KE/rc-create-module`, then `/plugin install rc-create-module@asu-rc`
- **opencode** (or Claude Code without the plugin): clone this repo, then `just install-skill` (opencode) or `just install-skill claude`. Either links `skills/create-module` into your skills directory, and `git pull` keeps it current

With the [sol MCP server](https://github.com/acchapdev/sol-mcp) connected, the skill uses its `render_modulefile` tool. Otherwise it runs `createmodule` over ssh.

## Configuration

Settings are layered, lowest precedence first:

1. `site.json` packaged with the tool (`output_dir`, `apps_root`, `build_root`, `domain`, `editor`, `privileged_users`)
2. `~/.config/createmodule/config.json`
3. the file named by `$CREATEMODULE_CONFIG`
4. command-line flags

For example, a user config could set `{"author_name": "Your Name", "editor": "nano"}`. Unknown keys are errors.

## Development

```sh
uv sync
uv run pytest                   # tests (use --update-golden after an intended template change)
uv run ruff check && uv run ruff format --check
uv run createmodule --help
```

Or use `just` (`just --list`). CI runs ruff, pytest (including `luac -p` on the golden modulefiles), a Python 3.6 compile check of `scripts/fix_blame.py`, and shellcheck on `handoffs/`.

The template is `src/createmodule/templates/module.lua.j2` (Jinja2, `StrictUndefined`). Use `--template FILE` to try a different one.

Version 1 (`create_module.py` + `module.tmpl`, run from a git checkout at `/packages/modulefiles/apps/template`) was retired in December 2026. It is in the git history up to tag `v2.0.0`.
