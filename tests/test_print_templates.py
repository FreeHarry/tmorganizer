"""Tests for the print templates: contents, languages and real PDFs."""

import importlib
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import wx

from tests import factory
from tmorganizer import conf, i18n, printing, templating
from tmorganizer.core import mmodelfile, project

# Not in a test: the import runs ldconfig to find its libraries
try:
    weasyprint = importlib.import_module("weasyprint")
except (ImportError, OSError):  # Windows uses the bundled program instead
    weasyprint = None

FOLDER = conf.TEMPLDIR_PRINT
TEMPLATES = sorted(
    path.name.removesuffix(".html.jinja")
    for path in FOLDER.glob("[!_]*-*.html.jinja")
)
A4, A6 = (210, 297), (105, 148)  # mm

# ============================================================================ #
# Fixtures


@pytest.fixture(autouse=True)
def fresh_cache() -> Iterator[None]:
    """Forget the environments of other template directories."""
    templating.get_environment.cache_clear()
    yield
    templating.get_environment.cache_clear()


@pytest.fixture
def context(frame: wx.Frame, proj: project.Project) -> dict[str, Any]:
    """Return all meetings and students of the sample project."""
    nodes = proj.meetings.sorted(subnodes=True)
    students = printing.PrintStudents(frame, "", sorted(proj.students))
    return (
        students._get_context()
        | printing.PrintTemplate(frame, "", nodes)._get_context()
        | {"students": students._get_context()["students"]}
    )


def render(name: str, values: dict[str, Any], language: str = "en") -> str:
    """Return the app's template ``name`` as html, with fitting meetings."""
    conf.opt["print/language"] = language
    path = FOLDER / f"{name}.html.jinja"
    mtyps = {str(t) for t in templating.get_print_info(path).meeting_types}
    meetings = [
        m for m in values["meetings"] if not mtyps or m["n_mtyp"] in mtyps
    ]
    return templating.render_print(path, values | {"meetings": meetings})


def body(html: str) -> str:
    """Return the visible text of ``html``, with single spaces."""
    text = re.sub(r"<[^>]+>", " ", html.partition("<body")[2])
    return " ".join(text.replace("&nbsp;", " ").split())


# ============================================================================ #
# Contents


def test_all_templates_exist() -> None:
    names = {f"{name}{conf.TEMPLATE_SUFFIX}" for name in TEMPLATES}
    assert names == {name for name, _title in conf.STD_TEMPLATES}


@pytest.mark.parametrize("name", TEMPLATES)
def test_templates_say_what_they_are_for(name: str) -> None:
    target, mtyps = templating.get_print_info(FOLDER / f"{name}.html.jinja")
    assert target == ("students" if name == "stu-list" else "meetings")
    if name == "wm-a4":
        assert mtyps == mmodelfile.get_type_names(factory.WEEKEND)
        assert len(mtyps) == len(i18n.LANGS)
    else:
        assert mtyps == ({1} if name.startswith("lmm") else set())


@pytest.mark.parametrize("name", TEMPLATES)
@pytest.mark.parametrize("language", i18n.LANGS)
def test_templates_render_completely(
    name: str, language: str, context: dict[str, Any]
) -> None:
    context["project"].data["p_congregation"] = "<Fir> & Elm"
    html = render(name, context, language)
    assert f'<html lang="{language}">' in html
    assert "&lt;Fir&gt; &amp; Elm" in html
    assert "<Fir>" not in html
    assert "{{" not in html
    assert "no such element" not in html


@pytest.mark.parametrize("name", TEMPLATES)
def test_templates_are_translated(name: str, context: dict[str, Any]) -> None:
    titles = {
        render(name, context, lang).partition("<title>")[2].partition("<")[0]
        for lang in i18n.LANGS
    }
    assert len(titles) == len(i18n.LANGS)


@pytest.mark.parametrize("name", [t for t in TEMPLATES if t[:3] == "lmm"])
def test_midweek_templates_without_data(
    name: str, context: dict[str, Any]
) -> None:
    text = body(render(name, context | {"meetings": []}))
    assert "No valid data for printing found!" in text


@pytest.mark.parametrize("name", ["uni-list-a4", "uni-tree-a4", "wm-a4"])
def test_only_selected_nodes_are_shown(
    name: str, context: dict[str, Any]
) -> None:
    meeting = context["meetings"][0]
    if name == "wm-a4":
        meeting.data["n_mtyp"] = factory.WEEKEND
    first, *others = meeting.iter_all()
    for node in others:
        node.selected = False
    html = render(name, context | {"meetings": [meeting]})
    assert html.count('class="time"') == 1
    assert first["n_title"] in body(html)


