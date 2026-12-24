"""Tests for the template engine: translation, escaping and rendering."""

import datetime
from collections.abc import Iterator
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from jinja2 import TemplateNotFound
from jinja2.exceptions import SecurityError

from tmorganizer import conf, i18n, templating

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


@pytest.mark.parametrize("language", i18n.LANGS_PRINTING)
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


@given(st.dates(), st.sampled_from(i18n.LANGS_PRINTING))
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
    for language in i18n.LANGS_PRINTING:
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
    monkeypatch.setattr(conf.transl, "_language", "de")
    result = templating.render_scheme("x.txt.jinja", day="2026-03-01")
    assert result == DATES["de"]


def test_missing_scheme(templates: Path) -> None:
    with pytest.raises(TemplateNotFound):
        templating.render_scheme("missing.html.jinja")


def test_render_text() -> None:
    source = "{{ a }} {{ unknown }}"
    assert templating.render_text(source, a="<\n") == "<\n {{ unknown }}"
    assert templating.render_text(source, html=True, a="<\n") == (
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
        templating.render_text(source, a="")
