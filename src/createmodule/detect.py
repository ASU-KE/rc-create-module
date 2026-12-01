"""Inspect an install prefix and decide which path variables to prepend."""

from __future__ import annotations

from pathlib import Path

# (variable, subdirectory) in the order they are emitted.
CANDIDATES: list[tuple[str, str]] = [
    ("PATH", "bin"),
    ("LD_LIBRARY_PATH", "lib"),
    ("LD_LIBRARY_PATH", "lib64"),
    ("CPATH", "include"),
    ("MANPATH", "share/man"),
    ("MANPATH", "man"),
    ("INFOPATH", "share/info"),
    ("PKG_CONFIG_PATH", "lib/pkgconfig"),
    ("PKG_CONFIG_PATH", "lib64/pkgconfig"),
    ("PKG_CONFIG_PATH", "share/pkgconfig"),
]

# Used when the prefix doesn't exist yet (module written before the install).
FALLBACK: list[tuple[str, str]] = [
    ("PATH", "bin"),
    ("LD_LIBRARY_PATH", "lib"),
    ("CPATH", "include"),
]


def detect_paths(prefix: str | Path) -> tuple[list[tuple[str, str]], bool]:
    """Return ([(VAR, subdir), ...], prefix_exists)."""
    root = Path(prefix)
    if not root.is_dir():
        return list(FALLBACK), False
    found = [(var, sub) for var, sub in CANDIDATES if (root / sub).is_dir()]
    return found, True
