"""Translation support for the package."""

from typing import Self

import wx
from ablib.g11n import get_wx_language_info

# Registered languages (gui and print templates)
LANGS = ["en", "de", "pt_PT", "tr"]

# Gettext domain of the template texts. Separate from the app's own one, as
# Poedit drops texts it can't extract, like those of Jinja files.
TEMPLATES_DOMAIN = "templates"

# ============================================================================ #
# Languages


def get_installed_lang_names() -> list[str]:
    """Return the English names of the installed languages."""
    languages = []
    for lang in LANGS:
        langinfo = get_wx_language_info(lang)
        languages.append(langinfo.Description)
    return languages


def get_lang_name(language: str) -> str:
    """Return the English name of the given language code."""
    langinfo = get_wx_language_info(language)
    if langinfo is None:
        return language
    return langinfo.Description


def has_system_locale(language: str) -> bool:
    """Return whether the operating system can format dates in ``language``."""
    langinfo = get_wx_language_info(language)
    return langinfo is not None and wx.Locale.IsAvailable(langinfo.Language)


# ============================================================================ #
# Error messages


class TrText(str):
    """A translatable text: English in logs, translated on demand for users."""

    __slots__ = ("_text", "_values")

    def __new__(cls, text: str, **values: object) -> Self:
        """Fill ``values`` into ``text``, which must be a plain literal.

        Other texts, like f-strings, don't get into the catalogues.
        """
        self = super().__new__(cls, text.format(**values))
        self._text = text
        self._values = values
        return self

    # ========== #

    def translate_text(self) -> str:
        """Return the text in the GUI language."""
        return _(self._text).format(**self._values)


def get_error_text(err: BaseException) -> str:
    """Return the message of ``err`` for a dialog, translated if possible."""
    if err.args and isinstance(err.args[0], TrText):
        return err.args[0].translate_text()
    return str(err)
