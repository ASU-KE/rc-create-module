#!/usr/bin/env bash
# Handoff 04: Retire the legacy createmodule checkout (replaced by `module load createmodule`).
# Run as the `software` user on Sol, then on Phoenix.
#
#   bash 04-retire-template-checkout.sh           # dry run: show what would be archived and removed
#   bash 04-retire-template-checkout.sh --apply   # archive to a tarball in ~software, then remove
#
# Restore: tar -xzpf <tarball> -C "$MODULEFILES"
set -euo pipefail

MODULEFILES="${MODULEFILES:-/packages/modulefiles/apps}"
TARGET="$MODULEFILES/template"
REQUIRE_CREATEMODULE=1   # refuse unless the createmodule module is installed (handoff 03)
APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1

say() { printf '%s\n' "$*"; }
die() { say "ERROR: $*" >&2; exit 1; }

me="$(id -un)"
if ((APPLY)) && [[ "$me" != "software" ]]; then
  die "--apply must run as 'software' (you are '$me')"
fi
say "== Handoff 04 on $(hostname -s) as $me ($( ((APPLY)) && echo APPLY || echo 'DRY RUN'))"

if [[ ! -e "$TARGET" ]]; then
  say "$TARGET does not exist: nothing to do."
  exit 0
fi
if ((REQUIRE_CREATEMODULE)) && ! compgen -G "$MODULEFILES/createmodule/*.lua" >/dev/null; then
  die "no createmodule modulefile in $MODULEFILES/createmodule; run handoff 03 first"
fi

say "target: $TARGET ($(du -sh "$TARGET" | cut -f1), $(find "$TARGET" -type f | wc -l) files)"
find "$TARGET" -maxdepth 2 -not -path '*/.git/*' | sed "s#^$MODULEFILES/#  #"

backup="$HOME/retire-template-checkout-$(date +%Y%m%d-%H%M%S).tar.gz"
if ((! APPLY)); then
  say "Would archive to $backup and then remove $TARGET."
  say "Dry run only. Re-run as software with --apply."
  exit 0
fi

tar -czpf "$backup" -C "$MODULEFILES" "template"
tar -tzf "$backup" >/dev/null || die "backup $backup is unreadable; nothing removed"
rm -rf "$TARGET"
say "Archived to $backup and removed $TARGET."
say "Restore with: tar -xzpf $backup -C $MODULEFILES"
