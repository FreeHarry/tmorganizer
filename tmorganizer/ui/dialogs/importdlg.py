# ============================================================================ #
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Shows the dialog for importing meetings from epub-files.
"""

import datetime

import wx
from wx.lib import masked

from tmorganizer import conf, imglib
from tmorganizer.core import units
from tmorganizer.ui import baselist
from tmorganizer.utils import ubase

COLUMNS = (
    baselist.Column(
        _("Title"), 80, wx.LIST_FORMAT_LEFT, getter=lambda d: d.meeting.title,
    ),
    baselist.Column(
        _("Date"), 130, wx.LIST_FORMAT_CENTRE, getter=lambda d: d.get_dt_str(),
    ),
    baselist.Column(
        _("Language"), 50, wx.LIST_FORMAT_CENTRE, getter=lambda d: d.lang,
    ),
    baselist.Column(
        _("State"),
        120,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_state_str(),
    ),
)

# ============================================================================ #


class ImportData:
    def __init__(self, meeting, lang):
        self.meeting = meeting
        self.lang = lang

    def get_state(self):
        existmeeting = conf.p.meetings.get(self.meeting.get_dt())
        if not existmeeting:
            return 0
        elif existmeeting.get_mtyp() == self.meeting.get_mtyp() and existmeeting.is_equal_structure(
            self.meeting, True
        ):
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
        return ubase.uts(self.meeting.get_dt(), conf.DT_FORM_NODE)


class ImportList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS, size=(430, 200))

        self.set_auto_resize_columns(0)

    def OnGetItemImage(self, item_id):
        """Overwrites original wx-method"""
        return imglib.pos(r"date")

    def OnGetItemAttr(self, item_id):
        """Overwrites original wx-method"""
        data = self.get_data_from_index(item_id)
        state = data.get_state()
        if state == 2:
            color = conf.FG_COLOR_INVALID
        else:
            color = conf.FG_COLOR_DEFAULT

        return self.get_item_attr(item_id, fgcolor=color)


class ImportDialog(wx.Dialog):
    def __init__(self, parent, title, epubdata, mtyp):
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            (300, 300),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.epubdata = epubdata  # [(meeting, metadata), ..]
        self.mtyp = mtyp

        self.sel_is_active = True

        tvalues = conf.p.attributes["cur_mimp_tvalues"].get(
            mtyp, (0, "19:00", 5, 1)
        )

        # Create widgets
        stbox1 = wx.StaticBox(self)
        self.importlist = ImportList(self)
        self.importlist.Bind(wx.EVT_LIST_CACHE_HINT, self.cache_changed)

        self.cmb1 = wx.ComboBox(
            self,
            -1,
            "",
            size=(-1, -1),
            choices=conf.DAYNAMES,
            style=wx.CB_READONLY,
        )
        self.cmb1.SetSelection(tvalues[0])
        self.cmb1.SetToolTip(
            _("The weekday (changes only affects the selected items)")
        )
        self.spinb = wx.SpinButton(
            self,
            -1,
            size=(-1, self.cmb1.GetSize().height),
            style=wx.SP_VERTICAL,
        )
        self.timectrl = masked.TimeCtrl(
            self, -1, fmt24hr=True, spinButton=self.spinb, displaySeconds=False
        )
        self.timectrl.SetValue(tvalues[1])
        self.timectrl.SetFont(wx.NORMAL_FONT)
        self.timectrl.SetToolTip(
            _("The time (changes only affects the selected items)")
        )

        self.st1 = wx.StaticText(self, -1, _("Song/Prayer:"))
        items = [str(n) for n in range(0, 60)]
        self.cmb2 = wx.ComboBox(
            self,
            -1,
            str(tvalues[2]),
            choices=items,
            size=(-1, -1),
            style=wx.CB_READONLY,
        )
        self.cmb2.SetToolTip(_("Default length for Song/Prayer"))
        self.st2 = wx.StaticText(self, -1, _("min"))
        self.st3 = wx.StaticText(self, -1, _("Counsel:"))
        items = [str(n) for n in range(0, 60)]
        self.cmb3 = wx.ComboBox(
            self,
            -1,
            str(tvalues[3]),
            choices=items,
            size=(-1, -1),
            style=wx.CB_READONLY,
        )
        self.cmb3.SetToolTip(_("Default length for the Counsel"))
        self.st4 = wx.StaticText(self, -1, _("min"))

        self.st5 = wx.StaticText(self, -1, "")

        self.timectrl.Bind(masked.EVT_TIMEUPDATE, self.time_change)
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.time_change)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Import"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.importlist, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.cmb1, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer2.Add(self.timectrl, 0, wx.EXPAND | wx.RIGHT, 0)
        sizer2.Add(self.spinb, 0, wx.EXPAND | wx.RIGHT, 10)
        sizer2.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.ALL, 30)
        sizer2.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 3)
        sizer2.Add(self.cmb2, 0, wx.EXPAND | wx.RIGHT, 3)
        sizer2.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 15)
        sizer2.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 3)
        sizer2.Add(self.cmb3, 0, wx.EXPAND | wx.RIGHT, 3)
        sizer2.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer3 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer3.Add(sizer, 1, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        sizer4 = wx.BoxSizer(wx.HORIZONTAL)
        sizer4.Add(self.st5, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 15)
        sizer4.Add(self.btn_ok, 0, wx.EXPAND | wx.ALL, 5)
        sizer4.Add(self.btn_close, 0, wx.EXPAND | wx.ALL, 5)

        sizer5 = wx.BoxSizer(wx.VERTICAL)
        sizer5.Add(sizer3, 1, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(sizer4, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer5)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Build importdata object list
        importdata = []
        for meeting, metadata in self.epubdata:
            lang = metadata.get("language", [_("Unknown")])[0]
            importdata.append(ImportData(meeting, lang))

        self.update_meetings(importdata)
        wx.CallAfter(self.importlist.update_list, importdata)

    # ========== #

    def cache_changed(self, evt):
        selcount = self.importlist.GetSelectedItemCount()
        selstate = bool(selcount)
        if selstate != self.sel_is_active:
            for win in (self.cmb1, self.timectrl, self.spinb):
                win.Enable(selstate)
            self.sel_is_active = selstate

        c = self.importlist.GetItemCount()
        info = ngettext(
            "{selnum} of {maxnum} object selected",
            "{selnum} of {maxnum} objects selected",
            c,
        ).format(selnum=selcount, maxnum=c)
        self.st5.SetLabel(info)
        evt.Skip()

    def time_change(self, evt):
        importdata = self.importlist.get_selections_data()
        if not importdata:
            dlg = wx.MessageDialog(
                self,
                _("You must select at least one meeting!"),
                _("Information"),
                wx.OK | wx.ICON_INFORMATION,
            )
            dlg.ShowModal()
            return

        self.update_meetings(importdata)
        self.importlist.Refresh()
        evt.Skip()

    def update_meetings(self, importdata):
        # Correct meeting mtyp and dt
        for data in importdata:
            meeting = data.meeting
            meeting.mtyp = self.mtyp

            # Reset dt to week start date
            dt = meeting.dt
            dt -= datetime.timedelta(dt.weekday())  # reset to

            # Update dt to current
            wday = datetime.timedelta(self.get_weekday())
            h, m = self.get_hm_tuple()
            meeting.dt = dt.replace(hour=h, minute=m) + wday

    def get_weekday(self):
        return self.cmb1.GetSelection()

    def get_hm_tuple(self):
        return [int(v) for v in self.timectrl.GetValue().split(":")]

    def get_minutes(self):
        return self.cmb2.GetSelection()

    def get_gap(self):
        return self.cmb3.GetSelection()

    def get_sel_meetings(self):
        importdata = self.importlist.get_selections_data()
        return [data.meeting for data in importdata]

    def get_sel_sep_meetings(self):
        importdata = self.importlist.get_selections_data()

        new_meetings = []
        upd_meetings = []
        unequal_meetings = []
        for data in importdata:
            state = data.get_state()
            if state == 0:
                new_meetings.append(data.meeting)
            elif state == 1:
                upd_meetings.append(data.meeting)
            else:
                unequal_meetings.append(data.meeting)

        return new_meetings, upd_meetings, unequal_meetings

    def commit(self, evt):
        selcount = self.importlist.GetSelectedItemCount()
        (
            new_meetings,
            upd_meetings,
            unequal_meetings,
        ) = self.get_sel_sep_meetings()

        # No selection info
        if not selcount:
            msg = _("You must select at least one meeting!")
            dlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
            )
            dlg.ShowModal()
            return

        # Uneqal meeting info
        if unequal_meetings:
            msg = _(
                "Meetings, whose node structure is unequal to already "
                "existing ones, can't be updated! Please exclude it from "
                "the selection."
            )
            dlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
            )
            dlg.ShowModal()
            return

        # Ask once again for import the current selection
        msg = ngettext(
            "You have select one meeting. Import?",
            "You have select {num} meetings. Import?",
            selcount,
        ).format(num=selcount)
        dlg = wx.MessageDialog(
            self,
            msg,
            _("Start meeting import?"),
            wx.YES_NO | wx.ICON_INFORMATION,
        )
        if dlg.ShowModal() != wx.ID_YES:
            return

        # Before closing, set default length for undefined jnodes
        minutes = self.get_minutes()
        gap = self.get_gap()
        for meeting in new_meetings + upd_meetings:
            for subnode in meeting.iter_all():
                if isinstance(subnode, units.JNode):
                    if not subnode.length[0]:
                        subnode.reset_length(minutes)  # default length
                    index = subnode.get_index()
                    if index == (2, 2) or (
                        index[0] == 3 and len(subnode.parent.children) > 1
                    ):
                        subnode.gap = gap  # default extra gap

        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt, returnid=None):
        # Save last pos and size
        conf.opt["dimensions"].save_dim(self)

        # Set last meeting import time value settings
        tvalues = (
            self.get_weekday(),
            self.timectrl.GetValue(),
            self.get_minutes(),
            self.get_gap(),
        )
        conf.p.attributes["cur_mimp_tvalues"][self.mtyp] = tvalues

        # Close
        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()
