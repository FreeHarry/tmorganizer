# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Stores global environment options, settings, variables and constants.
"""

import calendar
import datetime
import os
import re
import shutil
import sys
import uuid
from pathlib import Path

import ablib.cfgfile
import ablib.logkit
import ablib.ospath
import ablib.pkginfo
import ablib.ui.dim
import wx
import wx.dataview
import wx.html
from ablib.g11n import Translation
from ablib.ui import theme
from wx.lib import scrolledpanel as scrollPanel

from tmorganizer import PKG_INFO

# The color definitions like {name: (light theme, dark theme)}. Instead of a
# rgb value a system color id can be given.
COLORS = {
    "FG_COLOR_DEFAULT": (wx.SYS_COLOUR_LISTBOXTEXT, wx.SYS_COLOUR_LISTBOXTEXT),
    "FG_COLOR_BLOCKED": ((190, 190, 190), (110, 110, 110)),
    "FG_COLOR_PASSIVE": ((105, 105, 105), (160, 160, 160)),
    "FG_COLOR_NODATA": ((80, 80, 80), (185, 185, 185)),
    "FG_COLOR_FUTURE": ((50, 93, 129), (133, 186, 230)),
    "FG_COLOR_PAST": ((128, 128, 128), (145, 145, 145)),
    "FG_COLOR_INVALID": ((255, 0, 0), (255, 115, 115)),
    "FG_COLOR_STD": ((0, 89, 179), (110, 175, 245)),
    "FG_COLOR_IMPORTANT": ((255, 0, 0), (255, 115, 115)),
    "FG_COLOR_FNODE": ((112, 77, 67), (214, 170, 155)),
    "FG_COLOR_TITLE": ((0, 0, 205), (130, 170, 255)),
    "FG_COLOR_SPEC_VAL": ((32, 96, 59), (125, 205, 160)),
    "FG_COLOR_DISABLED": ((128, 128, 128), (145, 145, 145)),
    "BG_COLOR_MULTI_VALUES": ((255, 206, 157), (112, 72, 32)),
    "BG_COLOR_WINDOW": (wx.SYS_COLOUR_WINDOW, wx.SYS_COLOUR_WINDOW),
    "BG_COLOR_MEETING": ((224, 224, 224), (72, 72, 72)),
    # Drag window
    "FG_COLOR_DRAG": ((0, 0, 0), (240, 240, 240)),
    "BG_COLOR_DRAG": ((255, 255, 225), (48, 48, 48)),
    # Cells of the student import dialog
    "FG_COLOR_CELL": ((0, 0, 0), (255, 255, 255)),
    "FG_COLOR_CELL_CHANGED": ((0, 0, 255), (150, 190, 255)),
    "FG_COLOR_CELL_IGNORE": ((128, 128, 128), (150, 150, 150)),
    "BG_COLOR_CELL_ALLOCATE": ((205, 170, 125), (112, 80, 40)),
    "BG_COLOR_CELL_REPLACE": ((255, 222, 124), (110, 88, 0)),
    "BG_COLOR_CELL_COMBINE": ((127, 255, 212), (0, 92, 70)),
    "BG_COLOR_CELL_IGNORE": ((255, 255, 255), (45, 45, 45)),
    "BG_COLOR_CELL_SELECTION": ((230, 230, 250), (75, 75, 115)),
}
theme.add_colors(COLORS)

# ============================================================================ #
# Bootstrap functions


def get_user_config_dir():
    """Return the user config directory"""
    path = ablib.ospath.user_config_dir(
        PKG_INFO["name"], PKG_INFO["brand"], True
    )
    curversion = ablib.pkginfo.Version(PKG_INFO["version"])
    if curversion.is_prerelease:
        path = path.with_name(path.name + "-beta")
    return path


def load_options(fname, default, version):
    opt = ablib.cfgfile.CfgFile(fname, PKG_INFO["title"])
    opt.load(default, sort=True)
    # opt.reset(default, "dimensions", "perspective")

    # Set the application Id if it not already exists
    if not opt["appId"]:
        opt["appId"] = str(uuid.uuid4())

    # Update options if saved version is outdated
    curversion = ablib.pkginfo.Version(version)
    savedversion = ablib.pkginfo.Version(opt.get("version") or version)
    if curversion != savedversion:
        if savedversion < ablib.pkginfo.Version("1.6"):
            opt.reset(default)

        if savedversion < ablib.pkginfo.Version("1.7"):
            old2new_names = {  # options were renamed in this version!
                "slist/showInactvUser": "slist/showAllStudents",
                "print/pdfToPath": "print/openSaveDlg",
            }
            opt.rename(old2new_names)
            opt.reset(default, "print/userTempDir", "print/convCmd")

            # Remove old dirs and files
            for path in (
                Path(APPDIR, "backup"),
                TEMPLDIR / "user",
                TEMPLDIR / "default",
                CONFIGDIR / "language",
            ):
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    path.unlink(missing_ok=True)

        if savedversion < ablib.pkginfo.Version("2.0b1"):
            old2new_names = {  # options were renamed in this version!
                "general/showNotesAtOpen": "props/showNotesAtOpen",
            }
            opt.rename(old2new_names)
            opt.reset(
                default,
                "dimensions",
                "email/notifyMsg",
                "alist/sgroupsSel",
                "alist/atypesSel",
            )
            opt["lastFile"] = opt["lastFile"][1]

        if savedversion < ablib.pkginfo.Version("2.5"):
            opt.reset(default, "perspective")

        if savedversion < ablib.pkginfo.Version("2.7.2"):
            opt.reset(default, "general/cloudDirs")

        if savedversion < ablib.pkginfo.Version("2.7.4"):
            opt.reset(default, "print/outputPaths")

    # Tidy orphaned options; do it if all modifications/adaptions done
    opt.tidy(default)
    opt["version"] = str(curversion)
    return opt


# ============================================================================ #

# Default paths
APPDIR = PKG_INFO["initdir"]
CONFIGDIR = Path(APPDIR, "config")
CONFIGDIR_USER = get_user_config_dir()
CONFIGFILE = CONFIGDIR_USER / "options.cfg"
TEMPLDIR = Path(APPDIR, "templates")
TEMPLDIR_USER = CONFIGDIR_USER / "templates"

EMAIL_LOGFILE = CONFIGDIR_USER / "email-notification.log"
LICENSEFILE = Path(PKG_INFO["projdir"], "LICENSE.txt")
CHANGELOGFILE = Path(PKG_INFO["projdir"], "CHANGELOG.md")
APPICON = Path(APPDIR, "resources", "app.ico")
UPDICON = Path(APPDIR, "resources", "update.ico")
if hasattr(sys, "frozen"):
    DOC_DIR = Path(APPDIR, "docs")
else:
    DOC_DIR = Path(PKG_INFO["projdir"], "docs", "build")

# Build user config and template directories
for path in [CONFIGDIR_USER, TEMPLDIR_USER]:
    path.mkdir(parents=True, exist_ok=True)

# Create logging base configuration
ablib.logkit.init_logging(sys.stdout)

# Language, locale and translation settings
LOCALEDIR = Path(APPDIR, "locale")
LANGFILE = CONFIGDIR_USER / "language"
transl = Translation(LANGFILE, LOCALEDIR, PKG_INFO["name"])
transl.init_translation()

# ============================================================================ #


def get_msg_scheme(name):
    """Return a message scheme from the given name"""
    lang = transl.language
    path = Path(CONFIGDIR, "schemes", lang, name)
    if not lang or not path.exists():
        path = Path(CONFIGDIR, "schemes", "en", name)
    return path.read_text(encoding="utf-8").strip()


# Load message schemes (in current initialized language if possible)
NOTIFY_MSG_HTML = get_msg_scheme(r"notification.html")
NOTIFY_ICS_DESC = get_msg_scheme(r"notification_ics_desc.txt")
DETAILS_N_TEMPLATE = get_msg_scheme(r"details_node.html")
DETAILS_N_TEMPLATE_WITH_BLOCKER = get_msg_scheme(
    r"details_node_with_blocker.html"
)
DETAILS_S_TEMPLATE = get_msg_scheme(r"details_student.html")
DETAILS_S_TEMPLATE_2 = get_msg_scheme(r"details_student2.html")
PROJECT_INFO_TEMPLATE = get_msg_scheme(r"project_info.html")
MMANANGER_INFO_TEMPLATE = get_msg_scheme(r"mmananger_info.html")
MULTI_ALLOCATE_INFO_TEMPLATE = get_msg_scheme(r"multi_allocate_info.html")
ABOUT_INFO_TEMPLATE = get_msg_scheme(r"about_info.html")
UPDATE_INFO_TEMPLATE = get_msg_scheme(r"update_info.html")

# Default options
OPT_DEFAULT = dict(
    [
        # Global app
        ("version", None),
        ("user", None),
        ("appId", None),
        ("dimensions", {}),
        ("perspective", [3, ""]),
        ("lastUpdCheck", 0),
        ("newUpdAvailable", False),
        ("lastDir", "data"),
        ("lastFile", None),
        ("meetingContext", ""),
        # Global view
        ("view/showGrid", True),
        ("view/showZebra", True),
        ("view/showDetails", True),
        # Properties
        ("props/showNotesAtOpen", True),
        ("props/activeStudySrc", ""),
        # General
        ("general/autoUpdCheck", True),
        ("general/go2curWeekAtOpen", False),
        ("general/openLastFile", True),
        ("general/advScroll", False),
        ("general/cloudCheck", False),
        (
            "general/cloudDirs",
            [
                "*Dropbox*|dropbox*",
                "*Google Drive*|GoogleDriveFS.exe",
                "*OneDrive*|OneDrive.exe",
            ],
        ),
        # Display
        ("display/hideMtgTitle", False),
        ("display/indicate_exact_time", True),
        ("display/show_title_id", True),
        ("display/detailsAtDnd", True),
        ("display/familyNameFirst", True),
        ("display/foldBlckMtg", False),
        ("display/foldExpiredMtg", [False, 0]),
        ("display/scopeExtn", 90),
        ("display/theme", "system"),  # system, light or dark
        # Printing
        ("print/language", "en"),
        # Option values stay str; Path would drop the leading "./"
        ("print/userTempDir", f".{os.sep}templates"),
        ("print/convCmd", f".{os.sep}xml2pdf.cmd"),
        ("print/ignColors", False),
        ("print/openSaveDlg", False),
        ("print/showStatus", True),
        ("print/autoCloseStatus", True),
        ("print/selHistory", {}),  # {template: {prio: [[atype, ..], ..]}}
        ("print/outputPaths", {}),  # {templ_path: pdf_path, ..}
        # Allocation warnings
        ("warning/stdntInPeriod", True),
        ("warning/assistInPeriod", True),
        ("warning/familyNameToStdnt", True),
        ("warning/familyNameToAssist", True),
        ("warning/stdntAllocMsg", True),
        ("warning/assistAllocMsg", True),
        ("warning/atSwapping", False),
        ("warning/forAssigned", False),
        ("warning/atNodeDlg", False),
        ("warning/ignAllocMsgForNew", False),
        ("warning/period", 60),  # period in days
        # Mailing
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
        ("email/mailToCc", False),
        # Backup
        ("backup/dirs", [f".{os.sep}backup"]),
        ("backup/maxnum", 20),
        ("backup/atClosing", 20),
        # Schedule tree
        ("tree/swapNodeAttr", [3, 4]),
        (
            "tree/searchOpt",
            {
                "mode": 0,  # see conf.MW_SEARCH_MODES
                "matchcase": False,
                "inverse": False,
            },
        ),
        # Node list
        ("nlist/meetingContext", ""),
        (
            "nlist/searchOpt",
            {
                "mode": 0,  # see nodemanager.FILTER_MODES
                "re": False,
                "matchcase": False,
                "inverse": False,
                "showempty": True,
            },
        ),
        # Allocation list
        ("alist/sgroupsSel", {}),  # (values: 0=ignore, 1=include, 2=exclude)
        ("alist/atypesSel", {}),  # (values: 0=ignore, 1=include, 2=exclude)
        ("alist/asstypesSel", {}),  # (values: 0=ignore, 1=include, 2=exclude)
        ("alist/sgroupsLogicOp", 0),  # (values: 0=or, 1=and)
        ("alist/gender", 0),  # (values: 0=all, 1=males, 2=females)
        ("alist/studentMode", 0),  # (values: 0=actives, 1=passives)
        ("alist/studentScope", 0),  # (values: 0=all, 1=intern, 2=extern)
        # Allocation dialog
        ("adlg/warnMode", 2),  # (values: 0=None, 1=passive, 2=active)
        # Student list
        ("slist/showAllStudents", True),
        ("slist/studentScope", 0),  # (values: 0=all, 1=intern, 2=extern)
        # Blocker manager
        ("blist/showExpired", True),
        # Name-Edit dialog
        ("nedlg/studentScope", 0),  # (values: 0=all, 1=intern, 2=extern)
        # Topic dialog
        ("tdlg/meetingContext", ""),
        ("tdlg/categorySel", ""),
    ]
)

# ============================================================================ #

# Set current options
opt = load_options(CONFIGFILE, OPT_DEFAULT, PKG_INFO["version"])
opt["dimensions"] = ablib.ui.dim.Dimension(opt["dimensions"])  # initialize it

# Active project; will be set later after a projectfile is loaded
p = None


def set_activ_project(project):
    global p
    p = project


# ============================================================================ #

# Web access and Email url's
WEB_URL = "https://www.tmorganizer.4hy.de"
WEB_VERSION_CHECK_URL = f"{WEB_URL}/builds/latestversion"
WEB_DOWNLOAD_PATTERN = f"{WEB_URL}/builds/tmorganizer-{{version}}-setup-x64.exe"
SUPPORT_EMAIL = "support@tmorganizer.4hy.de"

# Wxpython specific
MAX_COL_WIDTH = 250  # in dialog units
EXT_SCROLLING_WINS = (
    wx.ListCtrl,
    wx.CheckListBox,
    wx.dataview.DataViewCtrl,
    wx.html.HtmlWindow,
    scrollPanel.ScrolledPanel,
)

# Wildcard settings for file choosers
WILDCARDS = {
    "ALL": _("All files") + " (*)|*",
    "CSV": _("Csv file") + " (*.csv)|*.csv",
    "EPUB": _("Epub file") + " (*.epub)|*.epub",
    "GOOGLE_CSV": _("Google Csv file") + " (*.csv)|*.csv",
    "HTM": _("Html file") + " (*.htm;*.html)|*.htm;*.html",
    "OUTLOOK_CSV": _("Outlook Csv file") + " (*.csv)|*.csv",
    "PDF": _("Pdf file") + " (*.pdf)|*.pdf",
    "TMO": _("{app} file").format(app=PKG_INFO["title"]) + " (*.tmo)|*.tmo",
    "TXT": _("Text file") + " (*.txt)|*.txt",
    "VCF": _("vCard file") + " (*.vcf)|*.vcf",
}

# Standard print templates (file names and gui names)
STD_TEMPLATES = [  # related to the path => TEMPLDIR
    (r"uni-tree-a4.xsl", _("UNI Tree A4")),
    (r"uni-list-a4.xsl", _("UNI List A4")),
    (r"lmm-assignment-a6.xsl", _("LMM Assignment sheet A6")),
    (
        r"lmm-assignment-extended-a6.xsl",
        _("LMM Assignment sheet A6 (extended)"),
    ),
    (r"lmm-agenda-a4.xsl", _("LMM Agenda A4")),
    (r"lmm-program-a4.xsl", _("LMM Program A4")),
    (r"wm-a4.xsl", _("Weekend Meeting A4")),
]

# Search modes in the main window search engine
MW_SEARCH_MODES = {
    0: _("Search in all"),
    1: _("Search in open"),
    2: _("Search until end"),
}

# ============================================================================ #

# Default date formats and ranges
DATE_FORM_STD = "%x"
TIME_FORM_STD = "%X"
TIME_FORM_HM = "%H:%M"
DT_FORM_STD_LONG = "%a, %x %X"
DT_FORM_NODE = "%a, %x %H:%M"
DT_FORM_MEETING = "%a, %d-%b-%Y %H:%M"

DAYNAMES = list(calendar.day_name)
DAYABBR = list(calendar.day_abbr)

EPOCHE_DATE = datetime.datetime.fromtimestamp(0, tz=datetime.UTC)
MIN_DATE = datetime.datetime(2016, 1, 4)  # first day of first full week
MAX_DATE = datetime.datetime(2099, 12, 31, 23, 59, 59)
MIN_OUT_DATE = MIN_DATE - datetime.timedelta(seconds=1)
MAX_OUT_DATE = MAX_DATE + datetime.timedelta(seconds=1)


# Default colors like 'FG_COLOR_TITLE' or 'BG_COLOR_MEETING'. They are resolved
# dynamically, because they depend on the current system theme.
def __getattr__(name):
    if name in theme.COLORS:
        return theme.get_color(name)
    raise AttributeError(
        "module {!r} has no attribute {!r}".format(__name__, name)
    )


# Some default special unicode symbols
SYM_BULLET = "•"  # \u2022
SYM_CHECKMARK = "✔"  # \u2714
SYM_LINESEP = "↩"  # \u21a9  ... Alternatives: ↩ ⮐ ⮒ ␊␤ ⏎ ↵ ␍
SYM_ELLIPSIS = "…"  # \u2026
SYM_BOX = "☐"  # \u2610
SYM_BOX_CHECKED = "☑"  # \u2611
SYM_BOX_X = "☒"  # \u2612
SYM_ARROW_LEFT = "←"  # \u2190
SYM_ARROW_UP = "↑"  # \u2191
SYM_ARROW_RIGHT = "→"  # \u2192
SYM_ARROW_DOWN = "↓"  # \u2193
SYM_NOT_IN = "∌"  # \u220C
SYM_FILTER = "↣"  # \u21A3
JOKER = SYM_ELLIPSIS

# Some global used regular expressions
FIND_MINUTES = re.compile("[0-9]+")

# ============================================================================ #

# Global typ definitions (student groups, assignment types, ..)
# DONT'T DELETE OR CHANGE POSITIONS OF THIS TYPES; THEY ARE COMPLEX INTEGRATED
# INSIDE THE APPLICATION!

# Current available types of allocation warnings; see conflictdlg
CONFLICT_TYPES = {
    1: _(r"Name within the warning period"),
    2: _(r"Family name already allocated"),
    3: "{msg}",  # absence; filled dynamically
    4: "{msg}",  # allocation message; filled dynamically
}

# Standard types for assignments
# Default values are stored as integers, while User values as strings.
ASSIGNMENT_TYPES = {
    1: _("Song and Prayer"),
    2: _("Chair"),
    3: _("Public talk"),
    4: _("Discussion"),
    5: _("Questions and answers"),
    6: _("Talk"),
    7: _("Demonstration"),
    8: _("Reading"),
    9: _("Bible Reading"),
    10: _("Initial Call"),
    11: _("Return Visit"),
    12: _("Bible Study"),
    13: _("Prolog"),
    14: _("Epilog"),
    15: _("Song"),
    16: _("Conversation"),
}

# Standard types for meetings
# Default values are stored as integers, while User values as strings.
MEETING_TYPES = {
    1: _("Life and Ministry Meeting"),
}

# Standard groups for organizing students inside groups
# Default values are stored as integers, while User values as strings.
STUDENT_GROUPS = {
    1: _("Elder"),
    2: _("Ministerial servant"),
    3: _("Baptized male"),
    4: _("Baptized female"),
    5: _("Unbaptized male"),
    6: _("Unbaptized female"),
}

# Standard study allocation modes
STUDENT_MODES = {
    1: _("Active"),
    2: _("Passive"),
    3: _("Archived"),
}

# Standard types of assistants
ASSISTANT_TYPES = {
    1: _("Standard"),
    2: _("Reader"),
}

# Standard study sources
STUDY_SOURCES = {
    "be": (list(range(1, 53 + 1)), _("Ministry School (be) - 2002")),
    "th": (list(range(1, 20 + 1)), _("Teaching (th) - 2018")),
    "lmd": (list(range(1, 12 + 1)), _("Love People (lmd) - 2023")),
}
STUDY_SOURCES_LIST = list(STUDY_SOURCES.keys())

# The enumeration of possible attributes when swapping nodes/assignments
SWAP_NODE_ATTRIBUTES = [
    (_("Title"), ["title"]),
    (_("Scheme"), ["scheme"]),
    (_("Typ"), ["typ"]),
    (_("Student"), ["name", "notified"]),
    (_("Assistants"), ["assistants"]),
    (_("Study"), ["study", "study_src", "study_point"]),
    (_("Comment"), ["comment"]),
]
