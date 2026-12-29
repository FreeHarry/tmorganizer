"""Implement the printing service."""

from __future__ import annotations

import atexit
import contextlib
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any, override

import ablib.ospath
import ablib.ui.console
import wx
from ablib.ui import choicedialog

from tmorganizer import conf, i18n, templating
from tmorganizer.core import sets, units
from tmorganizer.ui.dialogs import printdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Collection,
        Iterable,
        Iterator,
        Mapping,
    )

    from tmorganizer.ui.manager.nodemanager import NodeManager
    from tmorganizer.ui.manager.studentmanager import StudentManager
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel

logger = logging.getLogger(__name__)

# Files of the user which are no print templates: base, macros and the like
HELPER_FILES = r"_|base\."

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


def get_converter() -> list[str]:
    """Return the command that starts WeasyPrint.

    Raise :exc:`FileNotFoundError` if the bundled program for Windows is
    missing.
    """
    if os.name != "nt":
        # -P: don't import modules from the current directory
        return [sys.executable, "-P", "-m", "weasyprint"]
    if not conf.WEASYPRINT_EXE.exists():
        raise FileNotFoundError(
            i18n.TrText(
                "Converter '{path}' does not exist!", path=conf.WEASYPRINT_EXE
            )
        )
    return [str(conf.WEASYPRINT_EXE)]


def get_user_template_dir() -> str:
    """Return the directory of the user's print templates."""
    return ubase.get_abs_dir(
        conf.opt["print/userTempDir"], cwd=conf.CONFIGDIR_USER
    )


def get_top_nodes(nodes: Iterable[units.Node]) -> set[units.MNode]:
    """Return the meeting nodes of the given nodes."""
    topnodes = set()
    for node in nodes:
        top = node if isinstance(node, units.MNode) else node.get_top()
        if isinstance(top, units.MNode):
            topnodes.add(top)
    return topnodes


# ============================================================================ #
# Template context


