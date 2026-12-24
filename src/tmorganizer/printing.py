"""Implement the printing service."""

from __future__ import annotations

import atexit
import codecs
import contextlib
import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

import ablib.ospath
import ablib.ui.console
import wx
from jinja2 import Environment, FileSystemLoader

from tmorganizer import conf
from tmorganizer.core import sets, units
from tmorganizer.ui.dialogs import printdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from tmorganizer.ui.manager.nodemanager import NodeManager
    from tmorganizer.ui.manager.studentmanager import StudentManager
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel

logger = logging.getLogger(__name__)

# Some definitions
XMLNS = "http://4hy.de/tmorganizer/printing"
XMLHEAD = """
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<!-- *********************************************************************** -->
<!-- XML template for printing-->
<!-- *********************************************************************** -->
"""

# Map definition for clearing colour attributes in xsl data
XML_ENC_SEARCHER = re.compile(
    rb'<\? *xml.+?encoding *= *"(?P<enc>.+?)".*\?>', re.I | re.S
)
XSL_SEARCHER = {
    "sep": re.compile(" *[\r\n]+ *", re.I | re.S),
    "tag": re.compile(
        "<xsl:attribute.+?</xsl:attribute>|<fo:.+?>", re.I | re.S
    ),
    "color": re.compile('[a-z-]*color *= *".+?" *', re.I | re.S),
    "color_attr": re.compile('name *= *"[a-z-]*color"', re.I | re.S),
    "border": re.compile(
        'border(-bottom|-left|-right|-top)? *= *".+?" *', re.I | re.S
    ),
    "border_attr": re.compile(
        'name *= *"border(-bottom|-left|-right|-top)?"', re.I | re.S
    ),
}

# ============================================================================ #
# Temporary files

# Cache for created temporary files or dirs which should be removed at exit
_temporary_paths = []


def _remove_temp() -> None:
    """Delete temporary files or dirs."""
    for tempf in _temporary_paths:
        ubase.remove_path(tempf)


atexit.register(_remove_temp)

# ============================================================================ #
# Helpers


def clear_colors(xsldata: str) -> str:
    """Clear all fg-, bg- and border-colours from given xsldata."""

    def _sub(matchobj: re.Match[str]) -> str:
        value = matchobj.group()
        if value.lower().startswith("<xsl:attribute"):
            onelinevalue = XSL_SEARCHER["sep"].sub("", value)
            if XSL_SEARCHER["color_attr"].search(onelinevalue):
                value = f"<!-- {value} -->"
            elif XSL_SEARCHER["border_attr"].search(onelinevalue):
                value += (
                    '<xsl:attribute name="border-color">black</xsl:attribute>'
                )
        else:
            value = XSL_SEARCHER["color"].sub("", value)
            value = XSL_SEARCHER["border"].sub(
                r'\g<0> border-color="black" ', value, count=1
            )
        return value

    return XSL_SEARCHER["tag"].sub(_sub, xsldata)


def find_xml_encoding(fname: str | Path) -> str | None:
    """Detect the encoding of the given xml file."""
    with Path(fname).open("rb") as f:
        if f.read(3) == codecs.BOM_UTF8:
            return "utf-8"
        f.seek(0)
        match = XML_ENC_SEARCHER.search(f.read(2048))  # must be enough
        if match:
            return match.group("enc").decode()
    return None  # use platform dependent encoding


def get_top_nodes(nodes: Iterable[units.Node]) -> set[units.MNode]:
    """Return the meeting nodes of the given nodes."""
    topnodes = set()
    for node in nodes:
        top = node if isinstance(node, units.MNode) else node.get_top()
        if isinstance(top, units.MNode):
            topnodes.add(top)
    return topnodes


# ============================================================================ #
# XML building


