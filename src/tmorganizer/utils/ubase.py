# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Stores common base utilities for this package."""

from __future__ import annotations

import contextlib
import datetime
import fnmatch
import getpass
import logging
import os
import re
import shutil
import socket
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Literal, overload

import ablib.ospath
import ablib.ui.clipboard
import psutil
import wx

from tmorganizer import conf

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator, Sequence

    import wx.adv

logger = logging.getLogger(__name__)

# ============================================================================ #
# Identities


def get_uuid() -> uuid.UUID:
    """Returns a uuid."""
    return uuid.uuid4()


def get_appid(default: str | None = None) -> str:
    """Return the current registered tmorganizer appid."""
    return conf.opt.get("appId") or default or _("Unknown")


def get_user(default: str | None = None) -> str:
    """Return the current registered tmorganizer user."""
    return conf.opt.get("user") or default or _("Unknown")


def get_pc_user() -> str:
    """Return the 'login name' of the pc-user."""
    try:
        return getpass.getuser()
    except Exception:
        return ""


# ============================================================================ #
# Markup operations


_escape_map = {ord("&"): "&amp;", ord("<"): "&lt;", ord(">"): "&gt;"}


def escape_html(s: str, additional_map: dict | None = None) -> str:
    """Returns a clean and save html string; replace '&<>' chars.

    :param additional_map: a additional_mapping extending the standard map.
    """
    if additional_map is None:
        additional_map = {}
    mapping = _escape_map
    if additional_map:
        mapping = _escape_map.copy()
        mapping.update(additional_map)
    return s.translate(mapping)


# ============================================================================ #
# Web operations


