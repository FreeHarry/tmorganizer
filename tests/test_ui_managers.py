"""Tests for the absence, blocker and meeting model managers."""

import datetime
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest
import wx
import wx.adv

from tests import factory
from tests.conftest import Evt, Modals, fake, flush_events
from tmorganizer import conf
from tmorganizer.core import mmodelfile, project, units
from tmorganizer.ui.dialogs import (
    absenceeditdlg,
    blockereditdlg,
    mmodeleditdlg,
    nameeditdlg,
    propdlg,
    renamedlg,
)
from tmorganizer.ui.manager import (
    absencemanager,
    blockermanager,
    mmodelmanager,
    nodemanager,
    studentmanager,
)

DAY = datetime.date(2027, 3, 1)
OLD = (datetime.date(2025, 1, 1), datetime.date(2025, 1, 1))


# ============================================================================ #
# Helpers


def dates(
    start: datetime.date | None, end: datetime.date | None, comment: str = ""
) -> Callable[[wx.Dialog], int]:
    """Return an answer for an absence or blocker edit dialog.

    A `None` date keeps the picker value.
    """

    def answer(dlg: wx.Dialog) -> int:
        edits = (
            absenceeditdlg.AbsenceEditDialog,
            blockereditdlg.BlockerEditDialog,
        )
        assert isinstance(dlg, edits)
        for picker, day in ((dlg.dpc1, start), (dlg.dpc2, end)):
            if day:
                wxdt = wx.DateTime.FromDMY(day.day, day.month - 1, day.year)
                picker.SetValue(wxdt)
        dlg.tc2.SetValue(comment)
        return wx.ID_OK

    return answer


def named(proj: project.Project, *names: units.Name) -> list[units.Student]:
    """Return the students called ``names``."""
    return [factory.present(proj.students.get(n)) for n in names]


# ============================================================================ #
# Absences


def absences(frame: wx.Frame) -> absencemanager.AbsenceManager:
    """Return an absence manager with its list filled."""
    dlg = absencemanager.AbsenceManager(frame)
    dlg.update_absence_list()
    return dlg


# ============================================================================ #
# Tests


def test_absence_insert_and_overwrite(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = absences(frame)
    dlg.absencelist.select_by_function(lambda d: d.comment == "Old")

    def with_berta(edit: wx.Dialog) -> int:
        assert isinstance(edit, absenceeditdlg.AbsenceEditDialog)
        edit.students.append(
            factory.present(proj.students.get(("Birch", "Berta")))
        )
        return dates(DAY, DAY, "Holiday")(edit)

    modals.push(with_berta)
    dlg.insert_absences(None)
    anton, berta = named(proj, ("Alder", "Anton"), ("Birch", "Berta"))
    assert anton.absences[DAY, DAY] == "Holiday"
    assert berta.absences[DAY, DAY] == "Holiday"
    modals.push(dates(DAY, DAY, "Again"), wx.ID_NO, wx.ID_YES)
    dlg.insert_absences(None)
    assert sorted({anton.absences[DAY, DAY], berta.absences[DAY, DAY]}) == [
        "Again",
        "Holiday",
    ]
    assert dlg.is_modify


def test_absence_edit_keeps_different_dates(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = absences(frame)
    (anton,) = named(proj, ("Alder", "Anton"))
    ranges = set(anton.absences)
    assert len(ranges) == 2
    dlg.absencelist.select_all(True)
    modals.push(dates(None, None, "Shared"))
    dlg.edit_absences(None)
    assert set(anton.absences) == ranges
    assert set(anton.absences.values()) == {"Shared"}


def test_absence_edit_dates_and_comment(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = absences(frame)
    (anton,) = named(proj, ("Alder", "Anton"))
    dlg.absencelist.select_by_function(lambda d: d.comment == "Old")
    later = DAY + datetime.timedelta(days=3)
    modals.push(dates(later, DAY, "Moved"))
    dlg.absence_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    assert OLD not in anton.absences
    assert anton.absences[later, later] == "Moved"
    dlg.absencelist.select_by_function(lambda d: d.comment == "Moved")
    modals.push(dates(later, later, "Moved"))
    dlg.edit_absences(None)
    assert dlg.absencelist.GetSelectedItemCount() == 1


def test_absence_edit_students(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = absences(frame)
    anton, carl = named(proj, ("Alder", "Anton"), ("Cedar", "Carl"))
    dlg.absencelist.select_by_function(lambda d: d.comment == "Old")

    def swap(edit: wx.Dialog) -> int:
        assert isinstance(edit, absenceeditdlg.AbsenceEditDialog)
        edit.students = [carl]
        return wx.ID_OK

    modals.push(swap)
    dlg.edit_absences(None)
    assert OLD not in anton.absences
    assert carl.absences[OLD] == "Old"


def test_absence_edit_adds_student_with_mixed_comments(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = absences(frame)
    anton, carl = named(proj, ("Alder", "Anton"), ("Cedar", "Carl"))
    dlg.absencelist.select_by_function(lambda d: d.student is anton)

    def add_carl(edit: wx.Dialog) -> int:
        assert isinstance(edit, absenceeditdlg.AbsenceEditDialog)
        edit.students.append(carl)
        return wx.ID_OK

    modals.push(add_carl)
    dlg.edit_absences(None)
    assert len(carl.absences) == 1
    assert next(iter(carl.absences.values())) in ("Old", "Trip")


def test_absence_delete_and_clear(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = absences(frame)
    (anton,) = named(proj, ("Alder", "Anton"))
    count = dlg.absencelist.GetItemCount()
    dlg.del_absences(None)
    dlg.absencelist.select_by_function(lambda d: d.comment == "Trip")
    modals.push(wx.ID_NO, wx.ID_YES)
    dlg.del_absences(None)
    dlg.absence_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DELETE))
    assert dlg.absencelist.GetItemCount() == count - 1
    modals.push(wx.ID_NO, wx.ID_YES)
    dlg.clear_absences(None)
    assert OLD in anton.absences
    dlg.clear_absences(None)
    assert OLD not in anton.absences
    dlg.clear_absences(None)
    dlg.absence_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F5))
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))
    assert modals.ended[-1] == wx.ID_CANCEL


