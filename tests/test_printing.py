"""Tests for printing: context, template choice and the pdf converter."""

import gettext
import os
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
import wx
from ablib.ui import choicedialog

from tests import factory
from tests.conftest import Evt, Modals, button_id, fake, flush_events
from tmorganizer import PKG_INFO, conf, i18n, printing, templating
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import checkdlg, printdlg

CONVERTER = """
import sys
from pathlib import Path

args = "\\n".join(sys.argv[1:])
Path(__file__).with_suffix(".args").write_text(args, encoding="utf-8")
print("first line")
print("converting", file=sys.stderr)
Path(sys.argv[-1]).write_bytes(b"%PDF")
"""
VALUES = {"project": {"p_cdt_iso": "2026-11-01T10:00:00"}, "meetings": []}


# ============================================================================ #
# Fixtures


@pytest.fixture(autouse=True)
def user_templates(tmp_path: Path) -> Path:
    """Use an empty folder for the user's templates and no history."""
    folder = tmp_path / "user"
    folder.mkdir()
    conf.opt["print/userTempDir"] = str(folder)
    conf.opt["print/selHistory"] = {}
    conf.opt["print/outputPaths"] = {}
    templating.get_environment.cache_clear()
    return folder


@pytest.fixture
def script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Install a fake converter; it stores its arguments beside it."""
    path = tmp_path / "converter"
    program = factory.write_program(path, CONVERTER)
    monkeypatch.setattr(printing, "get_converter", lambda: [str(program)])
    return path


@pytest.fixture
def converter(script: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Return the list of pdf files opened after the fake conversion."""
    opened: list[str] = []
    monkeypatch.setattr("ablib.ospath.startfile", opened.append)
    return opened


@pytest.fixture
def nodes(proj: project.Project) -> list[units.Node]:
    """Return the nodes of the first two meetings."""
    return proj.meetings.sorted(subnodes=True)[:20]


LIST = conf.TEMPLDIR_PRINT / "uni-list-a4.html.jinja"
STUDENTS = str(conf.TEMPLDIR_PRINT / "stu-list.html.jinja")


def status_window(frame: wx.Frame) -> printdlg.ConsoleDialog | None:
    """Return the open status window of ``frame``, if any."""
    for win in frame.GetChildren():
        if isinstance(win, printdlg.ConsoleDialog):
            return win
    return None


def choose_template(
    name: str, prio: int = 0, atypes: tuple[int, ...] = ()
) -> Callable[[printdlg.ChoiceTemplateDialog], int]:
    """Return a dialog answer that picks the standard template ``name``."""

    def answer(dlg: printdlg.ChoiceTemplateDialog) -> int:
        dlg.update_list()
        paths = [t[0] for t in dlg.templates]
        index = next(i for i, p in enumerate(paths) if p.endswith(name))
        dlg.printlist.Select(index)
        dlg.sel_history.add(dlg.get_template_path(), prio, list(atypes))
        return wx.ID_OK

    return answer


# ============================================================================ #
# Helpers


def test_get_converter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(printing, "os", SimpleNamespace(name="posix"))
    command = printing.get_converter()
    assert command[0] == sys.executable
    assert command[-1] == "weasyprint"


def test_bundled_converter_on_windows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    program = tmp_path / "weasyprint.exe"
    monkeypatch.setattr(conf, "WEASYPRINT_EXE", program)
    monkeypatch.setattr(printing, "os", SimpleNamespace(name="nt"))
    with pytest.raises(FileNotFoundError, match="Converter"):
        printing.get_converter()
    program.touch()
    assert printing.get_converter() == [str(program)]


def test_context_node() -> None:
    top = printing.ContextNode({"n_title": "A"}, "MNode")
    section = printing.ContextNode({}, "FNode", parent=top)
    part = printing.ContextNode({}, "JNode", parent=section)
    last = printing.ContextNode({}, "JNode", parent=top)
    top.children = [section, last]
    section.children = [part]
    assert top["n_title"] == "A"
    assert len(top) == 2
    assert list(top) == top.children
    assert list(top.iter_all()) == [section, part, last]
    assert [n.level for n in (top, section, part, last)] == [0, 1, 2, 1]


def test_remove_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "t"
    path.touch()
    monkeypatch.setattr(printing, "_temporary_paths", [str(path)])
    printing._remove_temp()
    assert not path.exists()


# ============================================================================ #
# Template printing


