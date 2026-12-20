# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Implement the printing service."""

from __future__ import annotations

import atexit
import codecs
import contextlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import ablib.ospath
import ablib.ui.console
import wx
from jinja2 import Environment, FileSystemLoader, select_autoescape

from tmorganizer import conf
from tmorganizer.core import sets, units
from tmorganizer.ui.dialogs import printdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from tmorganizer.ui.manager.nodemanager import NodeManager
    from tmorganizer.ui.manager.studentmanager import StudentManager
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel

# Some definitions
XMLNS = "http://4hy.de/tmorganizer/printing"
XMLHEAD = """
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<!-- *********************************************************************** -->
<!-- XML template for printing-->
<!-- *********************************************************************** -->
"""

# Map definition for clearing color attributes in xsl data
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

# Cache for created temporary files or dirs which should be removed at exit
_temporary_paths = []


def _remove_temp() -> None:
    """Delete temporary files or dirs."""
    for tempf in _temporary_paths:
        ubase.remove_path(tempf)


atexit.register(_remove_temp)

# ============================================================================ #


def clear_colors(xsldata: str) -> str:
    """Clears all fg-, bg- and border-colors from given xsldata."""

    def _sub(matchobj: re.Match) -> str:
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


class XMLBase:
    def __init__(self, xmldata: list | None = None, indent: int = 2) -> None:
        if xmldata is None:
            xmldata = []
        self.data = xmldata
        self.indent = indent
        self.level = 0

    def __conv_attr_dict2str(self, attr: dict) -> str:
        if not attr:
            return ""
        sl = []
        for a, value in sorted(attr.items()):
            sl.append(f'{a}="{ubase.escape_html(value)}"')
        return " " + " ".join(sl)

    # ========== #

    def add(
        self, tag: str, text: str | None = None, attr: dict | None = None
    ) -> None:
        # Build xml line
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

        # Add to data buffer
        self.data.append(
            "{}{}\n".format((self.level * self.indent) * " ", line)
        )

        # Extend level
        if tag and not closing_tag and text is None:
            self.level += 1

    def reset_level(self) -> None:
        self.level = 0

    def get_data(self) -> list:
        return self.data


class ContextNode:
    def __init__(self) -> None:
        """Represent a node of the context data for Jinja templates."""
        self.children: list[ContextNode] = []
        self.data: dict = {}
        self.attr: dict = {}

    def __iter__(self) -> Iterator[ContextNode]:
        return iter(self.children)

    def __len__(self) -> int:
        return len(self.children)


# ============================================================================ #


class PrintError(Exception):
    pass


