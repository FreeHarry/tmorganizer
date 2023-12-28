# ============================================================================ #
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
# ============================================================================ #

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
        self.lcb1.Bind(wx.EVT_LEFT_UP, self.list_box_left_up)
        self.lcb1.SetFocus()

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.lcb1, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(sizer)

    def list_box_left_up(self, evt):
        if evt.ControlDown():
            self.check_all_items(False)
        evt.Skip()

    def check_all_items(self, state=True):
        for i in range(self.lcb1.GetCount()):
            self.lcb1.Check(i, state)

    # ========== #

    def set_selection(self, items):
        if self.add_multi_item:
            self.lcb1.SetCheckedItems([i + 1 for i in items])
            state = len(self.lcb1.GetCheckedItems()) == self.lcb1.GetCount() - 1
            self.lcb1.Check(0, state)
        else:
            self.lcb1.SetCheckedItems(items)

    def get_selection(self):
        items = list(self.lcb1.GetCheckedItems())
        if self.add_multi_item:
            if self.lcb1.IsChecked(0):
                items.pop(0)
            return [i - 1 for i in items]
        else:
            return items


class CheckDialog(wx.Dialog):
    def __init__(
        self, parent, title, choices=[], add_multi_item=False, size=(250, 250)
    ):
        super().__init__(
            parent,
            -1,
            title,
            pos=(-1, -1),
            size=size,
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent

        # Create widgets
        self.check_panel = CheckPanel(self, choices, add_multi_item)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.check_panel, 1, wx.EXPAND | wx.ALL, 5)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.btn_ok, 0, wx.ALL, 5)
        sizer2.Add(self.btn_close, 0, wx.ALL, 5)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 1, wx.EXPAND | wx.ALL, 0)
        sizer3.Add(sizer2, 0, wx.ALIGN_RIGHT | wx.ALL, 0)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer3)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    def commit(self, evt):
        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt, returnid=None):
        # Save last pos, size
        conf.opt["dimensions"].save_dim(self)
        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    def set_selection(self, items):
        self.check_panel.set_selection(items)

    def get_selection(self):
        return self.check_panel.get_selection()


class CheckPopup(wx.PopupTransientWindow):
    def __init__(self, parent, choices=[], endfunc=None, add_multi_item=False):
        super().__init__(parent, flags=wx.NO_BORDER | wx.PU_CONTAINS_CONTROLS)

        self.parent = parent

        # A given funtion, taking one arg (a list of current selections). it
        # will be called at closing the popup window.
        self.endfunc = endfunc

        # Create widgets
        self.check_panel = CheckPanel(self, choices, add_multi_item)

        # Another events
        self.Bind(wx.EVT_KEY_UP, self.key_stroke)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.check_panel, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 1)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        self.Layout()

    # ========== #

    def OnDismiss(self):
        """Overwrites original wx-method from wx.PopupTransientWindow"""
        if self.endfunc:
            self.endfunc(self.check_panel.get_selection())

    # ========== #

    def key_stroke(self, evt):
        # Do updating after releasing ctrl-key
        key = evt.GetKeyCode()
        if key == wx.WXK_RETURN:
            self.Dismiss()
        elif key == wx.WXK_ESCAPE:
            self.Dismiss()
        evt.Skip()

    def set_selection(self, items):
        self.check_panel.set_selection(items)