def test_context_for_jinja(frame: wx.Frame, nodes: list[units.Node]) -> None:
    template = printing.PrintTemplate(frame, "x", [nodes[0], nodes[3]])
    context = template._get_context()
    assert context["project"]["p_congregation"] == "Example Congregation"
    assert len(context["students"]) == 6
    meeting = context["meetings"][0]
    assert meeting.kind == "MNode"
    assert meeting.selected
    assert len(meeting) == 6


def test_context_selection(frame: wx.Frame, nodes: list[units.Node]) -> None:
    template = printing.PrintTemplate(frame, "x", nodes[1:4])
    typ = nodes[1].typ
    meeting = template._get_context(1, {typ})["meetings"][0]
    assert not meeting.selected
    selected = [n for n in meeting.iter_all() if n.selected]
    assert selected
    assert {n["n_typ"] for n in selected} == {str(typ)}
    assert len(selected) <= 3


def test_student_context_marks_the_selection(
    frame: wx.Frame, proj: project.Project
) -> None:
    chosen = sorted(proj.students)[:2]
    context = printing.PrintStudents(frame, "x", chosen)._get_context()
    assert len(context["students"]) == len(proj.students)
    assert [s["s_name"] for s in context["students"] if s.selected] == [
        s.get_name_str() for s in chosen
    ]


def test_print_template_runs_converter(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    modals: Modals,
) -> None:
    conf.opt["print/autoCloseStatus"] = True
    modals.push(choose_template("lmm-agenda-a4.html.jinja", 1, (6,)))
    printing.PrintTemplate(frame, "x", nodes).print_it()
    flush_events()
    assert len(converter) == 1, modals.titles()
    assert Path(converter[0]).read_bytes() == b"%PDF"
    assert not [t for t in modals.titles() if t.startswith("Print error")]


@pytest.mark.parametrize("show_status", [True, False])
def test_print_own_template_without_colours(
    frame: wx.Frame,
    script: Path,
    converter: list[str],
    user_templates: Path,
    tmp_path: Path,
    show_status: bool,
) -> None:
    conf.opt["print/showStatus"] = show_status
    template = user_templates / "own.html.jinja"
    template.write_text("{{ meetings }}", encoding="utf-8")
    out = tmp_path / "out" / "own.pdf"
    out.parent.mkdir()
    out.touch()
    conf.opt["print/outputPaths"] = {str(template): str(out), "gone": "x"}
    printer = printing.PrintTemplate(frame, "x", [])
    printer.ign_fgbgcolors = True
    printer._print_pdf(template, "own", VALUES)
    assert "gone" not in conf.opt["print/outputPaths"]
    # The converter has finished; its pdf went to the stored output path
    assert converter == [str(out)]
    assert out.read_bytes() == b"%PDF"
    args = Path(f"{script}.args").read_text(encoding="utf-8").splitlines()
    assert "--allowed-protocols=file,data" in args
    assert f"--base-url={user_templates.as_uri()}/" in args
    assert f"--stylesheet={conf.TEMPLDIR_PRINT / 'no_colors.css'}" in args
    assert Path(args[-2]).read_text(encoding="utf-8") == "[]"


def test_print_save_dialog_and_cancel(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    modals: Modals,
    tmp_path: Path,
) -> None:
    printer = printing.PrintTemplate(frame, "x", nodes)
    printer.save_pdf2path = True
    printer._print_pdf(LIST, "list", VALUES)
    assert converter == []
    target = tmp_path / "saved.pdf"
    modals.choose(target)
    printer._print_pdf(LIST, "list", VALUES)
    assert converter == [str(target)]


def test_print_missing_output_dir_fails(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    tmp_path: Path,
) -> None:
    conf.opt["print/ignColors"] = False
    conf.opt["print/outputPaths"] = {str(LIST): str(tmp_path / "no" / "x.pdf")}
    printer = printing.PrintTemplate(frame, "x", nodes)
    with pytest.raises(FileNotFoundError, match="does not exist"):
        printer._print_pdf(LIST, "list", VALUES)


def test_print_refuses_folder_as_output_path(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    tmp_path: Path,
) -> None:
    folder = tmp_path / "documents"
    folder.mkdir()
    (folder / "keep.txt").touch()
    conf.opt["print/outputPaths"] = {str(LIST): str(folder)}
    printer = printing.PrintTemplate(frame, "x", nodes)
    with pytest.raises(IsADirectoryError, match="is a folder"):
        printer._print_pdf(LIST, "list", VALUES)
    assert [p.name for p in folder.iterdir()] == ["keep.txt"]
    assert converter == []