def test_absence_edit_dialog(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = absenceeditdlg.AbsenceEditDialog(frame, "Absence")
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert modals.titles()[-1].startswith("Information")
    dates(DAY + datetime.timedelta(days=2), DAY)(dlg)
    dlg.start_date_changed(fake(wx.adv.DateEvent))
    assert dlg.get_end_date() == DAY + datetime.timedelta(days=2)
    dlg.duplicate_date(fake(wx.MouseEvent))

    def pick_dora(choice: wx.Dialog) -> int:
        assert isinstance(choice, nameeditdlg.NameChoiceDialog)
        choice.select_names([("Dogwood", "Dora")])
        return wx.ID_OK

    modals.push(pick_dora)
    dlg.edit_names(None)
    assert dlg.tc1.GetValue()
    assert dlg.get_students() == named(proj, ("Dogwood", "Dora"))

    def pick_all(choice: wx.Dialog) -> int:
        assert isinstance(choice, nameeditdlg.NameChoiceDialog)
        choice.select_names([s.name for s in proj.students])
        return wx.ID_OK

    modals.push(pick_all)
    dlg.edit_names(None)
    assert set(dlg.get_students()) == set(proj.students)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert modals.ended[-1] == wx.ID_OK
    dlg.Destroy()


# ============================================================================ #
# Blockers


def blockers(frame: wx.Frame) -> blockermanager.BlockerManager:
    """Return a blocker manager listing expired blockers too."""
    conf.opt["blist/showExpired"] = True
    dlg = blockermanager.BlockerManager(frame)
    dlg.update_blocker_list()
    return dlg


def test_blocker_insert(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = blockers(frame)
    modals.push(dates(DAY, DAY, "Convention"))
    dlg.insert_blocker(None)
    assert proj.mblocker.blockers[0, DAY, DAY] == "Convention"
    modals.push(dates(DAY, DAY, "Again"), wx.ID_NO)
    dlg.insert_blocker(None)
    assert modals.titles()[-1].endswith(", All' exists already.\nOverwrite?")
    modals.push(dates(DAY, DAY, "Again"), wx.ID_YES)
    dlg.insert_blocker(None)
    assert proj.mblocker.blockers[0, DAY, DAY] == "Again"
    assert dlg.is_modify


def test_blocker_edit(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = blockers(frame)
    proj.mblocker.blockers[0, DAY, DAY] = "Other"
    dlg.update_blocker_list()
    dlg.blockerlist.select_by_function(lambda d: d.comment == "Other")

    def to_model(edit: wx.Dialog) -> int:
        assert isinstance(edit, blockereditdlg.BlockerEditDialog)
        edit.cmb1.SetSelection(edit.mtypes.index(factory.MODEL))
        return dates(DAY, DAY + datetime.timedelta(days=1), "Moved")(edit)

    modals.push(to_model)
    dlg.blocker_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    moved = (factory.MODEL, DAY, DAY + datetime.timedelta(days=1))
    assert proj.mblocker.blockers[moved] == "Moved"
    assert (0, DAY, DAY) not in proj.mblocker.blockers

    dlg.blockerlist.select_all(True)
    modals.push(wx.ID_OK)
    dlg.edit_blockers(None)
    modals.push(dates(None, None, "Shared"))
    dlg.edit_blockers(None)
    assert set(proj.mblocker.blockers.values()) == {"Shared"}


def test_blocker_edit_keeps_selection_if_refused(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = blockers(frame)
    later = DAY + datetime.timedelta(days=1)
    proj.mblocker.blockers[0, DAY, DAY] = "One"
    proj.mblocker.blockers[0, later, later] = "Two"
    dlg.update_blocker_list()
    dlg.blockerlist.select_by_function(lambda d: d.comment in ("One", "Two"))

    # The second one is moved, the first refuses to overwrite
    def answer(edit: wx.Dialog) -> int:
        assert isinstance(edit, blockereditdlg.BlockerEditDialog)
        assert edit.start is edit.end is None
        edit.cmb1.SetSelection(edit.mtypes.index(factory.MODEL))
        return dates(None, None, conf.JOKER)(edit)

    proj.mblocker.blockers[factory.MODEL, DAY, DAY] = "Three"
    modals.push(answer, wx.ID_NO)
    dlg.edit_blockers(None)
    comments = {d.comment for d in dlg.blockerlist.get_selections_data()}
    assert comments == {"One", "Two"}
    assert proj.mblocker.blockers[0, DAY, DAY] == "One"
    assert proj.mblocker.blockers[factory.MODEL, later, later] == "Two"


def test_blocker_delete_and_expired(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = blockers(frame)
    dlg.del_blockers(None)
    dlg.blockerlist.select_all(True)
    modals.push(wx.ID_NO, wx.ID_YES)
    dlg.del_blockers(None)
    assert proj.mblocker.blockers
    dlg.blocker_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DELETE))
    assert not proj.mblocker.blockers
    dlg.show_expired_item.Toggle(False)
    dlg.show_expired_blocker(None)
    assert conf.opt["blist/showExpired"] is False
    dlg.blocker_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F5))
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))


