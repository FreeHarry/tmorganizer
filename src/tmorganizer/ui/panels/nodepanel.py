"""The base panel for editing nodes in a tree."""

from __future__ import annotations

from typing import TYPE_CHECKING

import ablib.ui.msgdialog
import wx
import wx.dataview
from ablib.ui.scaling import dlu

from tmorganizer.core import units
from tmorganizer.ui.dialogs import nodeeditdlg, pastedlg

if TYPE_CHECKING:
    from collections.abc import Sequence

    from tmorganizer.ui import basetree

# ============================================================================ #
# Panel


class NodePanel(wx.Panel):
    """Panel with the commands to edit the nodes of a tree.

    Subclasses call :meth:`init_tree` at construction and implement
    :meth:`popup_tree` and :meth:`nodes_changed`.
    """

    # Whether meeting nodes can be deleted; then implement delete_meeting
    can_delete_meetings = False

    # Set by init_tree
    tree: basetree.BaseTree

    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent, -1)

        # The nodes to paste and whether to copy them; else they are moved
        self.copybuf: tuple[list[units.Node], bool] | None = None

        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Handle the shortcuts for copy, cut, paste, delete and edit."""
        key = evt.GetKeyCode()
        if evt.ControlDown():
            commands = {
                ord("C"): self.copy_nodes,
                ord("D"): self.duplicate_nodes,
                ord("I"): self.paste_new_nodes,
                ord("V"): self.paste_nodes,
                ord("X"): self.cut_nodes,
            }
        else:
            commands = {
                wx.WXK_DELETE: self.delete_nodes,
                wx.WXK_F2: self.edit_nodes,
            }
        command = commands.get(key)
        if command:
            command(None)  # no Skip: GTK would send the key again
        else:
            evt.Skip()

    def popup_tree(self, evt: wx.dataview.DataViewEvent) -> None:
        """Show the context menu of the tree."""
        raise NotImplementedError

    def edit_nodes(
        self, evt: wx.CommandEvent | wx.dataview.DataViewEvent | None
    ) -> None:
        """Edit the selected nodes in the node dialog."""
        nodes = self.tree.get_selected_levels_data()
        if not nodes:
            return

        dlg = self.create_edit_dialog(nodes)
        if dlg.ShowModal() == wx.ID_OK:
            # Nodes are updated inside dialog!
            self.nodes_changed(tree_only_refresh=True)
            self.reset_copy_buffer()
        dlg.Destroy()

    def paste_new_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Insert new empty nodes at the selected node."""
        node = self.tree.get_selected_level_data()
        if not node:
            return

        pos = self.tree.get_selected_item_rect(True).GetPosition()
        dlg = pastedlg.PasteDialog(
            self,
            _("Paste new nodes"),
            _("Paste:"),
            True,
            wx.Point(pos.x + 200, pos.y + 50),
        )
        parentnode, ppos = self.ask_paste_reference(dlg, node)
        amount = dlg.get_amount()
        inodetype = dlg.get_ntyp()
        nodetitle = dlg.get_title()
        dlg.Destroy()
        if parentnode is None or ppos is None or inodetype is None:
            return

        newnodes = []
        for i in range(amount):
            newnode = inodetype(title=nodetitle)
            parentnode.add_child(newnode, ppos + i)
            newnodes.append(newnode)

        self.nodes_changed(newnodes, alist=False)

    def duplicate_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Duplicate the selected assignments for another room."""
        nodes = self.tree.get_selected_levels_data()
        if not nodes:
            return

        duplicates = []
        illegal = []
        for node in nodes:
            if isinstance(node, units.JNode):
                dnode = node.build_duplicate()
                if dnode:
                    duplicates.append(dnode)
                    continue
            illegal.append(node)

        if duplicates:
            self.nodes_changed(duplicates)

        if illegal:
            msg = _("Only assignment nodes can have duplicates (maximum 2).")
            msg += "\n" + ngettext(
                "One selected node is ignored!",
                "{num} selected nodes are ignored!",
                len(illegal),
            ).format(num=len(illegal))
            msgdlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
            )
            msgdlg.ShowModal()

    def delete_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Clear the selected nodes, or delete them after a second query."""
        nodes = self.tree.get_selected_levels_data()
        if not nodes:
            return

        msg = ngettext(
            "Clear the object?", "Clear {num} objects?", len(nodes)
        ).format(num=len(nodes))
        msg += "\n" + _("It resets all student dependent attributes.")
        deletable = self.can_delete_meetings or not any(
            isinstance(node, units.MNode) for node in nodes
        )
        checks = [(_("Delete completely"), False)] if deletable else []
        msgdlg = ablib.ui.msgdialog.MsgDlg(
            self.GetTopLevelParent(),
            msg,
            _("Clear/Delete?"),
            checks=checks,
            style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        msgdlg.SetMinSize(dlu(self, (175, -1)))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        if deletable and msgdlg.get_check_box_state(0):
            # Second user query for safety
            msg = ngettext(
                "Delete the object completely?",
                "Delete {num} objects completely?",
                len(nodes),
            ).format(num=len(nodes))
            msgdlg2 = wx.MessageDialog(
                self,
                msg,
                _("Delete completely?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
            )
            if msgdlg2.ShowModal() != wx.ID_YES:
                return

            # Delete the top nodes
            for node in self.tree.get_selected_top_levels_data():
                if isinstance(node, units.MNode):
                    self.delete_meeting(node)
                elif node.parent:
                    node.parent.delete_child(node)
            self.nodes_changed()
            self.reset_copy_buffer()
        else:
            for node in nodes:
                node.clear()
            self.nodes_changed(tree_only_refresh=True)

    def copy_nodes(
        self, evt: wx.CommandEvent | None, do_copy: bool = True
    ) -> None:
        """Put the selected top nodes into the copy buffer.

        Without ``do_copy``, they are marked as cut; pasting then moves them.
        """
        topnodes = self.tree.get_selected_top_levels_data()
        if not topnodes:
            return

        for node in topnodes:
            if isinstance(node, units.MNode):
                msg = _(
                    "The selection contains Meeting nodes.\n"
                    "Copy and cut is not possible!"
                )
                msgdlg = wx.MessageDialog(
                    self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
                )
                msgdlg.ShowModal()
                return

        self.copybuf = (topnodes, do_copy)

    def cut_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Put the selected top nodes into the copy buffer, to move them."""
        self.copy_nodes(None, False)

    def paste_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Paste the buffered nodes before, in or after the selected node."""
        node = self.tree.get_selected_level_data()
        if not self.copybuf or not node:
            return

        pastenodes, do_copy = self.copybuf

        pos = self.tree.get_selected_item_rect(True).GetPosition()
        msg = ngettext(
            "Paste node:", "Paste {num} nodes:", len(pastenodes)
        ).format(num=len(pastenodes))
        dlg = pastedlg.PasteDialog(
            self, _("Paste"), msg, False, wx.Point(pos.x + 200, pos.y + 50)
        )
        parentnode, ppos = self.ask_paste_reference(dlg, node)
        dlg.Destroy()
        if parentnode is None or ppos is None:
            return

        if do_copy:
            # When copying: duplicate the nodes before pasting
            pastenodes = [n.get_deepcopy() for n in pastenodes]
        else:
            # When cutting: check self-liquidating collision
            checknode = parentnode
            while checknode:
                if checknode in pastenodes:
                    msg = _("Illegal operation: Destination inside source!")
                    msgdlg = wx.MessageDialog(
                        self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
                    )
                    msgdlg.ShowModal()
                    return
                checknode = checknode.parent

        for i, pastenode in enumerate(pastenodes):
            if not do_copy:
                if pastenode.parent == parentnode and pastenode.pos < ppos:
                    ppos -= 1  # correct pos when cutting, if parents equal
                if pastenode.parent:
                    pastenode.parent.delete_child(pastenode)
            parentnode.add_child(pastenode, ppos + i)

        if not do_copy:
            self.reset_copy_buffer()

        self.nodes_changed(pastenodes)

    # ========== #

    def init_tree(self, tree: basetree.BaseTree) -> None:
        """Use ``tree``, a child of this panel, for the commands."""
        self.tree = tree
        tree.Bind(wx.dataview.EVT_DATAVIEW_ITEM_ACTIVATED, self.edit_nodes)
        tree.Bind(wx.dataview.EVT_DATAVIEW_ITEM_CONTEXT_MENU, self.popup_tree)

    def nodes_changed(
        self,
        select: Sequence[units.Node] = (),
        tree_only_refresh: bool = False,
        alist: bool = True,
    ) -> None:
        """Update the views after a command and mark the data as modified.

        ``select`` are the nodes to select. With ``tree_only_refresh``, the tree
        keeps its items. Without ``alist``, the allocations are unchanged.
        """
        raise NotImplementedError

    def delete_meeting(self, node: units.MNode) -> None:
        """Delete a meeting; see :attr:`can_delete_meetings`."""
        raise NotImplementedError

    def create_edit_dialog(
        self, nodes: Sequence[units.Node]
    ) -> nodeeditdlg.NodeEditDialog:
        """Return the dialog to edit ``nodes``."""
        return nodeeditdlg.NodeEditDialog(self, nodes)

    def reset_copy_buffer(self) -> None:
        self.copybuf = None

    # ========== #

    def ask_paste_reference(
        self, dlg: pastedlg.PasteDialog, node: units.Node
    ) -> tuple[units.Node, int] | tuple[None, None]:
        """Show ``dlg`` until its paste mode is allowed at ``node``.

        The dialog keeps its values. Return the parent and position for pasting,
        or (`None`, `None`) if the user cancels.
        """
        while dlg.ShowModal() == wx.ID_OK:
            parentnode, ppos = self.get_paste_reference(
                node, dlg.get_pmode(), True
            )
            if parentnode is not None and ppos is not None:
                return parentnode, ppos
        return None, None

    def get_paste_reference(
        self,
        node: units.Node,
        pmode: int,
        show_err_msg: bool = False,
    ) -> tuple[units.Node, int] | tuple[None, None]:
        """Return the parent and position for pasting at ``node``.

        ``pmode`` is 0 for before, 1 for in and 2 for after the node. If it is
        not allowed there, return (`None`, `None`); ``show_err_msg`` also tells
        the user.
        """
        reference: tuple[units.Node, int] | tuple[None, None] = (None, None)
        if isinstance(node.parent, units.JNode):
            pass  # forbid paste into a jnode!
        elif pmode == 0:  # before
            if node.parent:
                reference = node.parent, node.pos
        elif pmode == 1:  # in
            if not isinstance(node, units.JNode):
                reference = node, len(node.children)
        elif pmode == 2 and node.parent:  # after
            reference = node.parent, node.pos + 1

        if show_err_msg and reference[0] is None:
            msg = _("Chosen paste mode not allowed on this position!")
            msgdlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
            )
            msgdlg.ShowModal()

        return reference
