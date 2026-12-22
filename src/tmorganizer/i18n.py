"""Translation support for the package."""

import xml.etree.ElementTree

from ablib.g11n import get_wx_language_info

from tmorganizer import conf

# Registered languages (gui and print templates)
LANGS = ["en", "de"]
LANGS_PRINTING = ["en", "de", "pt_PT", "tr"]

# ============================================================================ #
# Languages


def get_installed_lang_names() -> list[str]:
    """Return the English names of installed gui languages."""
    languages = []
    for lang in LANGS:
        langinfo = get_wx_language_info(lang)
        languages.append(langinfo.Description)
    return languages


def get_install_printlang_names() -> list[str]:
    """Return the English names of installed print template languages."""
    languages = []
    for lang in LANGS_PRINTING:
        langinfo = get_wx_language_info(lang)
        languages.append(langinfo.Description)
    return languages


def get_lang_name(language: str) -> str:
    """Return the English name of the given language code."""
    langinfo = get_wx_language_info(language)
    if langinfo is None:
        return language
    return langinfo.Description


# ============================================================================ #
# Studies


def get_studies_from_xml() -> dict[int, str | None]:
    """Return the studies as {num:name, ..} from messages.xml.

    Raise :exc:`ValueError` if their number is wrong.
    """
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