class ContextNode:
    """A project, meeting node or student for Jinja templates.

    Templates read its values like attributes, e.g. :code:`node.n_title`.
    """

    def __init__(
        self,
        data: dict[str, str],
        kind: str = "",
        selected: bool = True,
        parent: ContextNode | None = None,
    ) -> None:
        """Set the values and the place in the tree.

        ``data`` maps the attribute names to their values. ``kind`` is the type
        of a meeting node: 'MNode', 'FNode' or 'JNode'.
        """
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
        self.status_dlg: printdlg.ConsoleDialog | None = None

    # ========== #

    def _has_modal_parent(self) -> bool:
        """Return `True` if printing was started in a modal dialog."""
        top = wx.GetTopLevelParent(self.parent)
        return isinstance(top, wx.Dialog) and top.IsModal()

    def _wait_for_status(self) -> None:
        """Wait until the status window is closed, if the parent is modal."""
        dlg, self.status_dlg = self.status_dlg, None
        # A destroyed window is false
        if dlg and self._has_modal_parent():
            # GTK sends all input to the parent unless this is modal, too
            dlg.ShowModal()
            dlg.Destroy()

    def _err_message(self, err: BaseException | str) -> None:
        """Show ``err`` in an error message dialog."""
        msg = err if isinstance(err, str) else i18n.get_error_text(err)
        msgdlg = wx.MessageDialog(
            self.parent, msg, _("Print error"), wx.OK | wx.ICON_ERROR
        )
        msgdlg.ShowModal()

    def _is_suitable(self, info: templating.PrintInfo) -> bool:
        """Return whether a template can print the data of this job."""
        raise NotImplementedError

    def _get_templates(self) -> list[tuple[str, str, bool]]:
        """Return the suitable templates: (path, name, is standard)."""
        templates = []
        for templ, name in conf.STD_TEMPLATES:
            path = str(conf.TEMPLDIR_PRINT / templ)
            templates.append((path, name, True))
        usertempdir = get_user_template_dir()
        pattern = rf"(?!{HELPER_FILES}).+{re.escape(conf.TEMPLATE_SUFFIX)}$"
        for templ in ubase.get_files2dir(usertempdir, 1, pattern):
            path = str(Path(usertempdir, templ))
            stem = templ[: -len(conf.TEMPLATE_SUFFIX)]
            templates.append((path, stem, False))
        return [
            templ
            for templ in templates
            if self._is_suitable(templating.get_print_info(Path(templ[0])))
        ]

    def _choose_pdf_path(self, template: Path, pdf_name: str) -> str | None:
        """Return the output path for ``template``; `None` if cancelled.

        It is empty if the pdf shouldn't be kept. Raise
        :exc:`FileNotFoundError` if the output directory is missing,
        :exc:`IsADirectoryError` if the path is a directory.
        """
        # Forget the paths of missing templates
        outputpaths = conf.opt["print/outputPaths"]
        for path in list(outputpaths):
            if not Path(path).exists():
                del outputpaths[path]

        pdfpath = outputpaths.get(str(template), "")
        if self.save_pdf2path:
            preset = Path(pdfpath) if pdfpath else Path.home() / pdf_name
            fdlg = wx.FileDialog(
                self.parent,
                _("Save pdf-file"),
                str(preset.parent),
                preset.name,
                wildcard=ubase.get_fd_wildcards("PDF"),
                style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
            )
            if fdlg.ShowModal() != wx.ID_OK:
                return None
            pdfpath = fdlg.GetPath()

        if pdfpath:
            if not Path(pdfpath).parent.exists():
                raise FileNotFoundError(
                    i18n.TrText(
                        "Pdf output folder '{path}' does not exist!",
                        path=Path(pdfpath).parent,
                    )
                )
            elif Path(pdfpath).is_dir():
                raise IsADirectoryError(
                    i18n.TrText(
                        "Pdf output path '{path}' is a folder!", path=pdfpath
                    )
                )
        return pdfpath

    def _print_pdf(
        self, template: Path, name: str, values: Mapping[str, object]
    ) -> None:
        """Render ``template`` with ``values``, convert it to pdf and open it.

        ``name`` is the default name of the pdf without suffix. An existing pdf
        is replaced only after the conversion. Raise :exc:`RuntimeError` if the
        conversion fails.
        """
        html = templating.render_print(template, values)
        pdf_name = f"{name}.pdf"
        pdfpath = self._choose_pdf_path(template, pdf_name)
        if pdfpath is None:
            return

        tempdir = tempfile.mkdtemp()
        _temporary_paths.append(tempdir)
        htmlpath = Path(tempdir, "print.html")
        htmlpath.write_text(html, encoding="utf-8")
        pdfpath_temp = Path(tempdir, pdf_name)
        pdfpath = pdfpath or str(pdfpath_temp)

        args = [
            *get_converter(),
            "--verbose",
            # Templates may use the files beside them, but not the network
            "--allowed-protocols=file,data",
            f"--base-url={template.parent.absolute().as_uri()}/",
        ]
        if self.ign_fgbgcolors:
            args.append(f"--stylesheet={conf.TEMPLDIR_PRINT / 'no_colors.css'}")
        args += [str(htmlpath), str(pdfpath_temp)]

        # Prevent showing additional command window on WINNT platform.
        creationflags = 0
        if os.name == "nt":
            creationflags = subprocess.CREATE_NO_WINDOW

        # Pipe output in text control
        if conf.opt["print/showStatus"]:
            details = [
                f"Template : '{template}'",
                f"Pdf dest : '{pdfpath}'",
                f"Language : '{conf.opt['print/language']}'",
                f"Command  : '{subprocess.list2cmdline(args)}'",
            ]
            output = self._convert_with_status(args, details, creationflags)
        else:
            output = self._convert_silently(args, creationflags)

        if output is not None:
            last_line = output.strip().rpartition("\n")[2]
            raise RuntimeError(
                i18n.TrText(
                    "The pdf could not be created: {error}", error=last_line
                )
            )

        # Move pdf-file from tempdir to the target dir and open it with the
        # default app.
        if str(pdfpath_temp) != pdfpath:
            shutil.move(pdfpath_temp, pdfpath)
        ablib.ospath.startfile(pdfpath)

    def _print_template(
        self,
        template: str,
        get_context: Callable[[templating.PrintInfo], Mapping[str, object]],
    ) -> None:
        """Print ``template`` with the context; show errors in a message.

        ``get_context`` gets what the template is made for.
        """
        # The template dialog may end without a selection
        templatepath = Path(get_user_template_dir(), template)
        if not templatepath.is_file():
            self._err_message(_("Printing template doesn't exist!"))
            return

        # Detect name (standard name or basename of path)
        snames = dict(conf.STD_TEMPLATES)
        base = templatepath.name
        templatename = snames.get(base, base[: -len(conf.TEMPLATE_SUFFIX)])

        try:
            info = templating.get_print_info(templatepath)
            self._print_pdf(templatepath, templatename, get_context(info))
        # Boundary of a user action: any error goes to the user.
        except Exception as err:
            logger.exception("Print error")
            self._err_message(err)
        self._wait_for_status()

    def _convert_with_status(
        self, args: list[str], details: list[str], creationflags: int
    ) -> str | None:
        """Run the converter and show ``details`` and its output in a window.

        Return the output if it fails, else `None`.
        """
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
        self.status_dlg = dlg
        dlg.console.accept_mouse_input(False)
        if conf.opt["print/autoCloseStatus"]:
            dlg.fit_window_to_text(max(map(len, details[:-1])))
        dlg.Show()
        dlg.Update()
        self.parent.Update()

        textout = ablib.ui.console.RedirectTextOut(dlg.console)

        def echo(s: str) -> None:
            textout.write(s + "\n")

        echo("\n".join([*details, "", "Run converter ...", ""]))

        lines = []
        dlg.busy = True
        # Escape would close the modal parent
        disabler = wx.WindowDisabler(dlg) if self._has_modal_parent() else None
        try:
            for line in proc.stdout or ():
                lines.append(line)
                echo(line.rstrip())
                wx.GetApp().Yield(onlyIfNeeded=False)
            proc.wait()
        finally:
            del disabler  # enables the windows again
            dlg.busy = False

        dlg.console.accept_mouse_input(True)
        if proc.returncode:
            return "".join(lines)  # keep the window open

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
        return None

    def _convert_silently(
        self, args: list[str], creationflags: int
    ) -> str | None:
        """Run the converter; return its output if it fails, else `None`."""
        with tempfile.TemporaryFile() as log:
            proc = subprocess.Popen(  # noqa: S603 - bundled converter, own paths
                args,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
            )
            # The pdf exists only once the converter is done
            while proc.poll() is None:
                wx.GetApp().Yield(onlyIfNeeded=True)
                wx.MilliSleep(50)
            if not proc.returncode:
                return None
            log.seek(0)
            return log.read().decode("utf-8", "backslashreplace")


