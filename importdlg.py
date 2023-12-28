# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        importdlg.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows the dialog for importing meetings from epub-files.

"""

import wx
import wx.lib.masked as masked
import datetime

import tmoimg
import tmodata
import tmoglob
import baselist


_columns = (
    # label, width, alignment, getter, sorter
    baselist.Column(_("Title"), 80, 0,
        lambda a:a.meeting.title),
    baselist.Column(_("Date"), 130, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_dt_str()),
    baselist.Column(_("Language"), 50, wx.LIST_FORMAT_CENTRE,
        lambda a:a.lang),
    baselist.Column(_("State"), 120, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_state_str()),
    )

#=============================================================================#

class ListDataObj:
    def __init__(self, meeting, lang):
        self.meeting = meeting
        self.lang = lang

    def get_state(self):
        existmeeting = tmoglob.p.meetings.get(self.meeting.get_dt())
        if not existmeeting:
            return 0
        elif existmeeting.get_mtyp() == self.meeting.get_mtyp() and \
             existmeeting.is_equal_structure(self.meeting, True):
            return 1
        return 2

    def get_state_str(self):
        state = self.get_state()
        if state == 0:
            return _("New")
        elif state == 1:
            return _("Existing")
        else:
            return _("Existing, unequal!")

    def get_dt_str(self):
        return tmoglob.uts(self.meeting.get_dt(), tmoglob.dt_form_node)


class ImportList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
         size=(430, 200))

        self.setResizeColumn(1)

    def OnGetItemImage(self, item_id):
        return tmoimg.num(r"date")

    def OnGetItemAttr(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]

        state = data.get_state()
        if state == 2:
            color = tmoglob.color_invalid
        else:
            color = tmoglob.color_default

        return self.GetItemAttr(item_id, color)


class ImportDialog(wx.Dialog):
    def __init__(self, parent, title, epubdata, mtyp):
        super().__init__(parent, -1, title, (-1, -1), (300, 300),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.epubdata = epubdata  # [(meeting, metadata), ..]
        self.mtyp = mtyp

        self.sel_is_active = True

        tvalues = tmoglob.p.attributes["cur_mimp_tvalues"].get(mtyp,
            (0, "19:00", 5, 1))

        # create widgets
        stbox1 = wx.StaticBox(self)
        self.importlist = ImportList(self)
        self.importlist.Bind(wx.EVT_LIST_CACHE_HINT, self.OnCacheChanged)

        self.cb1 = wx.ComboBox(self, -1, "", size=(-1, -1),
            choices=tmoglob.daynames, style=wx.CB_READONLY)
        self.cb1.SetSelection(tvalues[0])
        self.cb1.SetToolTip(
            _("The weekday (changes only affect the marked items)"))
        self.spinb = wx.SpinButton( self, -1,
            size=(-1, self.cb1.GetSize().height), style=wx.SP_VERTICAL)
        self.timectrl = masked.TimeCtrl(self, -1, fmt24hr=True,
            spinButton=self.spinb, displaySeconds=False)
        self.timectrl.SetValue(tvalues[1])
        self.timectrl.SetFont(wx.NORMAL_FONT)
        self.timectrl.SetToolTip(
            _("The time (changes only affect the marked items)"))

        self.st1 = wx.StaticText(self, -1,
            _("Song/Prayer:"))
        items = ["%i" % n for n in range(0, 60)]
        self.cb2 = wx.ComboBox(self, -1, str(tvalues[2]), choices=items,
            size=(-1, -1), style=wx.CB_READONLY)
        self.cb2.SetToolTip(_("Default length for Song/Prayer"))
        self.st2 = wx.StaticText(self, -1, _("min"))
        self.st3 = wx.StaticText(self, -1, _("Counsel:"))
        items = ["%i" % n for n in range(0, 60)]
        self.cb3 = wx.ComboBox(self, -1, str(tvalues[3]), choices=items,
            size=(-1, -1), style=wx.CB_READONLY)
        self.cb3.SetToolTip(_("Default length for the Counsel"))
        self.st4 = wx.StaticText(self, -1, _("min"))

        self.st5 = wx.StaticText(self, -1, "")

        self.timectrl.Bind(masked.EVT_TIMEUPDATE, self.OnTimeChange)
        self.cb1.Bind(wx.EVT_COMBOBOX, self.OnTimeChange)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Import"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box30 = wx.BoxSizer(wx.VERTICAL)
        self.Box30.Add(self.importlist, 1, wx.EXPAND|wx.ALL, 0)

        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.cb1, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box50.Add(self.timectrl, 0, wx.EXPAND|wx.RIGHT, 0)
        self.Box50.Add(self.spinb, 0, wx.EXPAND|wx.RIGHT, 10)
        self.Box50.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.ALL, 30)
        self.Box50.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 3)
        self.Box50.Add(self.cb2, 0, wx.EXPAND|wx.RIGHT, 3)
        self.Box50.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 15)
        self.Box50.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 3)
        self.Box50.Add(self.cb3, 0, wx.EXPAND|wx.RIGHT, 3)
        self.Box50.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box100 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box100.Add(self.Box30, 1, wx.EXPAND|wx.ALL, 2)
        self.Box100.Add(self.Box50, 0, wx.EXPAND|wx.ALL, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.st5, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 15)
        self.Box200.Add(self.buttonOk, 0, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 0, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # build ListDataObj()
        listdataobjs = []
        for meeting, metadata in self.epubdata:
            lang = metadata.get("language", [_("Unknown")])[0]
            listdataobjs.append(ListDataObj(meeting, lang))

        self.UpdateMeetings(listdataobjs)
        wx.CallAfter(self.importlist.UpdateList, listdataobjs)

    #=========================================================================#

    def OnCacheChanged(self, event):
        selcount = self.importlist.GetSelectedItemCount()
        selstate = bool(selcount)
        if selstate != self.sel_is_active:
            for win in (self.cb1, self.timectrl, self.spinb):
                win.Enable(selstate)
            self.sel_is_active = selstate

        c = self.importlist.GetItemCount()
        info = ngettext(
            "{selnum} of {maxnum} object selected",
            "{selnum} of {maxnum} objects selected",
            c).format(selnum=selcount, maxnum=c)
        self.st5.SetLabel(info)
        event.Skip()

    def OnTimeChange(self, event):
        listdataobjs = self.importlist.GetSelectionsData()
        if not listdataobjs:
            dlg = wx.MessageDialog(self,
                _("You must select at least one meeting!"),
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        self.UpdateMeetings(listdataobjs)
        self.importlist.Refresh()
        event.Skip()

    def UpdateMeetings(self, listdataobjs):
        # correct meeting mtyp and dt
        for ldo in listdataobjs:
            meeting = ldo.meeting
            meeting.mtyp = self.mtyp

            # reset dt to week start date
            dt = meeting.dt
            dt -= datetime.timedelta(dt.weekday()) # reset to

            # update dt to current
            wday = datetime.timedelta(self.GetWeekday())
            h, m = self.GetHMTuple()
            meeting.dt = dt.replace(hour=h, minute=m) + wday

    def GetWeekday(self):
        return self.cb1.GetSelection()

    def GetHMTuple(self):
        return [int(v) for v in self.timectrl.GetValue().split(":")]

    def GetMinutes(self):
        return self.cb2.GetSelection()

    def GetGap(self):
        return self.cb3.GetSelection()

    def GetSelMeetings(self):
        listdataobjs = self.importlist.GetSelectionsData()
        return [ldo.meeting for ldo in listdataobjs]

    def GetSelSepMeetings(self):
        listdataobjs = self.importlist.GetSelectionsData()

        new_meetings = []
        upd_meetings = []
        unequal_meetings = []
        for ldo in listdataobjs:
            state = ldo.get_state()
            if state == 0:
                new_meetings.append(ldo.meeting)
            elif state == 1:
                upd_meetings.append(ldo.meeting)
            else:
                unequal_meetings.append(ldo.meeting)

        return new_meetings, upd_meetings, unequal_meetings

    def OnOk(self, event):
        selcount = self.importlist.GetSelectedItemCount()
        new_meetings, upd_meetings, unequal_meetings = self.GetSelSepMeetings()

        # no selection info
        if not selcount:
            msg = _("You must select at least one meeting!")
            dlg = wx.MessageDialog(self, msg,
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        # uneqal meeting info
        if unequal_meetings:
            msg = _("Meetings, whose node structure is unequal to already "
                "existing ones, can't be updated! Please exclude it from the "
                "selection.")
            dlg = wx.MessageDialog(self, msg, _("Information"),
                wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        # ask once again for import the current selection
        msg = ngettext(
            "You have select one meeting. Import?",
            "You have select {num} meetings. Import?",
            selcount).format(num=selcount)
        dlg = wx.MessageDialog(self, msg, _("Start meeting import?"),
            wx.YES_NO|wx.ICON_INFORMATION)
        if dlg.ShowModal() != wx.ID_YES:
            return

        # before closing, set default length for undefined jnodes
        minutes = self.GetMinutes()
        gap = self.GetGap()
        for meeting in new_meetings+upd_meetings:
            for subnode in meeting.iter_all():
                if isinstance(subnode, tmodata.JNode):
                    if not subnode.length[0]:
                        subnode.reset_length(minutes)  # default length
                    index = subnode.get_index()
                    if index == (2, 2) or (index[0] == 3 and \
                         len(subnode.parent.children) > 1):
                        subnode.gap = gap  # default extra gap

        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        # save last pos and size
        tmoglob.opt["dimensions"].save_dim(self)

        # set last meeting import time value settings
        tvalues = (self.GetWeekday(), self.timectrl.GetValue(),
            self.GetMinutes(), self.GetGap())
        tmoglob.p.attributes["cur_mimp_tvalues"][self.mtyp] = tvalues

        # close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

if __name__ == '__main__' :
    pass











