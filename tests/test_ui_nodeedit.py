"""Tests for the node, name and name choice dialogs."""

import datetime
from collections.abc import Callable

import pytest
import wx
import wx.adv

from tests import factory
from tests.conftest import Modals, StandInFrame, fake, flush_events
from tmorganizer import conf
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import nameeditdlg, nodeeditdlg, studenteditdlg
from tmorganizer.utils import ubase

# ============================================================================ #
# Helpers


def ok() -> wx.CommandEvent:
    """Return a fresh OK button event; commit may change its id."""
    return wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK)


def week(proj: project.Project, n: int) -> list[units.Node]:
    """Return the meeting and nodes of meeting week ``n``."""
    meetings = [
        m for m in proj.meetings.sorted() if m.get_mtyp() == factory.LMM
    ]
    return [meetings[n], *meetings[n]]


def choose(*names: tuple[str, str]) -> Callable[[wx.Dialog], int]:
    """Return an answer for a name choice dialog selecting ``names``."""

    def answer(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, nameeditdlg.NameChoiceDialog)
        dlg.clear_names(None)
        dlg.select_names(list(names))
        return wx.ID_OK

    return answer


def new_student(name: tuple[str, str]) -> Callable[[wx.Dialog], int]:
    """Return an answer for a student edit dialog creating ``name``."""

    def answer(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, studenteditdlg.StudentEditDialog)
        dlg.win1.tc1.SetValue(name[0])
        dlg.win1.tc2.SetValue(name[1])
        dlg.reset_students()
        return wx.ID_OK

    return answer


@pytest.fixture(autouse=True)
def no_conflict_check() -> None:
    """Skip the conflict check unless a test turns it on."""
    conf.opt["warning/atNodeDlg"] = False


# ============================================================================ #
# Node edit dialog


def test_combined_nodes(proj: project.Project) -> None:
    talks = [week(proj, 0)[4], week(proj, 2)[4]]
    talks[1].scheme = "Other"
    combined = nodeeditdlg.build_combined_node(talks)
    assert combined.scheme == conf.JOKER
    assert combined.title == talks[0].title
    conversations = [week(proj, 0)[7], week(proj, 1)[7]]
    combined = nodeeditdlg.build_combined_node(conversations)
    assert combined.assistants == {(conf.JOKER, ""): conf.JOKER}
    same = [week(proj, 0)[7], week(proj, 2)[7]]
    same[1].assistants = {("Dogwood", "Dora"): 2}
    combined = nodeeditdlg.build_combined_node(same)
    assert combined.assistants == {("Dogwood", "Dora"): conf.JOKER}


def test_combined_nodes_check_every_assistant(proj: project.Project) -> None:
    emil, carl = ("Elm", "Emil"), ("Cedar", "Carl")
    nodes = []
    for types in ((1, 1), (2, 1), (2, 1), (1, 2)):
        node = units.JNode("Part")
        node.assistants = dict(zip((emil, carl), types, strict=True))
        nodes.append(node)
    combined = nodeeditdlg.build_combined_node(nodes)
    assert combined.assistants == {emil: conf.JOKER, carl: conf.JOKER}


def test_edit_several_keeps_own_assistant_types(
    frame: wx.Frame, proj: project.Project
) -> None:
    emil, dora = ("Elm", "Emil"), ("Dogwood", "Dora")
    parts = [week(proj, 0)[7], week(proj, 2)[7]]
    parts[1].assistants = {dora: 2}
    dlg = nodeeditdlg.NodeEditDialog(frame, parts)
    dlg.node.assistants[emil] = 1
    assert dlg.reset_node() == nodeeditdlg.ID_UPDATE
    assert [p.assistants for p in parts] == [
        {dora: 1, emil: 1},
        {dora: 2, emil: 1},
    ]


def test_edit_several_keeps_own_gaps(
    frame: wx.Frame, proj: project.Project
) -> None:
    parts = [week(proj, 0)[4], week(proj, 2)[4]]
    parts[1].gap = 3
    dlg = nodeeditdlg.NodeEditDialog(frame, parts)
    assert dlg.reset_node() == nodeeditdlg.ID_UNCHANGED
    assert [p.gap for p in parts] == [0, 3]


def far_meetings() -> list[units.MNode]:
    """Return two notified meetings in the far future, at the same time."""
    meetings = [
        factory.make_meeting(datetime.datetime(2090, 1, day, 19, 0))
        for day in (2, 9)
    ]
    for meeting in meetings:
        meeting.notified = [datetime.datetime(2089, 12, 30)]
    return meetings


