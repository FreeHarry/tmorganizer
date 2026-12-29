"""Tests for the meeting model editor."""

from collections.abc import Callable
from typing import cast

import pytest
import wx
import wx.dataview

from tests import factory
from tests.conftest import Evt, Modals, fake, flush_events
from tmorganizer import conf
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import mmodeleditdlg, nodeeditdlg, pastedlg

# ============================================================================ #
# Fixtures and helpers


@pytest.fixture
def model(proj: project.Project) -> units.MNode:
    """Return the stored model."""
    return proj.mmodels.models[factory.MODEL]


@pytest.fixture
def dlg(frame: wx.Frame, model: units.MNode) -> mmodeleditdlg.MModelEditDialog:
    """Return the editor of the stored model."""
    win = mmodeleditdlg.MModelEditDialog(frame, factory.MODEL, model)
    flush_events()
    return win


def select(dlg: mmodeleditdlg.MModelEditDialog, *nodes: units.Node) -> None:
    """Select exactly ``nodes`` in the tree of ``dlg``."""
    tree = dlg.panel.mmodeltree
    tree.select_to_data(nodes, unselect_others=True)
    assert set(tree.get_selected_levels_data()) == set(nodes)


def titles(model: units.MNode) -> list[str]:
    """Return the titles of all nodes below ``model``."""
    return [n.title for n in model]


def paste(button: str) -> Callable[[wx.Dialog], int]:
    """Return an answer for a paste dialog pressing ``button``."""

    def answer(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, pastedlg.PasteDialog)
        dlg.tc1.SetValue("Extra part")
        dlg.commit(fake(wx.CommandEvent, GetEventObject=getattr(dlg, button)))
        return wx.ID_OK

    return answer


def retitle(dlg: wx.Dialog) -> int:
    """Answer a node dialog with a new title."""
    assert isinstance(dlg, nodeeditdlg.NodeEditDialog)
    dlg.win1.tc2.SetValue("Retitled")
    return wx.ID_OK if dlg.reset_node() == nodeeditdlg.ID_UPDATE else 0


def delete_completely(dlg: wx.Dialog) -> int:
    """Answer the delete query with the box checked."""
    for child in dlg.GetChildren():
        if isinstance(child, wx.CheckBox):
            child.SetValue(True)
    return wx.ID_YES


# ============================================================================ #
# Tests


def test_tree_shows_no_date(dlg: mmodeleditdlg.MModelEditDialog) -> None:
    conf.opt["display/indicate_exact_time"] = True
    tree = dlg.panel.mmodeltree
    texts = [
        tree.pymodel.get_str_value(item, 0) for item, _ in tree.iter_tree()
    ]
    assert texts[0] == f"{factory.MODEL} - Isaiah 1-2 (5 min.)"
    assert texts[1] == "Song 1 and Prayer (5 min.)"


def test_edit_changes_only_the_copy(
    dlg: mmodeleditdlg.MModelEditDialog, model: units.MNode, modals: Modals
) -> None:
    before = titles(model)
    select(dlg, dlg.get_mmodel().children[0])
    modals.push(retitle)
    dlg.panel.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    assert titles(dlg.get_mmodel())[0] == "Retitled"
    assert titles(model) == before
    dlg.commit(None)
    assert dlg.is_modify
    assert modals.ended[-1] == wx.ID_OK


