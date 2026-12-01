#!/usr/bin/env python3
# Runs on Sol/Phoenix system Python 3.6: keep this file 3.6-compatible, stdlib only.
"""Repair BLAME lines with a doubled email domain in Lmod modulefiles.

Before Phase 1, create_module.py wrote lines like
    -- BLAME: Alan <acchapm1@asu.edu@asu.edu>
This rewrites them to
    -- BLAME: Alan <acchapm1@asu.edu>
and touches nothing else: only '-- BLAME:' lines in the first HEADER_LINES lines
are considered, and the author name is left as it is.

Default is a dry run that prints a unified diff. --apply first writes a tar.gz
backup of every file it will change, then rewrites each file in place keeping
its mode and timestamps. Symlinks are skipped (their targets are handled as
regular files). Files not owned by the current user are skipped, because
rewriting them would change their owner. Re-running finds nothing to do.
"""

import argparse
import difflib
import os
import re
import sys
import tarfile
import tempfile
import time

HEADER_LINES = 10


def doubled_domain_re(domain):
    d = re.escape(domain)
    return re.compile(r'@{d}(?:@{d})+'.format(d=d))


def fix_text(text, pattern, domain):
    """Return the fixed text, or None if nothing changed."""
    lines = text.splitlines(True)
    changed = False
    for i, line in enumerate(lines[:HEADER_LINES]):
        if line.startswith('-- BLAME:'):
            new = pattern.sub('@' + domain, line)
            if new != line:
                lines[i] = new
                changed = True
    return ''.join(lines) if changed else None


def find_candidates(root, exclude):
    """Return (regular .lua files, skipped symlinks) under root, sorted."""
    files, links = [], []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        rel = os.path.relpath(dirpath, root)
        if rel.split(os.sep)[0] in exclude:
            dirnames[:] = []
            continue
        dirnames.sort()
        for fn in sorted(filenames):
            if fn.endswith('.lua'):
                path = os.path.join(dirpath, fn)
                (links if os.path.islink(path) else files).append(path)
    return files, links


def write_in_place(path, text):
    """Atomically replace path with text, preserving mode and atime/mtime."""
    st = os.stat(path)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.fix_blame.')
    try:
        with os.fdopen(fd, 'w') as f:
            f.write(text)
        os.chmod(tmp, st.st_mode & 0o7777)
        os.utime(tmp, (st.st_atime, st.st_mtime))
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('root', nargs='?', default='/packages/modulefiles/apps',
                        help='Modulefile tree to scan (default: %(default)s)')
    parser.add_argument('--domain', default='asu.edu', help='Email domain (default: %(default)s)')
    parser.add_argument('--exclude', action='append', default=['template'],
                        help='Top-level dir under root to skip; repeatable (default: template)')
    parser.add_argument('--apply', action='store_true', help='Rewrite files (default: dry run)')
    parser.add_argument('--backup', default=None,
                        help='Backup tarball path for --apply '
                             '(default: ~/fix_blame-backup-<timestamp>.tar.gz)')
    parser.add_argument('--quiet', action='store_true', help='Summary only, no diffs')
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print('Error: {} is not a directory'.format(root), file=sys.stderr)
        return 1

    pattern = doubled_domain_re(args.domain)
    uid = os.geteuid()
    changes = []       # (path, new_text)
    not_owned = []
    files, links = find_candidates(root, set(args.exclude))

    for path in files:
        try:
            with open(path, 'r') as f:
                text = f.read()
        except (IOError, UnicodeDecodeError) as e:
            print('WARNING: cannot read {}: {}'.format(path, e), file=sys.stderr)
            continue
        new = fix_text(text, pattern, args.domain)
        if new is None:
            continue
        if not args.quiet:
            rel = os.path.relpath(path, root)
            sys.stdout.writelines(difflib.unified_diff(
                text.splitlines(True), new.splitlines(True),
                fromfile='a/' + rel, tofile='b/' + rel, n=0))
        changes.append((path, new))
        if os.stat(path).st_uid != uid:
            not_owned.append(path)

    mode = 'APPLY' if args.apply else 'DRY RUN'
    print('\n== fix_blame {} on {}'.format(mode, root))
    print('scanned {} regular .lua files, skipped {} symlinks, excluded {}'.format(
        len(files), len(links), ', '.join(sorted(set(args.exclude)))))
    print('to fix: {}'.format(len(changes)))
    if not_owned:
        print('not owned by you, so --apply would skip them: {}'.format(len(not_owned)))
        if args.apply:
            for p in not_owned:
                print('  skipping: {}'.format(p))

    if not args.apply:
        if changes:
            print('Dry run only. Re-run with --apply to rewrite these files.')
        return 0
    skip = set(not_owned)
    changes = [(p, t) for p, t in changes if p not in skip]
    if not changes:
        print('Nothing to do.')
        return 0

    backup = args.backup or os.path.expanduser(
        '~/fix_blame-backup-{}.tar.gz'.format(time.strftime('%Y%m%d-%H%M%S')))
    with tarfile.open(backup, 'w:gz') as tar:
        for path, _ in changes:
            tar.add(path, arcname=os.path.relpath(path, root))
    print('backup: {} ({} files)'.format(backup, len(changes)))
    print('restore with: tar -xzpf {} -C {}'.format(backup, root))

    failed = 0
    for path, new in changes:
        try:
            write_in_place(path, new)
        except OSError as e:
            failed += 1
            print('ERROR: {}: {}'.format(path, e), file=sys.stderr)
    print('rewrote {} files, {} failed'.format(len(changes) - failed, failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
