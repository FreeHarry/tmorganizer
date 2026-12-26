"""Tests for the node manager."""

from collections.abc import Iterator
from typing import cast

import ablib.ui.msgdialog
import pytest
import wx

from tests import factory
from tests.conftest import Evt, Modals, fake, wait_for
from tmorganizer import conf
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import checkdlg, nodeeditdlg
from tmorganizer.ui.manager import nodemanager

# ============================================================================ #
# Fixtures


@pytest.fixture
def manager(
    frame: wx.Frame, proj: project.Project
) -> Iterator[nodemanager.NodeManager]:
    """Return a node manager listing all non-empty nodes."""
    conf.opt["nlist/searchOpt"].update(
        mode=0, showempty=False, matchcase=False, re=False, inverse=False
    )
    dlg = nodemanager.NodeManager(frame)
    dlg.Show()
    wait_for(lambda: dlg.nodelist.GetItemCount() > 0)
    yield dlg
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))


def refreshed(dlg: nodemanager.NodeManager) -> int:
    """Update the list now and return its item count."""
    # Outside its scheduler thread the search must not be interrupted
    dlg.lrt_scheduler.interrupt = lambda always=False, wx_yield=False: None
    dlg.search_to_filter()
    return dlg.nodelist.GetItemCount()


def pick(dlg: nodemanager.NodeManager, name: tuple[str, str]) -> units.Node:
    """Select the first listed node of the student ``name``."""
    lst = dlg.nodelist
    lst.select_all(False)
    lst.select_by_function(lambda n: n.name == name)
    nodes = lst.get_selections_data()
    lst.select_all(False)
    lst.select_data(nodes[0])
    return nodes[0]


# ============================================================================ #
# Tests


def test_lists_and_filters(manager: nodemanager.NodeManager) -> None:
    full = refreshed(manager)
    conf.opt["nlist/searchOpt"]["showempty"] = True
    assert refreshed(manager) > full
    conf.opt["nlist/searchOpt"]["showempty"] = False
    manager.searchc1.SetValue("*Gum*")
    assert 0 < refreshed(manager) < full
    conf.opt["nlist/searchOpt"]["inverse"] = True
    assert 0 < refreshed(manager) < full
    conf.opt["nlist/searchOpt"].update(inverse=False, re=True, matchcase=True)
    manager.searchc1.SetValue("gum")
    assert refreshed(manager) == 0
    manager.searchc1.SetValue("(")
    assert refreshed(manager) == 0
    manager.searchc1.SetValue("")
    conf.opt["nlist/searchOpt"].update(re=False, matchcase=False)
    manager.cmb1.SetSelection(manager.mtypes.index(factory.LMM))
    assert refreshed(manager) == full - 1


def test_filter_functions(manager: nodemanager.NodeManager) -> None:
    node = next(iter(conf.get_active_project().meetings.sorted(True)))
    for mode in nodemanager.FILTER_MODES:
        if isinstance(mode, int):
            func = manager.get_filter_func(mode)
            assert func is None or func(node) in {True, False}


