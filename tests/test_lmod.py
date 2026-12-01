"""--check against a fake $LMOD_CMD that mimics how Lmod reports results."""

import os
import stat

import pytest

from createmodule import lmod

FAKE = """#!/bin/sh
# usage: lmod bash show NAME/VER   |   lmod bash spider NAME
case "$2" in
  show)
    f="$MODULEPATH/$3.lua"
    if grep -q BROKEN "$f"; then
      echo "Lmod has detected the following error: ')' expected near <eof>" >&2; exit 1
    fi ;;
  spider)
    [ "$3" = "gcc/12" ] && echo "  gcc: gcc/12" >&2 ;;  # missing: silent, exit 0
esac
exit 0
"""


@pytest.fixture
def fake_lmod(tmp_path, monkeypatch):
    path = tmp_path / "lmod"
    path.write_text(FAKE)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("LMOD_CMD", str(path))
    return path


def test_available(fake_lmod):
    assert lmod.available()


def test_check_ok_and_broken(fake_lmod):
    assert lmod.check_modulefile("setenv('X', '1')\n", "x", "1") == []
    errors = lmod.check_modulefile("-- BROKEN\n", "x", "1")
    assert errors and "error" in errors[0]


def test_module_exists(fake_lmod):
    assert lmod.module_exists("gcc/12")
    assert not lmod.module_exists("nosuchmod/9")


def test_cli_check_blocks_write(fake_lmod, tmp_path, capsys):
    from createmodule import cli

    tmpl = tmp_path / "t.j2"
    tmpl.write_text("-- BROKEN {{ m.name }}\n")
    out = tmp_path / "out"
    argv = [
        "-n",
        "x",
        "-v",
        "1",
        "-d",
        "x",
        "-a",
        os.environ.get("USER", "root"),
        "--author",
        "T",
        "--template",
        str(tmpl),
        "-o",
        str(out),
        "--check",
        "--yes",
    ]
    assert cli.main(argv) == 1
    assert "Lmod rejected" in capsys.readouterr().err
    assert not out.exists()
