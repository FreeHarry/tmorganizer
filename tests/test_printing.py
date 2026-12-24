"""Tests for printing: xml data, template choice and the pdf converter."""

import os
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
import wx

from tests import factory
from tests.conftest import Modals, button_id, fake, flush_events
from tmorganizer import conf, printing
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import checkdlg, printdlg

CONVERTER = """#!/bin/sh
echo "converting $2"
printf '%%PDF' > "$3"
"""


# ============================================================================ #
# Fixtures


@pytest.fixture(autouse=True)
def templates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Use a temp copy of the templates; printing writes next to them."""
    for name in ("templates", "templates_jinja"):
        shutil.copytree(conf.TEMPLDIR.parent / name, tmp_path / name)
    monkeypatch.setattr(conf, "TEMPLDIR", tmp_path / "templates")
    conf.opt["print/userTempDir"] = str(tmp_path / "user")
    return tmp_path / "templates"


@pytest.fixture
def converter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Install a fake pdf converter; return the list of opened pdf files."""
    script = tmp_path / "xml2pdf"
    script.write_text(CONVERTER, encoding="utf-8")
    script.chmod(0o755)
    conf.opt["print/convCmd"] = str(script)
    opened: list[str] = []
    monkeypatch.setattr("ablib.ospath.startfile", opened.append)
    return opened


@pytest.fixture
def nodes(proj: project.Project) -> list[units.Node]:
    """Return the nodes of the first two meetings."""
    return proj.meetings.sorted(subnodes=True)[:20]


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


def test_clear_colors() -> None:
    xsl = (
        '<fo:block color="red" border="1pt solid" background-color="x">'
        '<xsl:attribute name="color">red</xsl:attribute>'
        '<xsl:attribute name="border-top">1pt</xsl:attribute>'
    )
    result = printing.clear_colors(xsl)
    assert 'color="red"' not in result.split("<!--")[0]
    assert 'border-color="black"' in result
    assert '<!-- <xsl:attribute name="color">' in result
    assert result.endswith(
        '<xsl:attribute name="border-color">black</xsl:attribute>'
    )


def test_find_xml_encoding(tmp_path: Path) -> None:
    bom = tmp_path / "bom.xml"
    bom.write_bytes(b"\xef\xbb\xbf<a/>")
    declared = tmp_path / "decl.xml"
    declared.write_bytes(b'<?xml version="1.0" encoding="latin-1"?><a/>')
    plain = tmp_path / "plain.xml"
    plain.write_bytes(b"<a/>")
    assert printing.find_xml_encoding(bom) == "utf-8"
    assert printing.find_xml_encoding(declared) == "latin-1"
    assert printing.find_xml_encoding(plain) is None


def test_xml_base_indents_and_escapes() -> None:
    xml = printing.XMLBase([])
    xml.add("a", attr={"k": "<v>"})
    xml.add("b", "x & y")
    xml.add("")
    xml.add("/a")
    assert xml.get_data() == [
        '<a k="&lt;v&gt;">\n',
        "  <b>x &amp; y</b>\n",
        "  \n",
        "</a>\n",
    ]
    xml.reset_level()
    assert xml.level == 0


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


def test_xml_contains_project_students_and_nodes(
    frame: wx.Frame, nodes: list[units.Node]
) -> None:
    template = printing.PrintTemplate(frame, "x", nodes[1:3])
    xml = template._get_xmltext(printing.XMLHEAD, selprio=1, atypes={1})
    assert xml.startswith("<?xml")
    assert "<p_congregation>Example Congregation</p_congregation>" in xml
    assert "<s_name>Alder Anton</s_name>" in xml
    assert '<node selected="1" typ="JNode">' in xml
    assert '<node selected="0" typ="MNode">' in xml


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
    modals.push(choose_template("lmm-agenda-a4.xsl", 1, (6,)))
    printing.PrintTemplate(frame, "x", nodes).print_it()
    flush_events()
    assert len(converter) == 1, modals.titles()
    assert Path(converter[0]).read_bytes() == b"%PDF"
    assert not [t for t in modals.titles() if t.startswith("Print error")]


def test_print_without_status_and_colours(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    tmp_path: Path,
) -> None:
    conf.opt["print/showStatus"] = False
    conf.opt["print/ignColors"] = True
    template = printing.PrintTemplate(frame, "x", nodes)
    xsl = tmp_path / "own.xsl"
    xsl.write_text('<fo:block color="red"/>', encoding="utf-8")
    out = tmp_path / "out" / "own.pdf"
    out.parent.mkdir()
    out.touch()
    conf.opt["print/outputPaths"] = {str(xsl): str(out), "gone.xsl": "x"}
    template._print_xsl2pdf(str(xsl), "own", "<a/>")
    assert "gone.xsl" not in conf.opt["print/outputPaths"]
    assert Path(f"{xsl}_no_colors.tmp").read_text(encoding="utf-8") == (
        "<fo:block />"
    )
    # The converter has finished; its pdf went to the stored output path
    assert converter == [str(out)]
    assert out.read_bytes() == b"%PDF"