def test_meeting_keeps_date_and_type(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    meeting = dlg.get_mmodel()
    meeting.dt = conf.MIN_OUT_DATE
    count = len(conf.get_active_project().meetings)

    def edit(win: wx.Dialog) -> int:
        assert isinstance(win, nodeeditdlg.NodeEditDialog)
        assert not win.win1.dpc1.IsShownOnScreen()
        return retitle(win)

    select(dlg, meeting)
    modals.push(edit)
    dlg.panel.edit_nodes(None)
    assert meeting.title == "Retitled"
    assert meeting.get_id() == (conf.MIN_OUT_DATE, factory.MODEL)
    assert len(conf.get_active_project().meetings) == count


def test_edit_ignores_conflicts(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    node = dlg.get_mmodel().children[0]
    node.name = ("Dogwood", "Dora")  # has an allocation message
    select(dlg, node)
    modals.push(retitle)
    dlg.panel.edit_nodes(None)
    assert node.title == "Retitled"
    assert len(modals.shown) == 1


def test_paste_new_and_duplicate(
    dlg: mmodeleditdlg.MModelEditDialog, model: units.MNode, modals: Modals
) -> None:
    before = titles(model)
    select(dlg, dlg.get_mmodel())
    modals.push(paste("b1_in"))
    dlg.panel.paste_new_nodes(None)
    node = dlg.get_mmodel().children[-1]
    assert node.title == "Extra part"
    assert dlg.panel.mmodeltree.get_selected_level_data() is node
    dlg.panel.duplicate_nodes(None)
    assert len(node.children) == 1
    assert titles(model) == before


def test_move_and_copy(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    song, comments = dlg.get_mmodel().children[:2]
    select(dlg, song)
    dlg.panel.cut_nodes(None)
    select(dlg, comments)
    modals.push(paste("b1_after"))
    dlg.panel.paste_nodes(None)
    assert dlg.get_mmodel().children[:2] == [comments, song]
    select(dlg, song)
    dlg.panel.copy_nodes(None)
    modals.push(paste("b1_after"))
    dlg.panel.paste_nodes(None)
    assert titles(dlg.get_mmodel()).count(song.title) == 2


def test_shortcuts_run_once(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    evt = Evt(GetKeyCode=ord("I"), ControlDown=True)
    dlg.panel.key_stroke(cast("wx.KeyEvent", evt))
    assert modals.titles() == ["Paste new nodes"]
    assert not evt.skipped  # else GTK repeats the key
    evt = Evt(GetKeyCode=ord("I"))
    dlg.panel.key_stroke(cast("wx.KeyEvent", evt))
    assert evt.skipped


def test_delete_node(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    song = dlg.get_mmodel().children[0]
    select(dlg, song)
    modals.push(delete_completely, wx.ID_YES)
    dlg.panel.delete_nodes(None)
    assert song.title not in titles(dlg.get_mmodel())


def test_meeting_is_only_cleared(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    meeting = dlg.get_mmodel()
    meeting.name = ("Alder", "Anton")
    count = len(meeting.children)
    select(dlg, meeting, meeting.children[0])
    modals.push(delete_completely)
    dlg.panel.delete_nodes(None)
    assert not meeting.has_name()
    assert len(meeting.children) == count
    assert len(modals.shown) == 1


def test_cancel_asks_only_after_a_change(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    dlg.cancel(None)
    assert modals.ended == [wx.ID_CANCEL]
    assert not modals.shown
    select(dlg, dlg.get_mmodel())
    modals.push(wx.ID_YES, wx.ID_NO)
    dlg.panel.delete_nodes(None)
    dlg.cancel(None)
    assert modals.titles()[-1] == "Discard?: Discard the changes?"
    assert modals.ended == [wx.ID_CANCEL]
    modals.push(wx.ID_YES)
    dlg.cancel(None)
    assert modals.ended == [wx.ID_CANCEL] * 2


def test_context_menu(
    dlg: mmodeleditdlg.MModelEditDialog, modals: Modals
) -> None:
    panel = dlg.panel
    song = dlg.get_mmodel().children[0]
    select(dlg, song)
    item = panel.mmodeltree.get_selected_item()
    modals.pick("Duplicate for new room")
    panel.popup_tree(fake(wx.dataview.DataViewEvent, GetItem=item))
    assert "Clear/Delete" in modals.menus[-1]
    assert len(song.children) == 1
    panel.popup_tree(fake(wx.dataview.DataViewEvent, GetItem=None))
    assert len(modals.menus) == 1
