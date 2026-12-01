from pathlib import Path

import pytest

from createmodule.render import ModuleSpec, SpecError, env_name, lua_str, render, wrap

GOLDEN = Path(__file__).parent / "golden"


def spec(**kw):
    base = dict(
        name="py-foo",
        version="1.2",
        description="Foo does things. More detail here.",
        author="Alan Chapman",
        email="acchapm1@asu.edu",
        url="https://example.org",
        app_path="/packages/apps/py-foo/1.2",
        build_path="/packages/apps/build/py-foo/1.2",
        date="2026-12-01",
        tool_version="2.0.0",
        prepends=[("PATH", "bin"), ("LD_LIBRARY_PATH", "lib"), ("CPATH", "include")],
    )
    base.update(kw)
    return ModuleSpec(**base)


@pytest.mark.parametrize(
    "case, kw",
    [
        ("plain", {}),
        (
            "full",
            dict(
                loads=["gcc/12.1.0"],
                conflicts=["py-bar"],
                family="tooling",
                home_var=True,
                setenv=[("FOO_OPTS", '-x "y"')],
                aliases=[("foo", "foo-cli --fast")],
                message="Use the foo alias for the fast path.",
            ),
        ),
        ("no-url", dict(url="")),
    ],
)
def test_golden(case, kw, request):
    out = render(spec(**kw))
    golden = GOLDEN / f"{case}.lua"
    if request.config.getoption("--update-golden"):
        golden.write_text(out)
    assert out == golden.read_text()


def test_plain_module_has_no_banner():
    out = render(spec())
    assert "LmodMessage" not in out
    assert "-- BLAME: Alan Chapman <acchapm1@asu.edu>" in out


def test_banner_only_with_message_or_alias():
    assert "LmodMessage" in render(spec(message="note"))
    assert "LmodMessage" in render(spec(aliases=[("x", "y")]))


@pytest.mark.parametrize("bad", ["../x", "a/b", "a b", ".hidden", "-x", "1..2", ""])
def test_rejects_unsafe_names(bad):
    with pytest.raises(SpecError):
        render(spec(name=bad))
    with pytest.raises(SpecError):
        render(spec(version=bad))


@pytest.mark.parametrize(
    "kw",
    [
        dict(description="evil ]===] break"),
        dict(message="x ]===]"),
        dict(url="https://x/\nos.execute('rm')"),
        dict(aliases=[("ok", "a ]===] b")]),
        dict(aliases=[("bad name", "x")]),
        dict(setenv=[("1BAD", "x")]),
        dict(prepends=[("BAD-VAR", "bin")]),
        dict(description="   "),
    ],
)
def test_rejects_unsafe_values(kw):
    with pytest.raises(SpecError):
        render(spec(**kw))


def test_lua_str_escapes():
    assert lua_str('a"b\\c\nd') == '"a\\"b\\\\c\\nd"'


def test_env_name():
    assert env_name("py-foo") == "PY_FOO"
    assert env_name("3dslicer") == "_3DSLICER"
    assert env_name("R") == "R"


def test_wrap_keeps_paragraphs():
    assert wrap("one\n\ntwo") == "  one\n\n  two"


def test_custom_template(tmp_path):
    t = tmp_path / "mine.lua.j2"
    t.write_text("-- {{ m.name }} by {{ m.author }}\n")
    assert render(spec(), str(t)) == "-- py-foo by Alan Chapman\n"


def test_custom_template_undefined_is_error(tmp_path):
    t = tmp_path / "bad.lua.j2"
    t.write_text("{{ m.nope }}\n")
    with pytest.raises(SpecError):
        render(spec(), str(t))