def test_print_save_dialog_and_cancel(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    modals: Modals,
    tmp_path: Path,
) -> None:
    template = printing.PrintTemplate(frame, "x", nodes)
    template.save_pdf2path = True
    xsl = str(conf.TEMPLDIR / "uni-list-a4.xsl")
    template._print_xsl2pdf(xsl, "list", "<a/>")
    assert converter == []
    target = tmp_path / "saved.pdf"
    modals.choose(target)
    template._print_xsl2pdf(xsl, "list", "<a/>")
    assert converter == [str(target)]


def test_print_missing_output_dir_fails(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    tmp_path: Path,
) -> None:
    xsl = str(conf.TEMPLDIR / "uni-list-a4.xsl")
    conf.opt["print/ignColors"] = False
    conf.opt["print/outputPaths"] = {xsl: str(tmp_path / "no" / "x.pdf")}
    template = printing.PrintTemplate(frame, "x", nodes)
    with pytest.raises(FileNotFoundError, match="does not exist"):
        template._print_xsl2pdf(xsl, "list", "<a/>")


def test_print_refuses_folder_as_output_path(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    tmp_path: Path,
) -> None:
    xsl = str(conf.TEMPLDIR / "uni-list-a4.xsl")
    folder = tmp_path / "documents"
    folder.mkdir()
    (folder / "keep.txt").touch()
    conf.opt["print/outputPaths"] = {xsl: str(folder)}
    template = printing.PrintTemplate(frame, "x", nodes)
    with pytest.raises(IsADirectoryError, match="is a directory"):
        template._print_xsl2pdf(xsl, "list", "<a/>")
    assert [p.name for p in folder.iterdir()] == ["keep.txt"]
    assert converter == []


def test_print_failed_conversion_keeps_old_pdf(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    tmp_path: Path,
) -> None:
    script = Path(conf.opt["print/convCmd"])
    script.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    xsl = str(conf.TEMPLDIR / "uni-list-a4.xsl")
    out = tmp_path / "old.pdf"
    out.write_bytes(b"old")
    conf.opt["print/outputPaths"] = {xsl: str(out)}
    template = printing.PrintTemplate(frame, "x", nodes)
    with pytest.raises(FileNotFoundError):
        template._print_xsl2pdf(xsl, "list", "<a/>")
    assert out.read_bytes() == b"old"
    assert converter == []


@pytest.mark.parametrize("xsl_name", ["uni-list-a4.xsl", None])
def test_print_save_dialogs_ask_before_overwriting(
    frame: wx.Frame,
    nodes: list[units.Node],
    converter: list[str],
    modals: Modals,
    xsl_name: str | None,
) -> None:
    styles: list[int] = []

    def cancel(dlg: wx.Dialog) -> int:
        styles.append(dlg.GetWindowStyle())
        return wx.ID_CANCEL

    modals.push(cancel)
    template = printing.PrintTemplate(frame, "x", nodes)
    template.save_pdf2path = True
    xsl = str(conf.TEMPLDIR / xsl_name) if xsl_name else None
    template._print_xsl2pdf(xsl, "list", "<a/>")
    assert len(styles) == 1
    assert styles[0] & wx.FD_OVERWRITE_PROMPT


def test_print_missing_converter_shows_error(
    frame: wx.Frame, nodes: list[units.Node], modals: Modals
) -> None:
    conf.opt["print/convCmd"] = "no-such-converter"
    modals.push(choose_template("uni-tree-a4.xsl"))
    printing.PrintTemplate(frame, "x", nodes).print_it()
    assert modals.titles()[-1].startswith("Print error: Converter")


def test_print_xml_output(
    frame: wx.Frame, nodes: list[units.Node], modals: Modals, tmp_path: Path
) -> None:
    target = tmp_path / "data.xml"
    modals.choose(target)
    printing.PrintTemplate(frame, "x", nodes).print_it(xml_output=True)
    assert target.read_text(encoding="utf-8").startswith("<?xml")
    printing.PrintTemplate(frame, "x", nodes).print_it(xml_output=True)
    assert isinstance(modals.shown[-1], wx.FileDialog)
    assert len(modals.shown) == 2


