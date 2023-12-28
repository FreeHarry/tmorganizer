#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for handling student absences (add, edit, remove, ...).
"""

import datetime

import wx

from tmorganizer import conf, imglib
from tmorganizer.utils import basic
from tmorganizer.ui import baselist
from tmorganizer.ui.dialogs import absenceeditdlg


COLUMNS = (
    baselist.Column(_("Student"), 150, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.student.get_name_str(),
                    sorter=[lambda d:d.student.get_name_str(),
                            lambda d:(d.end, d.start)],
                    ),
    baselist.Column(_("Date"), 170, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.get_dt_range_str(),
                    sorter=[lambda d:(d.end, d.start),
                            lambda d:d.student.get_name_str()],
                    ),
    baselist.Column(_("Comment"), 100, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.comment,
                    sorter=lambda d: d.comment,
                    ),
)


def get_date_str(dt):
    return basic.uts(dt, conf.DATE_FORM_STD)

#=============================================================================#


class AbsenceData:
    def __init__(self, student, start, end, comment=""):
        self.student = student
        self.start = start
        self.end = end
        self.comment = comment

    def get_id(self):
        return (self.student.name, self.start, self.end)

    def get_dt_range_str(self):
        date1, date2 = get_date_str(self.start), get_date_str(self.end)
        if date1 == date2:
            return date1
        return "{} {} {}".format(date1, conf.SYM_ARROW_RIGHT, date2)


class AbsenceList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS, size=(500, 250))

        self.SetAutoResizeColumns(-1)
        self.SetSortState(0, reverse=False)

    #==========#

    def OnGetItemImage(self, item_id):
        data = self.GetDataFromIndex(item_id)
        return data.student.get_gui_img()

    def OnGetItemAttr(self, item_id):
        data = self.GetDataFromIndex(item_id)
        if data.end < datetime.date.today():
            color = conf.FG_COLOR_PAST
        else:
            color = conf.FG_COLOR_DEFAULT
        return self.GetItemAttr(item_id, fgcolor=color)


class AbsenceManager(wx.Dialog):
    def __init__(self, parent, title=_("Manage absences")):
        super().__init__(parent, -1, title, (-1, -1), (-1, -1),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.is_modify = False

        # Create widgets
        self.absencelist = AbsenceList(self)
        self.absencelist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.EditAbsences)
        self.absencelist.Bind(wx.EVT_KEY_DOWN, self.OnAbsenceListKey)

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        self.tb1.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new absences"))
        self.Bind(wx.EVT_TOOL, self.InsertAbsences, item)

        bmp = imglib.bmp(r"edit")
        item = self.tb1.AddTool(-1, "", bmp, _("Edit absences"))
        self.Bind(wx.EVT_TOOL, self.EditAbsences, item)

        self.tb1.AddSeparator()

        bmp = imglib.bmp(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete absences"))
        self.Bind(wx.EVT_TOOL, self.DelAbsences, item)

        bmp = imglib.bmp(r"clear")
        item = self.tb1.AddTool(-1, "", bmp, _("Clear expired absences"))
        self.Bind(wx.EVT_TOOL, self.ClearAbsences, item)

        self.tb1.Realize()

        self.but_close = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.but_close)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 20)
        self.Box100.Add(wx.Size(), 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box100.Add(self.but_close, 0, wx.EXPAND | wx.RIGHT, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.absencelist, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND | wx.ALL, 2)

        self.Bind(wx.EVT_CLOSE, self.OnClose)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Initialize the list
        wx.CallAfter(self.UpdateAbsenceList)

    #==========#

    def OnAbsenceListKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.DelAbsences(None)
        elif key == wx.WXK_F2:
            self.EditAbsences(None)
        elif key == wx.WXK_F5:
            self.UpdateAbsenceList()
        event.Skip()

    #==========#

    def UpdateAbsenceList(self, selfunc=None):
        absencedata = []
        for student in conf.p.students:
            for dt_range, comment in student.absences.items():
                data = AbsenceData(student, dt_range[0], dt_range[1], comment)
                absencedata.append(data)

        self.absencelist.UpdateList(absencedata)
        if selfunc:
            self.absencelist.SelectByFunction(selfunc)
            self.absencelist.EnsureSelectionVisible()
        self.absencelist.SetFocus()

    def IsOverwriteOk(self, student, dt_range):
        name = student.get_name_str()
        date1, date2 = get_date_str(dt_range[0]), get_date_str(dt_range[1])
        msg = _("The absence '{date}, {name}' exist already.\n"
                "Overwrite?")
        if date1 == date2:
            msg = msg.format(name=name, date=date1)
        else:
            msg = msg.format(name=name, date="{} {} {}".format(
                date1, conf.SYM_ARROW_RIGHT, date2))
        msgdlg = wx.MessageDialog(
            self, msg, _("Overwrite?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
        if msgdlg.ShowModal() == wx.ID_YES:
            return True
        return False

    #==========#

    def InsertAbsences(self, event):
        sel = self.absencelist.GetSelectionsData()
        students = [data.student for data in sel]
        today = datetime.date.today()

        dlg = absenceeditdlg.AbsenceEditDialog(
            self, _("Add absences"), start=today, end=today, students=students)
        if dlg.ShowModal() != wx.ID_OK:
            return

        students = dlg.GetStudents()
        start = dlg.GetStartDate()
        end = max(start, dlg.GetEndDate())  # avoid end < start
        comment = dlg.GetComment()
        dlg.Destroy()

        # Add absences to the selected students
        selids = []
        dt_range = (start, end)
        for student in students:
            if dt_range in student.absences:
                if not self.IsOverwriteOk(student, dt_range):
                    continue

            selids.append(AbsenceData(student, start, end, comment).get_id())
            student.absences[dt_range] = comment

        self.UpdateAbsenceList(selfunc=lambda x: x.get_id() in selids)
        self.is_modify = True

    def EditAbsences(self, event):
        sel = self.absencelist.GetSelectionsData()
        if not sel:
            return

        # Collect defaults
        students = [data.student for data in sel]
        attrs = {}
        for attr, default in (
            ("start", None),
            ("end", None),
            ("comment", conf.JOKER),
        ):
            attrs[attr] = getattr(sel[0], attr)
            for data in sel[1:]:
                value = getattr(data, attr)
                if attrs[attr] != value:
                    attrs[attr] = default
                    break

        # Show edit dialog
        title = ngettext("Edit absence", "Edit {num} absences",
                         len(sel)).format(num=len(sel))
        dlg = absenceeditdlg.AbsenceEditDialog(self, title, **attrs,
                                               students=students)
        if dlg.ShowModal() != wx.ID_OK:
            return

        newstudents = dlg.GetStudents()
        start = dlg.GetStartDate()
        end = dlg.GetEndDate()
        comment = dlg.GetComment()
        dlg.Destroy()

        # Check if something was changed
        newattrs = {"start": start, "end": end, "comment": comment}
        if set(newstudents) == set(students) and newattrs == attrs:
            return

        # Avoid end < start
        if end and start and start > end:
            end = start

        # Update the selected student absences
        modified = False
        selids = []
        for data in sel:
            old_dt_range = (data.start, data.end)

            # Remove rejected absence
            if data.student not in newstudents:
                data.student.absences.pop(old_dt_range, None)
                modified = True
                continue

            # Change existing absence
            if data.start != start != None and data.end != end != None:
                dt_range = (start, end)
            elif data.start != start != None:
                dt_range = (start, max(data.end, start))  # avoid end < start
            elif data.end != end != None:
                dt_range = (data.start, max(end, data.start)) # avoid end < start
            else:
                dt_range = old_dt_range

            if dt_range != old_dt_range:
                if dt_range in data.student.absences:
                    if not self.IsOverwriteOk(data.student, dt_range):
                        selids.append((data.student.name,) + old_dt_range)
                        continue
                data.student.absences.pop(old_dt_range, "")
                modified = True

            if data.comment != comment != conf.JOKER:
                data.student.absences[dt_range] = comment
                modified = True
            else:
                data.student.absences[dt_range] = data.comment
            selids.append((data.student.name,) + dt_range)

        # Add new absences
        last_student = sel[-1]
        dt_range = (start or last_student.start, end or last_student.end)
        if None not in dt_range:
            for student in newstudents:
                if student not in students:
                    if dt_range in student.absences:
                        if not self.IsOverwriteOk(student, dt_range):
                            continue
                    student.absences[dt_range] = comment
                    selids.append((student.name,) + dt_range)
                    modified = True

        # Do update the listctrl
        if modified:
            self.UpdateAbsenceList(selfunc=lambda x: x.get_id() in selids)
            self.is_modify = True

    def DelAbsences(self, event):
        sel = self.absencelist.GetSelectionsDataTuple()
        if not sel:
            return

        # Second user query for savety
        msg = ngettext(
            "Remove absence?",
            "Remove {num} absences?",
            len(sel)).format(num=len(sel))
        msgdlg = wx.MessageDialog(
            self, msg, _("Remove?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # Do remove the selected absences from the students
        self.absencelist.Freeze()
        while sel:
            item_id, data = sel.pop(-1)
            dt_range = (data.start, data.end)
            self.absencelist.DeleteVirtualItem(item_id)
            data.student.absences.pop(dt_range, None)
        self.absencelist.Thaw()
        self.absencelist.Refresh()

        self.is_modify = True

    def ClearAbsences(self, event):
         # Collect expired absences
        expired_absences = []
        today = datetime.date.today()
        for data in self.absencelist.GetAllData():
            if data.end < today:
                expired_absences.append(data)

        if not expired_absences:
            return

        # User query for savety
        msg = ngettext(
            "Remove one expired absence?",
            "Remove {num} expired absences?",
            len(expired_absences)).format(num=len(expired_absences))
        msgdlg = wx.MessageDialog(
            self, msg, _("Remove?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # Do remove the expired absences from the students
        for data in expired_absences:
            dt_range = (data.start, data.end)
            data.student.absences.pop(dt_range, None)

        self.is_modify = True
        self.UpdateAbsenceList()

    def OnClose(self, event):
        # Save last dimensions
        conf.opt["dimensions"].save_dim(self)

        # Close
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