@pytest.mark.parametrize("show_status", [True, False])
def test_print_failed_conversion_keeps_old_pdf(
    frame: wx.Frame,
    script: Path,
    nodes: list[units.Node],
    converter: list[str],
    tmp_path: Path,
    show_status: bool,
) -> None:
    conf.opt["print/showStatus"] = show_status
    factory.write_program(
        script, "print('start')\nprint('No font')\nraise SystemExit(1)"
    )
    out = tmp_path / "old.pdf"
    out.write_bytes(b"old")
    conf.opt["print/outputPaths"] = {str(LIST): str(out)}
    printer = printing.PrintTemplate(frame, "x", nodes)
    with pytest.raises(RuntimeError, match="could not be created: No font"):
        printer._print_pdf(LIST, "list", VALUES)
    assert out.read_bytes() == b"old"
    assert converter == []


def test_print_save_dialog_asks_before_overwriting(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    modals: Modals,
) -> None:
    styles: list[int] = []

    def cancel(dlg: wx.Dialog) -> int:
        styles.append(dlg.GetWindowStyle())
        return wx.ID_CANCEL

    modals.push(cancel)
    printer = printing.PrintTemplate(frame, "x", nodes)
    printer.save_pdf2path = True
    printer._print_pdf(LIST, "list", VALUES)
    assert len(styles) == 1
    assert styles[0] & wx.FD_OVERWRITE_PROMPT


