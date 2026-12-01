import json

import pytest

from createmodule.config import ConfigError, load_config
from createmodule.detect import FALLBACK, detect_paths
from createmodule.identity import parse_gecos


@pytest.mark.parametrize(
    "gecos, expected",
    [
        (
            "[ Alan Chapman - University Staff - RTO Research Computing - Systems Analyst ]",
            "Alan Chapman",
        ),
        ("Alan Chapman,Room 1,555-1234,", "Alan Chapman"),
        ("Nil Mu", "Nil Mu"),
        ("", "fallback"),
        ("[  ]", "fallback"),
        ("  Josh   Burks  ", "Josh Burks"),
    ],
)
def test_parse_gecos(gecos, expected):
    assert parse_gecos(gecos, "fallback") == expected


def test_detect_existing_dirs(tmp_path):
    for d in ["bin", "lib64", "share/man", "lib64/pkgconfig"]:
        (tmp_path / d).mkdir(parents=True)
    found, exists = detect_paths(tmp_path)
    assert exists
    assert found == [
        ("PATH", "bin"),
        ("LD_LIBRARY_PATH", "lib64"),
        ("MANPATH", "share/man"),
        ("PKG_CONFIG_PATH", "lib64/pkgconfig"),
    ]


def test_detect_missing_prefix(tmp_path):
    assert detect_paths(tmp_path / "nope") == (FALLBACK, False)


def test_config_layers(tmp_path, monkeypatch):
    user = tmp_path / "xdg" / "createmodule" / "config.json"
    user.parent.mkdir(parents=True)
    user.write_text(json.dumps({"domain": "example.edu", "editor": "nano"}))
    env = tmp_path / "env.json"
    env.write_text(json.dumps({"Settings": {"editor": "emacs", "module_template": "/x.j2"}}))
    monkeypatch.setenv("CREATEMODULE_CONFIG", str(env))
    cfg = load_config()
    assert (cfg.domain, cfg.editor, cfg.template) == ("example.edu", "emacs", "/x.j2")
    assert cfg.output_dir == "/packages/modulefiles/apps"  # packaged default survives
    assert len(cfg.sources) == 3


def test_config_unknown_key(tmp_path, monkeypatch):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"domian": "typo.edu"}))
    monkeypatch.setenv("CREATEMODULE_CONFIG", str(bad))
    with pytest.raises(ConfigError, match="domian"):
        load_config()