class XMLBase:
    """Build xml text line by line, indented by the nesting level."""

    def __init__(
        self, xmldata: list[str] | None = None, indent: int = 2
    ) -> None:
        if xmldata is None:
            xmldata = []
        self.data = xmldata
        self.indent = indent
        self.level = 0

    # ========== #

    def __conv_attr_dict2str(self, attr: dict[str, str]) -> str:
        if not attr:
            return ""
        sl = []
        for a, value in sorted(attr.items()):
            sl.append(f'{a}="{ubase.escape_html(value)}"')
        return " " + " ".join(sl)

    # ========== #

    def add(
        self,
        tag: str,
        text: str | None = None,
        attr: dict[str, str] | None = None,
    ) -> None:
        """Add a line: an opening tag, an element with text, or a closing tag.

        A tag starting with '/' closes; an empty tag adds an empty line.
        """
        if attr is None:
            attr = {}
        if text is None and not attr:
            line = f"<{tag}>" if tag else ""  # no tag: an empty line
        elif text is None:
            sattr = self.__conv_attr_dict2str(attr)
            line = f"<{tag}{sattr}>"
        else:
            sattr = self.__conv_attr_dict2str(attr)
            etext = ubase.escape_html(text)
            line = f"<{tag}{sattr}>{etext}</{tag}>"

        # Reduce level
        closing_tag = tag.startswith("/")
        if closing_tag:
            self.level -= 1

        self.data.append(
            "{}{}\n".format((self.level * self.indent) * " ", line)
        )

        # Extend level
        if tag and not closing_tag and text is None:
            self.level += 1

    def reset_level(self) -> None:
        """Reset the indentation level to the top."""
        self.level = 0

    def get_data(self) -> list[str]:
        """Return the lines built so far."""
        return self.data


class ContextNode:
    """A project, meeting node or student for Jinja templates.

    Templates read the values of ``data`` like attributes, e.g.
    :code:`node.n_title`.
    ``kind`` is the type of a meeting node: 'MNode', 'FNode' or 'JNode'.
    """

    def __init__(
        self,
        data: dict[str, str],
        kind: str = "",
        selected: bool = True,
        parent: ContextNode | None = None,
    ) -> None:
        self.data = data
        self.kind = kind
        self.selected = selected
        self.parent = parent
        self.children: list[ContextNode] = []

    def __getitem__(self, name: str) -> str:
        return self.data[name]

    def __iter__(self) -> Iterator[ContextNode]:
        return iter(self.children)

    def __len__(self) -> int:
        return len(self.children)

    # ========== #

    @property
    def level(self) -> int:
        """The number of nodes above; 0 for a meeting."""
        return self.parent.level + 1 if self.parent else 0

    def iter_all(self) -> Iterator[ContextNode]:
        """Yield all nodes below, each one before its own children."""
        for child in self.children:
            yield child
            yield from child.iter_all()


def get_project_context() -> ContextNode:
    """Return the active project for Jinja templates."""
    project = conf.get_active_project()
    return ContextNode(project.get_unique_attr(as_dict=True))


# ============================================================================ #
# Printing


