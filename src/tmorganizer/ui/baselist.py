"""The base listctrl of most listctrls in this package."""

from collections.abc import Container
from typing import override

import wx
from ablib.ui.listctrl import (  # noqa: F401
    EVT_LIST_ITEM_STATE_IMG_CHANGED,
    Column,
    DataAgent,
    Sorter,
    VListCtrl,
)
from ablib.ui.scaling import dlu

from tmorganizer import conf
from tmorganizer.ui import imglib

# ============================================================================ #
# Base list


class BaseList[T](VListCtrl[T]):
    """Virtual list with the project images, styles and column sizing."""

    def __init__(
        self,
        parent: wx.Window,
        columns: tuple[Column[T], ...],
        pos: wx.Point = wx.DefaultPosition,
        size: tuple[int, int] | wx.Size = wx.DefaultSize,
        style: int = 0,
    ) -> None:
        super().__init__(parent, columns, pos=pos, size=size, style=style)

        self.enable_grid_style(conf.opt["view/showGrid"])
        self.enable_zebra_style(conf.opt["view/showZebra"])
        images: list[wx.BitmapBundle | wx.Bitmap | wx.Icon | wx.Image]
        images = [*imglib.bundles()]
        self.SetSmallImages(images)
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

    @override
    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Overwrite the original wx method."""
        color = conf.FG_COLOR_DEFAULT
        return self.get_item_attr(item, fgcolor=color)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Fit the column widths with Ctrl+Q."""
        key = evt.GetKeyCode()
        if evt.ControlDown() and key == ord("Q"):
            self.calc_column_width()
            self.SetFocus()
        evt.Skip()

    # ========== #

    def interrupt_if_new_task(self) -> None:
        """Interrupt a running background task of the list."""
        if self.lrt_scheduler:
            self.lrt_scheduler.interrupt(wx_yield=True)

    def column_sort_wrapper(
        self, dataagent: DataAgent[T], column_sorter: Sorter
    ) -> object:
        """Interrupt a running background task before sorting."""
        self.interrupt_if_new_task()
        return super().column_sort_wrapper(dataagent, column_sorter)

    def calc_column_width(self, cols: Container[int] | None = None) -> None:
        """Fit the widths of ``cols``, or of all columns, to their content."""
        if cols is None:
            cols = []
        self.Freeze()
        for col, _data in enumerate(self.columns):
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

    def get_default_column_width(self, col: int) -> int:
        """Ensure additionally that the column header text is readable."""
        width = super().get_default_column_width(col)
        data = self.columns[col]
        if width < 0 or data.image is not None:
            return width
        return max(
            width,
            self.GetTextExtent(data.label).width
            + self.FromDIP(imglib.size()).width,
        )

    def hide_clipped_header_text(self, col: int) -> None:
        """Hide the header text if the column is too narrow for the image.

        GTK shows the text before the image, which would hide the image.
        """
        text = self.columns[col].label
        space = (
            self.GetTextExtent(text).width + self.FromDIP(imglib.size()).width
        )
        if "gtk3" in wx.PlatformInfo and self.GetColumnWidth(col) < space:
            item = wx.ListItem()
            item.SetText("")
            self.SetColumn(col, item)