def test_print_missing_converter_shows_error(
    frame: wx.Frame,
    nodes: list[units.Node],
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing() -> list[str]:
        raise FileNotFoundError("Converter 'x' does not exist!")

    monkeypatch.setattr(printing, "get_converter", missing)
    modals.push(choose_template("uni-tree-a4.html.jinja"))
    printing.PrintTemplate(frame, "x", nodes).print_it()
    assert modals.titles()[-1].startswith("Print error: Converter")


def test_print_error_is_translated_but_logged_in_english(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    modals: Modals,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    german = gettext.translation(PKG_INFO["name"], conf.LOCALEDIR, ["de"])
    monkeypatch.setitem(i18n.__dict__, "_", german.gettext)
    conf.opt["print/outputPaths"] = {str(LIST): str(tmp_path)}
    printing.PrintTemplate(frame, "x", nodes).print_it(str(LIST))
    assert modals.titles() == [
        f"Print error: Der Pdf-Ausgabepfad '{tmp_path}' ist ein Ordner!"
    ]
    assert f"Pdf output path '{tmp_path}' is a folder!" in caplog.text
    assert "Ordner" not in caplog.text
    assert converter == []


def test_print_shows_errors_of_own_templates(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    modals: Modals,
    user_templates: Path,
) -> None:
    template = user_templates / "own.html.jinja"
    template.write_text("{% if %}", encoding="utf-8")
    printing.PrintTemplate(frame, "x", nodes).print_it(str(template))
    assert modals.titles()[-1].startswith("Print error: Expected an expression")
    assert converter == []


def test_print_unknown_template_shows_error(
    frame: wx.Frame, nodes: list[units.Node], modals: Modals
) -> None:
    printing.PrintTemplate(frame, "x", nodes).print_it("missing.html.jinja")
    assert modals.titles() == ["Print error: Printing template doesn't exist!"]


def test_print_without_selected_template_shows_error(
    frame: wx.Frame, nodes: list[units.Node], modals: Modals
) -> None:
    modals.push(wx.ID_OK)
    printing.PrintTemplate(frame, "x", nodes).print_it()
    assert modals.titles()[-1] == (
        "Print error: Printing template doesn't exist!"
    )


def test_print_offers_the_user_templates(
    frame: wx.Frame,
    nodes: list[units.Node],
    modals: Modals,
    user_templates: Path,
) -> None:
    (user_templates / "sub").mkdir()
    own = Path("sub", "own.html.jinja")
    others = ["base.html.jinja", "_macros.html.jinja", "old.xsl", "style.css"]
    for name in (own, *others):
        (user_templates / name).touch()
    printing.PrintTemplate(frame, "x", nodes).print_it()
    dlg = factory.kind(modals.shown[0], printdlg.ChoiceTemplateDialog)
    offered = [t[1] for t in dlg.templates if not t[2]]
    assert offered == [str(Path("sub", "own"))]


@pytest.mark.parametrize(
    ("mtyps", "offered"),
    [
        ({factory.LMM}, {"uni", "lmm", "all", "both"}),
        ({factory.WEEKEND}, {"uni", "wm-", "all", "weekend"}),
        ({"Memorial"}, {"uni", "all", "both"}),
        (
            {factory.LMM, factory.WEEKEND},
            {"uni", "lmm", "wm-", "all", "both", "weekend"},
        ),
    ],
)
def test_only_suitable_templates_are_offered(
    frame: wx.Frame,
    proj: project.Project,
    user_templates: Path,
    mtyps: set[int | str],
    offered: set[str],
) -> None:
    for name, source in {
        "all": "",
        "both": '{% set meeting_types = [1, "Memorial"] %}',
        "weekend": '{% set meeting_types = ["Weekend Meeting"] %}',
        "students": '{% set template_for = "students" %}',
    }.items():
        path = user_templates / f"{name}.html.jinja"
        path.write_text(source, encoding="utf-8")
    memorial = units.MNode(factory.FIRST_MEETING)
    memorial.mtyp = "Memorial"
    nodes: list[units.Node] = [
        m for m in [*proj.meetings, memorial] if m.mtyp in mtyps
    ]
    templates = printing.PrintTemplate(frame, "x", nodes)._get_templates()
    names = {Path(t[0]).name[:3] if t[2] else t[1] for t in templates}
    assert names == offered


def test_context_holds_only_meetings_of_the_template_types(
    frame: wx.Frame, proj: project.Project
) -> None:
    printer = printing.PrintTemplate(frame, "x", [*proj.meetings])
    context = printer._get_context(mtyps={factory.WEEKEND})
    assert [m["n_mtyp"] for m in context["meetings"]] == [factory.WEEKEND]
    assert [s["s_name"] for s in context["students"]] == ["Gum Gustav"]


def test_given_template_prints_only_its_meeting_types(
    frame: wx.Frame,
    proj: project.Project,
    converter: list[str],
    script: Path,
    user_templates: Path,
) -> None:
    template = user_templates / "own.html.jinja"
    template.write_text(
        '{% set meeting_types = ["Weekend Meeting"] %}{{ meetings|length }}',
        encoding="utf-8",
    )
    printer = printing.PrintTemplate(frame, "x", [*proj.meetings])
    printer.print_it(str(template))
    assert len(converter) == 1
    args = Path(f"{script}.args").read_text(encoding="utf-8").splitlines()
    assert Path(args[-2]).read_text(encoding="utf-8") == "1"


def test_print_whole_weeks(
    frame: wx.Frame,
    nodes: list[units.Node],
    modals: Modals,
    proj: project.Project,
) -> None:
    modals.push(wx.ID_OK, wx.ID_CANCEL)
    template = printing.PrintTemplate(frame, "x", nodes[:1])
    template.print_it(whole_weeks=True)
    days = {n.get_dt().date() for n in template.data}
    assert days == {nodes[0].get_dt().date()}
    assert len(template.data) > len(nodes[:1])


def test_print_dates_without_data(
    frame: wx.Frame, modals: Modals, proj: project.Project
) -> None:
    def far_away(dlg: printdlg.ChoiceDatesDialog) -> int:
        wxdt = wx.DateTime.FromDMY(1, 0, 2090)
        dlg.dpc1.SetValue(wxdt)
        dlg.dpc2.SetValue(wxdt)
        return wx.ID_OK

    modals.push(far_away)
    printing.PrintTemplate(frame, "x", []).print_it()
    assert modals.titles()[-1] == "Print error: No printing data found!"
    printing.PrintTemplate(frame, "x", []).print_it()
    assert len(modals.shown) == 3


def test_print_students(
    frame: wx.Frame,
    proj: project.Project,
    converter: list[str],
    modals: Modals,
) -> None:
    students = [factory.present(proj.students.get(("Alder", "Anna")))]
    printer = printing.PrintStudents(frame, "x", students)

    modals.push(wx.ID_OK)  # the first template is selected
    printer.print_it()
    assert converter, modals.titles()
    assert converter[0].endswith("Students A4.pdf")
    printer.print_it("missing.html.jinja")
    assert modals.titles()[-1].startswith("Print error")


def test_print_students_with_own_template(
    frame: wx.Frame,
    proj: project.Project,
    converter: list[str],
    modals: Modals,
    user_templates: Path,
) -> None:
    (user_templates / "own.html.jinja").write_text(
        "{% for s in students if s.selected %}{{ s.s_name }}{% endfor %}"
        "{{ meetings|length }}",
        encoding="utf-8",
    )
    (user_templates / "meetings.html.jinja").write_text(
        '{% set template_for = "meetings" %}', encoding="utf-8"
    )
    students = [factory.present(proj.students.get(("Alder", "Anna")))]

    def answer(dlg: choicedialog.ChoiceDialog) -> int:
        assert dlg.choices == ["Students A4", "own"]
        dlg.lb1.Deselect(0)
        dlg.set_selection([1])
        return wx.ID_OK

    modals.push(answer)
    printing.PrintStudents(frame, "x", students).print_it()
    assert converter, modals.titles()
    assert converter[0].endswith("own.pdf")
    printing.PrintStudents(frame, "x", students).print_it()  # cancelled
    assert len(converter) == 1


@pytest.mark.parametrize("fails", [False, True])
def test_status_window_is_modal_in_modal_dialogs(
    frame: wx.Frame,
    proj: project.Project,
    script: Path,
    converter: list[str],
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
    fails: bool,
) -> None:
    conf.opt["print/showStatus"] = True
    if fails:
        factory.write_program(script, "raise SystemExit(1)")
    manager = wx.Dialog(frame)
    monkeypatch.setattr(manager, "IsModal", lambda: True)
    printer = printing.PrintStudents(frame, "x", [])
    printer.parent = manager
    printer.print_it(STUDENTS)
    flush_events()
    assert modals.titles()[-1] == "Printing status..."
    assert len(modals.titles()) == 1 + fails
    assert not modals.shown[-1]  # destroyed
    assert manager.IsEnabled()


def test_status_window_is_not_modal_in_main_window(
    frame: wx.Frame,
    proj: project.Project,
    converter: list[str],
    modals: Modals,
) -> None:
    conf.opt["print/showStatus"] = True
    conf.opt["print/autoCloseStatus"] = False
    printing.PrintStudents(frame, "x", []).print_it(STUDENTS)
    assert modals.titles() == []
    assert status_window(frame)


# ============================================================================ #
# Print dialogs


def test_selection_history(proj: project.Project, tmp_path: Path) -> None:
    template = str(tmp_path / "a.html.jinja")
    Path(template).touch()
    history = printdlg.SelectionHistory(
        {template: {1: [[1, 999], [2]]}, "missing": {}}
    )
    assert history.history == {template: {1: [[2]]}}
    history.add(template, 0, [3])
    assert history.last_prio(template) == 0
    assert history.last_atypes(template, 0) == [3]
    assert history.last_atypes("other", 0) == []
    assert history.last_prio("other") == 1
    assert history.atypes(template, 0) == [[3], [], [2]]
    history.clear(template, 0)
    assert history.last_atypes(template, 0) == []
    history.clear(template)
    assert template not in history.history
    history.add(template, 1, [])
    history.clear()
    assert history.history == {}


def test_template_dialog_handlers(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    templates = [
        (str(conf.TEMPLDIR_PRINT / t), n, True) for t, n in conf.STD_TEMPLATES
    ]
    dlg = printdlg.ChoiceTemplateDialog(frame, "t", templates)
    dlg.update_list()
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert modals.titles() == ["Information: You must select a template!"]
    dlg.printlist.Select(0)
    dlg.list_item_selection(fake(wx.ListEvent))
    assert dlg.get_selection_prio() == 1
    dlg.combo_box1(fake(wx.CommandEvent, GetSelection=0))
    assert dlg.get_selection_prio() == 0
    dlg.sel_history.add(dlg.get_template_path(), 0, [6])
    dlg.combo_box2(fake(wx.CommandEvent, GetSelection=1))
    assert dlg.get_atypes() == []
    dlg.cache_changed(fake(wx.ListEvent))
    dlg.show_options(None)
    dlg.show_options(None)
    assert not dlg.is_ignore_fg_bg_colors()
    assert dlg.is_save_pdf_to_path() is False
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert modals.ended == [wx.ID_OK]
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))


def test_template_dialog_atype_popup(
    frame: wx.Frame, proj: project.Project
) -> None:
    templates = [(str(conf.TEMPLDIR_PRINT / "wm-a4.html.jinja"), "WM", True)]
    dlg = printdlg.ChoiceTemplateDialog(frame, "t", templates)
    dlg.update_list()
    dlg.printlist.Select(0)
    dlg.select_atypes(fake(wx.CommandEvent, GetEventObject=dlg.btn1))
    popup = next(
        w for w in dlg.GetChildren() if isinstance(w, checkdlg.CheckPopup)
    )
    assert popup.endfunc
    popup.endfunc([0, 1])
    assert (
        dlg.get_atypes()
        == list(proj.properties["categories"].get_active_atypes())[:2]
    )


def test_template_dialog_clear_history(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    templates = [(str(conf.TEMPLDIR_PRINT / "wm-a4.html.jinja"), "WM", True)]
    dlg = printdlg.ChoiceTemplateDialog(frame, "t", templates)
    dlg.update_list()
    dlg.clear_selection_history(None)
    dlg.printlist.Select(0)
    dlg.sel_history.add(dlg.get_template_path(), 0, [6])

    def pick(label: str) -> Callable[[wx.Dialog], int]:
        return lambda msgdlg: button_id(msgdlg, label)

    modals.push(pick("From current selection"))
    dlg.clear_selection_history(None)
    assert dlg.sel_history.last_atypes(dlg.get_template_path(), 0) == []
    dlg.printlist.Select(0)
    modals.push(pick("Complete"))
    dlg.clear_selection_history(None)
    # Rebuilding the empty list re-adds the "no template" entry
    assert set(dlg.sel_history.history) == {""}


def test_template_dialog_output_path(
    frame: wx.Frame, proj: project.Project, modals: Modals, tmp_path: Path
) -> None:
    path = str(conf.TEMPLDIR_PRINT / "wm-a4.html.jinja")
    dlg = printdlg.ChoiceTemplateDialog(frame, "t", [(path, "WM", True)])
    dlg.update_list()
    dlg.printlist.Select(0)

    def answer(value: str) -> Callable[[printdlg.FilePickerDialog], int]:
        def fill(picker: printdlg.FilePickerDialog) -> int:
            picker.fbrowse1.SetPath(value)
            picker.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
            return wx.ID_OK

        return fill

    modals.push(answer(str(tmp_path / "x.pdf")))
    modals.pick("Edit output path")
    dlg.list_item_popup(fake(wx.ListEvent))
    assert conf.opt["print/outputPaths"][path] == str(tmp_path / "x.pdf")
    modals.push(answer(""))
    dlg.set_output_path(None)
    assert path not in conf.opt["print/outputPaths"]


def test_dates_dialog(frame: wx.Frame, proj: project.Project) -> None:
    nodes = proj.meetings.sorted()[:3]
    dlg = printdlg.ChoiceDatesDialog(frame, nodes)
    low, high = dlg.get_min_max_date()
    assert low.date() == nodes[0].get_dt().date()
    assert (high.hour, high.minute) == (23, 59)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))
    printdlg.ChoiceDatesDialog(None).close_window(fake(wx.CommandEvent))


