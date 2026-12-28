"""Tests for the meeting import dialog and other small dialogs."""

import datetime
from collections.abc import Callable

import pytest
import wx

from tests import factory
from tests.conftest import Modals, fake, flush_events
from tmorganizer import conf, mailing
from tmorganizer.core import project, units
from tmorganizer.ui import mainwin
from tmorganizer.ui.dialogs import (
    addmeetingdlg,
    conflictdlg,
    importdlg,
    mailformatdlg,
    propdlg,
    renamedlg,
)

# ============================================================================ #
# Helpers


def epub_meetings(
    proj: project.Project,
) -> list[tuple[units.MNode, dict[str, list[str]]]]:
    """Return import data: one new, one equal and one unequal meeting."""
    existing = sorted(m for m in proj.meetings if m.mtyp == factory.LMM)
    later = factory.FIRST_MEETING + datetime.timedelta(weeks=52)
    unequal = units.MNode(existing[1].get_dt())
    unequal.add_child(units.FNode("Extra section"))
    return [
        (factory.make_meeting(later), {"language": ["en"]}),
        (factory.make_meeting(existing[0].get_dt()), {}),
        (unequal, {"language": ["en"]}),
    ]


def import_dialog(
    frame: wx.Frame, proj: project.Project
) -> importdlg.ImportDialog:
    """Return an import dialog with its list filled."""
    dlg = importdlg.ImportDialog(frame, "Import", epub_meetings(proj), 1)
    flush_events()
    return dlg


def select_states(dlg: importdlg.ImportDialog, *states: int) -> None:
    """Select the meetings whose import state is one of ``states``."""
    dlg.importlist.select_all(False)
    dlg.importlist.select_by_function(lambda d: d.get_state() in states)


# ============================================================================ #
# Meeting import


def test_import_states(frame: wx.Frame, proj: project.Project) -> None:
    dlg = import_dialog(frame, proj)
    states = sorted(d.get_state_str() for d in dlg.importlist.get_all_data())
    assert states == ["Existing", "Existing, unequal!", "New"]
    for item_id in range(dlg.importlist.GetItemCount()):
        assert dlg.importlist.OnGetItemAttr(item_id)
        assert dlg.importlist.OnGetItemImage(item_id) >= 0
    data = dlg.importlist.get_all_data()[0]
    assert data.get_dt_str()
    assert data.lang in {"en", "Unknown"}