def test_blocker_edit_dialog(frame: wx.Frame, proj: project.Project) -> None:
    dlg = blockereditdlg.BlockerEditDialog(frame, "Blocker", mtyp="Unknown")
    assert dlg.get_mtyp() == "Unknown"
    dates(DAY + datetime.timedelta(days=2), DAY)(dlg)
    dlg.start_date_changed(fake(wx.adv.DateEvent))
    dlg.duplicate_date(fake(wx.MouseEvent))
    assert dlg.get_end_date() == DAY + datetime.timedelta(days=2)
    dlg.disable_mtyp_and_dates_edit()
    assert not dlg.cmb1.IsEnabled()
    dates(DAY, None)(dlg)
    dlg.duplicate_date(fake(wx.MouseEvent))
    assert dlg.get_end_date() == DAY + datetime.timedelta(days=2)
    dlg.Destroy()


# ============================================================================ #
# Meeting models


def rename_to(value: str) -> Callable[[wx.Dialog], int]:
    """Return an answer for a name dialog entering ``value``."""

    def answer(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, renamedlg.NameDialog)
        dlg.tc1.SetValue(value)
        return wx.ID_OK

    return answer


def test_mmodel_add_rename_delete(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = mmodelmanager.MModelManager(frame)
    dlg.update_list()
    modals.push(rename_to("Weekend model"))
    dlg.add_item(None)
    modals.push(rename_to(factory.MODEL))
    dlg.add_item(None)
    assert modals.titles()[-1].startswith("Error")
    assert "Weekend model" in proj.mmodels.models

    day = factory.FIRST_MEETING.date()
    proj.mblocker.blockers[factory.MODEL, day, day] = "Model blocker"
    meeting = next(iter(proj.meetings))
    meeting.mtyp = factory.MODEL
    later = day + datetime.timedelta(1)
    proj.mblocker.blockers[factory.MODEL, later, later] = "Old"
    proj.mblocker.blockers["Weekday", later, later] = "Kept"
    dlg.mmodellist.select_by_function(lambda d: d[0] == factory.MODEL)
    modals.push(rename_to("Weekday"))
    dlg.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    assert "Weekday" in proj.mmodels.models
    assert meeting.mtyp == "Weekday"
    assert ("Weekday", day, day) in proj.mblocker.blockers
    assert proj.mblocker.blockers["Weekday", later, later] == "Kept"
    assert (factory.MODEL, later, later) not in proj.mblocker.blockers

    # A general blocker on the same days must not keep the model's one
    proj.mblocker.blockers[0, day, day] = "General blocker"
    modals.push(wx.ID_YES)
    dlg.key_stroke(Evt(GetKeyCode=wx.WXK_DELETE))
    assert "Weekday" not in proj.mmodels.models
    assert ("Weekday", day, day) not in proj.mblocker.blockers
    assert (0, day, day) in proj.mblocker.blockers
    assert meeting.mtyp == 0
    assert dlg.is_modify
    dlg.key_stroke(Evt(GetKeyCode=wx.WXK_F5))
    dlg.close_window(None, wx.ID_OK)
    assert modals.ended[-1] == wx.ID_OK


@pytest.mark.parametrize(
    "dlgtype",
    [absenceeditdlg.AbsenceEditDialog, blockereditdlg.BlockerEditDialog],
)
def test_arrow_double_click_copies_date(
    frame: wx.Frame,
    proj: project.Project,
    dlgtype: type[
        absenceeditdlg.AbsenceEditDialog | blockereditdlg.BlockerEditDialog
    ],
) -> None:
    later = DAY + datetime.timedelta(days=5)
    dlg = dlgtype(frame, "Edit", start=DAY, end=later)
    assert dlg.sbmp1.GetBitmap().IsOk()
    dlg.sbmp1.ProcessWindowEvent(wx.MouseEvent(wx.wxEVT_LEFT_DCLICK))
    assert dlg.get_end_date() == DAY


def open_manager(frame: wx.Frame, name: str) -> mmodelmanager.MModelManager:
    """Return the model manager with model ``name`` selected."""
    dlg = mmodelmanager.MModelManager(frame)
    flush_events()
    dlg.mmodellist.select_all(False)
    dlg.mmodellist.select_by_function(lambda d: d[0] == name)
    return dlg


def test_copied_model_keeps_the_type(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = open_manager(frame, factory.MODEL)
    # A used name is refused and asked for again
    modals.push(rename_to(factory.MODEL), wx.ID_OK, rename_to("Short"))
    dlg.copy_item(None)
    assert len(modals.shown) == 3  # no editor
    copy = proj.mmodels.models["Short"]
    assert copy is not proj.mmodels.models[factory.MODEL]
    assert copy.mtyp == factory.MODEL
    assert proj.mmodels.get_types() == [factory.MODEL]
    dlg.mmodellist.select_all(False)
    dlg.copy_item(None)
    assert len(modals.shown) == 3


def test_renaming_a_type_changes_its_copies(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    models = proj.mmodels.models
    models["Copy"] = models[factory.MODEL].get_deepcopy()
    meeting = units.MNode(datetime.datetime(2027, 5, 8, 10))
    meeting.mtyp = factory.MODEL
    proj.meetings.set(meeting)

    modals.push(rename_to("Short"))
    open_manager(frame, "Copy").rename_item(None)
    assert meeting.mtyp == models["Short"].mtyp == factory.MODEL

    modals.push(rename_to("New type"))
    open_manager(frame, factory.MODEL).rename_item(None)
    assert {m.mtyp for m in models.values()} == {"New type"}
    assert meeting.mtyp == "New type"
    assert proj.meetings.has(meeting)


def test_type_is_deleted_with_its_last_model(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    models = proj.mmodels.models
    models["Copy"] = models[factory.MODEL].get_deepcopy()
    meeting = units.MNode(datetime.datetime(2027, 5, 8, 10))
    meeting.mtyp = factory.MODEL
    proj.meetings.set(meeting)
    for name, mtyp in ((factory.MODEL, factory.MODEL), ("Copy", 0)):
        modals.push(wx.ID_YES)
        open_manager(frame, name).delete_items(None)
        assert meeting.mtyp == mtyp
    assert not models


def test_model_with_builtin_type_leaves_the_meetings_alone(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    model = proj.mmodels.models[factory.MODEL]
    model.mtyp = factory.LMM
    mtyps = [m.mtyp for m in proj.meetings]
    blockers = proj.mblocker.blockers.copy()
    dlg = open_manager(frame, factory.MODEL)
    modals.push(rename_to("Short"), wx.ID_YES)
    dlg.rename_item(None)
    assert proj.mmodels.models == {"Short": model}
    assert model.mtyp == factory.LMM
    dlg.delete_items(None)
    assert not proj.mmodels.models
    assert [m.mtyp for m in proj.meetings] == mtyps
    assert proj.mblocker.blockers == blockers


def test_supplied_model_is_added_as_own_one(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = open_manager(frame, factory.MODEL)
    for name in ("Weekend Meeting", "Weekend Meeting (2)"):
        modals.pick("Weekend Meeting")
        dlg.import_item(None)
        model = proj.mmodels.models[name]
        assert (model.mtyp, len(model.children)) == ("Weekend Meeting", 3)
    assert modals.menus[-1][:3] == [
        "Duty Roster",
        "Memorial",
        "Weekend Meeting",
    ]
    assert dlg.is_modify


def test_models_are_shared_as_files(
    frame: wx.Frame, proj: project.Project, modals: Modals, tmp_path: Path
) -> None:
    path = tmp_path / "model.json"
    proj.mmodels.models[factory.MODEL].children[0].typ = "Service"
    dlg = open_manager(frame, factory.MODEL)
    modals.choose(path)
    dlg.export_items(None)
    modals.pick("From file...")
    modals.choose(path)
    dlg.import_item(None)
    copy = proj.mmodels.models[f"{factory.MODEL} (2)"]
    assert copy.mtyp == factory.MODEL
    assert proj.properties["categories"].atypes["Service"] == 1

    path.write_text("[]", encoding="utf-8")
    modals.choose(path)
    dlg.import_files(None)
    assert modals.titles()[-1] == (
        "Error: Import failed with error:\n"
        "This is no file with a meeting model."
    )
    assert len(proj.mmodels.models) == 2
    modals.choose(tmp_path / "missing" / "model.json")
    dlg.export_items(None)
    assert modals.titles()[-1].startswith("Error: Export failed with error:\n")


def test_exported_model_gets_a_suffix(
    frame: wx.Frame, proj: project.Project, modals: Modals, tmp_path: Path
) -> None:
    path = tmp_path / "v1.2.json"
    dlg = open_manager(frame, factory.MODEL)
    modals.choose(tmp_path / "v1.2")
    dlg.export_items(None)
    assert mmodelfile.MModelFile(path).name == factory.MODEL

    path.write_text("old", encoding="utf-8")
    modals.choose(tmp_path / "v1.2")
    modals.push(wx.ID_NO)
    dlg.export_items(None)
    assert modals.titles()[-1].startswith("Overwrite?")
    assert path.read_text(encoding="utf-8") == "old"


def test_several_models_are_exported_into_a_folder(
    frame: wx.Frame, proj: project.Project, modals: Modals, tmp_path: Path
) -> None:
    for name in ("Talk: A", "Talk? A"):
        proj.mmodels.models[name] = units.MNode()
    dlg = mmodelmanager.MModelManager(frame)
    flush_events()
    dlg.mmodellist.select_by_function(lambda d: d[0].startswith("Talk"))
    dlg.export_items(None)  # cancelled
    assert not list(tmp_path.glob("*.json"))
    modals.choose(tmp_path)
    dlg.export_items(None)
    paths = [tmp_path / "Talk_ A.json", tmp_path / "Talk_ A (2).json"]
    names = {mmodelfile.MModelFile(path).name for path in paths}
    assert names == {"Talk: A", "Talk? A"}

    paths[0].write_text("old", encoding="utf-8")
    modals.choose(tmp_path)
    modals.push(wx.ID_NO)
    dlg.export_items(None)
    assert modals.titles()[-1].startswith("Overwrite?: These files exist")
    assert paths[0].read_text(encoding="utf-8") == "old"
    modals.choose(tmp_path)
    modals.push(wx.ID_YES)
    dlg.export_items(None)
    assert mmodelfile.MModelFile(paths[0]).name in names


def test_editing_a_model_keeps_its_type(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    def change(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, mmodeleditdlg.MModelEditDialog)
        dlg.get_mmodel().mtyp = factory.WEEKEND
        dlg.panel.nodes_changed()
        return wx.ID_OK

    modals.push(change)
    assert mmodelmanager.MModelManager(frame).edit_mmodel(factory.MODEL)
    assert proj.mmodels.models[factory.MODEL].mtyp == factory.MODEL


def test_deleted_models_keep_meetings_at_the_same_time(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dt = datetime.datetime(2027, 5, 5, 19, 0)
    for mtyp in ("First", "Second"):
        model = units.MNode()
        model.mtyp = mtyp
        proj.mmodels.models[mtyp] = model
        meeting = factory.make_meeting(dt)
        meeting.mtyp = mtyp
        proj.meetings.set(meeting)
    count = len(proj.meetings)
    dlg = mmodelmanager.MModelManager(frame)
    flush_events()
    dlg.mmodellist.select_by_function(lambda d: d[0] in ("First", "Second"))
    modals.push(wx.ID_YES)
    dlg.delete_items(None)
    proj.meetings.update_core_buffers()
    assert len(proj.meetings) == count
    assert proj.meetings.get((dt, 0))


def test_renamed_model_finds_its_meetings(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dt = datetime.datetime(2027, 5, 5, 19, 0)
    meeting = factory.make_meeting(dt)
    meeting.mtyp = factory.MODEL
    proj.meetings.set(meeting)
    dlg = mmodelmanager.MModelManager(frame)
    flush_events()
    dlg.mmodellist.select_all(False)
    dlg.mmodellist.select_by_function(lambda d: d[0] == factory.MODEL)

    def rename(edit: wx.Dialog) -> int:
        assert isinstance(edit, renamedlg.NameDialog)
        edit.tc1.SetValue("Renamed")
        return wx.ID_OK

    modals.push(rename)
    dlg.rename_item(None)
    assert proj.meetings.get((dt, "Renamed")) is meeting


def clear_and_end(code: int) -> Callable[[wx.Dialog], int]:
    """Return an answer for the model editor: change it, end with ``code``."""

    def answer(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, mmodeleditdlg.MModelEditDialog)
        dlg.get_mmodel().title = "Changed"
        dlg.panel.nodes_changed()
        return code

    return answer


def test_edited_model_is_stored_only_with_ok(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    models = proj.mmodels.models
    dlg = mmodelmanager.MModelManager(frame)
    flush_events()
    dlg.mmodellist.select_all(False)
    dlg.edit_item(None)
    assert not modals.shown
    dlg.mmodellist.select_by_function(lambda d: d[0] == factory.MODEL)
    modals.push(clear_and_end(wx.ID_CANCEL), wx.ID_OK)
    dlg.edit_item(None)
    dlg.edit_item(None)
    assert models[factory.MODEL].title != "Changed"
    assert not dlg.is_modify
    modals.push(clear_and_end(wx.ID_OK))
    dlg.edit_item(None)
    assert models[factory.MODEL].title == "Changed"
    selected = factory.present(dlg.mmodellist.get_selection_data())
    assert selected[1] is models[factory.MODEL]
    assert dlg.is_modify


@pytest.mark.parametrize(
    ("code", "title"), [(wx.ID_OK, "Changed"), (wx.ID_CANCEL, "")]
)
def test_new_model_is_edited_and_kept(
    frame: wx.Frame,
    proj: project.Project,
    modals: Modals,
    code: int,
    title: str,
) -> None:
    dlg = mmodelmanager.MModelManager(frame)
    flush_events()
    modals.push(rename_to("Brand new"), clear_and_end(code))
    dlg.add_item(None)
    assert proj.mmodels.models["Brand new"].title == title
    assert dlg.is_modify


# ============================================================================ #
# Shortcuts


@pytest.mark.parametrize(
    ("cls", "handler", "command"),
    [
        (absencemanager.AbsenceManager, "absence_list_key", "edit_absences"),
        (blockermanager.BlockerManager, "blocker_list_key", "edit_blockers"),
        (mmodelmanager.MModelManager, "key_stroke", "rename_item"),
        (nodemanager.NodeManager, "key_node_list", "edit_nodes"),
        (studentmanager.StudentManager, "student_list_key", "edit_students"),
        (propdlg.Categories, "key_stroke", "rename_item"),
    ],
)
def test_handled_keys_are_not_skipped(
    cls: type[wx.Window], handler: str, command: str
) -> None:
    window = mock.create_autospec(cls, instance=True)
    evt = Evt(GetKeyCode=wx.WXK_F2)
    getattr(cls, handler)(window, evt)
    getattr(window, command).assert_called_once()
    assert not evt.skipped  # else GTK repeats the key
    evt = Evt(GetKeyCode=ord("A"))
    getattr(cls, handler)(window, evt)
    assert evt.skipped
