"""Optional checks against the cluster's Lmod (only where $LMOD_CMD is set)."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

ERROR_MARKER = "Lmod has detected the following error"


def available() -> bool:
    cmd = os.environ.get("LMOD_CMD")
    return bool(cmd) and os.access(cmd, os.X_OK)


def _run(args: list[str], modulepath: str | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    if modulepath is not None:
        env["MODULEPATH"] = modulepath
    return subprocess.run(
        [os.environ["LMOD_CMD"], "bash", *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )


def check_modulefile(content: str, name: str, version: str) -> list[str]:
    """Have Lmod evaluate the rendered file. Returns a list of error lines (empty = OK)."""
    with tempfile.TemporaryDirectory(prefix="createmodule-check-") as tmp:
        path = Path(tmp) / name / f"{version}.lua"
        path.parent.mkdir(parents=True)
        path.write_text(content)
        proc = _run(["show", f"{name}/{version}"], modulepath=tmp)  # --raw only cats the file
    if proc.returncode != 0 or ERROR_MARKER in proc.stderr:
        lines = [ln.strip() for ln in proc.stderr.splitlines() if ln.strip()]
        return lines or [f"lmod exited with status {proc.returncode}"]
    return []


def module_exists(module: str) -> bool:
    """True if `module spider` can find module (name or name/version).

    Lmod exits 0 with empty output when nothing matches, so "found" means it printed something.
    """
    proc = _run(["spider", module])
    return proc.returncode == 0 and bool(proc.stderr.strip()) and ERROR_MARKER not in proc.stderr
