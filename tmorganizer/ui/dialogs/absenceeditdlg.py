#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for editing student absences.
"""

import wx
from wx.adv import DatePickerCtrl

from tmorganizer import conf, imglib
from tmorganizer.utils import basic
from tmorganizer.ui.dialogs import nameeditdlg


class AbsenceEditDialog(wx.Dialog):
    def __init__(self, parent, start=None, end=None, comment="", students=[]):
        super().__init__(parent, -1, "", (-1, -1), (450, 350),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Set title
        if students:
            self.SetTitle(ngettext("Edit absence", "Edit {num} absences",
                                   len(students)).format(num=len(students)))
        else:
            self.SetTitle(_("Add absences"))

        # Set variables
        self.parent = parent
        self.start = start
        self.end = end
        self.comment = comment
        self.students = list(set(students))  # remove duplicate students here!

        # Create widgets
        stbox1 = wx.StaticBox(self, -1, _("Students and date range"))
        self.tc1 = wx.TextCtrl(
            self, -1, "", style=wx.TE_RICH2 | wx.TE_READONLY)
        self.UpdateNames()

        bmp = imglib.bmp(r"group-edit")
        self.butedit = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butedit.SetToolTip(_("Select names"))
        self.butedit.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditNames, self.butedit)

        self.dpc1 = DatePickerCtrl(
            self, -1, style=(self.start and wx.adv.DP_DROPDOWN or
                             wx.adv.DP_DROPDOWN | wx.adv.DP_ALLOWNONE))
        self.dpc1.SetRange(basic.conv_pydt2wxdt(conf.MIN_DATE),
                           basic.conv_pydt2wxdt(conf.MAX_DATE))
        if self.start:
            self.dpc1.SetValue(basic.conv_pydt2wxdt(self.start))
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.OnStartDateChanged)

        self.st1 = wx.StaticText(self, -1, conf.SYM_ARROW_RIGHT)

        self.dpc2 = DatePickerCtrl(
            self, -1, style=(self.end and wx.adv.DP_DROPDOWN or
                             wx.adv.DP_DROPDOWN | wx.adv.DP_ALLOWNONE))
        self.dpc2.SetRange(basic.conv_pydt2wxdt(conf.MIN_DATE),
                           basic.conv_pydt2wxdt(conf.MAX_DATE))
        if self.end:
            self.dpc2.SetValue(basic.conv_pydt2wxdt(self.end))

        stbox2 = wx.StaticBox(self, -1, _("Comment"))
        self.tc2 = wx.TextCtrl(self, -1, self.comment, size=(300, 100),
                               style=wx.TE_MULTILINE | wx.TE_RICH2)
        if self.comment == conf.JOKER:
            self.tc2.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.tc1, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box10.Add(self.butedit, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.Box20 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box20.Add(self.dpc1, 1, wx.EXPAND | wx.RIGHT, 10)
        self.Box20.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        self.Box20.Add(self.dpc2, 1, wx.EXPAND | wx.RIGHT, 0)

        self.Box25 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box25.Add(self.Box10, 0, wx.EXPAND | wx.BOTTOM, 2)
        self.Box25.Add(self.Box20, 0, wx.EXPAND | wx.ALL, 0)

        self.Box30 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box30.Add(self.tc2, 1, wx.EXPAND | wx.ALL, 0)

        self.Box40 = wx.BoxSizer(wx.VERTICAL)
        self.Box40.Add(self.Box25, 0, wx.EXPAND | wx.TOP, 0)
        self.Box40.Add(self.Box30, 1, wx.EXPAND | wx.TOP, 5)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.buttonOk, 0, wx.EXPAND | wx.ALL, 5)
        self.Box100.Add(self.buttonClose, 0, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box40, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    #==========#

    def OnStartDateChanged(self, event):
        value1 = self.dpc1.GetValue()
        value2 = self.dpc2.GetValue()
        if value1.IsValid() and value2.IsValid():
            if value1 > value2:
                self.dpc2.SetValue(value1)
        event.Skip()

    def UpdateNames(self):
        namestr = ", ".join(s.get_name_str() for s in self.students)
        self.tc1.SetValue(namestr)

    def EditNames(self, event):
        students = list(conf.p.students)
        for s in self.students:
            if not conf.p.students.has(s):
                students.append(s)

        dlg = nameeditdlg.NameChoiceDialog(self, students, hide_archived=False)
        dlg.SelectNames([s.name for s in self.students])
        if dlg.ShowModal() == wx.ID_OK:
            newstudents = dlg.GetSelectedStudents()
            if set(students) != set(newstudents):
                self.students = [s for s in newstudents if s]
                self.UpdateNames()

        dlg.Destroy()

    #==========#

    def GetStudents(self):
        return self.students

    def GetStartDate(self):
        wxdt1 = self.dpc1.GetValue()
        if not wxdt1.IsValid():
            return None
        return basic.conv_wxdt2pydt(wxdt1).date()

    def GetEndDate(self):
        wxdt2 = self.dpc2.GetValue()
        if not wxdt2.IsValid():
            return None
        return basic.conv_wxdt2pydt(wxdt2).date()

    def GetComment(self):
        return self.tc2.GetValue().strip()

    def OnOk(self, event):
        # No selection info
        if not self.students:
            msg = _("You must select at least one student!")
            dlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()
            return
        self.OnClose(event)

    def OnClose(self, event):
        # Save last pos and size
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
