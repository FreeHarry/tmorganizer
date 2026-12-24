"""Translation support for the package."""

from ablib.g11n import get_wx_language_info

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
