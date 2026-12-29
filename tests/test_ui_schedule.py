"""Tests for the schedule panel, driven through the main window."""

from collections.abc import Callable

import wx
import wx.dataview

from tests import factory
from tests.conftest import Modals, fake, flush_events
from tmorganizer import conf
from tmorganizer.core import units
from tmorganizer.ui import mainwin
from tmorganizer.ui.dialogs import (
    blockereditdlg,
    nodeeditdlg,
    pastedlg,
    renamedlg,
)
from tmorganizer.ui.panels import schedulepanel

# ============================================================================ #
# Helpers


def week(n: int) -> list[units.Node]:
    """Return the meeting and nodes of week ``n`` of the open project."""
    meetings = [
        m
        for m in conf.get_active_project().meetings.sorted()
        if m.get_mtyp() == factory.LMM
    ]
    return [meetings[n], *meetings[n]]


def select(win: mainwin.BaseFrame, *nodes: units.Node) -> None:
    """Select exactly ``nodes`` in the schedule tree."""
    tree = win.schedulepanel.scheduletree
    tree.expand_all()
    tree.select_to_data(nodes, unselect_others=True)
    flush_events()
    assert set(tree.get_selected_levels_data()) == set(nodes)


def check_all(dlg: wx.Dialog) -> None:
    """Check every check box of ``dlg``."""
    for child in dlg.GetChildren():
        if isinstance(child, wx.CheckBox):
            child.SetValue(True)


def answer(func: Callable[[wx.Dialog], object]) -> Callable[[wx.Dialog], int]:
    """Return a dialog answer that runs ``func`` on the dialog, then OKs."""

    def run(dlg: wx.Dialog) -> int:
        func(dlg)
        return wx.ID_OK

    return run


def panel_of(win: mainwin.BaseFrame) -> schedulepanel.SchedulePanel:
    """Return the schedule panel of ``win``."""
    return win.schedulepanel


# ============================================================================ #
# Tests


def test_edit_nodes(mainframe: mainwin.BaseFrame, modals: Modals) -> None:
    talk = week(0)[4]
    select(mainframe, talk)

    def retitle(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, nodeeditdlg.NodeEditDialog)
        dlg.win1.tc2.SetValue("Retitled")
        dlg.reset_node()

    modals.push(answer(retitle))
    panel_of(mainframe).edit_nodes(None)
    assert talk.title == "Retitled"
    assert mainframe.is_modify