class PrintBase[T: (units.Node, units.Student)]:
    """Base of the printing jobs: run the converter and show the pdf."""

    def __init__(self, parent: wx.Window, title: str, data: list[T]) -> None:
        self.parent = parent
        self.title = title
        self.data = data  # a list of data objects

        # Set this as pre default; can be changed in temp choice dlg
        self.save_pdf2path = conf.opt["print/openSaveDlg"]
        self.ign_fgbgcolors = conf.opt["print/ignColors"]

    # ========== #

    def _err_message(self, err: BaseException | str) -> None:
        """Show ``err`` in an error message dialog."""
        msgdlg = wx.MessageDialog(
            self.parent, str(err), _("Print error"), wx.OK | wx.ICON_ERROR
        )
        msgdlg.ShowModal()

    def _print_xsl2pdf(
        self, templatepath: str | None, template_name: str, xmltext: str
    ) -> None:
        """Convert ``xmltext`` with the xsl template into a pdf and open it.

        Without a template path the xml is saved to a chosen file instead. Raise
        :exc:`FileNotFoundError` if the converter, the output directory or the
        converted pdf is missing, :exc:`IsADirectoryError` if the output path is
        a directory. An existing pdf is replaced only after the conversion.
        """
        if not templatepath:
            fdlg = wx.FileDialog(
                self.parent,
                _("Save xml-file"),
                "",
                template_name,
                wildcard="XML file (*.xml)|*.xml",
                style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
            )
            if fdlg.ShowModal() != wx.ID_OK:
                return

            xmlpath = fdlg.GetPath()
            Path(xmlpath).write_text(xmltext, encoding="utf-8")
            return

        xslpath = templatepath
        if self.ign_fgbgcolors:
            encoding = find_xml_encoding(templatepath)
            xsldata = clear_colors(
                Path(templatepath).read_text(encoding=encoding)
            )
            xslpath = f"{templatepath}_no_colors.tmp"
            Path(xslpath).write_text(xsldata, encoding=encoding)
            _temporary_paths.append(xslpath)

        # Detect the converter
        for searchpath in [conf.CONFIGDIR_USER, conf.CONFIGDIR]:
            converter = ubase.get_abs_dir(
                conf.opt["print/convCmd"], cwd=searchpath
            )
            if Path(converter).exists():
                break
        else:
            raise FileNotFoundError(
                "Converter '{}' does not exist!".format(
                    conf.opt["print/convCmd"]
                )
            )

        # Clean output path buffer
        for templ in list(conf.opt["print/outputPaths"].keys()):
            if not Path(templ).exists():
                conf.opt["print/outputPaths"].pop(templ, None)

        tempdir = tempfile.mkdtemp()
        _temporary_paths.append(tempdir)

        # Detect the pdf output path
        pdf_name = template_name + ".pdf"
        pdfpath = conf.opt["print/outputPaths"].get(templatepath)
        pdfpath_temp = str(Path(tempdir, pdf_name))
        if not pdfpath:
            if self.save_pdf2path:
                pdfpath = str(Path.home() / pdf_name)
            else:
                pdfpath = pdfpath_temp

        if self.save_pdf2path:
            fdlg = wx.FileDialog(
                self.parent,
                _("Save pdf-file"),
                str(Path(pdfpath).parent),
                Path(pdfpath).name,
                wildcard=ubase.get_fd_wildcards("PDF"),
                style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
            )
            if fdlg.ShowModal() != wx.ID_OK:
                return
            pdfpath = fdlg.GetPath()

        pdfdir = Path(pdfpath).parent
        if not pdfdir.exists():
            raise FileNotFoundError(
                f"Pdf output dir '{pdfdir}' does not exist!"
            )
        elif Path(pdfpath).is_dir():
            raise IsADirectoryError(
                f"Pdf output path '{pdfpath}' is a directory!"
            )

        xmlpath = str(Path(tempdir, template_name + ".xml"))
        Path(xmlpath).write_text(xmltext, encoding="utf-8")

        # Open process with args:
        # CONVERTER, XMLFILE, XSLFILE, PDFFILE, LANG
        printlang = conf.opt["print/language"]
        args = [converter, xmlpath, xslpath, pdfpath_temp, printlang]

        # Prevent showing additional command window on WINNT platform.
        creationflags = 0
        if os.name == "nt":
            creationflags = subprocess.CREATE_NO_WINDOW

        # Pipe output in text control
        if conf.opt["print/showStatus"]:
            proc = subprocess.Popen(  # noqa: S603 - bundled converter, own paths
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
                text=True,
                encoding="utf-8",
                errors="backslashreplace",
            )

            dlg = printdlg.ConsoleDialog(self.parent, _("Printing status..."))
            dlg.console.accept_mouse_input(False)
            if conf.opt["print/autoCloseStatus"]:
                dlg.fit_window_to_text(max(map(len, args)) + 13)
            dlg.Show()
            dlg.Update()
            self.parent.Update()

            textout = ablib.ui.console.RedirectTextOut(dlg.console)

            def echo(s: str) -> None:
                textout.write(s + "\n")

            echo("=" * 41)
            echo("Call converter with following options ...")
            echo("=" * 41)
            echo("")
            echo(f"Converter: '{converter}'")
            echo(f"Template : '{xslpath}'")
            echo(f"Xml data : '{xmlpath}'")
            echo(f"Pdf temp : '{pdfpath_temp}'")
            echo(f"Pdf dest : '{pdfpath}'")
            echo(f"Language : '{printlang}'")
            echo("")
            echo("=" * 17)
            echo("Run converter ...")
            echo("=" * 17)
            echo("")

            for line in proc.stdout or ():
                echo(line.rstrip())
                wx.GetApp().Yield(onlyIfNeeded=False)
            proc.wait()

            dlg.console.accept_mouse_input(True)
            if conf.opt["print/autoCloseStatus"]:

                def _close() -> None:
                    # The dialog may be destroyed in the meantime.
                    with contextlib.suppress(RuntimeError):
                        if not dlg:
                            return
                        elif self.parent.FindFocus() != dlg.console:
                            dlg.close_window(None)
                        else:
                            wx.CallLater(500, _close)

                wx.CallLater(500, _close)
        else:
            proc = subprocess.Popen(  # noqa: S603 - bundled converter, own paths
                args, creationflags=creationflags
            )
            # The pdf exists only once the converter is done
            while proc.poll() is None:
                wx.GetApp().Yield(onlyIfNeeded=True)
                wx.MilliSleep(50)

        # Move pdf-file from tempdir to the target dir and open it with the
        # default app.
        if pdfpath_temp != pdfpath:
            shutil.move(pdfpath_temp, pdfpath)
        if Path(pdfpath).exists():
            ablib.ospath.startfile(pdfpath)


