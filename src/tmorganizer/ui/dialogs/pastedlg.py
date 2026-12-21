"""A dialog to paste copied, cut or new nodes in the schedule tree."""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx

from tmorganizer import ui
from tmorganizer.core import units
from tmorganizer.ui import imglib

if TYPE_CHECKING:
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel


# ============================================================================ #
# Dialog


class PasteDialog(wx.Dialog):
    """Dialog to choose where to paste: before, in or after the node.

    With ``do_add``, it also asks for title, amount and type of new nodes.
    """

    def __init__(
        self,
        parent: SchedulePanel,
        title: str,
        message: str,
        do_add: bool = False,
        pos: wx.Point = wx.DefaultPosition,
        style: int = wx.DEFAULT_DIALOG_STYLE,
    ) -> None:
        super().__init__(parent, -1, title, pos, (-1, -1), style=style)
        self.SetIcon(ui.get_main_frame().GetIcon())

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
        self.sc1.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc1.GetSizeFromTextSize(
                    self.sc1.GetTextExtent("0" * 3).width
                ).width,
                -1,
            )
        )
        self.sc1.SetToolTip(_("Amount of nodes"))

        ntypes = [_("Folder node"), _("Assignment node")]
        self.cmb1 = wx.ComboBox(
            self, -1, "", size=(-1, -1), choices=ntypes, style=wx.CB_READONLY
        )
        self.cmb1.SetSelection(1)

        bmp = imglib.bundle(r"insert-before")
        self.b1_before = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_before.SetToolTip(_("<before>"))
        self.b1_before.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1_before)

        bmp = imglib.bundle(r"insert-in")
        self.b1_in = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_in.SetToolTip(_("<in>"))
        self.b1_in.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1_in)

        bmp = imglib.bundle(r"insert-after")
        self.b1_after = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_after.SetToolTip(_("<after>"))
        self.b1_after.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1_after)

        # Events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_CHAR_HOOK, self.keystroke_all)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.sc1, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 0)
        sizer.ShowItems(do_add)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.b1_before, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer2.Add(self.b1_in, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer2.Add(self.b1_after, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(sizer, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer3.Add(sizer2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer4 = wx.GridBagSizer(2, 2)
        if do_add:
            sizer4.Add(
                self.st1,
                (0, 0),
                flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT,
                border=3,
            )
            sizer4.Add(self.tc1, (0, 1), flag=wx.EXPAND)
        sizer4.Add(
            self.st2,
            (int(do_add), 0),
            flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT,
            border=3,
        )
        sizer4.Add(sizer3, (int(do_add), 1), flag=wx.EXPAND)

        sizer5 = wx.BoxSizer(wx.VERTICAL)
        sizer5.Add(sizer4, 1, wx.EXPAND | wx.ALL, 5)

        self.SetEscapeId(wx.ID_NONE)
        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer5)
        self.Layout()

        self.cmb1.SetFocus()

    # ========== #

    def keystroke_all(self, evt: wx.KeyEvent) -> None:
        """Cancel with Escape."""
        key = evt.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            evt.SetId(wx.ID_CANCEL)
            self.close_window(evt)
        evt.Skip()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close with the paste mode of the pressed button."""
        if not self.get_title():
            return
        but = evt.GetEventObject()
        if but == self.b1_before:
            self.pmode_selection = 0
        elif but == self.b1_in:
            self.pmode_selection = 1
        elif but == self.b1_after:
            self.pmode_selection = 2

        evt.SetId(wx.ID_OK)
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def get_amount(self) -> int:
        return int(self.sc1.GetValue())

    def get_ntyp(self) -> type[units.FNode] | type[units.JNode] | None:
        """Return the class of the new nodes."""
        sel = self.cmb1.GetSelection()
        if sel == 0:
            return units.FNode
        elif sel == 1:
            return units.JNode
        return None

    def get_pmode(self) -> int:
        """Return the paste mode: 0 before, 1 in, 2 after."""
        return self.pmode_selection

    def get_title(self) -> str:
        return self.tc1.GetValue().strip()
