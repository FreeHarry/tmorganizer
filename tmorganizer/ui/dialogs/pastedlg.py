#=============================================================================#
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
#=============================================================================#

"""
Shows a dialog for pasting copied/cut nodes within schedule panel.
"""

import wx

from tmorganizer import imglib
from tmorganizer.core import units


class PasteDialog(wx.Dialog):
    def __init__(self, parent, title, message, do_add=False,
                 pos=(-1, -1), style=wx.DEFAULT_DIALOG_STYLE):
        super().__init__(parent, -1, title,
                         pos, (-1, -1), style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Variables
        self.parent = parent
        self.message = message
        self.do_add = do_add

        self.pmode_selection = 1

        # Gui
        self.st1 = wx.StaticText(self, -1, _("Title:"))
        self.tc1 = wx.TextCtrl(self, -1, _("New node"), style=wx.TE_RICH2)
        self.st1.Show(do_add)
        self.tc1.Show(do_add)

        self.st2 = wx.StaticText(self, -1, message)

        self.sc1 = wx.SpinCtrl(self, -1, "1")
        self.sc1.SetRange(1, 100)
        self.sc1.SetMinSize(self.sc1.GetSizeFromTextSize(
                            self.sc1.GetTextExtent('0' * 3)))
        self.sc1.SetToolTip(_("Amount of nodes"))

        ntypes = [_("Folder node"), _("Assignment node")]
        self.cb1 = wx.ComboBox(self, -1, "", size=(-1, -1),
                               choices=ntypes, style=wx.CB_READONLY)
        self.cb1.SetSelection(1)

        bmp = imglib.bmp(r"insert-before")
        self.b1_before = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_before.SetToolTip(_("<before>"))
        self.b1_before.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1_before)

        bmp = imglib.bmp(r"insert-in")
        self.b1_in = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_in.SetToolTip(_("<in>"))
        self.b1_in.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1_in)

        bmp = imglib.bmp(r"insert-after")
        self.b1_after = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_after.SetToolTip(_("<after>"))
        self.b1_after.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1_after)

        # Events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyAll)

        # Sizer
        self.Box30 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box30.Add(self.sc1, 0, wx.EXPAND | wx.RIGHT, 2)
        self.Box30.Add(self.cb1, 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box30.ShowItems(do_add)

        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.b1_before, 0, wx.EXPAND | wx.RIGHT, 2)
        self.Box50.Add(self.b1_in, 0, wx.EXPAND | wx.RIGHT, 2)
        self.Box50.Add(self.b1_after, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.Box30, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box100.Add(self.Box50, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.Box200 = wx.GridBagSizer(2, 2)
        if do_add:
            self.Box200.Add(self.st1, (0, 0),
                            flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
            self.Box200.Add(self.tc1, (0, 1), flag=wx.EXPAND)
        self.Box200.Add(self.st2, (int(do_add), 0),
                        flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
        self.Box200.Add(self.Box100, (int(do_add), 1), flag=wx.EXPAND)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box200, 1, wx.EXPAND | wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())
        self.cb1.SetFocus()

    #==========#

    def OnKeyAll(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            event.SetId(wx.ID_CANCEL)
            self.OnClose(event)
        event.Skip()

    def GetAmount(self):
        return int(self.sc1.GetValue())

    def GetNTyp(self):
        sel = self.cb1.GetSelection()
        if sel == 0:
            return units.FNode
        elif sel == 1:
            return units.JNode

    def GetPMode(self):
        return self.pmode_selection

    def GetTitle(self):
        return self.tc1.GetValue().strip()

    def OnOk(self, event):
        if not self.GetTitle():
            return
        but = event.GetEventObject()
        if but == self.b1_before:
            self.pmode_selection = 0
        elif but == self.b1_in:
            self.pmode_selection = 1
        elif but == self.b1_after:
            self.pmode_selection = 2

        event.SetId(wx.ID_OK)
        self.OnClose(event)

    def OnClose(self, event):
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