class PrintTemplate(PrintBase[units.Node]):
    """Print nodes with a meeting template."""

    def __init__(
        self,
        parent: NodeManager | SchedulePanel | wx.Frame,
        title: str,
        data: list[units.Node],
    ) -> None:
        """Hold the nodes to print, in any order.

        ``title`` is the title of the template.
        """
        super().__init__(parent, title, data)

    # ========== #

    def _get_xmltext(
        self,
        template_head: str,
        selprio: int = 0,
        atypes: set[int | str] | None = None,
    ) -> str:
        """Return the xml data of the project, students and meetings.

        The document starts with ``template_head``. If ``selprio`` is 0, all
        nodes are selected, else only the given ones; ``atypes`` limits them to
        these types.
        """
        if atypes is None:
            atypes = set()
        topnodes = get_top_nodes(self.data)
        selnodes = set(self.data)

        students = set()
        for topnode in topnodes:
            students.add(topnode.get_student())
            students.update(topnode.get_assistant_students())
            for subnode in topnode.iter_all():
                students.add(subnode.get_student())
                students.update(subnode.get_assistant_students())
        students.discard(units.Student())  # remove empty student if exist!

        # Xml adder
        xml = XMLBase([template_head.lstrip()])

        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns": XMLNS})

        xml.add(r"project")
        attr = conf.get_active_project().get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        xml.add(r"students")
        for student in sorted(students):
            xml.add(r"student")
            attr = student.get_unique_attr()
            for key, value in attr:
                xml.add(key, value)
            xml.add(r"/student")
        xml.add(r"/students")

        def walk_node(node: units.Node, level: int = 0) -> None:
            objtyp = node.get_objtype_str()
            attr = node.get_unique_attr()

            selected = int(
                (selprio == 0 or node in selnodes)
                and (not atypes or node.typ in atypes)
            )

            xml.add(r"node", attr={"selected": str(selected), "typ": objtyp})
            for key, value in attr:
                if isinstance(value, list):
                    xml.add(key)
                    for subkey, subvalue in value:
                        xml.add(subkey, subvalue)
                    xml.add(rf"/{key}")
                else:
                    xml.add(key, value)

            if node.children:
                for child in node.children:
                    walk_node(child, level + 1)

            xml.add(r"/node")

        xml.add(r"meetings")
        for topnode in sorted(topnodes, key=sets.msorter):
            walk_node(topnode)
        xml.add(r"/meetings")

        xml.add(r"/tmodata")

        return "".join(xml.get_data())

    def _get_context(
        self, selprio: int = 0, atypes: set[int | str] | None = None
    ) -> dict[str, Any]:
        """Return the Jinja context of the project, students and meetings.

        See :meth:`_get_xmltext` for the parameters.
        """
        if atypes is None:
            atypes = set()
        topnodes = get_top_nodes(self.data)
        selnodes = set(self.data)

        students = set()
        for topnode in topnodes:
            students.add(topnode.get_student())
            students.update(topnode.get_assistant_students())
            for subnode in topnode.iter_all():
                students.add(subnode.get_student())
                students.update(subnode.get_assistant_students())
        students.discard(units.Student())  # remove empty student if exist!

        def walk_node(
            node: units.Node, parent: ContextNode | None = None
        ) -> ContextNode:
            ctxnode = ContextNode(
                node.get_unique_attr(as_dict=True),
                node.get_objtype_str(),
                (selprio == 0 or node in selnodes)
                and (not atypes or node.typ in atypes),
                parent,
            )
            ctxnode.children = [
                walk_node(child, ctxnode) for child in node.children or ()
            ]
            return ctxnode

        return {
            "project": get_project_context(),
            "students": [
                ContextNode(student.get_unique_attr(as_dict=True))
                for student in sorted(students)
            ],
            "meetings": [
                walk_node(node) for node in sorted(topnodes, key=sets.msorter)
            ],
        }

    # ========== #

    def print_it(
        self,
        template: str = "",
        whole_weeks: bool = False,
        xml_output: bool = False,
    ) -> None:
        """Let the user choose a template and print the nodes with it.

        With ``template``, a path, there is no choice. ``whole_weeks`` asks for
        the date range. ``xml_output`` saves the xml data instead of a pdf.
        """
        usertempdir = ubase.get_abs_dir(
            conf.opt["print/userTempDir"], cwd=conf.CONFIGDIR_USER
        )
        templatepath: str | None = None
        selprio = 0
        atypes = set()

        if not self.data or whole_weeks:
            dlg = printdlg.ChoiceDatesDialog(self.parent, self.data)
            if dlg.ShowModal() != wx.ID_OK:
                return

            mindt, maxdt = dlg.get_min_max_date()
            dlg.Destroy()

            self.data = conf.get_active_project().meetings.get_nodes2period(
                mindt, maxdt
            )
            if not self.data:
                self._err_message(_("No printing data found!"))
                return

        # Get the current template filename or an empty string, if xml is on
        if xml_output:
            template = ""
        elif not template:
            # Collect templates; list like [(path, name, isstd), ..]
            templates = []
            for templ, name in conf.STD_TEMPLATES:
                path = str(conf.TEMPLDIR / templ)
                templates.append((path, name, True))
            for templ in ubase.get_files2dir(usertempdir, 1, r".*\.(xsl)$"):
                path = str(Path(usertempdir, templ))
                stem = str(Path(templ).with_suffix(""))
                templates.append((path, stem, False))

            dlg = printdlg.ChoiceTemplateDialog(
                self.parent, _("Choose printing template"), templates
            )
            if dlg.ShowModal() != wx.ID_OK:
                return

            self.save_pdf2path = dlg.is_save_pdf_to_path()  # update mode
            self.ign_fgbgcolors = dlg.is_ignore_fg_bg_colors()  # update mode

            template = dlg.get_template_path()
            selprio = dlg.get_selection_prio()
            atypes = set(dlg.get_atypes())
            dlg.Destroy()

        if template:
            templatepath = str(Path(usertempdir, template))
            if not Path(templatepath).is_file():
                self._err_message(_("Printing template doesn't exist!"))
                return
        elif not xml_output:
            # The template dialog may end without a selection
            self._err_message(_("Printing template doesn't exist!"))
            return

        # Detect name (standard name or basename of path)
        snames = dict(conf.STD_TEMPLATES)
        base = Path(template).name
        templatename = Path(snames.get(base, base)).stem

        try:
            # Form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD, selprio, atypes)
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        # Boundary of a user action: any error goes to the user.
        except Exception as err:
            logger.exception("Print error")
            self._err_message(err)

    ### TESTING NEW PRINT FUNCTIONALITY ###
    def print_it_new(
        self,
        template: str = "",
        whole_weeks: bool = False,
        xml_output: bool = False,
    ) -> None:
        """Render the experimental Jinja template next to it, as html."""
        selprio = 0
        atypes = set()

        if not self.data or whole_weeks:
            dlg = printdlg.ChoiceDatesDialog(self.parent, self.data)
            if dlg.ShowModal() != wx.ID_OK:
                return

            mindt, maxdt = dlg.get_min_max_date()
            dlg.Destroy()

            self.data = conf.get_active_project().meetings.get_nodes2period(
                mindt, maxdt
            )
            if not self.data:
                self._err_message(_("No printing data found!"))
                return

        template_dir = conf.TEMPLDIR.parent / "templates_jinja"
        template_name = "lmm-agenda-a4.html.jinja"

        env = Environment(
            loader=FileSystemLoader(template_dir),
            trim_blocks=True,
            lstrip_blocks=True,
            autoescape=True,
        )

        # Render the template in context.
        jtemplate = env.get_template(template_name)
        context = self._get_context(selprio, atypes)
        result = jtemplate.render(context)

        outputpath = Path(template_dir, template_name).with_suffix("")
        outputpath.write_text(result, encoding="utf-8")
        print("File is saved!")

        # Useful links:
        # - Headless print options in Chromium
        #   - https://stackoverflow.com/questions/46077392/additional-options-in-chrome-headless-print-to-pdf
        # - Header and Footer when printing html
        #   - https://medium.com/@Idan_Co/the-ultimate-print-html-template-with-header-footer-568f415f6d2a
        # - i18n with jinja and babel
        #   - https://github.com/iver56/python-i18n-basics

    ### TESTING NEW PRINT FUNCTIONALITY ###


