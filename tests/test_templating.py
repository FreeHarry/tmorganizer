"""Tests for the template engine: translation, escaping and rendering."""

import datetime
from collections.abc import Iterator
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from jinja2 import TemplateNotFound
from jinja2.exceptions import SecurityError

from tests import factory
from tmorganizer import conf, i18n, templating
from tmorganizer.core import mmodelfile, project
from tmorganizer.templating import PrintInfo

DATES = {  # a Sunday; the old Turkish names were shifted by one day
    "en": "Sun, 1 March 2026",
    "de": "So, 1. März 2026",
    "pt_PT": "dom, 1 de março de 2026",
    "tr": "1 Mart 2026 Paz",
}

# ============================================================================ #
# Fixtures


@pytest.fixture
def templates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Use an empty temp directory for the templates."""
    folder = tmp_path / "templates"
    (folder / templating.SCHEMES_DIR).mkdir(parents=True)
    monkeypatch.setattr(conf, "TEMPLDIR", folder)
    return folder


@pytest.fixture(autouse=True)
def fresh_cache() -> Iterator[None]:
    """Forget the environments of other template directories."""
    templating.get_environment.cache_clear()
    yield
    templating.get_environment.cache_clear()


# ============================================================================ #
# Translation


@pytest.mark.parametrize("language", i18n.LANGS)
def test_template_in_each_language(templates: Path, language: str) -> None:
    (templates / "x.html.jinja").write_text(
        "<p>{{ day|localdate }}: {{ name }}, "
        "{% trans %}\n  March\n{% endtrans %}</p>",
        encoding="utf-8",
    )
    template = templating.get_environment(language).get_template("x.html.jinja")
    result = template.render(day="2026-03-01T19:00:00", name="Fir & Elm")
    month = {"en": "March", "de": "März", "pt_PT": "março", "tr": "Mart"}
    assert result == (
        f"<p>{DATES[language]}: Fir &amp; Elm, {month[language]}</p>"
    )


@given(st.dates(), st.sampled_from(i18n.LANGS))
def test_local_date_accepts_all_dates(
    date: datetime.date, language: str
) -> None:
    result = templating.local_date(date, language)
    assert result == templating.local_date(date.isoformat(), language)
    assert str(date.day) in result
    assert str(date.year) in result
    assert "{" not in result


def test_weekdays_and_months_are_distinct() -> None:
    first = datetime.date(2026, 6, 1)
    for language in i18n.LANGS:
        week = [first + datetime.timedelta(days=i) for i in range(7)]
        year = [first.replace(month=i) for i in range(1, 13)]
        assert len({templating.local_date(d, language) for d in week}) == 7
        assert len({templating.local_date(d, language) for d in year}) == 12


def test_local_date_rejects_other_text() -> None:
    with pytest.raises(ValueError, match="isoformat"):
        templating.local_date("tomorrow", "en")


# ============================================================================ #
# Rendering


def test_scheme_escapes_and_breaks_lines(templates: Path) -> None:
    path = templates / templating.SCHEMES_DIR / "x.html.jinja"
    path.write_text("<b>\n{{ text }}</b>{{ count }}", encoding="utf-8")
    result = templating.render_scheme("x.html.jinja", text="<a>\nb", count=3)
    assert result == "<b>\n&lt;a&gt;<br>b</b>3"


def test_text_scheme_stays_plain(templates: Path) -> None:
    path = templates / templating.SCHEMES_DIR / "x.txt.jinja"
    path.write_text("{{ text }}", encoding="utf-8")
    assert templating.render_scheme("x.txt.jinja", text="<a>\nb") == "<a>\nb"


def test_scheme_uses_gui_language(
    templates: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = templates / templating.SCHEMES_DIR / "x.txt.jinja"
    path.write_text("{{ day|localdate }}", encoding="utf-8")
    monkeypatch.setattr(conf, "GUI_LANGUAGE", "de")
    result = templating.render_scheme("x.txt.jinja", day="2026-03-01")
    assert result == DATES["de"]


@pytest.mark.parametrize(
    ("source", "info"),
    [
        ("<p>{{ meetings }}</p>", PrintInfo()),
        ('{% set template_for = "students" %}', PrintInfo("students")),
        (
            '{% set template_for = "meetings" %}\n'
            '{% set meeting_types = [1, "Convention"] %}\n'
            '{% extends "base.html.jinja" %}',
            PrintInfo("meetings", frozenset({1, "Convention"})),
        ),
        # Translations of a supplied model
        (
            '{% set meeting_types = ["Weekend Meeting"] %}',
            PrintInfo(
                meeting_types=mmodelfile.get_type_names(
                    "Zusammenkunft am Wochenende"
                )
            ),
        ),
        # Only the top level counts
        ('{% if x %}{% set template_for = "students" %}{% endif %}', None),
        # Invalid ones count as made for everything
        ('{% set template_for = "Students" %}', None),
        ("{% set template_for = x %}", None),
        ("{% set meeting_types = 1 %}", None),
        ("{% set meeting_types = [[1]] %}", None),
        ("{% set meeting_types = {[]: 1} %}", None),
        ("{% if %}", None),
    ],
)
def test_print_info(
    tmp_path: Path, source: str, info: PrintInfo | None
) -> None:
    path = tmp_path / "x.html.jinja"
    path.write_text(source, encoding="utf-8")
    assert templating.get_print_info(path) == (info or PrintInfo())


def test_print_info_of_missing_file(tmp_path: Path) -> None:
    assert templating.get_print_info(tmp_path / "x") == PrintInfo()


def test_missing_scheme(templates: Path) -> None:
    with pytest.raises(TemplateNotFound):
        templating.render_scheme("missing.html.jinja")


def test_render_text() -> None:
    source = "{{ a }} {{ unknown }}"
    assert templating.render_text(source, {"a": "<\n"}) == "<\n {{ unknown }}"
    assert templating.render_text(source, {"a": "<\n"}, html=True) == (
        "&lt;<br> {{ unknown }}"
    )


def test_searchpath_comes_first(templates: Path, tmp_path: Path) -> None:
    (templates / "base.txt.jinja").write_text("app", encoding="utf-8")
    (templates / "x.txt.jinja").write_text("app", encoding="utf-8")
    (tmp_path / "x.txt.jinja").write_text(
        "user, {% include 'base.txt.jinja' %}", encoding="utf-8"
    )
    env = templating.get_environment("en", tmp_path)
    assert env.get_template("x.txt.jinja").render() == "user, app"


def test_sandbox_blocks_internals() -> None:
    source = "{{ a.__class__.__mro__[1].__subclasses__() }}"
    with pytest.raises(SecurityError):
        templating.render_text(source, {"a": ""})


# ============================================================================ #
# The app's schemes

SCHEMES = sorted(
    path.name
    for path in (conf.TEMPLDIR / templating.SCHEMES_DIR).glob(
        "[!_]*.html.jinja"
    )
)
OTHER_VALUES = [  # of the schemes that show neither a node nor a student
    *("iconfile", "name", "version", "build", "licfile", "web_url", "email"),
    *("message", "newversion", "downloadurl", "last_rev_dt", "last_rev_user"),
    *("app_version", "db_version", "meetings", "nodes", "students", "sgroups"),
    *("atypes", "asstypes", "study_tables", "topic_categories", "models"),
    *("blocker", "active", "passive", "archived", "male", "female"),
    *("undefined", "globalcomment"),
]


@pytest.mark.parametrize("name", SCHEMES)
@pytest.mark.parametrize("language", i18n.LANGS)
def test_app_schemes_render_completely(
    name: str,
    language: str,
    proj: project.Project,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(conf, "GUI_LANGUAGE", language)
    combi = proj.meetings.sorted()[0].get_as_combi()
    values = combi.get_unique_attr(True) | proj.get_unique_attr(as_dict=True)
    values |= {key: f"<{key}>" for key in OTHER_VALUES}
    result = templating.render_scheme(name, groups=[("<g>", 2)], **values)
    assert f'<html lang="{language}">' in result
    assert "<body>" in result  # needed by ablib.ui.theme.adapt_html
    assert "{{" not in result
    assert not any(f"<{key}>" in result for key in [*OTHER_VALUES, "g"])


def test_node_details_show_the_blocker_only_if_blocked(
    proj: project.Project,
) -> None:
    midweek = [m for m in proj.meetings.sorted() if m.mtyp == factory.LMM]
    shown = [
        "Circuit assembly"
        in templating.render_scheme(
            "details_node.html.jinja", **m.get_as_combi().get_unique_attr(True)
        )
        for m in midweek
    ]
    assert shown.index(True) == factory.BLOCKED_WEEK
    assert shown.count(True) == 1


def test_schemes_are_translated() -> None:
    english = templating.render_scheme("multi_allocate_info.html.jinja")
    template = templating.get_environment("de").get_template(
        f"{templating.SCHEMES_DIR}/multi_allocate_info.html.jinja"
    )
    assert "Mark the desired assignments" in english
    assert "Markiere die gewünschten Aufgaben" in template.render()
