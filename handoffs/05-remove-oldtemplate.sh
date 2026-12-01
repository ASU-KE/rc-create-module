#!/usr/bin/env bash
# Handoff 05: Remove the obsolete oldtemplate/ modulefiles that show up in `module avail`.
# Run as the `software` user on Sol, then on Phoenix.
#
#   bash 05-remove-oldtemplate.sh           # dry run: show what would be archived and removed
#   bash 05-remove-oldtemplate.sh --apply   # archive to a tarball in ~software, then remove
#
# Restore: tar -xzpf <tarball> -C "$MODULEFILES"
set -euo pipefail

MODULEFILES="${MODULEFILES:-/packages/modulefiles/apps}"
TARGET="$MODULEFILES/oldtemplate"
REQUIRE_CREATEMODULE=0   # refuse unless the createmodule module is installed (handoff 03)
APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1

say() { printf '%s\n' "$*"; }
die() { say "ERROR: $*" >&2; exit 1; }

me="$(id -un)"
if ((APPLY)) && [[ "$me" != "software" ]]; then
  die "--apply must run as 'software' (you are '$me')"
fi
say "== Handoff 05 on $(hostname -s) as $me ($( ((APPLY)) && echo APPLY || echo 'DRY RUN'))"

if [[ ! -e "$TARGET" ]]; then
  say "$TARGET does not exist: nothing to do."
  exit 0
fi
if ((REQUIRE_CREATEMODULE)) && ! compgen -G "$MODULEFILES/createmodule/*.lua" >/dev/null; then
  die "no createmodule modulefile in $MODULEFILES/createmodule; run handoff 03 first"
fi

say "target: $TARGET ($(du -sh "$TARGET" | cut -f1), $(find "$TARGET" -type f | wc -l) files)"
find "$TARGET" -maxdepth 2 -not -path '*/.git/*' | sed "s#^$MODULEFILES/#  #"

backup="$HOME/remove-oldtemplate-$(date +%Y%m%d-%H%M%S).tar.gz"
if ((! APPLY)); then
  say "Would archive to $backup and then remove $TARGET."
  say "Dry run only. Re-run as software with --apply."
  exit 0
fi

tar -czpf "$backup" -C "$MODULEFILES" "oldtemplate"
tar -tzf "$backup" >/dev/null || die "backup $backup is unreadable; nothing removed"
rm -rf "$TARGET"
say "Archived to $backup and removed $TARGET."
say "Restore with: tar -xzpf $backup -C $MODULEFILES"
