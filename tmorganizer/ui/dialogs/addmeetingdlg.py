#=============================================================================#
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
#=============================================================================#

"""
Shows a dialog for adding/insert new meetings.
"""

import datetime

import wx
from wx.adv import BitmapComboBox, DatePickerCtrl
from wx.lib import masked

from tmorganizer import conf, imglib
from tmorganizer.core import units
from tmorganizer.utils import ubase
from tmorganizer.ui.dialogs import checkdlg


class AddMeetingDialog(wx.Dialog):
    def __init__(self, parent, pydt_start=None, pydt_end=None):
        super().__init__(parent, -1, _("Add new meetings"),
                         (-1, -1), (-1, -1), style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.mmodels = [(_("New, empty model"), units.MNode())]
        self.mmodels += sorted(conf.p.mmodels.models.items())

        # Build start
        today = datetime.datetime.today()
        if not pydt_start:
            pydt_start = today
        else:
            pydt_start = pydt_start.replace(
                hour=today.hour, minute=today.minute, second=today.second)
        wxdt_start = ubase.conv_pydt2wxdt(pydt_start)

        # Build end
        if not pydt_end:
            pydt_end = today
        else:
            pydt_end = pydt_end.replace(
                hour=today.hour, minute=today.minute, second=today.second)
        wxdt_end = ubase.conv_pydt2wxdt(pydt_end)

        # Build buffer for currently selected weeks (month mode) and days
        self.cur_mweeks = [0]
        self.cur_wdays = [pydt_start.weekday()]

        # Create widgets
        stbox1 = wx.StaticBox(self, -1, _("Model"))
        stbox1.SetForegroundColour(conf.FG_COLOR_TITLE)

        self.cbox1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        bmp = imglib.bmp(r"mnode")
        for name, node in self.mmodels:
            self.cbox1.Append(name, bmp)
        self.cbox1.SetSelection(0)

        #
        stbox2 = wx.StaticBox(self, -1, _("Start"))
        stbox2.SetForegroundColour(conf.FG_COLOR_TITLE)

        self.st1 = wx.StaticText(self, -1, "")
        self.st1.SetMinSize((max(self.st1.GetTextExtent(d)[0]
                                 for d in conf.DAYABBR), -1))
        self.dpc1 = DatePickerCtrl(self, -1, wxdt_start,
                                   style=wx.adv.DP_DROPDOWN)
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.OnUpdateSummary)

        self.spinb = wx.SpinButton(
            self, -1, size=(-1, self.dpc1.GetSize().height),
            style=wx.SP_VERTICAL)

        self.timectrl = masked.TimeCtrl(
            self, -1, fmt24hr=True, spinButton=self.spinb,
            displaySeconds=False)
        self.timectrl.SetValue(ubase.uts(pydt_start, conf.TIME_FORM_HM))
        self.timectrl.SetFont(wx.NORMAL_FONT)
        self.timectrl.Bind(masked.EVT_TIMEUPDATE, self.OnUpdateSummary)

        #
        stbox3 = wx.StaticBox(self, -1, _("Pattern"))
        stbox3.SetForegroundColour(conf.FG_COLOR_TITLE)

        self.st2 = wx.StaticText(self, -1, _("All"))

        items = [str(n) for n in range(1, 31)]
        self.cbox2 = wx.ComboBox(self, -1, items[0], choices=items,
                                 size=(-1, -1), style=wx.CB_READONLY)
        self.cbox2.Bind(wx.EVT_COMBOBOX, self.OnComboBox)

        items = [_("Weeks"), _("Months")]
        self.cbox3 = wx.ComboBox(self, -1, items[0], choices=items,
                                 size=(-1, -1), style=wx.CB_READONLY)
        self.cbox3.Bind(wx.EVT_COMBOBOX, self.OnComboBox)

        self.st3 = wx.StaticText(self, -1, _("at"))

        self.but_mweeks = wx.Button(self, -1, "", style=wx.BU_EXACTFIT)
        self.Bind(wx.EVT_BUTTON, self.OnButtonMWeeks, self.but_mweeks)

        self.but_wdays = wx.Button(self, -1, "", style=wx.BU_EXACTFIT)
        self.Bind(wx.EVT_BUTTON, self.OnButtonWDays, self.but_wdays)

        #
        stbox4 = wx.StaticBox(self, -1, _("End"))
        stbox4.SetForegroundColour(conf.FG_COLOR_TITLE)

        self.cb1 = wx.CheckBox(self, -1, _("After"))
        self.cb1.Bind(wx.EVT_CHECKBOX, self.OnCheckBox)
        self.cb1.SetValue(pydt_start == pydt_end)
        self.sc2 = wx.SpinCtrl(self, -1, "1")
        self.sc2.SetRange(0, 999)
        self.sc2.SetMinSize(self.sc2.GetSizeFromTextSize(
                            self.sc2.GetTextExtent('0' * 3)))
        self.sc2.Bind(wx.EVT_SPINCTRL, self.OnUpdateSummary)

        self.st4 = wx.StaticText(self, -1, _("meetings"))

        self.cb2 = wx.CheckBox(self, -1, "")
        self.cb2.Bind(wx.EVT_CHECKBOX, self.OnCheckBox)
        self.cb2.SetValue(pydt_start != pydt_end)
        self.st5 = wx.StaticText(self, -1, "", style=wx.ALIGN_RIGHT)
        self.st5.SetMinSize((max(self.st5.GetTextExtent(d)[0]
                                 for d in conf.DAYABBR), -1))
        self.dpc2 = DatePickerCtrl(self, -1, wxdt_end,
                                   style=wx.adv.DP_DROPDOWN)
        self.dpc2.Bind(wx.adv.EVT_DATE_CHANGED, self.OnUpdateSummary)

        stbox5 = wx.StaticBox(self, -1, _("Summary"))
        stbox5.SetForegroundColour(conf.FG_COLOR_TITLE)

        self.st6 = wx.StaticText(self, -1, "")
        self.st6.SetForegroundColour(conf.FG_COLOR_IMPORTANT)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box20 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box20.Add(self.cbox1, 1, wx.EXPAND | wx.RIGHT, 0)

        self.Box30 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box30.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box30.Add(self.dpc1, 0, wx.EXPAND | wx.RIGHT, 15)
        self.Box30.Add(self.timectrl, 0, wx.EXPAND | wx.RIGHT, 0)
        self.Box30.Add(self.spinb, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box60 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        self.Box60.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box60.Add(self.cbox2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box60.Add(self.cbox3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box60.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box60.Add(self.but_mweeks, 0,
                       wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box60.Add(self.but_wdays, 0,
                       wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.Box70 = wx.StaticBoxSizer(stbox4, wx.HORIZONTAL)
        self.Box70.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        self.Box70.Add(self.sc2, 0, wx.EXPAND | wx.RIGHT, 5)
        self.Box70.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        self.Box70.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
                       wx.EXPAND | wx.RIGHT | wx.LEFT, 15)
        self.Box70.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box70.Add(self.st5, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box70.Add(self.dpc2, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box80 = wx.StaticBoxSizer(stbox5, wx.HORIZONTAL)
        self.Box80.Add(self.st6, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.Box20, 0, wx.EXPAND | wx.ALL, 3)
        self.Box100.Add(self.Box30, 0, wx.EXPAND | wx.ALL, 3)
        self.Box100.Add(self.Box60, 0, wx.EXPAND | wx.ALL, 3)
        self.Box100.Add(self.Box70, 0, wx.EXPAND | wx.ALL, 3)
        self.Box100.Add(self.Box80, 0, wx.EXPAND | wx.ALL, 3)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND | wx.ALL, 3)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND | wx.ALL, 3)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        # Initialize all widget states and summary
        self.UpdateButtons()
        self.OnCheckBox(None, self.cb1)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()

    #==========#

    def OnCheckBox(self, event, win=None):
        win = win or event.GetEventObject()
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

        self.OnUpdateSummary(None)
        event and event.Skip()

    def OnComboBox(self, event):
        win = event.GetEventObject()
        if win == self.cbox3:
            self.UpdateButtons()
        self.OnUpdateSummary(None)
        event.Skip()

    def OnButtonMWeeks(self, event):
        button = event.GetEventObject()

        # Define execution function after closing the popup window
        def _endfunc(sel):
            if sel != self.cur_mweeks:
                self.cur_mweeks = sel
                self.UpdateButtons()
                self.OnUpdateSummary(None)

        items = ["{}.".format(i) for i in range(1, 5)] + [_("Last")]

        # Show the popup right below or above the button
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()
        win = checkdlg.CheckPopup(self, items, endfunc=_endfunc)
        win.SetSelection(self.cur_mweeks)
        win.Position(pos, (0, size.height))
        win.Popup()

    def OnButtonWDays(self, event):
        button = event.GetEventObject()

        # Define execution function after closing the popup window
        def _endfunc(sel):
            if sel != self.cur_wdays:
                self.cur_wdays = sel
                self.UpdateButtons()
                self.OnUpdateSummary(None)

        items = conf.DAYNAMES

        # Show the popup right below or above the button
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()
        win = checkdlg.CheckPopup(self, items, endfunc=_endfunc)
        win.SetSelection(self.cur_wdays)
        win.Position(pos, (0, size.height))
        win.Popup()

    def OnUpdateSummary(self, event):
        dates = self.GetDates()
        if not dates:
            summary = _("0 meetings")
        else:
            timestr = self.timectrl.GetValue()
            date1 = ubase.uts(dates[0], "%a,%x")
            date2 = ubase.uts(dates[-1], "%a,%x")
            msg = ngettext(
                "{num} meeting at {time} on {date1}",
                "{num} meetings at {time} between {date1} and {date2}",
                len(dates))
            summary = msg.format(num=len(dates), time=timestr, date1=date1,
                                 date2=date2)

        # Do update summary label
        self.st1.SetLabel(ubase.uts(self.GetStart(), "%a"))
        self.st5.SetLabel(ubase.uts(self.GetEnd(), "%a"))
        self.st6.SetLabel(summary)
        self.st6.Wrap(self.Box70.GetSize().width-10)

        # self.Layout()
        self.Fit()
        event and event.Skip()

    #==========#

    def UpdateButtons(self):
        mode = self.GetIntervalMode()
        self.but_mweeks.Show(mode)  # show only if month-mode is ON

        # Update label of month-week button
        if mode:
            mweeks = self.GetMonthWeeks()
            items = []
            for w in mweeks:
                w += 1
                if w == 5:
                    items.append(_("Last"))
                else:
                    items.append("{}.".format(w))
            self.but_mweeks.SetLabel("|".join(items) or _("None"))

        # Update label of weekdays button
        wdays = self.GetWeekDays()
        if len(wdays) > 1:
            items = [conf.DAYABBR[d] for d in wdays]
            self.but_wdays.SetLabel("|".join(items) or _("None"))
        else:
            items = [conf.DAYNAMES[d] for d in wdays]
            self.but_wdays.SetLabel("|".join(items) or _("None"))

        self.Layout()

    def GetMModel(self):
        sel = self.cbox1.GetSelection()
        return self.mmodels[sel]

    def GetStart(self):
        h, m = self.GetHMTuple()
        wxdt1 = self.dpc1.GetValue()
        return ubase.conv_wxdt2pydt(wxdt1, h, m)

    def GetHMTuple(self):
        return [int(v) for v in self.timectrl.GetValue().split(":")]

    def GetInterval(self):
        return int(self.cbox2.GetSelection())+1

    def GetIntervalMode(self):
        return int(self.cbox3.GetSelection())  # 0:Weekly, 1:Monthly

    def GetMonthWeeks(self):
        return self.cur_mweeks  # possible list values: 0-4 (4=last week)

    def GetWeekDays(self):
        return self.cur_wdays  # possible list values: 0-6

    def GetEnd(self):
        h, m = self.GetHMTuple()
        wxdt2 = self.dpc2.GetValue()
        return ubase.conv_wxdt2pydt(wxdt2, h, m)

    def GetIterations(self):
        return int(self.sc2.GetValue())

    def GetEndMode(self):
        return int(self.cb2.GetValue())  # 0:Iteration, 1:Date

    def GetDates(self):
        dates = []
        start = self.GetStart()
        interval = self.GetInterval()
        imode = self.GetIntervalMode()
        mweeks = self.GetMonthWeeks()
        wdays = self.GetWeekDays()
        end = self.GetEnd()
        endmode = self.GetEndMode()
        iterations = self.GetIterations()

        # Return empty list, if no days or weeks are given
        if not wdays or imode == 1 and not mweeks:
            return dates

        # Define end-checker
        if endmode == 0:
            def is_end(curdt): return len(dates) >= iterations
        else:
            def is_end(curdt): return curdt > end

        # Produce all single dates
        curdt = start
        if imode == 0:
            # Weekly interval
            while not is_end(curdt):
                for wday in wdays:
                    weekdt = curdt + datetime.timedelta(wday-curdt.weekday())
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
                            weekdt = curdt.replace(day=(week*7)+day+1)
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
                            for weekdt in month.get(week-1, []):
                                if weekdt > last_dt_of_enum4 and \
                                        weekdt not in dates:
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

    def GetNewMeetings(self):
        name, mmodel = self.GetMModel()
        if not self.cbox1.GetSelection():
            name = ""

        # Generate new meetings
        meetings = []
        for dt in self.GetDates():
            newmmodel = mmodel.get_deepcopy()
            newmmodel.dt = dt
            newmmodel.mtyp = name
            meetings.append(newmmodel)
        return meetings

    def OnOk(self, event):
        dates = self.GetDates()
        if not dates:
            msg = _("Current configuration produce no dates!")
            dlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()
