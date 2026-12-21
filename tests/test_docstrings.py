"""Tests for the docstring checker 'dev/docstrings.py'."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "dev" / "docstrings.py"
spec = importlib.util.spec_from_file_location("docstrings", SCRIPT)
assert spec is not None
assert spec.loader is not None
docstrings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docstrings)

SOURCE = '''
import os.path
import pathlib
from tmorganizer import conf
from tmorganizer.core import units as u

LIMIT = 3


class Error(ValueError):
    pass


class Base:
    size: int = 0

    def __init__(self, a):
        """{init}"""
        self.kept = a

    def run(self): ...


class Child(Base):
    """{cls}"""

    def go(self, a, *args, **kwargs):
        """{meth}"""


def helper(): ...
'''


def problems(tmp_path: Path, source: str, name: str = "mod.py") -> list[str]:
    """Return the problem texts found in ``source``."""
    path = tmp_path / name
    path.write_text(source, encoding="utf-8")
    prefix = f"{path}:"
    return [
        text.removeprefix(prefix).split(": ", 1)[1]
        for text in docstrings.check_file(path)
    ]


def in_method(tmp_path: Path, text: str) -> list[str]:
    """Return the problems of a method documented with ``text``."""
    source = SOURCE.format(init="S.", cls="S.", meth=text)
    return problems(tmp_path, source)


def in_function(tmp_path: Path, text: str, body: str) -> list[str]:
    """Return the problems of a function with docstring and ``body``."""
    head, _, rest = body.partition("\n")
    source = f'{head}\n    """{text}"""\n{rest}\n'
    return problems(tmp_path, source)


# ============================================================================ #
# Markup


@pytest.mark.parametrize(
    "text",
    [
        "Use ``a``, ``*args``, ``**kwargs`` and ``a.name``.",
        "Run ``uv run x`` with ``--fix`` in ``bin/``.",
        "Return `True`, `None` or a `dict`.",
        "Mention 'None' and 'go' as text.",
        ":class:`Child`, :class:`Base` and :class:`~u.Node`.",
        ":class:`tmorganizer.core.units.Node`.",
        ":class:`pathlib.Path` and :class:`collections.OrderedDict`.",
        ":exc:`KeyError` and :exc:`Error`.",
        ":func:`helper`, :func:`os.path.join` and :func:`len`.",
        ":meth:`go`, :meth:`run`, :meth:`Child.run`, :meth:`u.Node.get_dt`.",
        ":attr:`kept`, :attr:`size`, :data:`LIMIT`, :data:`conf.JOKER`.",
        ":mod:`conf`, :mod:`os.path` and :mod:`tmorganizer.core`.",
    ],
)
def test_valid_markup(tmp_path: Path, text: str) -> None:
    assert in_method(tmp_path, text) == []


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("Use ``b``.", "``b`` is no parameter"),
        ("Use ``kept``.", "``kept`` is no parameter"),
        ("Use ``helper()``.", "``helper()`` is no parameter"),
        ("Return None.", "None without backticks"),
        ("Return `a`.", "`a` is no builtin"),
        ("Raise `KeyError`.", "needs the role :exc:"),
        (":class:`Gone`.", ":class:`Gone` does not exist"),
        (":class:`u.Gone`.", "does not exist"),
        (":meth:`gone`.", "does not exist"),
        (":func:`os.path.gone`.", "does not exist"),
        (":mod:`tmorganizer.gone`.", "does not exist"),
        (":class:`helper`.", "has another kind"),
        (":func:`Base`.", "has another kind"),
        (":exc:`Base`.", "has another kind"),
        (":mod:`LIMIT`.", "has another kind"),
        (":klass:`Base`.", "unknown role :klass:"),
        ("S.\n\n    :return: A.\n    ", "':return:' without ':param:'"),
        ("S.\n\n    :raises KeyError: A.\n    ", "without ':param:'"),
    ],
)
def test_invalid_markup(tmp_path: Path, text: str, problem: str) -> None:
    assert [problem in found for found in in_method(tmp_path, text)] == [True]


FIELDS = ":param a: A.", ":param args: B.", ":param kwargs: C."


@pytest.mark.parametrize(
    "fields",
    [
        FIELDS,
        (":param a: A.", ":param *args: B.", ":param **kwargs: C."),
        (
            *FIELDS,
            ":return: It.",
            ":raises KeyError: If.",
            ":raises Error: If.",
        ),
    ],
)
def test_complete_fields(tmp_path: Path, fields: tuple[str, ...]) -> None:
    assert in_method(tmp_path, "\n".join(["S.", "", *fields, ""])) == []


@pytest.mark.parametrize(
    ("fields", "problem"),
    [
        (FIELDS[:1], "missing ':param:' for args, kwargs"),
        ((*FIELDS, ":param b: B."), "':param:' for unknown b"),
        ((*FIELDS, ":param self: B."), "':param:' for unknown self"),
        ((*FIELDS, FIELDS[0]), "repeated or not in signature order"),
        (FIELDS[::-1], "repeated or not in signature order"),
        ((*FIELDS, ":type a: int"), "field ':type:'; types belong"),
        ((*FIELDS, ":rtype: int"), "field ':rtype:'; types belong"),
        ((*FIELDS, ":raises Gone: If."), "':raises Gone:' is no exception"),
        ((*FIELDS, ":raises Base: If."), "':raises Base:' is no exception"),
    ],
)
def test_wrong_fields(
    tmp_path: Path, fields: tuple[str, ...], problem: str
) -> None:
    found = in_method(tmp_path, "\n".join(["S.", "", *fields, ""]))
    assert [problem in text for text in found] == [True]


def test_class_fields_use_init(tmp_path: Path) -> None:
    source = 'class A:\n    """S.\n\n    :param a: A.\n    """\n'
    source += "    def __init__(self, a, b): ...\n"
    assert problems(tmp_path, source) == ["missing ':param:' for b"]


def test_fields_count_for_exceptions_and_results(tmp_path: Path) -> None:
    fields = ":param a: A.", ":return: B.", ":raises KeyError: C."
    text = "\n".join(["S.", "", *fields, ""])
    body = "def f(a) -> int:\n    raise KeyError"
    assert in_function(tmp_path, text, body) == []
    body = body.replace("int", "None")
    assert in_function(tmp_path, text, body) == [
        "documents a return value, but returns nothing"
    ]


@pytest.mark.parametrize(("name", "count"), [("a", 0), ("b", 1)])
def test_class_uses_parameters_of_init(
    tmp_path: Path, name: str, count: int
) -> None:
    source = (
        f'class A:\n    """``{name}``."""\n    def __init__(self, a): ...\n'
    )
    assert len(problems(tmp_path, source)) == count


def test_dataclass_fields_are_parameters(tmp_path: Path) -> None:
    source = 'class A(NamedTuple):\n    """``a`` and ``b``."""\n    a: int\n'
    assert problems(tmp_path, source) == [
        "``b`` is no parameter; use a role for other names"
    ]


def test_relative_import_is_followed() -> None:
    path = docstrings.ROOT / "src" / "tmorganizer" / "core" / "x.py"
    module = docstrings.own_module("tmorganizer.core.units")
    module.tree = docstrings.ast.parse("from .. import conf\n")
    module.__dict__.pop("names", None)
    found = docstrings.look_up("conf.JOKER", module, [])
    docstrings.own_module.cache_clear()
    assert docstrings.module_name(path) == "tmorganizer.core.x"
    assert found.module.name == "tmorganizer.conf"


# ============================================================================ #
# Exceptions and results


@pytest.mark.parametrize(
    "body",
    [
        "def f():\n    raise KeyError",
        "def f():\n    raise KeyError('x') from None",
        "def f():\n    try:\n        pass\n    except KeyError:\n"
        "        raise KeyError",
        "def f():\n    try:\n        raise KeyError\n"
        "    except ValueError:\n        pass",
    ],
)
def test_raised_exception_must_be_named(tmp_path: Path, body: str) -> None:
    assert in_function(tmp_path, "Do it.", body) == [
        "raises KeyError, but :exc:`KeyError` is missing"
    ]
    assert in_function(tmp_path, "Raise :exc:`KeyError`.", body) == []


@pytest.mark.parametrize(
    "body",
    [
        "def f():\n    raise NotImplementedError",
        "def f(err):\n    raise err",
        "def f():\n    try:\n        raise KeyError\n"
        "    except (OSError, LookupError):\n        pass",
        "def f():\n    try:\n        raise KeyError\n    except:\n        pass",
        "def f():\n    def g():\n        raise KeyError",
    ],
)
def test_exceptions_that_need_no_name(tmp_path: Path, body: str) -> None:
    assert in_function(tmp_path, "Do it.", body) == []


def test_own_exception_caught_by_its_base(tmp_path: Path) -> None:
    source = (
        "class E(ValueError): ...\n\n\ndef f():\n"
        '    """S."""\n    try:\n        raise E\n    except ValueError:\n'
        "        raise E\n"
    )
    assert problems(tmp_path, source) == ["raises E, but :exc:`E` is missing"]
    source = source.replace("        raise E\n", "        pass\n", 2)
    assert problems(tmp_path, source) == []


def test_tests_need_no_exceptions(monkeypatch: pytest.MonkeyPatch) -> None:
    module = docstrings.own_module("tests.factory")
    tree = docstrings.ast.parse('def f():\n    """S."""\n    raise KeyError\n')
    monkeypatch.setattr(module, "tree", tree)
    assert list(docstrings.check_module(module)) == []


@pytest.mark.parametrize(
    ("text", "body", "count"),
    [
        ("Return it.", "def f() -> None:\n    pass", 1),
        ("Do it. Returns it.", "def f() -> None:\n    pass", 1),
        ("Do it; return it.", "def f() -> None:\n    pass", 1),
        ("Return it.", "def f() -> int:\n    return 1", 0),
        ("Return it.", "def f():\n    return 1", 0),
        ("Handle the return key.", "def f() -> None:\n    pass", 0),
        ("Yield it.", "def f():\n    return 1", 1),
        ("Yield it.", "def f():\n    yield 1", 0),
        ("Yield it.", "def f():\n    def g():\n        yield 1", 1),
    ],
)
def test_results(tmp_path: Path, text: str, body: str, count: int) -> None:
    assert len(in_function(tmp_path, text, body)) == count


# ============================================================================ #
# Comments and files


@pytest.mark.parametrize("head", ["class A:", "def f():", "async def f():"])
@pytest.mark.parametrize("comment", ["# C.", "# C.\n", "# C.\n\n    # D."])
def test_comment_before_docstring(
    tmp_path: Path, head: str, comment: str
) -> None:
    source = f'{head}\n    {comment}\n    """S."""\n'
    assert problems(tmp_path, source) == ["comment before the docstring"]


@pytest.mark.parametrize(
    "source",
    [
        '#!/usr/bin/env python\n"""S."""\n',
        'def f():  # noqa: X\n    """S."""\n',
        'def f():\n    """S."""\n    # C.\n',
        '# C.\ndef f(): """S."""\n',
        'def f(\n    # C.\n    a,\n):\n    """S."""\n',
        "def f(a):\n    # C.\n    raise KeyError\n",
    ],
)
def test_sources_without_problems(tmp_path: Path, source: str) -> None:
    assert problems(tmp_path, source) == []


def test_syntax_error_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "mod.py"
    path.write_text("def f(:\n", encoding="utf-8")
    assert docstrings.check_file(path)[0].startswith(f"{path}:1: ")


def test_main_reports_problems(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "mod.py"
    monkeypatch.setattr(sys, "argv", ["docstrings.py", str(tmp_path)])
    path.write_text('"""Return None."""\n', encoding="utf-8")
    assert docstrings.main() == 1
    assert capsys.readouterr().out == f"{path}:1: None without backticks\n"
    path.write_text('"""Return `None`."""\n', encoding="utf-8")
    assert docstrings.main() == 0
    assert capsys.readouterr().out == ""


def test_missing_path_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["docstrings.py", "missing-dir"])
    with pytest.raises(SystemExit) as err:
        docstrings.main()
    assert err.value.code == 2


def test_generated_files_are_skipped() -> None:
    generated = next(iter(docstrings.GENERATED))
    assert generated.exists()
    assert docstrings.find_files([generated]) == []
