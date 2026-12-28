"""The schedule panel of the main view: all nodes, grouped by years."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import wx
import wx.dataview
from ablib.ui.scaling import dlu

from tmorganizer import conf, mailing, printing
from tmorganizer.core import units
from tmorganizer.ui import scheduletree
from tmorganizer.ui.dialogs import (
    addmeetingdlg,
    blockereditdlg,
    renamedlg,
)
from tmorganizer.ui.manager import studentmanager
from tmorganizer.ui.panels import nodepanel
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Sequence

    from tmorganizer.ui.mainwin import BaseFrame

# ============================================================================ #
# Panel


class SchedulePanel(nodepanel.NodePanel):
    """Panel with the schedule tree and its node commands."""

    can_delete_meetings = True

    def __init__(self, parent: BaseFrame) -> None:
        super().__init__(parent)

        # Variables
        self.parent = parent  # mainwin; must be instance of mainwin.BaseFrame

        self.scheduletree = scheduletree.ScheduleTree(self, self.parent)
        self.init_tree(self.scheduletree)
        self.scheduletree.Bind(
            wx.dataview.EVT_DATAVIEW_SELECTION_CHANGED, self.sel_changed
        )

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.scheduletree, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(sizer)

    # ========== #

    @override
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
        self.add_print_items(popupmenu, enable=bool(selcount))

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
            mmodel = dlg.get_mmodel_item()[1]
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

            self.parent.update_meeting_context(
                mmodel.get_mtyp_str() if mmodel else None
            )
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
                    "One meeting is ignored, because it exists already!",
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
            name = dlg.get_value()
            clearnames = dlg.get_check_box1_value()

            # Name conflict message
            exist = name in conf.get_active_project().mmodels.models
            if exist:
                msg = _("The model '{typ}' exists already.\nOverwrite?").format(
                    typ=name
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
            if not node.mtyp or isinstance(node.mtyp, str):
                newmnode.mtyp = name

            if clearnames:
                newmnode.clear()
                for node in newmnode.iter_all():
                    node.clear()

            # Connect and update
            conf.get_active_project().mmodels.models[name] = newmnode
            self.parent.set_modify(True)

            if not exist:
                self.parent.update_meeting_context()

        dlg.Destroy()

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

    def print_range(self, evt: wx.CommandEvent | None) -> None:
        """Print the whole weeks of the selected nodes."""
        nodes = self.scheduletree.get_selected_levels_data()
        title = _("Print range")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(whole_weeks=True)

    # ========== #

    @override
    def nodes_changed(
        self,
        select: Sequence[units.Node] = (),
        tree_only_refresh: bool = False,
        alist: bool = True,
    ) -> None:
        """Update the project and the main view."""
        conf.get_active_project().meetings.update_core_buffers()
        self.parent.update_main_view(
            alist=alist, tree_only_refresh=tree_only_refresh
        )
        if select:
            self.scheduletree.select_to_data(select)
        self.parent.set_modify(True)

    @override
    def delete_meeting(self, node: units.MNode) -> None:
        """Delete the meeting from the project."""
        conf.get_active_project().meetings.delete(node)

    def add_print_items(self, popupmenu: wx.Menu, enable: bool = True) -> None:
        """Append the print commands to ``popupmenu``."""
        item = wx.MenuItem(popupmenu, -1, _("Print...") + "\tCtrl+P")
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.choose_print_template, item)
        item.Enable(enable)

        item = wx.MenuItem(popupmenu, -1, _("Print range..."))
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.print_range, item)
        item.Enable(enable)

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
        self.parent.sb.fit_fields(1, maxsize=dlu(self, 125))
