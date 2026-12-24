"""The schedule panel of the main view: all nodes, grouped by years."""

from __future__ import annotations

from typing import TYPE_CHECKING

import ablib.etc
import ablib.ui.msgdialog
import wx
import wx.dataview
from ablib.ui.scaling import dlu

from tmorganizer import conf, mailing, printing
from tmorganizer.core import units
from tmorganizer.ui import scheduletree
from tmorganizer.ui.dialogs import (
    addmeetingdlg,
    blockereditdlg,
    nodeeditdlg,
    pastedlg,
    renamedlg,
)
from tmorganizer.ui.manager import studentmanager
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame

# ============================================================================ #
# Panel


class SchedulePanel(wx.Panel):
    """Panel with the schedule tree and its node commands."""

    def __init__(self, parent: BaseFrame) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent  # mainwin; must be instance of mainwin.BaseFrame

        self.copybuf = None

        self.scheduletree = scheduletree.ScheduleTree(self, self.parent)
        self.scheduletree.Bind(
            wx.dataview.EVT_DATAVIEW_ITEM_ACTIVATED, self.edit_nodes
        )
        self.scheduletree.Bind(
            wx.dataview.EVT_DATAVIEW_SELECTION_CHANGED, self.sel_changed
        )
        self.scheduletree.Bind(
            wx.dataview.EVT_DATAVIEW_ITEM_CONTEXT_MENU, self.popup_tree
        )

        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.scheduletree, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(sizer)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Handle the shortcuts for copy, cut, paste, delete and edit."""
        key = evt.GetKeyCode()
        if evt.ControlDown():
            if key == ord("C"):
                self.copy_nodes(None)
            elif key == ord("D"):
                self.duplicate_nodes(None)
            elif key == ord("I"):
                self.paste_new_nodes(None)
            elif key == ord("V"):
                self.paste_nodes(None)
            elif key == ord("X"):
                self.cut_nodes(None)
        elif key == wx.WXK_DELETE:
            self.delete_nodes(None)
        elif key == wx.WXK_F2:
            self.edit_nodes(None)
        evt.Skip()

    # ========== #

    def popup_tree(self, evt: wx.dataview.DataViewEvent) -> None:
        """Show the context menu of the tree."""
        win = self.scheduletree
        win.SetFocus()

        treeitem = evt.GetItem()
        if not treeitem:
            return

        selcount = win.GetSelectedItemsCount()
        level = win.item_to_level(treeitem)

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit") + "\tF2")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.edit_nodes, item)

        item = wx.MenuItem(popupmenu, -1, _("Swap"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.swap_nodes, item)
        item.Enable(selcount == 2)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Block"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.block_node, item)
        item.Enable(
            level.pos == 1
            and selcount == 1
            and not level.get_data().is_blocked()
        )

        item = wx.MenuItem(popupmenu, -1, _("Add new meetings"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.add_new_meetings, item)
        item.Enable(level.pos == 1)

        item = wx.MenuItem(popupmenu, -1, _("Save as meeting model"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.save_as_meeting_model, item)
        item.Enable(level.pos == 1 and selcount == 1)

        item = wx.MenuItem(
            popupmenu, -1, _("Duplicate for new room") + "\tCtrl+D"
        )
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.duplicate_nodes, item)
        item.Enable(level.pos > 1)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Paste new nodes") + "\tCtrl+I")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.paste_new_nodes, item)
        item.Enable(selcount == 1)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Cut") + "\tCtrl+X")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.cut_nodes, item)
        item.Enable(level.pos > 1)

        item = wx.MenuItem(popupmenu, -1, _("Copy") + "\tCtrl+C")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.copy_nodes, item)
        item.Enable(level.pos > 1)

        item = wx.MenuItem(popupmenu, -1, _("Paste") + "\tCtrl+V")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.paste_nodes, item)
        item.Enable(selcount == 1 and bool(self.copybuf))

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Clear/Delete") + "\tDel")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.delete_nodes, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Name in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.show_names_in_student_manager, item)

        item = wx.MenuItem(popupmenu, -1, _("Assistant in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.show_ass_in_student_manager, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Send e-mail notification"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.send_email_notification, item)

        item = wx.MenuItem(popupmenu, -1, _("Copy assignments to clipboard"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.copy_assignment_to_clp, item)

        popupmenu.AppendSeparator()
        submenu2 = wx.Menu()
        self.print_submenu(submenu2)
        item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu2)
        popupmenu.Append(item)
        item.Enable(bool(selcount))

        self.PopupMenu(popupmenu)
        popupmenu.Destroy()
        evt.Skip()

    def sel_changed(self, evt: wx.dataview.DataViewEvent) -> None:
        """Update the other views after the selection changed."""
        if (
            not self.scheduletree.IsFrozen()
            and not self.scheduletree.is_dragging()
        ):

            def _reset() -> None:
                sel = self.scheduletree.get_selected_levels_data()
                lastsel = self.parent.globsel.get("tree")
                if sel != lastsel:
                    # Currently this explicit refresh call is necessary,
                    # because of the last-row-remains-unrefreshed bug
                    self.scheduletree.Refresh()
                    self.parent.globsel = {"tree": sel}
                    self.parent.update_main_view(tree=False, alist=False)

            wx.CallAfter(_reset)
        evt.Skip()

    def edit_nodes(
        self, evt: wx.CommandEvent | wx.dataview.DataViewEvent | None
    ) -> None:
        """Edit the selected nodes in the node dialog."""
        nodes = self.scheduletree.get_selected_levels_data()
        if not nodes:
            return

        dlg = nodeeditdlg.NodeEditDialog(self, nodes)
        if dlg.ShowModal() == wx.ID_OK:
            # Nodes are updated inside dialog!
            conf.get_active_project().meetings.update_core_buffers()
            self.parent.update_main_view(tree_only_refresh=True)
            self.parent.set_modify(True)
            self.reset_copy_buffer()
        dlg.Destroy()

    def swap_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Swap the two selected nodes."""
        nodes = self.scheduletree.get_selected_levels_data()
        if len(nodes) != 2 or not self.scheduletree.swap_nodes(*nodes):
            return

        conf.get_active_project().meetings.update_core_buffers()

        # Set modify state, update allocationlist and refresh tree items
        self.scheduletree.refresh_tree_selection()
        self.parent.update_main_view(tree=False)
        self.parent.set_modify(True)

    def block_node(self, evt: wx.CommandEvent | None) -> None:
        """Block the selected meeting; optionally clear its names."""
        nodes = self.scheduletree.get_selected_levels_data()
        if not nodes:
            return

        node = nodes[0]
        mtyp = node.get_mtyp()
        if mtyp is None or node.is_blocked():
            return

        start = node.get_dt().date()
        end = start

        dlg = blockereditdlg.BlockerEditDialog(
            self, _("Block meeting"), mtyp=mtyp, start=start, end=end
        )
        dlg.disable_mtyp_and_dates_edit()
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        comment = dlg.get_comment()
        dlg.Destroy()

        block_id = (mtyp, start, end)
        conf.get_active_project().mblocker.blockers[block_id] = comment
        conf.get_active_project().mblocker.update_core_buffers()

        occupied = set()
        if node.has_name() or node.assistants:
            occupied.add(node)
        for subnode in node.iter_all():
            if subnode.has_name() or subnode.assistants:
                occupied.add(node)
                break
        if occupied:
            msg = _(
                "The meeting has already allocated names.\n"
                "Clear names at blocking?"
            )
            msgdlg = wx.MessageDialog(
                self,
                msg,
                _("Clear names?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
            )
            if msgdlg.ShowModal() == wx.ID_YES:
                node.clear()
                for subnode in node.iter_all():
                    subnode.clear()
                conf.get_active_project().meetings.update_core_buffers()

        self.parent.update_main_view()
        self.scheduletree.select_to_data(nodes)
        self.parent.set_modify(True)

    def add_new_meetings(self, evt: wx.CommandEvent | None) -> None:
        """Add meetings from a model, defaulting to the selected dates."""
        # Determine low and high date, if there is data
        cursel = sorted(
            self.scheduletree.get_selected_levels_data(),
            key=lambda o: o.get_dt(),
        )
        dlow = dhigh = None
        if cursel:
            dlow, dhigh = cursel[0].get_dt(), cursel[-1].get_dt()

        dlg = addmeetingdlg.AddMeetingDialog(self, dlow, dhigh)
        if dlg.ShowModal() == wx.ID_OK:
            mmodel_name = dlg.get_mmodel_item()[0]
            meetings = dlg.get_new_meetings()
            if dlg.is_modify:
                # If a new meeting model was added within the dialog.
                self.parent.set_modify(True)

            new_meetings = []
            exist_meetings = []
            for meeting in meetings:
                if conf.get_active_project().meetings.has(meeting):
                    exist_meetings.append(meeting)
                else:
                    new_meetings.append(meeting)
                    conf.get_active_project().meetings.set(meeting)

            self.parent.update_meeting_context(mmodel_name)
            if new_meetings:
                self.parent.update_main_view()
                self.scheduletree.select_to_data(new_meetings)
                self.parent.set_modify(True)

            msg = ngettext(
                "One new meeting added!",
                "{num} new meetings added!",
                len(new_meetings),
            ).format(num=len(new_meetings))
            if exist_meetings:
                msg += "\n" + ngettext(
                    "One meeting is ignored, because it exist already!",
                    "{num} meetings are ignored, because they exist already!",
                    len(exist_meetings),
                ).format(num=len(exist_meetings))
            msgdlg = wx.MessageDialog(
                self,
                msg,
                _("Report"),
                wx.OK | wx.ICON_INFORMATION,
            )
            msgdlg.ShowModal()

        dlg.Destroy()

    def save_as_meeting_model(self, evt: wx.CommandEvent | None) -> None:
        """Save the selected meeting as a meeting model."""
        node = self.scheduletree.get_selected_level_data()
        if not isinstance(node, units.MNode):
            return

        curmtyp = node.mtyp
        if not curmtyp or not isinstance(curmtyp, str):
            curmtyp = _("New model")

        dlg = renamedlg.NameDialog(
            self,
            _("Add meeting model"),
            curmtyp,
            checkbox=_("Without student dependent attributes"),
        )
        if dlg.ShowModal() == wx.ID_OK:
            mtyp = dlg.get_value()
            clearnames = dlg.get_check_box1_value()

            # Name conflict message
            exist = mtyp in conf.get_active_project().mmodels.models
            if exist:
                msg = _("The model '{typ}' exist already.\nOverwrite?").format(
                    typ=mtyp
                )
                msgdlg = wx.MessageDialog(
                    self,
                    msg,
                    _("Overwrite?"),
                    wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
                )
                if msgdlg.ShowModal() != wx.ID_YES:
                    dlg.Destroy()
                    return

            newmnode = node.get_deepcopy()
            newmnode.dt = conf.MIN_OUT_DATE
            newmnode.mtyp = mtyp

            if clearnames:
                newmnode.clear()
                for node in newmnode.iter_all():
                    node.clear()

            # Connect and update
            conf.get_active_project().mmodels.models[mtyp] = newmnode
            self.parent.set_modify(True)

            if not exist:
                self.parent.update_meeting_context()

        dlg.Destroy()

    def paste_new_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Insert new empty nodes at the selected node."""
        node = self.scheduletree.get_selected_level_data()
        if not node:
            return

        pos = self.scheduletree.get_selected_item_rect(True).GetPosition()
        dlg = pastedlg.PasteDialog(
            self,
            _("Paste new nodes"),
            _("Paste:"),
            True,
            wx.Point(pos.x + 200, pos.y + 50),
        )
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        dlg.Destroy()

        amount = dlg.get_amount()
        inodetype = dlg.get_ntyp()
        pmode = dlg.get_pmode()
        nodetitle = dlg.get_title()
        parentnode, ppos = self.get_paste_reference(node, pmode, True)
        if parentnode is None or ppos is None or inodetype is None:
            return

        newnodes = []
        for i in range(amount):
            newnode = inodetype(title=nodetitle)
            parentnode.add_child(newnode, ppos + i)
            newnodes.append(newnode)

        conf.get_active_project().meetings.update_core_buffers()
        self.parent.update_main_view(alist=False)
        self.scheduletree.select_to_data(newnodes)
        self.parent.set_modify(True)

    def duplicate_nodes(self, evt: wx.CommandEvent | None) -> None:
        """Duplicate the selected assignments for another room."""
        nodes = self.scheduletree.get_selected_levels_data()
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
            conf.get_active_project().meetings.update_core_buffers()
            self.parent.update_main_view()
            self.scheduletree.select_to_data(duplicates)
            self.parent.set_modify(True)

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
        nodes = self.scheduletree.get_selected_levels_data()
        if not nodes:
            return

        msg = ngettext(
            "Clear the object?", "Clear {num} objects?", len(nodes)
        ).format(num=len(nodes))
        msg += "\n" + _("It resets all student dependent attributes.")
        cbox = _("Delete completely")
        msgdlg = ablib.ui.msgdialog.MsgDlg(
            self.parent,
            msg,
            _("Clear/Delete?"),
            checks=[(cbox, False)],
            style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        msgdlg.SetMinSize(dlu(self, (175, -1)))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() == wx.ID_YES:
            delete_all = msgdlg.get_check_box_state(0)

            if delete_all:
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
                topnodes = self.scheduletree.get_selected_top_levels_data()
                for node in topnodes:
                    if isinstance(node, units.MNode):
                        conf.get_active_project().meetings.delete(node)
                    elif node.parent:
                        node.parent.delete_child(node)
                conf.get_active_project().meetings.update_core_buffers()
                self.parent.update_main_view()
                self.reset_copy_buffer()

            else:
                for node in nodes:
                    node.clear()
                conf.get_active_project().meetings.update_core_buffers()
                self.parent.update_main_view(tree_only_refresh=True)

            self.parent.set_modify(True)

    def copy_nodes(
        self, evt: wx.CommandEvent | None, do_copy: bool = True
    ) -> None:
        """Put the selected top nodes into the copy buffer.

        Without ``do_copy``, they are marked as cut; pasting then moves them.
        """
        topnodes = self.scheduletree.get_selected_top_levels_data()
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
        node = self.scheduletree.get_selected_level_data()
        if not self.copybuf or not node:
            return

        pastenodes, do_copy = self.copybuf

        pos = self.scheduletree.get_selected_item_rect(True).GetPosition()
        msg = ngettext(
            "Paste node:", "Paste {num} nodes:", len(pastenodes)
        ).format(num=len(pastenodes))
        dlg = pastedlg.PasteDialog(
            self, _("Paste"), msg, False, wx.Point(pos.x + 200, pos.y + 50)
        )
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        dlg.Destroy()

        pmode = dlg.get_pmode()
        parentnode, ppos = self.get_paste_reference(node, pmode, True)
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

        conf.get_active_project().meetings.update_core_buffers()
        self.parent.update_main_view()
        self.scheduletree.select_to_data(pastenodes)
        self.parent.set_modify(True)

    def send_email_notification(self, evt: wx.CommandEvent | None) -> None:
        """Send notifications for the selected nodes."""
        nodes = self.scheduletree.get_selected_levels_data()
        server = mailing.EmailNotification(self.parent)
        if server.arrange_and_send(nodes, True):
            self.scheduletree.refresh_tree_selection()
            self.parent.set_modify(True)

    def copy_assignment_to_clp(self, evt: wx.CommandEvent | None) -> None:
        """Copy the info of the selected nodes to the clipboard."""
        nodes = self.scheduletree.get_selected_levels_data()
        ubase.set_clipbrd_text("\n".join(n.get_info_str() for n in nodes))

    def show_names_in_student_manager(self, evt: wx.CommandEvent) -> None:
        """Open the student manager with the names of the selection."""
        names = []
        for node in self.scheduletree.get_selected_levels_data():
            if node.has_name():
                names.append(node.get_name_str())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.parent.update_main_view(tree_only_refresh=True)
                self.parent.set_modify()
            dlg.Destroy()

    def show_ass_in_student_manager(self, evt: wx.CommandEvent | None) -> None:
        """Open the student manager with the assistants of the selection."""
        names = []
        for node in self.scheduletree.get_selected_levels_data():
            if node.assistants:
                names.extend(node.get_assistants_str_list())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.parent.update_main_view(tree_only_refresh=True)
                self.parent.set_modify()
            dlg.Destroy()

    # ========== #

    def choose_print_template(self, evt: wx.CommandEvent | None) -> None:
        """Print the selected nodes."""
        nodes = self.scheduletree.get_selected_levels_data()
        title = _("Print")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it()

    ### TESTING NEW PRINT FUNCTIONALITY ###
    def choose_print_template_new(self, evt: wx.Event) -> None:
        """Print the selected nodes with the Jinja templates; experimental."""
        nodes = self.scheduletree.get_selected_levels_data()
        title = _("Print")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it_new()

    def print_range(self, evt: wx.CommandEvent | None) -> None:
        """Print the whole weeks of the selected nodes."""
        nodes = self.scheduletree.get_selected_levels_data()
        title = _("Print range")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(whole_weeks=True)

    def save_as_xml_file(self, evt: wx.CommandEvent | None) -> None:
        """Save the selected nodes as print XML."""
        nodes = self.scheduletree.get_selected_levels_data()
        title = _("Save as XML file")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(xml_output=True)

    # ========== #

    def print_submenu(self, popupmenu: wx.Menu) -> None:
        """Fill ``popupmenu`` with the print commands."""
        item = wx.MenuItem(popupmenu, -1, _("Print...") + "\tCtrl+P")
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.choose_print_template, item)

        item = wx.MenuItem(popupmenu, -1, _("Print range..."))
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.print_range, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Save as XML file..."))
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.save_as_xml_file, item)

    def update_tree(
        self, year: int | None, meeting_types: list[int | str] | None = None
    ) -> None:
        """Show the meetings of ``year``, filtered by ``meeting_types``."""
        if meeting_types is None:
            meeting_types = []
        meetings = []
        if year is not None:  # None before a project sets its year
            meetings = conf.get_active_project().meetings.get2year(
                year, conf.opt["display/scopeExtn"], meeting_types
            )
        self.scheduletree.update_tree(meetings)
        self.update_statusbar_info_to_item()

    def update_statusbar_info_to_item(self) -> None:
        """Show path and id of the selected node in the status bar."""
        sel = self.scheduletree.GetSelections()
        path = ""
        ridstr = _("None")
        if len(sel) == 1:
            level = self.scheduletree.item_to_level(sel[0])
            node = level.get_data()

            parts = []
            while level.parent:
                parts.append(level.get_data().get_trimmed_title(1))
                level = level.parent
            path = " / ".join(parts[::-1])

            ridstr = node.get_relation_id_str()
        else:
            path = f"{len(sel)} " + _("objects")

        self.parent.sb.SetStatusText(path, 0)
        self.parent.sb.SetStatusText(_("Id: {}").format(ridstr), 1)
        self.parent.sb.fit_fields(1, space=dlu(self, 8), maxsize=dlu(self, 125))

    def reset_copy_buffer(self) -> None:
        self.copybuf = None

    # ========== #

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
