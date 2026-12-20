# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Shows a rename dialog for various types of data."""

from collections.abc import Callable

import wx
from ablib.ui.scaling import dlu

from tmorganizer import ui


class NameDialog(wx.Dialog):
    def __init__(
        self,
        parent: wx.Window,
        title: str,
        value: str = "",
        msg: str = "",
        checkbox: str = "",
        pos: tuple = (-1, -1),
        size: tuple = (-1, -1),
    ) -> None:
        super().__init__(
            parent, -1, title, pos, size, style=wx.DEFAULT_DIALOG_STYLE
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.allow_empty_value = False
        self.name_collision_func: Callable[[str], bool] | None = None

        # Widgets
        stbox1 = wx.StaticBox(self, -1, "")

        self.st1 = wx.StaticText(stbox1, -1, _("Name:"))
        self.tc1 = wx.TextCtrl(
            stbox1, -1, value, size=dlu(self, (125, -1)), style=wx.TE_RICH2
        )
        self.cb1 = wx.CheckBox(stbox1, -1, checkbox)
        self.cb1.Show(bool(checkbox))
        self.st2 = wx.StaticText(
            stbox1, -1, msg, style=wx.ALIGN_CENTRE_HORIZONTAL
        )

        # Events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b2)

        # Sizing
        sizer = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)
        sizer.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL)
        sizer.Add(self.tc1, 1, wx.EXPAND)
        sizer.Add(wx.Size(-1, -1), 0, wx.EXPAND)
        sizer.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL)

        sizer2 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(self.st2, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 2)
        sizer3.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer3.ShowItems(bool(msg))

        sizer4 = wx.BoxSizer(wx.HORIZONTAL)
        sizer4.Add(self.b1, 1, wx.EXPAND | wx.ALL, 5)
        sizer4.Add(self.b2, 1, wx.EXPAND | wx.ALL, 5)

        sizer5 = wx.BoxSizer(wx.VERTICAL)
        sizer5.Add(sizer2, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 2)
        sizer5.Add(sizer3, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.ALL, 2)
        sizer5.Add(sizer4, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer5)
        self.Layout()

        self.CenterOnParent()

    # ========== #

    def set_allow_empty_value(self, state: bool = True) -> None:
        self.allow_empty_value = state

    def set_name_collision_func(
        self, func: Callable[[str], bool] | None = None
    ) -> None:
        # The functions takes the new name as parameter and returns 'True' for a
        # name collision.
        self.name_collision_func = func

    def get_value(self) -> str:
        return self.tc1.GetValue().strip()

    def get_check_box1_value(self) -> bool:
        return self.cb1.GetValue()

    def commit(self, evt: wx.CommandEvent) -> None:
        newname = self.get_value()
        if (not self.allow_empty_value and not newname) or (
            self.name_collision_func and self.name_collision_func(newname)
        ):
            return
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()
