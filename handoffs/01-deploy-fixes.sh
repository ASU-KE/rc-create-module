#!/usr/bin/env bash
# Handoff 01: deploy Phase 1 fixes to the createmodule checkout.
# Run as the `software` user on Sol (and Phoenix, if it has its own checkout).
#
#   bash 01-deploy-fixes.sh           # dry run: report only, change nothing
#   bash 01-deploy-fixes.sh --apply   # make the changes
#
# What --apply does, in order:
#   1. Set origin to the plain public URL (the repo is public).
#   2. Discard the uncommitted config.json edit, only if it is identical to main's.
#   3. Fast-forward the checkout to origin/main.
# It refuses to run if there are any other local changes. Safe to re-run.
set -euo pipefail

CHECKOUT="${CHECKOUT:-/packages/modulefiles/apps/template}"
CLEAN_URL="https://github.com/ASU-KE/rc-create-module.git"
export GIT_OPTIONAL_LOCKS=0   # keep `git status` from rewriting .git/index during a dry run
APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1

say()  { printf '%s\n' "$*"; }
mask() { sed -E 's#(https?://)[^@/]+@#\1***@#'; }   # never print credentials
die()  { say "ERROR: $*" >&2; exit 1; }

[[ -d "$CHECKOUT/.git" ]] || die "no git checkout at $CHECKOUT (nothing to do on this cluster?)"
cd "$CHECKOUT"

me="$(id -un)"
if (( APPLY )) && [[ "$me" != "software" ]]; then
  die "--apply must run as 'software' (you are '$me')"
fi

say "== Handoff 01 on $(hostname -s) as $me ($([[ $APPLY == 1 ]] && echo APPLY || echo DRY RUN))"
say "checkout:   $CHECKOUT"
say "HEAD:       $(git log --oneline -1)"
say "origin URL: $(git remote get-url origin | mask)"

# Dry run must not write under /packages, so inspect a throwaway clone in /tmp.
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git clone --quiet --depth 100 "$CLEAN_URL" "$tmp/repo" || die "clone of $CLEAN_URL failed"
new_head="$(git -C "$tmp/repo" rev-parse HEAD)"
old_head="$(git rev-parse HEAD)"
say "origin/main: $(git -C "$tmp/repo" log --oneline -1)"

# Anything modified other than config.json is unexpected: stop.
other="$(git status --porcelain | grep -v ' config.json$' || true)"
[[ -z "$other" ]] || die "unexpected local changes, resolve by hand:
$other"

cfg_action="none"
if ! git diff --quiet -- config.json; then
  if cmp -s config.json "$tmp/repo/config.json"; then
    cfg_action="discard (identical to origin/main)"
  else
    die "config.json differs from origin/main; compare with the repo copy before continuing"
  fi
fi
say "config.json: $cfg_action"

url_action="none"
[[ "$(git remote get-url origin)" == "$CLEAN_URL" ]] || url_action="set to $CLEAN_URL"
say "origin URL:  $url_action"

if [[ "$old_head" == "$new_head" ]]; then
  say "update:      already up to date"
else
  git -C "$tmp/repo" merge-base --is-ancestor "$old_head" HEAD 2>/dev/null \
    || die "HEAD $old_head is not an ancestor of origin/main (diverged or too old)"
  say "update:      fast-forward, incoming commits:"
  git -C "$tmp/repo" log --oneline "$old_head..HEAD" | sed 's/^/               /'
fi

[[ -f "$HOME/.git-credentials" ]] && say "WARNING: $HOME/.git-credentials exists; check it for stored tokens."

if (( ! APPLY )); then
  say "Dry run only. Re-run with --apply to make these changes."
  exit 0
fi

git fetch --quiet "$CLEAN_URL" "main:refs/remotes/origin/main"
[[ "$url_action" == "none" ]] || git remote set-url origin "$CLEAN_URL"
[[ "$cfg_action" == "none" ]] || git checkout -- config.json
[[ "$(git rev-parse origin/main)" == "$new_head" ]] || die "origin/main moved since the check; re-run"
git merge --ff-only --quiet origin/main
git branch --quiet --set-upstream-to=origin/main main 2>/dev/null || true

say "Done. HEAD is now $(git log --oneline -1)"
say "Rollback if needed: git -C $CHECKOUT reset --hard $old_head"
