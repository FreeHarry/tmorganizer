"""A window to list, edit, remove and print all students of a project."""

import logging
import re
from collections.abc import Callable
from pathlib import Path

import ablib.lrtscheduler
import ablib.ui.msgdialog
import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, printing, ui
from tmorganizer.core import units
from tmorganizer.ui import imglib, searchctrl, studentlist
from tmorganizer.ui.dialogs import checkdlg, studenteditdlg, studentimportdlg
from tmorganizer.ui.dialogs.studentimportdlg import (
    STATE_ALLOCATE,
    STATE_COMBINE,
    STATE_IGNORE,
    STATE_REPLACE,
)
from tmorganizer.ui.panels import detailspanel
from tmorganizer.utils import fileio, replagent, ubase

logger = logging.getLogger(__name__)

# Temporary buffer for last column and filter settings
_column_width = []
_filter_cols = []

# ============================================================================ #
# Manager


class StudentManager(wx.Dialog):
    """Dialog to filter, add, edit, import and print the students.

    ``select_names`` are selected at start.
    """

    def __init__(
        self,
        parent: wx.Window,
        select_names: list[str] | None = None,
        title: str = _("Manage students"),
    ) -> None:
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            dlu(parent, (400, 210)),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.select_names = select_names  # list of names
        self.filter_cols = _filter_cols

        self.focused_student = None
        self.is_modify = False

        self.lrt_scheduler = ablib.lrtscheduler.LrtScheduler()

        # Toolbars
        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"student-add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add a new student"))
        self.Bind(wx.EVT_TOOL, self.add_new_student, item)

        bmp = imglib.bundle(r"vcard")
        item = self.tb1.AddTool(
            -1,
            "",
            bmp,
            _("Import student data from extern files"),
            kind=wx.ITEM_DROPDOWN,
        )
        item.SetDropdownMenu(self.build_import_menu())

        self.tb1.AddSeparator()

        #
        self.tb2 = wx.ToolBar(
            self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER | wx.TB_HORZ_TEXT
        )

        bmp = imglib.bundle(r"sel-columns")
        item = self.tb2.AddTool(-1, "", bmp, _("Choose filter columns"))
        self.Bind(wx.EVT_TOOL, self.set_filter_columns, item)
        self.choose_filter_cols_item = item

        self.searchc1 = searchctrl.SearchCtrl(self)
        self.searchc1.Bind(wx.EVT_TEXT, self.search)

        #
        self.tb3 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = self.get_student_scope_bmp(conf.opt["slist/studentScope"])
        item = self.tb3.AddTool(
            -1, "", bmp, _("Toggle student scope (All|Intern|Extern)")
        )
        self.Bind(wx.EVT_TOOL, self.toggle_student_scope, item)
        self.scope_item = item

        bmp = imglib.bundle(r"show-hidden")
        item = self.tb3.AddTool(
            -1,
            "",
            bmp,
            _("Show passive and archived students"),
            kind=wx.ITEM_CHECK,
        )
        self.Bind(wx.EVT_TOOL, self.show_passive_students, item)
        self.show_all_item = item

        self.tb3.AddSeparator()

        bmp = imglib.bundle(r"details")
        item = self.tb3.AddTool(
            -1, "", bmp, _("Show details"), kind=wx.ITEM_CHECK
        )
        self.Bind(wx.EVT_TOOL, self.toggle_details, item)
        self.show_details = item

        #
        self.tb1.Realize()
        self.tb2.Realize()
        self.tb3.Realize()

        self.splitwin = wx.SplitterWindow(
            self, -1, style=wx.SP_LIVE_UPDATE | wx.SP_3D
        )
        self.splitwin.SetSashGravity(1)
        self.splitwin.SetMinimumPaneSize(dlu(self, 75))

        # Student list
        self.studentlist = studentlist.StudentList(self.splitwin)
        self.studentlist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_students)
        self.studentlist.Bind(wx.EVT_RIGHT_DOWN, self.popup_studentlist)
        self.studentlist.Bind(
            wx.EVT_LIST_ITEM_RIGHT_CLICK, self.popup_student_list_item
        )
        self.studentlist.Bind(wx.EVT_KEY_DOWN, self.student_list_key)
        self.studentlist.Bind(wx.EVT_LIST_CACHE_HINT, self.cache_changed)

        # Bind LRT-Scheduler (see baselist.BaseList for details)
        self.studentlist.lrt_scheduler = self.lrt_scheduler

        # Student details panel
        self.detailswin = detailspanel.DetailsPanel(self.splitwin)

        self.splitwin.SplitVertically(
            self.studentlist, self.detailswin, -dlu(self, 150)
        )

        # Bottom row
        self.st1 = wx.StaticText(self, -1, "", style=wx.ST_NO_AUTORESIZE)
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.btn_close.Bind(wx.EVT_BUTTON, self.close_window)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.tb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        sizer.Add(self.tb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        sizer.Add(self.searchc1, 1, wx.EXPAND | wx.RIGHT, 0)
        sizer.Add(self.tb3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        sizer2.Add(self.btn_close, 0, wx.EXPAND | wx.ALL, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(self.splitwin, 1, wx.EXPAND | wx.RIGHT | wx.LEFT, 2)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(sizer3)
        # The best size of splitwin is its whole content; so define the minimum
        self.splitwin.SetMinSize(dlu(self, (200, 85)))
        self.SetMinSize(sizer3.ComputeFittingWindowSize(self))
        self.Layout()

        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

        conf.opt["dimensions"].load_dim(self)
        conf.opt["dimensions"].load_dim(self.splitwin)

        self.set_filter_columns(None, init=True)
        self.show_all_item.Toggle(conf.opt["slist/showAllStudents"])
        self.show_details.Toggle(self.splitwin.IsSplit())
        self.tb3.Realize()

        for col, width in enumerate(_column_width):
            self.studentlist.SetColumnWidth(col, width)

        if conf.get_active_project().students:
            if select_names:
                self.update_student_list(select_names)
                self.studentlist.SetFocus()
            else:
                self.update_student_list(0)
                self.searchc1.SetFocus()

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Reload with F5; focus the search with F7."""
        key = evt.GetKeyCode()
        if key == wx.WXK_F5:
            self.update_student_list()
        elif key == wx.WXK_F7:
            self.searchc1.SetFocus()
            self.searchc1.SetInsertionPointEnd()
        evt.Skip()

    def student_list_key(self, evt: wx.KeyEvent) -> None:
        """Delete students with Del; edit them with F2."""
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_students(None)
        elif key == wx.WXK_F2:
            self.edit_students(None)
        evt.Skip()

    def search(self, evt: wx.CommandEvent) -> None:
        self.update_student_list()
        evt.Skip()

    def set_filter_columns(
        self, evt: wx.CommandEvent | None, init: bool = False
    ) -> None:
        """Let the user choose the columns the search looks into.

        With ``init``, only the label of the tool is set.
        """
        choices = [c.label for c in self.studentlist.columns]
        if not init:
            dlg = checkdlg.CheckDialog(self, _("Columns"), choices)
            dlg.set_selection(self.filter_cols)
            if dlg.ShowModal() != wx.ID_OK:
                dlg.Destroy()
                return

            sel = dlg.get_selection()
            dlg.Destroy()
            if sel == self.filter_cols:
                return
            self.filter_cols.clear()
            if len(sel) < len(choices):
                self.filter_cols.extend(sel)

        label = ""
        if self.filter_cols:
            label = f"'{choices[self.filter_cols[0]]}'"
            if len(self.filter_cols) > 1:
                label += f" + {len(self.filter_cols) - 1} ..."
        self.choose_filter_cols_item.SetLabel(label)
        self.tb2.Realize()
        self.Layout()

        if not init:
            self.update_student_list()

    # ========== #

    def popup_studentlist(self, evt: wx.MouseEvent) -> None:
        """Show the list menu, if the click hit no item."""
        pos = evt.GetPosition()
        sel = self.studentlist.select_item_from_point(pos, on_item_label=True)
        if sel:
            evt.Skip()
        else:
            popupmenu = wx.Menu()
            self.studentlist.select_all(False)

            item = wx.MenuItem(popupmenu, -1, _("Add new") + "\tCtrl+I")
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.add_new_student, item)

            item = wx.MenuItem(popupmenu, -1, _("Generate abbreviation"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.gen_firstname_abbreviations, item)

            popupmenu.AppendSeparator()
            item = wx.MenuItem(
                popupmenu,
                -1,
                _("Passive and archived students"),
                kind=wx.ITEM_CHECK,
            )
            popupmenu.Append(item)
            item.Check(conf.opt["slist/showAllStudents"])
            self.Bind(wx.EVT_MENU, self.show_passive_students, item)

            popupmenu.AppendSeparator()
            submenu = wx.Menu()
            self.print_submenu(submenu)
            item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
            popupmenu.Append(item)

            self.studentlist.PopupMenu(popupmenu, pos)
            popupmenu.Destroy()
            self.Update()

    def popup_student_list_item(self, evt: wx.ListEvent) -> None:
        """Show the menu of the clicked students."""
        sel = self.studentlist.get_selections()

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Add new") + "\tCtrl+I")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.add_new_student, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Edit") + "\tF2")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.edit_students, item)

        item = wx.MenuItem(popupmenu, -1, _("Duplicate") + "\tCtrl+D")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.duplicate_student, item)
        item.Enable(len(sel) == 1)

        item = wx.MenuItem(popupmenu, -1, _("Delete") + "\tDel")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.delete_students, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Generate abbreviation"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.gen_firstname_abbreviations, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(
            popupmenu,
            -1,
            _("Passive and archived students"),
            kind=wx.ITEM_CHECK,
        )
        popupmenu.Append(item)
        item.Check(conf.opt["slist/showAllStudents"])
        self.Bind(wx.EVT_MENU, self.show_passive_students, item)

        popupmenu.AppendSeparator()
        submenu = wx.Menu()
        self.print_submenu(submenu)
        item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
        popupmenu.Append(item)

        self.studentlist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        evt.Skip()

    def cache_changed(self, evt: wx.ListEvent | None) -> None:
        """Update the details and the status line after a selection change."""
        sel = self.studentlist.get_selections()
        selnum = len(sel)
        if self.splitwin.IsSplit():
            if selnum == 1:
                student = self.studentlist.get_data_from_index(sel[0])
                if student != self.focused_student:
                    self.focused_student = student
                    self.update_details()
            elif self.detailswin.IsEnabled():
                self.focused_student = None
                self.update_details()

        c = self.studentlist.GetItemCount()
        info = ngettext(
            "{selnum} of {maxnum} object selected",
            "{selnum} of {maxnum} objects selected",
            c,
        ).format(selnum=selnum, maxnum=c)
        if selnum == 1:
            name = self.studentlist.get_selection_name()
            info += f" »» {name}"
        self.st1.SetLabel(info)
        evt and evt.Skip()

    def toggle_student_scope(self, evt: wx.CommandEvent) -> None:
        """Switch the scope: all, intern, extern students."""
        state = conf.opt["slist/studentScope"] + 1
        if state == 3:
            state = 0
        conf.opt["slist/studentScope"] = state
        bmp = self.get_student_scope_bmp(state)
        self.scope_item.SetNormalBitmap(bmp)
        self.tb3.Realize()
        self.update_student_list()

    def show_passive_students(self, evt: wx.CommandEvent | None) -> None:
        """Toggle showing passive and archived students."""
        state = conf.opt["slist/showAllStudents"] ^ 1
        conf.opt["slist/showAllStudents"] = state
        self.show_all_item.Toggle(state)
        self.tb3.Realize()
        self.update_student_list()

    def toggle_details(self, evt: wx.CommandEvent | None) -> None:
        """Show or hide the details panel."""
        sashpos = self.splitwin.GetSashPosition()
        if self.splitwin.IsSplit():
            self.splitwin.Unsplit(self.detailswin)
            self.splitwin.SetSashPosition(sashpos, False)  # stores it!
        else:
            self.splitwin.SplitVertically(
                self.studentlist, self.detailswin, sashpos
            )
            self.cache_changed(None)

    # ========== #

    def import_google_csv_contacts(self, evt: wx.CommandEvent | None) -> None:
        imp_func = fileio.read_google_csv_contacts
        self.import_student_data(imp_func, "GOOGLE_CSV")

    def import_outlook_csv_contacts(self, evt: wx.CommandEvent | None) -> None:
        imp_func = fileio.read_outlook_csv_contacts
        self.import_student_data(imp_func, "OUTLOOK_CSV")

    def import_vcard_contacts(self, evt: wx.CommandEvent | None) -> None:
        imp_func = fileio.read_vcard_contacts
        self.import_student_data(imp_func, "VCF")

    def add_new_student(self, evt: wx.CommandEvent | None) -> None:
        """Add a student entered in the edit dialog."""
        student = units.Student()
        dlg = studenteditdlg.StudentEditDialog(
            self, [student], _("Add new student")
        )
        if dlg.ShowModal() == wx.ID_OK:
            conf.get_active_project().students.set(student)
            self.studentlist.append_virtual_item(student)
            self.is_modify = True
            self.studentlist.SetFocus()

        dlg.Destroy()

    def edit_students(self, evt: wx.CommandEvent | None) -> None:
        """Edit the selected students."""
        sel = self.studentlist.get_selections_data()
        if sel:
            students = sel
            dlg = studenteditdlg.StudentEditDialog(self, students)
            if dlg.ShowModal() == wx.ID_OK:
                conf.get_active_project().students.update_core_buffers()

                self.update_details()
                self.is_modify = True
                self.studentlist.SetFocus()
            dlg.Destroy()
        evt and evt.Skip()

    def duplicate_student(self, evt: wx.CommandEvent | None) -> None:
        """Add a copy of the selected student under a numbered name."""
        sel = self.studentlist.get_selections_data()
        if sel:
            student = sel[0].get_deepcopy()

            # Increase the name with a counter
            c, name = 1, student.name
            while conf.get_active_project().students.has(name):
                name = (name[0], f"{student.name[1]} ({c})")
                c += 1
            student.name = name

            dlg = studenteditdlg.StudentEditDialog(
                self, [student], _("Duplicate student"), duplicate=True
            )
            if dlg.ShowModal() == wx.ID_OK:
                conf.get_active_project().students.set(student)
                self.studentlist.append_virtual_item(student)
                self.is_modify = True
                self.studentlist.SetFocus()

            dlg.Destroy()

    def delete_students(self, evt: wx.CommandEvent | None) -> None:
        """Delete the selected students after a query."""
        sel = self.studentlist.get_selections_data_tuple()
        if sel:
            msg = ngettext(
                "Delete the student?", "Delete {num} students?", len(sel)
            ).format(num=len(sel))
            msgdlg = wx.MessageDialog(
                self,
                msg,
                _("Delete students?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
            )
            if msgdlg.ShowModal() == wx.ID_YES:
                self.studentlist.Freeze()
                while sel:
                    item_id, student = sel.pop(-1)
                    self.studentlist.delete_virtual_item(item_id)
                    conf.get_active_project().students.delete(student)
                self.studentlist.Thaw()
                self.studentlist.Refresh()
                self.is_modify = True
                self.studentlist.SetFocus()

    def gen_firstname_abbreviations(self, evt: wx.CommandEvent | None) -> None:
        """Set first name abbreviations of the selected, or all, students."""
        if not self.studentlist.GetItemCount():
            return

        if not self.studentlist.GetSelectedItemCount():
            students = self.studentlist.get_all_data()
        else:
            students = self.studentlist.get_selections_data()

        msg = ngettext(
            "Set abbreviation for this student?",
            "Set abbreviations for {num} students?",
            len(students),
        ).format(num=len(students))
        msg += "\n" + _("(Generated from the firstname)")
        cbox = _("Reset also existing abbreviations")
        msgdlg = ablib.ui.msgdialog.MsgDlg(
            self,
            msg,
            _("Generate abbreviations?"),
            checks=[(cbox, False)],
            style=wx.YES_NO | wx.ICON_INFORMATION,
        )
        msgdlg.SetMinSize(dlu(self, (175, -1)))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        reset_existed = msgdlg.get_check_box_state(0)

        self.studentlist.Freeze()

        # First clear existing ones, if reset is active
        if reset_existed:
            for student in students:
                if student.afname:
                    student.afname = ""
                    self.is_modify = True

        # Generate abbreviations for first names
        for student in students:
            if student.afname:
                continue  # jump, if the abbreviation already exists

            firstname = student.name[1]
            exclude = conf.get_active_project().students.get_abbreviations(
                student
            )
            student.afname = ubase.abbrevname(firstname, exclude)
            self.is_modify = True

        self.studentlist.Thaw()
        self.studentlist.Refresh()
        self.studentlist.SetFocus()

    # ========== #

    def print_students(self, evt: wx.CommandEvent | None) -> None:
        """Print the selected, or all, students."""
        if not self.studentlist.GetItemCount():
            return

        if not self.studentlist.GetSelectedItemCount():
            students = self.studentlist.get_all_data()
        else:
            students = self.studentlist.get_selections_data()

        title = _("Print Students")
        prtmp = printing.PrintStudents(self, title, students)
        prtmp.print_it()

    # ========== #

    def close_window(self, evt: wx.Event) -> None:
        """Stop the background tasks, keep the column widths and close."""
        # Terminate lrt scheduler
        self.lrt_scheduler.terminate()

        _column_width.clear()
        for col in range(self.studentlist.GetColumnCount()):
            _column_width.append(self.studentlist.GetColumnWidth(col))

        conf.opt["dimensions"].save_dim(self)
        conf.opt["dimensions"].save_dim(self.splitwin)

        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def print_submenu(self, popupmenu: wx.Menu) -> None:
        """Fill ``popupmenu`` with the print commands."""
        item = wx.MenuItem(popupmenu, -1, _("Students A4"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.print_students, item)

    def build_import_menu(self) -> wx.Menu:
        """Return the menu of the contact import formats."""
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Import from Google Csv-files"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.import_google_csv_contacts, item)

        item = wx.MenuItem(popupmenu, -1, _("Import from Outlook Csv-files"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.import_outlook_csv_contacts, item)

        item = wx.MenuItem(popupmenu, -1, _("Import from vCard-files"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.import_vcard_contacts, item)

        return popupmenu

    def update_student_list(self, *args: int | list[str]) -> None:
        """Run the filtering in the background; see search_to_filter."""
        self.lrt_scheduler.add_wx(self.search_to_filter, *args)

    def search_to_filter(
        self, selection: int | list[str] | None = None
    ) -> None:
        """Fill the list with the filtered students and restore a selection.

        ``selection`` holds names or an index; by default, the current one is
        kept.
        """
        # Build search filter function; filters can be separated with "|"
        findstr = self.searchc1.GetValue()
        if not findstr:
            search_filter = None
        else:
            regex = re.compile(ubase.get_enhanced_findstr(findstr), re.I)
            search_filter = regex.match
        columns = self.filter_cols
        if not columns:
            columns = range(self.studentlist.GetColumnCount())

        scope = conf.opt["slist/studentScope"]

        def scope_filter(x: units.Student) -> bool:
            return (
                (scope == 1 and not x.extern)
                or (scope == 2 and x.extern)
                or not scope
            )

        # Searcher
        def _searcher(student: units.Student) -> bool | None:
            # First check the global show state
            if not (conf.opt["slist/showAllStudents"] or student.is_active()):
                return False

            if not scope_filter(student):
                return False

            # Second check input filter
            if not search_filter:
                return True

            self.lrt_scheduler.interrupt(wx_yield=True)

            # Combine the values of the selected columns, separated by one
            # blank, to a single search value.
            value = " ".join(
                self.studentlist.get_item_text_from_data(student, col)
                for col in columns
            )
            if search_filter(value):
                return True

        if selection is None:
            selection = self.studentlist.get_selections_names()
        self.studentlist.update_list(
            conf.get_active_project().students, _searcher
        )

        if isinstance(selection, list):
            self.studentlist.select_names(*selection)
        elif isinstance(selection, int):
            self.studentlist.Select(selection)
        self.studentlist.ensure_selection_visible()
        if not self.studentlist.GetSelectedItemCount():
            self.cache_changed(None)
        self.studentlist.Refresh()

    def update_details(self) -> None:
        """Show the details of the focused student."""
        if self.focused_student:
            self.detailswin.Enable(True)
            mapping = self.focused_student.get_unique_attr(True)
            template = conf.DETAILS_S_TEMPLATE_2
        else:
            self.detailswin.Enable(False)
            mapping = {"msg": conf.JOKER}
            template = (
                "<!DOCTYPE html>"
                "<body>"
                '<span style="font-weight:bold">'
                "<font size=+2>$msg</font>"
                "</span>"
                "</body>"
            )
        replacer = replagent.Replacer(0, escape_var_chars=True)
        replacer.set_mapping(mapping)
        msg, _used_vars = replacer.replace(template)
        self.detailswin.set_page(msg)

    # ========== #

    def get_student_scope_bmp(self, state: int) -> wx.BitmapBundle:
        """Return the image of scope ``state``."""
        if state == 1:
            return imglib.bundle(r"intern")
        elif state == 2:
            return imglib.bundle(r"extern")
        else:
            return imglib.bundle(r"global")

    def import_student_data(
        self,
        imp_func: Callable[..., list[studentimportdlg.StudentImpData]],
        *wildcards: str,
    ) -> None:
        """Import names, phone numbers and e-mails from contact files.

        ``imp_func`` reads the files; ``wildcards`` are their types in the file
        dialog.
        """
        # Choose import files
        opendir = str(Path.home())
        fdlg = wx.FileDialog(
            self,
            _("Import student data"),
            opendir,
            wildcard=ubase.get_fd_wildcards(*wildcards),
            style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST,
        )
        if fdlg.ShowModal() != wx.ID_OK:
            return
        paths = fdlg.GetPaths()

        try:
            studentdata = imp_func(*paths)
        # Boundary of a user action: any error goes to the user.
        except Exception as err:
            logger.exception("Student import error")
            msgdlg = wx.MessageDialog(
                self,
                _("Import failed with error:") + f"\n{err}",
                _("Import error"),
                wx.OK | wx.ICON_ERROR,
            )
            msgdlg.ShowModal()
            return

        dlg = studentimportdlg.ImportDialog(
            self, _("Import/update student data"), studentdata
        )
        if dlg.ShowModal() == wx.ID_OK:
            studentdata = dlg.get_student_data()

            new_students = set()
            upd_students = set()
            for studn in studentdata:
                name, name_state = studn[0]
                firstname, firstname_state = studn[1]
                phone, phone_state = studn[2]
                email, email_state = studn[3]

                phones = ubase.splitname(phone, ",")
                emails = ubase.splitname(email, ",")

                if (
                    name_state == STATE_IGNORE
                    and firstname_state == STATE_IGNORE
                ):
                    continue
                elif name_state == STATE_IGNORE:
                    pattern = "*" + firstname
                elif firstname_state == STATE_IGNORE:
                    pattern = name + "*"
                else:
                    pattern = ubase.joinname((name, firstname))

                students = conf.get_active_project().students.find(
                    lambda s, pattern=pattern: s.match_name(pattern)
                )

                if not students:
                    if name and name_state != STATE_IGNORE:
                        if firstname_state == STATE_IGNORE:
                            newstudent = units.Student((name, ""))
                        else:
                            newstudent = units.Student((name, firstname))
                        if phone_state != STATE_IGNORE:
                            newstudent.phone_no = ubase.joinname(phones, ", ")
                        if email_state != STATE_IGNORE:
                            newstudent.mailto = ubase.joinname(emails, ", ")
                        new_students.add(newstudent)
                    continue

                for student in students:
                    updstudent = student.get_deepcopy()

                    if (
                        phone_state == STATE_ALLOCATE and not student.phone_no
                    ) or phone_state == STATE_REPLACE:
                        updstudent.phone_no = ubase.joinname(phones, ", ")
                    elif phone_state == STATE_COMBINE:
                        updphones = ubase.splitname(updstudent.phone_no, ",")
                        for p in phones:
                            if p not in updphones:
                                updphones.append(p)
                        updstudent.phone_no = ubase.joinname(updphones, ", ")

                    if (
                        email_state == STATE_ALLOCATE and not student.mailto
                    ) or email_state == STATE_REPLACE:
                        updstudent.mailto = ubase.joinname(emails, ", ")
                    elif email_state == STATE_COMBINE:
                        updmails = ubase.splitname(updstudent.mailto, ",")
                        for e in emails:
                            if e not in updmails:
                                updmails.append(e)
                        updstudent.mailto = ubase.joinname(updmails, ", ")

                    # Put to update queue if something changed
                    if (
                        updstudent.phone_no != student.phone_no
                        or updstudent.mailto != student.mailto
                    ):
                        upd_students.add(updstudent)

            msg_n = ngettext(
                "add one new", "add {num} new", len(new_students)
            ).format(num=len(new_students))
            msg_u = ngettext(
                "update one existing",
                "update {num} existing",
                len(upd_students),
            ).format(num=len(upd_students))

            msgdlg = ablib.ui.msgdialog.MsgDlg(
                self,
                _("Select, which students you want to import ..."),
                _("Import choice"),
                checks=[(msg_n, bool(new_students)), (msg_u, False)],
                style=wx.OK | wx.CANCEL | wx.ICON_QUESTION,
            )
            msgdlg.CenterOnParent()
            if msgdlg.ShowModal() == wx.ID_CANCEL:
                return

            if msgdlg.get_check_box_state(0):
                for newstudent in sorted(new_students):
                    conf.get_active_project().students.set(newstudent)
                    self.studentlist.append_virtual_item(newstudent)
            else:
                new_students.clear()
            if msgdlg.get_check_box_state(1):
                for updstudent in upd_students:
                    oldstudent = conf.get_active_project().students.get(
                        updstudent.get_id()
                    )
                    oldstudent.__dict__.update(updstudent.__dict__)
            else:
                upd_students.clear()

            if new_students or upd_students:
                conf.get_active_project().students.update_core_buffers()
                self.update_details()
                self.studentlist.Refresh()
                self.is_modify = True
                self.studentlist.select_data(*upd_students.union(new_students))
                self.studentlist.ensure_selection_visible()
            else:
                self.studentlist.select_all(False)
            self.studentlist.SetFocus()

            # Info message
            msg = _("Imported students: {add} added and {mod} updated!")
            msg = msg.format(mod=len(upd_students), add=len(new_students))
            msgdlg = wx.MessageDialog(
                self, msg, _("Summary"), wx.OK | wx.ICON_INFORMATION
            )
            msgdlg.ShowModal()

        dlg.Destroy()