def test_edit_several_meetings_unchanged(
    frame: wx.Frame, proj: project.Project
) -> None:
    meetings = far_meetings()
    dlg = nodeeditdlg.NodeEditDialog(frame, meetings)
    assert dlg.reset_node() == nodeeditdlg.ID_UNCHANGED
    assert all(m.notified for m in meetings)


def test_edit_several_meetings_time_and_type(
    frame: wx.Frame, proj: project.Project
) -> None:
    meetings = far_meetings()
    dlg = nodeeditdlg.NodeEditDialog(frame, meetings)
    dlg.win1.cmb1.SetSelection(dlg.win1.mtypes.index(factory.MODEL))
    assert dlg.reset_node() == nodeeditdlg.ID_UPDATE
    assert [m.dt.hour for m in meetings] == [19, 19]
    assert {m.mtyp for m in meetings} == {factory.MODEL}
    dlg = nodeeditdlg.NodeEditDialog(frame, meetings)
    dlg.win1.timectrl.SetTime(20, 30, 0)
    assert dlg.reset_node() == nodeeditdlg.ID_UPDATE
    assert [m.dt for m in meetings] == [
        datetime.datetime(2090, 1, 2, 20, 30),
        datetime.datetime(2090, 1, 9, 20, 30),
    ]


def test_name_choice_cleared_removes_assistant(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = nodeeditdlg.NodeEditDialog(frame, [week(proj, 0)[7]])
    panel = dlg.win2.namepanel
    assert ("Dogwood", "Dora") in panel.node.assistants
    modals.push(choose())
    panel.edit_name(1)
    assert list(panel.node.assistants) == [("", "")]


def test_new_student_recounts_common_assignments(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = nodeeditdlg.NodeEditDialog(frame, [week(proj, 0)[7]])
    panel = dlg.win2.namepanel
    assert panel.assistant_lines[0][2].GetLabel() != "0"
    modals.push(choose(("Gum", "Gustav")))
    panel.edit_name(0)
    assert panel.node.name == ("Gum", "Gustav")
    assert panel.assistant_lines[0][2].GetLabel() == "0"


def test_edit_assignment(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    talk = week(proj, 0)[4]
    dlg = nodeeditdlg.NodeEditDialog(frame, [talk])
    assert dlg.GetTitle() == "Edit assignment"
    page = dlg.win1
    page.tc2.SetValue("Stay awake")
    assert page.node.title_id == 0
    page.tc3.SetValue("10 min.")
    page.spin_button2_up(fake(wx.SpinEvent))
    page.key_own_spin_ctrl(fake(wx.KeyEvent, GetKeyCode=wx.WXK_UP))
    page.key_own_spin_ctrl(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DOWN))
    page.key_own_spin_ctrl(fake(wx.KeyEvent, GetKeyCode=ord("a")))
    assert page.tc3.GetValue() == "11 min."
    page.tc4.SetValue("Talk with questions.")
    page.sc1.SetValue(2)
    dlg.win3.tc1.SetValue("Bring notes")
    page.time_changed(fake(wx.adv.DateEvent))
    modals.push(wx.ID_CANCEL, wx.ID_CANCEL)
    page.choose_title(None)
    page.edit_study(None)
    dlg.commit(ok())
    assert talk.title == "Stay awake"
    assert talk.length[0] == 11
    assert talk.scheme == "Talk with questions."
    assert talk.gap == 2
    assert talk.comment == "Bring notes"
    assert modals.ended == [wx.ID_OK]


def test_edit_unchanged_and_without_parent(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = nodeeditdlg.NodeEditDialog(frame, [week(proj, 0)[3]])
    dlg.commit(ok())
    assert modals.ended == [wx.ID_CANCEL]
    nodeeditdlg.NodeEditDialog(None, [week(proj, 0)[3]]).close_window(
        fake(wx.CommandEvent)
    )


def test_edit_several_assignments(
    frame: wx.Frame, proj: project.Project
) -> None:
    talks = [week(proj, 0)[4], week(proj, 2)[4]]
    talks[1].scheme = "Other"
    dlg = nodeeditdlg.NodeEditDialog(frame, talks)
    assert dlg.GetTitle() == "Edit 2 assignments"
    assert dlg.win1.tc4.GetValue() == conf.JOKER
    dlg.win1.tc2.SetValue("Shared title")
    dlg.commit(ok())
    assert [t.title for t in talks] == ["Shared title"] * 2
    assert talks[1].scheme == "Other"


def test_edit_parts_with_different_studies(
    frame: wx.Frame, proj: project.Project
) -> None:
    parts = [factory.kind(week(proj, n)[4], units.JNode) for n in (0, 2)]
    parts[0].set_study_id(("th", 1, 0))
    parts[1].set_study_id(("th", 2, 3))
    dlg = nodeeditdlg.NodeEditDialog(frame, parts)
    assert dlg.win1.tc5.GetValue() == f"th-{conf.JOKER} §{conf.JOKER}"


def test_edit_assistants_of_several_nodes(
    frame: wx.Frame, proj: project.Project
) -> None:
    conversations = [week(proj, 0)[7], week(proj, 1)[7]]
    dlg = nodeeditdlg.NodeEditDialog(frame, conversations)
    panel = dlg.win2.namepanel
    cmb = panel.assistant_lines[0][1]
    cmb.SetSelection(1)
    panel.combo_box(fake(wx.CommandEvent, GetEventObject=cmb), 1)
    dlg.commit(ok())
    assert conversations[0].assistants == {
        ("Dogwood", "Dora"): panel.asstypes[1][1]
    }


def test_edit_meeting_date_and_type(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    meeting = factory.kind(week(proj, 3)[0], units.MNode)
    dlg = nodeeditdlg.NodeEditDialog(frame, [meeting])
    assert dlg.GetTitle() == "Edit meeting"
    page = dlg.win1
    page.timectrl.SetTime(18, 30, 0)
    new_day = meeting.dt.date() + datetime.timedelta(days=1)
    page.dpc1.SetValue(
        ubase.conv_pydt2wxdt(meeting.dt.replace(day=new_day.day))
    )
    page.date_changed(fake(wx.adv.DateEvent))
    page.cmb1.SetSelection(page.mtypes.index(factory.MODEL))
    dlg.commit(ok())
    assert meeting.dt.date() == new_day
    assert (meeting.dt.hour, meeting.dt.minute) == (18, 30)
    assert meeting.mtyp == factory.MODEL
    assert modals.ended == [wx.ID_OK]


def test_edit_meeting_onto_another_fails(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    meeting = week(proj, 3)[0]
    other = factory.kind(week(proj, 4)[0], units.MNode)
    dlg = nodeeditdlg.NodeEditDialog(frame, [meeting])
    dlg.win1.dpc1.SetValue(ubase.conv_pydt2wxdt(other.dt))
    dlg.commit(ok())
    assert modals.titles() == [
        "Date modification forbidden: Date or time modification not "
        "possible.\nThere is already another meeting!"
    ]
    assert modals.ended == []


def test_edit_time_of_several_meetings(
    frame: wx.Frame, proj: project.Project
) -> None:
    meetings = [factory.kind(week(proj, n)[0], units.MNode) for n in (1, 3)]
    dlg = nodeeditdlg.NodeEditDialog(frame, meetings)
    assert dlg.GetTitle() == "Edit 2 meetings"
    dlg.win1.timectrl.SetTime(18, 0, 0)
    dlg.commit(ok())
    assert [m.dt.hour for m in meetings] == [18, 18]
    assert meetings[0].dt.date() == factory.FIRST_MEETING.date() + (
        datetime.timedelta(weeks=1)
    )


def test_edit_folder_and_mixed_nodes(
    frame: wx.Frame, proj: project.Project
) -> None:
    nodes = week(proj, 0)
    folder = nodeeditdlg.NodeEditDialog(frame, [nodes[3]])
    assert folder.GetTitle() == "Edit folder"
    mixed = nodeeditdlg.NodeEditDialog(frame, [nodes[0], nodes[3]])
    assert mixed.GetTitle() == "Edit 2 nodes"


def test_edit_with_conflict_check(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    conf.opt["warning/atNodeDlg"] = True
    song = week(proj, 0)[1]
    dlg = nodeeditdlg.NodeEditDialog(frame, [song])
    dlg.win1.tc4.SetValue("changed")
    dlg.commit(ok())
    assert song.scheme in {"changed", ""}


# ============================================================================ #
# Name edit panel and dialogs


def test_name_panel_edits_names(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    conversation = week(proj, 0)[7]
    dlg = nameeditdlg.NameEditDialog(frame, conversation)
    panel = dlg.namepanel
    assert panel.get_name_list() == [
        ("Birch", "Berta"),
        ("Dogwood", "Dora"),
        ("", ""),
    ]
    modals.push(choose(("Elm", "Emil")))
    panel.edit_name(1)
    assert ("Elm", "Emil") in panel.node.assistants
    modals.push(choose(("Alder", "Anna")))
    panel.edit_name(0)
    assert panel.node.name == ("Alder", "Anna")
    panel.swap_names(0, 1)
    assert panel.node.name == ("Elm", "Emil")
    panel.swap_names(2, 0)
    panel.swap_names(1, 2)
    panel.swap_names(1, 1)
    panel.remove_name(1)
    panel.remove_name(0)
    assert panel.node.name == ("", "")
    dlg.commit(ok())
    assert dlg.get_name() == ("", "")
    assert ("", "") not in dlg.get_assistants()
    assert conversation.name == ("Birch", "Berta")


def test_name_panel_keeps_assistant_type(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    berta = ("Birch", "Berta")
    read = next(n for n in week(proj, 0) if n.assistants.get(berta) == 2)
    panel = nameeditdlg.NameEditDialog(frame, read).namepanel
    modals.push(choose(("Elm", "Emil")))
    panel.edit_name(1)
    modals.push(choose(("Gum", "Gustav")))
    panel.edit_name(2)
    assert panel.node.assistants == {
        ("Elm", "Emil"): 2,
        ("Gum", "Gustav"): 1,
        ("", ""): 0,
    }


def test_name_panel_refuses_absent_student(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    trip_week = week(proj, 2)[1]
    dlg = nameeditdlg.NameEditDialog(frame, trip_week)
    modals.push(choose(("Alder", "Anton")))
    dlg.namepanel.node.name = ("", "")
    dlg.namepanel.edit_name(0)
    assert modals.titles()[-1] == (
        "Information: Student is not available at this date!"
    )


def test_name_panel_menu_and_new_students(
    frame: StandInFrame, proj: project.Project, modals: Modals
) -> None:
    conversation = week(proj, 0)[7]
    dlg = nameeditdlg.NameEditDialog(frame, conversation)
    panel = dlg.namepanel
    modals.pick("Remove")
    panel.popup_menu(fake(wx.CommandEvent, GetEventObject=panel.btn_menu), 0)
    assert panel.node.name == ("", "")
    assert "Swap with" in modals.menus[-1]
    modals.push(new_student(("Hazel", "Hanna")))
    panel.add_new_student(0)
    assert panel.node.name == ("Hazel", "Hanna")
    modals.push(new_student(("Hazel", "Hugo")))
    panel.add_new_student(1)
    assert ("Hazel", "Hugo") in panel.node.assistants
    assert frame.modified == [True, True]
    lines = panel.assistant_lines
    modals.pick("Edit")
    panel.popup_menu(fake(wx.CommandEvent, GetEventObject=lines[1][4]), 2)
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))


def test_name_choice_dialog(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    students = list(proj.students)
    dlg = nameeditdlg.NameChoiceDialog(frame, students, week(proj, 0)[7])
    names = [a.s.name for a in dlg.namelist.get_all_data()]
    assert ("Fir", "Frida") not in names
    dlg.select_names([("Gum", "Gustav"), ("Elm", "Emil")])
    dlg.cache_changed(fake(wx.ListEvent))
    assert dlg.st1.GetLabel().startswith("2 names")
    assert len(dlg.get_selected_students()) == 2
    dlg.clear_names(None)
    dlg.cache_changed(fake(wx.ListEvent))
    assert dlg.st1.GetLabel() == "No names selected"
    for _ in range(3):
        dlg.toggle_student_scope(None)
    assert conf.opt["nedlg/studentScope"] in {0, 1, 2}
    modals.push(new_student(("Hazel", "Hanna")))
    dlg.add_new_student(None)
    assert dlg.get_selected_names() == [("Hazel", "Hanna")]
    assert dlg.namelist.OnGetItemImage(0) >= -1
    dlg.namelist.OnGetItemAttr(0)
    dlg.commit(ok())
    everyone = nameeditdlg.NameChoiceDialog(None, students, hide_archived=False)
    assert ("Fir", "Frida") in [
        a.s.name for a in everyone.namelist.get_all_data()
    ]
    everyone.close_window(fake(wx.CommandEvent))
    flush_events()


def test_student_model_used(proj: project.Project) -> None:
    assert isinstance(proj.students.get(("Gum", "Gustav")), units.Student)
