#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Constructs the specific schedule treectrl for displaying a project tree.
"""

import time
import datetime

import wx

import aclib.etc

from tmorganizer import conf, imglib
from tmorganizer.core import units, agents
from tmorganizer.ui import basetree, dragging
from tmorganizer.ui.dialogs import allocdlg, conflictdlg


COLUMNS = [
    basetree.Column(_("Title"), 420, wx.ALIGN_LEFT,
                    getter=lambda d:d.get_trimmed_title(1),
                    ),
    basetree.Column(_("Scheme"), 100, wx.ALIGN_LEFT,
                    getter=lambda d:d.scheme,
                    ),
    basetree.Column(_("Length"), 80, wx.ALIGN_CENTER,
                    getter=lambda d:d.get_minutes_str(),
                    ),
    basetree.Column(_("Type"), 80, wx.ALIGN_CENTER,
                    getter=lambda d:d.get_type_str(),
                    ),
    basetree.Column(_("Student"), 120, wx.ALIGN_RIGHT,
                    getter=lambda d:d.get_name_str(),
                    ),
    basetree.Column(_("Assistants"), 120, wx.ALIGN_LEFT,
                    getter=lambda d:d.get_assistants_str_full(),
                    ),
    basetree.Column(_("Study no."), 50, wx.ALIGN_RIGHT,
                    getter=lambda d:isinstance(
                        d, units.JNode) and d.get_study_str(mode=1) or "",
                    bmp_name="study",
                    ),
    basetree.Column(_("Notified at"), 100, wx.ALIGN_CENTER,
                    getter=lambda d:d.is_notified_str(),
                    ),
    basetree.Column(_("Comment"), 100, wx.ALIGN_LEFT,
                    getter=lambda d:d.comment,
                    bmp_name="comment",
                    ),
]

#=============================================================================#


class TreeModel(basetree.BaseTreeModel):
    def __init__(self, data, columns, mainwin):
        super().__init__(data, columns)
        self.mainwin = mainwin  # mainwin; must be instance of mainwin.BaseFrame

    def IsEnabled(self, item, col):
        level = self.ItemToLevel(item)
        coldata = self.columns[col]
        if coldata.typ == "bool":
            return not level.is_container()
        return True

    def GetAttr(self, item, col, attr):
        level = self.ItemToLevel(item)
        color = level.data.get_textcolor()
        attr.SetColour(color)
        if level.pos == 1:
            attr.SetBackgroundColour(conf.BG_COLOR_MEETING)
            attr.SetBold(True)
        return True

    def SetValue(self, value, item, col):
        level = self.ItemToLevel(item)
        if not level.is_container():
            coldata = self.columns[col]
            if coldata.typ == "bool":
                func = self.columns[col].setter
                func(level.data, bool(value))
                self.mainwin.UpdateMainView(tree=False, alist=False)
                self.mainwin.SetModify(True)
                return True
        return False

#=============================================================================#


class ScheduleTree(basetree.BaseTree):
    def __init__(self, parent, mainwin):
        super().__init__(parent)

        self.parent = parent
        self.mainwin = mainwin
        self.dragimage = None

        # Set columns and an empty default model
        self.CreateColumns(COLUMNS)
        self.UpdateModel(TreeModel(basetree.Level(), COLUMNS, self.mainwin))

        # Set drop target
        dtarget = dragging.TreeDropTarget(self)
        self.SetDropTarget(dtarget)

        self.Bind(wx.dataview.EVT_DATAVIEW_ITEM_BEGIN_DRAG, self.OnBeginDrag)
        self.Bind(dragging.EVT_DRAG_OVER, self.OnDragOver)
        self.Bind(dragging.EVT_DROP, self.OnDrop)

    #==========#

    # @aclib.etc.timeit_decorator
    def UpdateTree(self, meetings):
        # Fill function
        def fill_levels(level, datalist):
            for node in datalist:
                # Build attributes
                name = ""  # always emtpy on schedule tree!
                if isinstance(node, units.MNode):
                    container = True
                elif isinstance(node, units.FNode):
                    container = True
                elif isinstance(node, units.JNode):
                    container = False
                    if node.children:
                        container = True
                else:
                    raise Exception("Wrong type of data!")

                # Build level object
                sublevel = basetree.Level(level.pos+1, name, node,
                                          level, container)
                level.add_child(sublevel)

                # Go one level deeper
                fill_levels(sublevel, node.children)

        # Create the intermediate tree model structure
        lev0 = basetree.Level(0, container=True)
        fill_levels(lev0, meetings)

        # Recharge tree
        # self.pymodel.Recharge(lev0)
        self.UpdateModel(TreeModel(lev0, COLUMNS, self.mainwin))

        # Smart tree expanding (dependent to folding options)
        self.SmartExpand()

    def SmartExpand(self):
        collaps_dt = datetime.datetime.today() - datetime.timedelta(
            conf.opt["display/foldExpiredMtg"][1])
        for item, level in self.IterChildren():
            self.ExpandAll(item)  # first expand all!
            meeting = level.data
            if conf.opt["display/foldExpiredMtg"][0] and \
                    meeting.get_dt() < collaps_dt:
                self.Collapse(item)  # collapse again
            elif conf.opt["display/foldBlckMtg"] and \
                    meeting.is_blocked():
                self.Collapse(item)  # collapse again

    #==========#

    def IsDragging(self):
        return bool(self.dragimage)

    def OnBeginDrag(self, event):
        srcwin = event.GetEventObject()
        if srcwin == self:
            item = event.GetItem()
            level = self.ItemToLevel(item)
            allocator = agents.get_allocator(level.data)
            if allocator.n.is_empty():
                return
        else:
            item = event.GetIndex()
            allocator = srcwin.GetDataFromIndex(item)

        self.SetFocus()
        self.UnselectAll()

        dragsrc = dragging.TreeDropSource(srcwin)

        self.dragimage = dragging.DragImage(srcwin, allocator, item)
        point = 0, self.dragimage.get_size().height
        self.dragimage.BeginDrag(point, srcwin, fullScreen=True)

        # Show is done automatical within DragImage. Move, because of a bug,
        # that flicker the window at top-left screen corner when start dragging
        # self.dragimage.Show()

        result = dragsrc.DoDragDrop(flags=wx.Drag_AllowMove)

        self.dragimage.Hide()
        self.dragimage.EndDrag()
        self.dragimage = None

        self.Refresh()

    def OnDragOver(self, event):
        item = event.GetItem()
        point = event.GetPoint()
        from_outside = event.IsFromOutside()
        srcwin = event.GetEventObject()

        # Calc dragimage moving point, because the dragimage is connected
        # with the original source window
        cpoint = point + (srcwin.GetScreenPosition() -
                          self.dragimage.parent.GetScreenPosition())

        self.dragimage.Move(cpoint)  # show and update dragimage
        if from_outside or not item.IsOk():
            if from_outside:
                # Refresh the info panels dependent to name in allocation list
                sel = self.mainwin.allocationlist.GetSelections()
                if self.mainwin.globsel.get("alist") != sel:
                    self.mainwin.globsel = {"alist": sel}
                    self.mainwin.UpdateMainView(tree=False, alist=False)
            event.Veto()
            return

        # Highlight item and ensure it is expanded
        if self.IsContainer(item) and not self.IsExpanded(item):
            level = self.ItemToLevel(item)
            if not level.data.is_blocked():
                self.ExpandAll(item)
        if not self.IsSelected(item):
            self.SelectSingle(item, raise_event=False)

        # Refresh the info panels dependent to name in schedule tree
        sel = self.GetSelectedLevelsData()
        if self.mainwin.globsel.get("tree") != sel:
            self.mainwin.globsel = {"tree": sel}
            self.mainwin.UpdateMainView(tree=False, alist=False)

        # Scroll up or down, if it's necessary
        w, h = self.GetSize()
        if point.y < 30:
            self.ScrollLines(-1)
        elif point.y > h-30:
            self.ScrollLines(1)

        # Validate drag data and allow moving
        level = self.ItemToLevel(item)
        allocator = agents.get_allocator(level.data)
        if not self.IsValidDropData(allocator):
            event.Veto()

    def OnDrop(self, event):
        self.dragimage.Hide()

        item = event.GetItem()
        point = event.GetPoint()
        is_ctrl_down = event.IsCtrlDown()
        level = self.ItemToLevel(item)

        allocator = agents.get_allocator(level.data)
        if not self.dragimage.from_outside and \
                (conf.opt["display/popupAtDnd"] or is_ctrl_down):
            self.OnDropPopupMenu(point, allocator, item)
        else:
            self.ApplyDropData(allocator, item)

    def OnDropPopupMenu(self, point, allocator, item):
        dragdata = self.dragimage.data
        args = (allocator, item)

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Swap students and assistants"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(
            self.ApplyDropData, *(args+(1,))), item)

        item = wx.MenuItem(popupmenu, -1, _("Swap students only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(
            self.ApplyDropData, *(args+(2,))), item)

        item = wx.MenuItem(popupmenu, -1, _("Swap assistants only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(
            self.ApplyDropData, *(args+(3,))), item)

        # Collect allocation agents and further menu items
        allocators = [agents.get_allocator(s)
                      for s in ([dragdata.n.get_student()] +
                                dragdata.n.get_assistant_students()) if s]
        if allocators:
            popupmenu.AppendSeparator()
            for a in allocators:
                item = wx.MenuItem(
                    popupmenu, -1,
                    _("Allocate '{name}' new").format(name=a.s.get_name_str()))
                popupmenu.Append(item)
                self.Bind(wx.EVT_MENU, aclib.etc.ffunc(
                    self.ApplyDropData, *(args+(a,))), item)

        self.PopupMenu(popupmenu, point)
        popupmenu.Destroy()

    #==========#

    def UpdateNode(self, srcnode, dstnode):
        dstnode.typ = srcnode.typ
        dstnode.name = srcnode.name
        dstnode.assistants = srcnode.assistants
        if isinstance(dstnode, units.JNode):
            dstnode.set_study_id(srcnode.get_study_id())

        # Reset notify state too, if a future-date is changed
        if dstnode.is_dt_in_future():
            dstnode.notified = []

        return True

    def SwapNodes(self, srcnode, dstnode, dropmode=0):
        # Build temp nodes for checking
        node1 = srcnode.get_deepcopy()
        node2 = dstnode.get_deepcopy()

        # Preset temp node swaping and swap mode
        if dropmode in (0, 1):
            node1.name, node2.name = node2.name, node1.name
            node1.assistants, node2.assistants = \
                node2.assistants, node1.assistants
            swapmode = ["name", "assistants", "study", "study_src", "notified"]
        elif dropmode == 2:
            node1.name, node2.name = node2.name, node1.name
            swapmode = ["name", "study", "study_src", "notified"]
        elif dropmode == 3:
            node1.assistants, node2.assistants = \
                node2.assistants, node1.assistants
            swapmode = ["assistants"]
        else:
            raise Exception("Wrong drop mode")

        # Check and show warnings in an dialog if there are one
        if conflictdlg.FindConflicts(
                self.parent, node1, node2,
                ask_before_swap=conf.opt["display/askAtSwap"]):
            return False

        # Do swap with according swap mode
        conf.p.meetings.swap(srcnode, dstnode, swapmode)

        # Reset notify states too, if future-dates are changed
        for node in (srcnode, dstnode):
            if node.is_dt_in_future():
                node.notified = []

        return True

    def ApplyDropData(self, dropdata, dropitem, dropmode=0):
        dragdata = self.dragimage.data
        if isinstance(dropmode, agents.Allocator):
            dragdata = dropmode

        # Set from allocation list or copy inside the schedule tree
        if self.dragimage.from_outside or dragdata == dropmode:
            dlg = allocdlg.AllocDialog(self.mainwin)
            dlg.InitWorkMode(dragdata, dropdata)
            if dlg.ShowModal() != wx.ID_OK:
                return

            newnode = dlg.GetNode()
            if not self.UpdateNode(newnode, dropdata.n):
                return

        # Swap inside the schedule tree
        else:
            if not self.SwapNodes(dragdata.n, dropdata.n, dropmode):
                return
            self.RefreshItem(self.dragimage.item)

        # Reset quick access buffers
        conf.p.meetings.update_core_buffers()

        # Set modify state, update allocationlist and refresh tree items
        self.RefreshItem(dropitem)
        self.mainwin.UpdateMainView(tree=False)
        self.mainwin.SetModify(True)

    def IsValidDropData(self, dropdata):
        dragdata = self.dragimage.data
        dragstudent = dragdata.s
        dropstudent = dropdata.s

        if not self.dragimage.from_outside and dragdata.n == dropdata.n:
            return False
        elif self.dragimage.from_outside and not conf.opt["warning/absences"] \
                and dragstudent.get_absence(dropdata.n.get_dt()):
            return False

        return True
