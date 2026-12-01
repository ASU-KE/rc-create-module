"""Layered configuration.

Lowest to highest precedence:
  1. packaged site.json (site defaults shipped with the tool)
  2. ~/.config/createmodule/config.json (per user; respects XDG_CONFIG_HOME)
  3. the file named by $CREATEMODULE_CONFIG
  4. command-line flags (applied by the CLI)

Files may be flat ({"domain": ...}) or use the legacy {"Settings": {...}} wrapper,
where "module_template" is accepted as an alias for "template".
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields
from importlib import resources
from pathlib import Path

ALIASES = {"module_template": "template"}


class ConfigError(Exception):
    pass


@dataclass
class Config:
    output_dir: str = "/packages/modulefiles/apps"
    apps_root: str = "/packages/apps"
    build_root: str = "/packages/apps/build"
    domain: str = "asu.edu"
    editor: str = "vim"
    privileged_users: list[str] = field(default_factory=lambda: ["root", "software"])
    author_name: str | None = None
    template: str | None = None  # path to a custom Jinja2 template
    sources: list[str] = field(default_factory=list)  # files that were loaded, for --json

    def update(self, data: dict, source: str) -> None:
        known = {f.name for f in fields(self)} - {"sources"}
        for key, value in data.items():
            key = ALIASES.get(key, key)
            if key not in known:
                raise ConfigError(f"{source}: unknown setting '{key}'")
            setattr(self, key, value)
        self.sources.append(source)


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path}: invalid JSON: {e}") from e
    if isinstance(data, dict) and isinstance(data.get("Settings"), dict):
        data = data["Settings"]
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a JSON object")
    return data


def user_config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "createmodule" / "config.json"


def load_config() -> Config:
    cfg = Config()
    site = resources.files("createmodule") / "site.json"
    cfg.update(json.loads(site.read_text()), "site.json (packaged)")

    user = user_config_path()
    if user.is_file():
        cfg.update(_read(user), str(user))

    env = os.environ.get("CREATEMODULE_CONFIG")
    if env:
        path = Path(env).expanduser()
        if not path.is_file():
            raise ConfigError(f"CREATEMODULE_CONFIG={env}: file not found")
        cfg.update(_read(path), str(path))
    return cfg
