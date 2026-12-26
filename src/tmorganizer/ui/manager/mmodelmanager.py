"""A dialog to manage meeting models."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.core import units
from tmorganizer.ui import baselist, imglib
from tmorganizer.ui.dialogs import mmodeleditdlg, renamedlg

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
# Model list


class MModelList(baselist.BaseList[tuple[str, units.MNode]]):
    """List of the meeting models."""

    def __init__(self, parent: MModelManager) -> None:
        super().__init__(parent, COLUMNS, size=dlu(parent, (250, 105)))

        self.set_auto_resize_columns(0)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        return imglib.pos(r"mnode")


# ============================================================================ #
# Manager


class MModelManager(wx.Dialog):
    """Dialog to add, edit, rename and delete meeting models."""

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

        self.modellist = MModelList(self)
        self.modellist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_item)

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
        self.Bind(wx.EVT_TOOL, self.edit_item, item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete meeting models"))
        self.Bind(wx.EVT_TOOL, self.delete_items, item)

        self.tb1.Realize()

        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Close"))

        # Other events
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

        conf.opt["dimensions"].load_dim(self)

        wx.CallAfter(self.update_list)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Handle Del (delete), F2 (rename) and F5 (reload)."""
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_items(None)
        elif key == wx.WXK_F2:
            self.rename_item(None)
        elif key == wx.WXK_F5:
            self.update_list()
        else:
            evt.Skip()  # not for handled keys: GTK would send them again

    def edit_item(self, evt: wx.CommandEvent | None) -> None:
        """Edit the selected model."""
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        item_id, (mtyp, _mnode) = sel[0]
        if self.edit_model(mtyp):
            mnode = conf.get_active_project().mmodels.models[mtyp]
            self.modellist.set_data_to_index(item_id, (mtyp, mnode))
            self.modellist.RefreshItem(item_id)

    def add_item(self, evt: wx.CommandEvent | None) -> None:
        """Add an empty meeting model and edit it."""
        title = _("Add model")

        dlg = renamedlg.NameDialog(self, title, _("New"))
        if dlg.ShowModal() == wx.ID_OK:
            newmtyp = dlg.get_value()
            mmodels = conf.get_active_project().mmodels.models
            if not self.is_name_existing(newmtyp):
                newmmodel = units.MNode()
                newmmodel.mtyp = newmtyp
                mmodels[newmtyp] = newmmodel

                self.edit_model(newmtyp)
                self.modellist.append_virtual_item((newmtyp, mmodels[newmtyp]))
                self.is_modify = True  # mark modification

        dlg.Destroy()

    def rename_item(self, evt: wx.CommandEvent | None) -> None:
        """Rename the selected model with its meetings and blockers."""
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        item_id, data = sel[0]
        oldmtyp, mnode = data
        title = _("Rename model type")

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

                for mnode in conf.get_active_project().meetings:
                    if mnode.mtyp == oldmtyp:
                        mnode.mtyp = newmtyp
                conf.get_active_project().meetings.update_core_buffers()

                # Move the blockers; an existing one on the new key wins.
                blockers = conf.get_active_project().mblocker.blockers
                for block_id in list(blockers):
                    mtyp, start, end = block_id
                    if mtyp == oldmtyp:
                        comment = blockers.pop(block_id)
                        blockers.setdefault((newmtyp, start, end), comment)
                conf.get_active_project().mblocker.update_core_buffers()

                self.is_modify = True  # mark modification
        dlg.Destroy()

    def delete_items(self, evt: wx.CommandEvent | None) -> None:
        """Delete the selected models and their blockers.

        Their meetings lose the model type, unless there is already one
        without type at the same time.
        """
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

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

            meetings = conf.get_active_project().meetings
            idns = {mnode.get_id() for mnode in meetings}
            for mnode in meetings:
                # Date and type identify a meeting; a second one would be lost
                if mnode.mtyp in itemnames and (mnode.dt, 0) not in idns:
                    mnode.mtyp = 0
                    idns.add(mnode.get_id())
            meetings.update_core_buffers()

            # Drop their blockers; type 0 would block all meetings.
            blockers = conf.get_active_project().mblocker.blockers
            for block_id in list(blockers):
                if block_id[0] in itemnames:
                    del blockers[block_id]
            conf.get_active_project().mblocker.update_core_buffers()

            self.is_modify = True  # mark modification

    def close_window(
        self,
        evt: wx.Event | None,
        returnid: int | None = None,
    ) -> None:
        """Save the size and end the dialog with ``returnid``."""
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(returnid or (evt.GetId() if evt else wx.ID_CANCEL))
        else:
            self.Destroy()

    # ========== #

    def update_list(self) -> None:
        """Fill the list with the models."""
        data = sorted(conf.get_active_project().mmodels.models.items())
        self.modellist.update_list(data)
        self.modellist.SetFocus()

    def edit_model(self, mtyp: str) -> bool:
        """Let the user edit model ``mtyp``; return whether it was changed."""
        mmodels = conf.get_active_project().mmodels.models
        dlg = mmodeleditdlg.MModelEditDialog(self, mtyp, mmodels[mtyp])
        changed = dlg.ShowModal() == wx.ID_OK and dlg.is_modify
        if changed:
            mmodels[mtyp] = dlg.get_model()
            self.is_modify = True  # mark modification
        dlg.Destroy()
        return changed

    def is_name_existing(self, typ: str) -> bool:
        """Return `True` and tell the user, if model ``typ`` exists."""
        if typ not in conf.get_active_project().mmodels.models:
            return False
        msgdlg = wx.MessageDialog(
            self,
            _("The item exists already!"),
            _("Error"),
            wx.OK | wx.ICON_ERROR,
        )
        msgdlg.ShowModal()
        return True
