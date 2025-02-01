# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Supports i18n for this package.
"""

import os
import xml.etree.ElementTree

# We also import ``Translation`` for implicit use.
from ablib.g11n import Translation, get_wx_language_info  # noqa: F401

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


def get_notify_subject():
    """Returns the notification subject to the current active language"""
    default = _("! Notification to your Assignment !")
    return conf.opt["email/notifySubj"].setdefault(
        conf.transl.language, default
    )


def get_notify_msg():
    """Returns the notification message to the current active language"""
    return conf.opt["email/notifyMsg"].setdefault(
        conf.transl.language, conf.NOTIFY_MSG_HTML
    )


def set_notify_subject(subject):
    """Set the current active language notification subject"""
    conf.opt["email/notifySubj"][conf.transl.language] = subject


def set_notify_msg(msg):
    """Returns the current active language notification message"""
    conf.opt["email/notifyMsg"][conf.transl.language] = msg


def get_msg_scheme(name):
    """Return a message scheme from the given name"""
    lang = conf.transl.language
    path = os.path.join(conf.CONFIGDIR, "schemes", lang, name)
    if not lang or not os.path.exists(path):
        path = os.path.join(conf.CONFIGDIR, "schemes", "en", name)
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def get_studies_from_xml():
    """Return the studies as {num:name, ..} from messages.xml"""
    path = os.path.join(conf.TEMPLDIR, "messages.xml")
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