def test_import_time_and_selection(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = import_dialog(frame, proj)
    dlg.time_changed(fake(wx.CommandEvent))
    assert modals.titles()[-1].startswith("Information")
    dlg.cache_changed(fake(wx.ListEvent))
    assert not dlg.cmb1.IsEnabled()
    select_states(dlg, 0)
    dlg.cache_changed(fake(wx.ListEvent))
    assert dlg.cmb1.IsEnabled()
    dlg.cmb1.SetSelection(2)
    dlg.timectrl.SetTime(18, 30, 15)
    dlg.time_changed(fake(wx.CommandEvent))
    (meeting,) = dlg.get_sel_meetings()
    assert meeting.get_dt().weekday() == 2
    assert (meeting.get_dt().hour, meeting.get_dt().minute) == (18, 30)


def test_import_commit(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = import_dialog(frame, proj)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    select_states(dlg, 2)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert len(modals.titles()) == 2
    select_states(dlg, 0, 1)
    modals.push(wx.ID_NO)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert not modals.ended
    dlg.cmb3.SetSelection(2)
    modals.push(wx.ID_YES)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert modals.ended == [wx.ID_OK]
    new, updated, unequal = dlg.get_sel_sep_meetings()
    assert (len(new), len(updated), unequal) == (1, 1, [])
    assert conf.get_active_project().attributes["cur_mimp_tvalues"][1][3] == 2
    gaps = [n.gap for n in new[0].iter_all() if isinstance(n, units.JNode)]
    assert 2 in gaps


# ============================================================================ #
# Project properties


def enter(value: str) -> Callable[[wx.Dialog], int]:
    """Return an answer for a name dialog entering ``value``."""

    def answer(dlg: wx.Dialog) -> int:
        factory.kind(dlg, renamedlg.NameDialog).tc1.SetValue(value)
        return wx.ID_OK

    return answer


def properties(
    frame: wx.Frame, proj: project.Project
) -> propdlg.PropertiesDialog:
    """Return a properties dialog of the project with its lists filled."""
    dlg = propdlg.PropertiesDialog(frame, proj.properties, page=1)
    flush_events()
    return dlg


def select_value(page: propdlg.Categories, value: object) -> None:
    """Select only the category row showing ``value``."""
    page.categorylist.select_all(False)
    page.categorylist.select_by_function(lambda d: d.value == value)


def test_properties_general_and_notes(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = properties(frame, proj)
    dlg.win1.tc1.SetValue("Example South")
    dlg.win1.tc2.SetValue("New description")
    dlg.win5.tc1.SetValue("New notes")
    dlg.win5.cb1.SetValue(True)
    dlg.page_changed(fake(wx.BookCtrlEvent))
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert proj.properties["congregation"] == "Example South"
    gustav = factory.present(proj.students.get(("Gum", "Gustav")))
    assert gustav.congregation == "Example North"
    assert proj.properties["notes"] == "New notes"
    assert conf.opt["props/showNotesAtOpen"] is True
    assert dlg.is_modify
    assert modals.ended == [wx.ID_OK]


def test_properties_unchanged(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = properties(frame, proj)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert not dlg.is_modify
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))
    assert modals.ended[-1] == wx.ID_CANCEL


def test_properties_category_renames(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dora = factory.present(proj.students.get(("Dogwood", "Dora")))
    talk = next(n for n in proj.meetings.sorted(True) if n.typ == 6)
    talk.typ = "Interview"
    conversation = next(n for n in proj.meetings.sorted(True) if n.assistants)
    dlg = properties(frame, proj)
    page = dlg.win2
    modals.pick("Add assistant type")
    modals.push(enter("Helper"))
    page.popup_menu(fake(wx.CommandEvent, GetEventObject=page.tb1))
    assistant = next(iter(conversation.assistants))
    conversation.assistants[assistant] = "Helper"

    for old, new in (
        ("Readers", "Lectors"),
        ("Interview", "Talk show"),
        ("Helper", "Partner"),
    ):
        select_value(page, old)
        modals.push(enter(new))
        page.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    select_value(page, "Lectors")
    modals.push(enter("Lectors"))
    page.rename_item()
    assert modals.titles()[-1] == "Rename student group"
    select_value(page, 1)
    page.rename_item()
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert "Lectors" in dora.groups
    assert talk.typ == "Talk show"
    assert conversation.assistants[assistant] == "Partner"
    assert "Lectors" in proj.properties["categories"].sgroups


def test_properties_category_add_and_delete(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dora = factory.present(proj.students.get(("Dogwood", "Dora")))
    talk = next(n for n in proj.meetings.sorted(True) if n.typ == 6)
    talk.typ = "Interview"
    dlg = properties(frame, proj)
    page = dlg.win2
    for title, name in (
        ("Student groups", "Cleaners"),
        ("Assignment types", "Video"),
        ("Assistant types", "Helper"),
    ):
        select_value(page, title)
        modals.push(enter(name))
        page.rename_item()
    modals.push(enter("Cleaners"))
    page.add_student_group()
    assert modals.titles()[-1].startswith("Error")
    page.categorylist.select_all(False)
    page.delete_items()
    page.categorylist.select_by_function(
        lambda d: d.value in {"Readers", "Interview", "Helper", 1}
    )
    modals.push(wx.ID_NO, wx.ID_YES)
    page.delete_items()
    page.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DELETE))
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert "Readers" not in dora.groups
    assert talk.typ == 0
    categories = proj.properties["categories"]
    assert "Cleaners" in categories.sgroups
    assert "Video" in categories.atypes
    assert "Helper" not in categories.asstypes


@pytest.mark.parametrize(("category", "name"), [(0, "Hosts"), (2, "Partner")])
def test_properties_added_category_is_active(
    frame: wx.Frame, proj: project.Project, category: int, name: str
) -> None:
    dlg = properties(frame, proj)
    dlg.win2.add_item(category, name=name)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    categories = proj.properties["categories"]
    bufs = [categories.sgroups, categories.atypes, categories.asstypes]
    assert bufs[category][name] is True


def test_properties_studies(frame: wx.Frame, proj: project.Project) -> None:
    conf.opt["props/activeStudySrc"] = "th"
    dlg = properties(frame, proj)
    page = dlg.win3
    page.tview.SetValue("  1. Reading   aloud \n\n- Good  questions")
    page.trim_studies(None)
    assert page.tview.GetValue() == "Reading aloud\nGood questions"
    page.check_box1(fake(wx.CommandEvent, IsChecked=False))
    other = 1 - page.cursel
    page.cmb1.SetSelection(other)
    page.combo_box1(fake(wx.CommandEvent))
    page.check_box1(fake(wx.CommandEvent, IsChecked=True))
    page.focus_text_view()
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert proj.properties["studies"]["th"] == [
        "Reading aloud",
        "Good questions",
    ]
    assert conf.opt["props/activeStudySrc"] == conf.STUDY_SOURCES_LIST[other]


def test_properties_topics(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = properties(frame, proj)
    page = dlg.win4
    assert page.cursel == "Public talks"
    page.tview.SetValue(" 12. Hope  for everyone\n\n3 Peace")
    page.trim_topics(None)
    modals.push(enter("Service talks"))
    page.add_category()
    page.tview.SetValue("Zeal")
    page.combo_box1(fake(wx.CommandEvent, GetString="Public talks"))
    assert page.tview.GetValue() == "Hope for everyone\nPeace"
    modals.push(enter("Talks"))
    page.rename_category()
    modals.push(wx.ID_NO)
    page.delete_category()
    page.combo_box1(fake(wx.CommandEvent, GetString="Service talks"))
    modals.push(wx.ID_YES)
    page.delete_category()
    page.focus_text_view()
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert proj.properties["topics"] == {
        "Talks": ["Hope for everyone", "Peace"]
    }


def test_properties_cleared_topics_stay_cleared(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = properties(frame, proj)
    dlg.win4.tview.SetValue("")
    modals.push(enter("Service talks"))
    dlg.win4.add_category()
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert proj.properties["topics"] == {
        "Public talks": [],
        "Service talks": [],
    }


def test_properties_same_topic_name_is_no_collision(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = properties(frame, proj)

    def confirm(edit: wx.Dialog) -> int:
        assert isinstance(edit, renamedlg.NameDialog)
        edit.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
        return wx.ID_OK

    modals.push(confirm)
    dlg.win4.rename_category()
    assert modals.titles() == ["Rename category"]
    assert dlg.win4.cursel == "Public talks"


@pytest.mark.parametrize(
    ("end", "days"),
    [
        (datetime.datetime(2027, 1, 19, 19), [11, 14, 18]),
        (datetime.datetime(2027, 1, 21, 19), [11, 14, 18, 21]),
    ],
)
def test_weekly_dates_include_the_last_week(
    monkeypatch: pytest.MonkeyPatch,
    mainframe: mainwin.BaseFrame,
    end: datetime.datetime,
    days: list[int],
) -> None:
    dlg = addmeetingdlg.AddMeetingDialog(mainframe.schedulepanel)
    start = datetime.datetime(2027, 1, 7, 19)  # a Thursday
    for name, value in {
        "get_start": start,
        "get_end": end,
        "get_end_mode": 1,
        "get_interval": 1,
        "get_interval_mode": 0,
        "get_week_days": [0, 3],
    }.items():
        monkeypatch.setattr(dlg, name, lambda value=value: value)
    assert [d.day for d in dlg.get_dates()] == [7, *days]


def test_new_meetings_get_the_type_of_the_model(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    models = conf.get_active_project().mmodels.models
    models["Mine"] = units.MNode(title="Own")
    models["Mine"].mtyp = factory.WEEKEND
    dlg = addmeetingdlg.AddMeetingDialog(mainframe.schedulepanel)
    supplied = ["Duty Roster", "Memorial", "Weekend Meeting"]
    assert dlg.cmb1.GetStrings() == [factory.MODEL, "Mine", *supplied]
    for name, mtyp, title in (
        ("Weekend Meeting", factory.WEEKEND, ""),
        ("Mine", factory.WEEKEND, "Own"),
        (factory.MODEL, factory.MODEL, "Isaiah 1-2"),
        ("Brand new", "Brand new", ""),
    ):
        dlg.cmb1.SetValue(name)
        meeting = dlg.get_new_meetings()[0]
        assert (meeting.mtyp, meeting.title) == (mtyp, title)

    evt = fake(wx.CommandEvent, GetId=wx.ID_OK)
    dlg.cmb1.SetValue("Weekend Meeting")
    dlg.commit(evt)
    assert dlg.is_modify
    assert len(models["Weekend Meeting"].children) == 3
    dlg = addmeetingdlg.AddMeetingDialog(mainframe.schedulepanel)
    assert dlg.cmb1.GetStrings().count("Weekend Meeting") == 1


def test_supplied_model_adds_its_assignment_types(
    mainframe: mainwin.BaseFrame,
) -> None:
    atypes = conf.get_active_project().properties["categories"].atypes
    assert "Service" not in atypes
    dlg = addmeetingdlg.AddMeetingDialog(mainframe.schedulepanel)
    dlg.cmb1.SetValue("Duty Roster")
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert atypes["Service"] == 1


def test_properties_topics_empty(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    proj.properties["topics"].clear()
    dlg = properties(frame, proj)
    page = dlg.win4
    assert page.cursel == ""
    page.delete_category()
    page.tview.SetValue("Loose topic")
    modals.push(wx.ID_YES)
    page.delete_category()
    assert page.tview.IsEmpty()
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert proj.properties["topics"] == {}


# ============================================================================ #
# Mail format


def test_mail_format_dialog(frame: wx.Frame, offline: list[str]) -> None:
    dlg = mailformatdlg.MailFormatDialog(
        frame, "Format", "Subject", "<p>Body</p>"
    )
    dlg.preview_html(None)
    (url,) = offline
    assert url.startswith("file:")
    assert url.endswith(".html")
    dlg.set_defaults(None)
    assert dlg.get_subject()
    assert dlg.get_html_message() == mailing.get_default_msg()
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    dlg.Destroy()


def test_mail_format_defaults_ignore_own_texts(
    frame: wx.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(
        conf.opt, "email/notifySubj", {conf.GUI_LANGUAGE: "Mine"}
    )
    dlg = mailformatdlg.MailFormatDialog(frame, "Format", "Mine", "")
    dlg.set_defaults(None)
    assert dlg.get_subject() == mailing.get_default_subject()


@pytest.mark.parametrize(
    ("subject", "message", "line"),
    [("{{ n_name }", "<p></p>", 1), ("Hi", "<p>\n{% if %}</p>", 2)],
)
def test_mail_format_reports_syntax_errors(
    frame: wx.Frame, modals: Modals, subject: str, message: str, line: int
) -> None:
    dlg = mailformatdlg.MailFormatDialog(frame, "Format", subject, message)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert f"Error in line {line}:" in modals.titles()[-1]
    assert dlg  # still open
    dlg.Destroy()


# ============================================================================ #
# Conflicts


def lmm_week(proj: project.Project, n: int) -> list[units.Node]:
    """Return the meeting and nodes of meeting week ``n``."""
    meetings = sorted(m for m in proj.meetings if m.mtyp == factory.LMM)
    return [meetings[n], *meetings[n]]


def conflicting(proj: project.Project) -> units.Node:
    """Return a changed reading that triggers every kind of warning."""
    reading = lmm_week(proj, 2)[5].get_deepcopy()
    reading.name = ("Alder", "Anton")
    reading.assistants = {("Dogwood", "Dora"): 1, ("Cedar", "Clara"): 2}
    day = reading.get_dt().date()
    dora = factory.present(proj.students.get(("Dogwood", "Dora")))
    dora.absences[day, day] = ""
    anton = factory.present(proj.students.get(("Alder", "Anton")))
    anton.amsg = "Only short parts"
    return reading


def test_conflicts_shown(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    conf.opt["warning/forAssigned"] = True
    reading = conflicting(proj)
    shown = []

    def inspect(dialog: wx.Dialog) -> int:
        dlg = factory.kind(dialog, conflictdlg.ConflictDialog)
        lst = dlg.conflictlist
        for item_id in range(lst.GetItemCount()):
            data = lst.get_data_from_index(item_id)
            shown.append((data.ctyp, data.get_conflict_msg()))
            assert lst.OnGetItemImage(item_id) >= 0
            assert data.get_name2typ()
        dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
        return wx.ID_OK

    modals.push(inspect)
    assert conflictdlg.find_conflicts(frame, reading) is False
    assert {ctyp for ctyp, _ in shown} == {1, 2, 3, 4}
    assert all(msg for _, msg in shown)
    assert conflictdlg.find_conflicts(frame, reading) is True
    assert conflictdlg.find_conflicts(None, reading) is True
    assert conflictdlg.find_conflicts(None, reading, ign_amsg=True) is True


def test_conflicts_ignore_kept_names(
    frame: wx.Frame, proj: project.Project
) -> None:
    conf.opt["warning/forAssigned"] = False
    assert conflictdlg.find_conflicts(frame, lmm_week(proj, 2)[5]) is False


def test_conflicts_when_swapping(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    conf.opt["warning/forAssigned"] = False
    original = lmm_week(proj, 2)[5]
    reading = conflicting(proj)
    other = lmm_week(proj, 4)[4]
    assert conflictdlg.find_conflicts(frame, reading, other) is True
    assert modals.titles()[-1].startswith("Warnings when swapping")
    with pytest.raises(ValueError, match="More than 2"):
        conflictdlg.find_conflicts(frame, reading, other, original)
