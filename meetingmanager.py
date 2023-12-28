# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        meetingmanager.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for managing meeting templates.

"""

import wx
from wx.adv import BitmapComboBox, DatePickerCtrl
import wx.lib.masked as masked
import datetime

import hhScrollMsgDlg

import tmoimg
import tmodata
import tmoglob

import baselist
import renamedlg
import checkdlg

_columns = (
    # label, width, alignment, getter, [sorter]
    baselist.Column(_("Type"), 100, 0,
        lambda a:a[0]),
    baselist.Column(_("Title"), 150, wx.LIST_FORMAT_CENTRE,
        lambda a:a[1].title),
    baselist.Column(_("Subnodes"), 50, wx.LIST_FORMAT_CENTRE,
        lambda a:str(len(list(a[1])))),
    baselist.Column(_("Comment"), 100, wx.LIST_FORMAT_CENTRE,
        lambda a:a[1].comment,
        image="comment"),
    )

#=============================================================================#

class ModelList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            size=(500, 250), style=wx.LC_REPORT|wx.LC_VIRTUAL)

        self.setResizeColumn(1)  # the real number; starts from one

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        return tmoimg.num(r"mnode")


#=============================================================================#

class MeetingModelManager(wx.Dialog):
    def __init__(self, parent):
        super().__init__(parent, -1, _("Meeting model manager"),
            (-1, -1), (-1, -1), style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.is_modify = False

        # create widgets
        self.modellist = ModelList(self)
        self.modellist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.RenameItem)

        # buttons
        bmp = tmoimg.bmp(r"add")
        self.butadd = wx.Button(self, -1, style=wx.BU_EXACTFIT)

        bmp = tmoimg.bmp(r"state-information")
        self.butinfo = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butinfo.SetToolTip(_("Show information"))
        self.butinfo.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.ShowInfo, self.butinfo)

        bmp = tmoimg.bmp(r"add")
        self.butadd = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butadd.SetToolTip(_("Add new meeting model"))
        self.butadd.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.AddItem, self.butadd)

        bmp = tmoimg.bmp(r"rename")
        self.butren = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butren.SetToolTip(_("Rename meeting model"))
        self.butren.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.RenameItem, self.butren)

        bmp = tmoimg.bmp(r"delete")
        self.butdel = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel.SetToolTip(_("Delete meeting models"))
        self.butdel.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.DeleteItems, self.butdel)

        # close button
        self.butclose = wx.Button(self, wx.ID_CANCEL, _("Close"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.butclose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # sizer
        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.modellist, 1, wx.EXPAND|wx.ALL, 0)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.butinfo, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)
        self.Box200.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
            wx.EXPAND|wx.RIGHT|wx.LEFT, 5)
        self.Box200.Add(self.butadd, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box200.Add(self.butren, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box200.Add(self.butdel, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box200.Add(wx.Size(40, -1), 1, wx.EXPAND|wx.RIGHT, 2)
        self.Box200.Add(self.butclose, 0, wx.LEFT|wx.RIGHT, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 0)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # update list
        self.UpdateList()

    #=========================================================================#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.DeleteItems(None)
        elif key == wx.WXK_F2:
            self.RenameItem(None)
        event.Skip()

    def ShowInfo(self, event):
        title = _("Information")
        dlg = hhScrollMsgDlg.ScrolledMessageDialog(self, title,
            tmoglob.mmananger_info_template, msgmode="WEBVIEW", size=(350, 300))
        dlg.SetFont(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT))
        dlg.CenterOnParent()
        dlg.ShowModal()

    def UpdateList(self):
        data = sorted(tmoglob.p.mmodels.models.items())
        self.modellist.UpdateList(data)
        self.modellist.SetFocus()

    def AddItem(self, event):
        title = _("Add model")

        # show dialog
        dlg = renamedlg.NameDialog(self, title, _("New, empty model"))
        if dlg.ShowModal() == wx.ID_OK:
            newmtyp = dlg.GetValue()

            mmodels = tmoglob.p.mmodels.models
            if newmtyp not in mmodels:
                newmmodel = tmodata.MNode()
                newmmodel.mtyp = newmtyp
                mmodels[newmtyp] = newmmodel

                self.modellist.AppendVirtualItem((newmtyp, newmmodel))
                self.is_modify = True  # mark modification

        dlg.Destroy()

    def RenameItem(self, event):
        sel = self.modellist.GetSelectionsTuple()
        if not sel:
            return

        item_id, data = sel[0]
        oldmtyp, mnode = data
        title = _("Rename model type")
        msg = _("(Affected meetings will be updated!)")

        # show dialog
        dlg = renamedlg.NameDialog(self, title, oldmtyp, msg)
        if dlg.ShowModal() == wx.ID_OK:
            newmtyp = dlg.GetValue()

            mmodels = tmoglob.p.mmodels.models
            if newmtyp != oldmtyp and newmtyp not in mmodels:
                mnode = mmodels[newmtyp] = mmodels.pop(oldmtyp)
                data = (newmtyp, mnode)
                self.modellist.SetDataToIndex(item_id, data)
                self.modellist.RefreshItem(item_id)

                # update types in all real meetings
                for mnode in tmoglob.p.meetings:
                    if mnode.mtyp == oldmtyp:
                        mnode.mtyp = newmtyp

                self.is_modify = True  # mark modification
        self.modellist.SetFocus()

    def DeleteItems(self, event):
        sel = self.modellist.GetSelectionsTuple()
        if not sel:
            return

        # show info message
        msg = ngettext(
            "Delete the model?",
            "Delete {num} models?",
            len(sel)).format(num=len(sel))
        msg += "\n" + _("(Affected meetings will be updated!)")
        msgdlg = wx.MessageDialog(self, msg, _("Delete?"),
            wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
        if msgdlg.ShowModal() == wx.ID_YES:
            # do deleting
            self.modellist.Freeze()
            itemnames = set()
            while sel:
                item_id, data = sel.pop(-1)
                mtyp, mnode = data
                self.modellist.DeleteVirtualItem(item_id)
                itemnames.add(mtyp)
                tmoglob.p.mmodels.models.pop(mtyp)
            self.modellist.Thaw()

            # update types in all real meetings
            for mnode in tmoglob.p.meetings:
                if mnode.mtyp in itemnames:
                    mnode.mtyp = 0

            self.is_modify = True  # mark modification
            self.modellist.SetFocus()

    def OnClose(self, event, returnid=None):
        tmoglob.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

#=============================================================================#


class AddMeetingsDialog(wx.Dialog):
    def __init__(self, parent, pydt_start=None, pydt_end=None):
        super().__init__(parent, -1, _("Add new meetings"),
            (-1, -1), (-1, -1), style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.mmodels = [(_("New, empty model"), tmodata.MNode())]
        self.mmodels += sorted(tmoglob.p.mmodels.models.items())

        # build start
        today = datetime.datetime.today()
        if not pydt_start:
            pydt_start = today
        else:
            pydt_start = pydt_start.replace(hour=today.hour,
                minute=today.minute, second=today.second)
        wxdt_start = tmoglob.conv_pydt2wxdt(pydt_start)

        # build end
        if not pydt_end:
            pydt_end = today
        else:
            pydt_end = pydt_end.replace(hour=today.hour,
                minute=today.minute, second=today.second)
        wxdt_end = tmoglob.conv_pydt2wxdt(pydt_end)

        # build buffer for currently selected weeks (month mode) and days
        self.cur_mweeks = [0]
        self.cur_wdays = [pydt_start.weekday()]

        # create widgets
        stbox1 = wx.StaticBox(self, -1, _("Model"))
        stbox1.SetForegroundColour("Blue")

        self.cbox1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        bmp = tmoimg.bmp(r"mnode")
        for name, node in self.mmodels:
            self.cbox1.Append(name, bmp, name)
        self.cbox1.SetSelection(0)

        #
        stbox2 = wx.StaticBox(self, -1, _("Start"))
        stbox2.SetForegroundColour("Blue")

        self.st1 = wx.StaticText(self, -1, "")
        self.st1.SetMinSize((max(self.st1.GetTextExtent(d)[0]
            for d in tmoglob.dayabbr), -1))
        self.dpc1 = DatePickerCtrl(self, -1, wxdt_start,
            style=wx.adv.DP_DROPDOWN)
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.OnUpdateSummary)

        self.spinb = wx.SpinButton( self, -1,
            size=(-1, self.dpc1.GetSize().height), style=wx.SP_VERTICAL)

        self.timectrl = masked.TimeCtrl(self, -1, fmt24hr=True,
            spinButton=self.spinb, displaySeconds=False)
        self.timectrl.SetValue(tmoglob.uts(pydt_start, tmoglob.time_form_hm))
        self.timectrl.SetFont(wx.NORMAL_FONT)
        self.timectrl.Bind(masked.EVT_TIMEUPDATE, self.OnUpdateSummary)

        #
        stbox3 = wx.StaticBox(self, -1, _("Pattern"))
        stbox3.SetForegroundColour("Blue")

        self.st2 = wx.StaticText(self, -1, _("All"))

        items = ["%i" % n for n in range(1, 31)]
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
        stbox4.SetForegroundColour("Blue")

        self.cb1 = wx.CheckBox(self, -1, _("After"))
        self.cb1.Bind(wx.EVT_CHECKBOX, self.OnCheckBox)
        self.cb1.SetValue(pydt_start == pydt_end)
        self.sc2 = wx.SpinCtrl(self, -1, "1", size=(50, -1))
        self.sc2.SetRange(0, 999)
        self.sc2.Bind(wx.EVT_SPINCTRL, self.OnUpdateSummary)

        self.st4 = wx.StaticText(self, -1, _("meetings"))

        self.cb2 = wx.CheckBox(self, -1, "")
        self.cb2.Bind(wx.EVT_CHECKBOX, self.OnCheckBox)
        self.cb2.SetValue(pydt_start != pydt_end)
        self.st5 = wx.StaticText(self, -1, "", style=wx.ALIGN_RIGHT)
        self.st5.SetMinSize((max(self.st5.GetTextExtent(d)[0]
            for d in tmoglob.dayabbr), -1))
        self.dpc2 = DatePickerCtrl(self, -1, wxdt_end,
            style=wx.adv.DP_DROPDOWN)
        self.dpc2.Bind(wx.adv.EVT_DATE_CHANGED, self.OnUpdateSummary)

        stbox5 = wx.StaticBox(self, -1, _("Summary"))
        stbox5.SetForegroundColour("Blue")

        self.st6 = wx.StaticText(self, -1, "")
        self.st6.SetForegroundColour("Red")

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box20 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box20.Add(self.cbox1, 1, wx.EXPAND|wx.RIGHT, 0)

        self.Box30 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box30.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box30.Add(self.dpc1, 0, wx.EXPAND|wx.RIGHT, 15)
        self.Box30.Add(self.timectrl, 0, wx.EXPAND|wx.RIGHT, 0)
        self.Box30.Add(self.spinb, 0, wx.EXPAND|wx.RIGHT, 0)

        self.Box60 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        self.Box60.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box60.Add(self.cbox2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box60.Add(self.cbox3, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box60.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box60.Add(self.but_mweeks, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box60.Add(self.but_wdays, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box70 = wx.StaticBoxSizer(stbox4, wx.HORIZONTAL)
        self.Box70.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)
        self.Box70.Add(self.sc2, 0, wx.EXPAND|wx.RIGHT, 5)
        self.Box70.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)
        self.Box70.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
            wx.EXPAND|wx.RIGHT|wx.LEFT, 15)
        self.Box70.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box70.Add(self.st5, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box70.Add(self.dpc2, 0, wx.EXPAND|wx.RIGHT, 0)

        self.Box80 = wx.StaticBoxSizer(stbox5, wx.HORIZONTAL)
        self.Box80.Add(self.st6, 0, wx.EXPAND|wx.RIGHT, 0)

        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.Box20, 0, wx.EXPAND|wx.ALL, 3)
        self.Box100.Add(self.Box30, 0, wx.EXPAND|wx.ALL, 3)
        self.Box100.Add(self.Box60, 0, wx.EXPAND|wx.ALL, 3)
        self.Box100.Add(self.Box70, 0, wx.EXPAND|wx.ALL, 3)
        self.Box100.Add(self.Box80, 0, wx.EXPAND|wx.ALL, 3)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND|wx.ALL, 3)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND|wx.ALL, 3)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        # initialize all widget states and summary
        self.UpdateButtons()
        self.OnCheckBox(None, self.cb1)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()

    #=========================================================================#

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

        # define execution function after closing the popup window
        def _endfunc(sel):
            self.cur_mweeks = sel
            self.UpdateButtons()
            self.OnUpdateSummary(None)

        sel = self.cur_mweeks
        items = ["%i." % i for i in range(1, 5)] + [_("Last")]

        # show the popup right below or above the button
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()
        win = checkdlg.CheckPopup(self, items, sel, endfunc=_endfunc)
        win.Position(pos, (0, size.height))
        win.Popup()

    def OnButtonWDays(self, event):
        button = event.GetEventObject()

        # define execution function after closing the popup window
        def _endfunc(sel):
            self.cur_wdays = sel
            self.UpdateButtons()
            self.OnUpdateSummary(None)

        sel = self.cur_wdays
        items = tmoglob.daynames

        # show the popup right below or above the button
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()
        win = checkdlg.CheckPopup(self, items, sel, endfunc=_endfunc)
        win.Position(pos, (0, size.height))
        win.Popup()

    def OnUpdateSummary(self, event):
        dates = self.GetDates()
        if not dates:
            summary = _("0 meetings")
        else:
            timestr = self.timectrl.GetValue()
            date1 = tmoglob.uts(dates[0], "%a,%x")
            date2 = tmoglob.uts(dates[-1], "%a,%x")
            msg = ngettext(
                "{num} meeting at {time} on {date1}",
                "{num} meetings at {time} between {date1} and {date2}",
                len(dates))
            summary = msg.format(num=len(dates), time=timestr, date1=date1,
                date2=date2)

        # do update summary label
        self.st1.SetLabel(tmoglob.uts(self.GetStart(), "%a"))
        self.st5.SetLabel(tmoglob.uts(self.GetEnd(), "%a"))
        self.st6.SetLabel(summary)
        self.st6.Wrap(self.Box70.GetSize().width-10)

        #self.Layout()
        self.Fit()
        event and event.Skip()

    #=========================================================================#

    def UpdateButtons(self):
        mode = self.GetIntervalMode()
        self.but_mweeks.Show(mode)  # show only if month-mode is ON

        # update label of month-week button
        if mode:
            mweeks = self.GetMonthWeeks()
            items = []
            for w in mweeks:
                w += 1
                if w == 5:
                    items.append(_("Last"))
                else:
                    items.append("%i." % w)
            self.but_mweeks.SetLabel("|".join(items) or _("None"))

        # update label of weekdays button
        wdays = self.GetWeekDays()
        if len(wdays) > 1:
            items = [tmoglob.dayabbr[d] for d in wdays]
            self.but_wdays.SetLabel("|".join(items) or _("None"))
        else:
            items = [tmoglob.daynames[d] for d in wdays]
            self.but_wdays.SetLabel("|".join(items) or _("None"))

        self.Layout()

    def GetMModel(self):
        sel = self.cbox1.GetSelection()
        return self.mmodels[sel]

    def GetStart(self):
        h, m = self.GetHMTuple()
        wxdt1 = self.dpc1.GetValue()
        return tmoglob.conv_wxdt2pydt(wxdt1, h, m)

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
        return tmoglob.conv_wxdt2pydt(wxdt2, h, m)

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

        # return empty list, if no days or weeks are given
        if not wdays or imode == 1 and not mweeks:
            return dates

        # define end-checker
        if endmode == 0:
            is_end = lambda curdt: len(dates) >= iterations
        else:
            is_end = lambda curdt: curdt > end

        # produce all single dates
        curdt = start
        if imode == 0:
            # weekly interval
            while not is_end(curdt):
                for wday in wdays:
                    weekdt = curdt + datetime.timedelta(wday-curdt.weekday())
                    if is_end(weekdt):
                        return dates
                    elif weekdt >= start:
                        dates.append(weekdt)
                curdt += datetime.timedelta(weeks=interval)
        else:
            # monthly interval
            mweeks, wdays = set(mweeks), set(wdays)
            while not is_end(curdt):
                try:
                    # first: collect all relevant weeks from current month
                    month = {}
                    for week in range(5):
                        for day in range(7):
                            weekdt = curdt.replace(day=(week*7)+day+1)
                            if weekdt >= start and weekdt.weekday() in wdays:
                                month.setdefault(week, []).append(weekdt)
                except ValueError:
                    pass
                if month:
                    # second: add matching dts to dates buffer
                    last_dt_of_enum4 = weekdt - datetime.timedelta(7)
                    for week in mweeks:
                        if week == 4:
                            # if last enumerator is active, reduce curweek -1
                            for weekdt in month.get(week-1, []):
                                if weekdt > last_dt_of_enum4 and \
                                     weekdt not in dates:
                                    if is_end(weekdt):
                                        return dates
                                    dates.append(weekdt)
                        # all active enumerators
                        for weekdt in month.get(week, []):
                            if is_end(weekdt):
                                return dates
                            dates.append(weekdt)

                curdt = tmoglob.add_month2dt(curdt, months=interval, day=1)

        return dates

    def GetNewMeetings(self):
        name, mmodel = self.GetMModel()
        if not self.cbox1.GetSelection():
            name = ""

        # generate new meetings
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
            dlg = wx.MessageDialog(self, msg,
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

if __name__ == '__main__' :
    pass