# ============================================================================ #
# Printing of meetings


class PrintTemplate(PrintBase[units.Node]):
    """Printing job for nodes with a print template for meetings."""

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

    @override
    def _is_suitable(self, info: templating.PrintInfo) -> bool:
        if info.target == "students":
            return False
        mtyps = {node.mtyp for node in get_top_nodes(self.data)}
        return not info.meeting_types or bool(info.meeting_types & mtyps)

    def _get_context(
        self,
        selprio: int = 0,
        atypes: set[int | str] | None = None,
        mtyps: Collection[int | str] = (),
    ) -> dict[str, Any]:
        """Return the Jinja context of the project, students and meetings.

        If ``selprio`` is 0, all nodes are selected, else only the given ones;
        ``atypes`` limits them to these types. ``mtyps`` leaves out meetings of
        other types, with their students.
        """
        if atypes is None:
            atypes = set()
        topnodes = {
            node
            for node in get_top_nodes(self.data)
            if not mtyps or node.mtyp in mtyps
        }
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

    def print_it(self, template: str = "", whole_weeks: bool = False) -> None:
        """Let the user choose a template and print the nodes with it.

        With ``template``, a path, there is no choice. ``whole_weeks`` asks for
        the date range.
        """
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

        if not template:
            dlg = printdlg.ChoiceTemplateDialog(
                self.parent,
                _("Choose printing template"),
                self._get_templates(),
            )
            if dlg.ShowModal() != wx.ID_OK:
                return

            self.save_pdf2path = dlg.is_save_pdf_to_path()  # update mode
            self.ign_fgbgcolors = dlg.is_ignore_fg_bg_colors()  # update mode

            template = dlg.get_template_path()
            selprio = dlg.get_selection_prio()
            atypes = set(dlg.get_atypes())
            dlg.Destroy()

        self._print_template(
            template,
            lambda info: self._get_context(selprio, atypes, info.meeting_types),
        )


class PrintStudents(PrintBase[units.Student]):
    """Printing job for students with a student template."""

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

    @override
    def _is_suitable(self, info: templating.PrintInfo) -> bool:
        return info.target != "meetings"

    def _choose_templates(self) -> list[str]:
        """Return the paths of the templates the user chooses."""
        templates = self._get_templates()
        dlg = choicedialog.ChoiceDialog(
            self.parent,
            _("Choose printing template"),
            choices=[name for _path, name, _isstd in templates],
        )
        dlg.set_selection([0])
        answer = dlg.ShowModal()
        sel = dlg.get_selection() if answer == wx.ID_OK else []
        dlg.Destroy()
        return [templates[i][0] for i in sel]

    def _get_context(self) -> dict[str, Any]:
        """Return the Jinja context of the project and all students."""
        return {
            "meetings": [],  # for templates made for everything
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

    def print_it(self, template: str = "") -> None:
        """Let the user choose templates and print the students with them.

        With ``template``, a path, there is no choice.
        """
        for path in [template] if template else self._choose_templates():
            self._print_template(path, lambda info: self._get_context())
