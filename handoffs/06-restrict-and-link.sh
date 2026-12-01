#!/usr/bin/env bash
# Handoff 06: restrict the createmodule module to RC admins, and put the
# installed createmodule on the `software` user's PATH.
# Run as the `software` user on Sol, then on Phoenix. Handoff 03 also runs it
# after each new install.
#
#   bash 06-restrict-and-link.sh           # dry run: validate and report only
#   bash 06-restrict-and-link.sh --apply   # make the changes
#
# What --apply does:
#   1. Writes $MODULEFILES/createmodule/.modulerc.lua so the module is hidden from,
#      and cannot be loaded by, anyone outside $GROUP except $ALLOW_USER. Lmod
#      combines notGroupA and notUserA with OR. An existing file that differs is
#      backed up first.
#   2. Points ~software/.local/bin/createmodule at the $VERSION install. Re-running
#      with a new VERSION re-points it.
#   3. Reports whether ~/.local/bin is on software's PATH. Dotfiles are not edited.
# The rc file is validated with this cluster's Lmod before anything is written.
#
# Overridable via env: VERSION, GROUP, ALLOW_USER, APPS_ROOT, MODULEFILES.
set -euo pipefail

VERSION="${VERSION:-2.0.0}"
GROUP="${GROUP:-grp_rcadmins}"
ALLOW_USER="${ALLOW_USER:-software}"
APPS_ROOT="${APPS_ROOT:-/packages/apps}"
MODULEFILES="${MODULEFILES:-/packages/modulefiles/apps}"

APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1

say() { printf '%s\n' "$*"; }
die() { say "ERROR: $*" >&2; exit 1; }

me="$(id -un)"
if ((APPLY)) && [[ "$me" != "software" ]]; then
  die "--apply must run as 'software' (you are '$me')"
fi
say "== Handoff 06 on $(hostname -s) as $me ($( ((APPLY)) && echo APPLY || echo 'DRY RUN'))"

MODDIR="$MODULEFILES/createmodule"
RC="$MODDIR/.modulerc.lua"
BIN="$APPS_ROOT/createmodule/$VERSION/bin/createmodule"
SW_HOME="$(getent passwd software | cut -d: -f6)"
LINK="$SW_HOME/.local/bin/createmodule"

[[ -d "$MODDIR" ]] || die "$MODDIR does not exist; run handoff 03 first"
[[ -x "$BIN" ]] || die "$BIN not found; run handoff 03 for VERSION=$VERSION first"
getent group "$GROUP" >/dev/null || die "group '$GROUP' not found"

# Lmod's `module` function and $LMOD_CMD may be missing in non-interactive shells.
if ! type module >/dev/null 2>&1 || [[ -z "${LMOD_CMD:-}" ]]; then
  # shellcheck disable=SC1091
  source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/lmod/lmod/init/bash
fi
[[ -n "${LMOD_CMD:-}" ]] || die "LMOD_CMD is not set; cannot find Lmod"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
rc_text() {  # rc_text GROUP USER
  cat <<EOF
-- Managed by rc-create-module handoffs/06-restrict-and-link.sh. Edits will be overwritten.
-- Only members of $GROUP (and the $ALLOW_USER user) can see or load createmodule.
hide{name="createmodule", notGroupA={"$1"}, notUserA={"$2"}}
forbid{name="createmodule", notGroupA={"$1"}, notUserA={"$2"},
       message="createmodule is for RC admins ($1) only"}
EOF
}
rc_text "$GROUP" "$ALLOW_USER" > "$work/modulerc.lua"

# --- 1. Validate the rules with this cluster's Lmod (catches key spelling such as notGroupA)
# in a temp MODULEPATH: an allowed user sees the module, and a simulated outsider does not.
lmod_avail() {  # lmod_avail RCFILE -> avail output on stdout; Lmod errors are fatal
  local mp="$work/mp.$RANDOM"
  mkdir -p "$mp/createmodule"
  printf 'whatis("test")\n' > "$mp/createmodule/$VERSION.lua"
  cp "$1" "$mp/createmodule/.modulerc.lua"
  local err
  err="$(MODULEPATH="$mp" LMOD_IGNORE_CACHE=1 "$LMOD_CMD" bash -t avail createmodule 2>&1 >/dev/null || true)"
  grep -q "Lmod has detected" <<<"$err" && die "this Lmod rejects the rc file:
$err"
  grep -v ':$' <<<"$err" || true
}
rc_text grp_nosuch_createmodule nosuch_createmodule_user > "$work/outsider.lua"
# Plain assignments, so set -e stops the script if lmod_avail dies inside $( ).
allowed_out="$(lmod_avail "$work/modulerc.lua")"
outsider_out="$(lmod_avail "$work/outsider.lua")"
if [[ "$me" == "$ALLOW_USER" ]] || id -nG | tr ' ' '\n' | grep -qx "$GROUP"; then
  [[ -n "$allowed_out" ]] || die "rules hide createmodule from an allowed user"
fi
[[ -z "$outsider_out" ]] || die "rules do not hide createmodule from outsiders"
say "rc file:  rules verified with Lmod $("$LMOD_CMD" --version 2>&1 | grep -o 'Version [0-9.]*' | head -1 | cut -d' ' -f2)"

rc_action="none (already up to date)"
if [[ ! -e "$RC" ]]; then
  rc_action="create $RC"
elif ! cmp -s "$RC" "$work/modulerc.lua"; then
  rc_action="replace $RC (backup to $RC.bak.<timestamp>)"
  diff -u "$RC" "$work/modulerc.lua" | sed 's/^/          /' || true
fi
say "rc file:  $rc_action"

# --- 2. Symlink. software's home is mode 700, so only software can inspect it.
link_action="unknown (run as software to inspect $SW_HOME)"
if [[ "$me" == "software" ]]; then
  if [[ -L "$LINK" && "$(readlink "$LINK")" == "$BIN" ]]; then
    link_action="none ($LINK -> $BIN)"
  elif [[ -e "$LINK" && ! -L "$LINK" ]]; then
    die "$LINK exists and is not a symlink; move it aside first"
  else
    link_action="point $LINK -> $BIN (currently: $(readlink "$LINK" 2>/dev/null || echo none))"
  fi
fi
say "symlink:  $link_action"

# --- 3. PATH (only meaningful when run as software from its login shell).
if [[ "$me" == "software" ]]; then
  if [[ ":$PATH:" == *":$SW_HOME/.local/bin:"* ]]; then
    say "PATH:     ~/.local/bin is on software's PATH"
  else
    say "PATH:     WARNING ~/.local/bin is NOT on PATH. Add this to $SW_HOME/.bashrc:"
    say "            export PATH=\"\$HOME/.local/bin:\$PATH\""
  fi
fi

if ((!APPLY)); then
  say "Dry run only. Re-run as software with --apply."
  exit 0
fi

umask 022
if [[ "$rc_action" == replace* ]]; then
  cp -p "$RC" "$RC.bak.$(date +%Y%m%d-%H%M%S)"
fi
if [[ "$rc_action" != none* ]]; then
  install -m 644 "$work/modulerc.lua" "$RC"
fi
mkdir -p "$(dirname "$LINK")"
ln -sfn "$BIN" "$LINK"

say "-- verify"
say "link:     $(readlink "$LINK")"
"$LINK" --help | head -1
module -t avail createmodule 2>&1 | grep -v ':$' | sed 's/^/avail:    /'
say "Done. Undo: rm $RC $LINK"
