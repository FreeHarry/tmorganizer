"""Tests for the docstring checker ``dev/docstrings.py``."""

import importlib.util
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

SCRIPT = Path(__file__).resolve().parent.parent / "dev" / "docstrings.py"
spec = importlib.util.spec_from_file_location("docstrings", SCRIPT)
assert spec is not None
assert spec.loader is not None
docstrings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docstrings)

BAD = '''def f(a, b):
    """Do it.

    :param a: the *b*
    """
'''


def fmt(*fields: str) -> list[str]:
    """Return the formatted lines after the summary and blank line."""
    text = docstrings.format_docstring("\n".join(["S.", "", *fields, ""]), "")
    return text.split("\n")[2:-1]


def problems(source: str) -> list[str]:
    """Return the problems found in ``source``."""
    return [problem for _, problem in docstrings.process_source(source)[1]]


# ============================================================================ #
# Formatting


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (":param a: the value", ":param a: The value."),
        (":param a: is it?", ":param a: Is it?"),
        (":param a: the_name is code.", ":param a: the_name is code."),
        (":param a: ``b`` or None.", ":param a: ``b`` or None."),
        (":param a: wxPython object.", ":param a: wxPython object."),
        (":returns: the value.", ":return: The value."),
        (":raise KeyError: if missing.", ":raises KeyError: If missing."),
    ],
)
def test_field_line(old: str, new: str) -> None:
    assert fmt(old) == [new]


def test_fields_are_wrapped_and_indented() -> None:
    lines = fmt(":param a: " + "word " * 20, "  more")
    assert len(lines) == 2
    assert lines[1].startswith("    word")
    assert lines[1].endswith("more.")
    assert max(map(len, lines)) <= docstrings.WIDTH


def test_code_with_spaces_is_not_changed() -> None:
    code = "``a  =  b``"
    assert code in "\n".join(fmt(":param a: " + "word " * 13 + code))


def test_field_order_and_blank_lines() -> None:
    fields = [":raises KeyError: If.", "", ":return: It.", ":param a: A."]
    assert fmt(*fields) == [":param a: A.", ":return: It.", fields[0]]


def test_blank_line_before_the_fields() -> None:
    text = docstrings.format_docstring("S.\n:param a: A.\n", "")
    assert text == "S.\n\n:param a: A.\n"


def test_list_in_field_keeps_its_lines() -> None:
    lines = [":param a: One of", "    - b", "    - c"]
    assert fmt(*lines) == lines


def test_prose_is_not_wrapped() -> None:
    text = "S.\n\n- a\n  b\n- c\n"
    assert docstrings.format_docstring(text, "") == text


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("*name*", "``name``"),
        ("`name`", "``name``"),
        ("``name``", "``name``"),
        (":func:`name`", ":func:`name`"),
        ("`text <https://example.org>`_", "`text <https://example.org>`_"),
        ("**bold**", "**bold**"),
        ("``*name*``", "``*name*``"),
        ("*args and *b", "*args and *b"),
        ("Code::\n\n    *a* b\n\n*c*", "Code::\n\n    *a* b\n\n``c``"),
    ],
)
def test_markup(old: str, new: str) -> None:
    assert docstrings.convert_markup(old) == new


PIECES = st.sampled_from(
    [
        *(":param a:", ":raise E:", ":return:", ":type a:", "the", "``a  b``"),
        *("*x*", "`y`", "- i", "::", ">>>", "é", ",", ".", "w" * 30),
        *(" ", "\n", "\n\n", "\n    ", "\n        "),
    ]
)


@given(st.lists(PIECES, max_size=40).map("".join))
def test_formatting_is_idempotent(text: str) -> None:
    once = docstrings.format_docstring(text, "    ")
    assert docstrings.format_docstring(once, "    ") == once


# ============================================================================ #
# Problems


def test_partial_parameters_are_allowed() -> None:
    source = 'def f(a, b, *c):\n    """S.\n\n    :param b: B.\n    """\n'
    assert problems(source) == []


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        (":param x: X.", "unknown parameter 'x'"),
        (":param b: B.\n    :param a: A.", "not in signature order"),
        (":type a: int", "types belong in the annotations"),
        ("Args:\n        a: A.", "section 'Args'"),
        (":param a: A.\n\n    More.", "text after the fields"),
    ],
)
def test_problem_is_reported(body: str, problem: str) -> None:
    source = f'def f(a, b):\n    """S.\n\n    {body}\n    """\n'
    assert [problem in found for found in problems(source)] == [True]


def test_class_fields_are_checked_against_init() -> None:
    source = (
        'class A:\n    """S.\n\n    :param x: X.\n    """\n\n'
        "    def __init__(self, a): ...\n"
    )
    assert problems(source) == ["unknown parameter 'x'"]


@pytest.mark.parametrize("head", ["class A:", "def f():", "async def f():"])
@pytest.mark.parametrize("comment", ["# C.", "# C.\n", "# C.\n\n    # D."])
def test_comment_before_docstring_is_reported(head: str, comment: str) -> None:
    source = f'{head}\n    {comment}\n    """S."""\n'
    assert problems(source) == ["comment before the docstring"]


@pytest.mark.parametrize(
    "source",
    [
        '#!/usr/bin/env python\n"""S."""\n',
        'def f():  # noqa: X\n    """S."""\n',
        'def f():\n    """S."""\n    # C.\n',
        '# C.\ndef f(): """S."""\n',
        'def f(\n    # C.\n    a,\n):\n    """S."""\n',
    ],
)
def test_other_comments_are_allowed(source: str) -> None:
    assert problems(source) == []


# ============================================================================ #
# Files


def test_only_docstrings_change() -> None:
    source = (
        'é = "*a*"\n\n\ndef f():\n    r"""Ä *a* \\d."""\n    return "*b*"\n'
    )
    new, _ = docstrings.process_source(source)
    assert new == source.replace("Ä *a*", "Ä ``a``")


def test_check_reports_and_fix_repairs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "mod.py"
    path.write_text(BAD, encoding="utf-8", newline="\r\n")
    monkeypatch.setattr(sys, "argv", ["docstrings.py", str(tmp_path)])
    assert docstrings.main() == 1
    assert f"{path}:4: " in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["docstrings.py", "--fix", str(path)])
    assert docstrings.main() == 0
    fixed = BAD.replace("the *b*", "The ``b``.").replace("\n", "\r\n")
    assert path.read_bytes().decode() == fixed


def test_syntax_error_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "mod.py"
    path.write_text("def f(:\n", encoding="utf-8")
    assert docstrings.process_file(path, fix=True)[0].startswith(f"{path}:1: ")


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