def test_tree_indents_by_level(context: dict[str, Any]) -> None:
    levels = {n.level for m in context["meetings"] for n in m.iter_all()}
    assert len(levels) > 1
    indents = set(
        re.findall(r"margin-left: (\d+)pt", render("uni-tree-a4", context))
    )
    assert indents == {str(5 * (level - 1)) for level in levels}
    assert "margin-left: 5pt" not in render("uni-list-a4", context)


def test_blocked_meeting_is_marked(context: dict[str, Any]) -> None:
    for name in ("uni-list-a4", "lmm-agenda-a4", "lmm-program-a4", "wm-a4"):
        if name == "wm-a4":
            for meeting in context["meetings"]:
                meeting.data["n_mtyp"] = factory.WEEKEND
        text = body(render(name, context))
        assert text.count("Blocker: Circuit assembly") == 1, name


def test_first_prayer_falls_back_to_the_chairman(
    context: dict[str, Any],
) -> None:
    meeting = next(m for m in context["meetings"] if m["n_mtyp"] == "1")
    meeting.data["n_name_trimmed"] = "Oak O."
    for node in meeting.iter_all():
        node.data |= {"n_name_trimmed": "", "n_assistants_trimmed": ""}
    for name in ("lmm-agenda-a4", "lmm-program-a4"):
        text = body(render(name, context | {"meetings": [meeting]}))
        assert "Prayer: Oak O." in text
        assert text.count("Oak O.") == 2  # chairman and first prayer


def test_agenda_clips_only_long_texts_of_the_talk(
    context: dict[str, Any],
) -> None:
    meeting = next(m for m in context["meetings"] if m["n_mtyp"] == "1")
    nodes = list(meeting.iter_all())
    for node in nodes:
        node.data["n_scheme"] = ""
    context["meetings"] = [meeting]
    talk = next(n for n in nodes if n["n_index"] == "2-0")
    other = next(n for n in nodes if n["n_index"] == "3-0")
    for text, clipped in (("x" * 150, 0), ("x" * 151, 1), ("a\n" * 4, 1)):
        talk.data["n_scheme"] = other.data["n_scheme"] = text
        html = render("lmm-agenda-a4", context)
        assert html.count('class="scheme clipped"') == clipped
        assert html.count('class="scheme"') == 2 - clipped


def test_extended_sheet_adds_scheme_and_study(context: dict[str, Any]) -> None:
    short = body(render("lmm-assignment-a6", context))
    extended = body(render("lmm-assignment-extended-a6", context))
    assert "Study point" not in short
    assert "Study point" in extended
    assert "[No. 1 of 2]" in short


def test_student_list_counts_the_selection(context: dict[str, Any]) -> None:
    for student in context["students"][1:]:
        student.selected = False
    html = render("stu-list", context)
    assert f"1 of {len(context['students'])}" in body(html)
    assert html.count("<tr class=") == 1


def test_own_template_extends_the_base(
    tmp_path: Path, context: dict[str, Any]
) -> None:
    path = tmp_path / "own.html.jinja"
    path.write_text(
        '{% extends "base.html.jinja" %}'
        "{% block title %}Mine{% endblock %}"
        "{% block content %}{{ meetings|length }} meetings{% endblock %}",
        encoding="utf-8",
    )
    text = body(templating.render_print(path, context))
    assert "Example Congregation Mine" in text
    assert f"{len(context['meetings'])} meetings" in text


# ============================================================================ #
# PDF


@pytest.mark.parametrize("name", TEMPLATES)
def test_page_size_and_count(name: str, context: dict[str, Any]) -> None:
    if weasyprint is None:
        pytest.skip("WeasyPrint is not available")
    document = weasyprint.HTML(string=render(name, context)).render()
    sizes = {
        (round(p.width / 96 * 25.4), round(p.height / 96 * 25.4))
        for p in document.pages
    }
    assert sizes == {A6 if name.endswith("a6") else A4}
    midweek = [m for m in context["meetings"] if m["n_mtyp"] == "1"]
    if name == "lmm-agenda-a4":
        assert len(document.pages) == len(midweek)
    elif name.endswith("a6"):
        named = [n for m in midweek for n in (m, *m.iter_all()) if n["n_name"]]
        assert len(document.pages) == len(named)