def is_web_accessible(host: str, port: int = 80, timeout: int = 3) -> bool:
    """Return True if the given host and port is currently accessible."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def is_cloud_accessible(path: str) -> bool:
    """Return True if the cloud of *path* is presumably accessible."""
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


def is_cloud_dir(path: str) -> bool:
    """Return True if *path* is a cloud synchronized directory.

    Always False, if the cloud check is off in the application settings.
    """
    if not conf.opt["general/cloudCheck"]:
        return False
    return get_cloud_dir_match(path)[0] is not None


def is_cloud_app_running(appname: str) -> bool:
    """Return True if ``appname`` (shell-style wildcards) is running."""
    _fnmatch = fnmatch.fnmatch if os.name == "nt" else fnmatch.fnmatchcase
    for p in psutil.process_iter(["name"]):
        procname = p.info["name"]
        if _fnmatch(procname, appname):
            return True
    return False


def get_cloud_dir_match(path: str) -> tuple[str, str] | tuple[None, None]:
    """Return (cloud_dir_pattern, cloud_app_name) of the first match.

    The patterns of cloud synchronized directories come from the application
    settings. Without a match (None, None) is returned.
    """
    _fnmatch = fnmatch.fnmatch if os.name == "nt" else fnmatch.fnmatchcase
    for line in conf.opt["general/cloudDirs"]:
        cloud_dir_pattern, _sep, driver = line.partition("|")
        if _fnmatch(path, cloud_dir_pattern):
            return cloud_dir_pattern, driver
    return None, None


def get_web_url_lang_domain(page: str = "") -> str:
    """Return the tmorganizer web url for the current language.

    :param page: a specific page on the domain.
    """
    lang = conf.transl.language
    domain = "en"
    if lang in ("de",):
        domain = lang
    if page:
        return f"{conf.WEB_URL}/{domain}/{page}"
    return f"{conf.WEB_URL}/{domain}"


# ============================================================================ #
# Path operations


def get_abs_dir(path: str, cwd: Path | None = None) -> str:
    """Return *path* made absolute to *cwd*; environment variables expand.

    :param path: the relative path.
    :param cwd: the wanted current working directory.
    """
    base = str(conf.APPDIR if cwd is None else cwd)
    if os.name == "nt":
        joinpath = Path(
            os.path.expandvars(base.rstrip(r"\/")),
            os.path.expandvars(path.lstrip(r"\/")),
        )
    else:
        joinpath = Path(
            os.path.expandvars(base.rstrip("/")), os.path.expandvars(path)
        )
    return os.path.normpath(joinpath)


def get_files2dir(
    path: str, sublevel: int = 0, pattern: str | None = None
) -> list[str]:
    """Return the files in a directory; environment variables expand.

    :param path: the directory path.
    :param sublevel: the sub levels for researching.
    :param pattern: regular expression as file filter or None.
    """
    absdir = Path(get_abs_dir(path))
    if absdir.exists():
        files = []
        for subpath in absdir.iterdir():
            name = subpath.name
            if sublevel > 0 and subpath.is_dir():
                for sname in get_files2dir(str(subpath), sublevel - 1, pattern):
                    files.append(str(Path(name, sname)))
            elif subpath.is_file() and (
                pattern is None or re.match(pattern, name, re.I | re.A)
            ):
                files.append(name)

        def ext_first(name: str) -> tuple:
            name = name.lower()
            ext = Path(name).suffix
            return ext, name.removesuffix(ext)

        return files if sublevel else sorted(files, key=ext_first)
    else:
        return []


def glob_visible(base: Path, pattern: str) -> list[Path]:
    """Return the paths below base matching pattern, without hidden ones.

    ``Path.glob`` matches hidden files, unlike ``glob.glob``.
    """
    return [
        path
        for path in base.glob(pattern)
        if not any(
            part.startswith(".") for part in path.relative_to(base).parts
        )
    ]


def remove_path(
    path: str | Path, pattern: str | None = None, silent: bool = True
) -> None:
    """Removes the given file or directory.

    :param path: file or directory path.
    :param pattern: if given, use glob for find matching files or directories.
        More pattern can be separated with a vertical bar (|).
    :param silent: if True, do removing in silent mode (without error raising).
    """
    if pattern:
        paths = []
        for pat in pattern.split("|"):
            paths.extend(glob_visible(Path(path), pat))
    else:
        paths = [Path(path)]
    for path in paths:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=silent)
        elif path.is_file():
            if silent:
                with contextlib.suppress(Exception):
                    path.unlink()
            else:
                path.unlink()


# ============================================================================ #
# Clipboard operations


def get_clipbrd_text() -> str:
    """Get text from clipboard."""
    return ablib.ui.clipboard.get_text()


def set_clipbrd_text(text: str) -> None:
    """Set text to clipboard."""
    if not ablib.ui.clipboard.set_text(text):
        logger.warning("Couldn't set text to clipboard!")


# ============================================================================ #
# String operations


def get_tolerant_findstr(findstr: str) -> str:
    """Embed the fnmatch string in ``*``, if it has no wildcards yet."""
    if findstr and not fnmatch.fnmatch(findstr, "*[[?*]*"):
        return "*" + findstr + "*"
    return findstr


def get_enhanced_findstr(findstr: str, tolerant: bool = True) -> str:
    """Return fnmatch strings, separated with '|', as one regex pattern.

    :param tolerant: if True, make it more tolerant (embedded in ``*``), if
        needed.
    """
    parts = findstr.split("|")
    if tolerant:
        return "|".join(
            fnmatch.translate(get_tolerant_findstr(s)) for s in parts
        )
    else:
        return "|".join(fnmatch.translate(s) for s in parts)


def get_minutes2str(minutes_str: str) -> int:
    """Returns the last number in *minutes_str*, or 0 if there is none."""
    result = conf.FIND_MINUTES.findall(minutes_str)
    if not result:
        return 0
    else:
        return int(result[-1])  # return the last founded number


# ============================================================================ #
# Name manipulations


@overload
def validname(
    name: str, split: Literal[False] = False, lowercase: bool = False
) -> str: ...


@overload
def validname(
    name: str, split: Literal[True], lowercase: bool = False
) -> list[str] | tuple[str, str]: ...


def validname(
    name: str, split: bool = False, lowercase: bool = False
) -> list[str] | str | tuple[str, str]:
    """Returns *name* stripped, with space runs collapsed to one space.

    :param split: if True, split the name at the first space in two components
        and returns it.
    :param lowercase: if True, make the name lowercase.
    """
    name = re.sub(" +", " ", name.strip())
    if lowercase:
        name = name.lower()
    if split:
        if " " in name:
            return name.split(" ", 1)
        return name, ""
    return name


def joinname(names: list | tuple, sep: str = " ") -> str:
    """Returns a valid fullname and join all given names correctly.

    :param names: a tuple or list of names to be joined.
    :param sep: a string of separators. Each char will operate as a separator.
    """
    return sep.join(names).strip()


def dispname(name: tuple, sep: str = " ") -> str:
    """Returns the display name; its order follows the application settings.

    The order is either family name first, or first name first.

    :param name: the name tuple in form of (familyname, firstname).
    :param sep: a string of separators. Each char will operate as a separator.
    """
    if not conf.opt["display/familyNameFirst"]:
        name = (name[1], name[0])
    return joinname(name, sep)


def splitname(name: str, sep: str = " ") -> list[str]:
    """Returns the stripped name parts, without empty or duplicate ones.

    :param name: the full name string.
    :param sep: a string of separators. Each char will operate as a separator.
    """
    names = []
    for n in re.split(f"[{sep}]", name):
        n = n.strip()
        if n and n not in names:
            names.append(n)
    return names


def abbrevname(
    name: str,
    exclude: Collection[str] | None = None,
    cutter: str = ".",
    min_length: int = 1,
) -> str:
    """Returns the shortest abbreviation of all words of *name*.

    :param name: the name string.
    :param exclude: a set or list of names that should be exclude as
        abbreviation.
    :param cutter: a string used as cutter.
    :param min_length: the minimal abbreviation length.
    """
    if exclude is None:
        exclude = set()
    if not name:
        return name

    # Generator function: produce list-like levels that represents the
    # increasing char positions towards a list of words
    # e.g [1,1,1], [2,1,1], [1,2,1], [1,1,2], [2,2,1], [2,2,2], [3,1,1] ...
    def _gen_levels(
        start: int, end: int, levellength: int
    ) -> Iterator[list[int]]:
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
        for word, charpos in zip(words, level, strict=False):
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


def uts(
    obj: datetime.date | datetime.time | wx.DateTime | None, form: str
) -> str:
    """Returns the time like object formatted with *form*, or ''.

    A wx.DateTime is converted to a datetime.datetime before.
    """
    if not obj:
        return ""
    elif isinstance(obj, wx.DateTime):
        obj = conv_wxdt2pydt(obj)
    return obj.strftime(form)


def iso2dt(dt_iso_string: str, seps: str = "-T:.") -> datetime.datetime:
    """Return the given iso-format string as datetime.datetime object."""
    p = [int(x) for x in re.split(f"[{seps}]", dt_iso_string)] + [0] * 4
    return datetime.datetime(p[0], p[1], p[2], p[3], p[4], p[5], p[6])


def conv_pydt2wxdt(pydt: datetime.date | datetime.datetime) -> wx.DateTime:
    """Converts a datetime.date or datetime.datetime into a wx.DateTime."""
    tt = pydt.timetuple()  # time.struct_time
    wxdt = wx.DateTime()
    wxdt.Set(tt[2], tt[1] - 1, tt[0], *tt[3:6])
    return wxdt


def conv_wxdt2pydt(
    wxdt: wx.DateTime,
    hour: int | None = None,
    minute: int | None = None,
    second: int | None = None,
) -> datetime.datetime:
    """Converts a wx.DateTime into a datetime; given values replace its own."""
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


def conv_dt(
    dt_or_date: datetime.date, hour: int = 0, minute: int = 0, second: int = 0
) -> datetime.datetime:
    """Converts a date into a datetime.datetime with the given time."""
    return datetime.datetime(
        dt_or_date.year, dt_or_date.month, dt_or_date.day, hour, minute, second
    )


def add_month2dt(
    dt_or_date: datetime.date, months: int, day: int | None = None
) -> datetime.date:
    """Return the date *months* later; with *day* given, on that day."""
    year, month = dt_or_date.year, dt_or_date.month + months
    while month > 12:
        month -= 12
        year += 1
    if day is None:
        day = dt_or_date.day
    return dt_or_date.replace(year, month, day)


# ============================================================================ #
# Object checker and manipulators


def is_equal(obj1: object, obj2: object, _memo: set | None = None) -> bool:
    """Returns True if obj1 equals obj2, compared recursively.

    Tuples, lists, dicts, sets and the __dict__ of objects are compared.

    :param _memo: only used internally for avoiding endless recursions, because
        of later references to the same object or references to themselves.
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
    elif isinstance(obj1, (tuple, list)) and isinstance(obj2, (tuple, list)):
        if len(obj1) != len(obj2):
            return False
        for i, v in enumerate(obj1):
            if not is_equal(v, obj2[i], _memo):
                return False
    elif isinstance(obj1, dict) and isinstance(obj2, dict):
        if len(obj1) != len(obj2):
            return False
        for k in obj1:
            if k not in obj2 or not is_equal(obj1[k], obj2[k], _memo):
                return False
    elif isinstance(obj1, set) and isinstance(obj2, set):
        if len(obj1) != len(obj2):
            return False
        return is_equal(sorted(obj1), sorted(obj2), _memo)
    elif hasattr(obj1, "__dict__"):
        return is_equal(obj1.__dict__, obj2.__dict__, _memo)
    else:
        return obj1 == obj2
    return True


