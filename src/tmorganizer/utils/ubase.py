# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Stores common base utilities for this package.
"""

import datetime
import fnmatch
import getpass
import glob
import logging
import os
import re
import shutil
import socket
import time
import uuid

import ablib.cfgfile
import ablib.ospath
import ablib.pkginfo
import psutil
import wx

from tmorganizer import PKG_INFO, conf

logger = logging.getLogger(__name__)

# ============================================================================ #
# Options handling


def load_options(fname, default, version):
    opt = ablib.cfgfile.CfgFile(fname, PKG_INFO["title"])
    opt.load(default, sort=True)
    # opt.reset(default, "dimensions", "perspective")

    # Set the application Id if it not already exists
    if not opt["appId"]:
        opt["appId"] = str(get_uuid())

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
            remove_path(conf.APPDIR, "backup")
            remove_path(conf.TEMPLDIR, "user")
            remove_path(conf.TEMPLDIR, "default")
            remove_path(conf.CONFIGDIR, "language")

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
# Identities


def get_uuid():
    """Returns a uuid"""
    return uuid.uuid4()


def get_appid(default=None):
    """Return the current registered tmorganizer appid"""
    return conf.opt.get("appId") or default or _("Unknown")


def get_user(default=None):
    """Return the current registered tmorganizer user"""
    return conf.opt.get("user") or default or _("Unknown")


def get_pc_user():
    """Return the 'login name' of the pc-user"""
    try:
        return getpass.getuser()
    except Exception:
        return ""


# ============================================================================ #
# Markup operations


_escape_map = {ord("&"): "&amp;", ord("<"): "&lt;", ord(">"): "&gt;"}


def escape_html(s, additional_map={}):
    """
    Returns a clean and save html string; replace '&<>' chars
    additional_map = a additional_mapping extending the standard map
    """
    mapping = _escape_map
    if additional_map:
        mapping = _escape_map.copy()
        mapping.update(additional_map)
    return s.translate(mapping)


# ============================================================================ #
# Web operations


def is_web_accessible(host, port=80, timeout=3):
    """Return True if the given host and port is currently accessible"""
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        return True
    except Exception:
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
    Return True if the given path is a cloud synchronized directory and if this
    option is activated. Otherwise False is returned. The result depends on the
    current application settings.
    """
    if not conf.opt["general/cloudCheck"]:
        return False
    return get_cloud_dir_match(path)[0] is not None


def is_cloud_app_running(appname):
    """
    Return True if the given ``appname`` is running as process. The ``appname``
    name can contain shell-style wildcards.
    """
    _fnmatch = fnmatch.fnmatch if os.name == "nt" else fnmatch.fnmatchcase
    for p in psutil.process_iter(["name"]):
        procname = p.info["name"]
        if _fnmatch(procname, appname):
            return True
    return False


def get_cloud_dir_match(path):
    """
    Return a tuple of (cloud_dir_pattern, cloud_app_name) corresponding to the
    first match of the specified cloud_dir_patterns (which are specify cloud
    synchronized directories) against the given path. Otherwise (None, None) is
    returned. The result depends on the current application settings.
    """
    _fnmatch = fnmatch.fnmatch if os.name == "nt" else fnmatch.fnmatchcase
    for line in conf.opt["general/cloudDirs"]:
        cloud_dir_pattern, sep, driver = line.partition("|")
        if _fnmatch(path, cloud_dir_pattern):
            return cloud_dir_pattern, driver
    return None, None


def get_web_url_lang_domain(page=""):
    """
    Return the tmorganizer web url for the current language.
    page = a specific page on the domain
    """
    lang = conf.transl.language
    domain = "en"
    if lang in ("de",):
        domain = lang
    if page:
        return "{}/{}/{}".format(conf.WEB_URL, domain, page)
    return "{}/{}".format(conf.WEB_URL, domain)


# ============================================================================ #
# Path operations


