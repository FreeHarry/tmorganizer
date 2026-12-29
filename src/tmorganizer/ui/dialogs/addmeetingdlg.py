"""A dialog to add meetings from a model in a date pattern."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, cast

import wx
import wx.adv
from ablib.ui import theme
from wx.adv import BitmapComboBox, DatePickerCtrl, TimePickerCtrl

from tmorganizer import conf, ui
from tmorganizer.core import mmodelfile, units
from tmorganizer.ui import imglib
from tmorganizer.ui.dialogs import checkdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel


# ============================================================================ #
# Dialog


class AddMeetingDialog(wx.Dialog):
    """Dialog to add meetings from a model in a weekly or monthly pattern."""

    def __init__(
        self,
        parent: SchedulePanel,
        pydt_start: datetime.datetime | None = None,
        pydt_end: datetime.datetime | None = None,
    ) -> None:
        """Set the first and last date; both default to today."""
        super().__init__(
            parent,
            -1,
            _("Add new meetings"),
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.is_modify = False

        today = datetime.datetime.today()
        if not pydt_start:
            pydt_start = today
        else:
            pydt_start = pydt_start.replace(
                hour=today.hour, minute=today.minute, second=today.second
            )
        wxdt_start = ubase.conv_pydt2wxdt(pydt_start)

        if not pydt_end:
            pydt_end = today
        else:
            pydt_end = pydt_end.replace(
                hour=today.hour, minute=today.minute, second=today.second
            )
        wxdt_end = ubase.conv_pydt2wxdt(pydt_end)

        # Build buffer for currently selected weeks (month mode) and days
        self.cur_mweeks = [0]
        self.cur_wdays = [pydt_start.weekday()]

        # Offer those of the project first
        mmodels = conf.get_active_project().mmodels.models
        self.default_mmodels = {
            name: mnode
            for name, mnode in mmodelfile.get_default_mmodels().items()
            if name not in mmodels
        }

        stbox1 = wx.StaticBox(self, -1, _("Model"))
        theme.set_fg(stbox1, "FG_COLOR_TITLE")

        self.cmb1 = BitmapComboBox(stbox1, -1, "")
        bmp = imglib.bundle(r"mnode")
        for name in (*sorted(mmodels), *self.default_mmodels):
            self.cmb1.Append(name, bmp)
        self.cmb1.SetSelection(0)

        #
        stbox2 = wx.StaticBox(self, -1, _("Start"))
        theme.set_fg(stbox2, "FG_COLOR_TITLE")

        self.st1 = wx.StaticText(stbox2, -1, "")
        self.st1.SetMinSize(
            (max(self.st1.GetTextExtent(d)[0] for d in conf.DAYABBR), -1)
        )
        self.dpc1 = DatePickerCtrl(
            stbox2, -1, wxdt_start, style=wx.adv.DP_DROPDOWN
        )
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.update_summary)

        self.timectrl = TimePickerCtrl(
            stbox2, size=(-1, -1), style=wx.adv.TP_DEFAULT
        )
        self.timectrl.SetTime(pydt_start.hour, pydt_start.minute, 0)
        self.Bind(wx.adv.EVT_TIME_CHANGED, self.update_summary, self.timectrl)

        #
        stbox3 = wx.StaticBox(self, -1, _("Pattern"))
        theme.set_fg(stbox3, "FG_COLOR_TITLE")

        self.st2 = wx.StaticText(stbox3, -1, _("Every"))

        items = [str(n) for n in range(1, 31)]
        self.cmb2 = wx.ComboBox(
            stbox3,
            -1,
            items[0],
            choices=items,
            size=(-1, -1),
            style=wx.CB_READONLY,
        )
        self.cmb2.Bind(wx.EVT_COMBOBOX, self.combo_box)

        items = [_("Weeks"), _("Months")]
        self.cmb3 = wx.ComboBox(
            stbox3,
            -1,
            items[0],
            choices=items,
            size=(-1, -1),
            style=wx.CB_READONLY,
        )
        self.cmb3.Bind(wx.EVT_COMBOBOX, self.combo_box)

        self.st3 = wx.StaticText(stbox3, -1, _("at"))

        self.btn_mweeks = wx.Button(stbox3, -1, "", style=wx.BU_EXACTFIT)
        self.Bind(wx.EVT_BUTTON, self.button_mweeks, self.btn_mweeks)

        self.btn_wdays = wx.Button(stbox3, -1, "", style=wx.BU_EXACTFIT)
        self.Bind(wx.EVT_BUTTON, self.button_wdays, self.btn_wdays)

        #
        stbox4 = wx.StaticBox(self, -1, _("End"))
        theme.set_fg(stbox4, "FG_COLOR_TITLE")

        self.cb1 = wx.CheckBox(stbox4, -1, _("After"))
        self.cb1.Bind(wx.EVT_CHECKBOX, self.check_box)
        self.cb1.SetValue(pydt_start == pydt_end)
        self.sc2 = wx.SpinCtrl(stbox4, -1, "1")
        self.sc2.SetRange(0, 999)
        self.sc2.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc2.GetSizeFromTextSize(
                    self.sc2.GetTextExtent("0" * 3).width
                ).width,
                -1,
            )
        )
        self.sc2.Bind(wx.EVT_SPINCTRL, self.update_summary)

        self.st4 = wx.StaticText(stbox4, -1, _("meetings"))

        self.cb2 = wx.CheckBox(stbox4, -1, "")
        self.cb2.Bind(wx.EVT_CHECKBOX, self.check_box)
        self.cb2.SetValue(pydt_start != pydt_end)
        self.st5 = wx.StaticText(stbox4, -1, "", style=wx.ALIGN_RIGHT)
        self.st5.SetMinSize(
            (max(self.st5.GetTextExtent(d)[0] for d in conf.DAYABBR), -1)
        )
        self.dpc2 = DatePickerCtrl(
            stbox4, -1, wxdt_end, style=wx.adv.DP_DROPDOWN
        )
        self.dpc2.Bind(wx.adv.EVT_DATE_CHANGED, self.update_summary)

        stbox5 = wx.StaticBox(self, -1, _("Summary"))
        theme.set_fg(stbox5, "FG_COLOR_TITLE")

        self.st6 = wx.StaticText(stbox5, -1, "")
        theme.set_fg(self.st6, "FG_COLOR_IMPORTANT")

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        sizer2.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer2.Add(self.dpc1, 0, wx.EXPAND | wx.RIGHT, 15)
        sizer2.Add(self.timectrl, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer3 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        sizer3.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer3.Add(self.cmb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer3.Add(self.cmb3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer3.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer3.Add(self.btn_mweeks, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer3.Add(self.btn_wdays, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer4 = wx.StaticBoxSizer(stbox4, wx.HORIZONTAL)
        sizer4.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        sizer4.Add(self.sc2, 0, wx.EXPAND | wx.RIGHT, 5)
        sizer4.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        sizer4.Add(
            wx.StaticLine(stbox4, style=wx.LI_VERTICAL),
            0,
            wx.EXPAND | wx.RIGHT | wx.LEFT,
            15,
        )
        sizer4.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer4.Add(self.st5, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer4.Add(self.dpc2, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer5 = wx.StaticBoxSizer(stbox5, wx.HORIZONTAL)
        sizer5.Add(self.st6, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer6 = wx.BoxSizer(wx.VERTICAL)
        sizer6.Add(sizer, 0, wx.EXPAND | wx.ALL, 3)
        sizer6.Add(sizer2, 0, wx.EXPAND | wx.ALL, 3)
        sizer6.Add(sizer3, 0, wx.EXPAND | wx.ALL, 3)
        sizer6.Add(sizer4, 0, wx.EXPAND | wx.ALL, 3)
        sizer6.Add(sizer5, 0, wx.EXPAND | wx.ALL, 3)

        sizer7 = wx.BoxSizer(wx.HORIZONTAL)
        sizer7.Add(self.btn_ok, 1, wx.EXPAND | wx.ALL, 3)
        sizer7.Add(self.btn_close, 1, wx.EXPAND | wx.ALL, 3)

        sizer8 = wx.BoxSizer(wx.VERTICAL)
        sizer8.Add(sizer6, 1, wx.EXPAND | wx.ALL, 2)
        sizer8.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer8.Add(sizer7, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.sizer4 = sizer4

        self.update_buttons()
        self.check_box(None, self.cb1)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer8)
        self.Layout()

        self.CenterOnParent()

    # ========== #

    def check_box(
        self, evt: wx.CommandEvent | None, win: wx.CheckBox | None = None
    ) -> None:
        """Switch the end mode between a count and a date."""
        if win is None:
            if evt is None:
                return
            win = cast("wx.CheckBox", evt.GetEventObject())
        state = win.GetValue()

        if win == self.cb1:
            self.cb1.SetValue(state)
            self.sc2.Enable(state)
            self.cb2.SetValue(not state)
            self.st5.Enable(not state)
            self.dpc2.Enable(not state)
        elif win == self.cb2:
            self.cb1.SetValue(not state)
            self.sc2.Enable(not state)
            self.cb2.SetValue(state)
            self.st5.Enable(state)
            self.dpc2.Enable(state)

        self.update_summary(None)
        if evt:
            evt.Skip()

    def combo_box(self, evt: wx.CommandEvent) -> None:
        """Update buttons and summary after a pattern change."""
        win = evt.GetEventObject()
        if win == self.cmb3:
            self.update_buttons()
        self.update_summary(None)
        evt.Skip()

    def button_mweeks(self, evt: wx.CommandEvent) -> None:
        """Let the user choose the weeks of the month."""
        btn = cast("wx.Window", evt.GetEventObject())

        # Define execution function after closing the popup window
        def _endfunc(sel: list[int]) -> None:
            if sel != self.cur_mweeks:
                self.cur_mweeks = sel
                self.update_buttons()
                self.update_summary(None)

        items = [f"{i}." for i in range(1, 5)] + [_("Last")]

        pos, size = btn.ClientToScreen((0, 0)), btn.GetSize()
        win = checkdlg.CheckPopup(self, items, endfunc=_endfunc)
        win.set_selection(self.cur_mweeks)
        win.Position(pos, (0, size.height))
        win.Popup()

    def button_wdays(self, evt: wx.CommandEvent) -> None:
        """Let the user choose the weekdays."""
        btn = cast("wx.Window", evt.GetEventObject())

        # Define execution function after closing the popup window
        def _endfunc(sel: list[int]) -> None:
            if sel != self.cur_wdays:
                self.cur_wdays = sel
                self.update_buttons()
                self.update_summary(None)

        items = conf.DAYNAMES

        pos, size = btn.ClientToScreen((0, 0)), btn.GetSize()
        win = checkdlg.CheckPopup(self, items, endfunc=_endfunc)
        win.set_selection(self.cur_wdays)
        win.Position(pos, (0, size.height))
        win.Popup()

    def update_summary(
        self, evt: wx.SpinEvent | wx.adv.DateEvent | None
    ) -> None:
        """Show the number and range of the resulting meetings."""
        dates = self.get_dates()
        if not dates:
            summary = _("0 meetings")
        else:
            timestr = ubase.uts(self.timectrl.GetValue(), "%H:%M")
            date1 = ubase.uts(dates[0], "%a,%x")
            date2 = ubase.uts(dates[-1], "%a,%x")
            msg = ngettext(
                "{num} meeting at {time} on {date1}",
                "{num} meetings at {time} between {date1} and {date2}",
                len(dates),
            )
            summary = msg.format(
                num=len(dates), time=timestr, date1=date1, date2=date2
            )

        self.st1.SetLabel(ubase.uts(self.get_start(), "%a"))
        self.st5.SetLabel(ubase.uts(self.get_end(), "%a"))
        self.st6.SetLabel(summary)
        self.st6.Wrap(self.sizer4.GetSize().width - 10)

        self.Fit()
        evt and evt.Skip()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close with OK if a named model gives dates; add a new model."""
        name, mmodel = self.get_mmodel_item()
        if not name or not mmodel:
            msg = _("Meeting model has no name.")
            msgdlg = wx.MessageDialog(
                self,
                msg,
                _("Information"),
                wx.OK | wx.ICON_INFORMATION,
            )
            msgdlg.ShowModal()
            return

        dates = self.get_dates()
        if not dates:
            msg = _("Current configuration produces no dates!")
            dlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
            )
            dlg.ShowModal()
            return

        # Add a new or a default meeting model to the project.
        project = conf.get_active_project()
        if name not in project.mmodels.models:
            project.mmodels.models[name] = mmodel
            project.properties["categories"].add_atypes(mmodel)
            self.is_modify = True  # mark modification

        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt: wx.Event, returnid: int | None = None) -> None:
        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def update_buttons(self) -> None:
        """Show the chosen weeks and weekdays on the buttons."""
        mode = self.get_interval_mode()
        self.btn_mweeks.Show(bool(mode))  # show only if month-mode is ON

        if mode:
            mweeks = self.get_month_weeks()
            items = []
            for w in mweeks:
                w += 1
                if w == 5:
                    items.append(_("Last"))
                else:
                    items.append(f"{w}.")
            self.btn_mweeks.SetLabel("|".join(items) or _("None"))

        wdays = self.get_week_days()
        if len(wdays) > 1:
            items = [conf.DAYABBR[d] for d in wdays]
            self.btn_wdays.SetLabel("|".join(items) or _("None"))
        else:
            items = [conf.DAYNAMES[d] for d in wdays]
            self.btn_wdays.SetLabel("|".join(items) or _("None"))

        self.Layout()

    def get_mmodel_item(
        self,
    ) -> tuple[str, units.MNode] | tuple[None, None]:
        """Return (name, model); a new name gets an empty model."""
        name = self.cmb1.GetValue()
        if not name:
            item = (None, None)
        elif name in self.default_mmodels:
            item = (name, self.default_mmodels[name])
        elif name in conf.get_active_project().mmodels.models:
            item = (name, conf.get_active_project().mmodels.models[name])
        else:
            mnode = units.MNode()
            mnode.mtyp = name
            item = (name, mnode)
        return item

    def get_start(self) -> datetime.datetime:
        """Return the start date with the chosen time."""
        h, m = self.get_hm_tuple()
        wxdt1 = self.dpc1.GetValue()
        return ubase.conv_wxdt2pydt(wxdt1, h, m)

    def get_hm_tuple(self) -> tuple[int, int]:
        """Return the chosen (hour, minute); seconds are reset to zero."""
        value = self.timectrl.GetTime()
        hm = value[:2]
        if value[2] != 0:
            # Ignore the seconds; always reset them to zero.
            self.timectrl.SetTime(*hm, 0)
        return hm

    def get_interval(self) -> int:
        return int(self.cmb2.GetSelection()) + 1

    def get_interval_mode(self) -> int:
        """Return 0 for a weekly, 1 for a monthly interval."""
        return int(self.cmb3.GetSelection())  # 0:Weekly, 1:Monthly

    def get_month_weeks(self) -> list[int]:
        """Return the weeks of the month, 0-3, and 4 for the last."""
        return self.cur_mweeks  # possible list values: 0-4 (4=last week)

    def get_week_days(self) -> list[int]:
        """Return the weekdays, 0 (Monday) to 6."""
        return self.cur_wdays  # possible list values: 0-6

    def get_end(self) -> datetime.datetime:
        """Return the end date with the chosen time."""
        h, m = self.get_hm_tuple()
        wxdt2 = self.dpc2.GetValue()
        return ubase.conv_wxdt2pydt(wxdt2, h, m)

    def get_iterations(self) -> int:
        return int(self.sc2.GetValue())

    def get_end_mode(self) -> int:
        """Return 0 to end after a count, 1 to end at a date."""
        return int(self.cb2.GetValue())  # 0:Iteration, 1:Date

    def get_dates(self) -> list[datetime.datetime]:
        """Return the meeting dates of the chosen pattern."""
        dates = []
        start = self.get_start()
        interval = self.get_interval()
        imode = self.get_interval_mode()
        mweeks = self.get_month_weeks()
        wdays = self.get_week_days()
        end = self.get_end()
        endmode = self.get_end_mode()
        iterations = self.get_iterations()

        if not wdays or (imode == 1 and not mweeks):
            return dates

        if endmode == 0:

            def is_end(curdt: datetime.date) -> bool:
                return len(dates) >= iterations

        else:

            def is_end(curdt: datetime.date) -> bool:
                return curdt > end

        # Produce all single dates
        curdt = start
        if imode == 0:
            # Weekly interval; from Monday on, to not miss the last week
            curdt -= datetime.timedelta(curdt.weekday())
            while not is_end(curdt):
                for wday in wdays:
                    weekdt = curdt + datetime.timedelta(wday - curdt.weekday())
                    if is_end(weekdt):
                        return dates
                    elif weekdt >= start:
                        dates.append(weekdt)
                curdt += datetime.timedelta(weeks=interval)
        else:
            # Monthly interval
            mweeks, wdays = set(mweeks), set(wdays)
            while not is_end(curdt):
                try:
                    # First: collect all relevant weeks from current month
                    month = {}
                    for week in range(5):
                        for day in range(7):
                            weekdt = curdt.replace(day=(week * 7) + day + 1)
                            if weekdt >= start and weekdt.weekday() in wdays:
                                month.setdefault(week, []).append(weekdt)
                except ValueError:
                    pass
                if month:
                    # Second: add matching dts to dates buffer
                    last_dt_of_enum4 = weekdt - datetime.timedelta(7)
                    for week in mweeks:
                        if week == 4:
                            # If last enumerator is active, reduce curweek -1
                            for weekdt in month.get(week - 1, []):
                                if (
                                    weekdt > last_dt_of_enum4
                                    and weekdt not in dates
                                ):
                                    if is_end(weekdt):
                                        return dates
                                    dates.append(weekdt)
                        # All active enumerators
                        for weekdt in month.get(week, []):
                            if is_end(weekdt):
                                return dates
                            dates.append(weekdt)

                curdt = ubase.add_month2dt(curdt, months=interval, day=1)

        return dates

    def get_new_meetings(self) -> list[units.MNode]:
        """Return copies of the model at the chosen dates."""
        meetings = []
        mmodel = self.get_mmodel_item()[1]
        if mmodel:
            # Generate new meetings
            for dt in self.get_dates():
                meeting = mmodel.get_deepcopy()
                meeting.dt = dt
                meetings.append(meeting)

        return meetings
