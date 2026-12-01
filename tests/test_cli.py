import json
import os
import pwd

import pytest

from createmodule import cli

ME = pwd.getpwuid(os.getuid()).pw_name


def run(capsys, *argv):
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def base(tmp_path, *extra):
    return [
        "-n",
        "foo",
        "-v",
        "1.0",
        "-d",
        "Foo.",
        "-a",
        ME,
        "--author",
        "Test Person",
        "-o",
        str(tmp_path / "out"),
        "--prefix",
        str(tmp_path / "app"),
        "--yes",
        *extra,
    ]


def test_writes_file(tmp_path, capsys):
    code, out, _ = run(capsys, *base(tmp_path, "--no-edit"))
    path = tmp_path / "out" / "foo" / "1.0.lua"
    assert code == 0 and path.is_file()
    assert f"-- BLAME: Test Person <{ME}@asu.edu>" in path.read_text()
    assert "Module file created" in out


def test_refuses_overwrite_then_force(tmp_path, capsys):
    run(capsys, *base(tmp_path))
    code, _, err = run(capsys, *base(tmp_path))
    assert code == 1 and "--force" in err
    code, _, _ = run(capsys, *base(tmp_path, "--force"))
    assert code == 0


def test_stdout_writes_nothing(tmp_path, capsys):
    code, out, _ = run(capsys, *base(tmp_path, "--stdout"))
    assert code == 0 and out.startswith("----")
    assert not (tmp_path / "out").exists()


def test_json_result_and_warning(tmp_path, capsys):
    code, out, _ = run(capsys, *base(tmp_path, "--json", "--stdout"))
    data = json.loads(out)
    assert code == 0 and data["ok"] and not data["written"]
    assert any("does not exist" in w for w in data["warnings"])
    assert 'prepend_path("PATH"' in data["content"]


def test_json_error(tmp_path, capsys):
    code, out, _ = run(capsys, *base(tmp_path, "--json", "-n", "../evil"))
    data = json.loads(out)
    assert code == 1 and not data["ok"] and "invalid name" in data["error"]


def test_missing_required_noninteractive(tmp_path, capsys):
    code, _, err = run(capsys, "-n", "foo", "-a", ME, "--yes", "-o", str(tmp_path))
    assert code == 1 and "required" in err


def test_privileged_user_needs_user_flag(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "login_name", lambda: "software")
    code, _, err = run(capsys, "-n", "foo", "-v", "1", "-d", "x", "--yes", "--stdout")
    assert code == 1 and "--user" in err


def test_detect_uses_existing_dirs(tmp_path, capsys):
    (tmp_path / "app" / "lib64").mkdir(parents=True)
    code, out, _ = run(capsys, *base(tmp_path, "--stdout"))
    assert 'pathJoin(app_path, "lib64")' in out
    assert '"bin"' not in out


def test_check_requires_lmod(tmp_path, capsys):
    code, _, err = run(capsys, *base(tmp_path, "--check"))
    assert code == 1 and "LMOD_CMD" in err


def test_bad_pair_flag(tmp_path, capsys):
    with pytest.raises(SystemExit):
        cli.main(base(tmp_path, "--setenv", "NOEQUALS"))