def get_abs_dir(path, cwd=None):
    """
    Return an absolut path from relativ path to cwd (special environment
    variables are accepted)
    path = the relative path
    cwd = the wanted current working directory
    """
    if cwd is None:
        cwd = str(conf.APPDIR)
    if os.name == "nt":
        joinpath = os.path.join(
            os.path.expandvars(cwd.rstrip(r"\/")),
            os.path.expandvars(path.lstrip(r"\/")),
        )
    else:
        joinpath = os.path.join(
            os.path.expandvars(cwd.rstrip("/")), os.path.expandvars(path)
        )
    return os.path.normpath(joinpath)


def get_user_config_dir():
    """Return the user config directory"""
    path = ablib.ospath.user_config_dir(
        PKG_INFO["name"], PKG_INFO["brand"], True
    )
    curversion = ablib.pkginfo.Version(PKG_INFO["version"])
    if curversion.is_pre:
        path += "-beta"
    return path


def get_files2dir(path, sublevel=0, pattern=None):
    """
    Return a list of files in given directory (special environment
    variables are accepted in dirname)
    path = the directory path
    sublevel = the sub levels for researching
    pattern = regular expression as file filter or None
    """
    absdir = get_abs_dir(path)
    if os.path.exists(absdir):
        files = []
        for name in os.listdir(absdir):
            subpath = os.path.join(absdir, name)
            if sublevel > 0 and os.path.isdir(subpath):
                for sname in get_files2dir(subpath, sublevel - 1, pattern):
                    files.append(os.path.join(name, sname))
            elif os.path.isfile(subpath):
                if pattern is None or re.match(pattern, name, re.I | re.A):
                    files.append(name)

        return (
            sublevel
            and files
            or sorted(files, key=lambda x: os.path.splitext(x.lower())[::-1])
        )
    else:
        return []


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
            paths.extend(glob.glob(os.path.join(path, pat)))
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


# ============================================================================ #
# Clipboard operations


def get_clipbrd_text():
    """Get text from clipboard"""
    try:
        data = wx.TextDataObject()
        clipboard = wx.TheClipboard
        clipboard.Open()
        clipboard.GetData(data)
        return data.GetText()
    except Exception:
        logger.warning("Couldn't get text from clipboard!")
        return ""
    finally:
        clipboard.Close()


def set_clipbrd_text(text):
    """Set text to clipboard"""
    data = wx.TextDataObject(text)
    try:
        clipboard = wx.TheClipboard
        clipboard.Open()
        clipboard.SetData(data)
        clipboard.Flush()
    except Exception:
        logger.warning("Couldn't set text to clipboard!")
    finally:
        clipboard.Close()


# ============================================================================ #
# String operations


def get_tolerant_findstr(findstr):
    """
    Make the given fnmatch string more tolerant, when required. It embeds the
    findstr in two ``*`` if that is not already the case."""
    if findstr:
        if not fnmatch.fnmatch(findstr, "*[[?*]*"):
            return "*" + findstr + "*"
    return findstr


def get_enhanced_findstr(findstr, tolerant=True):
    """
    Return the given multi fnmatch string (can be separated with '|') as one
    complete regex pattern.
    tolerant = if True, make it more tolerant (embedded in ``*``), if needed.
    """
    parts = findstr.split("|")
    if tolerant:
        return "|".join(
            fnmatch.translate(get_tolerant_findstr(s)) for s in parts
        )
    else:
        return "|".join(fnmatch.translate(s) for s in parts)


def get_minutes2str(minutes_str):
    """
    Returns the last founded number in given minutes string or 0, if nothing
    is found inside.
    """
    result = conf.FIND_MINUTES.findall(minutes_str)
    if not result:
        return 0
    else:
        return int(result[-1])  # return the last founded number


# ============================================================================ #
# Name manipulations


def validname(name, split=False, lowercase=False):
    """
    Returns the given name as valid name, replacing multiple spaces with
    single one and removing leading and trailing spaces.
    split = if True, split the name at the first space in two components
            and returns it
    lowercase = if True, make the name lowercase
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
    Returns a valid fullname and join all given names correctly.
    names = a tuple or list of names to be joined
    sep = a string of separators. Each char will operate as a separator
    """
    return sep.join(names).strip()


