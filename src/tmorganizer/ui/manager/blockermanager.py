"""A dialog to manage meeting blockers."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.ui import baselist, imglib
from tmorganizer.ui.dialogs import blockereditdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Callable

    from tmorganizer.ui.mainwin import BaseFrame

COLUMNS = (
    baselist.Column(
        _("Date"),
        85,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_dtrange_str(),
        sorter=[lambda d: (d.end, d.start), lambda d: get_mtyp_str(d.mtyp)],
    ),
    baselist.Column(
        _("Meeting"),
        100,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: get_mtyp_str(d.mtyp),
        sorter=[lambda d: get_mtyp_str(d.mtyp), lambda d: (d.end, d.start)],
    ),
    baselist.Column(
        _("Comment"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.comment,
        sorter=lambda d: d.comment,
    ),
)


# ============================================================================ #
# Helpers


def get_date_str(dt: datetime.date) -> str:
    """Return ``dt`` in the standard date format."""
    return ubase.uts(dt, conf.DATE_FORM_STD)


def get_mtyp_str(mtyp: int | str) -> str:
    """Return the name of meeting type ``mtyp``; 0 means all types."""
    return str(conf.MEETING_TYPES.get(mtyp, mtyp or _("All")))


# ============================================================================ #
# Blocker list and manager


class BlockerData:
    """One blocker: meeting type, date range and comment."""

    def __init__(
        self,
        mtyp: int | str,
        start: datetime.date,
        end: datetime.date,
        comment: str = "",
    ) -> None:
        self.mtyp = mtyp
        self.start = start
        self.end = end
        self.comment = comment

    # ========== #

    def get_id(self) -> tuple[int | str, datetime.date, datetime.date]:
        return (self.mtyp, self.start, self.end)

    def get_dtrange_str(self) -> str:
        date1, date2 = get_date_str(self.start), get_date_str(self.end)
        if date1 == date2:
            return date1
        return f"{date1} {conf.SYM_RANGE} {date2}"


class BlockerList(baselist.BaseList[BlockerData]):
    """List of the meeting blockers; expired ones are greyed."""

    def __init__(self, parent: BlockerManager) -> None:
        super().__init__(parent, COLUMNS, size=dlu(parent, (250, 105)))

        self.set_auto_resize_columns(-1)
        self.set_sort_state(0, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        return imglib.pos("mnode-block")

    @override
    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        if data.end < datetime.date.today():
            color = conf.FG_COLOR_PAST
        else:
            color = conf.FG_COLOR_DEFAULT
        return self.get_item_attr(item, fgcolor=color)


class BlockerManager(wx.Dialog):
    """Dialog to add, edit and delete meeting blockers."""

    def __init__(
        self,
        parent: BaseFrame | wx.Frame,
        title: str = _("Manage meeting blockers"),
    ) -> None:
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.is_modify = False

        self.blockerlist = BlockerList(self)
        self.blockerlist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_blockers)
        self.blockerlist.Bind(wx.EVT_KEY_DOWN, self.blocker_list_key)

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new blocker"))
        self.Bind(wx.EVT_TOOL, self.insert_blocker, item)

        bmp = imglib.bundle(r"edit")
        item = self.tb1.AddTool(-1, "", bmp, _("Edit blockers"))
        self.Bind(wx.EVT_TOOL, self.edit_blockers, item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete blockers"))
        self.Bind(wx.EVT_TOOL, self.del_blockers, item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"clock-history")
        item = self.tb1.AddTool(
            -1, "", bmp, _("Show expired blockers"), kind=wx.ITEM_CHECK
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

        conf.opt["dimensions"].load_dim(self)

        wx.CallAfter(self.update_blocker_list)

    # ========== #

    def blocker_list_key(self, evt: wx.KeyEvent) -> None:
        """Handle Del (delete), F2 (edit) and F5 (reload)."""
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.del_blockers(None)
        elif key == wx.WXK_F2:
            self.edit_blockers(None)
        elif key == wx.WXK_F5:
            self.update_blocker_list()
        else:
            evt.Skip()  # not for handled keys: GTK would send them again

    def insert_blocker(self, evt: wx.CommandEvent | None) -> None:
        """Add a blocker, starting today."""
        today = datetime.date.today()
        dlg = blockereditdlg.BlockerEditDialog(
            self, _("Add blocker"), mtyp=0, start=today, end=today
        )
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        mtyp = dlg.get_mtyp()
        start = dlg.get_start_date()
        end = dlg.get_end_date()
        comment = dlg.get_comment()
        dlg.Destroy()
        if start is None or end is None:
            return  # not possible, the dialog starts with both dates
        end = max(start, end)  # avoid end < start

        selids = []
        block_id = (mtyp, start, end)
        if (
            block_id in conf.get_active_project().mblocker.blockers
            and not self.is_overwrite_ok(block_id)
        ):
            return

        selids.append(BlockerData(mtyp, start, end, comment).get_id())
        conf.get_active_project().mblocker.blockers[block_id] = comment
        conf.get_active_project().mblocker.update_core_buffers()

        self.update_blocker_list(selfunc=lambda x: x.get_id() in selids)
        self.is_modify = True

    def edit_blockers(self, evt: wx.CommandEvent | None) -> None:
        """Edit the selected blockers; unchanged fields keep their values."""
        sel = self.blockerlist.get_selections_data()
        if not sel:
            return

        mtyp0 = ubase.common_value([d.mtyp for d in sel], conf.JOKER)
        start0 = ubase.common_value([d.start for d in sel], None)
        end0 = ubase.common_value([d.end for d in sel], None)
        comment0 = ubase.common_value([d.comment for d in sel], conf.JOKER)
        attrs = {
            "mtyp": mtyp0,
            "start": start0,
            "end": end0,
            "comment": comment0,
        }

        title = ngettext(
            "Edit blocker", "Edit {num} blockers", len(sel)
        ).format(num=len(sel))
        dlg = blockereditdlg.BlockerEditDialog(
            self, title, mtyp=mtyp0, start=start0, end=end0, comment=comment0
        )
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        mtyp = dlg.get_mtyp()
        start = dlg.get_start_date()
        end = dlg.get_end_date()
        comment = dlg.get_comment()
        dlg.Destroy()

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

        modified = False
        selids = []
        for data in sel:
            old_block_id = (data.mtyp, data.start, data.end)

            new_mtyp = mtyp if mtyp != conf.JOKER else data.mtyp
            if start is not None and end is not None:
                block_id = (new_mtyp, start, end)
            else:
                block_id = (new_mtyp, data.start, data.end)

            if block_id != old_block_id:
                if (
                    block_id in conf.get_active_project().mblocker.blockers
                    and not self.is_overwrite_ok(block_id)
                ):
                    selids.append(old_block_id)
                    continue
                conf.get_active_project().mblocker.blockers.pop(
                    old_block_id, ""
                )
                modified = True

            if data.comment != comment != conf.JOKER:
                conf.get_active_project().mblocker.blockers[block_id] = comment
                modified = True
            else:
                conf.get_active_project().mblocker.blockers[block_id] = (
                    data.comment
                )
            selids.append(block_id)

        if modified:
            conf.get_active_project().mblocker.update_core_buffers()
            self.update_blocker_list(selfunc=lambda x: x.get_id() in selids)
            self.is_modify = True

    def del_blockers(self, evt: wx.CommandEvent | None) -> None:
        """Delete the selected blockers after a query."""
        sel = self.blockerlist.get_selections_data_tuple()
        if not sel:
            return

        # Second user query for safety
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

        # Remove the selected blockers
        self.blockerlist.Freeze()
        while sel:
            item_id, data = sel.pop(-1)
            block_id = data.get_id()
            self.blockerlist.delete_virtual_item(item_id)
            conf.get_active_project().mblocker.blockers.pop(block_id, None)

        conf.get_active_project().mblocker.update_core_buffers()

        self.blockerlist.Thaw()
        self.blockerlist.Refresh()
        self.is_modify = True

    def show_expired_blocker(self, evt: wx.CommandEvent | None) -> None:
        """Show or hide the expired blockers."""
        conf.opt["blist/showExpired"] = self.show_expired_item.IsToggled()
        self.update_blocker_list()

    def close_window(self, evt: wx.Event) -> None:
        """Save the size and end the dialog."""
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def update_blocker_list(
        self, selfunc: Callable[[BlockerData], bool] | None = None
    ) -> None:
        """Fill the list and select the blockers that match ``selfunc``."""
        today = datetime.date.today()
        show_expired = conf.opt["blist/showExpired"]

        blockerdata = []
        for (
            block_id,
            comment,
        ) in conf.get_active_project().mblocker.blockers.items():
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

    def is_overwrite_ok(
        self, block_id: tuple[int | str, datetime.date, datetime.date]
    ) -> bool:
        """Ask whether to overwrite the existing blocker ``block_id``."""
        mtyp, start, end = block_id
        mtyp = get_mtyp_str(mtyp)
        date1, date2 = get_date_str(start), get_date_str(end)
        msg = _("The blocker '{date}, {mtyp}' exists already.\nOverwrite?")
        if date1 == date2:
            msg = msg.format(mtyp=mtyp, date=date1)
        else:
            msg = msg.format(
                mtyp=mtyp,
                date=f"{date1} {conf.SYM_RANGE} {date2}",
            )
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Overwrite?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        return msgdlg.ShowModal() == wx.ID_YES
