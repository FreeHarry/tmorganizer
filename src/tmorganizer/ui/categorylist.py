# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""The list of the categories defined in the project properties."""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx

from tmorganizer import conf, imglib
from tmorganizer.ui import baselist
from tmorganizer.ui.baselist import (
    EVT_LIST_ITEM_STATE_IMG_CHANGED,  # noqa: F401
)
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.dialogs.allocfilterdlg import AllocFilterDialog

COLUMNS = (
    baselist.Column(
        "*",
        -1,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.value_str(),
    ),
)

# ============================================================================ #


class CategoryData:
    def __init__(self, category: int, typ: int, value: int | str) -> None:
        """Holds the data for the category list.

        :param category: the category of the data (0=Student groups,
            1=Assignment types, 2=Assistant types).
        :param typ: the typ of the line (0=Title, 1=Value, 2=Separator).
        :param value: the original value (can be string or int).
        """
        self.category = category
        self.typ = typ
        self.value = value

    def is_std(self) -> bool:
        return isinstance(self.value, int) and self.value > 0

    def value_str(self) -> str:
        if self.typ != 1:
            return str(self.value)
        elif self.value == 0:
            if self.category == 0:
                return _("[Without group]")
            else:
                return _("[Without type]")
        elif self.value == -1:
            if self.category == 0:
                return _("[All groups]")
            else:
                return _("[All types]")
        elif self.category == 0:
            return str(conf.STUDENT_GROUPS.get(self.value, self.value))
        elif self.category == 1:
            return str(conf.ASSIGNMENT_TYPES.get(self.value, self.value))
        else:
            return str(conf.ASSISTANT_TYPES.get(self.value, self.value))


class CategoryList(baselist.BaseList):
    def __init__(
        self,
        parent: AllocFilterDialog | wx.StaticBox,
        size: tuple[int, int] | wx.Size = wx.DefaultSize,
    ) -> None:
        super().__init__(parent, COLUMNS, size=size, style=wx.LC_NO_HEADER)

        self.set_auto_resize_columns(0)
        self.font_bold = ubase.get_font().Bold()

    # ========== #

    def OnGetItemImage(self, item: int) -> int:
        """Overwrites original wx-method."""
        data = self.get_data_from_index(item)
        if data.typ == 0:
            if data.category == 0:
                return imglib.pos("group")
            elif data.category == 1:
                return imglib.pos("atype")
            else:
                return imglib.pos("asstype")
        elif data.typ == 2:
            return imglib.pos("separator")
        else:
            return super().OnGetItemImage(item)

    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Overwrites original wx-method."""
        data = self.get_data_from_index(item)
        if data.typ == 0:
            fgcolor = None
            font = self.font_bold
        elif data.is_std():
            fgcolor = conf.FG_COLOR_STD
            font = None
        elif data.value in (-1, 0):
            fgcolor = conf.FG_COLOR_SPEC_VAL
            font = None
        else:
            fgcolor = None
            font = None
        return self.get_item_attr(item, fgcolor=fgcolor, font=font)
