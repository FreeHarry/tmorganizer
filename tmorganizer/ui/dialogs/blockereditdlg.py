#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for editing meeting blocker.
"""

import wx
from wx.adv import BitmapComboBox, DatePickerCtrl

from tmorganizer import conf, imglib
from tmorganizer.utils import basic


class BlockerEditDialog(wx.Dialog):
    def __init__(self, parent, title, mtyp=None, start=None, end=None,
                 comment=""):
        super().__init__(parent, -1, title, (-1, -1), (450, 350),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Set variables
        self.parent = parent
        self.mtyp = mtyp
        self.start = start
        self.end = end
        self.comment = comment

        self.dates_enabled = (None not in (start, end))

        # They are filled later
        self.mtypes = []

        # Create widgets
        stbox1 = wx.StaticBox(self, -1, _("Meeting type and date range"))
        self.cb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.BuildMTypeList()

        self.dpc1 = DatePickerCtrl(
            self, -1, style=(self.start and wx.adv.DP_DROPDOWN or
                             wx.adv.DP_DROPDOWN | wx.adv.DP_ALLOWNONE))
        self.dpc1.SetRange(basic.conv_pydt2wxdt(conf.MIN_DATE),
                           basic.conv_pydt2wxdt(conf.MAX_DATE))
        if self.start:
            self.dpc1.SetValue(basic.conv_pydt2wxdt(self.start))
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.OnStartDateChanged)
        self.dpc1.Enable(self.dates_enabled)

        self.st1 = wx.StaticText(self, -1, conf.SYM_ARROW_RIGHT)

        self.dpc2 = DatePickerCtrl(
            self, -1, style=(self.end and wx.adv.DP_DROPDOWN or
                             wx.adv.DP_DROPDOWN | wx.adv.DP_ALLOWNONE))
        self.dpc2.SetRange(basic.conv_pydt2wxdt(conf.MIN_DATE),
                           basic.conv_pydt2wxdt(conf.MAX_DATE))
        if self.end:
            self.dpc2.SetValue(basic.conv_pydt2wxdt(self.end))
        self.dpc2.Enable(self.dates_enabled)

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
        self.Box10.Add(self.cb1, 1, wx.EXPAND | wx.RIGHT, 0)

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

    def BuildMTypeList(self):
        curtyp = self.mtyp
        defaults = conf.MEETING_TYPES
        self.mtypes = [0] + [k for k in sorted(defaults)]
        self.mtypes.extend(sorted(conf.p.mmodels.models))
        if curtyp not in self.mtypes:
            self.mtypes.append(curtyp)

        # Build item list
        sel = self.mtypes.index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.mtypes]

        # Set combobox items
        bmp = imglib.bmp(r"mnode")
        basic.SetComboBoxItems(self.cb1, items, sel, bmp)

    def DisableMtypAndDatesEdit(self):
        self.cb1.Enable(False)
        self.dpc1.Enable(False)
        self.dpc2.Enable(False)

    #==========#

    def GetMtyp(self):
        return self.mtypes[self.cb1.GetSelection()]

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
        self.OnClose(event)

    def OnClose(self, event):
        # Save last pos and size
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
