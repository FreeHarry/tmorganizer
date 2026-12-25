"""Tests for the student edit dialog."""

import wx

from tests.conftest import Modals, fake, flush_events
from tmorganizer import conf
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import studenteditdlg as sed

# ============================================================================ #
# Helpers


def student(proj: project.Project, name: tuple[str, str]) -> units.Student:
    """Return the project student ``name``."""
    found = proj.students.get(name)
    assert found is not None
    return found


# ============================================================================ #
# Tests


def test_prio_string() -> None:
    assert sed.get_prio_string(-31) == "*"
    assert sed.get_prio_string(0) == "[ Standard ]"
    assert sed.get_prio_string(3) == "[+30%]"


def test_combined_student_marks_differences(proj: project.Project) -> None:
    anton = student(proj, ("Alder", "Anton"))
    anna = student(proj, ("Alder", "Anna"))
    assert sed.build_combined_student([anton]) is anton
    combined = sed.build_combined_student([anton, anna])
    assert combined.male == wx.CHK_UNDETERMINED
    assert combined.congregation == anton.congregation
    groups = sed.build_combined_student_groups([anton, anna])
    assert groups[1] == wx.CHK_UNDETERMINED
    assert groups[2] is False


def test_edit_single_student(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    carl = student(proj, ("Cedar", "Carl"))
    dlg = sed.StudentEditDialog(frame, [carl])
    flush_events()
    page = dlg.win1
    page.tc1.SetValue("Cypress")
    assert "Cypress" in dlg.GetTitle()
    page.gen_firstname_abbreviation(None)
    assert page.tc3.GetValue()
    page.tc3.SetValue("B.")
    page.apply_from_proj_properties(None)
    assert page.tc4.GetValue() == "Example Congregation"
    page.cb2.Set3StateValue(wx.CHK_CHECKED)
    page.check_box(fake(wx.CommandEvent, GetEventObject=page.cb2))
    assert page.cb1.Get3StateValue() == wx.CHK_UNCHECKED
    dlg.win3.slider.SetValue(2)
    dlg.win3.change_priority(None)
    assert dlg.win3.scroll_label.GetLabel() == "[+20%]"
    dlg.win3.slider_left_double(None)
    modals.push(wx.ID_YES)
    evt = wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK)
    dlg.commit(evt)
    assert carl.name == ("Cypress", "Carl")
    assert carl.female
    assert not carl.male
    assert modals.titles()[-1].startswith("Synchronize?")
    assert modals.ended == [wx.ID_OK]
    names = {n.name for n in proj.meetings.sorted(subnodes=True)}
    assert ("Cypress", "Carl") in names


def test_priority_is_only_mixed_for_several(
    frame: wx.Frame, proj: project.Project
) -> None:
    anna = student(proj, ("Alder", "Anna"))
    carl = student(proj, ("Cedar", "Carl"))
    assert sed.StudentEditDialog(frame, [carl]).win3.slider.GetMin() == -30
    slider = sed.StudentEditDialog(frame, [anna, carl]).win3.slider
    assert slider.GetValue() == slider.GetMin() == -31


def test_edit_rejects_empty_and_existing_names(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    carl = student(proj, ("Cedar", "Carl"))
    dlg = sed.StudentEditDialog(frame, [carl])
    dlg.win1.tc1.SetValue("")
    dlg.commit(wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK))
    dlg.win1.tc1.SetValue("Alder")
    dlg.win1.tc2.SetValue("Anna")
    dlg.commit(wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK))
    assert modals.titles() == [
        "Error: Student has no name!",
        "Error: Student exists already!",
    ]
    assert modals.ended == []


def test_edit_unchanged_cancels(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = sed.StudentEditDialog(frame, [student(proj, ("Elm", "Emil"))])
    dlg.commit(wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK))
    assert modals.ended == [wx.ID_CANCEL]


def test_new_and_duplicate_student(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    new = units.Student()
    dlg = sed.StudentEditDialog(frame, [new], "New")
    assert dlg.GetTitle() == "New"
    dlg.win1.tc1.SetValue("Hazel")
    dlg.win1.tc2.SetValue("Hanna")
    dlg.win2.ctrls[3].SetValue(True)
    dlg.commit(wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK))
    assert new.name == ("Hazel", "Hanna")
    assert new.groups == {4}
    copy = student(proj, ("Elm", "Emil")).get_deepcopy()
    dup = sed.StudentEditDialog(frame, [copy], duplicate=True)
    dup.win1.tc2.SetValue("Erik")
    dup.commit(wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK))
    assert copy.name == ("Elm", "Erik")
    assert modals.ended == [wx.ID_OK, wx.ID_OK]


def test_edit_multiple_students(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    anton = student(proj, ("Alder", "Anton"))
    anna = student(proj, ("Alder", "Anna"))
    dlg = sed.StudentEditDialog(frame, [anton, anna])
    assert dlg.GetTitle() == "Edit 2 students"
    assert not dlg.win1.tc1.IsEnabled()
    dlg.win1.tc5.SetValue("+11 111")
    dlg.win3.cmb1.SetSelection(dlg.win3.modes.index(2))
    dlg.win2.ctrls[0].Set3StateValue(wx.CHK_CHECKED)
    dlg.win1.cb1.Set3StateValue(wx.CHK_UNDETERMINED)
    dlg.win1.check_box(fake(wx.CommandEvent, GetEventObject=dlg.win1.cb1))
    dlg.commit(wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_OK))
    assert anton.phone_no == anna.phone_no == "+11 111"
    assert anton.mode == anna.mode == 2
    assert 1 in anna.groups
    assert 3 in anton.groups
    assert anton.male
    assert not anna.male
    dlg.close_window(wx.CommandEvent(wx.wxEVT_BUTTON, wx.ID_CANCEL))
    assert modals.ended == [wx.ID_OK, wx.ID_CANCEL]


def test_joker_values_are_marked(
    frame: wx.Frame, proj: project.Project
) -> None:
    anton = student(proj, ("Alder", "Anton"))
    dora = student(proj, ("Dogwood", "Dora"))
    dora.comment = "x"
    dlg = sed.StudentEditDialog(frame, [anton, dora])
    assert dlg.win3.modes[0] == conf.JOKER or dlg.win3.modes[0] == 1
    assert dlg.win1.tc7.GetValue() == conf.JOKER
    sed.StudentEditDialog(None, [anton]).close_window(fake(wx.CommandEvent))
