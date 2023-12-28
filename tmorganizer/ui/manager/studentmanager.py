#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for listing all students in a project. Allows also
modifying, removing, printing and other student depending functions.
"""

import os
import re

import wx

import aclib.vcard
import aclib.lrtscheduler
import aclib.ui.msgdialog

from tmorganizer import conf, imglib, printing
from tmorganizer.core import units
from tmorganizer.utils import basic, replagent
from tmorganizer.ui.panels import detailspanel
from tmorganizer.ui import studentlist, searchctrl
from tmorganizer.ui.dialogs import studenteditdlg, studentimportdlg, checkdlg


# Temporary buffer for last column and filer settings
_column_width = []
_filter_cols = []

#=============================================================================#


class StudentManager(wx.Dialog):
    def __init__(self, parent, select_names=None,
                 title=_("Manage students")):
        super().__init__(parent, -1, title, (-1, -1), (800, 500),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.select_names = select_names  # list of names
        self.filter_cols = _filter_cols

        self.focused_student = None
        self.is_modify = False

        # Create lrt scheduler
        self.lrt_scheduler = aclib.lrtscheduler.LrtScheduler()

        # Toolbars
        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        self.tb1.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"student")
        item = self.tb1.AddTool(-1, "", bmp, _("Add a new student"))
        self.Bind(wx.EVT_TOOL, self.InsertNewStudent, item)

        bmp = imglib.bmp(r"vcard")
        item = self.tb1.AddTool(-1, "", bmp,
                                _("Import student data from vCard-files"))
        self.Bind(wx.EVT_TOOL, self.ImportStudentData, item)

        self.tb1.AddSeparator()

        self.searchc1 = searchctrl.SearchCtrl(self, size=(150, -1))
        self.searchc1.Bind(wx.EVT_TEXT, self.OnSearch)

        #
        self.tb2 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER |
                              wx.TB_HORZ_TEXT)
        self.tb2.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"sel-columns")
        item = self.tb2.AddTool(-1, "", bmp, _("Choose filter columns"))
        self.Bind(wx.EVT_TOOL, self.OnSetFilterColumns, item)
        self.choose_filter_cols_item = item

        #
        self.tb3 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        self.tb3.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"show-hidden")
        item = self.tb3.AddTool(-1, "", bmp,
                                _("Show/hide passive and archived students"),
                                kind=wx.ITEM_CHECK)
        self.Bind(wx.EVT_TOOL, self.ShowPassiveStudents, item)
        self.show_all_item = item

        self.tb3.AddSeparator()

        bmp = imglib.bmp(r"details")
        item = self.tb3.AddTool(-1, "", bmp, _("Show/Hide details"),
                                kind=wx.ITEM_CHECK)
        self.Bind(wx.EVT_TOOL, self.ToggleDetails, item)
        self.show_details = item

        #
        self.tb1.Realize()
        self.tb2.Realize()
        self.tb3.Realize()

        # Set splitter window
        self.splitwin = wx.SplitterWindow(
            self, -1, style=wx.SP_LIVE_UPDATE | wx.SP_3D)
        self.splitwin.SetSashGravity(1)
        self.splitwin.SetMinimumPaneSize(150)

        # Student list
        self.studentlist = studentlist.StudentList(self.splitwin)
        self.studentlist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.EditStudents)
        self.studentlist.Bind(wx.EVT_RIGHT_DOWN, self.PopupStudentlist)
        self.studentlist.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK,
                              self.PopupStudentListItem)
        self.studentlist.Bind(wx.EVT_KEY_DOWN, self.OnStudentListKey)
        self.studentlist.Bind(wx.EVT_LIST_CACHE_HINT, self.OnCacheChanged)
        self.studentlist.lrt_scheduler = self.lrt_scheduler  # bind LrtScheduler

        # Student details panel
        self.detailswin = detailspanel.DetailsPanel(self.splitwin)

        # Initialize default splitting values
        self.splitwin.SplitVertically(self.studentlist, self.detailswin,
                                      -300)

        # Bottom row
        self.st1 = wx.StaticText(self, -1, "", style=wx.ST_NO_AUTORESIZE)
        self.but_close = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.but_close.Bind(wx.EVT_BUTTON, self.OnClose)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.tb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        self.Box100.Add(self.searchc1, 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box100.Add(self.tb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        self.Box100.Add(self.tb3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        self.Box200.Add(self.but_close, 0, wx.EXPAND | wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.splitwin, 1, wx.EXPAND | wx.RIGHT | wx.LEFT, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND | wx.ALL, 2)

        self.SetSizer(self.BoxAll)

        # Set events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)
        conf.opt["dimensions"].load_dim(self.splitwin)

        # Set initial tool states
        self.OnSetFilterColumns(None, init=True)
        self.show_all_item.Toggle(conf.opt["slist/showAllStudents"])
        self.show_details.Toggle(self.splitwin.IsSplit())
        self.tb3.Realize()

        # Set last label widths
        for col, width in enumerate(_column_width):
            self.studentlist.SetColumnWidth(col, width)

        # Set start view
        if conf.p.students:
            if select_names:
                self.UpdateStudentList(select_names)
                self.studentlist.SetFocus()
            else:
                self.UpdateStudentList(0)
                self.searchc1.SetFocus()

    #==========#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_F5:
            self.UpdateStudentList()
        elif key == wx.WXK_F7:
            self.searchc1.SetFocus()
            self.searchc1.SetInsertionPointEnd()
        event.Skip()

    def OnStudentListKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.DeleteStudents(None)
        elif key == wx.WXK_F2:
            self.EditStudents(None)
        event.Skip()

    def OnSearch(self, event):
        self.UpdateStudentList()
        event.Skip()

    def OnSetFilterColumns(self, event, init=False):
        choices = [c.label for c in self.studentlist.columns]
        if not init:
            dlg = checkdlg.CheckDialog(self, _("Columns"), choices,
                                       add_multi_item=True)
            dlg.SetSelection(self.filter_cols)
            if dlg.ShowModal() != wx.ID_OK:
                return

            sel = dlg.GetSelection()
            dlg.Destroy()
            if sel == self.filter_cols:
                return
            self.filter_cols.clear()
            if len(sel) < len(choices):
                self.filter_cols.extend(sel)

        # Reset button label
        label = ""
        if self.filter_cols:
            label = "'{}'".format(choices[self.filter_cols[0]])
            if len(self.filter_cols) > 1:
                label += " + {} ...".format(len(self.filter_cols)-1)
        self.choose_filter_cols_item.SetLabel(label)
        self.tb2.Realize()
        self.Layout()

        # Update list
        if not init:
            self.UpdateStudentList()

    #==========#

    def PopupStudentlist(self, event):
        pos = event.GetPosition()
        sel = self.studentlist.SelectItemFromPoint(pos, on_item_label=True)
        if sel:
            event.Skip()
        else:
            popupmenu = wx.Menu()
            self.studentlist.SelectAll(False)

            item = wx.MenuItem(popupmenu, -1, _("Add new") + "\tCtrl+I")
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.InsertNewStudent, item)

            item = wx.MenuItem(popupmenu, -1, _("Import students"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.ImportStudentData, item)

            item = wx.MenuItem(popupmenu, -1, _("Generate abbreviation"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.GenFirstnameAbbreviations, item)

            popupmenu.AppendSeparator()
            item = wx.MenuItem(popupmenu, -1,
                               _("Passive and archived students"),
                               kind=wx.ITEM_CHECK)
            popupmenu.Append(item)
            item.Check(conf.opt["slist/showAllStudents"])
            self.Bind(wx.EVT_MENU, self.ShowPassiveStudents, item)

            popupmenu.AppendSeparator()
            submenu = wx.Menu()
            self.PrintSubmenu(submenu)
            item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
            popupmenu.Append(item)

            self.studentlist.PopupMenu(popupmenu, pos)
            popupmenu.Destroy()
            self.Update()

    def PopupStudentListItem(self, event):
        sel = self.studentlist.GetSelections()

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Add new") + "\tCtrl+I")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.InsertNewStudent, item)

        item = wx.MenuItem(popupmenu, -1, _("Import students"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ImportStudentData, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Edit") + "\tF2")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.EditStudents, item)

        item = wx.MenuItem(popupmenu, -1, _("Duplicate") + "\tCtrl+D")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.DuplicateStudent, item)
        item.Enable(len(sel) == 1)

        item = wx.MenuItem(popupmenu, -1, _("Delete") + "\tDel")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.DeleteStudents, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Generate abbreviation"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.GenFirstnameAbbreviations, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Passive and archived students"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        item.Check(conf.opt["slist/showAllStudents"])
        self.Bind(wx.EVT_MENU, self.ShowPassiveStudents, item)

        popupmenu.AppendSeparator()
        submenu = wx.Menu()
        self.PrintSubmenu(submenu)
        item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
        popupmenu.Append(item)

        self.studentlist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        event.Skip()

    def PrintSubmenu(self, popupmenu):
        item = wx.MenuItem(popupmenu, -1, _("Students A4"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.PrintStudents, item)

    #==========#

    def OnCacheChanged(self, event):
        sel = self.studentlist.GetSelections()
        selnum = len(sel)
        if self.splitwin.IsSplit():
            if selnum == 1:
                student = self.studentlist.GetDataFromIndex(sel[0])
                if student != self.focused_student:
                    self.focused_student = student
                    self.UpdateDetails()
            elif self.detailswin.IsEnabled():
                self.focused_student = None
                self.UpdateDetails()

        c = self.studentlist.GetItemCount()
        info = ngettext(
            "{selnum} of {maxnum} object selected",
            "{selnum} of {maxnum} objects selected",
            c).format(selnum=selnum, maxnum=c)
        if selnum == 1:
            name = self.studentlist.GetSelectionName()
            info += " »» {}".format(name)
        self.st1.SetLabel(info)
        event and event.Skip()

    #==========#

    def UpdateStudentList(self, *args):
        self.lrt_scheduler.add_wx(self.Search2Filter, *args)

    #==========#

    def Search2Filter(self, selection=None):
        # Build search filter function; filters can separated with "|"
        findstr = self.searchc1.GetValue()
        if not findstr:
            search_filter = None
        else:
            regex = re.compile(
                basic.get_enhanced_findstr(findstr), re.I)
            search_filter = (lambda x: regex.match(x))
        # Set search columns
        columns = self.filter_cols
        if not columns:
            columns = range(self.studentlist.GetColumnCount())

        # Searcher
        def _searcher(student):
            # First check global showing state
            if not (conf.opt["slist/showAllStudents"] or
                    student.is_active()):
                return

            # Second check input filter
            if not search_filter:
                return True

            for col in columns:
                self.lrt_scheduler.interrupt(wx_yield=True)
                value = self.studentlist.GetItemTextFromData(student, col)
                if search_filter(value):
                    return True

        # Find last selection, before update the list
        self.studentlist.Freeze()
        if selection is None:
            selection = self.studentlist.GetSelectionsNames()
        self.studentlist.UpdateList(conf.p.students, _searcher)

        # Set selection, if there is one
        if isinstance(selection, list):
            self.studentlist.SelectNames(*selection)
        elif isinstance(selection, int):
            self.studentlist.Select(selection)
        self.studentlist.EnsureSelectionVisible()
        if not self.studentlist.GetSelectedItemCount():
            self.OnCacheChanged(None)
        self.studentlist.Thaw()
        self.studentlist.Refresh()

    def UpdateDetails(self):
        if self.focused_student:
            self.detailswin.Enable(True)
            mapping = self.focused_student.get_unique_attr(True)
            template = conf.DETAILS_S_TEMPLATE_2
        else:
            self.detailswin.Enable(False)
            mapping = {"msg": conf.JOKER}
            template = (
                '<!DOCTYPE html>'
                '<body>'
                '<span style="font-weight:bold">'
                '<font size=+2>$msg</font>'
                '</span>'
                '</body>'
                )
        replacer = replagent.Replacer(0, escape_var_chars=True)
        replacer.set_mapping(mapping)
        msg, used_vars = replacer.replace(template)
        self.detailswin.SetPage(msg)

    def ToggleDetails(self, event):
        sashpos = self.splitwin.GetSashPosition()
        if self.splitwin.IsSplit():
            self.splitwin.Unsplit(self.detailswin)
            self.splitwin.SetSashPosition(sashpos, False)  # stores it!
        else:
            self.splitwin.SplitVertically(self.studentlist,
                                          self.detailswin, sashpos)
            self.OnCacheChanged(None)

    def ShowPassiveStudents(self, event):
        state = conf.opt["slist/showAllStudents"] ^ 1
        conf.opt["slist/showAllStudents"] = state
        self.show_all_item.Toggle(state)
        self.tb3.Realize()
        self.UpdateStudentList()

    #==========#

    def ImportStudentData(self, event):
        # Choose vcard-files
        opendir = os.path.expanduser("~")
        fdlg = wx.FileDialog(
            self, _("Import student data from vCard-files"),
            opendir, wildcard=basic.get_fd_wildcards(3,),
            style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() != wx.ID_OK:
            return
        paths = fdlg.GetPaths()

        # Updating states
        COLOR_ALLOCATE = studentimportdlg.COLOR_ALLOCATE
        COLOR_REPLACE = studentimportdlg.COLOR_REPLACE
        COLOR_COMBINE = studentimportdlg.COLOR_COMBINE
        COLOR_IGNORE = studentimportdlg.COLOR_IGNORE

        # Read vcard files and build studentdata
        try:
            vcardreader = aclib.vcard.LimitedVcardReader()
            vcardreader.read_vcard_files(paths)

            studentdata = []
            for vcard in vcardreader.get_sorted_vcards():
                studn = [
                    (vcard.get_names()[0], COLOR_IGNORE),
                    (vcard.get_names()[1], COLOR_IGNORE),
                    (vcard.get_phones_str(sep=", "), COLOR_IGNORE),
                    (vcard.get_emails_str(sep=", "), COLOR_IGNORE),
                ]
                if studn[0][0] or studn[1][0]:  # ignore empty students
                    studentdata.append(studn)
        except Exception as err:
            msgdlg = wx.MessageDialog(
                self,
                _("Couldn't import vCard files. Follow error occurs:") +
                "\n{}".format(err), _("Import error"), wx.OK | wx.ICON_ERROR)
            msgdlg.ShowModal()
            return

        # Open import dialog
        dlg = studentimportdlg.ImportDialog(
            self, _("Import/update student data"), studentdata)
        if dlg.ShowModal() == wx.ID_OK:
            studentdata = dlg.GetStudentData()

            new_students = set()
            upd_students = set()
            for studn in studentdata:
                name, name_state = studn[0]
                firstname, firstname_state = studn[1]
                phone, phone_state = studn[2]
                email, email_state = studn[3]

                phones = basic.splitname(phone, ",")
                emails = basic.splitname(email, ",")

                # Build searching name pattern
                if name_state == COLOR_IGNORE and firstname_state == COLOR_IGNORE:
                    continue
                elif name_state == COLOR_IGNORE:
                    pattern = "*"+firstname
                elif firstname_state == COLOR_IGNORE:
                    pattern = name+"*"
                else:
                    pattern = basic.joinname((name, firstname))

                # Search existing students
                students = conf.p.students.filter(
                    lambda s: s.match_name(pattern))

                # Collect new student
                if not students:
                    if name and name_state != COLOR_IGNORE:
                        if firstname_state == COLOR_IGNORE:
                            newstudent = units.Student((name, ""))
                        else:
                            newstudent = units.Student((name, firstname))
                        if phone_state != COLOR_IGNORE:
                            newstudent.phone_no = basic.joinname(phones, ", ")
                        if email_state != COLOR_IGNORE:
                            newstudent.mailto = basic.joinname(emails, ", ")
                        new_students.add(newstudent)
                    continue

                # Update existing students
                for student in students:
                    updstudent = student.get_deepcopy()

                    # Update phone
                    if phone_state == COLOR_ALLOCATE and not student.phone_no:
                        updstudent.phone_no = basic.joinname(phones, ", ")
                    elif phone_state == COLOR_REPLACE:
                        updstudent.phone_no = basic.joinname(phones, ", ")
                    elif phone_state == COLOR_COMBINE:
                        updphones = basic.splitname(updstudent.phone_no, ",")
                        for p in phones:
                            if p not in updphones:
                                updphones.append(p)
                        updstudent.phone_no = basic.joinname(updphones, ", ")

                    # Update email
                    if email_state == COLOR_ALLOCATE and not student.mailto:
                        updstudent.mailto = basic.joinname(emails, ", ")
                    elif email_state == COLOR_REPLACE:
                        updstudent.mailto = basic.joinname(emails, ", ")
                    elif email_state == COLOR_COMBINE:
                        updmails = basic.splitname(updstudent.mailto, ",")
                        for e in emails:
                            if e not in updmails:
                                updmails.append(e)
                        updstudent.mailto = basic.joinname(updmails, ", ")

                    # Put to update queue if something changed
                    if updstudent.phone_no != student.phone_no or \
                            updstudent.mailto != student.mailto:
                        upd_students.add(updstudent)

            # Show import choice
            msg_n = ngettext("add one new", "add {num} new",
                             len(new_students)).format(num=len(new_students))
            msg_u = ngettext("update one existing", "update {num} existing",
                             len(upd_students)).format(num=len(upd_students))

            msgdlg = aclib.ui.msgdialog.MsgDlg(
                self,
                _("Select, which students you want to import ..."),
                _("Import choice"),
                checks=[(msg_n, bool(new_students)), (msg_u, 0)],
                style=wx.OK | wx.CANCEL | wx.ICON_QUESTION)
            msgdlg.CenterOnParent()
            if msgdlg.ShowModal() == wx.ID_CANCEL:
                return

            # Do import and update
            if msgdlg.GetCheckBoxState(0):
                for newstudent in sorted(new_students):
                    conf.p.students.set(newstudent)
                    self.studentlist.AppendVirtualItem(newstudent)
            else:
                new_students.clear()
            if msgdlg.GetCheckBoxState(1):
                for updstudent in upd_students:
                    oldstudent = conf.p.students.get(updstudent.get_id())
                    oldstudent.__dict__.update(updstudent.__dict__)
            else:
                upd_students.clear()

            # Reset list and refresh
            if new_students or upd_students:
                conf.p.students.update_core_buffers()
                self.UpdateDetails()
                self.studentlist.Refresh()
                self.is_modify = True
                self.studentlist.SelectData(*upd_students.union(new_students))
                self.studentlist.EnsureSelectionVisible()
            else:
                self.studentlist.SelectAll(False)
            self.studentlist.SetFocus()

            # Info message
            msg = _("Imported students: {add} added and {mod} updated!")
            msg = msg.format(mod=len(upd_students), add=len(new_students))
            msgdlg = wx.MessageDialog(self, msg,
                                      _("Summary"),
                                      wx.OK | wx.ICON_INFORMATION)
            msgdlg.ShowModal()

        dlg.Destroy()

    def InsertNewStudent(self, event):
        student = units.Student()
        dlg = studenteditdlg.StudentEditDialog(self, [student],
                                               _("Add new student"))
        if dlg.ShowModal() == wx.ID_OK:
            conf.p.students.set(student)
            self.studentlist.AppendVirtualItem(student)
            self.is_modify = True
            self.studentlist.SetFocus()

        dlg.Destroy()

    def EditStudents(self, event):
        sel = self.studentlist.GetSelectionsData()
        if sel:
            students = sel
            dlg = studenteditdlg.StudentEditDialog(self, students)
            if dlg.ShowModal() == wx.ID_OK:
                conf.p.students.update_core_buffers()

                self.UpdateDetails()
                self.is_modify = True
                self.studentlist.SetFocus()
            dlg.Destroy()
        event and event.Skip()

    def DuplicateStudent(self, event):
        sel = self.studentlist.GetSelectionsData()
        if sel:
            student = sel[0].get_deepcopy()

            # Increase the name with a counter
            c, name = 1, student.name
            while conf.p.students.has(name):
                name = (name[0], "{} ({})".format(student.name[1], c))
                c += 1
            student.name = name

            # Open the dialog
            dlg = studenteditdlg.StudentEditDialog(self, [student],
                                                   _("Duplicate student"),
                                                   duplicate=True)
            if dlg.ShowModal() == wx.ID_OK:
                conf.p.students.set(student)
                self.studentlist.AppendVirtualItem(student)
                self.is_modify = True
                self.studentlist.SetFocus()

            dlg.Destroy()

    def DeleteStudents(self, event):
        sel = self.studentlist.GetSelectionsDataTuple()
        if sel:
            msg = ngettext(
                "Delete the student?",
                "Delete {num} students?",
                len(sel)).format(num=len(sel))
            msgdlg = wx.MessageDialog(
                self, msg, _("Delete students?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
            if msgdlg.ShowModal() == wx.ID_YES:
                self.studentlist.Freeze()
                while sel:
                    item_id, student = sel.pop(-1)
                    self.studentlist.DeleteVirtualItem(item_id)
                    conf.p.students.delete(student)
                self.studentlist.Thaw()
                self.studentlist.Refresh()
                self.is_modify = True
                self.studentlist.SetFocus()

    def GenFirstnameAbbreviations(self, event):
        if not self.studentlist.GetItemCount():
            return

        # Collect students
        if not self.studentlist.GetSelectedItemCount():
            students = self.studentlist.GetAllData()
        else:
            students = self.studentlist.GetSelectionsData()

        # Show info message
        msg = ngettext(
            "Set abbreviation for this student?",
            "Set abbreviations for {num} students?",
            len(students)).format(num=len(students))
        msg += "\n" + _("(Generated from the firstname)")
        cbox = _("Reset also existing abbreviations")
        msgdlg = aclib.ui.msgdialog.MsgDlg(
            self, msg,
            _("Generate abbreviations?"), checks=[(cbox, 0)],
            style=wx.YES_NO | wx.ICON_INFORMATION)
        msgdlg.SetMinSize((350, -1))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        reset_existed = msgdlg.GetCheckBoxState(0)

        # Start updating/generating
        self.studentlist.Freeze()

        # First clear existing ones, if reset is active
        if reset_existed:
            for student in students:
                if student.afname:
                    student.afname = ""
                    self.is_modify = True

        # Generate abbreviations for firstnames
        for student in students:
            if student.afname:
                continue  # jump, if abbreviation already exist

            firstname = student.name[1]
            exclude = conf.p.students.get_abbreviations(student)
            student.afname = basic.abbrevname(firstname, exclude)
            self.is_modify = True

        self.studentlist.Thaw()
        self.studentlist.Refresh()
        self.studentlist.SetFocus()

    #==========#

    def PrintStudents(self, event):
        if not self.studentlist.GetItemCount():
            return

        # Collect students
        if not self.studentlist.GetSelectedItemCount():
            students = self.studentlist.GetAllData()
        else:
            students = self.studentlist.GetSelectionsData()

        # Print it as pdf
        title = _("Print Students")
        prtmp = printing.PrintStudents(self, title, students)
        prtmp.print_it()

    #==========#

    def OnClose(self, event):
        # Terminate lrt scheduler
        self.lrt_scheduler.terminate()

        # Save last label widths
        _column_width.clear()
        for col in range(self.studentlist.GetColumnCount()):
            _column_width.append(self.studentlist.GetColumnWidth(col))

        # Save dimension
        conf.opt["dimensions"].save_dim(self)
        conf.opt["dimensions"].save_dim(self.splitwin)

        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