def test_print_unknown_template_shows_error(
    frame: wx.Frame, nodes: list[units.Node], modals: Modals
) -> None:
    printing.PrintTemplate(frame, "x", nodes).print_it("missing.xsl")
    assert modals.titles() == ["Print error: Printing template doesn't exist!"]


def test_print_without_selected_template_shows_error(
    frame: wx.Frame, nodes: list[units.Node], modals: Modals
) -> None:
    modals.push(wx.ID_OK)
    printing.PrintTemplate(frame, "x", nodes).print_it()
    assert modals.titles()[-1] == (
        "Print error: Printing template doesn't exist!"
    )


def test_print_cancel_template_choice(
    frame: wx.Frame, nodes: list[units.Node], modals: Modals, tmp_path: Path
) -> None:
    usertemplates = tmp_path / "user"
    (usertemplates / "sub").mkdir(parents=True)
    (usertemplates / "sub" / "own.xsl").touch()
    conf.opt["print/userTempDir"] = str(usertemplates)
    printing.PrintTemplate(frame, "x", nodes).print_it()
    dlg = factory.kind(modals.shown[0], printdlg.ChoiceTemplateDialog)
    assert any(t[1] == str(Path("sub", "own")) for t in dlg.templates)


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


def test_print_new_renders_jinja(
    frame: wx.Frame,
    nodes: list[units.Node],
    tmp_path: Path,
    modals: Modals,
) -> None:
    printing.PrintTemplate(frame, "x", nodes).print_it_new()
    assert (tmp_path / "templates_jinja" / "lmm-agenda-a4.html").exists()
    modals.push(wx.ID_CANCEL)
    printing.PrintTemplate(frame, "x", []).print_it_new()

    def far_away(dlg: printdlg.ChoiceDatesDialog) -> int:
        dlg.dpc1.SetValue(wx.DateTime.FromDMY(1, 0, 2090))
        dlg.dpc2.SetValue(wx.DateTime.FromDMY(1, 0, 2090))
        return wx.ID_OK

    modals.push(far_away)
    printing.PrintTemplate(frame, "x", []).print_it_new()
    assert modals.titles()[-1] == "Print error: No printing data found!"


def test_print_new_escapes_html(
    frame: wx.Frame, nodes: list[units.Node], tmp_path: Path
) -> None:
    nodes[0].title = "<b>Song & Prayer"
    printing.PrintTemplate(frame, "x", nodes).print_it_new()
    html = (tmp_path / "templates_jinja" / "lmm-agenda-a4.html").read_text(
        encoding="utf-8"
    )
    assert "&lt;b&gt;Song &amp; Prayer" in html
    assert "<b>Song" not in html


def test_print_students(
    frame: wx.Frame,
    proj: project.Project,
    converter: list[str],
    modals: Modals,
) -> None:
    students = [factory.present(proj.students.get(("Alder", "Anna")))]
    printer = printing.PrintStudents(frame, "x", students)
    xml = printer._get_xmltext(printing.XMLHEAD)
    assert xml.count('<student selected="1">') == 1
    printer.print_it()
    assert converter, modals.titles()
    assert converter[0].endswith("Students.pdf")
    printer.ign_fgbgcolors = True
    printer.print_it("missing.xsl")
    assert modals.titles()[-1].startswith("Print error")


# ============================================================================ #
# Print dialogs


def test_selection_history(proj: project.Project, tmp_path: Path) -> None:
    template = str(tmp_path / "a.xsl")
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
        (str(conf.TEMPLDIR / t), n, True) for t, n in conf.STD_TEMPLATES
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
    templates = [(str(conf.TEMPLDIR / "wm-a4.xsl"), "WM", True)]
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
    templates = [(str(conf.TEMPLDIR / "wm-a4.xsl"), "WM", True)]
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
    path = str(conf.TEMPLDIR / "wm-a4.xsl")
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


def test_console_dialog(frame: wx.Frame) -> None:
    dlg = printdlg.ConsoleDialog(frame, "status")
    dlg.fit_window_to_text(20)
    dlg.keystroke_all(fake(wx.KeyEvent, GetKeyCode=wx.WXK_ESCAPE))
    flush_events()
    assert dlg.__class__.__name__ == "ConsoleDialog"


def test_file_picker_dialog_without_parent() -> None:
    win = wx.Frame(None)
    try:
        dlg = printdlg.FilePickerDialog(None, "t", os.sep + "x.pdf")
        assert dlg.get_path() == os.sep + "x.pdf"
        dlg.close_window(fake(wx.CommandEvent))
    finally:
        win.Destroy()
