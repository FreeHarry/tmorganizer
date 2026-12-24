"""Tests for the templates of the documentation."""

import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

TEMPLATES = Path(__file__).parent.parent / "docs" / "source" / "templates"
LANGUAGES = "en:English,de:Deutsch"


def render_menu(**context: str) -> str:
    """Render the language menu."""
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True)
    return env.get_template("components/edit-this-page.html").render(context)


def test_language_menu_links_same_nested_page() -> None:
    html = render_menu(
        languages=LANGUAGES,
        language="en",
        content_root="../",
        pagename="pages/intro",
    )
    assert re.findall(r'href="([^"]+)"', html) == [
        "../../en/pages/intro.html",
        "../../de/pages/intro.html",
    ]


def test_language_menu_links_start_page() -> None:
    html = render_menu(
        languages=LANGUAGES,
        language="en",
        content_root="./",
        pagename="index",
    )
    assert re.findall(r'href="([^"]+)"', html) == [
        "./../en/index.html",
        "./../de/index.html",
    ]


def test_language_menu_marks_only_current_language() -> None:
    html = render_menu(
        languages=LANGUAGES,
        language="de",
        content_root="./",
        pagename="index",
    )
    assert re.findall(r'aria-current="true">(\w+)', html) == ["Deutsch"]


def test_language_menu_is_missing_without_languages() -> None:
    assert not render_menu(content_root="./", pagename="index").strip()
