"""Tests for the completeness of the translations."""

import re

import pytest
from babel.messages.catalog import Catalog
from babel.messages.pofile import read_po

from tmorganizer import PKG_INFO, conf, i18n

PLACEHOLDER = re.compile(r"\{[^{}]*\}|%\(\w+\)s")

# ============================================================================ #
# Fixtures and helpers


def forms(text: str | tuple[str, ...] | list[str] | None) -> list[str]:
    """Return the plural forms of ``text``, or its only form."""
    return [text] if isinstance(text, str) else list(text or ())


@pytest.fixture(params=[PKG_INFO["name"], i18n.TEMPLATES_DOMAIN])
def catalog(request: pytest.FixtureRequest, language: str) -> Catalog:
    """Return the translations of each domain."""
    path = conf.LOCALEDIR / language / "LC_MESSAGES" / f"{request.param}.po"
    with path.open("rb") as fobj:
        return read_po(fobj)


# ============================================================================ #
# Catalogues


@pytest.mark.parametrize("language", i18n.LANGS[1:])
def test_all_texts_are_translated(catalog: Catalog) -> None:
    open_texts = [
        m.id
        for m in catalog
        if m.id and (m.fuzzy or not m.string or not all(m.string))
    ]
    assert len(catalog) > 100
    assert open_texts == []


@pytest.mark.parametrize("language", i18n.LANGS[1:])
def test_placeholders_are_kept(catalog: Catalog) -> None:
    for message in catalog:
        if not message.id:
            continue
        pairs = zip(forms(message.id), forms(message.string), strict=True)
        for source, text in pairs:
            found = sorted(PLACEHOLDER.findall(text))
            assert found == sorted(PLACEHOLDER.findall(source)), source
