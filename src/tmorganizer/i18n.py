# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Supports i18n for this package."""

import xml.etree.ElementTree

from ablib.g11n import get_wx_language_info

from tmorganizer import conf

# Registered languages (gui and print templates)
LANGS = ["en", "de"]
LANGS_PRINTING = ["en", "de", "pt_PT", "tr"]

# ============================================================================ #


def get_installed_lang_names() -> list:
    """Returns the english names of installed gui languages."""
    languages = []
    for lang in LANGS:
        langinfo = get_wx_language_info(lang)
        languages.append(langinfo.Description)
    return languages


def get_install_printlang_names() -> list:
    """Returns the english names of installed printtemplate languages."""
    languages = []
    for lang in LANGS_PRINTING:
        langinfo = get_wx_language_info(lang)
        languages.append(langinfo.Description)
    return languages


def get_lang_name(language: str) -> str:
    """Returns the english name of the given language code."""
    langinfo = get_wx_language_info(language)
    if langinfo is None:
        return language
    return langinfo.Description


# ============================================================================ #


def get_studies_from_xml() -> dict[int, str | None]:
    """Return the studies as {num:name, ..} from messages.xml."""
    path = conf.TEMPLDIR / "messages.xml"
    # Bundled with the application, not untrusted input.
    etree = xml.etree.ElementTree.parse(path)  # noqa: S314
    lang = conf.transl.language
    elements = etree.findall(f"StudyNames/tmsg[@lang='{lang}']/study")
    if len(elements) != 53:
        raise ValueError(
            f"Wrong number of studies in messages.xml for language <{lang}>"
        )
    return {i + 1: e.text for i, e in enumerate(elements)}