def test_menus_and_toggles(
    manager: nodemanager.NodeManager,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    menu = wx.Menu()
    manager.update_filter_menu(menu)
    labels = [i.GetItemLabelText() for i in menu.GetMenuItems()]
    assert "Inverse" in labels
    for toggle in (
        manager.toggle_show_empty_nodes,
        manager.toggle_match_case,
        manager.toggle_match_re,
        manager.toggle_inverse_mode,
    ):
        toggle(fake(wx.CommandEvent, IsChecked=False))
    assert "exclude empty" in manager.GetTitle()
    manager.set_filter_func_id(None, 7)
    assert "Current year" in manager.GetTitle()
    manager.meeting_sel_changed(fake(wx.CommandEvent, GetString="All"))
    manager.update_meeting_context("Unknown context")
    assert conf.opt["nlist/meetingContext"] == "All"

    modals.pick("Edit")
    pick(manager, ("Gum", "Gustav"))
    manager.popup_node_list_item()
    assert "Send e-mail notification" in modals.menus[-1]
    monkeypatch.setattr(
        manager.nodelist,
        "HitTest",
        lambda point: (wx.NOT_FOUND, wx.LIST_HITTEST_NOWHERE),
    )
    manager.popup_node_list(fake(wx.MouseEvent, GetPosition=wx.Point(5, 5)))
    for key in (wx.WXK_F5, wx.WXK_F7):
        manager.key_stroke(fake(wx.KeyEvent, GetKeyCode=key))

    def first_column(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, checkdlg.CheckDialog)
        dlg.set_selection([0, 1])
        return wx.ID_OK

    modals.push(first_column)
    manager.set_filter_columns(None)
    assert manager.filter_cols == [0, 1]
    manager.set_filter_columns(None)


def test_status_text(manager: nodemanager.NodeManager) -> None:
    pick(manager, ("Gum", "Gustav"))
    manager.cache_changed(fake(wx.ListEvent))
    assert "1 of" in manager.st2.GetLabel()


def test_edit_and_clear(
    manager: nodemanager.NodeManager, modals: Modals
) -> None:
    manager.edit_nodes(None)
    node = pick(manager, ("Cedar", "Carl"))

    def comment(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, nodeeditdlg.NodeEditDialog)
        dlg.win1.tc4.SetValue("Checked")
        return wx.ID_OK

    modals.push(comment)
    manager.key_node_list(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    assert manager.is_modify
    modals.push(wx.ID_YES)
    manager.key_node_list(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DELETE))
    assert not node.has_name()


def test_delete_completely(
    manager: nodemanager.NodeManager, modals: Modals
) -> None:
    node = pick(manager, ("Cedar", "Carl"))
    parent = factory.present(node.parent)
    count = len(parent.children)

    def delete_all(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, ablib.ui.msgdialog.MsgDlg)
        dlg.checkboxes[0].SetValue(True)
        return wx.ID_YES

    modals.push(delete_all, wx.ID_NO)
    manager.delete_nodes(None)
    assert len(parent.children) == count
    modals.push(delete_all, wx.ID_YES)
    manager.delete_nodes(None)
    assert len(parent.children) == count - 1

    manager.nodelist.select_all(False)
    meeting = next(iter(conf.get_active_project().meetings.sorted()))
    conf.opt["nlist/searchOpt"]["showempty"] = True
    refreshed(manager)
    manager.nodelist.select_data(meeting)
    modals.push(delete_all, wx.ID_YES)
    manager.delete_nodes(None)
    assert meeting not in list(conf.get_active_project().meetings)


def test_student_manager_and_clipboard(
    manager: nodemanager.NodeManager, modals: Modals
) -> None:
    node = pick(manager, ("Birch", "Berta"))
    assert node.assistants
    manager.show_names_in_student_manager(None)
    manager.show_ass_in_student_manager(None)
    assert len(modals.shown) == 2
    manager.copy_assignment_to_clp(None)
    manager.nodelist.select_all(False)
    manager.show_names_in_student_manager(None)
    manager.show_ass_in_student_manager(None)
    assert len(modals.shown) == 2


def test_print_by_menu_and_shortcut(
    manager: nodemanager.NodeManager, modals: Modals
) -> None:
    pick(manager, ("Gum", "Gustav"))
    manager.popup_node_list_item()
    assert modals.menus[-1][-2:] == ["Print...", "Print range..."]
    manager.key_stroke(fake(wx.KeyEvent, GetKeyCode=ord("P")))
    assert not modals.shown
    evt = Evt(GetKeyCode=ord("P"), ControlDown=True)
    manager.key_stroke(cast("wx.KeyEvent", evt))
    assert modals.titles() == ["Choose printing template"]
    assert not evt.skipped  # else GTK repeats the key


@pytest.mark.usefixtures("offline")
def test_print_and_mail_cancelled(
    manager: nodemanager.NodeManager,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(units.Node, "is_dt_in_past", lambda self: False)
    pick(manager, ("Gum", "Gustav"))
    for handler in (
        manager.choose_print_template,
        manager.print_range,
        manager.send_email_notification,
    ):
        handler(None)
    assert not manager.is_modify
