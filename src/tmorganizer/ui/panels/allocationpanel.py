"""The panel with the allocation list and the search field."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import ablib.etc
import ablib.lrtscheduler
import wx

from tmorganizer import conf
from tmorganizer.core import agents
from tmorganizer.ui import allocationlist, imglib, searchctrl
from tmorganizer.ui.manager import studentmanager
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.core.units import Node, Student
    from tmorganizer.ui.mainwin import BaseFrame


# ============================================================================ #
# Panel


class AllocationPanel(wx.Panel):
    """Panel with the allocation list, its search field and filter button."""

    def __init__(self, parent: BaseFrame) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent  # mainwin; must be instance of mainwin.BaseFrame

        self.lrt_scheduler = ablib.lrtscheduler.LrtScheduler()

        self.allocationlist = allocationlist.AllocationList(self)
        self.allocationlist.Bind(wx.EVT_RIGHT_DOWN, self.popup_list)
        self.allocationlist.Bind(
            wx.EVT_LIST_ITEM_RIGHT_CLICK, self.popup_list_item
        )
        self.allocationlist.Bind(
            wx.EVT_LIST_ITEM_ACTIVATED, self.show_student_manager
        )

        # Bind LRT-Scheduler (see baselist.BaseList for details)
        self.allocationlist.lrt_scheduler = self.lrt_scheduler

        self.searchc1 = searchctrl.SearchCtrl(self)
        self.searchc1.Bind(wx.EVT_TEXT, self.search)

        bmp = imglib.bundle(r"sel-items")
        self.btn1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn1.SetToolTip(_("Advanced filter"))
        self.btn1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.select_group_and_typ, self.btn1)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.searchc1, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 0)
        sizer.Add(self.btn1, 0, wx.EXPAND | wx.LEFT, 2)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.allocationlist, 1, wx.EXPAND | wx.ALL, 0)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 1)

        self.SetSizer(sizer2)

    # ========== #

    def search(self, evt: wx.CommandEvent) -> None:
        """Update the list in the background after the search text changed."""
        self.lrt_scheduler.add_wx(self.parent.update_main_view, tree=False)
        evt.Skip()

    def select_group_and_typ(self, evt: wx.CommandEvent | None) -> None:
        """Show the allocation filter dialog."""
        self.parent.show_alloc_filter_dialog(
            updatefunc=self.group_or_typ_is_changed
        )

    # ========== #

    def popup_list(self, evt: wx.MouseEvent) -> None:
        """Show the list menu, if the click hit no item."""
        pos = evt.GetPosition()
        sel = self.allocationlist.select_item_from_point(
            pos, on_item_label=True
        )
        if sel:
            evt.Skip()
        elif self.allocationlist.GetItemCount():
            popupmenu = wx.Menu()

            item = wx.MenuItem(popupmenu, -1, _("Multi-Allocate"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.multi_allocate, item)

            popupmenu.AppendSeparator()
            item = wx.MenuItem(
                popupmenu, -1, _("Show passive students"), kind=wx.ITEM_CHECK
            )
            popupmenu.Append(item)
            item.Check(conf.opt["alist/studentMode"])
            self.Bind(wx.EVT_MENU, self.show_passive_students, item)

            self.allocationlist.PopupMenu(popupmenu)
            popupmenu.Destroy()
            self.Update()
        else:
            evt.Skip()

    def popup_list_item(self, evt: wx.ListEvent) -> None:
        """Show the menu of the clicked students."""
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Multi-Allocate"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.multi_allocate, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Name in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.show_student_manager, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Name as meeting filter"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.select_all_allocations_to_name, item)

        item = wx.MenuItem(popupmenu, -1, _("Family name as meeting filter"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.select_all_allocations_to_famname, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(
            popupmenu, -1, _("Show passive students"), kind=wx.ITEM_CHECK
        )
        popupmenu.Append(item)
        item.Check(conf.opt["alist/studentMode"])
        self.Bind(wx.EVT_MENU, self.show_passive_students, item)

        self.allocationlist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        evt.Skip()

    def multi_allocate(self, evt: wx.CommandEvent) -> None:
        """Allocate the selected students, or all, to the selected nodes."""
        if not conf.p:
            return

        data = self.allocationlist.get_selections_data()
        if not data:
            data = self.allocationlist.get_all_data()
        self.parent.multi_allocate(data)

    def show_passive_students(self, evt: wx.CommandEvent) -> None:
        """Toggle showing passive students."""
        state = conf.opt["alist/studentMode"] ^ 1
        conf.opt["alist/studentMode"] = state
        self.group_or_typ_is_changed()

    def show_student_manager(self, evt: wx.CommandEvent | None) -> None:
        """Open the student manager with the selected students."""
        if not conf.p:
            return

        names = self.allocationlist.get_selections_names()
        dlg = studentmanager.StudentManager(self.parent, names)
        dlg.ShowModal()

        if dlg.is_modify:
            self.parent.update_main_view(tree_only_refresh=True)
            self.parent.set_modify()
        dlg.Destroy()

    def select_all_allocations_to_name(
        self, evt: wx.CommandEvent | None
    ) -> None:
        """Select the tree nodes of the selected students."""
        names = self.allocationlist.get_selections_names()
        if not names:
            return
        self.parent.searchc1.SetValue("|".join(names))
        self.parent.mark_all_matches()

    def select_all_allocations_to_famname(
        self, evt: wx.CommandEvent | None
    ) -> None:
        """Select the tree nodes of the families of the selected students."""
        data = self.allocationlist.get_selections_data()
        if not data:
            return
        family_names = [ubase.dispname((d.s.name[0], "*"), "") for d in data]
        self.parent.searchc1.SetValue("|".join(family_names))
        self.parent.mark_all_matches()

    # ========== #

    def group_or_typ_is_changed(self) -> None:
        """Update the views in the background after a filter changed."""
        # Update list with new filter.
        self.lrt_scheduler.add_wx(self.parent.update_main_view, tree=False)

    def update_list(self) -> None:
        """Fill the list with the filtered students and their last nodes.

        The scheduler may interrupt it for a newer update.
        """
        categories = conf.get_active_project().properties["categories"]

        # Build name filter function; filters can be separated with "|"
        findstr = self.searchc1.GetValue()
        if not findstr:

            def name_filter(x: Student) -> bool:
                return True

        else:
            regex = re.compile(ubase.get_enhanced_findstr(findstr), re.I)

            def name_filter(x: Student) -> re.Match[str] | None:
                return regex.match(x.get_name_str())

        gender = conf.opt["alist/gender"]

        def gender_filter(x: Student) -> bool:
            return (
                not gender
                or (gender == 1 and x.is_male())
                or (gender == 2 and x.is_female())
            )

        mode = conf.opt["alist/studentMode"]

        def mode_filter(x: Student) -> int:
            return x.is_active() or (mode and not x.is_archived())

        scope = conf.opt["alist/studentScope"]

        def scope_filter(x: Student) -> bool:
            return (
                (scope == 1 and not x.extern)
                or (scope == 2 and x.extern)
                or not scope
            )

        # Build group filter function and set student searcher
        sgroups = conf.opt["alist/sgroupsSel"]
        active_sgroups = set(categories.get_active_sgroups()).union([0])

        include1 = {g for g, v in sgroups.items() if v == 1}
        include1.intersection_update(active_sgroups)  # clear up
        exclude1 = {g for g, v in sgroups.items() if v == 2}
        exclude1.intersection_update(active_sgroups)  # clear up
        zero = {0}

        if not include1 and not exclude1:

            def group_filter(x: Student) -> bool:
                return True

        elif exclude1 == active_sgroups:

            def group_filter(x: Student) -> bool:
                return False

        elif conf.opt["alist/sgroupsLogicOp"]:  # 0 = OR, 1 = AND

            def group_filter(x: Student) -> bool:
                groups = x.groups or zero
                return (not include1 or include1.issubset(groups)) and (
                    not exclude1 or exclude1.isdisjoint(groups)
                )

        elif include1 and exclude1:

            def group_filter(x: Student) -> bool:
                groups = x.groups or zero
                return not include1.isdisjoint(groups) or not groups.issuperset(
                    exclude1
                )

        elif include1:

            def group_filter(x: Student) -> bool:
                groups = x.groups or zero
                return not include1.isdisjoint(groups)

        elif exclude1:

            def group_filter(x: Student) -> bool:
                groups = x.groups or zero
                return not groups.issuperset(exclude1)

        def _student_filter(s: Student) -> bool:
            self.lrt_scheduler.interrupt(wx_yield=True)
            return bool(
                gender_filter(s)
                and mode_filter(s)
                and scope_filter(s)
                and group_filter(s)
                and name_filter(s)
            )

        atypes = conf.opt["alist/atypesSel"]
        active_atypes = set(categories.get_active_atypes()).union([0])

        include2 = {g for g, v in atypes.items() if v == 1}
        include2.intersection_update(active_atypes)  # clear up
        exclude2 = {g for g, v in atypes.items() if v == 2}
        exclude2.intersection_update(active_atypes)  # clear up

        if not include2 and not exclude2:

            def atype_filter(x: Node) -> bool:
                return True

        elif exclude2 == active_atypes:

            def atype_filter(x: Node) -> bool:
                return False

        else:

            def atype_filter(x: Node) -> bool:
                return (not include2 or x.typ in include2) and (
                    not exclude2 or x.typ not in exclude2
                )

        asstypes = conf.opt["alist/asstypesSel"]
        active_asstypes = set(categories.get_active_asstypes()).union([0])

        include3 = {g for g, v in asstypes.items() if v == 1}
        include3.intersection_update(active_asstypes)  # clear up
        exclude3 = {g for g, v in asstypes.items() if v == 2}
        exclude3.intersection_update(active_asstypes)  # clear up

        if not include3 and not exclude3:

            def asstype_filter(x: int | str) -> bool:
                return True

        elif exclude3 == active_asstypes:

            def asstype_filter(x: int | str) -> bool:
                return False

        else:

            def asstype_filter(x: int | str) -> bool:
                return (not include3 or x in include3) and (
                    not exclude3 or x not in exclude3
                )

        node2name = {}

        def _node_filter(node: Node) -> bool:
            self.lrt_scheduler.interrupt(wx_yield=True)
            names = []
            if atype_filter(node):
                names.append(node.name)
            for name in node.assistants:
                if asstype_filter(node.assistants[name]):
                    names.append(name)
            if names:
                ismatch = False
                for name in names:
                    lastnode = node2name.get(name)
                    if lastnode is None or lastnode.get_dt() <= node.get_dt():
                        node2name[name] = node
                        ismatch = True
                return ismatch
            return False

        filt_students = conf.get_active_project().students.find(_student_filter)

        # Iterate over the filtered nodes to build 'node2name' dict
        conf.get_active_project().meetings.find_nodes(_node_filter)

        student_num = len(filt_students)
        allocators = []
        for student in filt_students:
            self.lrt_scheduler.interrupt(wx_yield=True)

            node = node2name.get(student.name)
            allocator = agents.Allocator(student, node)
            allocator.detect_estimated_next_alloc(student_num)
            allocators.append(allocator)

        self.allocationlist.update_list(allocators)
        self.allocationlist.post_item_selected_event()  # post item_id -1!
