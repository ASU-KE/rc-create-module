"""Render a modulefile from a ModuleSpec with Jinja2."""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass, field
from datetime import date
from importlib import resources
from pathlib import Path

import jinja2

# Name and version become path components: <output_dir>/<name>/<version>.lua
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9_+][A-Za-z0-9._+-]*$")
ENV_VAR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ALIAS_NAME = re.compile(r"^[A-Za-z0-9_.+-]+$")
LONG_CLOSE = "]===]"  # closes the Lua long strings the template uses


class SpecError(ValueError):
    pass


@dataclass
class ModuleSpec:
    name: str
    version: str
    description: str
    author: str
    email: str
    url: str = ""
    app_path: str = ""
    build_path: str = ""
    date: str = field(default_factory=lambda: date.today().isoformat())
    loads: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    family: str = ""
    setenv: list[tuple[str, str]] = field(default_factory=list)
    prepends: list[tuple[str, str]] = field(default_factory=list)  # (VAR, subdir of app_path)
    aliases: list[tuple[str, str]] = field(default_factory=list)
    message: str = ""
    home_var: bool = False
    tool_version: str = ""

    @property
    def env_name(self) -> str:
        return env_name(self.name)

    def validate(self) -> None:
        for label, value in (("name", self.name), ("version", self.version)):
            if not SAFE_COMPONENT.match(value) or ".." in value:
                raise SpecError(
                    f"invalid {label} '{value}': use letters, digits, '.', '_', '+', '-' "
                    "(no '/', '..', spaces, or leading '.' or '-')"
                )
        if not self.description.strip():
            raise SpecError("description is required")
        one_line = [("url", self.url)] + [(f"alias '{a}'", c) for a, c in self.aliases]
        for label, text in [("description", self.description), ("message", self.message)]:
            if LONG_CLOSE in text:
                raise SpecError(f"{label} must not contain '{LONG_CLOSE}'")
        for label, text in one_line:
            if LONG_CLOSE in text or "\n" in text:
                raise SpecError(f"{label} must be one line and not contain '{LONG_CLOSE}'")
        for var, _ in [*self.setenv, *self.prepends]:
            if not ENV_VAR.match(var):
                raise SpecError(f"invalid environment variable name '{var}'")
        for alias, _ in self.aliases:
            if not ALIAS_NAME.match(alias):
                raise SpecError(f"invalid alias name '{alias}'")

    @property
    def banner(self) -> bool:
        # Decision 5: only print on load when there is something the user needs.
        return bool(self.message.strip() or self.aliases)


def env_name(name: str) -> str:
    """Module name to environment variable prefix: py-foo -> PY_FOO, 3dslicer -> _3DSLICER."""
    result = re.sub(r"[^A-Za-z0-9]", "_", name).upper()
    return "_" + result if result[:1].isdigit() else result


def wrap(text: str, indent: str = "  ", width: int = 78) -> str:
    """Wrap each paragraph of text to width, indented."""
    paragraphs = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    wrapper = textwrap.TextWrapper(
        width=width,
        initial_indent=indent,
        subsequent_indent=indent,
        break_long_words=False,
        break_on_hyphens=False,
    )
    return "\n\n".join(wrapper.fill(" ".join(p.split())) for p in paragraphs)


def lua_str(value: str) -> str:
    """Quote a value as a Lua double-quoted string literal."""
    escaped = (
        str(value)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\0", "\\0")
    )
    return f'"{escaped}"'


def first_sentence(text: str) -> str:
    flat = " ".join(text.split())
    match = re.match(r"(.+?[.!?])(\s|$)", flat)
    return match.group(1) if match else flat


def _environment(template_path: str | None) -> tuple[jinja2.Environment, str]:
    if template_path:
        path = Path(template_path).expanduser()
        loader: jinja2.BaseLoader = jinja2.FileSystemLoader(str(path.parent))
        name = path.name
    else:
        loader = jinja2.FunctionLoader(
            lambda n: (resources.files("createmodule") / "templates" / n).read_text()
        )
        name = "module.lua.j2"
    env = jinja2.Environment(
        loader=loader,
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    env.filters["lua"] = lua_str
    env.filters["wrap"] = wrap
    env.filters["first_sentence"] = first_sentence
    return env, name


def render(spec: ModuleSpec, template_path: str | None = None) -> str:
    spec.validate()
    env, name = _environment(template_path)
    try:
        return env.get_template(name).render(m=spec)
    except jinja2.UndefinedError as e:
        raise SpecError(f"template error: {e}") from e
