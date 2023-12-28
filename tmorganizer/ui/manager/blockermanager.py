# ============================================================================ #
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Shows a dialog for handling meeting blockers (add, edit, remove, ...).
"""

import datetime

import wx

from tmorganizer import conf, imglib
from tmorganizer.ui import baselist
from tmorganizer.ui.dialogs import blockereditdlg
from tmorganizer.utils import ubase

COLUMNS = (
    baselist.Column(
        _("Meeting type"),
        200,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: get_mtyp_str(d.mtyp),
        sorter=[lambda d: get_mtyp_str(d.mtyp), lambda d: (d.end, d.start)],
    ),
    baselist.Column(
        _("Date"),
        170,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_dtrange_str(),
        sorter=[lambda d: (d.end, d.start), lambda d: get_mtyp_str(d.mtyp)],
    ),
    baselist.Column(
        _("Comment"),
        100,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.comment,
        sorter=lambda d: d.comment,
    ),
)


def get_date_str(dt):
    return ubase.uts(dt, conf.DATE_FORM_STD)


def get_mtyp_str(mtyp):
    return conf.MEETING_TYPES.get(mtyp, mtyp or "")


# ============================================================================ #


class BlockerData:
    def __init__(self, mtyp, start, end, comment=""):
        self.mtyp = mtyp
        self.start = start
        self.end = end
        self.comment = comment

    def get_id(self):
        return (self.mtyp, self.start, self.end)

    def get_dtrange_str(self):
        date1, date2 = get_date_str(self.start), get_date_str(self.end)
        if date1 == date2:
            return date1
        return "{} {} {}".format(date1, conf.SYM_ARROW_RIGHT, date2)


class BlockerList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS, size=(500, 250))

        self.set_auto_resize_columns(-1)
        self.set_sort_state(0, reverse=False)

    # ========== #

    def OnGetItemImage(self, item_id):
        """Overwrites original wx-method"""
        return imglib.pos("mnode-block")

    def OnGetItemAttr(self, item_id):
        """Overwrites original wx-method"""
        data = self.get_data_from_index(item_id)
        if data.end < datetime.date.today():
            color = conf.FG_COLOR_PAST
        else:
            color = conf.FG_COLOR_DEFAULT
        return self.get_item_attr(item_id, fgcolor=color)


class BlockerManager(wx.Dialog):
    def __init__(self, parent, title=_("Manage meeting blockers")):
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.is_modify = False

        # Create widgets
        self.blockerlist = BlockerList(self)
        self.blockerlist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_blockers)
        self.blockerlist.Bind(wx.EVT_KEY_DOWN, self.blocker_list_key)

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        self.tb1.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new blocker"))
        self.Bind(wx.EVT_TOOL, self.insert_blocker, item)

        bmp = imglib.bmp(r"edit")
        item = self.tb1.AddTool(-1, "", bmp, _("Edit blockers"))
        self.Bind(wx.EVT_TOOL, self.edit_blockers, item)

        self.tb1.AddSeparator()

        bmp = imglib.bmp(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete blockers"))
        self.Bind(wx.EVT_TOOL, self.del_blockers, item)

        self.tb1.AddSeparator()

        bmp = imglib.bmp(r"clock-history")
        item = self.tb1.AddTool(
            -1, "", bmp, _("Show/hide expired blockers"), kind=wx.ITEM_CHECK
        )
        item.Toggle(conf.opt["blist/showExpired"])
        self.Bind(wx.EVT_TOOL, self.show_expired_blocker, item)
        self.show_expired_item = item

        self.tb1.Realize()

        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 20)
        sizer.Add(wx.Size(), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer.Add(self.btn_close, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.blockerlist, 1, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)

        self.Bind(wx.EVT_CLOSE, self.close_window)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Initialize the list
        wx.CallAfter(self.update_blocker_list)

    # ========== #

    def blocker_list_key(self, evt):
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.del_blockers(None)
        elif key == wx.WXK_F2:
            self.edit_blockers(None)
        elif key == wx.WXK_F5:
            self.update_blocker_list()
        evt.Skip()

    # ========== #

    def update_blocker_list(self, selfunc=None):
        today = datetime.date.today()
        show_expired = conf.opt["blist/showExpired"]

        blockerdata = []
        for block_id, comment in conf.p.mblocker.blockers.items():
            mtyp, start, end = block_id
            if not show_expired and end < today:
                continue
            data = BlockerData(mtyp, start, end, comment=comment)
            blockerdata.append(data)

        self.blockerlist.update_list(blockerdata)
        if selfunc:
            self.blockerlist.select_by_function(selfunc)
            self.blockerlist.ensure_selection_visible()
        self.blockerlist.SetFocus()

    def is_overwrite_ok(self, block_id):
        mtyp, start, end = block_id
        date1, date2 = get_date_str(start), get_date_str(end)
        msg = _("The blocker '{date}, {mtyp}' exist already.\n" "Overwrite?")
        if date1 == date2:
            msg = msg.format(mtyp=mtyp, date=date1)
        else:
            msg = msg.format(
                mtyp=mtyp,
                date="{} {} {}".format(date1, conf.SYM_ARROW_RIGHT, date2),
            )
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Overwrite?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        if msgdlg.ShowModal() == wx.ID_YES:
            return True
        return False

    # ========== #

    def insert_blocker(self, evt):
        today = datetime.date.today()
        dlg = blockereditdlg.BlockerEditDialog(
            self, _("Add blocker"), mtyp=0, start=today, end=today
        )
        if dlg.ShowModal() != wx.ID_OK:
            return

        mtyp = dlg.get_mtyp()
        start = dlg.get_start_date()
        end = max(start, dlg.get_end_date())  # avoid end < start
        comment = dlg.get_comment()
        dlg.Destroy()

        # Add blocker to the list
        selids = []
        block_id = (mtyp, start, end)
        if block_id in conf.p.mblocker.blockers:
            if not self.is_overwrite_ok(block_id):
                return

        selids.append(BlockerData(mtyp, start, end, comment).get_id())
        conf.p.mblocker.blockers[block_id] = comment
        conf.p.mblocker.update_core_buffers()

        self.update_blocker_list(selfunc=lambda x: x.get_id() in selids)
        self.is_modify = True

    def edit_blockers(self, evt):
        sel = self.blockerlist.get_selections_data()
        if not sel:
            return

        # Collect defaults
        attrs = {}
        for attr, default in (
            ("mtyp", conf.JOKER),
            ("start", None),
            ("end", None),
            ("comment", conf.JOKER),
        ):
            attrs[attr] = getattr(sel[0], attr)
            for data in sel[1:]:
                value = getattr(data, attr)
                if attrs[attr] != value:
                    attrs[attr] = default
                    break

        # Show edit dialog
        title = ngettext(
            "Edit blocker", "Edit {num} blockers", len(sel)
        ).format(num=len(sel))
        dlg = blockereditdlg.BlockerEditDialog(self, title, **attrs)
        if dlg.ShowModal() != wx.ID_OK:
            return

        mtyp = dlg.get_mtyp()
        start = dlg.get_start_date()
        end = dlg.get_end_date()
        comment = dlg.get_comment()
        dlg.Destroy()

        # Check if something was changed
        newattrs = {
            "mtyp": mtyp,
            "start": start,
            "end": end,
            "comment": comment,
        }
        if newattrs == attrs:
            return

        # Avoid end < start
        if end and start and start > end:
            end = start

        # Update the selected student blockers
        dates_enabled = None not in (start, end)
        modified = False
        selids = []
        for data in sel:
            old_block_id = (data.mtyp, data.start, data.end)

            # Change existing blocker
            new_mtyp = mtyp if mtyp != conf.JOKER else data.mtyp
            if dates_enabled:
                block_id = (new_mtyp, start, end)
            else:
                block_id = (new_mtyp, data.start, data.end)

            if block_id != old_block_id:
                if block_id in conf.p.mblocker.blockers:
                    if not self.is_overwrite_ok(block_id):
                        selids.append(block_id)
                        continue
                conf.p.mblocker.blockers.pop(old_block_id, "")
                modified = True

            if data.comment != comment != conf.JOKER:
                conf.p.mblocker.blockers[block_id] = comment
                modified = True
            else:
                conf.p.mblocker.blockers[block_id] = data.comment
            selids.append(block_id)

        # Do update the listctrl
        if modified:
            conf.p.mblocker.update_core_buffers()
            self.update_blocker_list(selfunc=lambda x: x.get_id() in selids)
            self.is_modify = True

    def del_blockers(self, evt):
        sel = self.blockerlist.get_selections_data_tuple()
        if not sel:
            return

        # Second user query for savety
        msg = ngettext(
            "Remove blocker?", "Remove {num} blockers?", len(sel)
        ).format(num=len(sel))
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Remove?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # Do remove the selected blockers from the students
        self.blockerlist.Freeze()
        while sel:
            item_id, data = sel.pop(-1)
            block_id = data.get_id()
            self.blockerlist.delete_virtual_item(item_id)
            conf.p.mblocker.blockers.pop(block_id, None)

        conf.p.mblocker.update_core_buffers()

        self.blockerlist.Thaw()
        self.blockerlist.Refresh()
        self.is_modify = True

    def show_expired_blocker(self, evt):
        conf.opt["blist/showExpired"] = self.show_expired_item.IsToggled()
        self.update_blocker_list()

    def close_window(self, evt):
        # Save last dimensions
        conf.opt["dimensions"].save_dim(self)

        # Close
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()
