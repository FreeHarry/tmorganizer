"""Tests for the documentation and the links of the application to it."""

import importlib
import re
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader

from tmorganizer import conf

ROOT = Path(__file__).parent.parent
SOURCE = ROOT / "docs" / "source"
TEMPLATES = SOURCE / "templates"
LANGUAGES = "en:English,de:Deutsch"


def test_app_links_all_languages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "dev" / "scripts"))
    build_site = importlib.import_module("build_site")
    assert tuple(build_site.LANGUAGES) == conf.WEB_LANGUAGES


def test_start_page_links_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "dev" / "scripts"))
    build_site = importlib.import_module("build_site")
    monkeypatch.setattr(build_site, "SITE", tmp_path / "site")
    monkeypatch.setattr(
        build_site,
        "sphinx_build",
        lambda argv: Path(argv[-1]).mkdir(parents=True),
    )
    assert build_site.main() == 0
    html = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert re.findall(r'href="([^"]+)"', html) == [
        "en/index.html",
        "de/index.html",
    ]


@pytest.mark.parametrize(
    "page", [conf.WEB_PAGE_CHANGELOG, conf.WEB_PAGE_DOWNLOAD]
)
def test_linked_page_exists(page: str) -> None:
    # Compares names, as Windows ignores the case but GitHub Pages doesn't
    pages = {
        path.relative_to(SOURCE).with_suffix(".html").as_posix()
        for path in (SOURCE / "pages").rglob("*")
        if path.suffix in {".rst", ".md"}
    }
    assert page in pages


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
