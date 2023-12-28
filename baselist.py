# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        baselist.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Construct the base listctrl for most of the higher level listctrl
implementations in this package.

"""

import wx
import sys
import time
import wx.lib.mixins.listctrl as listmix

import tmoimg
import tmoglob

#=============================================================================#

class Column:
    def __init__(self, label, width, align, getter, sorter=None, sorter2=None,
         image=None):
        self.label = label
        self.width = width
        self.align = align
        self.getter = getter
        self.sorter = sorter or getter  # if not, sorter == getter
        self.sorter2 = sorter2
        self._image = image

    @property
    def image(self):
        if isinstance(self._image, str):
            self._image = tmoimg.num(self._image)
        return self._image


class BaseList(wx.ListCtrl, listmix.ListCtrlAutoWidthMixin):
    def __init__(self, parent, columns, enable_auto_width=True,
            pos=wx.DefaultPosition, size=wx.DefaultSize,
            style=wx.LC_REPORT|wx.LC_VIRTUAL):
        wx.ListCtrl.__init__(self, parent, -1, pos, size, style)

        self.ShowGridStyle(tmoglob.opt["view/showGrid"])

        if enable_auto_width:
            listmix.ListCtrlAutoWidthMixin.__init__(self)

        # variables
        self.parent = parent
        self.attr = {}  # saves extra text attributes dynamical

        # a list like [data_id, ..]. The position within this list represent
        # the item_id (zero-based item position) in the wx.ListCtrl.
        self.itemIndexMap = []

        # dict like {data_id: data, ..}
        self.itemDataMap = {}

        # possible instance of hhLrtScheduler.LrtScheduler
        self.lrt_scheduler = None

        # col columns
        self.columns = columns  # list of instances of class Column

        # imagelist
        self.il = tmoimg.imagelist()
        self.SetImageList(self.il, wx.IMAGE_LIST_SMALL)

        # set Columns
        for i, data in enumerate(self.columns):
            self.InsertColumn(i, data.label, data.align)
            self.SetColumnWidth(i, data.width)
            if data.image is not None:
                self.SetColumnImage(i, data.image)

        # events
        self.Bind(wx.EVT_MOUSEWHEEL, self.OnMouseWheel)
        self.Bind(wx.EVT_KEY_DOWN, self.OnKey)

    #=========================================================================#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("Q"):
                self.CalcColumnWidth()
                self.SetFocus()
            if key == ord("A"):
                if not self.HasFlag(wx.LC_SINGLE_SEL):
                    if event.ShiftDown():
                        self.SetSelectAll(False)
                    else:
                        self.SetSelectAll()
        event.Skip()

    def OnMouseWheel(self, event):
        if event.ControlDown():
            step = event.GetWheelRotation()
            self.ScrollList(-step, -1)
        event.Skip()

    #=========================================================================#

    def IterList(self):
        for item_id in range(self.GetItemCount()):
            yield item_id, self.GetDataFromIndex(item_id)

    def FindItems(self, state=wx.LIST_STATE_SELECTED):
        res = []
        item_id = -1
        while True:
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL, state)
            if item_id == -1:
                break
            res.append(self.GetItem(item_id))
        return res

    def FindItemIds(self, state=wx.LIST_STATE_SELECTED):
        res = []
        item_id = -1
        while True:
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL, state)
            if item_id == -1:
                break
            res.append(item_id)
        return res

    def FindItemNames(self, state=wx.LIST_STATE_SELECTED):
        res = []
        item_id = -1
        while True:
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL, state)
            if item_id == -1:
                break
            res.append(self.GetItemText(item_id))
        return res

    def FindItemObjects(self, state=wx.LIST_STATE_SELECTED):
        res = []
        item_id = -1
        while True:
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL, state)
            if item_id == -1:
                break
            res.append(self.GetDataFromIndex(item_id))
        return res

    def FindItemTuples(self, state=wx.LIST_STATE_SELECTED):
        res = []
        item_id = -1
        while True:
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL, state)
            if item_id == -1:
                break
            res.append((item_id, self.GetDataFromIndex(item_id)))
        return res

    #=========================================================================#

    def SetSelectAll(self, mode=True):
        if mode:
            mode = wx.LIST_STATE_SELECTED
        for item_id in range(self.GetItemCount()):
            self.SetItemState(item_id, mode, wx.LIST_STATE_SELECTED)

    def Select2Text(self, *text):
        res = []
        item_id = self.GetNextItem(-1, wx.LIST_NEXT_ALL)
        while item_id != -1:
            mode = False
            if self.GetItemText(item_id) in text:
                mode = wx.LIST_STATE_SELECTED
                res.append(item_id)
            self.SetItemState(item_id, mode, wx.LIST_STATE_SELECTED)
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL)

        # make the first selected visible
        if res:
            self.Freeze()
            self.EnsureVisible(res[-1])
            self.EnsureVisible(res[0])
            self.Thaw()
        del res

    def Select2Data(self, *data):
        res = []
        item_id = self.GetNextItem(-1, wx.LIST_NEXT_ALL)
        while item_id != -1:
            mode = False
            if self.GetDataFromIndex(item_id) in data:
                mode = wx.LIST_STATE_SELECTED
                res.append(item_id)
            self.SetItemState(item_id, mode, wx.LIST_STATE_SELECTED)
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL)

        # make the first selected visible
        if res:
            self.Freeze()
            self.EnsureVisible(res[-1])
            self.EnsureVisible(res[0])
            self.Thaw()
        del res

    #=========================================================================#

    def GetSelection(self):
        item_id = self.GetNextItem(-1, wx.LIST_NEXT_ALL, wx.LIST_STATE_SELECTED)
        if item_id != -1:
            return item_id

    def GetSelections(self):
        return self.FindItemIds()

    def GetSelectionText(self):
        item_id = self.GetNextItem(-1, wx.LIST_NEXT_ALL, wx.LIST_STATE_SELECTED)
        if item_id != -1:
            return self.GetItemText(item_id)

    def GetSelectionsText(self):
        return self.FindItemNames()

    def GetSelectionData(self):
        item_id = self.GetNextItem(-1, wx.LIST_NEXT_ALL, wx.LIST_STATE_SELECTED)
        if item_id != -1:
            return self.GetDataFromIndex(item_id)

    def GetSelectionsData(self):
        return self.FindItemObjects()

    def GetSelectionTuple(self):
        item_id = self.GetNextItem(-1, wx.LIST_NEXT_ALL, wx.LIST_STATE_SELECTED)
        if item_id != -1:
            return (item_id, self.GetDataFromIndex(item_id))

    def GetSelectionsTuple(self):
        return self.FindItemTuples()

    #=========================================================================#

    def GetAllData(self):
        return [data for item_id, data in self.IterList()]

    def GetAllTuples(self):
        return list(self.IterList())

    def GetDataFromIndex(self, item_id):
        data_id = self.itemIndexMap[item_id]
        return self.itemDataMap[data_id]

    def GetItemText2Data(self, data, col):
        func = self.columns[col].getter
        text = func(data)
        return text

    #=========================================================================#

    def SetDataToIndex(self, item_id, data):
        data_id = self.itemIndexMap[item_id]
        self.itemDataMap[data_id] = data

    #=========================================================================#

    def PostItemSelectedEvent(self, item_id=None):
        event = wx.ListEvent(wx.EVT_LIST_ITEM_SELECTED.typeId, self.GetId())
        event.SetEventObject(self)
        if item_id is None:
            item_id = self.GetNextItem(-1, wx.LIST_NEXT_ALL,
                wx.LIST_STATE_SELECTED)
        event.SetIndex(item_id)
        wx.PostEvent(self.GetEventHandler(), event)

    def ShowGridStyle(self, state=True):
        style = self.GetWindowStyleFlag()
        extrastyle = wx.LC_HRULES|wx.LC_VRULES
        if state:
            style = style|extrastyle
            self.SetWindowStyleFlag(style)
        elif self.HasFlag(extrastyle):
            self.ToggleWindowStyle(extrastyle)

    def GetLabelWidth(self, item_id):
        if item_id == -1:
            return 0
        text = self.GetItemText(item_id)
        w, h = self.GetTextExtent(text)
        return w + 20

    def IsSelectionOnItem(self, pos):
        item_id, flags = self.HitTest(pos)
        tw = self.GetLabelWidth(item_id)
        click_on_nowhere = flags & wx.LIST_HITTEST_NOWHERE
        if not click_on_nowhere and (self.IsSelected(item_id) or tw > pos[0]):
            return True

    def CalcColumnWidth(self, cols=[]):
        self.Freeze()
        for col, data in enumerate(self.columns):
            if not cols or col in cols:
                cursize = self.GetColumnWidth(col)
                self.SetColumnWidth(col, wx.LIST_AUTOSIZE)
                newsize = self.GetColumnWidth(col)
                if newsize < cursize:
                    self.SetColumnWidth(col, wx.LIST_AUTOSIZE_USEHEADER)
                newsize = self.GetColumnWidth(col)
                if newsize < data.width:
                    self.SetColumnWidth(col, data.width)

                # ensure maxsize isn't exceeded
                newsize = self.GetColumnWidth(col)
                self.SetColumnWidth(col, min(newsize, tmoglob.max_col_width))
        self.Thaw()

    def GetItemAttr(self, item_id, color, bold=False):
        if tmoglob.opt["view/showZebra"] and not item_id % 2:
            key = (tuple(color), True, bold)
        else:
            key = (tuple(color), False, bold)

        if key not in self.attr:
            self.attr[key] = attr = wx.ListItemAttr()
            attr.SetTextColour(color)
            if key[1]:
                attr.SetBackgroundColour(tmoglob.color_grid)
            if key[2]:
                font = attr.GetFont()
                font.SetWeight(wx.FONTWEIGHT_BOLD)
                attr.SetFont(font)

        return self.attr[key]

    #=========================================================================#

    def InterruptIfNewTask(self):
        if self.lrt_scheduler:
            self.lrt_scheduler.interrupt(wx_yield=True)

    def UpdateList(self, data=None, filter_func=None):
        # collect objects
        if data is not None:
            if filter_func:
                filtered_data = []
                for d in data:
                    self.InterruptIfNewTask()
                    if filter_func(d):
                        filtered_data.append(d)
            else:
                filtered_data = data

            # create maps
            self.DeleteAllItems()
            self.itemDataMap = {}
            self.itemIndexMap = list(range(len(filtered_data)))
            for i, obj in zip(self.itemIndexMap, filtered_data):
                self.InterruptIfNewTask()
                self.itemDataMap[i] = obj

            # create columns and sort in right order
            self.SetItemCount(len(filtered_data))

        self.Refresh()

    #=========================================================================#

    def AppendVirtualItem(self, data, select=True):
        data_id = max(self.itemIndexMap or [-1]) + 1
        item_id = self.GetItemCount()
        # adapt maps
        self.itemIndexMap.append(data_id)
        self.itemDataMap[data_id] = data
        self.SetItemCount(item_id+1)
        if select:
            self.SetSelectAll(False)
            self.Select(item_id)
            self.EnsureVisible(item_id)
        return item_id

    def DeleteVirtualItem(self, item_id):
        self.DeleteItem(item_id)
        data_id = self.itemIndexMap.pop(item_id)
        return self.itemDataMap.pop(data_id)

    #=========================================================================#

    def OnGetItemText(self, item_id, col):
        data = self.GetDataFromIndex(item_id)
        return self.GetItemText2Data(data, col)

    def OnGetItemAttr(self, item_id):
        data = self.GetDataFromIndex(item_id)
        color = tmoglob.color_default
        return self.GetItemAttr(item_id, color)


class BaseListSorted(BaseList):
    def __init__(self, parent, columns, enable_auto_width=True,
         pos=wx.DefaultPosition, size=wx.DefaultSize,
         style=wx.LC_REPORT|wx.LC_VIRTUAL):
        super().__init__(parent, columns, enable_auto_width, pos,
            size, style)

        self._do_sort = True

        # implement sort function
        self.SetColumnCount(len(columns))
        self.Bind(wx.EVT_LIST_COL_CLICK, self.__onColClick, self)

    #=========================================================================#
    # some methods are imported/updated from
    # wx.lib.mixins.listctrl.ColumnSorterMixin

    def __onColClick(self, event):
        if self._do_sort and self.GetItemCount():
            oldCol = self._col
            self._col = col = event.GetColumn()
            self._colSortFlag[col] = int(not self._colSortFlag[col])
            self.SortItems(self.GetColumnSorter())
            self.__updateImages(oldCol)
        event.Skip()

    def __updateImages(self, oldCol):
        sortImages = self.GetSortImages()
        if self._col != -1 and sortImages[0] != -1:
            img = sortImages[self._colSortFlag[self._col]]
            if self._col != oldCol != -1:
                oldColimg = self.columns[oldCol].image
                if oldColimg is not None:
                    # set the normal column image
                    self.SetColumnImage(oldCol, oldColimg)
                else:
                    # clear the image
                    self.ClearColumnImageCorrect(oldCol)
            self.SetColumnImage(self._col, img)

    #=========================================================================#

    def GetSortImages(self):
        return (tmoimg.num(r"arrow-dn-small"),
            tmoimg.num(r"arrow-up-small"))

    def GetSortState(self):
        return (self._col, self._colSortFlag[self._col])

    def GetColumnWidths(self):
        rv = []
        for x in range(len(self._colSortFlag)):
            rv.append(self.GetColumnWidth(x))
        return rv

    def GetColumnSorter(self):
        def do_sort_now(*args):
            self.InterruptIfNewTask()  # add interrupt query
            return self.MyColumnKeySorter(*args)

        return do_sort_now

    def MyColumnSorter(self, key1, key2):  # obsolete function!!
        # can be overwrite
        col = self._col
        ascending = self._colSortFlag[col]
        data1 = self.itemDataMap[key1]
        data2 = self.itemDataMap[key2]

        func = self.columns[col].sorter
        try:
            cmpVal = cmp(func(data1).lower(), func(data2).lower())
        except AttributeError:
            cmpVal = cmp(func(data1), func(data2))

        # sort secondary if there is a second sorter
        func2 = self.columns[col].sorter2
        if not cmpVal and func2:
            try:
                cmpVal = cmp(func2(data1).lower(), func2(data2).lower())
            except AttributeError:
                cmpVal = cmp(func2(data1), func2(data2))

        if ascending:
            return cmpVal
        else:
            return -cmpVal

    def MyColumnKeySorter(self, key):
        # can be overwrite
        col = self._col
        data = self.itemDataMap[key]

        func = self.columns[col].sorter
        try:
            cmpVal = func(data).lower()
        except AttributeError:
            cmpVal = func(data)

        # sort secondary if there is a second sorter
        func2 = self.columns[col].sorter2
        if func2:
            try:
                cmpVal = (cmpVal, func2(data).lower())
            except AttributeError:
                cmpVal = (cmpVal, func2(data))

        return cmpVal

    def SetSortState(self, col, ascending=1):
        self._col = col
        self._colSortFlag[col] = ascending

    def SetColumnCount(self, newNumColumns):
        self._colSortFlag = [0] * newNumColumns
        self._col = -1

    def ClearColumnImageCorrect(self, col):
        if col != -1:
            self.ClearColumnImage(col)  # clear the image

            # hack to improve the column image clearing
            colitem = self.GetColumn(col)
            mask = colitem.GetMask()
            if mask & wx.LIST_MASK_IMAGE:
                mask -= wx.LIST_MASK_IMAGE
            colitem.SetMask(mask)
            self.SetColumn(col, colitem)

    def SortItems(self, keyfunc=None):
        seldata = set(self.GetSelectionsData())

        items = list(self.itemDataMap.keys())
        descending = self._colSortFlag[self._col]^1
        items.sort(key=keyfunc, reverse=descending)
        self.itemIndexMap = items

        # update selection
        item_id = -1
        while True:
            item_id = self.GetNextItem(item_id, wx.LIST_NEXT_ALL)
            if item_id == -1:
                break

            mode = (self.GetDataFromIndex(item_id) in seldata and
                wx.LIST_STATE_SELECTED)
            self.SetItemState(item_id, mode, wx.LIST_STATE_SELECTED)

        self.Refresh()

    def SortListItems(self, col=-1, ascending=1):
        if self._do_sort and self.GetItemCount():
            oldCol = self._col
            if col != -1:
                self._col = col
                self._colSortFlag[col] = ascending
            self.SortItems(self.GetColumnSorter())
            self.__updateImages(oldCol)

    def EnableSorting(self, state):
        self._do_sort = state
        if not state:
            self.ClearColumnImageCorrect(self._col)

    def IsSortingEnabled(self):
        return self._do_sort

    def UpdateList(self, *args, **kwargs):
        BaseList.UpdateList(self, *args, **kwargs)
        if self._do_sort and self.GetItemCount():
            self.SortListItems(-1, -1)  # sort to last active sort state

if __name__ == "__main__":
    pass






