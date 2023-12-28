# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        tmoglob.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    22.07.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Stores global classes, functions and variables for this package.

"""

import wx
import wx.dataview
import wx.html
import wx.lib.scrolledpanel as scrollPanel
import xml.etree.ElementTree
import os
import re
import sys
import glob
import socket
import urllib.request
import shutil
import fnmatch
import tempfile
import time
import datetime
import locale
import calendar
import gettext
import getpass
import hashlib
import base64
import uuid
import threading
from collections import OrderedDict

import hhCurry

IS_BETA = False

#=============================================================================#
# localization/internationalization specific functions

def get_user_config_dir(default):
    """Return the user config directory and if not accessible, the default"""
    if sys.platform == "win32":
        path = os.environ.get("APPDATA")
        if path is None:
            return default
    else:
        path = os.path.expanduser("~")
        if path == "~":
            return default
    if IS_BETA:
        return os.path.join(path, "TMOrganizer_Beta")
    return os.path.join(path, "TMOrganizer")

def get_lang():
    """Read gui and printtemplate language from specific config file"""
    try:
        # this path switcher is only temporary!!
        path = os.path.join(configdir, "language")
        if not os.path.exists(path):
            path = os.path.join(configdir_user, "language")
        with open(path, "r") as f:
            lang = [l.strip() for l in str(f.read()).split(";")]
        if len(lang) == 1:
            lang += lang
    except OSError:
        lang = ["en", "en"]
    return lang

def set_lang(language, language_pt=""):
    """Write gui and printtemplate language to specific config file"""
    global lang
    global lang_pt
    try:
        with open(os.path.join(configdir_user, "language"), "w") as f:
            f.write("{};{}".format(language, language_pt))
        lang, lang_pt = language, language_pt
    except OSError:
        pass

def get_installed_lang_names():
    """Returns the english names of installed gui languages"""
    languages = []
    for lang in langs:
        langinfo = wx.Locale.FindLanguageInfo(lang)
        languages.append(langinfo.Description)
    return languages

def get_install_lang_pt_names():
    """Returns the english names of installed printtemplate languages"""
    languages = []
    for lang in langs_pt:
        langinfo = wx.Locale.FindLanguageInfo(lang)
        languages.append(langinfo.Description)
    return languages

def get_lang_name(language):
    """Returns the english name of the given language code"""
    langinfo = wx.Locale.FindLanguageInfo(language)
    if langinfo is None:
        return language
    return langinfo.Description

def get_cur_lang_name():
    """Returns the english name of current activ gui language code"""
    return get_lang_name(lang)

def get_cur_lang_pt_name():
    """Returns the english name of current activ printtemplate language code"""
    return get_lang_name(lang_pt)

def get_notify_subject2lang():
    """Returns the notification subject to the current active language"""
    default = _("! Notification to your Assignment !")
    return opt["email/notifySubj"].setdefault(lang, default)

def get_notify_msg2lang(html=False):
    """Returns the notification message to the current active language"""
    msg = notify_msg_html if html else notify_msg
    return opt["email/notifyMsg"].setdefault((lang, html), msg)

def set_notify_subject2lang(subject):
    """Set the current active language notification subject"""
    opt["email/notifySubj"][lang] = subject

def set_notify_msg2lang(msg, html=False):
    """Returns the current active language notification message"""
    opt["email/notifyMsg"][(lang, html)] = msg

def get_msg_scheme(name):
    """Return a message scheme from the given name"""
    path = os.path.join(configdir, "schemes", lang, name)
    if not lang or not os.path.exists(path):
        path = os.path.join(configdir, "schemes", "en", name)
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()

def get_studies_from_xml():
    """Return the studies as {num:name, ..} from messages.xml"""
    path = os.path.join(templdir, "messages.xml")
    etree = xml.etree.ElementTree.parse(path)
    epath = "StudyNames/tmsg[@lang='{lang}']/study".format(lang=lang)
    elements = etree.findall(epath)
    if len(elements) != 53:
        raise Exception("Wrong number of studies in messages.xml for "
            "language <{}>".format(lang))
    return dict((i+1, e.text) for i, e in enumerate(elements))

#=============================================================================#

# global fix options
appdir = os.path.dirname(os.path.abspath(sys.argv[0]))
configdir = os.path.join(appdir, "config")
configdir_user = get_user_config_dir(configdir)
templdir = os.path.join(appdir, "templates")
templdir_user = os.path.join(configdir_user, "templates")
email_logfile = os.path.join(configdir_user, "email-notification.log")
max_col_width = 500
ext_scrolling_wins = (wx.ListCtrl, wx.CheckListBox, wx.dataview.DataViewCtrl,
    wx.html.HtmlWindow, scrollPanel.ScrolledPanel)

# build user config and template dir
if not os.path.exists(templdir_user):
    os.makedirs(templdir_user)

# registered languages (gui and printtemplates)
langs = ["en", "de"]
langs_pt = ["en", "de", "pt_PT", "tr"]

# language, locale and translation settings
lang, lang_pt = get_lang()
langinfo = wx.Locale.FindLanguageInfo(lang)
locale.setlocale(locale.LC_ALL, langinfo.GetLocaleName())  # used for time strings
localedir = os.path.join(appdir, "locale")
localedomain = "TMOrganizer"
t = gettext.translation(localedomain, localedir, [lang], fallback=True)
t.install(names='ngettext')

# load message schemes (in specific language if possible)
notify_msg = get_msg_scheme(r"notification.txt")
notify_msg_html = get_msg_scheme(r"notification.html")
notify_ics_desc = get_msg_scheme(r"notification_ics_desc.txt")
details_n_template = get_msg_scheme(r"details_node.html")
details_n_template_with_blocker = get_msg_scheme(r"details_node_with_blocker.html")
details_s_template = get_msg_scheme(r"details_student.html")
project_info_template = get_msg_scheme(r"project_info.html")
mmananger_info_template = get_msg_scheme(r"mmananger_info.html")
quick_allocate_info_template = get_msg_scheme(r"quick_allocate_info.html")
about_info_template = get_msg_scheme(r"about_info.html")
update_info_template = get_msg_scheme(r"update_info.html")

# web access paths
web_url = "http://www.tmorganizer.4hy.de"
web_version_check_url = "http://www.tmorganizer.4hy.de/builds/latestversion"

# global default options
default_opt = dict([
    # global app options
    ("version", None),
    ("user", None),
    ("appId", None),
    ("dimensions", {}),
    ("perspective", [3, ""]),
    ("lastUpdCheck", 0),
    ("newUpdAvailable", False),
    ("lastDir", "data"),
    ("lastFile", [True, None]),  # [open automatical on restart, filename]

    # global view options
    ("view/showGrid", True),
    ("view/showZebra", True),
    ("view/showDetails", True),

    # general options
    ("general/autoUpdCheck", True),
    ("general/showNotesAtOpen", True),
    ("general/go2curWeekAtOpen", False),
    ("general/advScroll", False),
    ("general/cloudCheck", False),
    ("general/cloudDirs", "*Dropbox*|*Google Drive*|*OneDrive*"),

    # display options
    ("display/hideMtgTitle", False),
    ("display/show_exact_time", True),
    ("display/detailsAtDnd", True),
    ("display/askAtSwap", False),
    ("display/popupAtDnd", True),
    ("display/foldBlckMtg", False),
    ("display/foldExpiredMtg", [False, 0]),
    ("display/scopeExtn", 90),

    # print options
    ("print/userTempDir", "." + os.sep + "templates"),
    ("print/convCmd", "." + os.sep + "xml2pdf.cmd"),
    ("print/ignColors", False),
    ("print/openSaveDlg", False),
    ("print/showStatus", True),
    ("print/autoCloseStatus", True),
    ("print/lastAtypes", []),
    ("print/lastSelPrio", 0),
    ("print/lastSelAtypes", 0),
    ("print/outputPaths", {}),  # {lowercase templ_path: pdf path, ..}

    # allocation warnings
    ("warning/stdntInPeriod", True),
    ("warning/assistInPeriod", True),
    ("warning/familyNameToStdnt", True),
    ("warning/familyNameToAssist", True),
    ("warning/stdntAllocMsg", True),
    ("warning/assistAllocMsg", True),
    ("warning/absences", True),
    ("warning/ignAssigned", False),
    ("warning/ignAllocMsgForNew", False),
    ("warning/atNodeDlg", False),
    ("warning/period", 60),  # period in days

    # mailing options
    ("email/userName", ""),
    ("email/address", ""),
    ("email/smtpHost", ""),
    ("email/smtpPort", 465),
    ("email/pwdFile", ""),
    ("email/period", 8),
    ("email/signalize", False),
    ("email/attachIcs", True),
    ("email/notifySubj", {}),
    ("email/notifyMsg", {}),
    ("email/notifyIsHtml", True),
    ("email/font", "Consolas"),
    ("email/fontSize", "9"),
    ("email/mailToCc", False),

    # backup options
    ("backup/dirs", ["." + os.sep + "backup"]),
    ("backup/maxnum", 20),
    ("backup/atClosing", 20),

    # schedule tree options
    ("tree/searchOpt", {
        "mode": 0,  # see tmogui._search_modes
        "matchcase": False,
        "inverse": False,
        }),

    # node list options
    ("nlist/searchOpt", {
        "mode": 0,  # see nodemanager._filter_modes
        "re": False,
        "matchcase": False,
        "inverse": False,
        "showempty": True,
        }),

    # allocation list options
    ("alist/sgroupsSel", {}),  # (values: 0=ignore, 1=include, 2=exclude)
    ("alist/atypesSel", {}),   # (values: 0=ignore, 1=include, 2=exclude)
    ("alist/sgroupsLogicOp", 0),  # (values: 0=or, 1=and)
    ("alist/gender", 0),  # (values: 0=all, 1=males, 2=females)
    ("alist/studentMode", 0),  # (values: 0=actives, 1=passives)
    ("alist/inclAllocAsAssist", 0),  # (values: 0=no, 1=yes)

    # student list options
    ("slist/showAllStudents", True),
    ])

#=============================================================================#

# global dynamic options; depended on activ loaded options and projectfile
opt = default_opt
p = None

def set_activ_project(project):
    global p
    p = project

#=============================================================================#

# misc
wildcards = (
    _("All files") + " (*)|*",
    _("TMOrganizer file") + " (*.tmo)|*.tmo",
    _("Text file") + " (*.txt)|*.txt",
    _("vCard file") + " (*.vcf)|*.vcf",
    _("Epub file") + " (*.epub)|*.epub",
    _("Pdf file") + " (*.pdf)|*.pdf",
    )

std_templates = [  # related to the path => templdir
    (r"uni-tree-a4.xsl", _("UNI Tree A4")),
    (r"uni-list-a4.xsl", _("UNI List A4")),
    (r"lmm-assignment-a6.xsl", _("LMM Assignment sheet A6")),
    (r"lmm-agenda-a4.xsl", _("LMM Agenda A4")),
    (r"lmm-program-a4.xsl", _("LMM Program A4")),
    ]

#=============================================================================#

# default date formats and ranges
date_form_std = "%x"
date_form_ext = "%a, %x"
time_form_std = "%X"
time_form_hm = "%H:%M"
dt_form_std = "%x %X"
dt_form_std_long = "%a, %x %X"
dt_form_node = "%a, %x %H:%M"
dt_form_meeting = "%a, %d-%b-%Y %H:%M"
dt_form_dmya = "%x, %a"
dt_form_dfullmy = "%d.%b %Y"
dt_form_dfullm = "%d.%b"

daynames = list(calendar.day_name)
dayabbr = list(calendar.day_abbr)

epoche_date = datetime.datetime.utcfromtimestamp(0)
min_date = datetime.datetime(2016, 1, 4)
max_date = datetime.datetime(2099, 12, 31, 23, 59, 59)
min_out_date = min_date - datetime.timedelta(seconds=1)
max_out_date = max_date + datetime.timedelta(seconds=1)

# default colors
color_default = wx.Colour(0, 0, 0)
color_grid = wx.Colour(247, 247, 247)
color_review = wx.Colour(0, 0, 255)
color_blocked = wx.Colour(190, 190, 190)
color_passive = wx.Colour(105, 105, 105)
color_ignored = wx.Colour(176, 196, 222)
color_nodata = wx.Colour(80, 80, 80)
color_future = wx.Colour(0, 117, 205)
color_past = wx.Colour(147, 105, 9)
color_uncomplete = wx.Colour(224, 102, 255)
color_study_undone = wx.Colour(180, 70, 0)
color_multi_values = wx.Colour(255, 206, 157)
color_invalid = wx.Colour(255, 0, 0)

# some default special unicode symbols
sym_bullet = "•" # \u2022
sym_checkmark = "✔" # \u2714
sym_linesep = "↩" # \u21a9
sym_ellipsis = "…" # \u2026
sym_box = "☐" # \u2610
sym_box_checked = "☑" # \u2611
sym_box_x = "☒" # \u2612
sym_arrow_left = "←" # \u2190
sym_arrow_up = "↑" # \u2191
sym_arrow_right = "→" # \u2192
sym_arrow_down = "↓" # \u2193
sym_not_in = "∌" # \u220C
joker = sym_ellipsis

# some global used regular expressions
find_minutes = re.compile("[0-9]+")

#=============================================================================#

# global typ definitions (student groups, assignment types, ..)
# DONT'T DELETE OR CHANGE POSITIONS OF THIS TYPES; THEY ARE COMPLEX INTEGRATED
# INSIDE THIS PROGRAM

# current available types of allocation warnings; see conflictdlg
conflict_types = {
    1: _(r"Name within the warning period"),
    2: _(r"Family name already allocated"),
    3: "{msg}",  # absence; filled dynamically
    4: "{msg}",  # allocation message; filled dynamically
    }

# standard groups for organizing students inside groups
student_groups = {
    1: _("Elder"),
    2: _("Ministerial servant"),
    3: _("Baptized male"),
    4: _("Baptized female"),
    5: _("Unbaptized male"),
    6: _("Unbaptized female"),
    7: _("Assistant"),
    8: _("Reader"),
    9: _("Chairman"),
    10: _("Prayer"),
    }

# standard types for allocations
alloc_types = {
    1: _("Song and Prayer"),
    2: _("Chair"),
    3: _("Talk"),
    4: _("Discussion"),
    5: _("Questions and answers"),
    6: _("Discourse"),
    7: _("Demonstration"),
    8: _("Reading"),
    9: _("Bible Reading"),
    10: _("Initial Call"),
    11: _("Return Visit"),
    12: _("Bible Study"),
    13: _("Other"),
    }

# standard modes for allocations
alloc_modes = {
    1: _("As student"),
    2: _("As assistant"),
    3: _("As additional assistant"),
    }

# standard types for meetings
meeting_types = {
    1: _("Life and Ministry Meeting"),
    }

# standard studies
#studies = get_studies_from_xml()
studies = {
    1: _("Accurate reading"),
    2: _("Words clearly spoken"),
    3: _("Correct pronunciation"),
    4: _("Fluent delivery"),
    5: _("Appropriate pausing"),
    6: _("Proper sense stress"),
    7: _("Principal ideas emphasized"),
    8: _("Suitable volume"),
    9: _("Modulation"),
    10: _("Enthusiasm"),
    11: _("Warmth and feeling"),
    12: _("Gestures and facial expressions"),
    13: _("Visual contact"),
    14: _("Naturalness"),
    15: _("Good personal appearance"),
    16: _("Poise"),
    17: _("Use of microphone"),
    18: _("Use of Bible in replying"),
    19: _("Use of Bible encouraged"),
    20: _("Scriptures effectively introduced"),
    21: _("Scriptures read with proper emphasis"),
    22: _("Scriptures correctly applied"),
    23: _("Practical value made clear"),
    24: _("Choice of words"),
    25: _("Use of an outline"),
    26: _("Logical development of material"),
    27: _("Extemporaneous delivery"),
    28: _("Conversational manner"),
    29: _("Voice quality"),
    30: _("Interest shown in the other person"),
    31: _("Respect shown to others"),
    32: _("Expressed with conviction"),
    33: _("Tactful yet firm"),
    34: _("Upbuilding and positive"),
    35: _("Repetition for emphasis"),
    36: _("Theme developed"),
    37: _("Main points made to stand out"),
    38: _("Interest-arousing introduction"),
    39: _("Effective conclusion"),
    40: _("Accuracy of statement"),
    41: _("Understandable to others"),
    42: _("Informative to your audience"),
    43: _("Use of assigned material"),
    44: _("Effective use of questions"),
    45: _("Illustrations/examples that teach"),
    46: _("Illustrations from familiar situations"),
    47: _("Effective use of visual aids"),
    48: _("Reasoning manner"),
    49: _("Sound arguments given"),
    50: _("Effort to reach the heart"),
    51: _("Accurately timed, properly proportioned"),
    52: _("Effective exhortation"),
    53: _("Audience encouraged and strengthened"),
    }

# standard study categories
study_categories = {
    1: _("All (S. 1-53)"),
    2: _("Reading (S. 1-17)"),
    3: _("Demonstration (S. 1-51 ∌ 7)"),
    4: _("Discourse (S. 1-53 ∌ 7,18,30)"),
    }

# standard study ranges (dependent to study categories!)
study_ranges = {
    1: set(range(1,53+1)),
    2: set(range(1,17+1)),
    3: set(range(1,51+1)).difference((7,)),
    4: set(range(1,53+1)).difference((7,18,30)),
    }

# standard study allocation modes
study_modes = {
    1: _("Not any"),
    2: _("Ascending"),
    3: _("Random"),
    }

# standard study allocation modes
student_modes = {
    1: _("Active"),
    2: _("Passive"),
    3: _("Archived"),
    }

#=============================================================================#
# thread class for monitoring and application-updating subprocesses

class MonitorThread(threading.Thread):
    def __init__(self, target, name=None, args=(), kwargs={}):
        """Monitoring class for running the given target in background"""
        self.terminated = False
        self.stop  = threading.Event()
        self.release()
        super().__init__(target=target, name=name, args=args, kwargs=kwargs)

    def wait(self, timeout=None):
        """
        Block until another thread calls release() or until the optional
        timeout occurs. It returns True if and only if the blocking was
        unlocked after calling release() directly.
        """
        if self.terminated:
            return True
        result = self.stop.wait(timeout=timeout)
        self.stop.clear()
        return result

    def release(self):
        """Release the current blocking"""
        self.stop.set()

    def terminate(self):
        """
        Terminates the thread and unlock all blockings. The flag 'terminated'
        is set to True.
        """
        self.terminated = True
        self.stop.set()


class UpdaterThread(threading.Thread):
    def __init__(self):
        """This class is used for running the update check in background"""
        self.upd_version = None
        self.upd_info = None
        self.upd_err = None
        super().__init__()

    def run(self):
        """Do checking the version from website"""
        try:
            f = urllib.request.urlopen(web_version_check_url)
            version, *info = (f.read().strip()).decode("utf-8").split(":", 1)
            self.upd_version = version
            if info:
                self.upd_info = info[0]
        except Exception as err:
            self.upd_err = err

#=============================================================================#
# class for replacing variables in text or html format

default_replace_levels = [
    re.compile(
        "< *body[^>]*>.+?< */ *body *>", re.S
        ),
    re.compile(
        ">[^<]+<", re.S
        ),
    re.compile(
        "(?P<esc>\$?)"
        "(?P<id>\$)"
        "(?P<var>[a-zA-Z0-9_]+)"
        )
    ]

class VariableReplacer:
    def __init__(self, initial_level=-1, replace_levels=default_replace_levels,
         escape_var_chars=False, additional_esc_seq={ord("\n"):"<br>"}):
        """
        Represent the recursive variable replacer.
        initial_level = the initial (start) level
        replace_levels = a list of regex strings defining the increasing
                         number of replace levels
        escape_var_chars =  a dict like {char code point:replace char, ..} for
                            escaping chars inside variable values
        additional_esc_seq = additional escape sequences considered in text
                             (the chars &, <, and > will be replaces in any
                             case). Default is {ord("\n"): "<br>"}.
        """

        if initial_level < 0:
            initial_level = len(replace_levels) + initial_level
        self.level = initial_level
        self.replace_levels = replace_levels
        self.escape_var_chars = escape_var_chars
        self.additional_esc_seq = additional_esc_seq

        self.mapping = {}

        self.__max_level = len(replace_levels)-1
        self.__used_vars = {}

    def __replacer(self, matchobj, level):
        """
        Regular expression replace function. It replace recursive according
        the set replace levels.
        matchobj = the current regex match object
        level = the current replace level
        """
        if level >= self.__max_level:
            # do replacing in current level
            var = matchobj.group("var")
            if var not in self.mapping:
                value = matchobj.group()
            elif matchobj.group("esc"):
                value = matchobj.group("id") + var
            else:
                value = self.__used_vars[var] = self.mapping.get(var, "")

            if self.escape_var_chars:
                value = escape_html(value, self.additional_esc_seq)
        else:
            # open new level
            value = matchobj.group()
            if value:
                level += 1
                value = self.replace_levels[level].sub(
                    hhCurry.right(self.__replacer, level), value)

        return value

    def set_mapping(self, mapping):
        """
        Set the current mapping using for replacing variables.
        Mapping is a dict like {variable:value, ..}.
        """
        self.mapping = mapping

    def replace(self, text):
        """
        Replace variables in given text.
        It returns the replaced text and the used variables at replacing. The
        used variables are a dict like {variable:value, ..}.
        """
        self.__used_vars = {}  # clear before new replacing
        newtext = self.replace_levels[self.level].sub(
            hhCurry.right(self.__replacer, self.level), text)
        return newtext, self.__used_vars


#=============================================================================#
# class for load/store email password in local temp directory

class PwdFile:
    def __init__(self, name):
        """
        This class is for loading/storing a password in a file located in the
        local temp directory. The password is stored encrypted.
        name = the path of the current password file; the name changed
               automatically at setting a new password inside.
        """
        user, pc = get_pc_user(), os.environ.get("COMPUTERNAME", "NoName")
        self.salt = hashlib.sha256((user+pc).encode("utf-8")).hexdigest()
        if isinstance(name, str):
            self.name = name  # this will be removed in a future release!
        else:
            self.name = self.__decrypt_string(name)

    def __encrypt_string(self, string):
        """Encrypt the given string and return it as bytes"""
        enc_b = (string + self.salt).encode("utf-8")
        enc_b = base64.b64encode(enc_b)[::-1].hex()
        enc_b_hash = hashlib.sha256(enc_b.encode()).hexdigest()
        return (enc_b_hash[:32] + enc_b + enc_b_hash[32:]).encode()

    def __decrypt_string(self, byt):
        """Decrypt the given bytes and return it as string"""
        dec_b = base64.b64decode(b"".fromhex(byt[32:-32].decode())[::-1])
        return dec_b.decode("utf-8")[:-len(self.salt)]

    def get_pwd(self):
        """Returns the password from the file"""
        pwd = ""
        if self.name and os.path.exists(self.name):
            try:
                with open(self.name, "rb") as f:
                    pwd = self.__decrypt_string(f.read())
            except Exception:
                pwd = ""
        return pwd

    def set_pwd(self, pwd):
        """
        Sets the password to a file in the local temp directory and returns
        the new file name.
        """
        if self.name:
            remove_path(self.name)
            self.name = ""

        if pwd:
            with tempfile.NamedTemporaryFile("wb", delete=False) as f:
                f.write(self.__encrypt_string(pwd))
                self.name = f.name
        return self.__encrypt_string(self.name)


#=============================================================================#
# class for storing current permissions and info messages to it

class Permissions:
    def __init__(self, write=False, msg=None):
        """
        This class stores current permissions and dependent info messages.
        write = the write permission flag; True or False
        msg = a message to the current permissions
        """
        self.update(write, msg)

    def update(self, write=False, msg=None, in_progress=False):
        """
        Update the write permission flag, the info message and the
        in_progress flag.
        """
        if write and msg is None:
            msg = _("You have write permissions!")
        elif msg is None:
            msg = _("The write permission check is still running ...")
        self.write = write
        self.msg = msg
        self.in_progress = in_progress

    def add_msg(self, *messages):
        """Add additionally messages to the info message"""
        for msg in messages:
            self.msg += msg


#=============================================================================#
# misc global functions

def is_web_accessible(host, port=80, timeout=3):
    """Return True if the given host and port is currently accessible"""
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        return True
    except Exception as err:
        pass
    finally:
        if sock:
            sock.close()
    return False

def is_cloud_accessible(path):
    """
    Return True if the cloud is presumable accessible in relation to the given
    path.
    """
    path_lower = path.lower()
    if "dropbox" in path_lower:
        host = "www.dropbox.com"
    elif "box" in path_lower:
        host = "www.box.com"
    elif "onedrive" in path_lower:
        host = "www.onedrive.live.com"
    else:
        host = "www.google.com"

    return is_web_accessible(host)

def is_cloud_dir(path):
    """
    Return True if the given path is a cloud snychronized directory and if this
    option is activated. The result is dependent to the current settings.
    """
    if not opt["general/cloudCheck"]:
        return False
    pattern = get_enhanced_findstr(opt["general/cloudDirs"], False)
    return bool(re.match(pattern, path, flags=re.I))

def get_web_url_lang_domain(page=""):
    """
    Return the tmorganizer web url for the current language.
    page = a specific page on the domain
    """
    domain = "en"
    if lang in ("de",):
        domain = lang
    if page:
        return "{}/{}/{}".format(web_url, domain, page)
    return "{}/{}".format(web_url, domain)

def get_appid(default=_("Unknown")):
    """Return the current registered tmorganizer appid"""
    return opt.get("appId") or default

def get_user(default=_("Unknown")):
    """Return the current registered tmorganizer user"""
    return opt.get("user") or default

def get_pc_user():
    """Return the 'login name' of the pc-user"""
    try:
        return getpass.getuser()
    except Exception:
        return ""

def get_uuid():
    """Returns a uuid"""
    return uuid.uuid4()

def get_abs_dir(path, cwd=appdir):
    """
    Return an absolut path from relativ path to cwd (special environment
    variables are accepted)
    path = the relative path
    cwd = the wanted current working directory
    """
    joinpath = os.path.join(os.path.expandvars(cwd.rstrip("\/")+os.sep),
        os.path.expandvars(path.lstrip("\/")))
    return os.path.normpath(joinpath)

def get_files2dir(dir, sublevel=0, filter=None):
    """
    Return a list of files in given directory (special environment
    variables are accepted in dirname)
    dir = the directory name
    sublevel = the sub levels for researching
    filter = regular expression as file filter or None
    """
    absdir = get_abs_dir(dir)
    if os.path.exists(absdir):
        files = []
        for name in os.listdir(absdir):
            path = os.path.join(absdir, name)
            if sublevel > 0 and os.path.isdir(path):
                for sname in get_files2dir(path, sublevel-1, filter):
                    files.append(os.path.join(name, sname))
            elif os.path.isfile(path):
                if filter is None or re.match(filter, name, re.I|re.A):
                    files.append(name)

        return sublevel and files or sorted(files,
            key=lambda x: os.path.splitext(x.lower())[::-1])
    else:
        return []

def get_fd_wildcards(*l):
    """Return the given id's as a wx.FileDialog wildcard string"""
    s = ""
    for i in l:
        s += wildcards[i] + "|"
    return s.rstrip("|")

