# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        allocationpanel.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows the allocation panel that contains the allocation list and the search
field.

"""

import wx
import re
import wx.lib.scrolledpanel as scrollPanel

import hhCurry
import hhLrtScheduler

import tmoglob
import tmoimg
import tmodata
import searchctrl
import allocationlist
import studentmanager

#=============================================================================#

class CategoriesPopup(wx.PopupTransientWindow):
    def __init__(self, parent, updatefunc=None):
        super().__init__(parent, flags=wx.SIMPLE_BORDER)

        # a given funtion, taking no args, that will be called on each change
        # inside this popup window. It is used to apply changes at once.
        self.updatefunc = updatefunc

        # define group and type buffers
        categories = tmoglob.p.properties["categories"]
        self.sgroups = tmoglob.opt["alist/sgroupsSel"]
        self.atypes = tmoglob.opt["alist/atypesSel"]

        # update group selections
        active_sgroups = categories.get_active_sgroups()
        if set(self.sgroups) != active_sgroups:
            self.sgroups.clear()
            self.sgroups.update((g, 0) for g in active_sgroups)

        # update type selections
        active_atypes = categories.get_active_atypes()
        if set(self.atypes) != active_atypes:
            self.atypes.clear()
            self.atypes.update((t, 0) for t in active_atypes)

        # create widgets
        bmp = tmoimg.bmp(r"group")
        self.sb1 = wx.StaticBitmap(self, -1, bmp)
        self.st1 = wx.StaticText(self, -1, _("Student groups"))

        bmp = self.GetLogicalOpBmp(tmoglob.opt["alist/sgroupsLogicOp"])
        self.but_and = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_and.SetToolTip(_("Toggle logical operation (Or|And)"))
        self.but_and.SetBitmap(bmp)
        self.but_and.Bind(wx.EVT_BUTTON, self.OnToogleOpMode)

        bmp = self.GetGenderBmp(tmoglob.opt["alist/gender"])
        self.but_gender = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_gender.SetToolTip(
            _("Toggle gender filter (All|Male|Female)"))
        self.but_gender.SetBitmap(bmp)
        self.but_gender.Bind(wx.EVT_BUTTON, self.OnToogleGenderMode)
        self.but_gender.Bind(wx.EVT_RIGHT_UP, self.OnToogleGenderMode)

        bmp = self.GetStudentModeBmp(tmoglob.opt["alist/studentMode"])
        self.but_student_mode = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_student_mode.SetToolTip(_("Show/hide passive students"))
        self.but_student_mode.SetBitmap(bmp)
        self.but_student_mode.Bind(wx.EVT_BUTTON, self.OnToogleStudentMode)

        bmp = tmoimg.bmp(r"clear")
        self.but_reset1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_reset1.SetToolTip(_("Reset all selections"))
        self.but_reset1.SetBitmap(bmp)
        self.but_reset1.Bind(wx.EVT_BUTTON, self.OnResetSGroups)
        self.but_reset1.Bind(wx.EVT_RIGHT_UP, self.OnResetSGroups)

        bcolor = wx.SystemSettings.GetColour(wx.SYS_COLOUR_LISTBOX)
        self.panel1 = scrollPanel.ScrolledPanel(self, -1, size=(200, 150),
            style=wx.TAB_TRAVERSAL|wx.BORDER_THEME)
        self.panel1.SetBackgroundColour(bcolor)
        self.SetItems(self.panel1, self.sgroups)

        bmp = tmoimg.bmp(r"atype")
        self.sb3 = wx.StaticBitmap(self, -1, bmp)
        self.st2 = wx.StaticText(self, -1, _("Assignment types"))

        self.panel2 = scrollPanel.ScrolledPanel(self, -1, size=(200, 150),
            style=wx.TAB_TRAVERSAL|wx.BORDER_THEME)
        self.panel2.SetBackgroundColour(bcolor)
        self.SetItems(self.panel2, self.atypes)

        bmp = self.GetAssistModeBmp(tmoglob.opt["alist/inclAllocAsAssist"])
        self.but_assist_mode = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_assist_mode.SetToolTip(
            _("Allocations as assistant should be taken into account"))
        self.but_assist_mode.SetBitmap(bmp)
        self.but_assist_mode.Bind(wx.EVT_BUTTON, self.OnToogleAssistMode)

        bmp = tmoimg.bmp(r"clear")
        self.but_reset2 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_reset2.SetToolTip(_("Reset all selections"))
        self.but_reset2.SetBitmap(bmp)
        self.but_reset2.Bind(wx.EVT_BUTTON, self.OnResetATypes)
        self.but_reset2.Bind(wx.EVT_RIGHT_UP, self.OnResetATypes)

        self.Bind(wx.EVT_KEY_UP, self.OnKey)

        # sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.sb1, 0, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.Box10.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box15 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box15.Add(self.but_and, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 0)
        self.Box15.Add(self.but_gender, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 2)
        self.Box15.Add(self.but_student_mode, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 2)
        self.Box15.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.RIGHT, 0)
        self.Box15.Add(self.but_reset1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box20 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box20.Add(self.sb3, 0, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.Box20.Add(self.st2, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box25 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box25.Add(self.but_assist_mode, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 0)
        self.Box25.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.RIGHT, 0)
        self.Box25.Add(self.but_reset2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.Box10, 0, wx.EXPAND)
        self.Box50.Add(self.panel1, 1, wx.EXPAND)
        self.Box50.Add(self.Box15, 0, wx.EXPAND)

        self.Box60 = wx.BoxSizer(wx.VERTICAL)
        self.Box60.Add(self.Box20, 0, wx.EXPAND)
        self.Box60.Add(self.panel2, 1, wx.EXPAND)
        self.Box60.Add(self.Box25, 0, wx.EXPAND)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.Box50, 1, wx.EXPAND)
        self.Box100.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
            wx.EXPAND|wx.RIGHT|wx.LEFT, 5)
        self.Box100.Add(self.Box60, 1, wx.EXPAND)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 1)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()
        self.Fit()

    #=========================================================================#

    def OnKey(self, event):
        # do updating after releasing CTRL-key
        key = event.GetKeyCode()
        if key == wx.WXK_CONTROL:
            self.UpdateSelections()
        elif key == wx.WXK_RETURN:
            self.Dismiss()
        elif key == wx.WXK_ESCAPE:
            self.Dismiss()
        event.Skip()

    def OnControlAndMouseLeft(self, event, sb, items, item):
        # do control changing the state
        state = items[item]+1
        if state == 3:
            state = 0
        items[item] = state
        bmp = self.GetStatusBmp(state)
        sb.SetBitmap(bmp)
        self.UpdateSelections()
        event.Skip()

    def OnControlAndMouseRight(self, event, sb, items, item):
        # do reseting the state
        if items[item]:
            items[item] = state = 0
            bmp = self.GetStatusBmp(state)
            sb.SetBitmap(bmp)
            self.UpdateSelections()
        event.Skip()

    def OnToogleOpMode(self, event):
        state = tmoglob.opt["alist/sgroupsLogicOp"] + 1
        if state == 2:
            state = 0
        tmoglob.opt["alist/sgroupsLogicOp"] = state
        bmp = self.GetLogicalOpBmp(state)
        self.but_and.SetBitmap(bmp)
        self.UpdateSelections()

    def OnToogleGenderMode(self, event):
        if isinstance(event, wx.MouseEvent) and event.RightUp():
            state = 0
        else:
            state = tmoglob.opt["alist/gender"] + 1
            if state == 3:
                state = 0
        tmoglob.opt["alist/gender"] = state
        bmp = self.GetGenderBmp(state)
        self.but_gender.SetBitmap(bmp)
        self.UpdateSelections()
        event.Skip()

    def OnToogleStudentMode(self, event):
        state = tmoglob.opt["alist/studentMode"] + 1
        if state == 2:
            state = 0
        tmoglob.opt["alist/studentMode"] = state
        bmp = self.GetStudentModeBmp(state)
        self.but_student_mode.SetBitmap(bmp)
        self.UpdateSelections()

    def OnToogleAssistMode(self, event):
        state = tmoglob.opt["alist/inclAllocAsAssist"] + 1
        if state == 2:
            state = 0
        tmoglob.opt["alist/inclAllocAsAssist"] = state
        bmp = self.GetAssistModeBmp(state)
        self.but_assist_mode.SetBitmap(bmp)
        self.UpdateSelections()

    def OnResetSGroups(self, event):
        if isinstance(event, wx.MouseEvent) and event.RightUp():
            state = tmoglob.opt["alist/sgroupsLogicOp"] = 0
            bmp = self.GetLogicalOpBmp(state)
            self.but_and.SetBitmap(bmp)
            state = tmoglob.opt["alist/gender"] = 0
            bmp = self.GetGenderBmp(state)
            self.but_gender.SetBitmap(bmp)
            state = tmoglob.opt["alist/studentMode"] = 0
            bmp = self.GetStudentModeBmp(state)
            self.but_student_mode.SetBitmap(bmp)
        self.UncheckAllItems(self.panel1, self.sgroups)
        self.UpdateSelections()
        event.Skip()

    def OnResetATypes(self, event):
        if isinstance(event, wx.MouseEvent) and event.RightUp():
            state = tmoglob.opt["alist/inclAllocAsAssist"] = 0
            bmp = self.GetAssistModeBmp(state)
            self.but_assist_mode.SetBitmap(bmp)
        self.UncheckAllItems(self.panel2, self.atypes)
        self.UpdateSelections()
        event.Skip()

    #=========================================================================#

    def GetStatusBmp(self, state):
        if state == 1:
            return tmoimg.bmp(r"box-include")
        elif state == 2:
            return tmoimg.bmp(r"box-exclude")
        else:
            return tmoimg.bmp(r"box-empty")

    def GetLogicalOpBmp(self, state):
        if state == 1:
            return tmoimg.bmp(r"logical-and")
        else:
            return tmoimg.bmp(r"logical-or")

    def GetGenderBmp(self, state):
        if state == 1:
            return tmoimg.bmp(r"student-male")
        elif state == 2:
            return tmoimg.bmp(r"student-female")
        else:
            return tmoimg.bmp(r"group-male_female")

    def GetStudentModeBmp(self, state):
        if state == 1:
            return tmoimg.bmp(r"show-hidden")
        else:
            return tmoimg.bmp(r"show-hidden", True)

    def GetAssistModeBmp(self, state):
        if state == 1:
            return tmoimg.bmp(r"assistent")
        else:
            return tmoimg.bmp(r"assistent", True)

    def SetItems(self, panel, items):
        gridsizer = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)

        defaults = self.GetDefaults(panel)
        for item, state in tmoglob.tol_sorted(items.items()):
            itemname = defaults.get(item, item)

            # build single line
            bmp = self.GetStatusBmp(state)
            sb = wx.StaticBitmap(panel, -1, bmp)
            st = wx.StaticText(panel, -1, itemname)

            # bind mouse events
            for obj in (sb, st):
                obj.Bind(wx.EVT_LEFT_UP, hhCurry.right(
                    self.OnControlAndMouseLeft, sb, items, item))
                obj.Bind(wx.EVT_RIGHT_UP, hhCurry.right(
                    self.OnControlAndMouseRight, sb, items, item))

            gridsizer.Add(sb, 0, wx.EXPAND)
            gridsizer.Add(st, 1, wx.ALIGN_CENTER_VERTICAL)

        # add fields to scrolled panel
        panel.SetSizer(gridsizer)
        panel.SetAutoLayout(1)
        panel.SetupScrolling()

    def UncheckAllItems(self, panel, items):
        state = 0
        sizer = panel.GetSizer()
        for child in sizer.GetChildren():
            obj = child.GetWindow()
            if isinstance(obj, wx.StaticBitmap):
                bmp = self.GetStatusBmp(state)
                obj.SetBitmap(bmp)

        for item in items:
            items[item] = state

    def GetDefaults(self, panel):
        if panel == self.panel1:
            return tmoglob.student_groups
        else:
            return tmoglob.alloc_types

    def UpdateSelections(self):
        if self.updatefunc:
            # if CTRL key is pressed, updating will be delayed until the key is
            # released (see method self.OnKey)
            if not wx.GetMouseState().ControlDown():
                self.updatefunc()


class AllocationPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # variables
        self.parent = parent  # mainwin; must be instance of tmogui.TMOWin

        # create LRT scheduler
        self.lrt_scheduler = hhLrtScheduler.LrtScheduler()

        # build widgets
        self.allocationlist = allocationlist.AllocationList(self)
        self.allocationlist.Bind(wx.EVT_RIGHT_DOWN, self.PopupList)
        self.allocationlist.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK,
            self.PopupListItem)
        self.allocationlist.Bind(wx.EVT_LIST_ITEM_ACTIVATED,
            self.ShowStudentManager)
        self.allocationlist.lrt_scheduler = self.lrt_scheduler  # bind LrtScheduler

        self.searchc1 = searchctrl.SearchCtrl(self)
        self.searchc1.Bind(wx.EVT_TEXT, self.OnSearch)

        bmp = tmoimg.bmp(r"sel-categories")
        self.but1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but1.SetToolTip(_("Advanced filter and control options"))
        self.but1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnSelectGroupAndTyp, self.but1)

        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.searchc1, 1, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 0)
        self.Box10.Add(self.but1, 0, wx.EXPAND|wx.LEFT, 2)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.allocationlist, 1, wx.EXPAND|wx.ALL, 0)
        self.BoxAll.Add(self.Box10, 0, wx.EXPAND|wx.ALL, 1)

        self.SetSizer(self.BoxAll)

    #=========================================================================#

    def OnSearch(self, event):
        self.lrt_scheduler.add_wx(self.parent.UpdateMainView, tree=False)
        event.Skip()

    def OnSelectGroupAndTyp(self, event):
        button = event.GetEventObject()
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()

        # show the popup right below or above the button
        win = CategoriesPopup(self, updatefunc=self.GroupOrTypIsChanged)
        win.Position(pos, (0, size.height))
        win.Popup()

    #=========================================================================#

    def PopupList(self, event):
        pos = event.GetPosition()
        on_item = self.allocationlist.IsSelectionOnItem(pos)
        if on_item:
            event.Skip()
        elif self.allocationlist.GetItemCount():
            popupmenu = wx.Menu()

            item = wx.MenuItem(popupmenu, -1, _("Quick-Allocate"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.QuickAllocate, item)

            popupmenu.AppendSeparator()
            item = wx.MenuItem(popupmenu, -1, _("Passive students"),
                kind=wx.ITEM_CHECK)
            popupmenu.Append(item)
            item.Check(tmoglob.opt["alist/studentMode"])
            self.Bind(wx.EVT_MENU, self.ShowPassiveStudents, item)

            self.allocationlist.PopupMenu(popupmenu)
            popupmenu.Destroy()
            self.Update()
        else:
            event.Skip()

    def PopupListItem(self, event):
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Quick-Allocate"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.QuickAllocate, item)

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
        item.Check(tmoglob.opt["alist/studentMode"])
        self.Bind(wx.EVT_MENU, self.ShowPassiveStudents, item)

        self.allocationlist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        event.Skip()

    #=========================================================================#

    def GroupOrTypIsChanged(self):
        # update list with new filter
        self.parent.UpdateMainView(tree=False)

    def UpdateList(self):
        # build name filter function; filters can separated with "|"
        findstr = self.searchc1.GetValue().strip()
        if not findstr:
            name_filter = lambda x: True
        else:
            regex = re.compile(tmoglob.get_enhanced_findstr(findstr), re.I|re.A)
            name_filter = lambda x: regex.match(x.get_name_str())

        # build gender filter function
        gender = tmoglob.opt["alist/gender"]
        gender_filter = (lambda x: not gender or gender == 1 and x.is_male()
            or gender == 2 and x.is_female())

        # build mode filter function
        mode = tmoglob.opt["alist/studentMode"]
        mode_filter = lambda x: x.is_active() or (mode and not x.is_archived())

        # build group filter function and set student searcher
        sgroups = tmoglob.opt["alist/sgroupsSel"]
        active_sgroups = tmoglob.p.properties["categories"].get_active_sgroups()

        incgroups = set(g for g,v in sgroups.items() if v == 1)
        incgroups.intersection_update(active_sgroups) # clear up
        excgroups = set(g for g,v in sgroups.items() if v == 2)
        excgroups.intersection_update(active_sgroups) # clear up

        if not incgroups and not excgroups:
            group_filter = lambda x: True
        elif tmoglob.opt["alist/sgroupsLogicOp"]:  # 0=or, 1=and
            group_filter = (lambda x:
                (not incgroups or incgroups.issubset(x.groups)) and
                (not excgroups or excgroups.isdisjoint(x.groups)))
        else:
            group_filter = (lambda x:
                (not incgroups or not incgroups.isdisjoint(x.groups)) and
                (not excgroups or excgroups.isdisjoint(x.groups)))

        def _student_filter(s):
            self.lrt_scheduler.interrupt(wx_yield=True)
            return gender_filter(s) and mode_filter(s) and group_filter(s) \
                 and name_filter(s)

        # build type filter function and set node searcher
        atypes = tmoglob.opt["alist/atypesSel"]
        active_atypes = tmoglob.p.properties["categories"].get_active_atypes()

        inctypes = set(g for g,v in atypes.items() if v == 1)
        inctypes.intersection_update(active_atypes) # clear up
        exctypes = set(g for g,v in atypes.items() if v == 2)
        exctypes.intersection_update(active_atypes) # clear up

        if not inctypes and not exctypes:
            type_filter = lambda x: True
        else:
            type_filter = (lambda x:
                (not inctypes or x.typ in inctypes) and
                (not exctypes or x.typ not in exctypes))

        # build node filter function
        node2name = {}
        check_assistants = tmoglob.opt["alist/inclAllocAsAssist"]
        def _node_filter(n):
            self.lrt_scheduler.interrupt(wx_yield=True)
            if type_filter(n):
                names = [n.name]
                if check_assistants:
                    names.extend(n.assistants)
                ismatch = False
                for name in names:
                    lastnode = node2name.get(name)
                    if lastnode is None or lastnode.get_dt() <= n.get_dt():
                        node2name[name] = n
                        ismatch = True
                return ismatch

        # do filter ('filt_nodes' is only used for building 'node2name' dict)
        filt_students = tmoglob.p.students.filter(_student_filter)
        filt_nodes = tmoglob.p.meetings.filter_nodes(_node_filter)

        # build allocation agents
        student_num = len(filt_students)
        aagents = []
        for student in filt_students:
            self.lrt_scheduler.interrupt(wx_yield=True)

            node = node2name.get(student.name)
            aagent = tmodata.AllocationAgent(student, node)
            aagent.detect_estimated_next_alloc(student_num)
            aagents.append(aagent)

        # update listctrl with a list of inter students
        self.allocationlist.UpdateList(aagents)
        self.allocationlist.PostItemSelectedEvent()  # post item_id -1!

    #=========================================================================#

    def QuickAllocate(self, event):
        if not tmoglob.p:
            return

        data = self.allocationlist.GetSelectionsData()
        if not data:
            data = self.allocationlist.GetAllData()
        self.parent.QuickAllocate(data)

    def ShowPassiveStudents(self, event):
        state = tmoglob.opt["alist/studentMode"]^1
        tmoglob.opt["alist/studentMode"] = state
        self.GroupOrTypIsChanged()

    def ShowStudentManager(self, event):
        if not tmoglob.p:
            return

        names = self.allocationlist.GetSelectionsText()
        dlg = studentmanager.ManageStudentDialog(self.parent, names)
        dlg.ShowModal()

        if dlg.is_modify:
            self.parent.UpdateMainView(tree_only_refresh=True)
            self.parent.SetModify()
        dlg.Destroy()

    def SelectAllAllocations2Name(self, event):
        names = self.allocationlist.GetSelectionsText()
        if names:

            self.parent.searchc1.SetValue("|".join(names))
            self.parent.MarkAllMatches()

    def SelectAllAllocations2FamName(self, event):
        data = self.allocationlist.GetSelectionsData()
        if data:
            family_names = [(d.s.name[0] + "*") for d in data]
            self.parent.searchc1.SetValue("|".join(family_names))
            self.parent.MarkAllMatches()

if __name__ == '__main__' :
    pass