def test_template_dialog_shows_atype_icon_before_selection(
    frame: wx.Frame, proj: project.Project
) -> None:
    dlg = printdlg.ChoiceTemplateDialog(frame, "t", [])
    shown = dlg.cmb2.GetItemBitmap(0).ConvertToImage().GetData()
    dlg.build_atype_list()
    assert shown == dlg.cmb2.GetItemBitmap(0).ConvertToImage().GetData()


def test_console_dialog_closes_with_escape(frame: wx.Frame) -> None:
    dlg = printdlg.ConsoleDialog(frame, "status")
    dlg.fit_window_to_text(20)
    evt = Evt(GetKeyCode=wx.WXK_ESCAPE)
    dlg.keystroke_all(cast("wx.KeyEvent", evt))
    flush_events()
    assert not dlg
    assert not evt.skipped


def test_console_dialog_stays_open_while_busy(frame: wx.Frame) -> None:
    dlg = printdlg.ConsoleDialog(frame, "status")
    dlg.busy = True
    dlg.close_window(None)
    flush_events()
    assert dlg


def test_console_dialog_ends_modal_state(
    frame: wx.Frame, modals: Modals, monkeypatch: pytest.MonkeyPatch
) -> None:
    dlg = printdlg.ConsoleDialog(frame, "status")
    monkeypatch.setattr(dlg, "IsModal", lambda: True)
    dlg.close_window(None)
    flush_events()
    assert modals.ended == [wx.ID_CANCEL]
    assert dlg


def test_file_picker_dialog_without_parent() -> None:
    win = wx.Frame(None)
    try:
        dlg = printdlg.FilePickerDialog(None, "t", os.sep + "x.pdf")
        assert dlg.get_path() == os.sep + "x.pdf"
        dlg.close_window(fake(wx.CommandEvent))
    finally:
        win.Destroy()