def get_tolerant_findstr(findstr):
    """Make the given fnmatch string more tolerant, when useful"""
    if findstr:
        if not fnmatch.fnmatch(findstr, "*[[?*]*"):
            return "*" + findstr + "*"
    return findstr

def get_enhanced_findstr(findstr, tolerant=True):
    """
    Return the given multi fnmatch string (can be separated with '|') as one
    complete regex pattern.
    tolerant = if True, make it more tolerant, when useful
    """
    l = findstr.split("|")
    if tolerant:
        return '|'.join(fnmatch.translate(get_tolerant_findstr(s)) for s in l)
    else:
        return '|'.join(fnmatch.translate(s) for s in l)

def get_font(size=None, facename="Consolas"):
    """Return a font"""
    font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
    font.SetFaceName(facename)
    if size:
        font.SetPointSize(int(size))
    return font

def get_study_str(study, with_num=False):
    """
    Returns the study name string. If there is no string representation,
    return the given study back.
    """
    if not study:
        return ""

    elif with_num and study in studies:
        return "{}.{}".format(study, studies[study])
    return studies.get(study, study)

def get_minutes2str(minutes_str):
    """
    Returns the last founded number in given minutes string or 0, if nothing
    is found inside.
    """
    result = find_minutes.findall(minutes_str)
    if not result:
        return 0
    else:
        return int(result[-1])  # return the last founded number

