# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        checkdlg.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Contains an checklistbox dialog and popup window.

"""

import wx

import tmoimg
import tmodata
import tmoglob


#=============================================================================#

class CheckDialog(wx.Dialog):
    def __init__(self, parent, title, choices=[], size=(250, 250)):
        super().__init__(parent, -1, title, pos=(-1, -1), size=size,
            style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.choices = choices

        # create widgets
        self.lcb1 = wx.CheckListBox(self, -1, choices=choices)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK)
        self.buttonClose = wx.Button(self, wx.ID_CANCEL)

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        boxsizer2 = wx.BoxSizer(wx.VERTICAL)
        boxsizer2.Add(self.lcb1, 1, wx.EXPAND|wx.ALL, 5)

        btnsizer = wx.BoxSizer(wx.HORIZONTAL)
        btnsizer.Add(self.buttonOk, 1, wx.ALIGN_RIGHT|wx.ALL, 5)
        btnsizer.Add(self.buttonClose, 1, wx.ALIGN_RIGHT|wx.ALL, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(boxsizer2, 1, wx.EXPAND, 10)
        sizer.Add(btnsizer, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.Layout()

    #=========================================================================#

    def SetSelection(self, items):
        self.lcb1.SetCheckedItems(items)

    def GetSelection(self):
        return self.lcb1.GetCheckedItems()

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

#=============================================================================#

class CheckPopup(wx.PopupTransientWindow):
    def __init__(self, parent, choices=[], sel=[], endfunc=None,
         first_item_represents_all=False):
        super().__init__(parent, flags=wx.SIMPLE_BORDER)

        self.parent = parent
        self.choices = choices
        self.sel = sel

        # if this attribute is True, the first item given in the choices
        # represents an 'All'-item. It means, that check/uncheck it does the
        # same for all other items in the list at once.
        self.first_item_represents_all = first_item_represents_all

        # a given funtion, taking one arg (a list of current selections). It
        # will be called at closing the popup window
        self.endfunc = endfunc

        # create widgets
        self.lcb1 = wx.CheckListBox(self, -1, choices=choices)
        self.lcb1.Bind(wx.EVT_LEFT_UP, self.OnCheckListBox)
        self.lcb1.SetFocus()

        # select items from sel buffer
        if self.first_item_represents_all and 0 in sel:
            self.CheckAllItems(True)
        else:
            self.lcb1.SetCheckedItems(sel)

        # another events
        self.Bind(wx.EVT_KEY_UP, self.OnKey)

        # sizer
        btnsizer = wx.BoxSizer(wx.VERTICAL)
        btnsizer.Add(self.lcb1, 1, wx.EXPAND|wx.ALL, 0)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(btnsizer, 0, wx.EXPAND|wx.ALL, 1)

        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.Layout()
        self.Fit()

    #=========================================================================#

    def OnKey(self, event):
        # do updating after releasing CTRL-key
        key = event.GetKeyCode()
        if key == wx.WXK_RETURN:
            self.Dismiss()
        elif key == wx.WXK_ESCAPE:
            self.Dismiss()
        event.Skip()

    def OnCheckListBox(self, event):
        # work with wx.EVT_LEFT_UP and event.HitTest() because default
        # check/uncheck doesn't work with wx.PopupTransientWindow!
        if event.ControlDown():
            self.CheckAllItems(False)

        pos = event.GetPosition()
        item = self.lcb1.HitTest(pos)
        state = self.lcb1.IsChecked(item) ^ 1
        if self.first_item_represents_all and self.lcb1.GetCount() > 1:
            if item == 0:
                self.CheckAllItems(state)
            else:
                self.lcb1.Check(item, state)
                first_item_state = (len(self.lcb1.GetCheckedItems()) ==
                    self.lcb1.GetCount() - int(state))
                self.lcb1.Check(0, first_item_state)
        else:
            self.lcb1.Check(item, state)
        event.Skip()

    def OnDismiss(self):
        # virtual method from wx.PopupTransientWindow
        if self.endfunc:
            self.endfunc(list(self.lcb1.GetCheckedItems()))

    def CheckAllItems(self, state=True):
        for i in range(self.lcb1.GetCount()):
            self.lcb1.Check(i, state)

if __name__ == '__main__' :
    pass