def common_value[T](values: Sequence[T], default: T) -> T:
    """Return the value all *values* share, else *default*.

    :raises IndexError: If *values* is empty.
    """
    first = values[0]
    return first if all(v == first for v in values[1:]) else default


def flatten(nested_elem: Iterable) -> list:
    """Return a nested list/tuple/set as a one single flatten list."""
    flatten_list = []
    for elem in nested_elem:
        if isinstance(elem, (list, tuple, set)):
            flatten_list.extend(flatten(elem))
        else:
            flatten_list.append(elem)
    return flatten_list


def tol_sorted(items: Iterable, reverse: bool = False) -> list:
    """Return items sorted, which may mix numbers and strings.

    Tuples and lists are sorted by their first item. Numbers come first.
    """

    def _sort(x: object) -> list:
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


def get_neighbor_value(
    elements: list, v: int, higher: bool = True
) -> int | None:
    """Returns the neighbor value to a list value.

    :param elements: list or tuple.
    :param v: current value.
    :param higher: if True returns the higher neighbor value, else the lower
        one. If the current value doesn't exist, returns None.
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


def get_fd_wildcards(*ids: str) -> str:
    """Return the given id's as a wx.FileDialog wildcard string."""
    s = ""
    for i in ids:
        s += conf.WILDCARDS[i] + "|"
    return s.rstrip("|")


