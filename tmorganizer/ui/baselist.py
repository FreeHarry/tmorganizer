#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Construct the base listctrl for most of the higher level listctrl
implementations in this package.
"""

import wx

from aclib.ui.listctrl import *

from tmorganizer import conf, imglib


class BaseList(VListCtrl):
    def __init__(self, parent, columns,
                 pos=wx.DefaultPosition, size=wx.DefaultSize, style=0):
        super().__init__(parent, columns, pos=pos, size=size, style=style)

        self.EnableGridStyle(conf.opt["view/showGrid"])
        self.EnableZebraStyle(conf.opt["view/showZebra"])
        self.SetImageList(imglib.wximagelist(), wx.IMAGE_LIST_SMALL)
        self.SetSortImages(imglib.pos(r"arrow-up-small"),
                           imglib.pos(r"arrow-dn-small"))

        # Possible instance of aclib.lrtscheduler.lrtscheduler
        self.lrt_scheduler = None

        # Events
        self.Bind(wx.EVT_KEY_DOWN, self.OnKey)

    #==========#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("Q"):
                self.CalcColumnWidth()
                self.SetFocus()
        event.Skip()

    #==========#

    def InterruptIfNewTask(self):
        if self.lrt_scheduler:
            self.lrt_scheduler.interrupt(wx_yield=True)

    def ColumnSortWrapper(self, *args):
        self.InterruptIfNewTask()
        return super().ColumnSortWrapper(*args)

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

                # Ensure maxsize isn't exceeded
                newsize = self.GetColumnWidth(col)
                self.SetColumnWidth(col, min(newsize, conf.MAX_COL_WIDTH))
        self.Thaw()

    #==========#

    def OnGetItemAttr(self, item_id):
        data = self.GetDataFromIndex(item_id)
        color = conf.FG_COLOR_DEFAULT
        return self.GetItemAttr(item_id, fgcolor=color)