def dispname(name, sep=" "):
    """
    Returns a valid full display name and join all given names correctly. The
    displayed format depends to the chosen name format in the application
    settings, either as (familyname, firstname) or (firstname, familyname).
    name = the name tuple in form of (familyname, firstname
    sep = a string of separators. Each char will operate as a separator
    """
    if not conf.opt["display/familyNameFirst"]:
        name = (name[1], name[0])
    return joinname(name, sep)


def splitname(name, sep=" "):
    """
    Returns a list of splitted names. Empty or double names will be remove, as
    well as removing leading and trailing spaces of separated parts.
    name = the full name string
    sep = a string of separators. Each char will operate as a separator
    """
    names = []
    for n in re.split("[{}]".format(sep), name):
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

    # Generator function: produce list-like levels that represents the
    # increasing char positions towards a list of words
    # e.g [1,1,1], [2,1,1], [1,2,1], [1,1,2], [2,2,1], [2,2,2], [3,1,1] ...
    def _gen_levels(start, end, levellength):
        level = [start] * levellength
        pos = lastpos = maxpos = levellength - 1
        while start < end:
            if lastpos == maxpos:
                pos = lastpos = 0
                level[pos] = start
                start += 1
            elif pos > maxpos:
                level[-1] = start - 1
                level[lastpos + 1] = level[lastpos] = start
                lastpos, pos = lastpos + 1, lastpos + 2
                if lastpos == maxpos:
                    continue
            else:
                level[pos] = start
                if pos > lastpos:
                    level[pos - 1] = start - 1
                pos += 1
            yield level

    # Split name in single words
    words = [w for w in name.split(" ") if w.rstrip()]

    # Iterate over the generated levels
    for level in _gen_levels(
        min_length, len(max(words, key=len)) + 1, len(words)
    ):
        awords = []  # save abbreviated words temporary

        # Iterate over the words and current level char positions
        for word, charpos in zip(words, level):
            if charpos >= len(word) or word.endswith(cutter):
                # Append already full word or word ends with a cutter
                awords.append(word)
            else:
                # Append abbreviated word
                awords.append(word[:charpos] + cutter)

        # Build complete name and check it to exclude; if there is no match,
        # return this new, none-existing abbreviation
        abbrev = " ".join(awords)
        if abbrev not in exclude:
            return abbrev

    return name


# ============================================================================ #
# Date and time operations


def uts(obj, form, *args):
    """
    Returns a time string representation of the given time like object. That
    object have to support a '.strftime' method. If a 'wx.DateTime' object was
    given it is converted to a 'datetime.datetime' object before.
    obj = the time like object
    form = the time like format
    args = further arguments, e.g. possible for 'time.strftime'
    """
    if not obj:
        return ""
    elif isinstance(obj, wx.DateTime):
        obj = conv_wxdt2pydt(obj)
    return obj.strftime(form, *args)


def iso2dt(dt_iso_string, seps="-T:."):
    """Return the given iso-format string as datetime.datetime object"""
    args = map(int, re.split("[{}]".format(seps), dt_iso_string))
    return datetime.datetime(*args)


def conv_pydt2wxdt(pydt):
    """
    Converts a datetime.datetime or datetime.date object in a wx.DateTime
    object.
    """
    tt = pydt.timetuple()  # time.struct_time
    wxdt = wx.DateTime()
    wxdt.Set(tt[2], tt[1] - 1, tt[0], *tt[3:6])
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

    # Build a time.struct_time tuple
    tt = (
        wxdt.GetYear(),
        wxdt.GetMonth() + 1,
        wxdt.GetDay(),
        hour,
        minute,
        second,
        wxdt.GetWeekDay() - 1,
        wxdt.GetDayOfYear(),
        -1,
    )
    pydt = datetime.datetime.fromtimestamp(time.mktime(tt))
    return pydt


def conv_dt(dt_or_date, hour=0, minute=0, second=0):
    """
    Converts the given datetime.date or datetime.datetime object into a
    datetime.datetime object according the given values.
    """
    return datetime.datetime(
        dt_or_date.year, dt_or_date.month, dt_or_date.day, hour, minute, second
    )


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


