import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Keep the developer's own ~/.config/createmodule and $CREATEMODULE_CONFIG out of tests."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("CREATEMODULE_CONFIG", raising=False)
    monkeypatch.delenv("LMOD_CMD", raising=False)


@pytest.fixture
def fix_blame():
    spec = importlib.util.spec_from_file_location("fix_blame", ROOT / "scripts" / "fix_blame.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pytest_addoption(parser):
    parser.addoption("--update-golden", action="store_true", help="rewrite tests/golden/*.lua")
