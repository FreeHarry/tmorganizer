"""A dialog to edit meeting blockers."""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx
import wx.adv
from ablib.ui import theme
from ablib.ui.scaling import dlu
from wx.adv import BitmapComboBox, DatePickerCtrl

from tmorganizer import conf, ui
from tmorganizer.ui import imglib
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    import datetime

    from tmorganizer.ui.manager.blockermanager import BlockerManager
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel


# ============================================================================ #
# Dialog


class BlockerEditDialog(wx.Dialog):
    """Dialog to edit meeting type, date range and comment of blockers."""

    def __init__(
        self,
        parent: BlockerManager | SchedulePanel | wx.Frame,
        title: str,
        mtyp: int | str = 0,
        start: datetime.date | None = None,
        end: datetime.date | None = None,
        comment: str = "",
    ) -> None:
        """Fill the fields with the values the selected blockers share.

        A missing ``start`` or ``end`` means that they differ there; the dates
        are then disabled. The ``comment`` :data:`conf.JOKER` means differing
        comments.
        """
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            (450, 350),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.mtyp = mtyp
        self.start = start
        self.end = end
        self.comment = comment

        self.dates_enabled = None not in (start, end)

        # They are filled later
        self.mtypes: list[int | str] = []

        stbox1 = wx.StaticBox(self, -1, _("Meeting type and date range"))
        self.cmb1 = BitmapComboBox(stbox1, -1, "", style=wx.CB_READONLY)
        self.build_mtype_list()

        self.dpc1 = DatePickerCtrl(
            stbox1,
            -1,
            style=(
                wx.adv.DP_DROPDOWN
                if self.start
                else wx.adv.DP_DROPDOWN | wx.adv.DP_ALLOWNONE
            ),
        )
        self.dpc1.SetRange(
            ubase.conv_pydt2wxdt(conf.MIN_DATE),
            ubase.conv_pydt2wxdt(conf.MAX_DATE),
        )
        if self.start:
            self.dpc1.SetValue(ubase.conv_pydt2wxdt(self.start))
        else:
            self.dpc1.SetValue(wx.DefaultDateTime)  # GTK starts with today
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.start_date_changed)
        self.dpc1.Enable(self.dates_enabled)

        # The generic control gets mouse events on all platforms
        self.sbmp1 = wx.GenericStaticBitmap(
            stbox1, -1, imglib.bundle(r"arrow-rt-small")
        )
        self.sbmp1.Bind(wx.EVT_LEFT_DCLICK, self.duplicate_date)

        self.dpc2 = DatePickerCtrl(
            stbox1,
            -1,
            style=(
                wx.adv.DP_DROPDOWN
                if self.end
                else wx.adv.DP_DROPDOWN | wx.adv.DP_ALLOWNONE
            ),
        )
        self.dpc2.SetRange(
            ubase.conv_pydt2wxdt(conf.MIN_DATE),
            ubase.conv_pydt2wxdt(conf.MAX_DATE),
        )
        if self.end:
            self.dpc2.SetValue(ubase.conv_pydt2wxdt(self.end))
        else:
            self.dpc2.SetValue(wx.DefaultDateTime)  # GTK starts with today
        self.dpc2.Enable(self.dates_enabled)

        stbox2 = wx.StaticBox(self, -1, _("Comment"))
        self.tc2 = wx.TextCtrl(
            stbox2,
            -1,
            self.comment,
            size=dlu(self, (150, 40)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        if self.comment == conf.JOKER:
            theme.set_bg(self.tc2, "BG_COLOR_MULTI_VALUES")

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.dpc1, 1, wx.EXPAND | wx.RIGHT, 10)
        sizer2.Add(self.sbmp1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        sizer2.Add(self.dpc2, 1, wx.EXPAND | wx.RIGHT, 0)

        sizer3 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.BOTTOM, 2)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 0)

        sizer4 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        sizer4.Add(self.tc2, 1, wx.EXPAND | wx.ALL, 0)

        sizer5 = wx.BoxSizer(wx.VERTICAL)
        sizer5.Add(sizer3, 0, wx.EXPAND | wx.TOP, 0)
        sizer5.Add(sizer4, 1, wx.EXPAND | wx.TOP, 5)

        sizer6 = wx.BoxSizer(wx.HORIZONTAL)
        sizer6.Add(self.btn_ok, 0, wx.EXPAND | wx.ALL, 5)
        sizer6.Add(self.btn_close, 0, wx.EXPAND | wx.ALL, 5)

        sizer7 = wx.BoxSizer(wx.VERTICAL)
        sizer7.Add(sizer5, 1, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(sizer6, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer7)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def start_date_changed(self, evt: wx.adv.DateEvent) -> None:
        """Move the end date up to a later start date."""
        value1 = self.dpc1.GetValue()
        value2 = self.dpc2.GetValue()
        if value1.IsValid() and value2.IsValid() and value1.IsLaterThan(value2):
            self.dpc2.SetValue(value1)
        evt.Skip()

    def duplicate_date(self, evt: wx.MouseEvent) -> None:
        """Copy the start date to the end date."""
        wxdt1 = self.dpc1.GetValue()
        if wxdt1.IsValid() and self.dpc2.IsEnabled():
            self.dpc2.SetValue(wxdt1)
        evt.Skip()

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def build_mtype_list(self) -> None:
        """Fill the meeting type box and select the current type."""
        curtyp = self.mtyp
        defaults = conf.MEETING_TYPES
        self.mtypes = [0, *sorted(defaults)]
        self.mtypes.extend(sorted(conf.get_active_project().mmodels.models))
        if curtyp not in self.mtypes:
            self.mtypes.append(curtyp)

        sel = self.mtypes.index(curtyp)
        items = [str(defaults.get(t, t) or _("All")) for t in self.mtypes]

        bmp = imglib.bundle(r"mnode")
        ubase.set_combo_box_items(self.cmb1, items, sel, bmp)

    def disable_mtyp_and_dates_edit(self) -> None:
        """Allow only editing the comment."""
        self.cmb1.Enable(False)
        self.dpc1.Enable(False)
        self.dpc2.Enable(False)

    # ========== #

    def get_mtyp(self) -> int | str:
        return self.mtypes[self.cmb1.GetSelection()]

    def get_start_date(self) -> datetime.date | None:
        """Return the start date, or `None` if unset."""
        wxdt1 = self.dpc1.GetValue()
        if not wxdt1.IsValid():
            return None
        return ubase.conv_wxdt2pydt(wxdt1).date()

    def get_end_date(self) -> datetime.date | None:
        """Return the end date, or `None` if unset."""
        wxdt2 = self.dpc2.GetValue()
        if not wxdt2.IsValid():
            return None
        return ubase.conv_wxdt2pydt(wxdt2).date()

    def get_comment(self) -> str:
        return self.tc2.GetValue().strip()