class PrintStudents(PrintBase[units.Student]):
    """Print students with a student template."""

    def __init__(
        self,
        parent: StudentManager | wx.Frame,
        title: str,
        data: list[units.Student],
    ) -> None:
        """Hold the students to print.

        ``title`` is the title of the template.
        """
        super().__init__(parent, title, data)

        # Overwrite default values
        self.save_pdf2path = False

    # ========== #

    def _get_xmltext(self, template_head: str) -> str:
        """Return the xml data of the project and all students."""
        xml = XMLBase([template_head.lstrip()])

        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns": XMLNS})

        xml.add(r"project")
        attr = conf.get_active_project().get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        xml.add(r"students")
        for student in sorted(conf.get_active_project().students):
            selected = str(int(student in self.data))
            xml.add(r"student", attr={"selected": selected})

            attr = student.get_unique_attr()
            for key, value in attr:
                xml.add(key, value)
            xml.add(r"/student")
        xml.add(r"/students")

        xml.add(r"/tmodata")
        return "".join(xml.get_data())

    def _get_context(self) -> dict[str, Any]:
        """Return the Jinja context of the project and all students."""
        return {
            "project": get_project_context(),
            "students": [
                ContextNode(
                    student.get_unique_attr(as_dict=True),
                    selected=student in self.data,
                )
                for student in sorted(conf.get_active_project().students)
            ],
        }

    # ========== #

    def print_it(self, template: str = r"stu-list.xsl") -> None:
        """Print the students with ``template``."""
        templatepath = str(conf.TEMPLDIR / template)
        templatename = _("Students")
        try:
            # Form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD)
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        # Boundary of a user action: any error goes to the user.
        except Exception as err:
            logger.exception("Print error")
            self._err_message(err)
