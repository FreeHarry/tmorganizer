"""Tests for the main window, driven through its menus and handlers."""

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import wx

from tests.conftest import Modals, flush_events
from tmorganizer import conf, i18n
from tmorganizer.ui import mainwin
from tmorganizer.utils import asynchro, auto_update

MENUS = [
    "File/New...",
    "File/Open...",
    "File/Close",
    "File/Save",
    "File/Save as...",
    "File/Print/Print...",
    "File/Print/Print range...",
    "File/Project info...",
    "File/Project properties...",
    "Meetings/Blockers...",
    "Meetings/Models...",
    "Meetings/Add new meetings...",
    "Meetings/Import LM-Meetings from .epub/Auto detect language...",
    "Meetings/Import LM-Meetings from .epub/English...",
    "Assignments/Manage...",
    "Assignments/Topic catalogue...",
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


@pytest.mark.parametrize("lang", ["en", "de"])
@pytest.mark.parametrize(
    ("path", "page"),
    [
        ("Info/Help", "index.html"),
        ("Info/Changelog", conf.WEB_PAGE_CHANGELOG),
    ],
)
def test_menu_opens_bundled_manual(
    mainframe: mainwin.BaseFrame,
    offline: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    page: str,
    lang: str,
) -> None:
    file = tmp_path / lang / page
    file.parent.mkdir(parents=True)
    file.touch()
    monkeypatch.setattr(conf, "DOC_DIR", tmp_path)
    monkeypatch.setattr(conf.transl, "_language", lang)
    fire(mainframe, find_menu(mainframe, path))
    assert offline == [file.as_uri()]


@pytest.mark.parametrize(
    ("path", "page"),
    [
        ("Info/Help", "index.html"),
        ("Info/Changelog", conf.WEB_PAGE_CHANGELOG),
        ("Info/Homepage", ""),
    ],
)
def test_menu_opens_website_without_manual(
    mainframe: mainwin.BaseFrame,
    offline: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    page: str,
) -> None:
    monkeypatch.setattr(conf, "DOC_DIR", tmp_path)
    fire(mainframe, find_menu(mainframe, path))
    assert offline == [f"{conf.WEB_URL}/en/{page}"]


def test_new_project_closes_the_open_one(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    fname = conf.get_active_project().fname
    conf.opt["lastFile"] = None
    mainframe.set_modify(False)
    modals.push(wx.ID_YES)
    mainframe.new_project(None)
    # Closing stores the file as the last one
    assert conf.opt["lastFile"] == fname
    assert conf.get_active_project().fname is None


def test_closing_stops_if_saving_fails(
    mainframe: mainwin.BaseFrame,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proj = conf.get_active_project()
    monkeypatch.setattr(proj, "save", lambda: None)
    mainframe.set_modify(True)
    modals.push(wx.ID_YES)
    assert not mainframe.close_project(None)
    assert conf.get_active_project() is proj
    assert mainframe.is_modify


def test_save_as_appends_the_suffix(
    mainframe: mainwin.BaseFrame, modals: Modals, tmp_path: Path
) -> None:
    modals.choose(tmp_path / "plan 1.2")
    assert mainframe.save_project_as(None)
    assert (tmp_path / "plan 1.2.tmo").exists()


def test_failed_save_as_keeps_the_name(
    mainframe: mainwin.BaseFrame,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    proj = conf.get_active_project()
    fname = proj.fname
    monkeypatch.setattr(proj, "save", lambda: None)
    modals.choose(tmp_path / "other.tmo")
    assert not mainframe.save_project_as(None)
    assert proj.fname == fname


def test_backup_with_maximum_zero_makes_none(
    mainframe: mainwin.BaseFrame, tmp_path: Path
) -> None:
    folder = tmp_path / "backup"
    folder.mkdir()
    conf.opt["backup/dirs"] = [str(folder)]
    conf.opt["backup/maxnum"] = 0
    fname = conf.get_active_project().fname
    assert fname
    mainframe.create_backup(fname)
    assert not list(folder.rglob("*.tmo"))


def test_multi_allocate_without_students(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    mainframe.multi_allocate([])
    assert modals.titles()[-1] == "Information: No students in the list!"


@pytest.mark.parametrize("is_available", [True, False])
def test_language_switch_hints_at_missing_locale(
    mainframe: mainwin.BaseFrame,
    monkeypatch: pytest.MonkeyPatch,
    is_available: bool,
) -> None:
    class OptionDlg(wx.Dialog):
        def ShowModal(self) -> int:  # noqa: N802 - overrides the wx API
            monkeypatch.setattr(conf.transl, "_language", "tr")
            return wx.ID_CANCEL

    offers: list[str] = []
    monkeypatch.setattr(
        mainwin.optdlg, "OptionDlg", lambda *_args: OptionDlg(mainframe)
    )
    monkeypatch.setattr(i18n, "has_system_locale", lambda _lang: is_available)
    monkeypatch.setattr(
        "ablib.ui.restart.offer", lambda _win, msg, _func: offers.append(msg)
    )
    mainframe.open_option_dlg(wx.CommandEvent())
    assert len(offers) == 1
    assert "different language" in offers[0]
    assert ("system locale" in offers[0]) is not is_available


@pytest.mark.parametrize("is_available", [True, False])
def test_missing_locale_is_logged_without_dialog(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    is_available: bool,
) -> None:
    def init_wx_locale() -> str:
        logging_states.append(wx.Log.IsEnabled())
        return "locale"

    logging_states: list[bool] = []
    monkeypatch.setattr(wx.App, "InitLocale", lambda _self: None)
    monkeypatch.setattr(i18n, "has_system_locale", lambda _lang: is_available)
    monkeypatch.setattr(conf.transl, "init_wx_locale", init_wx_locale)
    app = mainwin.BaseApp.__new__(mainwin.BaseApp)
    app.InitLocale()
    assert app.locale == "locale"
    # Without an active log, wx shows no error dialog
    assert logging_states == [is_available]
    assert wx.Log.IsEnabled()
    assert ("isn't installed" in caplog.text) is not is_available


def test_update_check_reports_new_version(
    mainframe: mainwin.BaseFrame,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def run(self: asynchro.UpdaterThread) -> None:
        self.upd_version = "99.0"

    def fail(version: str) -> None:
        raise OSError("no download")

    monkeypatch.setattr(asynchro.UpdaterThread, "run", run)
    monkeypatch.setattr(auto_update, "do_update", fail)
    modals.push(wx.ID_MORE)
    mainframe.check_for_updates(None)
    assert conf.opt["newUpdAvailable"]
    assert modals.titles()[-1].startswith("Error: The auto-update process")


def test_update_check_failure_is_shown(
    mainframe: mainwin.BaseFrame,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def run(self: asynchro.UpdaterThread) -> None:
        self.upd_err = OSError("offline")

    monkeypatch.setattr(asynchro.UpdaterThread, "run", run)
    mainframe.check_for_updates(None)
    assert modals.titles()[-1] == "Error: The update check has failed!"


def test_update_check_skipped_within_interval(
    mainframe: mainwin.BaseFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[bool] = []
    monkeypatch.setattr(
        asynchro.UpdaterThread, "start", lambda self: started.append(True)
    )
    conf.opt["newUpdAvailable"] = False
    conf.opt["lastUpdCheck"] = time.time()
    mainframe.check_for_updates(None, consider_interval=True)
    assert not started


def test_year_field_is_wider_than_a_plain_one(
    mainframe: mainwin.BaseFrame,
) -> None:
    plain = wx.SpinCtrl(mainframe, min=2016, max=2099)
    width = plain.GetBestSize().width
    plain.Destroy()
    assert mainframe.sc1.GetSize().width > width


def test_details_are_narrower_than_the_node_list(
    mainframe: mainwin.BaseFrame,
) -> None:
    mainframe.SetSize(wx.Size(1600, 1100))
    fire(mainframe, find_menu(mainframe, "View/Layout 3"))
    details = mainframe.detailswin.GetSize().width
    assert details < mainframe.nodelist.GetSize().width * 0.6


def test_status_bar_has_room_for_the_id(
    mainframe: mainwin.BaseFrame,
) -> None:
    status = mainframe.sb
    text = status.GetStatusText(1)
    assert text.startswith("Id: ")
    # wx shortens a text without 2 px on each side
    needed = status.GetTextExtent(text).x + 4
    assert status.GetFieldRect(1).width >= needed


def test_details_window_shows_the_selected_node(
    mainframe: mainwin.BaseFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    node = conf.get_active_project().meetings.sorted(subnodes=True)[1]
    node.comment = "Bring <two> copies"
    pages: list[str] = []
    monkeypatch.setattr(mainframe.detailswin, "set_page", pages.append)
    monkeypatch.setattr(
        mainframe.scheduletree, "get_selected_level_data", lambda: node
    )
    mainframe.globsel.clear()
    mainframe.mgr.GetPane(mainframe.detailswin).Show()
    mainframe.update_details()
    assert node.title in pages[-1]
    assert "Bring &lt;two&gt; copies" in pages[-1]
