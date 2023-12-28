# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        renamedlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a rename dialog for various types of data.

"""

import wx

import tmoimg
import tmodata
import tmoglob


#=============================================================================#

class NameDialog(wx.Dialog):
    def __init__(self, parent, title, value="", msg="", checkbox="",
         pos=(-1, -1), size=(-1, -1)):
        super().__init__(parent, -1, title, pos, size,
            style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.allow_empty_value = False

        # widgets
        stbox1 = wx.StaticBox(self, -1, "")

        self.st1 = wx.StaticText(self, -1, _("Name:"))
        self.tc1 = wx.TextCtrl(self, -1, value, size=(250, -1),
            style=wx.TE_RICH2)
        self.cb1 = wx.CheckBox(self, -1, checkbox)
        self.cb1.Show(bool(checkbox))
        self.st2 = wx.StaticText(self, -1, msg,
            style=wx.ALIGN_CENTRE_HORIZONTAL)

        # events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # sizer
        self.Box50 = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)
        self.Box50.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL)
        self.Box50.Add(self.tc1, 1, wx.EXPAND)
        self.Box50.Add(wx.Size(-1, -1), 0, wx.EXPAND)
        self.Box50.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL)

        self.Box100 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box100.Add(self.Box50, 0, wx.EXPAND|wx.ALL, 2)

        self.Box200 = wx.BoxSizer(wx.VERTICAL)
        self.Box200.Add(self.st2, 0, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.Box200.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.Box200.ShowItems(bool(msg))

        self.Box500 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box500.Add(self.b1, 1, wx.EXPAND|wx.ALL, 5)
        self.Box500.Add(self.b2, 1, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.LEFT|wx.RIGHT|wx.TOP, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.LEFT|wx.RIGHT|wx.ALL, 2)
        self.BoxAll.Add(self.Box500, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()
        self.SetMinSize(self.GetBestSize())

    #=========================================================================#

    def SetAllowEmptyValue(self, state=True):
        self.allow_empty_value = state

    def GetValue(self):
        return self.tc1.GetValue().strip()

    def GetCheckBox1Value(self):
        return self.cb1.GetValue()

    def OnOk(self, event):
        newname = self.GetValue()
        if not self.allow_empty_value and not newname:
            return
        self.OnClose(event)

    def OnClose(self, event):
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

if __name__ == '__main__' :
    pass











