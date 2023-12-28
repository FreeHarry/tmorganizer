# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        basetree.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Construct the base dataviewctrl for most of the higher level dataviewctrl
implementations in this package.

"""

import wx
import wx.dataview
from collections import OrderedDict

import tmoimg
import tmodata
import tmoglob

#=============================================================================#

class Column:
    def __init__(self, label, width, align, getter, setter=None,
         typ="string", bmp=None):
        self.label = label
        self.width = width
        self.align = align
        self.getter = getter
        self.setter = setter
        self.typ = typ
        self._bmp = bmp

    @property
    def bmp(self):
        if isinstance(self._bmp, str):
            self._bmp = tmoimg.bmp(self._bmp)
        return self._bmp


class Level:
    def __init__(self, pos=0, name="", data=None, parent=None,
         container=False, color=None, image=None):
        self.pos = pos  # the position of the level indentation (root is 0)
        self.name = name
        self.data = data
        self.parent = parent  # the parent level object
        self.container = container  # is it a container; True or False
        self.color = color
        self.image = image

        self.children = []
        self.child_pos = 0  # the position of the level in parents children

    def is_container(self):
        return self.container

    def add_child(self, child):
        if not self.is_container():
            raise TypeError("Object isn't a container")
        self.children.append(child)
        child.child_pos = len(self.children)-1

    def get_lowest_child(self):
        if self.children:
            return self.children[-1].get_lowest_child()
        return self

    def iter_all(self):
        for child in self.children:
            yield child
            if child.children:
                for subchild in child.iter_all():
                    yield subchild

    def iter_children(self):
        for child in self.children:
            yield child

    def right(self):
        try:
            return self.children[0]
        except IndexError:
            return

    def left(self):
        if self.parent:
            try:
                return self.parent.children[self.child_pos+1]
            except IndexError:
                return self.parent.left()

    def before(self):
        pos = self.child_pos-1
        if pos < 0:
            return self.parent
        level = self.parent.children[pos]
        while level.children:  # go up to the deepest level in branch
            level = level.children[-1]
        return level

    def after(self):
        level = self.right()
        if level:
            return level
        return self.left()


class BaseTreeModel(wx.dataview.PyDataViewModel):
    def __init__(self, data, columns):
        super().__init__()
        self.data = data  # instance of Level()
        self.columns = columns  # list of instances of Column()

        self.il = tmoimg.imagelist()
        self.UseWeakRefs(True)

        self.ItemToLevel = self.ItemToObject
        self.LevelToItem = self.ObjectToItem

    def GetColumnCount(self):
        return len(self.columns)

    def GetColumnType(self, col):
        return self.columns[col].typ

    def GetChildren(self, item, children):
        level = self.data
        if item:
            level = self.ItemToLevel(item)
        if level.children:
            for child in level.children:
                children.append(self.LevelToItem(child))
            return len(level.children)
        return 0

    def IsContainer(self, item):
        if not item:
            return True

        level = self.ItemToLevel(item)
        return bool(level.is_container())

    def HasContainerColumns(self, item):
        return True

    def GetParent(self, item):
        if not item:
            return wx.dataview.NullDataViewItem

        level = self.ItemToLevel(item)
        if level.pos <= 1:
            return wx.dataview.NullDataViewItem
        else:
            return self.LevelToItem(level.parent)

    def GetValue(self, item, col, only_text=False):
        level = self.ItemToLevel(item)
        if not col:
            value = level.name  # level.name have the priority
            if not value:
                func = self.columns[col].getter
                value = func(level.data)
            if only_text:
                return value
            image = self.il.GetIcon(level.image)
            return wx.dataview.DataViewIconText(value, image)
        else:
            value = level.name  # level.name have the priority
            if not value:
                func = self.columns[col].getter
                value = func(level.data)
            if self.GetColumnType(col) == "bool":
                return bool(value)
            return value.replace("\n", tmoglob.sym_linesep)  # replace line seps

    def GetStrValue(self, item, col):
        if self.GetColumnType(col) == "string":
            return self.GetValue(item, col, True)
        return ""

    #=========================================================================#

    def Recharge(self, data):
        self.data = data
        self.Cleared()


class BaseTree(wx.dataview.DataViewCtrl):
    def __init__(self, parent, style=wx.dataview.DV_MULTIPLE):
        super().__init__(parent, style=style)

        self.ShowGridStyle(tmoglob.opt["view/showGrid"])
        self.ShowZebraStyle(tmoglob.opt["view/showZebra"])

        self.pymodel = None
        self.sel = []

        # possible instance of hhLrtScheduler.LrtScheduler
        self.lrt_scheduler = None

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)
        self.Bind(wx.EVT_SCROLLWIN, self.OnWinScroll)

    #=========================================================================#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("Q"):
                self.SetBestColumnWidth()
            elif key == ord("A"):
                if not self.HasFlag(wx.dataview.DV_SINGLE):
                    if event.ShiftDown():
                        self.UnselectAll()
                    else:
                        self.SelectAll()
        event.Skip()

    def OnWinScroll(self, event):
        if wx.GetMouseState().ControlDown():
            event.SetOrientation(wx.HORIZONTAL)
        event.Skip()

    #=========================================================================#

    def InterruptIfNewTask(self):
        if self.lrt_scheduler:
            self.lrt_scheduler.interrupt(wx_yield=True)

    def AssociateModel(self, model):
        self.pymodel = model  # instance of BaseTreeModel()
        super().AssociateModel(model)

    def CreateColumns(self, columns):
        for col, data in enumerate(columns):
            if not col:
                acol = self.AppendIconTextColumn(data.label, col,
                    width=data.width, align=data.align)
            elif data.typ == "bool":
                acol = self.AppendToggleColumn(data.label, col,
                    width=data.width,
                    mode=wx.dataview.DATAVIEW_CELL_ACTIVATABLE,
                    align=data.align)
            else:
                acol = self.AppendTextColumn(data.label, col,
                    width=data.width, align=data.align)

            if data.bmp is not None:
                acol.SetBitmap(data.bmp)

    def IsContainer(self, item):
        return self.pymodel.IsContainer(item)

    def ItemToLevel(self, item):
        return self.pymodel.ItemToLevel(item)

    def ItemsToLevels(self, items):
        return OrderedDict([(self.pymodel.ItemToLevel(item), item)
            for item in items])

    def LevelToItem(self, level):
        return self.pymodel.LevelToItem(level)

    def LevelsToItems(self, levels):
        return OrderedDict([(self.pymodel.LevelToItem(level), level)
            for level in levels])

    def UpdateTree(self, data):
        self.pymodel.Recharge(data)

    def IterTree(self, item=None):
        data = self.pymodel.ItemToLevel(item) if item else self.pymodel.data
        for level in data.iter_all():
            yield self.pymodel.LevelToItem(level), level

    def IterChildren(self, item=None):
        data = self.pymodel.ItemToLevel(item) if item else self.pymodel.data
        for level in data.iter_children():
            yield self.pymodel.LevelToItem(level), level

    def IterSelection(self):
        for item in self.GetSelections():
            level = self.pymodel.ItemToLevel(item)
            yield item, level

    def IterSelectionTops(self):
        sel = self.GetSelections()
        for item in sel:
            parent = self.pymodel.GetParent(item)
            while parent != wx.dataview.NullDataViewItem:
                if parent not in sel:
                    parent = self.pymodel.GetParent(parent)
                else:
                    break
            if parent == wx.dataview.NullDataViewItem:
                level = self.pymodel.ItemToLevel(item)
                yield item, level

    def IterSelectionTree(self):
        items2levels = self.ItemsToLevels(self.GetSelections())
        for level, item in items2levels.items():
            yield item, level
            if level.children:
                for sublevel in level.iter_all():
                    if sublevel not in items2levels:
                        yield self.pymodel.LevelToItem(sublevel), sublevel

    def PostSelectionChangedEvent(self, item=None):
        event = wx.dataview.DataViewEvent(
            wx.dataview.EVT_DATAVIEW_SELECTION_CHANGED.typeId, self.GetId())
        event.SetEventObject(self)
        if item:
            event.SetItem(item)
        wx.PostEvent(self.GetEventHandler(), event)

    def GetHeaderHeight(self):
        return 23  # currently a standard value

    def GetSelectedItemRect(self, to_screen=False):
        item = self.GetSelectedItem()
        if not item:
            return wx.Rect()

        rect = self.GetItemRect(item)
        if to_screen:
            rect = self.GetItemRect(item)
            pos = self.ClientToScreen((rect.x, rect.y))
            rect.SetPosition(pos)

        return rect

    #=========================================================================#

    def SelectSingle(self, item, raise_event=True):
        self.UnselectAll(False)
        self.Select(item)
        self.SetCurrentItem(item)
        self.EnsureVisible(item)
        if raise_event:
            self.PostSelectionChangedEvent(item)

    def Select2Data(self, data, unselect_others=False, raise_event=True):
        if unselect_others:
            self.UnselectAll(False)
        data = set(data)  # make a set, because it is more faster!
        for item, level in self.IterTree():
            if level.data in data:
                self.Select(item)
        selitems = self.GetSelectedItems()
        if selitems:
            self.EnsureVisible(selitems[0])
        if raise_event:
            self.PostSelectionChangedEvent()

    def SelectAll(self, raise_event=True):
        super().SelectAll()
        if raise_event:
            self.PostSelectionChangedEvent()

    def UnselectSingle(self, item, raise_event=True):
        self.Unselect(item)
        if raise_event:
            self.PostSelectionChangedEvent(item)

    def UnselectAll(self, raise_event=True):
        super().UnselectAll()
        if raise_event:
            self.PostSelectionChangedEvent()

    def GetSelections(self):
        # save and bind the buffer to this class, otherwise there are
        # incomprehensible errors
        self.sel = super().GetSelections()
        return self.sel

    def GetSelectedItem(self):
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return item

    def GetSelectedItems(self):
        return [item for item, level in self.IterSelection()]

    def GetSelectedTopItems(self):
        return [item for item, level in self.IterSelectionTops()]

    def GetSelectedLevel(self):
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return self.pymodel.ItemToLevel(item)

    def GetSelectedLevels(self):
        return [level for item, level in self.IterSelection()]

    def GetSelectedTopLevels(self):
        return [level for item, level in self.IterSelectionTops()]

    def GetSelectedLevelData(self):
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return self.pymodel.ItemToLevel(item).data

    def GetSelectedLevelsData(self):
        return [level.data for item, level in self.IterSelection()]

    def GetSelectedTopLevelsData(self):
        return [level.data for item, level in self.IterSelectionTops()]

    #=========================================================================#

    def ExpandAll(self, item=None):
        item and self.Expand(item)
        for subitem, level in self.IterTree(item):
            if level.children:
                self.Expand(subitem)

    def ExpandSelection(self):
        for subitem, level in self.IterSelectionTops():
            if level.children:
                self.ExpandAll(subitem)

    def CollapseAll(self, item=None):
        item and self.Collapse(item)
        for subitem, level in self.IterTree(item):
            if level.children:
                self.Collapse(subitem)

    def CollapseSelection(self):
        for subitem, level in self.IterSelectionTops():
            if level.children:
                self.Collapse(subitem)

    def RefreshTree(self, item=None):
        item and self.pymodel.ItemChanged(item)
        for subitem, level in self.IterTree(item):
            self.pymodel.ItemChanged(subitem)

    def RefreshTreeSelection(self):
        items2levels = self.ItemsToLevels(self.GetSelections())
        for level, item in items2levels.items():
            self.pymodel.ItemChanged(item)
            for subitem, level in self.IterTree(item):
                if level not in items2levels:
                    self.pymodel.ItemChanged(subitem)

    def RefreshItem(self, item):
        self.pymodel.ItemChanged(item)

    def EnsureVisibleAtDisplayLine(self, item, lineno=3):
        self.EnsureVisible(self.GetLastTopExpandedItem())
        self.EnsureVisible(item)
        self.ScrollLines(-lineno)

    def GetFirstItem(self, item=None):
        data = self.pymodel.ItemToLevel(item) if item else self.pymodel.data
        if data.children:
            return self.pymodel.LevelToItem(data.children[0])
        return self.pymodel.LevelToItem(data)

    def GetFirstVisibleItem(self):
        item, col = self.HitTest(wx.Point(0, 0))
        return item

    def GetLastVisibleItem(self):
        size = self.GetClientSize()
        item, col = self.HitTest(wx.Point(0,
            size.height-self.GetHeaderHeight()))
        if not item:
            return self.GetLastItem()
        return item

    def GetLastItem(self, item=None):
        data = self.pymodel.ItemToLevel(item) if item else self.pymodel.data
        return self.pymodel.LevelToItem(data.get_lowest_child())

    def GetLastTopItem(self):
        data = self.pymodel.data
        children = data.children
        if children:
            data = children[-1]
        return self.pymodel.LevelToItem(data)

    def GetLastTopExpandedItem(self):
        item = self.GetLastTopItem()
        while self.IsExpanded(item):
            data = self.pymodel.ItemToLevel(item)
            if not data.children:
                break
            item = self.pymodel.LevelToItem(data.children[-1])
        return item

    #=========================================================================#

    def ShowGridStyle(self, state=True):
        style = self.GetWindowStyleFlag()
        extrastyle = wx.dataview.DV_HORIZ_RULES|wx.dataview.DV_VERT_RULES
        if state:
            style = style|extrastyle
            self.SetWindowStyleFlag(style)
        elif self.HasFlag(extrastyle):
            self.ToggleWindowStyle(extrastyle)

    def ShowZebraStyle(self, state=True):
        style = self.GetWindowStyleFlag()
        extrastyle = wx.dataview.DV_ROW_LINES
        if state:
            style = style|extrastyle
            self.SetWindowStyleFlag(style)
        elif self.HasFlag(extrastyle):
            self.ToggleWindowStyle(extrastyle)

    def SetBestColumnWidth(self):
        for col in self.GetColumns():
            col.SetWidth(wx.COL_WIDTH_AUTOSIZE)
            # ensure maxsize isn't exceeded and
            # set real (else EnsureVisible is very slow)
            col.SetWidth(min(col.GetWidth(), tmoglob.max_col_width))

if __name__ == "__main__":
    pass