def get_neighbor_value(l, v, higher=True):
    """
    Returns the neighbor value to a list value.
    l = list or tuple
    v = current value
    higher = if True returns the higher neighbor value, else the lower one. If
             the current value doesn't exist, returns None.
    """
    down, up = None, None
    for nv in l:
        if nv > v:
            up = nv
            break
        elif nv < v:
            down = nv
    if higher:
        return up
    return down

def get_clipbrd_text():
    """Get text from clipboard"""
    try:
        data = wx.TextDataObject()
        clipboard = wx.Clipboard()
        clipboard.Open()
        clipboard.GetData(data)
        return data.GetText()
    except Exception:
        print("Couldn't get text from clipboard!")
        return ""
    finally:
        clipboard.Close()

def set_clipbrd_text(text):
    """Set text to clipboard"""
    data = wx.TextDataObject(text)
    try:
        clipboard = wx.Clipboard()
        clipboard.Open()
        clipboard.SetData(data)
        clipboard.Flush()
    except Exception:
        print("Couldn't set text to clipboard!")
    finally:
        clipboard.Close()

def conv_pydt2wxdt(pydt):
    """Converts a datetime.datetime object in a wx.DateTime object"""
    tt = pydt.timetuple()  # time.struct_time
    wxdt = wx.DateTime()
    wxdt.Set(tt[2], tt[1]-1, tt[0], *tt[3:6])
    return wxdt

