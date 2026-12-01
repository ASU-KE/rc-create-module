---
name: create-module
description: Write an Lmod modulefile for software installed by hand under /packages/apps on ASU's Sol or Phoenix clusters, in the RC site format (createmodule). Use when someone has built or installed an application on Sol/Phoenix and needs its module, asks to "create a module", "make a modulefile", or "add a .lua for" an app, or wants an existing hand-written modulefile redone in the standard format. Renders and checks the file with Lmod, stages it in the user's scratch, and hands the install to the `software` user. Never writes /packages itself.
---

# Create an Lmod modulefile (ASU RC)

RC admins install hand-built software in `/packages/apps/<name>/<version>`, and its modulefile goes in `/packages/modulefiles/apps/<name>/<version>.lua`. The format comes from the site tool **`createmodule`** ([ASU-KE/rc-create-module](https://github.com/ASU-KE/rc-create-module)), installed on the cluster as the module `createmodule`. **Always render through it.** Never hand-write or hand-edit the template. It fills in the BLAME header, detects which path variables apply, escapes values for Lua, and has Lmod check the result.

## Hard rules

- **Never write under `/packages`**, and never use `sudo`, `su`, or `sudo -u software`. Everything in `/packages` is owned by `software`, and the human admin copies files there themselves. You stage the file in their scratch and give them the command.
- **The `createmodule` module is restricted to `grp_rcadmins`.** If `module load createmodule` fails, say so; don't work around it.
- **Don't add a load banner by default.** A load message is emitted only when `message` or `aliases` is given. Use them only when users need to know something to use the module (an alias, a required license setup, a non-obvious first step).
- Don't invent dependencies or versions. Confirm every `depends_on` with `module spider`.

## How to run createmodule

Use the first that's available:

1. **The sol MCP server's `render_modulefile` tool** (Claude Code: `mcp__sol__render_modulefile`; opencode: `sol_render_modulefile`). It takes structured arguments, so there's no quoting to get wrong. It previews by default; `write_dir` (under `$HOME`/`$SCRATCH` only) writes the file. Sol only.
2. **ssh** to the cluster's login alias (`sol` for Sol; ask the user for Phoenix's alias). Quote every value for the remote shell:
   ```sh
   ssh sol 'module load createmodule && createmodule --json --yes --check --stdout \
     --name=htop --version=3.3.0 --desc="Interactive process viewer." --url=https://htop.dev'
   ```
   Use `--flag=value` forms, so a value beginning with `-` is never read as a flag. If a value contains a single quote, write the arguments to a small script in scratch instead of nesting quotes.

`createmodule --help` lists every option. The ones you'll use:

| Option (CLI / MCP arg) | Use |
|---|---|
| `--name`, `--version` / `name`, `version` | Must match the install dir `/packages/apps/<name>/<version>` |
| `--desc` / `description` | 1–3 plain sentences: what it is and what it's for. The first sentence becomes `whatis` |
| `--url` / `url` | Project homepage |
| `--prefix` / `prefix` | Only if the install isn't at `/packages/apps/<name>/<version>` |
| `--load` / `loads` | Modules it was built against (compiler, MPI, libraries), with **explicit versions** |
| `--home` / `home` | Set `<NAME>_HOME`/`<NAME>_VERSION`, if users or build systems need them |
| `--setenv VAR=VALUE` / `setenv` | Runtime variables the app needs (license servers, data dirs) |
| `--prepend VAR=SUBDIR` / `prepend` | Extra paths that detection doesn't cover, e.g. `PYTHONPATH=lib/python3.11/site-packages` |
| `--alias NAME=CMD`, `--message` / `aliases`, `message` | Only when users must know something (see Hard rules) |
| `--family`, `--conflict` | Compilers/MPI and mutually exclusive tools |
| `--check` / `check` | Always. Lmod evaluates the file first and warns on unknown `--load` modules. Nothing is written if it fails |

## Workflow

1. **Confirm the install.** Get the cluster, name, version, and prefix. List the prefix (`list_dir`, or `ssh sol 'ls -la /packages/apps/<name>/<version>'`). Detection only emits `PATH`, `LD_LIBRARY_PATH`, `CPATH`, `MANPATH`, `INFOPATH` and `PKG_CONFIG_PATH` for subdirs that exist (`bin`, `lib`, `lib64`, `include`, `share/man`, `*/pkgconfig`, …). Anything else (Python site-packages, `share/<app>`, odd layouts) needs `prepend` or `setenv`.
2. **Gather the metadata.** Use the description and URL from the project's own docs. For dependencies, use the modules that were loaded during the build (check the build script or the conversation) and confirm each exact version with `module_spider`. Check `ldd <prefix>/bin/<exe>` for libraries that resolve outside the prefix; each of those usually needs a `--load`.
3. **Preview** with `check` on and nothing written. Read `warnings`:
   - `prefix … does not exist`: wrong name/version/prefix, or the install isn't done yet. Fix it before going on, unless the user says the module is being written ahead of the install.
   - `--load X: not found by module spider`: wrong name or version. Fix it.
   - `{ok: false, error}`: show the error and fix the input. Never edit the output by hand to get past it.
4. **Show the user the rendered file** and agree on any changes. Re-render; don't patch.
5. **Stage it** in the user's scratch: `write_dir=/scratch/<user>/transfer/<name>` (MCP), or `--output-dir=/scratch/$USER/transfer/<name>` without `--stdout` (CLI). The file lands at `/scratch/<user>/transfer/<name>/<name>/<version>.lua`.
6. **Hand off to `software`.** Give the user this command, with the paths filled in. It refuses to overwrite an existing modulefile:
   ```sh
   # as software
   src=/scratch/<user>/transfer/<name>/<name>/<version>.lua
   dst=/packages/modulefiles/apps/<name>/<version>.lua
   [ -e "$dst" ] && echo "exists: $dst" || { mkdir -p "$(dirname "$dst")" && install -m 644 "$src" "$dst"; }
   ```
   To replace an existing modulefile, say so explicitly and have them back it up first (`cp -p "$dst" "$dst.bak.$(date +%F)"`).
7. **Verify** after they've copied it, as the user: `module spider <name>/<version>`, then `module load <name>/<version>` and check the main command (`which_in_module`).

## Notes

- **Hidden versions:** Lmod hides `.<version>.lua`. createmodule rejects a leading `.`, so render the normal version and give a `dst` with the dot (`.../<name>/.<version>.lua`).
- **Default version:** don't add `.modulerc.lua` or `default` symlinks unless asked; Lmod picks the highest version.
- **Running as `software`:** it has `createmodule` on PATH (`~/.local/bin`), and must pass `--user=<their asurite>` so the BLAME line credits the person, not `software`. That's the admin's choice. This skill never runs commands as `software`.
- **Restricted modules, site rules, Phoenix specifics:** see the repo's `PLAN.md` and `README.md`.
