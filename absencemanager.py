# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        absencemanager.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    28.01.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for handling student absences (add, edit, remove, ...).

"""

import wx
from wx.adv import DatePickerCtrl
import datetime

import hhComparable

import tmoimg
import tmodata
import tmoglob
import baselist
import studentlist


_columns = (
    # label, width, alignment, getter, sorter
    baselist.Column(_("Student"), 150, 0,
        lambda a:a.student.get_name_str(),
        lambda a:a.student.get_name_str(),
        sorter2=lambda a:(a.end, a.start)),
    baselist.Column(_("Date"), 170, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_dtrange_str(),
        lambda a:(a.end, a.start),
        sorter2=lambda a:a.student.get_name_str()),
    baselist.Column(_("Comment"), 300, 0,
        lambda a:a.comment,
        lambda a:a.comment,
        image="comment"),
    )

def get_date_str(dt):
    return tmoglob.uts(dt, tmoglob.date_form_std)

#=============================================================================#

class ListDataObj:
    def __init__(self, student, start, end, comment):
        self.student = student
        self.start = start
        self.end = end
        self.comment = comment

    def get_dtrange_str(self):
        date1, date2 = get_date_str(self.start), get_date_str(self.end)
        if date1 == date2:
            return get_date_str(self.start)
        return "{} {} {}".format(date1, tmoglob.sym_arrow_right, date2)


class AbsenceList(baselist.BaseListSorted):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            size=(340, 270))

        self.setResizeColumn(len(_columns))
        self.SetSortState(0, 1)

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        return data.student.get_gui_img()

    def OnGetItemAttr(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]

        if data.end.date() < datetime.date.today():
            color = tmoglob.color_past
        else:
            color = tmoglob.color_default
        return self.GetItemAttr(item_id, color)


class ManageAbsenceDialog(wx.Dialog):
    def __init__(self, parent, title=_("Manage absences")):
        super().__init__(parent, -1, title, (-1, -1), (470, 400),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.is_modify = False

        # create widgets
        self.absencelist = AbsenceList(self)
        self.absencelist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.EditAbsences)
        self.absencelist.Bind(wx.EVT_KEY_DOWN, self.OnAbsenceListKey)

        bmp = tmoimg.bmp(r"add")
        self.butadd = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butadd.SetToolTip(_("Insert new absences"))
        self.butadd.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.InsertAbsences, self.butadd)

        bmp = tmoimg.bmp(r"edit")
        self.butedit = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butedit.SetToolTip(_("Edit absences"))
        self.butedit.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditAbsences, self.butedit)

        bmp = tmoimg.bmp(r"delete")
        self.butdel = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel.SetToolTip(_("Delete absences"))
        self.butdel.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.DelAbsences, self.butdel)

        bmp = tmoimg.bmp(r"clear")
        self.butclear = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butclear.SetToolTip(_("Clear expired absences"))
        self.butclear.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.ClearAbsences, self.butclear)

        self.but_close = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.but_close)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.butadd, 0, wx.EXPAND|wx.LEFT, 0)
        self.Box100.Add(self.butedit, 0, wx.EXPAND|wx.LEFT, 2)
        self.Box100.Add(self.butdel, 0, wx.EXPAND|wx.LEFT, 2)
        self.Box100.Add(self.butclear, 0, wx.EXPAND|wx.LEFT, 2)
        self.Box100.Add(wx.Size(), 1, wx.EXPAND|wx.ALL, 0)
        self.Box100.Add(self.but_close, 0, wx.EXPAND|wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.absencelist, 1, wx.EXPAND|wx.ALL, 0)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND|wx.ALL, 2)

        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # initialize the list
        wx.CallAfter(self.UpdateAbsenceList)

    #=========================================================================#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_F5:
            self.UpdateAbsenceList()
        event.Skip()

    def OnAbsenceListKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("I"):
                self.InsertAbsences(None)
        elif key == wx.WXK_DELETE:
            self.DelAbsences(None)
        elif key == wx.WXK_F2:
            self.EditAbsences(None)
        event.Skip()

    #=========================================================================#

    def UpdateAbsenceList(self):
        listdataobjs = []
        for student in tmoglob.p.students:
            for dtrange, comment in student.absences.items():
                ldo = ListDataObj(student, dtrange[0], dtrange[1], comment)
                listdataobjs.append(ldo)

        self.absencelist.UpdateList(listdataobjs)
        self.absencelist.SetFocus()

    def IsAbsenceAllowed(self, student, dtrange):
        if dtrange in student.absences:
            name = student.get_name_str()
            date1, date2 = get_date_str(dtrange[0]), get_date_str(dtrange[1])
            msg = _("The absence '{date}, {name}' exist already. Overwrite?")
            if date1 == date2:
                msg = msg.format(name=name, date=date1)
            else:
                msg = msg.format(name=name, date="{} {} {}".format(date1,
                    tmoglob.sym_arrow_right, date2))
            msgdlg = wx.MessageDialog(self, msg, _("Overwrite?"),
               wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_YES:
                return False
        return True

    #=========================================================================#

    def InsertAbsences(self, event):
        today = datetime.datetime.today()
        dlg = AbsencesEditDialog(self, start=today, end=today)
        if dlg.ShowModal() != wx.ID_OK:
            return

        students = dlg.GetSelectedStudents()
        start = dlg.GetStartDate()
        end = max(start, dlg.GetEndDate())  # avoid end < start !
        comment = dlg.GetComment()
        dlg.Destroy()

        # add absences to the selected students
        listdataobjs = []
        dtrange = (start, end)
        for student in students:
            if self.IsAbsenceAllowed(student, dtrange):
                student.absences[dtrange] = comment
                ldo = ListDataObj(student, start, end, comment)
                listdataobjs.append(ldo)
                self.absencelist.AppendVirtualItem(ldo)

        self.absencelist.Select2Data(*listdataobjs)
        self.absencelist.SetFocus()
        self.is_modify = True

    def EditAbsences(self, event):
        sel = self.absencelist.GetSelectionsTuple()
        if not sel:
            return

        # collect defaults
        absences = [ldo.student for item_id, ldo in sel]
        attrs = {"start":None, "end":None, "comment":None}
        for attr, default in (
             ("start", None),
             ("end", None),
             ("comment", tmoglob.joker),
             ):
            attrs[attr] = getattr(sel[0][1], attr)
            for item_id, ldo in sel[1:]:
                value = getattr(ldo, attr)
                if attrs[attr] != value:
                    attrs[attr] = default
                    break

        # show edit dialog
        dlg = AbsencesEditDialog(self, **attrs, absences=absences)
        if dlg.ShowModal() != wx.ID_OK:
            self.absencelist.SetFocus()
            return

        start = dlg.GetStartDate()
        end = dlg.GetEndDate()
        comment = dlg.GetComment()
        dlg.Destroy()

        # avoid end < start !
        if end and start and start > end:
            end = start

        # update the selected student absences
        modified, skipped = False, []
        for item_id, ldo in sel:
            old_dtrange = (ldo.start, ldo.end)
            if ldo.comment != comment != tmoglob.joker:
                ldo.student.absences[old_dtrange] = ldo.comment = comment
                modified = True

            dtrange = None
            if ldo.start != start != None and ldo.end != end != None:
                dtrange = (start, end)
            elif ldo.start != start != None:
                dtrange = (start, max(ldo.end, start))  # avoid end < start !
            elif ldo.end != end != None:
                dtrange = (ldo.start, max(end, ldo.start))  # avoid end < start !

            if dtrange:
                if dtrange in ldo.student.absences:
                    skipped.append(ldo.student.absences[dtrange])
                    continue
                ldo.student.absences.pop(old_dtrange, None)
                ldo.student.absences[dtrange] = ldo.comment
                ldo.start, ldo.end = dtrange
                modified = True

        if modified:
            self.absencelist.Refresh()
            self.is_modify = True
        self.absencelist.SetFocus()

        # show info message for skipped objects
        if skipped:
            msg = _("Rename collision. The date range exist already.")
            msg += "\n" + ngettext(
                "One selected absence skipped!",
                "{num} selected absences skipped!",
                len(skipped)).format(num=len(skipped))
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
                wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()

    def DelAbsences(self, event):
        sel = self.absencelist.GetSelectionsTuple()
        if not sel:
            return

        # second user query for savety
        msg = ngettext(
            "Remove absence?",
            "Remove {num} absences?",
            len(sel)).format(num=len(sel))
        msgdlg = wx.MessageDialog(self, msg, _("Remove?"),
            wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # do remove the selected absences from the students
        self.absencelist.Freeze()
        while sel:
            item_id, ldo = sel.pop(-1)
            dtrange = (ldo.start, ldo.end)
            self.absencelist.DeleteVirtualItem(item_id)
            ldo.student.absences.pop(dtrange, None)
        self.absencelist.Thaw()

        self.is_modify = True
        self.absencelist.SetFocus()

    def ClearAbsences(self, event):
         # collect expired absences
        expired_absences = []
        today = datetime.date.today()
        for ldo in self.absencelist.GetAllData():
            if ldo.end.date() < today:
                expired_absences.append(ldo)

        if not expired_absences:
            return

        # user query for savety
        msg = ngettext(
            "Remove one expired absence?",
            "Remove {num} expired absences?",
            len(expired_absences)).format(num=len(expired_absences))
        msgdlg = wx.MessageDialog(self, msg, _("Remove?"),
            wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # do remove the expired absences from the students
        for ldo in expired_absences:
            dtrange = (ldo.start, ldo.end)
            ldo.student.absences.pop(dtrange, None)

        self.is_modify = True
        self.UpdateAbsenceList()

    def OnClose(self, event):
        # save last dimensions
        tmoglob.opt["dimensions"].save_dim(self)

        # close
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()


class AbsencesEditDialog(wx.Dialog):
    def __init__(self, parent, start=None, end=None, comment="", absences=[]):
        super().__init__(parent, -1, "", (-1, -1), (450, 350),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # set title
        if absences:
            self.SetTitle(ngettext("Edit absence", "Edit {num} absences",
                len(absences)).format(num=len(absences)))
        else:
            self.SetTitle(_("Add absences"))

        # set variables
        self.parent = parent
        self.start = start
        self.end = end
        self.comment = comment
        self.students = sorted(set(absences))  # remove duplicates!
        self.edit = bool(absences)

        # create widgets
        stbox1 = wx.StaticBox(self, -1, _("Students"))
        self.studentlist = studentlist.StudentList(self,
            columns=studentlist._columns[:1])
        self.studentlist.Bind(wx.EVT_LIST_CACHE_HINT, self.OnCacheChanged)

        stbox2 = wx.StaticBox(self, -1, _("Date"))
        self.st1 = wx.StaticText(self, -1, _("From:"))
        self.dpc1 = DatePickerCtrl(self, -1, style=(self.start and
            wx.adv.DP_DROPDOWN or wx.adv.DP_DROPDOWN|wx.adv.DP_ALLOWNONE))
        self.dpc1.SetRange(tmoglob.conv_pydt2wxdt(tmoglob.min_date),
            tmoglob.conv_pydt2wxdt(tmoglob.max_date))
        if self.start:
            self.dpc1.SetValue(tmoglob.conv_pydt2wxdt(self.start))
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.OnDateChanged)

        self.st2 = wx.StaticText(self, -1, _("To:"))
        self.dpc2 = DatePickerCtrl(self, -1, style=(self.end and
            wx.adv.DP_DROPDOWN or wx.adv.DP_DROPDOWN|wx.adv.DP_ALLOWNONE))
        self.dpc2.SetRange(tmoglob.conv_pydt2wxdt(tmoglob.min_date),
            tmoglob.conv_pydt2wxdt(tmoglob.max_date))
        if self.end:
            self.dpc2.SetValue(tmoglob.conv_pydt2wxdt(self.end))

        stbox3 = wx.StaticBox(self, -1, _("Comment"))
        self.tc1 = wx.TextCtrl(self, -1, self.comment, size=(-1, -1),
            style=wx.TE_MULTILINE|wx.TE_RICH2)

        self.st3 = wx.StaticText(self, -1, "",
            style=wx.ALIGN_LEFT|wx.ST_ELLIPSIZE_END)
        if self.edit:
            self.OnCacheChanged(None)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box10 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box10.Add(self.studentlist, 1, wx.EXPAND|wx.ALL, 0)
        if self.edit:
            self.Box10.ShowItems(False)  # hide student list!

        self.Box20 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box20.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 5)
        self.Box20.Add(self.dpc1, 0, wx.EXPAND|wx.LEFT, 5)
        self.Box20.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 15)
        self.Box20.Add(self.dpc2, 0, wx.EXPAND|wx.LEFT, 5)

        self.Box30 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        self.Box30.Add(self.tc1, 1, wx.EXPAND|wx.ALL, 0)

        self.Box40 = wx.BoxSizer(wx.VERTICAL)
        self.Box40.Add(self.Box20, 0, wx.EXPAND|wx.BOTTOM, 5)
        self.Box40.Add(self.Box30, 1, wx.EXPAND|wx.TOP, 5)

        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.Box10, 0, wx.EXPAND|wx.RIGHT, 5)
        self.Box50.Add(self.Box40, 1, wx.EXPAND|wx.LEFT, 5)

        self.Box60 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box60.Add(self.st3, 1, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 5)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.buttonOk, 0, wx.EXPAND|wx.ALL, 5)
        self.Box100.Add(self.buttonClose, 0, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box60, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # set student list
        if not self.edit:
            self.UpdateList()

    #=========================================================================#

    def OnCacheChanged(self, event=None):
        data = self.students or self.studentlist.GetSelectionsData()
        selcount = len(data)
        if not selcount:
            info = _("No students selected")
        else:
            students = "; ".join(s.get_name_str() for s in data)
            info = ngettext(
                "Student: {names}",
                "{num} students: {names}",
                selcount).format(num=selcount, names=students)

        self.st3.SetLabel(info)
        event and event.Skip()

    def OnDateChanged(self, event):
        picker = event.GetEventObject()
        value1 = self.dpc1.GetValue()
        value2 = self.dpc2.GetValue()
        if value1.IsValid() and value2.IsValid():
            if picker == self.dpc1 and value1 > value2:
                self.dpc2.SetValue(value1)
        event.Skip()

    def UpdateList(self, sel=[]):
        students = list(tmoglob.p.students)
        self.studentlist.UpdateList(students)
        if sel:
            self.studentlist.Select2Data(*sel)
        self.studentlist.SetFocus()

    #=========================================================================#

    def GetSelectedStudents(self):
        return self.studentlist.GetSelectionsData()

    def GetStartDate(self):
        wxdt1 = self.dpc1.GetValue()
        if not wxdt1.IsValid():
            return None
        return tmoglob.conv_wxdt2pydt(wxdt1)

    def GetEndDate(self):
        wxdt2 = self.dpc2.GetValue()
        if not wxdt2.IsValid():
            return None
        return tmoglob.conv_wxdt2pydt(wxdt2, 23, 59, 59)

    def GetComment(self):
        return self.tc1.GetValue().strip()

    def OnOk(self, event):
        # no selection info
        if not self.edit and not self.studentlist.GetSelectedItemCount():
            msg = _("You must select at least one student!")
            dlg = wx.MessageDialog(self, msg,
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()
            return
        self.OnClose(event)

    def OnClose(self, event):
        # save last pos and size
        tmoglob.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

if __name__ == '__main__' :
    pass