def get_font(size: int = 0, face_name: str | None = None) -> wx.Font:
    """Return a default font."""
    sysfont = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
    font = wx.Font(sysfont)
    if size:
        font.SetPointSize(size)
    if face_name:
        font.SetFaceName(face_name)
    return font


def get_mono_font(size: int = 0) -> wx.Font:
    """Return a default monospace font."""
    return get_font(size, "Consolas")


def update_history(
    items: list,
    item: list | str,
    length: int = 30,
    pos: int = 0,
    normcase: bool = False,
) -> None:
    """Insert or move *item* to *pos* and cut the history to *length*.

    :param items: current history buffer (list object).
    :param item: the new item.
    :param length: maximal length of history.
    :param pos: the inserting position.
    :param normcase: if True it assumed a path name and process it in normed
        case.
    """
    if item in items:
        items.remove(item)
    items.insert(pos, item)

    if normcase:
        checked = set()
        for item in items:
            item_normed = os.path.normcase(str(item))
            if item_normed not in checked:
                checked.add(item_normed)
            else:
                items.remove(item)

    del items[length:]


def set_combo_box_items(
    cmb: wx.adv.BitmapComboBox | wx.ComboBox,
    items: list,
    sel: int | str | None = None,
    bmp: list | wx.Bitmap | wx.BitmapBundle | None = None,
) -> None:
    """Initialize and fill a combobox according the given parameter.

    :param cmb: the combobox widget.
    :param items: a list of strings.
    :param sel: the selection (int or string).
    :param bmp: the bitmap (a single bitmap or a list of bitmaps with the same
        length as items).
    """
    cmb.Freeze()
    if sel is None:
        sel = cmb.GetSelection()
    cmb.Clear()
    if bmp:
        if isinstance(bmp, list):
            for item, b in zip(items, bmp, strict=False):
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


def open_docu_path(subpath: str | Path) -> None:
    """Open ``subpath`` in the html documentation of the current language.

    Falls back to the English documentation.
    """
    htmlfile = None
    for lang in (f"html-{conf.transl.language}", "html", ""):
        path = Path(conf.DOC_DIR, lang, subpath)
        if path.exists():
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
