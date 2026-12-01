#!/usr/bin/env bash
# Handoff 03: install createmodule as an Lmod module, built with itself.
# Run as the `software` user on Sol, then on Phoenix.
#
#   bash 03-install-createmodule.sh --user ASURITE           # dry run
#   bash 03-install-createmodule.sh --user ASURITE --apply   # install
#
# The dry run does a complete trial install into a temp dir (as whoever runs it)
# and prints the modulefile it would write, validated by Lmod. Nothing under
# /packages is touched.
#
# --apply installs into $PREFIX:
#   $PREFIX/bin/createmodule   entry point
#   $PREFIX/tools/             uv tool venv
#   $PREFIX/python/            uv-managed CPython (self-contained, no system python)
# then writes $MODULEFILES/createmodule/$VERSION.lua by running the new createmodule.
# After --apply it runs handoff 06 (if staged alongside) to write the group-restriction
# .modulerc.lua and point ~software/.local/bin/createmodule at this version.
# It refuses if either already exists. Rollback: rm -rf "$PREFIX" "$MODFILE".
#
# Overridable via env: VERSION, REF, UV_MODULE, PYTHON, APPS_ROOT, MODULEFILES.
set -euo pipefail

VERSION="${VERSION:-2.0.0}"
REF="${REF:-v$VERSION}"
UV_MODULE="${UV_MODULE:-uv/0.13.7}"
PYTHON="${PYTHON:-3.12}"
APPS_ROOT="${APPS_ROOT:-/packages/apps}"
MODULEFILES="${MODULEFILES:-/packages/modulefiles/apps}"
REPO="https://github.com/ASU-KE/rc-create-module"

APPLY=0
ADMIN=""
while (($#)); do
  case "$1" in
    --apply) APPLY=1 ;;
    --user) ADMIN="${2:?--user needs a value}"; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

say() { printf '%s\n' "$*"; }
die() { say "ERROR: $*" >&2; exit 1; }

[[ -n "$ADMIN" ]] || die "pass --user ASURITE (your personal username, for the BLAME line)"
getent passwd "$ADMIN" >/dev/null || die "user '$ADMIN' not found"
me="$(id -un)"
if ((APPLY)) && [[ "$me" != "software" ]]; then
  die "--apply must run as 'software' (you are '$me')"
fi

PREFIX="$APPS_ROOT/createmodule/$VERSION"
MODFILE="$MODULEFILES/createmodule/$VERSION.lua"

say "== Handoff 03 on $(hostname -s) as $me ($( ((APPLY)) && echo APPLY || echo 'DRY RUN: trial install in a temp dir'))"
say "source:     $REPO @ $REF"
say "prefix:     $PREFIX"
say "modulefile: $MODFILE"
say "uv module:  $UV_MODULE, python $PYTHON"

# Fail early, with a clear message, if the tag or branch hasn't been pushed.
git ls-remote --exit-code "$REPO" "refs/tags/$REF" "refs/heads/$REF" >/dev/null 2>&1 \
  || die "$REF not found in $REPO (tag it and push: git tag -a $REF && git push origin $REF)"

if ((APPLY)); then
  [[ ! -e "$PREFIX" ]] || die "$PREFIX already exists"
  [[ ! -e "$MODFILE" ]] || die "$MODFILE already exists"
fi

# Lmod's `module` function isn't defined in non-interactive shells.
if ! type module >/dev/null 2>&1; then
  # shellcheck disable=SC1091
  source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/lmod/lmod/init/bash
fi
module load "$UV_MODULE" >/dev/null 2>&1 || die "module load $UV_MODULE failed"
command -v uv >/dev/null || die "uv not on PATH after module load $UV_MODULE"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
if ((APPLY)); then
  target="$PREFIX"
else
  target="$work/prefix"
fi

umask 022
# Keep everything under the target prefix; ignore any uv.toml or env from the uv module.
export UV_NO_CONFIG=1
export UV_CACHE_DIR="$work/cache"
export UV_TOOL_DIR="$target/tools"
export UV_TOOL_BIN_DIR="$target/bin"
export UV_PYTHON_INSTALL_DIR="$target/python"
export UV_PYTHON_PREFERENCE=only-managed
unset UV_PYTHON_BIN_DIR VIRTUAL_ENV

say "-- installing"
uv tool install --quiet --python "$PYTHON" "createmodule @ git+$REPO@$REF"
"$target/bin/createmodule" --help >/dev/null || die "installed createmodule does not run"
venv_py="$UV_TOOL_DIR/createmodule/bin/python"
say "installed:  createmodule $("$venv_py" -c "import importlib.metadata as m; print(m.version('createmodule'))") on $("$venv_py" --version)"

# Build the modulefile with the tool itself. Path detection inspects the real install
# ($target), which contains only bin/ at the top level, so the module just prepends PATH.
args=(
  -n createmodule -v "$VERSION"
  -d "Create Lmod Lua modulefiles for software installed by hand in /packages/apps. Run 'createmodule --help' for options."
  -u "$REPO"
  -a "$ADMIN"
  --check --yes --no-edit
)
say "-- modulefile"
if ((APPLY)); then
  "$target/bin/createmodule" "${args[@]}" --prefix "$PREFIX" -o "$MODULEFILES"
  chmod 644 "$MODFILE"
  say "-- verify"
  module use "$MODULEFILES" 2>/dev/null || true
  module load "createmodule/$VERSION" && createmodule --help | head -2
  here="$(cd "$(dirname "$0")" && pwd)"
  if [[ -f "$here/06-restrict-and-link.sh" ]]; then
    say "-- handoff 06: restrict to grp_rcadmins, link into ~software/.local/bin"
    VERSION="$VERSION" APPS_ROOT="$APPS_ROOT" MODULEFILES="$MODULEFILES" \
      bash "$here/06-restrict-and-link.sh" --apply
  else
    say "NOTE: 06-restrict-and-link.sh not found next to this script; run it separately."
  fi
  say "Done. Rollback if needed: rm -rf $PREFIX $MODFILE"
else
  # Detect against the trial prefix, then show the file with the real prefix substituted.
  "$target/bin/createmodule" "${args[@]}" --prefix "$target" --stdout | sed "s#$target#$PREFIX#g"
  say "-- size of the trial install: $(du -sh "$target" | cut -f1)"
  say "After --apply, handoff 06 runs automatically to restrict the module and update the symlink."
  say "Dry run only. Re-run as software with --apply to install."
fi