class PrintBase:
    def __init__(self, parent: wx.Window, title: str, data: list) -> None:
        self.parent = parent
        self.title = title
        self.data = data  # a list of data objects

        # Set this as pre default; can be changed in temp choice dlg
        self.save_pdf2path = conf.opt["print/openSaveDlg"]
        self.ign_fgbgcolors = conf.opt["print/ignColors"]

    # ========== #

    def _err_message(self, err: BaseException | str) -> None:
        msgdlg = wx.MessageDialog(
            self.parent, str(err), _("Print error"), wx.OK | wx.ICON_ERROR
        )
        msgdlg.ShowModal()

    def _print_xsl2pdf(
        self, templatepath: str | None, template_name: str, xmltext: str
    ) -> None:
        # Print/save xml
        if not templatepath:
            fdlg = wx.FileDialog(
                self.parent,
                _("Save xml-file"),
                "",
                template_name,
                wildcard="XML file (*.xml)|*.xml",
                style=wx.FD_SAVE,
            )
            if fdlg.ShowModal() != wx.ID_OK:
                return

            xmlpath = fdlg.GetPath()
            Path(xmlpath).write_text(xmltext, encoding="utf-8")
            return

        # Clear colors when ignore option is set
        if self.ign_fgbgcolors:
            # Read and convert
            encoding = find_xml_encoding(templatepath)
            xsldata = clear_colors(
                Path(templatepath).read_text(encoding=encoding)
            )
            # Write
            templatepath = f"{templatepath}_no_colors.tmp"
            Path(templatepath).write_text(xsldata, encoding=encoding)
            _temporary_paths.append(templatepath)

        # Detect the converter
        for searchpath in [conf.CONFIGDIR_USER, conf.CONFIGDIR]:
            converter = ubase.get_abs_dir(
                conf.opt["print/convCmd"], cwd=searchpath
            )
            if Path(converter).exists():
                break
        else:
            raise PrintError(
                "Converter '{}' does not exist!".format(
                    conf.opt["print/convCmd"]
                )
            )

        # Clean output path buffer
        for templ in list(conf.opt["print/outputPaths"].keys()):
            if not Path(templ).exists():
                conf.opt["print/outputPaths"].pop(templ, None)

        # Create a tempdir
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
                style=wx.FD_SAVE,
            )
            if fdlg.ShowModal() != wx.ID_OK:
                return
            pdfpath = fdlg.GetPath()

        pdfdir = Path(pdfpath).parent
        if not pdfdir.exists():
            raise PrintError(f"Pdf output dir '{pdfdir}' does not exist!")
        elif Path(pdfpath).exists():
            ubase.remove_path(pdfpath, silent=False)

        # Write xml file
        xmlpath = str(Path(tempdir, template_name + ".xml"))
        Path(xmlpath).write_text(xmltext, encoding="utf-8")

        # Open process with args:
        # CONVERTER, XMLFILE, XSLFILE, PDFFILE, LANG
        printlang = conf.opt["print/language"]
        args = [converter, xmlpath, templatepath, pdfpath_temp, printlang]

        # Prevent showing additional command window on WINNT platform.
        creationflags = 0
        if os.name == "nt":
            creationflags = subprocess.CREATE_NO_WINDOW

        # Pipe output in text control
        if conf.opt["print/showStatus"]:
            # The converter is bundled; the other arguments are own paths.
            proc = subprocess.Popen(  # noqa: S603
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

            # Print header
            echo("=" * 41)
            echo("Call converter with following options ...")
            echo("=" * 41)
            echo("")
            echo(f"Converter: '{converter}'")
            echo(f"Template : '{templatepath}'")
            echo(f"Xml data : '{xmlpath}'")
            echo(f"Pdf temp : '{pdfpath_temp}'")
            echo(f"Pdf dest : '{pdfpath}'")
            echo(f"Language : '{printlang}'")
            echo("")
            echo("=" * 17)
            echo("Run converter ...")
            echo("=" * 17)
            echo("")

            # Print status messages
            for line in proc.stdout or ():
                echo(line.rstrip())
                wx.GetApp().Yield(onlyIfNeeded=False)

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
            # The converter is bundled; the other arguments are own paths.
            proc = subprocess.Popen(  # noqa: S603
                args, creationflags=creationflags
            )

        # Move pdf-file from tempdir to the target dir and open it with the
        # default app.
        if pdfpath_temp != pdfpath:
            shutil.move(pdfpath_temp, pdfpath)
        if Path(pdfpath).exists():
            ablib.ospath.startfile(pdfpath)


class PrintTemplate(PrintBase):
    def __init__(
        self,
        parent: NodeManager | SchedulePanel | wx.Frame,
        title: str,
        data: list,
    ) -> None:
        """Prints a standard template.

        :param parent: a widget object that works as a parent.
        :param title: the title of the template.
        :param data: a [unsorted] list of node objects.
        """
        super().__init__(parent, title, data)

    def _get_xmltext(
        self, template_head: str, selprio: int = 0, atypes: set | None = None
    ) -> str:
        if atypes is None:
            atypes = set()
        topnodes = get_top_nodes(self.data)
        selnodes = set(self.data)

        # Collect containing students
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

        # Build xml tree
        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns": XMLNS})

        # Add project elements
        xml.add(r"project")
        attr = conf.get_active_project().get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        # Add student elements
        xml.add(r"students")
        for student in sorted(students):
            xml.add(r"student")
            attr = student.get_unique_attr()
            for key, value in attr:
                xml.add(key, value)
            xml.add(r"/student")
        xml.add(r"/students")

        # Add meeting and its subnode elements
        def walk_node(node: units.Node, level: int = 0) -> None:
            objtyp = node.get_objtype_str()
            attr = node.get_unique_attr()

            # Check if selected and in assignment types
            selected = int(
                (selprio == 0 or node in selnodes)
                and (not atypes or node.typ in atypes)
            )

            xml.add(r"node", attr={"selected": str(selected), "typ": objtyp})
            for key, value in attr:
                if isinstance(value, list):
                    # Create subelements if a list of tuples is given
                    xml.add(key)
                    for subkey, subvalue in value:
                        xml.add(subkey, subvalue)
                    xml.add(rf"/{key}")
                else:
                    # Create the element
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

    def _get_context(self, selprio: int = 0, atypes: set | None = None) -> dict:
        if atypes is None:
            atypes = set()
        topnodes = get_top_nodes(self.data)
        selnodes = set(self.data)

        # Collect containing students
        students = set()
        for topnode in topnodes:
            students.add(topnode.get_student())
            students.update(topnode.get_assistant_students())
            for subnode in topnode.iter_all():
                students.add(subnode.get_student())
                students.update(subnode.get_assistant_students())
        students.discard(units.Student())  # remove empty student if exist!

        # Context is a mapping.
        context = {}

        # Add project elements
        rootctxnode = context["project"] = ContextNode()
        rootctxnode.data = conf.get_active_project().get_unique_attr(
            as_dict=True
        )

        # Add student elements
        rootctxnode = context["students"] = ContextNode()
        for student in sorted(students):
            ctxnode = ContextNode()
            ctxnode.data = student.get_unique_attr(as_dict=True)
            rootctxnode.children.append(ctxnode)

        # Add meetings and its subnode elements recursively
        def walk_node(
            node: units.Node,
            ctxnode: ContextNode,
            level: int = 0,
        ) -> None:
            objtyp = node.get_objtype_str()

            # Check if selected and in assignment types
            selected = int(
                (selprio == 0 or node in selnodes)
                and (not atypes or node.typ in atypes)
            )
            ctxnode.data = node.get_unique_attr(as_dict=True)
            ctxnode.attr = {"selected": str(selected), "typ": objtyp}
            if node.children:
                for child in node.children:
                    ctxchild = ContextNode()
                    ctxnode.children.append(ctxchild)
                    walk_node(child, ctxchild, level + 1)

        rootctxnode = context["meetings"] = ContextNode()
        for node in sorted(topnodes, key=sets.msorter):
            ctxnode = ContextNode()
            walk_node(node, ctxnode)
            rootctxnode.children.append(ctxnode)

        return context

    # ========== #

    def print_it(
        self,
        template: str = "",
        whole_weeks: bool = False,
        xml_output: bool = False,
    ) -> None:
        usertempdir = ubase.get_abs_dir(
            conf.opt["print/userTempDir"], cwd=conf.CONFIGDIR_USER
        )
        selprio = 0
        atypes = set()

        # Check existing of printing template
        if not self.data or whole_weeks:
            dlg = printdlg.ChoiceDatesDialog(self.parent, self.data)
            if dlg.ShowModal() != wx.ID_OK:
                return

            mindt, maxdt = dlg.get_min_max_date()
            dlg.Destroy()

            # Get time bounded data
            self.data = conf.get_active_project().meetings.get_nodes2period(
                mindt, maxdt
            )
            if not self.data:
                self._err_message(_("No printing data found!"))
                return

        # Get the current template filename or an empty string, if xml is on
        if xml_output:
            template = ""
            templatepath = None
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

            # Open choice dialog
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

        # Check the template path
        if template:
            templatepath = str(Path(usertempdir, template))
            if not Path(templatepath).is_file():
                self._err_message(_("Printing template doesn't exist!"))
                return

        # Detect name (standard name or basename of path)
        snames = dict(conf.STD_TEMPLATES)
        base = Path(template).name
        templatename = Path(snames.get(base, base)).stem

        # Print template
        try:
            # Form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD, selprio, atypes)
            # Do print
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        except Exception as err:
            self._err_message(err)

    ### TESTING NEW PRINT FUNCTIONALITY ###

    def print_it_new(
        self,
        template: str = "",
        whole_weeks: bool = False,
        xml_output: bool = False,
    ) -> None:
        selprio = 0
        atypes = set()

        # Check existing of printing template
        if not self.data or whole_weeks:
            dlg = printdlg.ChoiceDatesDialog(self.parent, self.data)
            if dlg.ShowModal() != wx.ID_OK:
                return

            mindt, maxdt = dlg.get_min_max_date()
            dlg.Destroy()

            # Get time bounded data
            self.data = conf.get_active_project().meetings.get_nodes2period(
                mindt, maxdt
            )
            if not self.data:
                self._err_message(_("No printing data found!"))
                return

        template_dir = conf.TEMPLDIR.parent / "templates_jinja"
        template_name = "lmm-agenda-a4.html.jinja"

        # Build jinja template environment
        env = Environment(
            loader=FileSystemLoader(template_dir),
            trim_blocks=True,
            lstrip_blocks=True,
            autoescape=select_autoescape(
                enabled_extensions=("jinja"),
            ),
        )

        # Render the template in context.
        jtemplate = env.get_template(template_name)
        context = self._get_context(selprio, atypes)
        result = jtemplate.render(context)

        # Write to storage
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


class PrintStudents(PrintBase):
    def __init__(
        self, parent: StudentManager | wx.Frame, title: str, data: list
    ) -> None:
        """Prints a student template.

        :param parent: a widget object that works as a parent.
        :param title: the title of the template.
        :param data: a list of students.
        """
        super().__init__(parent, title, data)

        # Overwrite default values
        self.save_pdf2path = False

    def _get_xmltext(self, template_head: str) -> str:
        # Xml adder
        xml = XMLBase([template_head.lstrip()])

        # Build xml tree
        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns": XMLNS})

        # Add project elements
        xml.add(r"project")
        attr = conf.get_active_project().get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        # Add student elements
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

    # ========== #

    def print_it(self, template: str = r"stu-list.xsl") -> None:
        templatepath = str(conf.TEMPLDIR / template)
        templatename = _("Students")
        try:
            # Form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD)
            # Do print
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        except Exception as err:
            self._err_message(err)
