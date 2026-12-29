"""A dialog to edit the nodes of a meeting model."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import wx
import wx.dataview
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.ui import basetree, imglib, scheduletree
from tmorganizer.ui.dialogs import nodeeditdlg
from tmorganizer.ui.panels import nodepanel

if TYPE_CHECKING:
    from collections.abc import Sequence

    from tmorganizer.core import units

# Like the schedule tree, but models have no date and no notifications
COLUMNS = (
    basetree.Column(
        _("Title"),
        210,
        wx.ALIGN_LEFT,
        getter=lambda d: d.get_trimmed_title(t_mode=2),
    ),
    *(c for c in scheduletree.COLUMNS[1:] if c.label != _("Notified at")),
)

# ============================================================================ #
# Tree


class MModelTree(basetree.BaseTree):
    """Tree of a meeting model."""

    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent)
        self.create_columns(COLUMNS)
        self.update_model(scheduletree.NodeTreeModel(basetree.Level(), COLUMNS))

    # ========== #

    def update_tree(self, mmodel: units.MNode) -> None:
        """Rebuild the tree from ``mmodel`` and expand it."""
        level = scheduletree.build_levels([mmodel])
        self.update_model(scheduletree.NodeTreeModel(level, COLUMNS))
        self.expand_all()


# ============================================================================ #
# Panel


class MModelPanel(nodepanel.NodePanel):
    """Panel with the tree of a meeting model and its commands."""

    def __init__(self, parent: wx.Window, mmodel: units.MNode) -> None:
        """Edit ``mmodel`` in place."""
        super().__init__(parent)

        self.mmodel = mmodel
        self.is_modify = False

        self.mmodeltree = MModelTree(self)
        self.mmodeltree.SetMinSize(dlu(self, (350, 150)))
        self.init_tree(self.mmodeltree)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.mmodeltree, 1, wx.EXPAND)
        self.SetSizer(sizer)

        self.mmodeltree.update_tree(mmodel)
        self.mmodeltree.select_to_data([mmodel])

    # ========== #

    @override
    def popup_tree(self, evt: wx.dataview.DataViewEvent) -> None:
        """Show the context menu of the tree."""
        treeitem = evt.GetItem()
        if not treeitem:
            return

        is_single = self.mmodeltree.GetSelectedItemsCount() == 1
        is_subnode = self.mmodeltree.item_to_level(treeitem).pos > 1

        popupmenu = wx.Menu()
        for entry in (
            (_("Edit") + "\tF2", self.edit_nodes, True),
            (
                _("Duplicate for new room") + "\tCtrl+D",
                self.duplicate_nodes,
                is_subnode,
            ),
            None,
            (
                _("Paste new nodes") + "\tCtrl+I",
                self.paste_new_nodes,
                is_single,
            ),
            None,
            (_("Cut") + "\tCtrl+X", self.cut_nodes, is_subnode),
            (_("Copy") + "\tCtrl+C", self.copy_nodes, is_subnode),
            (
                _("Paste") + "\tCtrl+V",
                self.paste_nodes,
                is_single and bool(self.copybuf),
            ),
            None,
            (_("Clear/Delete") + "\tDel", self.delete_nodes, True),
        ):
            if entry is None:
                popupmenu.AppendSeparator()
                continue
            label, handler, enable = entry
            item = wx.MenuItem(popupmenu, -1, label)
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, handler, item)
            item.Enable(enable)

        self.PopupMenu(popupmenu)
        popupmenu.Destroy()
        evt.Skip()

    # ========== #

    @override
    def nodes_changed(
        self,
        select: Sequence[units.Node] = (),
        tree_only_refresh: bool = False,
        alist: bool = True,
    ) -> None:
        """Update the tree and mark the model as modified."""
        if tree_only_refresh:
            self.mmodeltree.refresh_tree()
        else:
            self.mmodeltree.update_tree(self.mmodel)
            self.mmodeltree.select_to_data(select or [self.mmodel])
        self.is_modify = True

    @override
    def create_edit_dialog(
        self, nodes: Sequence[units.Node]
    ) -> nodeeditdlg.NodeEditDialog:
        """Return the dialog to edit ``nodes`` without their date."""
        return nodeeditdlg.NodeEditDialog(self, nodes, is_mmodel=True)


# ============================================================================ #
# Dialog


class MModelEditDialog(wx.Dialog):
    """Dialog to edit a copy of a meeting model."""

    def __init__(
        self, parent: wx.Window, name: str, mmodel: units.MNode
    ) -> None:
        """Edit a copy of ``mmodel``; ``name`` is shown in the title."""
        super().__init__(
            parent,
            -1,
            "{} - {}".format(_("Edit meeting model"), name),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.panel = MModelPanel(self, mmodel.get_deepcopy())

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        for name, label, handler in (
            ("add", _("Paste new nodes"), self.panel.paste_new_nodes),
            ("edit", _("Edit"), self.panel.edit_nodes),
            (
                "door-duplicate",
                _("Duplicate for new room"),
                self.panel.duplicate_nodes,
            ),
            ("delete", _("Clear/Delete"), self.panel.delete_nodes),
        ):
            if name == "delete":
                self.tb1.AddSeparator()
            item = self.tb1.AddTool(-1, "", imglib.bundle(name), label)
            self.Bind(wx.EVT_TOOL, handler, item)
        self.tb1.Realize()

        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        self.Bind(wx.EVT_CLOSE, self.cancel)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.cancel, self.btn_close)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 20)
        sizer.Add(wx.Size(40, -1), 1, wx.EXPAND)
        sizer.Add(self.btn_ok, 0, wx.EXPAND | wx.RIGHT, 5)
        sizer.Add(self.btn_close, 0, wx.EXPAND)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.panel, 1, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)

        self.SetSizerAndFit(sizer2)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)
        self.panel.mmodeltree.SetFocus()

    # ========== #

    @property
    def is_modify(self) -> bool:
        """Whether the copy was changed."""
        return self.panel.is_modify

    # ========== #

    def commit(self, evt: wx.CommandEvent | None) -> None:
        self.close_window(wx.ID_OK)

    def cancel(self, evt: wx.Event | None) -> None:
        """Close without the changes, if the user agrees to drop them."""
        if self.is_modify:
            msgdlg = wx.MessageDialog(
                self,
                _("Discard the changes?"),
                _("Discard?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
            )
            if msgdlg.ShowModal() != wx.ID_YES:
                return
        self.close_window(wx.ID_CANCEL)

    def close_window(self, returnid: int) -> None:
        """Save the size and end the dialog with ``returnid``."""
        conf.opt["dimensions"].save_dim(self)
        self.EndModal(returnid)

    # ========== #

    def get_mmodel(self) -> units.MNode:
        """Return the edited copy."""
        return self.panel.mmodel
