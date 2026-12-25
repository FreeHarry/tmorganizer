"""A check list as panel, dialog and popup window."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import wx
from ablib.ui.checklist import CheckList
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.ui import imglib

if TYPE_CHECKING:
    from collections.abc import Callable


# ============================================================================ #
# Check panel, dialog and popup


class CheckPanel(wx.Panel):
    """Check list with a button to check or uncheck all."""

    def __init__(
        self, parent: CheckDialog | CheckPopup, choices: list[str] | None = None
    ) -> None:
        if choices is None:
            choices = []
        super().__init__(parent, -1)

        self.parent = parent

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

    # ========== #

    def list_box_left_up(self, evt: wx.MouseEvent) -> None:
        """Toggle all items with Ctrl+click."""
        if evt.ControlDown():
            self.check_all()
        evt.Skip()

    def check_all(self, evt: wx.CommandEvent | None = None) -> None:
        """Check all items, or uncheck them if all are checked."""
        total = self.lcb1.get_count()
        checked = len(self.get_selection())
        item_state = checked < total
        for item_id in range(total):
            self.lcb1.check(item_id, item_state)

    # ========== #

    def set_selection(self, items: list[int]) -> None:
        self.lcb1.set_checked_items(items)

    def get_selection(self) -> list[int]:
        return list(self.lcb1.get_checked_items())


class CheckDialog(wx.Dialog):
    """Dialog with a check list."""

    def __init__(
        self,
        parent: wx.Window,
        title: str,
        choices: list[str] | None = None,
        size: tuple[int, int] = (125, 105),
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

        self.check_panel = CheckPanel(self, choices)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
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

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt: wx.Event, returnid: int | None = None) -> None:
        conf.opt["dimensions"].save_dim(self)
        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def set_selection(self, items: list[int]) -> None:
        self.check_panel.set_selection(items)

    def get_selection(self) -> list[int]:
        return self.check_panel.get_selection()


class CheckPopup(wx.PopupTransientWindow):
    """Popup with a check list."""

    def __init__(
        self,
        parent: wx.Window,
        choices: list[str] | None = None,
        endfunc: Callable[[list[int]], None] | None = None,
    ) -> None:
        """Set ``endfunc``, called with the checked items at closing."""
        if choices is None:
            choices = []
        super().__init__(parent, flags=wx.NO_BORDER | wx.PU_CONTAINS_CONTROLS)

        self.parent = parent

        self.endfunc = endfunc

        self.check_panel = CheckPanel(self, choices)

        # Other events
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

    @override
    def OnDismiss(self) -> None:
        """Pass the checked items to the end function."""
        if self.endfunc:
            self.endfunc(self.check_panel.get_selection())

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Close with Return or Escape."""
        key = evt.GetKeyCode()
        if key == wx.WXK_RETURN or key == wx.WXK_ESCAPE:
            self.Dismiss()
        evt.Skip()

    # ========== #

    def set_selection(self, items: list[int]) -> None:
        self.check_panel.set_selection(items)
