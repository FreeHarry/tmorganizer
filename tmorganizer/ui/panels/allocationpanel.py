#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows the allocation panel that contains the allocation list and the search
field.
"""

import re

import wx

import aclib.etc
import aclib.lrtscheduler

from tmorganizer import conf, imglib
from tmorganizer.core import agents
from tmorganizer.utils import basic
from tmorganizer.ui import allocationlist, searchctrl
from tmorganizer.ui.manager import studentmanager


class AllocationPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent  # mainwin; must be instance of mainwin.BaseFrame

        # Create lrt scheduler
        self.lrt_scheduler = aclib.lrtscheduler.LrtScheduler()

        # Build widgets
        self.allocationlist = allocationlist.AllocationList(self)
        self.allocationlist.Bind(wx.EVT_RIGHT_DOWN, self.PopupList)
        self.allocationlist.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK,
                                 self.PopupListItem)
        self.allocationlist.Bind(wx.EVT_LIST_ITEM_ACTIVATED,
                                 self.ShowStudentManager)
        self.allocationlist.lrt_scheduler = self.lrt_scheduler  # bind LrtScheduler

        self.searchc1 = searchctrl.SearchCtrl(self)
        self.searchc1.Bind(wx.EVT_TEXT, self.OnSearch)

        bmp = imglib.bmp(r"sel-items")
        self.but1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but1.SetToolTip(_("Advanced filter"))
        self.but1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnSelectGroupAndTyp, self.but1)

        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.searchc1, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 0)
        self.Box10.Add(self.but1, 0, wx.EXPAND | wx.LEFT, 2)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.allocationlist, 1, wx.EXPAND | wx.ALL, 0)
        self.BoxAll.Add(self.Box10, 0, wx.EXPAND | wx.ALL, 1)

        self.SetSizer(self.BoxAll)

    #==========#

    def OnSearch(self, event):
        self.lrt_scheduler.add_wx(self.parent.UpdateMainView, tree=False)
        event.Skip()

    def OnSelectGroupAndTyp(self, event):
        self.parent.ShowAllocFilterDialog(updatefunc=self.GroupOrTypIsChanged)

    #==========#

    def PopupList(self, event):
        pos = event.GetPosition()
        sel = self.allocationlist.SelectItemFromPoint(pos, on_item_label=True)
        if sel:
            event.Skip()
        elif self.allocationlist.GetItemCount():
            popupmenu = wx.Menu()

            item = wx.MenuItem(popupmenu, -1, _("Multi-Allocate"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.MultiAllocate, item)

            popupmenu.AppendSeparator()
            item = wx.MenuItem(popupmenu, -1, _("Passive students"),
                               kind=wx.ITEM_CHECK)
            popupmenu.Append(item)
            item.Check(conf.opt["alist/studentMode"])
            self.Bind(wx.EVT_MENU, self.ShowPassiveStudents, item)

            self.allocationlist.PopupMenu(popupmenu)
            popupmenu.Destroy()
            self.Update()
        else:
            event.Skip()

    def PopupListItem(self, event):
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Multi-Allocate"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.MultiAllocate, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Name in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowStudentManager, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Name as meeting filter"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.SelectAllAllocations2Name, item)

        item = wx.MenuItem(popupmenu, -1,
                           _("Family name as meeting filter"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.SelectAllAllocations2FamName, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Passive students"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        item.Check(conf.opt["alist/studentMode"])
        self.Bind(wx.EVT_MENU, self.ShowPassiveStudents, item)

        self.allocationlist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        event.Skip()

    #==========#

    def GroupOrTypIsChanged(self):
        # Update list with new filter
        self.parent.UpdateMainView(tree=False)

    def UpdateList(self):
        categories = conf.p.properties["categories"]

        # Build name filter function; filters can separated with "|"
        findstr = self.searchc1.GetValue()
        if not findstr:
            def name_filter(x):
                return True
        else:
            regex = re.compile(
                basic.get_enhanced_findstr(findstr), re.I)

            def name_filter(x):
                return regex.match(x.get_name_str())

        # Build gender filter function
        gender = conf.opt["alist/gender"]
        def gender_filter(x):
            return (
                not gender
                or gender == 1 and x.is_male()
                or gender == 2 and x.is_female()
                )

        # Build mode filter function
        mode = conf.opt["alist/studentMode"]
        def mode_filter(x):
            return (
                x.is_active()
                or (mode and not x.is_archived())
                )

        # Build group filter function and set student searcher
        sgroups = conf.opt["alist/sgroupsSel"]
        active_sgroups = set(categories.get_active_sgroups()).union([0])

        include1 = set(g for g, v in sgroups.items() if v == 1)
        include1.intersection_update(active_sgroups)  # clear up
        exclude1 = set(g for g, v in sgroups.items() if v == 2)
        exclude1.intersection_update(active_sgroups)  # clear up
        zero = set([0])

        if not include1 and not exclude1:
            def group_filter(x):
                return True
        elif exclude1 == active_sgroups:
            def group_filter(x):
                return False
        elif conf.opt["alist/sgroupsLogicOp"]:  # 0 = OR, 1 = AND
            def group_filter(x):
                groups = x.groups or zero
                return (
                    (not include1 or include1.issubset(groups))
                    and (not exclude1 or exclude1.isdisjoint(groups))
                    )
        elif include1 and exclude1:
            def group_filter(x):
                groups = x.groups or zero
                return (
                    not include1.isdisjoint(groups)
                    or not groups.issuperset(exclude1)
                    )
        elif include1:
            def group_filter(x):
                groups = x.groups or zero
                return not include1.isdisjoint(groups)
        elif exclude1:
            def group_filter(x):
                groups = x.groups or zero
                return not groups.issuperset(exclude1)

        def _student_filter(s):
            self.lrt_scheduler.interrupt(wx_yield=True)
            return (
                gender_filter(s)
                and mode_filter(s)
                and group_filter(s)
                and name_filter(s)
                )

        # Build assignment type filter function
        atypes = conf.opt["alist/atypesSel"]
        active_atypes = set(categories.get_active_atypes()).union([0])

        include2 = set(g for g, v in atypes.items() if v == 1)
        include2.intersection_update(active_atypes)  # clear up
        exclude2 = set(g for g, v in atypes.items() if v == 2)
        exclude2.intersection_update(active_atypes)  # clear up

        if not include2 and not exclude2:
            def atype_filter(x):
                return True
        elif exclude2 == active_atypes:
            def atype_filter(x):
                return False
        else:
            def atype_filter(x):
                return (
                    (not include2 or x.typ in include2)
                    and (not exclude2 or x.typ not in exclude2)
                    )

        # Build assistant type filter function
        asstypes = conf.opt["alist/asstypesSel"]
        active_asstypes = set(categories.get_active_asstypes()).union([0])

        include3 = set(g for g, v in asstypes.items() if v == 1)
        include3.intersection_update(active_asstypes)  # clear up
        exclude3 = set(g for g, v in asstypes.items() if v == 2)
        exclude3.intersection_update(active_asstypes)  # clear up

        if not include3 and not exclude3:
            def asstype_filter(x):
                return True
        elif exclude3 == active_asstypes:
            def asstype_filter(x):
                return False
        else:
            def asstype_filter(x):
                return (
                    (not include3 or x in include3)
                    and (not exclude3 or x not in exclude3)
                    )

        # Build node filter function
        node2name = {}

        def _node_filter(node):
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

        # Do filter ('filt_nodes' is only used for building 'node2name' dict)
        filt_students = conf.p.students.filter(_student_filter)
        filt_nodes = conf.p.meetings.filter_nodes(_node_filter)

        # Build allocation agents
        student_num = len(filt_students)
        allocators = []
        for student in filt_students:
            self.lrt_scheduler.interrupt(wx_yield=True)

            node = node2name.get(student.name)
            allocator = agents.Allocator(student, node)
            allocator.detect_estimated_next_alloc(student_num)
            allocators.append(allocator)

        # Update listctrl with a list of inter students
        self.allocationlist.UpdateList(allocators)
        self.allocationlist.PostItemSelectedEvent()  # post item_id -1!

    #==========#

    def MultiAllocate(self, event):
        if not conf.p:
            return

        data = self.allocationlist.GetSelectionsData()
        if not data:
            data = self.allocationlist.GetAllData()
        self.parent.MultiAllocate(data)

    def ShowPassiveStudents(self, event):
        state = conf.opt["alist/studentMode"] ^ 1
        conf.opt["alist/studentMode"] = state
        self.GroupOrTypIsChanged()

    def ShowStudentManager(self, event):
        if not conf.p:
            return

        names = self.allocationlist.GetSelectionsNames()
        dlg = studentmanager.StudentManager(self.parent, names)
        dlg.ShowModal()

        if dlg.is_modify:
            self.parent.UpdateMainView(tree_only_refresh=True)
            self.parent.SetModify()
        dlg.Destroy()

    def SelectAllAllocations2Name(self, event):
        names = self.allocationlist.GetSelectionsNames()
        if names:

            self.parent.searchc1.SetValue("|".join(names))
            self.parent.MarkAllMatches()

    def SelectAllAllocations2FamName(self, event):
        data = self.allocationlist.GetSelectionsData()
        if data:
            family_names = [(d.s.name[0] + "*") for d in data]
            self.parent.searchc1.SetValue("|".join(family_names))
            self.parent.MarkAllMatches()
