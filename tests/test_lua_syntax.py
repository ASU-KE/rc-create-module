"""Every golden modulefile must be valid Lua (luac -p). Skipped where luac isn't installed."""

import shutil
import subprocess
from pathlib import Path

import pytest

LUAC = next((shutil.which(n) for n in ("luac", "luac5.4", "luac5.3") if shutil.which(n)), None)
GOLDEN = sorted((Path(__file__).parent / "golden").glob("*.lua"))


@pytest.mark.skipif(LUAC is None, reason="luac not installed")
@pytest.mark.parametrize("path", GOLDEN, ids=lambda p: p.name)
def test_golden_is_valid_lua(path, tmp_path):
    proc = subprocess.run([LUAC, "-p", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