def conv_wxdt2pydt(wxdt, hour=None, minute=None, second=None):
    """
    Converts a wx.DateTime object in a datetime.datetime object according to
    the given values
    """
    if hour is None:
        hour = wxdt.GetHour()
    if minute is None:
        minute = wxdt.GetMinute()
    if second is None:
        second = wxdt.GetSecond()
    tt = (wxdt.GetYear(), wxdt.GetMonth()+1, wxdt.GetDay(), hour, minute, second,
        wxdt.GetWeekDay()-1, wxdt.GetDayOfYear(), -1)  # time.struct_time
    pydt = datetime.datetime.fromtimestamp(time.mktime(tt))
    return pydt

def conv_dt(dt_or_date, hour=0, minute=0, second=0):
    """
    Converts the given datetime.date or datetime.datetime object into a
    datetime.datetime object according the given values.
    """
    return datetime.datetime(dt_or_date.year, dt_or_date.month, dt_or_date.day,
        hour, minute, second)

def add_month2dt(dt_or_date, months, day=None):
    """
    Add a number of months to a given datetime.date or datetime.datetime
    object and returns the new built object. If day is also given and not None
    this day is set to the new object.
    """
    year, month = dt_or_date.year, dt_or_date.month + months
    while month > 12:
        month -= 12
        year += 1
    if day is None:
        day = dt_or_date.day
    return dt_or_date.replace(year, month, day)

