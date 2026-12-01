import os
import tarfile


def make(tree, rel, text):
    p = tree / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


BAD = "----\n-- BLAME: Alan <acchapm1@asu.edu@asu.edu>\nlocal x = 1\n"
GOOD = "----\n-- BLAME: Alan <acchapm1@asu.edu>\nlocal x = 1\n"


def test_fix_text_only_touches_blame(fix_blame):
    pat = fix_blame.doubled_domain_re("asu.edu")
    assert fix_blame.fix_text(BAD, pat, "asu.edu") == GOOD
    assert fix_blame.fix_text(GOOD, pat, "asu.edu") is None
    body = "-- BLAME: x <a@asu.edu>\nemail = 'b@asu.edu@asu.edu'\n"
    assert fix_blame.fix_text(body, pat, "asu.edu") is None


def test_apply_backup_symlink_idempotent(fix_blame, tmp_path, monkeypatch, capsys):
    root = tmp_path / "apps"
    bad = make(root, "a/1.lua", BAD)
    make(root, "b/1.lua", GOOD)
    make(root, "template/x.lua", BAD)  # excluded
    os.symlink("1.lua", root / "a" / "latest.lua")
    os.utime(bad, (1_000_000, 1_000_000))
    backup = tmp_path / "bk.tar.gz"

    monkeypatch.setattr("sys.argv", ["fix_blame", str(root), "--apply", "--backup", str(backup)])
    assert fix_blame.main() == 0
    assert bad.read_text() == GOOD
    assert os.stat(bad).st_mtime == 1_000_000
    assert (root / "a" / "latest.lua").is_symlink()
    assert (root / "template" / "x.lua").read_text() == BAD
    with tarfile.open(backup) as tar:
        assert tar.getnames() == ["a/1.lua"]

    monkeypatch.setattr("sys.argv", ["fix_blame", str(root), "--apply"])
    assert fix_blame.main() == 0
    assert "Nothing to do" in capsys.readouterr().out


def test_dry_run_changes_nothing(fix_blame, tmp_path, monkeypatch, capsys):
    root = tmp_path / "apps"
    bad = make(root, "a/1.lua", BAD)
    monkeypatch.setattr("sys.argv", ["fix_blame", str(root)])
    assert fix_blame.main() == 0
    assert bad.read_text() == BAD
    assert "+-- BLAME: Alan <acchapm1@asu.edu>" in capsys.readouterr().out
