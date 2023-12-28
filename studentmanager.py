# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        studentmanager.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    22.07.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for listing all students in a tmodata project. Allows also
modifying, removing, printing and other student depending functions.

"""

import wx
import re
import sys
import os

import hhVcard
import hhLrtScheduler
import hhScrollMsgDlg
import hhMsgDlg

import tmoimg
import tmodata
import tmoglob
import printing
import searchctrl
import studentlist
import studytree
import studenteditdlg
import studentimportdlg
import studyeditdlg
import checkdlg

_column_width = []
_filter_cols = []

#=============================================================================#

class ManageStudentDialog(wx.Dialog):
    def __init__(self, parent, select_names=None,
         title=_("Manage students")):
        super().__init__(parent, -1, title, (-1, -1), (800, 500),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.select_names = select_names  # list of names
        self.filter_cols = _filter_cols

        self.focused_student = None
        self.is_modify = False

        # create LRT scheduler
        self.lrt_scheduler = hhLrtScheduler.LrtScheduler()

        # toolbar
        bmp = tmoimg.bmp(r"vcard")
        self.b1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1.SetToolTip(_("Import student data from vCard-files"))
        self.b1.SetBitmap(bmp)
        self.b1.Bind(wx.EVT_BUTTON, self.ImportStudentData)

        bmp = tmoimg.bmp(r"student")
        self.b2 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b2.SetToolTip(_("Add a new student") + " (Ctrl+I)")
        self.b2.SetBitmap(bmp)
        self.b2.Bind(wx.EVT_BUTTON, self.InsertNewStudent)

        self.searchc1 = searchctrl.SearchCtrl(self, size=(150, -1))
        self.searchc1.Bind(wx.EVT_TEXT, self.OnSearch)

        bmp = tmoimg.bmp(r"sel-columns")
        self.b3 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b3.SetToolTip(_("Choose filter columns"))
        self.b3.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnSetColumns, self.b3)

        bmp = tmoimg.bmp(r"show-hidden")
        self.b4 = wx.BitmapToggleButton(self, -1, style=wx.BU_EXACTFIT)
        self.b4.SetToolTip(_("Show/hide passive and archived students"))
        self.b4.SetBitmap(bmp)
        self.b4.SetValue(tmoglob.opt["slist/showAllStudents"])
        self.b4.Bind(wx.EVT_TOGGLEBUTTON, self.ShowPassiveStudents)

        bmp = tmoimg.bmp(r"study")
        self.b5 = wx.BitmapToggleButton(self, -1, style=wx.BU_EXACTFIT)
        self.b5.SetToolTip(_("Show/Hide studies"))
        self.b5.SetBitmap(bmp)
        self.b5.Bind(wx.EVT_TOGGLEBUTTON, self.ToggleStudies)

        # set splitter window
        self.splitwin = wx.SplitterWindow(self, -1, style=wx.SP_LIVE_UPDATE|wx.SP_3D)
        self.splitwin.SetSashGravity(1)
        self.splitwin.SetMinimumPaneSize(150)

        # set imagelist
        self.il = tmoimg.imagelist()

        # student list
        self.studentlist = studentlist.StudentList(self.splitwin)
        self.studentlist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.EditStudents)
        self.studentlist.Bind(wx.EVT_RIGHT_DOWN, self.PopupStudentlist)
        self.studentlist.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK,
            self.PopupStudentListItem)
        self.studentlist.Bind(wx.EVT_KEY_DOWN, self.OnStudentListKey)
        self.studentlist.Bind(wx.EVT_LIST_CACHE_HINT, self.OnCacheChanged)
        self.studentlist.lrt_scheduler = self.lrt_scheduler  # bind LrtScheduler

        # studies tree
        self.studytree = studytree.StudyTree(self.splitwin)
        self.studytree.Bind(wx.dataview.EVT_DATAVIEW_ITEM_ACTIVATED,
            self.AddEStudyDate)
        self.studytree.Bind(wx.dataview.EVT_DATAVIEW_ITEM_CONTEXT_MENU,
            self.PopupTree)

        # initialize default splitting values
        self.splitwin.SplitVertically(self.studentlist, self.studytree, -300)

        # bottom row
        self.st1 = wx.StaticText(self, -1, "", style=wx.ST_NO_AUTORESIZE)
        self.but_close = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.but_close.Bind(wx.EVT_BUTTON, self.OnClose)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.b1, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 0)
        self.Box100.Add(self.b2, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 2)
        self.Box100.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
            wx.EXPAND|wx.RIGHT|wx.LEFT, 5)
        self.Box100.Add(self.searchc1, 1, wx.EXPAND|wx.LEFT, 0)
        self.Box100.Add(self.b3, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 2)
        self.Box100.Add(self.b4, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 2)
        self.Box100.Add(self.b5, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)
        self.Box200.Add(self.but_close, 0, wx.EXPAND|wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.splitwin, 1, wx.EXPAND|wx.ALL, 0)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)

        self.SetSizer(self.BoxAll)

        # set events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)
        tmoglob.opt["dimensions"].load_dim(self.splitwin)

        # set splitwin toggle state
        self.b5.SetValue(self.splitwin.IsSplit())

        # initialize search column state
        self.OnSetColumns(None, self.b3)

        # set last label widths
        for col, width in enumerate(_column_width):
            self.studentlist.SetColumnWidth(col, width)

        # set start view
        if tmoglob.p.students:
            if select_names:
                self.UpdateStudentList(select_names)
                self.studentlist.SetFocus()
            else:
                self.UpdateStudentList(0)
                self.searchc1.SetFocus()

    #=========================================================================#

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
        if event.ControlDown():
            if key == ord("D"):
                self.DuplicateStudent(None)
            elif key == ord("I"):
                self.InsertNewStudent(None)
        elif key == wx.WXK_DELETE:
            self.DeleteStudents(None)
        elif key == wx.WXK_F2:
            self.EditStudents(None)
        event.Skip()

    def OnSearch(self, event):
        self.UpdateStudentList()
        event.Skip()

    def OnSetColumns(self, event, init_button=None):
        button = init_button or event.GetEventObject()

        column_str = [_("All")]+ [c.label for c in self.studentlist.columns]
        cursel = [i+1 for i in self.filter_cols]
        if not cursel:
            cursel = [0]

        # function after closing the popup window or for initialization
        def _endfunc(sel):
            if cursel == sel and not init_button:
                return
            elif not sel or 0 in sel:
                if 0 in cursel:
                    return
                self.filter_cols.clear()
                button.SetLabel("")
            else:
                self.filter_cols.clear()
                self.filter_cols.extend(i-1 for i in sel)
                column = column_str[sel[0]]
                if len(sel) > 1:
                    column += " ..."
                button.SetLabel(_("in {col}").format(col=column))
            self.Layout()
            if not init_button:
                self.UpdateStudentList()

        # initialize the button state
        if init_button:
            _endfunc(cursel)
            return

        # show the popup right below or above the button
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()
        win = checkdlg.CheckPopup(self, column_str, cursel,  endfunc=_endfunc,
            first_item_represents_all=True)
        win.Position(pos, (0, size.height))
        win.Popup()

    #=========================================================================#

    def PopupStudentlist(self, event):
        pos = event.GetPosition()
        on_item = self.studentlist.IsSelectionOnItem(pos)

        if on_item:
            event.Skip()
        else:
            popupmenu = wx.Menu()
            self.studentlist.SetSelectAll(False)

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
                _("Passive and archived students"), kind=wx.ITEM_CHECK)
            popupmenu.Append(item)
            item.Check(tmoglob.opt["slist/showAllStudents"])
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
        item.Check(tmoglob.opt["slist/showAllStudents"])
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
        item = wx.MenuItem(popupmenu, -1, _("Counsel Form A4"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.PrintCounselForm, item)

        item = wx.MenuItem(popupmenu, -1, _("Students A4"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.PrintStudents, item)

    def PopupTree(self, event):
        if not self.focused_student:
            event.Skip()
            return

        self.studytree.SetFocus()
        treeitem = event.GetItem()
        if not treeitem:
            return

        level = self.studytree.ItemToLevel(treeitem)
        levels = self.studytree.GetSelectedLevels()
        has_unlinked_data = [l for l in levels if l.data.is_unlinked()]
        lstudies = self.focused_student.lstudies
        allowed_studies = set(tmoglob.studies)
        sel_studies = set(l.data.study for i, l in
            self.studytree.IterSelection() if l.pos == 1)
        locked = lstudies.intersection(sel_studies)

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Locked"), kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.LockStudy, item)
        item.Enable(bool(sel_studies))
        item.Check(item.IsEnabled() and locked == sel_studies)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Reserve for next allocation"),
            kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.PrioritizeStudy, item)
        item.Enable(level.pos == 1 and len(sel_studies) == 1 and not bool(locked))
        item.Check(item.IsEnabled() and self.focused_student.nstudy in sel_studies)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Add unlinked date"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.AddEStudyDate, item)
        item.Enable(level.pos == 1 and len(levels) == 1)

        item = wx.MenuItem(popupmenu, -1, _("Edit unlinked date"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.EditEStudyDate, item)
        item.Enable(bool(level.pos == 2 and
            len(levels) == 1 and level.data.is_unlinked()))

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Delete unlinked dates"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.DeleteEStudyDates, item)
        item.Enable(bool(has_unlinked_data))

        self.PopupMenu(popupmenu)
        popupmenu.Destroy()
        event.Skip()

    #=========================================================================#

    def OnCacheChanged(self, event):
        sel = self.studentlist.GetSelections()
        selnum = len(sel)
        if self.splitwin.IsSplit():
            if selnum == 1:
                student = self.studentlist.GetDataFromIndex(sel[0])
                if student != self.focused_student:
                    self.focused_student = student
                    self.UpdateStudies()
            elif self.studytree.IsEnabled():
                self.focused_student = None
                self.UpdateStudies()

        c = self.studentlist.GetItemCount()
        info = ngettext(
            "{selnum} of {maxnum} object selected",
            "{selnum} of {maxnum} objects selected",
            c).format(selnum=selnum, maxnum=c)
        if selnum == 1:
            name = self.studentlist.GetSelectionText()
            info += " »» {}".format(name)
        self.st1.SetLabel(info)
        event and event.Skip()

    #=========================================================================#

    def UpdateStudentList(self, *args):
        self.lrt_scheduler.add_wx(self.Search2Filter, *args)

    #=========================================================================#

    def Search2Filter(self, selection=None):
        # build search filter function; filters can separated with "|"
        findstr = self.searchc1.GetValue().strip()
        if not findstr:
            search_filter = None
        else:
            regex = re.compile(tmoglob.get_enhanced_findstr(findstr), re.I|re.A)
            search_filter = (lambda x:regex.match(x))

        # set search columns
        columns = self.filter_cols
        if not columns:
            columns = range(self.studentlist.GetColumnCount())

        # searcher
        def _searcher(student):
            # first check global showing state
            if not (tmoglob.opt["slist/showAllStudents"] or \
                 student.is_active()):
                return

            # second check input filter
            if not search_filter:
                return True

            for col in columns:
                self.lrt_scheduler.interrupt(wx_yield=True)
                value = self.studentlist.GetItemText2Data(student, col)
                if search_filter(value):
                    return True

        self.studentlist.UpdateList(tmoglob.p.students, _searcher)

        # set selection, if there is one
        if isinstance(selection, list):
            self.studentlist.Select2Text(*selection)
        elif isinstance(selection, int):
            self.studentlist.Select(selection)

    def UpdateStudies(self):
        if self.focused_student:
            self.studytree.SetLockedStudies(self.focused_student.lstudies)
            self.studytree.UpdateTree(self.focused_student)  # update
        else:
            self.studytree.SetLockedStudies([])
            self.studytree.UpdateTree(None) # reset to zero input

    def ToggleStudies(self, event):
        sashpos = self.splitwin.GetSashPosition()
        if self.splitwin.IsSplit():
            self.splitwin.Unsplit(self.studytree)
            self.splitwin.SetSashPosition(sashpos, False)  # stores it!
        else:
            self.splitwin.SplitVertically(self.studentlist,
                self.studytree, sashpos)

    def ShowPassiveStudents(self, event):
        state = tmoglob.opt["slist/showAllStudents"]^1
        tmoglob.opt["slist/showAllStudents"] = state
        self.b4.SetValue(state)
        self.UpdateStudentList()

    #=========================================================================#

    def ImportStudentData(self, event):
        # choose vCard-files
        opendir = os.path.expanduser("~")
        fdlg = wx.FileDialog(self, _("Import student data from vCard-files"),
            opendir, wildcard=tmoglob.get_fd_wildcards(3,),
            style=wx.FD_OPEN|wx.FD_MULTIPLE|wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() != wx.ID_OK:
            return
        paths = fdlg.GetPaths()

        # updating states
        ALLOCATE = studentimportdlg.ALLOCATE
        REPLACE = studentimportdlg.REPLACE
        COMBINE = studentimportdlg.COMBINE
        IGNORE = studentimportdlg.IGNORE

        # read vCard files and build studentdata
        try:
            vcardreader = hhVcard.LimitedVcardReader()
            vcardreader.read_vcard_files(paths)

            studentdata = []
            for vcard in vcardreader.get_sorted_vcards():
                studn = [
                    (vcard.get_names()[0], IGNORE),
                    (vcard.get_names()[1], IGNORE),
                    (vcard.get_phones_str(sep=", "), IGNORE),
                    (vcard.get_emails_str(sep=", "), IGNORE),
                    ]
                if studn[0][0] or studn[1][0]:  # ignore empty students
                    studentdata.append(studn)
        except Exception as err:
            msgdlg = wx.MessageDialog(self,
                _("Couldn't import vCard files. Follow error occurs:") +
                "\n%s" % err, _("Import error"), wx.OK|wx.ICON_ERROR)
            msgdlg.ShowModal()
            return

        # open import dialog
        dlg = studentimportdlg.ImportDialog(self,
            _("Import/update student data"), studentdata)
        if dlg.ShowModal() == wx.ID_OK:
            studentdata = dlg.GetStudentData()

            new_students = set()
            upd_students = set()
            for studn in studentdata:
                name, name_state = studn[0]
                firstname, firstname_state = studn[1]
                phone, phone_state = studn[2]
                email, email_state = studn[3]

                phones = tmoglob.splitname(phone, ",")
                emails = tmoglob.splitname(email, ",")

                # build searching name pattern
                if name_state == IGNORE and firstname_state == IGNORE:
                    continue
                elif name_state == IGNORE:
                    pattern = "*"+firstname
                elif firstname_state == IGNORE:
                    pattern = name+"*"
                else:
                    pattern = tmoglob.joinname((name, firstname))

                # search existing students
                students = tmoglob.p.students.filter(
                    lambda s:s.match_name(pattern))

                # collect new student
                if not students:
                    if name and name_state != IGNORE:
                        if firstname_state == IGNORE:
                            newstudent = tmodata.Student((name, ""))
                        else:
                            newstudent = tmodata.Student((name, firstname))
                        if phone_state != IGNORE:
                            newstudent.phone_no = tmoglob.joinname(phones, ", ")
                        if email_state != IGNORE:
                            newstudent.mailto = tmoglob.joinname(emails, ", ")
                        new_students.add(newstudent)
                    continue

                # update existing students
                for student in students:
                    updstudent = student.get_deepcopy()

                    # update phone
                    if phone_state == ALLOCATE and not student.phone_no:
                        updstudent.phone_no = tmoglob.joinname(phones, ", ")
                    elif phone_state == REPLACE:
                        updstudent.phone_no = tmoglob.joinname(phones, ", ")
                    elif phone_state == COMBINE:
                        updphones = tmoglob.splitname(updstudent.phone_no, ",")
                        for p in phones:
                            if p not in updphones:
                                updphones.append(p)
                        updstudent.phone_no = tmoglob.joinname(updphones, ", ")

                    # update email
                    if email_state == ALLOCATE and not student.mailto:
                        updstudent.mailto = tmoglob.joinname(emails, ", ")
                    elif email_state == REPLACE:
                        updstudent.mailto = tmoglob.joinname(emails, ", ")
                    elif email_state == COMBINE:
                        updmails = tmoglob.splitname(updstudent.mailto, ",")
                        for p in emails:
                            if p not in updmails:
                                updmails.append(p)
                        updstudent.mailto = tmoglob.joinname(updmails, ", ")

                    # put to update queue if something changed
                    if updstudent.phone_no != student.phone_no or \
                         updstudent.mailto != student.mailto:
                        upd_students.add(updstudent)

            # show import choice
            msg_n = ngettext("add one new", "add {num} new",
                    len(new_students)).format(num=len(new_students))
            msg_u = ngettext("update one existing", "update {num} existing",
                    len(upd_students)).format(num=len(upd_students))

            msgdlg = hhMsgDlg.MsgDlg(self,
                _("Select, which students you want to import ..."),
                _("Import choice"),
                checks=[(msg_n, bool(new_students)), (msg_u, 0)],
                style=wx.OK|wx.CANCEL|wx.ICON_QUESTION)
            msgdlg.CenterOnParent()
            if msgdlg.ShowModal() == wx.ID_CANCEL:
                return

            # do import and update
            if msgdlg.GetCheckBoxState(0):
                for newstudent in sorted(new_students):
                    tmoglob.p.students.set(newstudent)
                    self.studentlist.AppendVirtualItem(newstudent)
            else:
                new_students.clear()
            if msgdlg.GetCheckBoxState(1):
                for updstudent in upd_students:
                    oldstudent = tmoglob.p.students.get(updstudent.get_id())
                    oldstudent.__dict__.update(updstudent.__dict__)
            else:
                upd_students.clear()

            # reset list and refresh
            if new_students or upd_students:
                tmoglob.p.students.reset_all()
                self.UpdateStudies()
                self.studentlist.Refresh()
                self.is_modify = True
                self.studentlist.Select2Data(*upd_students.union(new_students))
            else:
                self.studentlist.SetSelectAll(False)
            self.studentlist.SetFocus()

            # info message
            msg = _("Imported students: {add} added and {mod} updated!")
            msg = msg.format(mod=len(upd_students), add=len(new_students))
            msgdlg = wx.MessageDialog(self, msg,
                _("Summary"), wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()

        dlg.Destroy()

    def InsertNewStudent(self, event):
        student = tmodata.Student()
        dlg = studenteditdlg.StudentEditDialog(self, [student],
            _("Add new student"))
        if dlg.ShowModal() == wx.ID_OK:
            tmoglob.p.students.set(student)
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
                tmoglob.p.students.reset_all()

                self.UpdateStudies()
                self.is_modify = True
                self.studentlist.SetFocus()
            dlg.Destroy()
        event and event.Skip()

    def DuplicateStudent(self, event):
        sel = self.studentlist.GetSelectionsData()
        if sel:
            student = sel[0].get_deepcopy()

            # increase the name with a counter
            c, name = 1, student.name
            while tmoglob.p.students.has(name):
                name = (name[0], "{} ({})".format(student.name[1], c))
                c += 1
            student.name = name

            # open the dialog
            dlg = studenteditdlg.StudentEditDialog(self, [student],
                _("Duplicate student"), duplicate=True)
            if dlg.ShowModal() == wx.ID_OK:
                tmoglob.p.students.set(student)
                self.studentlist.AppendVirtualItem(student)
                self.is_modify = True
                self.studentlist.SetFocus()

            dlg.Destroy()

    def DeleteStudents(self, event):
        sel = self.studentlist.GetSelectionsTuple()
        if sel:
            msg = ngettext(
                "Delete the student?",
                "Delete {num} students?",
                len(sel)).format(num=len(sel))
            msgdlg = wx.MessageDialog(self, msg, _("Delete students?"),
                wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
            if msgdlg.ShowModal() == wx.ID_YES:
                self.studentlist.Freeze()
                while sel:
                    item_id, student = sel.pop(-1)
                    self.studentlist.DeleteVirtualItem(item_id)
                    tmoglob.p.students.delete(student)
                self.studentlist.Thaw()
                self.is_modify = True
                self.studentlist.SetFocus()

    def GenFirstnameAbbreviations(self, event):
        if not self.studentlist.GetItemCount():
            return

        # collect students
        if not self.studentlist.GetSelectedItemCount():
            students = self.studentlist.GetAllData()
        else:
            students = self.studentlist.GetSelectionsData()

        # show info message
        msg = ngettext(
            "Set abbreviation for this student?",
            "Set abbreviations for {num} students?",
            len(students)).format(num=len(students))
        msg += "\n" + _("(Generated from the firstname)")
        cbox = _("Reset also existing abbreviations")
        msgdlg = hhMsgDlg.MsgDlg(self, msg,
            _("Generate abbreviations?"), checks=[(cbox, 0)],
            style=wx.YES_NO|wx.ICON_INFORMATION)
        msgdlg.SetMinSize((350, -1))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        reset_existed = msgdlg.GetCheckBoxState(0)

        # start updating/generating
        self.studentlist.Freeze()

        # first clear existing ones, if reset is active
        if reset_existed:
            for student in students:
                if student.afname:
                    student.afname = ""
                    self.is_modify = True

        # generate abbreviations for firstnames
        for student in students:
            if student.afname:
                continue  # jump, if abbreviation already exist

            firstname = student.name[1]
            exclude = tmoglob.p.students.get_abbreviations(student)
            student.afname = tmoglob.abbrevname(firstname, exclude)
            self.is_modify = True

        self.studentlist.Thaw()
        self.studentlist.SetFocus()

    #=========================================================================#

    def LockStudy(self, event):
        state = event.IsChecked()
        if self.focused_student:
            levels = self.studytree.GetSelectedLevels()
            for level in levels:
                if level.pos == 1:
                    study = level.data.study
                    self.focused_student.lock_study(study, state)
                    tmoglob.p.clear_nstudy_memory(self.focused_student)
                    self.is_modify = True

            self.studytree.SetLockedStudies(self.focused_student.lstudies)
            self.UpdateStudies()

    def PrioritizeStudy(self, event):
        state = event.IsChecked()
        if self.focused_student:
            levels = self.studytree.GetSelectedLevels()
            for level in levels:
                if level.pos == 1:
                    if state:
                        study = level.data.study
                        self.focused_student.nstudy = study
                    else:
                        self.focused_student.nstudy = None
                    tmoglob.p.clear_nstudy_memory(self.focused_student)
                    self.is_modify = True

            self.UpdateStudies()

    def AddEStudyDate(self, event):
        if self.focused_student:
            levels = self.studytree.GetSelectedLevels()
            if not levels or levels[0].pos != 1:
                if levels and levels[0].pos == 2:
                    self.EditEStudyDate(event)
                return

            level = levels[0]
            study = level.data.study
            estudies = self.focused_student.estudies

            # open dialog
            title = _("Add a unlinked date to study {study}").format(study=study)
            dlg = studyeditdlg.UnlinkedStudyEditDialog(self, None, title)
            if dlg.ShowModal() == wx.ID_OK:
                sdata = dlg.GetStudyData()
                dts = estudies.setdefault(study, {})

                # check existing
                if sdata.dt in dts:
                    msgdlg = wx.MessageDialog(self,
                        _("The unlinked date {date} exist already in study "
                        "{study}.\nOverwrite?").format(date=tmoglob.uts(
                        sdata.dt, tmoglob.date_form_std), study=study),
                        _("Add a unlinked date"),
                        wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
                    if msgdlg.ShowModal() != wx.ID_YES:
                        return

                # do add
                dtdata = {sdata.dt:(sdata.sdone, sdata.edone)}
                dts.update(dtdata)  # add new
                self.is_modify = True
                self.UpdateStudies()

    def EditEStudyDate(self, event):
        if self.focused_student:
            levels = self.studytree.GetSelectedLevels()
            if not levels or levels[0].pos != 2:
                return

            level = levels[0]
            if not level.data.is_unlinked():
                return

            study = level.parent.data.study
            dt = level.data.dt
            estudies = self.focused_student.estudies
            dtdata = {dt:estudies[study][dt]}
            sdata = studyeditdlg.StudyData(study, dt, *dtdata[dt])

            # open dialog
            title = "Edit a unlinked date to study {study}".format(study=study)
            dlg = studyeditdlg.UnlinkedStudyEditDialog(self, sdata, title)
            if dlg.ShowModal() == wx.ID_OK:
                newsdata = dlg.GetStudyData()
                newdtdata = {newsdata.dt:(newsdata.sdone, newsdata.edone)}

                # do update
                if not tmoglob.is_equal(newdtdata, dtdata):
                    estudies[study].pop(dt, None)  # delete old
                    estudies[study].update(newdtdata)  # add new
                    self.is_modify = True
                    self.UpdateStudies()

    def DeleteEStudyDates(self, event):
        if self.focused_student:
            levels = self.studytree.GetSelectedLevels()
            del_levels = [l for l in levels if l.data.is_unlinked()]
            if not del_levels:
                return

            msg = ngettext(
                "Delete one unlinked date?",
                "Delete {num} unlinked dates?",
                len(del_levels)).format(num=len(del_levels))
            msgdlg = wx.MessageDialog(self, msg, _("Delete unlinked dates?"),
                wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_YES:
                return

            # do delete
            for level in del_levels:
                study = level.parent.data.study
                dt = level.data.dt
                estudies = self.focused_student.estudies
                estudies[study].pop(dt, None)

            self.is_modify = True
            self.UpdateStudies()

    #=========================================================================#

    def PrintCounselForm(self, event):
        if not self.studentlist.GetItemCount():
            return

        # collect students
        if not self.studentlist.GetSelectedItemCount():
            students = self.studentlist.GetAllData()
        else:
            students = self.studentlist.GetSelectionsData()

        # get all dates to studies from selected students
        data = []
        for student in students:
            dts2studies = student.get_dts2studies(tmoglob.p.meetings, True)
            data.append((student.get_name_str(), dts2studies))

        # print it as pdf
        title = _("Print Counsel Form")
        prtmp = printing.PrintCounselForm(self, title, data)
        prtmp.print_it()

    def PrintStudents(self, event):
        if not self.studentlist.GetItemCount():
            return

        # collect students
        if not self.studentlist.GetSelectedItemCount():
            students = self.studentlist.GetAllData()
        else:
            students = self.studentlist.GetSelectionsData()

        # print it as pdf
        title = _("Print Students")
        prtmp = printing.PrintStudents(self, title, students)
        prtmp.print_it()

    #=========================================================================#

    def OnClose(self, event):
        # terminate LRT scheduler
        self.lrt_scheduler.terminate()

        # save last label widths
        _column_width.clear()
        for col in range(self.studentlist.GetColumnCount()):
            _column_width.append(self.studentlist.GetColumnWidth(col))

        # save dimension
        tmoglob.opt["dimensions"].save_dim(self)
        tmoglob.opt["dimensions"].save_dim(self.splitwin)

        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

if __name__ == "__main__":
    pass






