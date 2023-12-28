#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Contains an checklistbox panel, dialog and popup window.
"""

import wx

from tmorganizer import conf


class CheckPanel(wx.Panel):
    def __init__(self, parent, choices=[], add_multi_item=False):
        super().__init__(parent, -1)

        self.parent = parent
        self.add_multi_item = add_multi_item
        if self.add_multi_item:
            choices = [_("All")] + choices

        # Create widgets
        self.lcb1 = wx.CheckListBox(self, -1, choices=choices)
        self.lcb1.Bind(wx.EVT_LEFT_UP, self.OnCheckListBox)
        self.lcb1.SetFocus()

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.lcb1, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(sizer)

    def OnCheckListBox(self, event):
        # Work with wx.evt_left_up and event.hittest() because default
        # check/uncheck doesn't work with a wx.PopupTransientWindow.
        if event.ControlDown():
            self.CheckAllItems(False)

        pos = event.GetPosition()
        item = self.lcb1.HitTest(pos)
        state = self.lcb1.IsChecked(item)
        if isinstance(self.parent, wx.PopupTransientWindow):
            # Invert the state if window is wx.PopupTransientWindow because it
            # catches mouse events and prevent the default checking behavior.
            state = state ^ 1

        if self.add_multi_item and self.lcb1.GetCount() > 1:
            if item == 0:
                self.CheckAllItems(state)
            else:
                self.lcb1.Check(item, state)
                multi_item_state = (len(self.lcb1.GetCheckedItems()) ==
                                    self.lcb1.GetCount() - int(state))
                self.lcb1.Check(0, multi_item_state)
        else:
            self.lcb1.Check(item, state)
        event.Skip()

    def CheckAllItems(self, state=True):
        for i in range(self.lcb1.GetCount()):
            self.lcb1.Check(i, state)

    #==========#

    def SetSelection(self, items):
        if self.add_multi_item:
            self.lcb1.SetCheckedItems([i+1 for i in items])
            state = (len(self.lcb1.GetCheckedItems()) ==
                     self.lcb1.GetCount() - 1)
            self.lcb1.Check(0, state)
        else:
            self.lcb1.SetCheckedItems(items)

    def GetSelection(self):
        items = list(self.lcb1.GetCheckedItems())
        if self.add_multi_item:
            if self.lcb1.IsChecked(0):
                items.pop(0)
            return [i-1 for i in items]
        else:
            return items


class CheckDialog(wx.Dialog):
    def __init__(self, parent, title, choices=[], add_multi_item=False,
                 size=(250, 250)):
        super().__init__(parent, -1, title, pos=(-1, -1), size=size,
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent

        # Create widgets
        self.check_panel = CheckPanel(self, choices, add_multi_item)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        boxsizer = wx.BoxSizer(wx.VERTICAL)
        boxsizer.Add(self.check_panel, 1, wx.EXPAND | wx.ALL, 5)

        btnsizer = wx.BoxSizer(wx.HORIZONTAL)
        btnsizer.Add(self.buttonOk, 0, wx.ALIGN_RIGHT | wx.ALL, 5)
        btnsizer.Add(self.buttonClose, 0, wx.ALIGN_RIGHT | wx.ALL, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(boxsizer, 1, wx.EXPAND | wx.ALL, 0)
        sizer.Add(btnsizer, 0, wx.ALIGN_RIGHT | wx.ALL, 0)

        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        # Save last pos, size
        conf.opt["dimensions"].save_dim(self)
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

    def SetSelection(self, items):
        self.check_panel.SetSelection(items)

    def GetSelection(self):
        return self.check_panel.GetSelection()


class CheckPopup(wx.PopupTransientWindow):
    def __init__(self, parent, choices=[], endfunc=None, add_multi_item=False):
        super().__init__(parent, flags=wx.SIMPLE_BORDER)

        self.parent = parent

        # A given funtion, taking one arg (a list of current selections). it
        # will be called at closing the popup window.
        self.endfunc = endfunc

        # Create widgets
        self.check_panel = CheckPanel(self, choices, add_multi_item)

        # Another events
        self.Bind(wx.EVT_KEY_UP, self.OnKey)

        # Sizer
        boxsizer = wx.BoxSizer(wx.VERTICAL)
        boxsizer.Add(self.check_panel, 1, wx.EXPAND | wx.ALL, 0)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(boxsizer, 0, wx.EXPAND | wx.ALL, 1)

        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.Layout()
        self.Fit()

    #==========#

    def OnKey(self, event):
        # Do updating after releasing ctrl-key
        key = event.GetKeyCode()
        if key == wx.WXK_RETURN:
            self.Dismiss()
        elif key == wx.WXK_ESCAPE:
            self.Dismiss()
        event.Skip()

    def OnDismiss(self):
        # Virtual method from wx.popuptransientwindow
        if self.endfunc:
            self.endfunc(self.check_panel.GetSelection())

    def SetSelection(self, items):
        self.check_panel.SetSelection(items)
