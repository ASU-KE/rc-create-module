# PLAN: createmodule fixes, improvements, and team tooling

Repo: `github.com/ASU-KE/rc-create-module` (local clone: `template/`, current Sol checkout: `/packages/modulefiles/apps/template`)
Status: **agreed 2026-12-01**. Phases 0–5 and 7 merged (#6–#11); on Sol, handoffs 01–06 are done. Phase 6 in review (skill + plugin here, `render_modulefile` in acchapdev/sol-mcp#3, sol skill pointer in asudocs). Remaining: Phoenix rollout.

## Goals

1. Fix the bugs found in the current script and template, including the bad modulefiles they have already produced.
2. Turn `createmodule` into a tested, non-interactive-capable uv project that the whole RC team can run on Sol and Phoenix.
3. Let Claude Code and opencode users on the team produce modulefiles in the `module.tmpl` format, through a shared skill plus a `sol-mcp` tool. Both are driven by the same CLI so the format lives in one place.

## Ground rule: `/packages` belongs to `software`

**Every change under `/packages` on Sol or Phoenix is done by Alan as the `software` user.** Claude never writes there. For each such step, Claude prepares a **handoff** consisting of:

- a script staged at `/scratch/acchapm1/transfer/createmodule/handoff-NN-<slug>.sh`
- defaulting to a dry run (prints what it would do). It acts only with `--apply`
- idempotent and safe to re-run, with backups for anything it modifies or removes
- a one-line command for Alan to run, e.g. `sudo -iu software bash /scratch/acchapm1/transfer/createmodule/handoff-01-deploy-fixes.sh --apply`

Handoffs are tracked in the [Handoffs](#handoffs-to-software) table below.

## What we know (checked 2026-12-01)

| Fact | Source |
|---|---|
| Sol's deployed copy is a git checkout that matches local `main`, including the uncommitted `config.json` change | md5 comparison over ssh |
| Sol `/usr/bin/python3` is 3.6.8 (Rocky 8.10). `uv/0.12.5`, `uv/0.13.7` and `pixi/latest` modules exist | ssh sol |
| Phoenix uses the same `/packages/modulefiles/apps` layout as Sol. Alan is installing uv and pixi there and will keep module names the same as on Sol where possible | Alan |
| 434 `.lua` files in `apps/`, 268 with a `-- BLAME:` header. **71** regular files (plus symlinks to them) have `@asu.edu@asu.edu`: 51 acchapm1, 12 jeburks2, 7 tianche5, 1 wdizon. All are on line 2, the BLAME line | grep on Sol |
| Teammates run the script (tianche5, wdizon, jeburks2 appear in BLAME lines) | grep on Sol |
| GECOS looks like `[ Alan Chapman - University Staff - … ]`. `split()[1]` gives "Alan" only because `[` is the first token | `getent passwd` |
| Local branch `sol` is stale (its changes are already in `main`) | `git show sol` |
| `oldtemplate/old/{1.0.0,2.0.0}` appears in `module avail` for every user | `module -t avail` |
| The team uses Claude Code and opencode (maybe other agents) | Alan |
| `acchapdev/sol-mcp` stays where it is and will be made public | Alan |

## Phase 0: Housekeeping (repo only)

- [x] `wt switch --create chore-housekeeping` in `template/`
- [x] Commit the Sol `module_template` path in `config.json` (the committed value is a personal Mac path)
- [x] Delete the stale local `sol` branch and the merged remote `configs` branch
- [x] Move `CLAUDE.md` and `PLAN.md` into the repo
- [x] Add `.gitignore` (`__pycache__/`, `.venv/`, test output)
- [x] Fix the README typo "scipt"

## Phase 1: Bug fixes (small PR, still stdlib and Python 3.6-safe, deployed right away)

Ship these before the restructure so no more bad files get written. The fixes run on the current 3.6 checkout, so this phase avoids 3.7+ features.

- [x] **Double domain:** have the template use `<{{email}}>` and the script build `email = user + "@" + domain`. Stop appending the domain to `{{asurite}}`
- [x] **`{{version}}}`** typo in the `source_sh` example line
- [x] **Author = full name:** parse GECOS properly: strip `[ ]`, take the text before ` - ` (giving `Alan Chapman`), and fall back to the username. Add a `--author "Name"` override
- [x] **Overwrite protection:** refuse if `<name>/<version>.lua` exists unless `--force`
- [x] **Input validation:** reject `/`, `..`, and whitespace in name and version
- [x] **Env var names:** add `{{env_name}}` (uppercase, non-alnum → `_`) so `py-foo` gets `PY_FOO_HOME`
- [x] **Handoff 01** (`handoffs/01-deploy-fixes.sh`): reset the checkout's origin to the plain public URL, discard the identical uncommitted `config.json`, then fast-forward to `main`. Run on Sol, and on Phoenix if it has its own checkout

## Phase 2: Fix existing modulefiles

- [x] `scripts/fix_blame.py`: scan `/packages/modulefiles/apps/**/*.lua`, rewrite `@<domain>@<domain>` → `@<domain>` in the `BLAME` line only. Dry run by default (file list + unified diff). `--apply` preserves mode and mtime and writes a single tarball backup first
- [x] Claude runs the dry run as `acchapm1` (read access is enough) and shares the report: `/scratch/acchapm1/transfer/createmodule/handoff-02-dry-run.txt` (71 files)
- [x] **Handoff 02:** apply on Sol (done 2026-12-01: 71 files fixed, 0 remaining), then on Phoenix
- [x] Modulefiles with no BLAME header are **left alone** (decided)

## Phase 3: Restructure as a uv project

```
rc-create-module/
  pyproject.toml            # [project.scripts] createmodule = "createmodule.cli:main"
  src/createmodule/
    cli.py  config.py  render.py  detect.py  identity.py  lmod.py
    templates/module.lua.j2
    site.json               # packaged site defaults (output_dir, domain, editor, privileged_users)
  tests/
  scripts/fix_blame.py
  skills/create-module/     # Phase 6
  handoffs/                 # handoff script sources, staged to /scratch for Alan
```

- [x] **Jinja2 with `StrictUndefined`** (keeps `{{var}}` syntax, missing vars are errors, conditionals replace commented-out blocks)
- [x] **Layered config:** packaged `site.json`, then `~/.config/createmodule/config.json`, then `CREATEMODULE_CONFIG`, then CLI flags. Site defaults ship inside the package, so the `/packages/modulefiles/apps/template` checkout is no longer needed
- [x] **Python:** `requires-python >= 3.11` with a uv-managed interpreter, so the runtime never touches system 3.6
- [ ] **Deployment as a module** (done in Phase 7 as handoff 03): `uv tool install` into `/packages/apps/createmodule/<ver>` with `UV_TOOL_DIR` and `UV_PYTHON_INSTALL_DIR` under that prefix (self-contained). Its modulefile is generated by createmodule itself. Teammates run `module load createmodule`
- [ ] The install is a handoff script (see Phase 7) that uses `module load uv/<ver>`. Same module name on both clusters

## Phase 4: CLI features

| Flag | Purpose |
|---|---|
| `--load MOD` (repeatable) | Emit `depends_on()` lines. Warn if `module spider` can't find it |
| `--setenv K=V`, `--prepend VAR=subpath` (repeatable) | Extra env lines |
| `--alias NAME=CMD` (repeatable) | Emit `set_alias()` and add it to the load message (see Phase 5) |
| `--message TEXT` | Free-form usage note shown on load (see Phase 5) |
| `--detect` (default on) | Inspect `/packages/apps/<name>/<version>` and emit path lines only for dirs that exist (`bin`, `lib`, `lib64`, `include`, `share/man`, `lib/pkgconfig`). Warn if the prefix is missing |
| `--stdout` / `--dry-run` | Print the rendered file and write nothing |
| `--json` | Machine-readable result (path, rendered text, warnings) for sol-mcp and the skill |
| `--yes` / `--no-edit` | Fully non-interactive. Error on missing required fields instead of prompting |
| `--force` | Overwrite an existing modulefile |
| `--check` | Render into a temp `MODULEPATH` and run `$LMOD_CMD bash show name/version` (not `--raw`, which only prints the file), failing on Lmod errors. Also warns about `--load` modules `spider` can't find |
| `--from-existing PATH` | Re-render an older modulefile into the new format (stretch goal) |

All of the above are implemented except `--from-existing`, which is deferred. Also added: `--home` (`<NAME>_HOME`/`_VERSION`), `--conflict`, `--family`, `--template FILE`, and `-a/--user` (`--asurite` kept as an alias).

- [x] Header: `-- BLAME: Alan Chapman <acchapm1@asu.edu>` (**full name**), plus `BUILD_DATE`, `BUILD_PATH`, `GENERATED_BY: createmodule <ver>`
- [x] Only emit the path lines whose dirs exist (from `--detect`)
- [x] `whatis()` per field (Name, Version, Description, URL) for `module keyword`. `help()` keeps the long form
- [x] **Load banner only when there is something the user needs:** the `LmodMessage` block is emitted only if `--message` or `--alias` was given, and it shows that text and the aliases. Plain modules load silently
- [x] Optional `family()` / `conflict()` blocks for compiler or MPI-style software

## Phase 6: Team tooling (Claude Code + opencode)

Principle: **one renderer.** The skill and the MCP tool both call `createmodule --stdout --json`, so neither holds its own copy of the template.

- [x] **`create-module` skill** at `skills/create-module/SKILL.md` in this repo, written in the agent-neutral `SKILL.md` format (frontmatter `name` + `description`, no Claude-only tool names in required steps). It:
  - gathers name, version, URL, description, deps, aliases, and usage notes from the build session
  - resolves dependency module names with `module spider` (via sol-mcp or ssh)
  - renders through the CLI: `ssh <cluster> 'module load createmodule && createmodule … --stdout --json --check'`
  - stages the result in `/scratch/<user>/transfer/<name>/` and gives the user a no-clobber `install -m 644` command to run as `software`
- [x] **Distribution:**
  - Claude Code: `.claude-plugin/{marketplace,plugin}.json` (marketplace `asu-rc`, plugin `rc-create-module`, `"source": "./"`). `/plugin marketplace add ASU-KE/rc-create-module`, then `/plugin install rc-create-module@asu-rc`. `claude plugin validate .` passes
  - opencode: verified against opencode.ai/docs/skills. It reads `~/.config/opencode/skills/<id>/SKILL.md`, and also `~/.claude/skills` and `.claude/skills`
  - `just install-skill [opencode|claude]` symlinks it, for anyone with a clone
- [x] **sol-mcp `render_modulefile` tool** in `acchapdev/sol-mcp` (stays there and goes public): arguments mirror the CLI flags. It runs `createmodule --json --check` and writes only under `$SCRATCH`. Offline argv/fencing/quoting tests, and tested over MCP on Sol from the dev deploy. PR acchapdev/sol-mcp#3; `just deploy` after merge
- [ ] Update the `sol` skill in `asurcdocs` to point to `create-module` for modulefile work

## Phase 7: Tests, CI, rollout

- [x] pytest (landed with Phases 3–5): golden-file renders (with/without banner, aliases, deps), GECOS parsing, name validation, config layering, `--detect` on a temp tree, `fix_blame` dry run and apply
- [x] GitHub Actions (`.github/workflows/ci.yml`): ruff + pytest on Python 3.11–3.13 with `luac -p` on the golden files, `py_compile` of the legacy scripts on Python 3.6, and `shellcheck` on `handoffs/`
- [x] `justfile`: `test`, `lint`, `fmt`, `update-golden`, `render-example`, `stage-handoffs` (`install-skill` comes with Phase 6)
- [x] Tag `v2.0.0` on main (`a07fe6d`). Handoff 03 installs from the tag and now checks that it exists
- [x] **Handoff 03** (`handoffs/03-install-createmodule.sh --user ASURITE`): `uv tool install` from the tag into `/packages/apps/createmodule/2.0.0` (bin, tools venv, and uv-managed Python 3.12, about 108 MB), then writes its own modulefile with `--check`. The dry run is a full trial install in a temp dir. Sol, then Phoenix (`UV_MODULE=...` if the name differs). **Done on Sol** (98 MB of files, 343 MB on NFS by `du`)
- [x] **Handoff 04** (`handoffs/04-retire-template-checkout.sh`): retire the `/packages/modulefiles/apps/template` checkout (after 03 is verified and the team is told to use `module load createmodule`). Archive it to a tarball, then remove it. It refuses until a `createmodule` modulefile exists. Afterwards, a follow-up PR deletes the legacy root files. **Done on Sol**, and the legacy root files are deleted in the handoff 06 PR
- [x] **Handoff 05** (`handoffs/05-remove-oldtemplate.sh`): remove `oldtemplate/` from `/packages/modulefiles/apps` (tarball backup first) on both clusters. **Done on Sol**
- [x] Announce to the team: Slack message drafted 2026-12-01 (Alan sends it)
- [x] **Handoff 06** (`handoffs/06-restrict-and-link.sh`): write `createmodule/.modulerc.lua` so only `grp_rcadmins` members and the `software` user can see or load the module (`hide` + `forbid` with `notGroupA`/`notUserA`, checked with the cluster's Lmod, including a simulated outsider), and link `~software/.local/bin/createmodule` to the installed version. Handoff 03 runs it after every future install. **Done on Sol**

## Handoffs to `software`

| # | What | Cluster(s) | Depends on | Status |
|---|---|---|---|---|
| 01 | Reset origin URL, fast-forward the template checkout to Phase 1 | Sol (+ Phoenix if present) | Phase 1 merged | done on Sol 2026-12-01 |
| 02 | `fix_blame.py --apply` | Sol, Phoenix | Phase 2 merged, dry run reviewed | done on Sol 2026-12-01 |
| 03 | Install `createmodule/2.0.0` module | Sol, Phoenix | v2.0.0 tagged, uv module on Phoenix | done on Sol 2026-12-01 |
| 04 | Retire `/packages/modulefiles/apps/template` checkout | Sol, Phoenix | 03 verified, team notified | done on Sol 2026-12-01 |
| 05 | Remove `oldtemplate/` modulefiles | Sol, Phoenix | none (can be done any time) | done on Sol 2026-12-01 |
| 06 | Restrict module to grp_rcadmins + software, and link ~software/.local/bin/createmodule | Sol, Phoenix | 03 | done on Sol 2026-12-01 |

## Suggested order

Phase 0, 1 (handoff 01), 2 (handoff 02), then 3+4+5 in one feature branch, then 7 (handoffs 03 to 05), then 6. Each phase gets its own `wt` branch and PR on ASU-KE.

## Waiting on

- **Phoenix:** the uv and pixi module names once installed, and the ssh host alias for Phoenix (for read-only checks and the skill's `--cluster` choice)
- **Phoenix checkout:** does Phoenix have its own `/packages/modulefiles/apps/template` checkout, or a shared filesystem with Sol?

## Decisions log

| # | Question | Decision |
|---|---|---|
| 1 | Move sol-mcp to ASU-KE? | No. It stays at `acchapdev/sol-mcp` and goes public |
| 2 | Which agents to support | Claude Code and opencode |
| 3 | Retire the `/packages/modulefiles/apps/template` checkout | Yes, as handoff 04 |
| 4 | Remove `oldtemplate/` | Yes, as handoff 05 |
| 5 | Load banner | Only when the module has user-facing info (aliases, usage notes) |
| 6 | Name in BLAME | Full name |
| 7 | Backfill BLAME headers | No, leave them alone |
| 8 | Packaging | uv project, deployed as a `createmodule` module |
| 9 | Existing bad BLAME lines | Fix with a dry-run-first script (handoff 02) |
| 10 | Who can use createmodule | Only `grp_rcadmins` members and the `software` user, via Lmod `hide`/`forbid` (handoff 06). No filesystem lockdown, because `software` isn't in `grp_rcadmins` |
| 11 | createmodule for the `software` user | Symlink `~software/.local/bin/createmodule` to the installed version, not a second install |