def update_history(items, item, maxlenght=30, pos=0):
    """
    Updates a list-like history buffer. The new item is inserting or moving -
    if it exists - at the given position. The history will be shorten to the
    max length parameter.
    items = current history buffer (list object)
    item = the new item
    maxlength = maximal lenght of history
    pos = the inserting position
    """
    if item in items:
        items.remove(item)
    items.insert(pos, item)
    del items[maxlenght:]

def remove_path(path, pattern=None, silent=True):
    """
    Removes the given file or directory.
    path = file or directory path
    pattern = if given, use glob.glob for find matching files or directories.
              More pattern can be separated with a vertical bar (|)
    silent = if True, do removing in silent mode (without error raising)
    """
    if pattern:
        paths = []
        for pat in pattern.split("|"):
            paths.extend(glob.glob(path+os.sep+pat))
    else:
        paths = [path]
    for path in paths:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=silent)
        elif os.path.isfile(path):
            if silent:
                try:
                    os.remove(path)
                except Exception:
                    pass
            else:
                os.remove(path)

def is_equal(obj1, obj2, _memo=None):
    """
    Returns True if obj1 is equal to obj2. This method compares recursively in
    python tuple, list, dict, set and class.__dict__.
    _memo = only used internally for avoiding endless recursions, because
            of later references to the same object or references to themselve.
    """
    if _memo is None:
        _memo = set()
    cmpobj = (id(obj1), id(obj2))
    if cmpobj in _memo:
        return True
    _memo.add(cmpobj)

    if not isinstance(obj1, type(obj2)):
        return False
    elif obj1 is None:
        return True
    elif isinstance(obj1, (tuple, list)):
        if len(obj1) != len(obj2):
            return False
        for i, v in enumerate(obj1):
            if not is_equal(v, obj2[i], _memo):
                return False
    elif isinstance(obj1, dict):
        if len(obj1) != len(obj2):
            return False
        for k in obj1:
            if k not in obj2 or not is_equal(obj1[k], obj2[k], _memo):
                return False
    elif isinstance(obj1, set):
        if len(obj1) != len(obj2):
            return False
        return is_equal(sorted(obj1), sorted(obj2), _memo)
    elif hasattr(obj1, "__dict__"):
        return is_equal(obj1.__dict__, obj2.__dict__, _memo)
    else:
        return obj1 == obj2
    return True

