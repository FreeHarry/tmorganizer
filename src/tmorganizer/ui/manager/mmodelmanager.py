# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Shows a dialog for managing meeting templates."""

from __future__ import annotations

from typing import TYPE_CHECKING

import ablib.ui.scrollmsgdialog
import wx
from ablib.ui import theme
from ablib.ui.scaling import dlu

from tmorganizer import conf, imglib, ui
from tmorganizer.core import units
from tmorganizer.ui import baselist
from tmorganizer.ui.dialogs import renamedlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame

COLUMNS = (
    baselist.Column(
        _("Type"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d[0],
    ),
    baselist.Column(
        _("Title"),
        100,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d[1].title,
    ),
    baselist.Column(
        _("Subnodes"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(len(list(d[1]))),
    ),
    baselist.Column(
        _("Comment"),
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d[1].comment,
    ),
)

# ============================================================================ #


class MModelList(baselist.BaseList):
    def __init__(self, parent: MModelManager) -> None:
        super().__init__(parent, COLUMNS, size=dlu(parent, (250, 105)))

        self.set_auto_resize_columns(0)

    # ========== #

    def OnGetItemImage(self, item: int) -> int:
        """Overwrites original wx-method."""
        return imglib.pos(r"mnode")


# ============================================================================ #


class MModelManager(wx.Dialog):
    def __init__(self, parent: BaseFrame | wx.Frame) -> None:
        super().__init__(
            parent,
            -1,
            _("Meeting model manager"),
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.is_modify = False

        # Create widgets
        self.modellist = MModelList(self)
        self.modellist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.rename_item)

        # Buttons

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new meeting model"))
        self.Bind(wx.EVT_TOOL, self.add_item, item)

        bmp = imglib.bundle(r"rename")
        item = self.tb1.AddTool(-1, "", bmp, _("Rename meeting model"))
        self.Bind(wx.EVT_TOOL, self.rename_item, item)

        bmp = imglib.bundle(r"edit")
        item = self.tb1.AddTool(-1, "", bmp, _("Edit meeting model"))
        self.Bind(wx.EVT_TOOL, self.show_info, item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete meeting models"))
        self.Bind(wx.EVT_TOOL, self.delete_items, item)

        self.tb1.Realize()

        # Close button
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Close"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)
        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.modellist, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 20)
        sizer2.Add(wx.Size(40, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer2.Add(self.btn_close, 0, wx.LEFT | wx.RIGHT, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 1, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer3)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Update list
        wx.CallAfter(self.update_list)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_items(None)
        elif key == wx.WXK_F2:
            self.rename_item(None)
        elif key == wx.WXK_F5:
            self.update_list()
        evt.Skip()

    def show_info(self, evt: wx.CommandEvent | None) -> None:
        title = _("Information")
        dlg = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self,
            title,
            theme.adapt_html(conf.MMANANGER_INFO_TEMPLATE),
            msgmode="WEBVIEW",
            size=dlu(self, (175, 125)),
        )
        dlg.set_font(ubase.get_font())
        dlg.CenterOnParent()
        dlg.ShowModal()

    def update_list(self) -> None:
        data = sorted(conf.get_active_project().mmodels.models.items())
        self.modellist.update_list(data)
        self.modellist.SetFocus()

    def is_name_existing(self, typ: str) -> bool:
        if typ not in conf.get_active_project().mmodels.models:
            return False
        msgdlg = wx.MessageDialog(
            self,
            _("The item exist already!"),
            _("Error"),
            wx.OK | wx.ICON_ERROR,
        )
        msgdlg.ShowModal()
        return True

    # ========== #

    def add_item(self, evt: wx.CommandEvent | None) -> None:
        title = _("Add model")

        # Show dialog
        dlg = renamedlg.NameDialog(self, title, _("New"))
        if dlg.ShowModal() == wx.ID_OK:
            newmtyp = dlg.get_value()
            mmodels = conf.get_active_project().mmodels.models
            if not self.is_name_existing(newmtyp):
                newmmodel = units.MNode()
                newmmodel.mtyp = newmtyp
                mmodels[newmtyp] = newmmodel

                self.modellist.append_virtual_item((newmtyp, newmmodel))
                self.is_modify = True  # mark modification

        dlg.Destroy()

    def rename_item(self, evt: wx.CommandEvent | None) -> None:
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        item_id, data = sel[0]
        oldmtyp, mnode = data
        title = _("Rename model type")

        # Show dialog
        dlg = renamedlg.NameDialog(self, title, oldmtyp)
        if dlg.ShowModal() == wx.ID_OK:
            newmtyp = dlg.get_value()

            mmodels = conf.get_active_project().mmodels.models
            if newmtyp != oldmtyp and not self.is_name_existing(newmtyp):
                mmodels[newmtyp] = mmodels.pop(oldmtyp)
                mmodels[newmtyp].mtyp = newmtyp
                data = (newmtyp, mmodels[newmtyp])
                self.modellist.set_data_to_index(item_id, data)
                self.modellist.RefreshItem(item_id)

                # Update types in all real meetings
                for mnode in conf.get_active_project().meetings:
                    if mnode.mtyp == oldmtyp:
                        mnode.mtyp = newmtyp

                # Update types in all blockers
                for block_id in list(
                    conf.get_active_project().mblocker.blockers
                ):
                    mtyp, start, end = block_id
                    if mtyp == oldmtyp:
                        newblock_id = (newmtyp, start, end)
                        if (
                            newblock_id
                            in conf.get_active_project().mblocker.blockers
                        ):
                            continue
                        conf.get_active_project().mblocker.blockers[
                            newblock_id
                        ] = conf.get_active_project().mblocker.blockers.pop(
                            block_id
                        )
                conf.get_active_project().mblocker.update_core_buffers()

                self.is_modify = True  # mark modification

    def delete_items(self, evt: wx.CommandEvent | None) -> None:
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        # Show info message
        msg = ngettext(
            "Delete the model?", "Delete {num} models?", len(sel)
        ).format(num=len(sel))
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Delete?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        if msgdlg.ShowModal() == wx.ID_YES:
            # Do deleting
            self.modellist.Freeze()
            itemnames = set()
            while sel:
                item_id, data = sel.pop(-1)
                mtyp, mnode = data
                self.modellist.delete_virtual_item(item_id)
                itemnames.add(mtyp)
                conf.get_active_project().mmodels.models.pop(mtyp)
            self.modellist.Thaw()
            self.modellist.Refresh()

            # Update types in all real meetings
            for mnode in conf.get_active_project().meetings:
                if mnode.mtyp in itemnames:
                    mnode.mtyp = 0

            # Update types in all blockers
            for block_id in list(conf.get_active_project().mblocker.blockers):
                mtyp, start, end = block_id
                if mtyp in itemnames:
                    newblock_id = (0, start, end)
                    if (
                        newblock_id
                        in conf.get_active_project().mblocker.blockers
                    ):
                        continue
                    conf.get_active_project().mblocker.blockers.pop(block_id)
            conf.get_active_project().mblocker.update_core_buffers()

            self.is_modify = True  # mark modification

    def close_window(
        self,
        evt: wx.Event | None,
        returnid: int | None = None,
    ) -> None:
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(returnid or (evt.GetId() if evt else wx.ID_CANCEL))
        else:
            self.Destroy()
