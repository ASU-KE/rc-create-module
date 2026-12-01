"""createmodule command-line interface."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as pkg_version
from pathlib import Path

from . import lmod
from .config import Config, ConfigError, load_config, user_config_path
from .detect import FALLBACK, detect_paths
from .identity import IdentityError, full_name, login_name
from .render import ModuleSpec, SpecError, render


class CliError(Exception):
    pass


def tool_version() -> str:
    try:
        return pkg_version("createmodule")
    except PackageNotFoundError:
        return "unknown"


def _pair(flag: str):
    def parse(text: str) -> tuple[str, str]:
        key, sep, value = text.partition("=")
        if not sep or not key:
            raise argparse.ArgumentTypeError(f"{flag} expects KEY=VALUE, got '{text}'")
        return key.strip(), value

    return parse


def build_parser(cfg: Config) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="createmodule",
        description=f"Create an Lmod Lua modulefile for manually installed software "
        f"(createmodule {tool_version()}).",
        epilog=f"Config: packaged site.json, then {user_config_path()}, then $CREATEMODULE_CONFIG.",
    )
    info = p.add_argument_group("module")
    info.add_argument("-n", "--name", help="module name")
    info.add_argument("-v", "--version", help="module version")
    info.add_argument("-d", "--desc", help="description (one or more sentences)")
    info.add_argument("-u", "--url", default=None, help="homepage URL")
    info.add_argument("--prefix", help=f"install prefix (default: {cfg.apps_root}/NAME/VERSION)")

    who = p.add_argument_group("author")
    who.add_argument(
        "-a",
        "--user",
        "--asurite",
        dest="user",
        help="your username (required when running as a privileged user)",
    )
    who.add_argument("--author", help="full name for the BLAME line (default: from GECOS)")
    who.add_argument("--domain", default=cfg.domain, help=f"email domain (default: {cfg.domain})")

    env = p.add_argument_group("environment")
    env.add_argument(
        "--load",
        action="append",
        default=[],
        metavar="MODULE",
        help="dependency to load with depends_on(); repeatable",
    )
    env.add_argument(
        "--conflict",
        action="append",
        default=[],
        metavar="MODULE",
        help="add a conflict(); repeatable",
    )
    env.add_argument("--family", default="", help="Lmod family (e.g. compiler, mpi)")
    env.add_argument("--home", action="store_true", help="set <NAME>_HOME and <NAME>_VERSION")
    env.add_argument(
        "--setenv",
        action="append",
        default=[],
        type=_pair("--setenv"),
        metavar="VAR=VALUE",
        help="setenv(); repeatable",
    )
    env.add_argument(
        "--prepend",
        action="append",
        default=[],
        type=_pair("--prepend"),
        metavar="VAR=SUBDIR",
        help="prepend_path(VAR, prefix/SUBDIR); repeatable",
    )
    env.add_argument(
        "--no-detect",
        dest="detect",
        action="store_false",
        help="don't inspect the prefix; emit PATH/LD_LIBRARY_PATH/CPATH",
    )
    env.add_argument(
        "--alias",
        action="append",
        default=[],
        type=_pair("--alias"),
        metavar="NAME=COMMAND",
        help="set_alias(); shown on load; repeatable",
    )
    env.add_argument(
        "--message",
        default="",
        help="usage note shown on load (only modules with a message or aliases print anything)",
    )

    out = p.add_argument_group("output")
    out.add_argument(
        "-o",
        "--output-dir",
        default=cfg.output_dir,
        help=f"modulefile tree (default: {cfg.output_dir})",
    )
    out.add_argument("--template", default=cfg.template, help="custom Jinja2 template file")
    out.add_argument(
        "--stdout",
        "--dry-run",
        dest="stdout",
        action="store_true",
        help="print the modulefile instead of writing it",
    )
    out.add_argument("--json", action="store_true", help="print a JSON result (implies --yes)")
    out.add_argument(
        "--check",
        action="store_true",
        help="validate with Lmod and check --load modules exist; nothing is written on failure",
    )
    out.add_argument("-f", "--force", action="store_true", help="overwrite an existing file")
    out.add_argument(
        "-y", "--yes", action="store_true", help="never prompt; fail if required values are missing"
    )
    out.add_argument("-e", "--edit", action="store_true", help=f"open the new file in {cfg.editor}")
    out.add_argument("--no-edit", action="store_true", help="don't offer to open an editor")
    return p


def _ask(value: str | None, prompt: str, interactive: bool, required: bool) -> str:
    if value is None and interactive:
        value = input(f"{prompt}: ")
    value = (value or "").strip()
    if required and not value:
        flag = prompt.split()[-1].lower()
        raise CliError(f"{flag} is required (pass it as a flag, or run interactively)")
    return value


def _author(args, cfg: Config, interactive: bool) -> tuple[str, str]:
    user = args.user or login_name()
    if user in cfg.privileged_users and not args.user:
        if not interactive:
            raise CliError(f"running as '{user}': pass --user with your personal username")
        user = input(f"Running as '{user}'. Your personal username: ").strip()
        if not user:
            raise CliError("username cannot be empty")
    name = args.author or cfg.author_name
    if not name:
        try:
            name = full_name(user)
        except IdentityError as e:
            raise CliError(str(e)) from e
    return user, name


def _dedupe(items: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return list(dict.fromkeys(items))


def run(argv: list[str] | None, cfg: Config) -> dict:
    args = build_parser(cfg).parse_args(argv)
    interactive = sys.stdin.isatty() and not (args.yes or args.json)
    warnings: list[str] = []

    name = _ask(args.name, "Module name", interactive, True)
    version = _ask(args.version, "Module version", interactive, True)
    desc = _ask(args.desc, "Module description", interactive, True)
    url = _ask(args.url, "Module URL (optional)", interactive, False)
    user, author = _author(args, cfg, interactive)

    prefix = args.prefix or f"{cfg.apps_root}/{name}/{version}"
    if args.detect:
        prepends, exists = detect_paths(prefix)
        if not exists:
            warnings.append(f"prefix {prefix} does not exist; using default bin/lib/include paths")
        elif not prepends:
            warnings.append(f"no bin/lib/include/man dirs found under {prefix}")
    else:
        prepends = list(FALLBACK)

    spec = ModuleSpec(
        name=name,
        version=version,
        description=desc,
        url=url,
        author=author,
        email=f"{user}@{args.domain}",
        app_path=prefix,
        build_path=f"{cfg.build_root}/{name}/{version}",
        loads=args.load,
        conflicts=args.conflict,
        family=args.family,
        setenv=args.setenv,
        prepends=_dedupe(prepends + args.prepend),
        aliases=args.alias,
        message=args.message,
        home_var=args.home,
        tool_version=tool_version(),
    )
    try:
        content = render(spec, args.template)
    except SpecError as e:
        raise CliError(str(e)) from e

    if args.check:
        if not lmod.available():
            raise CliError("--check needs Lmod ($LMOD_CMD is not set); run it on the cluster")
        errors = lmod.check_modulefile(content, name, version)
        if errors:
            raise CliError("Lmod rejected the modulefile:\n  " + "\n  ".join(errors))
        warnings += [
            f"--load {m}: not found by module spider"
            for m in args.load
            if not lmod.module_exists(m)
        ]

    path = Path(args.output_dir) / name / f"{version}.lua"
    written = False
    if not args.stdout:
        if path.exists() and not args.force:
            raise CliError(f"{path} already exists; use --force to overwrite it")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        except OSError as e:
            raise CliError(f"cannot write {path}: {e}") from e
        written = True

    return {
        "ok": True,
        "path": str(path),
        "written": written,
        "content": content,
        "warnings": warnings,
        "checked": args.check,
        "config": cfg.sources,
        "_args": args,
        "_interactive": interactive,
    }


def main(argv: list[str] | None = None) -> int:
    as_json = "--json" in (argv if argv is not None else sys.argv[1:])
    try:
        cfg = load_config()
        result = run(argv, cfg)
    except (CliError, ConfigError) as e:
        if as_json:
            print(json.dumps({"ok": False, "error": str(e)}, indent=2))
        else:
            print(f"createmodule: error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130

    args = result.pop("_args")
    interactive = result.pop("_interactive")
    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    for w in result["warnings"]:
        print(f"createmodule: warning: {w}", file=sys.stderr)
    if not result["written"]:
        sys.stdout.write(result["content"])
        return 0

    print(f"Module file created: {result['path']}")
    open_editor = args.edit
    if not open_editor and interactive and not args.no_edit:
        answer = input(f"Open it in {cfg.editor} now? (y/N) ").strip().lower()
        open_editor = answer == "y"
    if open_editor:
        subprocess.run([cfg.editor, result["path"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