def flatten(nested_elem):
    """Return a nested list/tuple/set as a one single flatten list"""
    l = []
    for elem in nested_elem:
        if isinstance(elem, (list, tuple, set)):
            l.extend(flatten(elem))
        else:
            l.append(elem)
    return l

_escape_map = {ord('&'): '&amp;', ord('<'): '&lt;', ord('>'): '&gt;'}
def escape_html(s, additional_map={}):
    """
    Returns a clean and save html string; replace '&<>'-chars
    additional_map = a additional_mapping extending the standard map
    """
    mapping = _escape_map
    if additional_map:
        mapping = _escape_map.copy()
        mapping.update(additional_map)
    return s.translate(mapping)

def validname(name, split=False, lowercase=False):
    """
    Returns the given name as valid name, replacing multiple spaces with
    single one and removing leading and trailing spaces.
    split = if is True, split the name at the first space in two components
            and returns it
    lowercase = if is True, make the name lowercase
    """
    name = re.sub(" +", " ", name.strip())
    if lowercase:
        name = name.lower()
    if split:
        if " " in name:
            return name.split(" ", 1)
        return name, ""
    return name

def joinname(names, sep=" "):
    """
    Returns a valid fullname and join all given names correctly
    names = a tuple or list of names to be joined
    sep = a string of separators. Each sign will operate as a separator
    """
    return sep.join(names).strip()