# ============================================================================ #
# Object checker and manipulators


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
    flatten_list = []
    for elem in nested_elem:
        if isinstance(elem, (list, tuple, set)):
            flatten_list.extend(flatten(elem))
        else:
            flatten_list.append(elem)
    return flatten_list


def tol_sorted(items, reverse=False):
    """
    Return a sorted list, that items can be a mix of numbers and strings or
    tuples/lists of numbers and strings. If an item is a tuple only the first
    index of it is used for sorting.
    Numbers are always prioritized before strings.
    """

    def _sort(x):
        if isinstance(x, (int, float)):
            return [
                x,
            ]
        elif isinstance(x, (tuple, list)):
            if x:
                return _sort(x[0])
            return [0]
        else:
            return [float("inf"), x]

    return sorted(items, key=_sort, reverse=reverse)


def get_neighbor_value(elements, v, higher=True):
    """
    Returns the neighbor value to a list value.
    elements = list or tuple
    v = current value
    higher = if True returns the higher neighbor value, else the lower one. If
             the current value doesn't exist, returns None.
    """
    down, up = None, None
    for nv in elements:
        if nv > v:
            up = nv
            break
        elif nv < v:
            down = nv
    if higher:
        return up
    return down


# ============================================================================ #
# Mixed other operations


def get_fd_wildcards(*ids):
    """Return the given id's as a wx.FileDialog wildcard string"""
    s = ""
    for i in ids:
        s += conf.WILDCARDS[i] + "|"
    return s.rstrip("|")


def get_font(size=0, face_name=None):
    """Return a default font"""
    sysfont = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
    font = wx.Font(sysfont)
    if size:
        font.SetPointSize(size)
    if face_name:
        font.SetFaceName(face_name)
    return font


def get_mono_font(size=0):
    """Return a default monospace font"""
    return get_font(size, "Consolas")


def update_history(items, item, length=30, pos=0, normcase=False):
    """
    Updates a list-like history buffer. The new item is inserting or moving -
    if it exists - at the given position. The history will be shorten to the
    max length parameter.
    items = current history buffer (list object)
    item = the new item
    length = maximal length of history
    pos = the inserting position
    normcase = if True it assumed a path name and process it in normed case
    """
    if item in items:
        items.remove(item)
    items.insert(pos, item)

    if normcase:
        checked = set()
        for item in items:
            item_normed = os.path.normcase(item)
            if item_normed not in checked:
                checked.add(item_normed)
            else:
                items.remove(item)

    del items[length:]


def set_combo_box_items(cmb, items, sel=None, bmp=None):
    """
    Initialize and fill a combobox according the given parameter.
    cmb = the combobox widget
    items = a list of strings
    sel = the selection (int or string)
    bmp = the bitmap (a single bitmap or a list of bitmaps with the same
          length as items)
    """
    cmb.Freeze()
    if sel is None:
        sel = cmb.GetSelection()
    cmb.Clear()
    if bmp:
        if isinstance(bmp, list):
            for item, b in zip(items, bmp):
                cmb.Append(item, b)
        else:
            for item in items:
                cmb.Append(item, bmp)
    else:
        cmb.SetItems(items)
    if isinstance(sel, int):
        cmb.Select(sel)
    else:
        cmb.SetStringSelection(sel)
    cmb.Thaw()


def open_docu_path(subpath):
    """Open the given ``subpath`` within the html documentation of the current
    language if available, and as fallback 'English'. It will search for html
    documentation on all allowed locations, below the 'doc' directory and in the
    correct order to prioritize the current language.
    """
    htmlfile = None
    for lang in (f"html-{conf.transl.language}", "html", ""):
        path = os.path.join(conf.DOC_DIR, lang, subpath)
        if os.path.exists(path):
            htmlfile = path
            break

    if not htmlfile:
        dlg = wx.MessageDialog(
            None,
            _("No help manual found!"),
            _("Information"),
            wx.OK | wx.ICON_INFORMATION,
        )
        dlg.ShowModal()
        return

    ablib.ospath.open_default_webbrowser(f"file:///{htmlfile}")
