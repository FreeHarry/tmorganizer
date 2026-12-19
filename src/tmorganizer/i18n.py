# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Supports i18n for this package.
"""

import xml.etree.ElementTree

from ablib.g11n import get_wx_language_info

from tmorganizer import conf

# Registered languages (gui and print templates)
LANGS = ["en", "de"]
LANGS_PRINTING = ["en", "de", "pt_PT", "tr"]

# ============================================================================ #


def get_installed_lang_names():
    """Returns the english names of installed gui languages"""
    languages = []
    for lang in LANGS:
        langinfo = get_wx_language_info(lang)
        languages.append(langinfo.Description)
    return languages


def get_install_printlang_names():
    """Returns the english names of installed printtemplate languages"""
    languages = []
    for lang in LANGS_PRINTING:
        langinfo = get_wx_language_info(lang)
        languages.append(langinfo.Description)
    return languages


def get_lang_name(language):
    """Returns the english name of the given language code"""
    langinfo = get_wx_language_info(language)
    if langinfo is None:
        return language
    return langinfo.Description


# ============================================================================ #


def get_studies_from_xml():
    """Return the studies as {num:name, ..} from messages.xml"""
    path = conf.TEMPLDIR / "messages.xml"
    etree = xml.etree.ElementTree.parse(path)
    epath = "StudyNames/tmsg[@lang='{lang}']/study".format(
        lang=conf.transl.language
    )
    elements = etree.findall(epath)
    if len(elements) != 53:
        raise Exception(
            "Wrong number of studies in messages.xml for language <{}>".format(
                conf.transl.language
            )
        )
    return dict((i + 1, e.text) for i, e in enumerate(elements))