def splitname(name, sep=" "):
    """
    Returns a list of splited names. Emtpy or double names will be remove, as
    well as removing leading and trailing spaces of separated parts.
    name = the full name string
    sep = a string of separators. Each sign will operate as a separator
    """
    names = []
    for n in re.split("[%s]" % sep, name):
        n = n.strip()
        if n and n not in names:
            names.append(n)
    return names

def abbrevname(name, exclude=set(), cutter=".", min_length=1):
    """
    Returns a abbreviated name. It abbreviates each single word of name and
    returns the shortest possible name.
    name = the name string
    exclude = a set or list of names that should be exclude as abbreviation
    cutter = a string used as cutter
    min_length = the minimal abbreviation length
    """
    if not name:
        return name

    # generator function: produce list-like levels that represents the
    # increasing char positions towards a list of words
    # e.g [1,1,1], [2,1,1], [1,2,1], [1,1,2], [2,2,1], [2,2,2], [3,1,1] ...
    def _gen_levels(start, end, levellength):
        level = [start] * levellength
        pos = lastpos = maxpos = levellength-1
        while start < end:
            if lastpos == maxpos:
                pos = lastpos = 0
                level[pos] = start
                start += 1
            elif pos > maxpos:
                level[-1] = start-1
                level[lastpos+1] = level[lastpos] = start
                lastpos, pos = lastpos+1, lastpos+2
                if lastpos == maxpos:
                    continue
            else:
                level[pos] = start
                if pos > lastpos:
                    level[pos-1] = start-1
                pos += 1
            yield level

    # split name in single words
    words = [w for w in name.split(" ") if w.rstrip()]

    # iterate over the generated levels
    for level in _gen_levels(min_length, len(max(words, key=len))+1, len(words)):
        awords = []  # save abbreviated words temporary

        # iterate over the words and current level char positions
        for word, charpos in zip(words, level):
            if charpos >= len(word) or word.endswith(cutter):
                # append already full word or word ends with a cutter
                awords.append(word)
            else:
                # append abbreviated word
                awords.append(word[:charpos] + cutter)

        # build complete name and check it to exclude; if there is no match,
        # return this new, none-existing abbreviation
        abbrev = " ".join(awords)
        if abbrev not in exclude:
            return abbrev

    return name

def uts(obj, form, *args):
    """
    Returns a time string representation of the given time like object.
    That object have to support a '.strftime' method.
    obj = the time like object
    form = the time like format
    args = further arguments, e.g. possible for 'time.strftime'
    """
    if not obj:
        return ""
    return obj.strftime(form, *args)

def iso2dt(dt_iso_string, seps="-T:."):
    """Return the given iso-format string as datetime.datetime object"""
    args = map(int, re.split("[{}]".format(seps), dt_iso_string))
    return datetime.datetime(*args)

def tol_sorted(items, reverse=False):
    """
    Return a sorted list, that items can be a mix of numbers and strings or
    tuples/lists of numbers and strings. If an item is a tuple only the first
    index of it is used for sorting.
    Numbers are always prioritized before strings.
    """
    def _sort(x):
        if isinstance(x, (int, float)):
            return [x,]
        elif isinstance(x, (tuple, list)):
            if x:
                return _sort(x[0])
            return [0]
        else:
            return [sys.maxsize, x]

    return sorted(items, key=_sort, reverse=reverse)

#=============================================================================#

if __name__ == "__main__":
    pass

