# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Construct the base listctrl for most of the higher level listctrl
implementations in this package.
"""

import wx
from ablib.ui.listctrl import (  # noqa: F401
    EVT_LIST_ITEM_STATE_IMG_CHANGED,
    Column,
    VListCtrl,
)
from ablib.ui.scaling import dlu

from tmorganizer import conf, imglib


class BaseList(VListCtrl):
    def __init__(
        self,
        parent,
        columns,
        pos=wx.DefaultPosition,
        size=wx.DefaultSize,
        style=0,
        **kwargs,
    ):
        super().__init__(
            parent, columns, pos=pos, size=size, style=style, **kwargs
        )

        self.enable_grid_style(conf.opt["view/showGrid"])
        self.enable_zebra_style(conf.opt["view/showZebra"])
        self.SetSmallImages(imglib.bundles())
        for col, data in enumerate(self.columns):
            if data.image is not None:
                # Set it again, because the images weren't available before
                self.SetColumnImage(col, data.image)
                self.hide_clipped_header_text(col)
        self.set_sort_images(
            imglib.pos(r"arrow-up-small"), imglib.pos(r"arrow-dn-small")
        )

        # Possible instance of ablib.lrtscheduler.lrtscheduler
        self.lrt_scheduler = None

        # Events
        self.Bind(wx.EVT_KEY_DOWN, self.key_stroke)

    # ========== #

    def OnGetItemAttr(self, item_id):
        """Overwrites original wx-method"""
        color = conf.FG_COLOR_DEFAULT
        return self.get_item_attr(item_id, fgcolor=color)

    # ========== #

    def key_stroke(self, evt):
        key = evt.GetKeyCode()
        if evt.ControlDown():
            if key == ord("Q"):
                self.calc_column_width()
                self.SetFocus()
        evt.Skip()

    # ========== #

    def interrupt_if_new_task(self):
        if self.lrt_scheduler:
            self.lrt_scheduler.interrupt(wx_yield=True)

    def column_sort_wrapper(self, *args):
        self.interrupt_if_new_task()
        return super().column_sort_wrapper(*args)

    def calc_column_width(self, cols=[]):
        self.Freeze()
        for col, data in enumerate(self.columns):
            if not cols or col in cols:
                cursize = self.GetColumnWidth(col)
                self.SetColumnWidth(col, wx.LIST_AUTOSIZE)
                newsize = self.GetColumnWidth(col)
                if newsize < cursize:
                    self.SetColumnWidth(col, wx.LIST_AUTOSIZE_USEHEADER)
                newsize = self.GetColumnWidth(col)
                minsize = self.get_default_column_width(col)
                if newsize < minsize:
                    self.SetColumnWidth(col, minsize)

                # Ensure maxsize isn't exceeded
                newsize = self.GetColumnWidth(col)
                self.SetColumnWidth(
                    col, min(newsize, dlu(self, conf.MAX_COL_WIDTH))
                )
        self.Thaw()

    def get_default_column_width(self, col):
        """Ensure additionally that the column header text is readable"""
        width = super().get_default_column_width(col)
        data = self.columns[col]
        if width < 0 or data.image is not None:
            return width
        return max(
            width,
            self.GetTextExtent(data.label).width
            + self.FromDIP(imglib.size()).width,
        )

    def hide_clipped_header_text(self, col):
        """
        GTK shows the text before the image. So the image would be invisible if
        the column is too narrow for both.
        """
        text = self.columns[col].label
        space = (
            self.GetTextExtent(text).width + self.FromDIP(imglib.size()).width
        )
        if "gtk3" in wx.PlatformInfo and self.GetColumnWidth(col) < space:
            item = wx.ListItem()
            item.SetText("")
            self.SetColumn(col, item)

    def theme_changed(self):
        """Adapt the images to the current theme"""
        self.SetSmallImages(imglib.bundles())
