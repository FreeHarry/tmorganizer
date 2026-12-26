"""Tests for the student manager."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import cast

import pytest
import wx
import wx.grid

from tests import factory
from tests.conftest import Evt, Modals, fake, flush_events, wait_for
from tmorganizer import conf
from tmorganizer.core import project
from tmorganizer.ui.dialogs import checkdlg, studenteditdlg, studentimportdlg
from tmorganizer.ui.manager import studentmanager
from tmorganizer.utils import ubase

VCARD = """BEGIN:VCARD
VERSION:3.0
N:Hazel;Hanna;;;
FN:Hanna Hazel
TEL:+22 222
EMAIL:hanna@example.org
END:VCARD
BEGIN:VCARD
VERSION:3.0
N:Elm;Emil;;;
FN:Emil Elm
TEL:+33 333
EMAIL:emil.work@example.org
END:VCARD
"""


# ============================================================================ #
# Fixtures


@pytest.fixture
def manager(
    frame: wx.Frame, proj: project.Project
) -> Iterator[studentmanager.StudentManager]:
    """Return a student manager with its list filled."""
    conf.opt["slist/showAllStudents"] = False
    dlg = studentmanager.StudentManager(frame)
    dlg.Show()
    wait_for(lambda: dlg.studentlist.GetItemCount() > 0)
    yield dlg
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))


def names(dlg: studentmanager.StudentManager) -> list[str]:
    """Return the names shown in the list."""
    return [ubase.dispname(s.name) for s in dlg.studentlist.get_all_data()]


def descendants(win: wx.Window) -> list[wx.Window]:
    """Return all windows below ``win``, depth first."""
    found = []
    for child in win.GetChildren():
        found.append(child)
        found.extend(descendants(child))
    return found


def select(dlg: studentmanager.StudentManager, name: tuple[str, str]) -> None:
    """Select only the student ``name`` in the list."""
    dlg.studentlist.select_all(False)
    student = factory.present(conf.get_active_project().students.get(name))
    dlg.studentlist.select_data(student)


def with_checks(code: int, *states: bool) -> Callable[[wx.Dialog], int]:
    """Return an answer for a check box message dialog."""

    def answer(dlg: wx.Dialog) -> int:
        boxes = [w for w in descendants(dlg) if isinstance(w, wx.CheckBox)]
        for box, state in zip(boxes, states, strict=False):
            box.SetValue(state)
        return code

    return answer


# ============================================================================ #
# Tests


def test_lists_active_students(
    manager: studentmanager.StudentManager,
) -> None:
    shown = names(manager)
    assert len(shown) == 6
    assert ubase.dispname(("Fir", "Frida")) not in shown
    manager.show_passive_students(None)
    wait_for(lambda: len(names(manager)) == 8)
    manager.searchc1.SetValue("Alder")
    manager.search(fake(wx.CommandEvent))
    wait_for(lambda: len(names(manager)) == 2)


def test_scope_filter_and_details(
    manager: studentmanager.StudentManager, modals: Modals
) -> None:
    for _ in range(3):
        manager.toggle_student_scope(fake(wx.CommandEvent, GetInt=0))
    select(manager, ("Gum", "Gustav"))
    manager.cache_changed(None)
    assert manager.focused_student is not None
    manager.toggle_details(None)
    manager.toggle_details(None)
    manager.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F5))
    manager.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F7))

    def pick_first(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, checkdlg.CheckDialog)
        dlg.set_selection([0])
        return wx.ID_OK

    modals.push(pick_first)
    manager.set_filter_columns(None)
    assert manager.filter_cols == [0]
    assert manager.st1.GetLabel()


def test_add_edit_duplicate_delete(
    manager: studentmanager.StudentManager, modals: Modals
) -> None:
    def new(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, studenteditdlg.StudentEditDialog)
        dlg.win1.tc1.SetValue("Hazel")
        dlg.win1.tc2.SetValue("Hanna")
        dlg.reset_students()
        return wx.ID_OK

    modals.push(new)
    manager.add_new_student(None)
    assert conf.get_active_project().students.has(("Hazel", "Hanna"))
    select(manager, ("Hazel", "Hanna"))
    modals.push(wx.ID_OK)
    manager.edit_students(None)
    modals.push(wx.ID_OK)
    manager.duplicate_student(None)
    assert conf.get_active_project().students.has(("Hazel", "Hanna (1)"))
    select(manager, ("Hazel", "Hanna"))
    modals.push(wx.ID_YES)
    manager.student_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DELETE))
    assert not conf.get_active_project().students.has(("Hazel", "Hanna"))
    manager.student_list_key(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F2))
    assert manager.is_modify


def test_generate_abbreviations(
    manager: studentmanager.StudentManager, modals: Modals
) -> None:
    students = conf.get_active_project().students
    berta = factory.present(students.get(("Birch", "Berta")))
    berta.afname = "X"
    manager.studentlist.select_all(False)
    modals.push(with_checks(wx.ID_YES, True))
    manager.gen_firstname_abbreviations(None)
    afname = factory.present(students.get(("Birch", "Berta"))).afname
    assert afname, modals.titles()
    assert afname != "X", modals.titles()
    assert factory.present(students.get(("Alder", "Anton"))).afname
    select(manager, ("Elm", "Emil"))
    manager.gen_firstname_abbreviations(None)
    assert modals.titles()[-1].startswith("Generate abbreviations?")


def test_click_on_student_opens_one_menu(
    manager: studentmanager.StudentManager,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    select(manager, ("Alder", "Anna"))
    (item_id,) = manager.studentlist.get_selections()
    monkeypatch.setattr(
        manager.studentlist,
        "HitTest",
        lambda point: (item_id, wx.LIST_HITTEST_ONITEMLABEL),
    )
    evt = Evt(GetPosition=wx.Point(5, 5))
    manager.popup_studentlist(cast("wx.MouseEvent", evt))
    assert len(modals.menus) == 1
    assert "Duplicate" in modals.menus[0]
    assert not evt.skipped  # else GTK repeats the click


def test_menus_and_print(
    manager: studentmanager.StudentManager,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    modals.pick("Generate abbreviation")
    # GTK leaves the flags unset below the items; ask for "nowhere" directly
    monkeypatch.setattr(
        manager.studentlist,
        "HitTest",
        lambda point: (wx.NOT_FOUND, wx.LIST_HITTEST_NOWHERE),
    )
    manager.popup_studentlist(fake(wx.MouseEvent, GetPosition=wx.Point(5, 5)))
    select(manager, ("Elm", "Emil"))
    modals.pick("Passive and archived students")
    manager.popup_student_list_item()
    assert "Duplicate" in modals.menus[-1]
    assert "Print..." in modals.menus[-1]
    evt = Evt(GetKeyCode=ord("P"), ControlDown=True)
    manager.key_stroke(cast("wx.KeyEvent", evt))
    assert not evt.skipped  # else GTK repeats the key
    assert modals.titles()[-1] == "Choose printing template"
    assert manager.build_import_menu().GetMenuItemCount() == 3


def test_import_vcard(
    manager: studentmanager.StudentManager, modals: Modals, tmp_path: Path
) -> None:
    vcf = tmp_path / "contacts.vcf"
    vcf.write_text(VCARD, encoding="utf-8")
    modals.choose(vcf)

    def mark(dlg: wx.Dialog) -> int:
        assert isinstance(dlg, studentimportdlg.ImportDialog)
        grid = dlg.grid
        grid.SetGridCursor(0, 0)
        grid.SelectAll()
        grid.set_alloc_state(None)
        grid.SelectBlock(1, 2, 1, 2)
        grid.set_replace_state(None)
        grid.SelectBlock(1, 3, 1, 3)
        grid.set_combine_state(None)
        dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
        return wx.ID_OK

    modals.push(mark, with_checks(wx.ID_OK, True, True), wx.ID_OK)
    manager.import_vcard_contacts(None)
    assert modals.titles()[-1].startswith("Summary")
    hanna = conf.get_active_project().students.get(("Hazel", "Hanna"))
    assert hanna is not None
    assert hanna.mailto == "hanna@example.org"
    emil = factory.present(
        conf.get_active_project().students.get(("Elm", "Emil"))
    )
    assert emil.phone_no == "+33 333"
    assert emil.mailto == "emil@example.org, emil.work@example.org"
    assert manager.is_modify


def test_import_failures(
    manager: studentmanager.StudentManager, modals: Modals, tmp_path: Path
) -> None:
    broken = tmp_path / "broken.csv"
    broken.write_bytes(b"\xff\xfe\x00broken")
    modals.choose(broken)
    manager.import_google_csv_contacts(None)
    modals.choose(broken)
    manager.import_outlook_csv_contacts(None)
    manager.import_vcard_contacts(None)
    assert len(modals.shown) >= 3


def test_import_grid(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    data = [
        studentimportdlg.StudentImpData(
            (v, studentimportdlg.STATE_IGNORE) for v in row
        )
        for row in (
            ("Hazel", "Hanna", "+1", "h@example.org"),
            ("Oak", "", "", ""),
        )
    ]
    dlg = studentimportdlg.ImportDialog(frame, "Import", data)
    grid = dlg.grid
    grid.SetGridCursor(0, 0)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert modals.titles()[-1].startswith("Nothing to import")
    grid.SelectBlock(0, 0, 0, 1)
    grid.set_ignore_state(None)
    grid.key_down(fake(wx.KeyEvent, GetKeyCode=ord("A"), ControlDown=True))
    grid.key_down(fake(wx.KeyEvent, GetKeyCode=wx.WXK_DELETE))
    assert grid.GetCellValue(0, 0) == ""
    modals.push(wx.ID_YES)
    dlg.key_stroke(fake(wx.KeyEvent, GetKeyCode=wx.WXK_F5))
    assert grid.GetCellValue(0, 0) == "Hazel"
    grid.cell_changing(
        fake(wx.grid.GridEvent, GetRow=0, GetCol=0, GetString="Hazelnut")
    )
    grid.cell_left_click(fake(wx.grid.GridEvent, GetRow=0, GetCol=1))
    grid.label_left_click(
        fake(wx.grid.GridEvent, GetRow=0, GetCol=-1, ControlDown=False)
    )
    grid.SelectRow(0)
    grid.label_left_click(
        fake(wx.grid.GridEvent, GetRow=0, GetCol=-1, ControlDown=True)
    )
    grid.SelectCol(1)
    grid.label_left_click(
        fake(wx.grid.GridEvent, GetRow=-1, GetCol=1, ControlDown=True)
    )
    for row, col in ((-1, -1), (-1, 2)):
        grid.label_right_click(fake(wx.grid.GridEvent, GetRow=row, GetCol=col))
    grid.size_change(fake(wx.SizeEvent))
    flush_events()
    assert dlg.get_student_data()[0][0][0] == "Hazel"
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))