def test_swap_and_duplicate(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    panel = panel_of(mainframe)
    first, second = week(0)[4], week(2)[4]
    first.name = ("Alder", "Anna")
    select(mainframe, first, second)
    panel.swap_nodes(None)
    meeting, talk = week(1)[0], week(1)[4]
    select(mainframe, meeting, talk)
    panel.duplicate_nodes(None)
    assert talk.children
    assert modals.titles()[-1].startswith("Information: Only assignment")


def test_block_meeting(mainframe: mainwin.BaseFrame, modals: Modals) -> None:
    panel = panel_of(mainframe)
    meeting = week(0)[0]
    select(mainframe, meeting)

    def visit(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, blockereditdlg.BlockerEditDialog)
        dlg.tc2.SetValue("Visit")

    modals.push(answer(visit), wx.ID_YES)
    panel.block_node(None)
    assert meeting.is_blocked()
    assert not week(0)[4].has_name()
    select(mainframe, week(1)[0])
    panel.block_node(None)
    assert not week(1)[0].is_blocked()


def test_save_as_meeting_model(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    panel = panel_of(mainframe)
    select(mainframe, week(0)[0])

    def name_it(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, renamedlg.NameDialog)
        dlg.tc1.SetValue("Copy")
        dlg.cb1.SetValue(True)

    modals.push(answer(name_it))
    panel.save_as_meeting_model(None)
    model = conf.get_active_project().mmodels.models["Copy"]
    assert not any(n.has_name() for n in model.iter_all())
    modals.push(answer(name_it), wx.ID_NO)
    panel.save_as_meeting_model(None)
    assert modals.titles()[-1].startswith("Overwrite?")
    assert model.mtyp == factory.LMM  # a built-in type stays


def test_own_meeting_type_becomes_the_name_of_its_model(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    meeting = week(0)[0]
    assert isinstance(meeting, units.MNode)
    meeting.mtyp = "Memorial"
    select(mainframe, meeting)
    modals.push(wx.ID_OK)
    panel_of(mainframe).save_as_meeting_model(None)
    model = conf.get_active_project().mmodels.models["Memorial"]
    assert model.mtyp == "Memorial"


def test_overwritten_model_updates_the_meeting_context(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    model = units.MNode()
    model.mtyp = factory.LMM
    conf.get_active_project().mmodels.models["Memorial"] = model
    meeting = week(0)[0]
    assert isinstance(meeting, units.MNode)
    meeting.mtyp = "Memorial"
    select(mainframe, meeting)
    mainframe.update_meeting_context()
    assert "Memorial" not in mainframe.mtypes
    modals.push(wx.ID_OK, wx.ID_YES)
    panel_of(mainframe).save_as_meeting_model(None)
    assert "Memorial" in mainframe.mtypes


def test_add_new_meetings(mainframe: mainwin.BaseFrame, modals: Modals) -> None:
    select(mainframe, week(8)[0])
    count = len(conf.get_active_project().meetings)
    modals.push(wx.ID_OK)
    panel_of(mainframe).add_new_meetings(None)
    assert modals.titles()[-1].startswith("Report")
    assert len(conf.get_active_project().meetings) >= count


def test_paste_new_nodes(mainframe: mainwin.BaseFrame, modals: Modals) -> None:
    panel = panel_of(mainframe)
    folder = week(1)[3]

    def paste_in(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, pastedlg.PasteDialog)
        dlg.tc1.SetValue("Extra part")
        dlg.sc1.SetValue(2)
        dlg.commit(fake(wx.CommandEvent, GetEventObject=dlg.b1_in))

    select(mainframe, folder)
    modals.push(answer(paste_in))
    panel.paste_new_nodes(None)
    assert [c.title for c in folder.children[-2:]] == ["Extra part"] * 2
    select(mainframe, week(1)[4])
    modals.push(answer(paste_in))
    panel.paste_new_nodes(None)
    assert modals.titles()[-2] == (
        "Information: Chosen paste mode not allowed on this position!"
    )


def test_paste_dialog_returns_with_its_values(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    panel = panel_of(mainframe)
    part = week(1)[4]
    folder = part.parent
    assert folder
    count = len(folder.children)

    def paste_in(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, pastedlg.PasteDialog)
        dlg.tc1.SetValue("Extra part")
        dlg.sc1.SetValue(2)
        dlg.cmb1.SetSelection(0)
        dlg.commit(fake(wx.CommandEvent, GetEventObject=dlg.b1_in))

    def paste_after(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, pastedlg.PasteDialog)
        dlg.commit(fake(wx.CommandEvent, GetEventObject=dlg.b1_after))

    select(mainframe, part)
    modals.push(answer(paste_in), wx.ID_OK, answer(paste_after))
    panel.paste_new_nodes(None)
    pastes = [d for d in modals.shown if isinstance(d, pastedlg.PasteDialog)]
    assert len(pastes) == 2
    assert pastes[0] is pastes[1]
    new = folder.children[part.pos + 1 : part.pos + 3]
    assert [n.title for n in new] == ["Extra part"] * 2
    assert all(isinstance(n, units.FNode) for n in new)
    assert len(folder.children) == count + 2


def test_clear_and_delete(mainframe: mainwin.BaseFrame, modals: Modals) -> None:
    panel = panel_of(mainframe)
    song = week(0)[1]
    select(mainframe, song)
    modals.push(wx.ID_YES)
    panel.delete_nodes(None)
    assert not song.has_name()
    meeting = week(1)[0]
    select(mainframe, meeting)

    def delete_completely(dlg: wx.Dialog) -> int:
        check_all(dlg)
        return wx.ID_YES

    modals.push(delete_completely, wx.ID_YES)
    panel.delete_nodes(None)
    assert not conf.get_active_project().meetings.has(meeting)
    folder = week(1)[3]
    select(mainframe, folder.children[0])
    modals.push(delete_completely, wx.ID_YES)
    panel.delete_nodes(None)
    assert len(folder.children) == 1


def test_copy_cut_paste(mainframe: mainwin.BaseFrame, modals: Modals) -> None:
    panel = panel_of(mainframe)
    select(mainframe, week(1)[0])
    panel.copy_nodes(None)
    assert modals.titles()[-1].startswith("Information: The selection")
    talk, folder = week(1)[4], week(1)[6]
    select(mainframe, talk)
    panel.copy_nodes(None)

    def paste_in(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, pastedlg.PasteDialog)
        dlg.commit(fake(wx.CommandEvent, GetEventObject=dlg.b1_in))

    select(mainframe, folder)
    modals.push(answer(paste_in))
    panel.paste_nodes(None)
    assert len(folder.children) == 3
    select(mainframe, folder)
    panel.cut_nodes(None)
    select(mainframe, folder.children[0])

    def paste_after(dlg: wx.Dialog) -> None:
        assert isinstance(dlg, pastedlg.PasteDialog)
        dlg.commit(fake(wx.CommandEvent, GetEventObject=dlg.b1_after))

    modals.push(answer(paste_after))
    panel.paste_nodes(None)
    assert modals.titles()[-1] == (
        "Information: Illegal operation: Destination inside source!"
    )
    select(mainframe, week(1)[0].children[-1])
    modals.push(answer(paste_after))
    panel.paste_nodes(None)
    assert folder.parent is week(1)[0]
    assert panel.copybuf is None


def test_keys_menus_and_views(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    panel = panel_of(mainframe)
    conversation = week(0)[7]
    select(mainframe, conversation)
    for key in "CDIVX":
        panel.key_stroke(
            fake(wx.KeyEvent, GetKeyCode=ord(key), ControlDown=True)
        )
    panel.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    panel.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DELETE))
    item = panel.scheduletree.get_selected_item()
    modals.pick("Name in Student manager")
    panel.popup_tree(fake(wx.dataview.DataViewEvent, GetItem=item))
    assert "Clear/Delete" in modals.menus[-1]
    assert modals.menus[-1][-2:] == ["Print...", "Print range..."]
    panel.popup_tree(fake(wx.dataview.DataViewEvent, GetItem=None))
    panel.show_ass_in_student_manager(None)
    panel.send_email_notification(None)
    panel.copy_assignment_to_clp(None)
    panel.choose_print_template(None)
    panel.print_range(None)
    panel.sel_changed(fake(wx.dataview.DataViewEvent))
    flush_events()
    assert len(modals.shown) >= 6
