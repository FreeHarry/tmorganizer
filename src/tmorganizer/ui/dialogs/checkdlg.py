# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Contains an checklistbox panel, dialog and popup window."""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx
from ablib.ui.checklist import CheckList
from ablib.ui.scaling import dlu

from tmorganizer import conf, imglib, ui

if TYPE_CHECKING:
    from collections.abc import Callable


class CheckPanel(wx.Panel):
    def __init__(
        self, parent: CheckDialog | CheckPopup, choices: list | None = None
    ) -> None:
        if choices is None:
            choices = []
        super().__init__(parent, -1)

        self.parent = parent

        # Create widgets
        self.lcb1 = CheckList(self, -1, choices=choices)
        self.lcb1.get_item_window().Bind(wx.EVT_LEFT_UP, self.list_box_left_up)
        self.lcb1.SetFocus()

        bmp = imglib.bundle(r"box-check-all")
        self.checkall = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.checkall.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.check_all, self.checkall)

        self.st1 = wx.StaticText(self, -1, _("Select/deselect all"))

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.checkall, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.TOP, 2)

        sizer1 = wx.BoxSizer(wx.VERTICAL)
        sizer1.Add(self.lcb1, 1, wx.EXPAND | wx.ALL, 0)
        sizer1.Add(sizer, 0, wx.EXPAND | wx.TOP, 2)

        self.SetSizer(sizer1)

    def list_box_left_up(self, evt: wx.MouseEvent) -> None:
        if evt.ControlDown():
            self.check_all()
        evt.Skip()

    def check_all(self, evt: wx.CommandEvent | None = None) -> None:
        total = self.lcb1.GetCount()
        checked = len(self.get_selection())
        item_state = checked < total
        for item_id in range(total):
            self.lcb1.Check(item_id, item_state)

    # ========== #

    def set_selection(self, items: list) -> None:
        self.lcb1.SetCheckedItems(items)

    def get_selection(self) -> list:
        return list(self.lcb1.GetCheckedItems())


class CheckDialog(wx.Dialog):
    def __init__(
        self,
        parent: wx.Window,
        title: str,
        choices: list | None = None,
        size: tuple = (125, 105),
    ) -> None:
        if choices is None:
            choices = []
        super().__init__(
            parent,
            -1,
            title,
            pos=(-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetSize(dlu(self, size))
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent

        # Create widgets
        self.check_panel = CheckPanel(self, choices)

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

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt: wx.Event, returnid: int | None = None) -> None:
        # Save last pos, size
        conf.opt["dimensions"].save_dim(self)
        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    def set_selection(self, items: list) -> None:
        self.check_panel.set_selection(items)

    def get_selection(self) -> list:
        return self.check_panel.get_selection()


class CheckPopup(wx.PopupTransientWindow):
    def __init__(
        self,
        parent: wx.Window,
        choices: list | None = None,
        endfunc: Callable[[list], None] | None = None,
    ) -> None:
        if choices is None:
            choices = []
        super().__init__(parent, flags=wx.NO_BORDER | wx.PU_CONTAINS_CONTROLS)

        self.parent = parent

        # A given function, taking one arg (a list of current selections). it
        # will be called at closing the popup window.
        self.endfunc = endfunc

        # Create widgets
        self.check_panel = CheckPanel(self, choices)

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

    def OnDismiss(self) -> None:
        """Overwrites original wx-method from wx.PopupTransientWindow."""
        if self.endfunc:
            self.endfunc(self.check_panel.get_selection())

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        # Do updating after releasing ctrl-key
        key = evt.GetKeyCode()
        if key == wx.WXK_RETURN or key == wx.WXK_ESCAPE:
            self.Dismiss()
        evt.Skip()

    def set_selection(self, items: list) -> None:
        self.check_panel.set_selection(items)
