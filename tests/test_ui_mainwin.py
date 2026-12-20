"""Tests for the main window, driven through its menus and handlers."""

from collections.abc import Iterator

import pytest
import wx

from tests.conftest import flush_events
from tmorganizer.ui import mainwin

MENUS = [
    "File/New...",
    "File/Open...",
    "File/Close",
    "File/Save",
    "File/Save as...",
    "File/Print/Print...",
    "File/Print/Print range...",
    "File/Print/Save as XML file...",
    "File/Project info...",
    "File/Project properties...",
    "Meetings/Blockers...",
    "Meetings/Models...",
    "Meetings/Add new meetings...",
    "Meetings/Import LM-Meetings from .epub/Auto detect language...",
    "Meetings/Import LM-Meetings from .epub/English...",
    "Assignments/Manage...",
    "Assignments/Topic catalog...",
    "Students/Manage...",
    "Students/Absences...",
    "Students/Import from other project...",
    "View/Layout 1",
    "View/Layout 2",
    "View/Layout 3",
    "View/Layout 4",
    "View/Layout 5",
    "View/Layout 6",
    "View/Layout 7",
    "View/Layout free configurable",
    "View/Show details",
    "View/Show grid style",
    "View/Show zebra style",
    "Extras/Settings...",
    "Extras/Export NWScheduler Csv-files...",
    "Info/Help",
    "Info/Changelog",
    "Info/User directory",
    "Info/Application directory",
    "Info/Homepage",
    "Info/Check for updates...",
    "Info/Jw.org",
    "Info/About",
]

# ============================================================================ #
# Helpers


def menu_items(
    menu: wx.Menu, path: str = ""
) -> Iterator[tuple[str, wx.MenuItem]]:
    """Yield (path, item) for all command items of ``menu``, recursively."""
    for item in menu.GetMenuItems():
        label = f"{path}/{item.GetItemLabelText()}"
        if item.GetSubMenu():
            yield from menu_items(item.GetSubMenu(), label)
        elif not item.IsSeparator():
            yield label, item


def fire(win: wx.Frame, item: wx.MenuItem) -> None:
    """Fire the menu command of ``item`` on ``win``."""
    evt = wx.CommandEvent(wx.wxEVT_MENU, item.GetId())
    evt.SetEventObject(win)
    win.GetEventHandler().ProcessEvent(evt)
    flush_events()


def find_menu(win: mainwin.BaseFrame, path: str) -> wx.MenuItem:
    """Return the menu bar item at ``path``, like "File/Save"."""
    for i in range(win.menubar.GetMenuCount()):
        title = win.menubar.GetMenuLabelText(i)
        for label, item in menu_items(win.menubar.GetMenu(i), title):
            if label == path:
                return item
    raise LookupError(path)


# ============================================================================ #
# Tests


@pytest.mark.parametrize("path", MENUS)
def test_menu_cancelled(mainframe: mainwin.BaseFrame, path: str) -> None:
    fire(mainframe, find_menu(mainframe, path))
    assert mainframe
