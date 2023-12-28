# ============================================================================ #
# Author and Copyright © 2016-2023 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Builds the category list that shows the categories definied in project
properties.
"""

import wx

from tmorganizer import conf, imglib
from tmorganizer.ui import baselist
from tmorganizer.ui.baselist import (  # We also import this for implicit use.
    EVT_LIST_ITEM_STATE_IMG_CHANGED,
)
from tmorganizer.utils import ubase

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
    def __init__(self, category, typ, value):
        """
        Holds the data for the category list.
        category = the category of the data
                   (0=Student groups, 1=Assignment types, 2=Assistant types)
        typ = the typ of the line
              (0=Title, 1=Value, 2=Separator)
        value = the original value (can be string or int)
        """
        self.category = category
        self.typ = typ
        self.value = value

    def is_std(self):
        return isinstance(self.value, int) and self.value > 0

    def value_str(self):
        if self.typ != 1:
            return self.value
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
            return conf.STUDENT_GROUPS.get(self.value, self.value)
        elif self.category == 1:
            return conf.ASSIGNMENT_TYPES.get(self.value, self.value)
        else:
            return conf.ASSISTANT_TYPES.get(self.value, self.value)


class CategoryList(baselist.BaseList):
    def __init__(self, parent, size=wx.DefaultSize):
        super().__init__(parent, COLUMNS, size=size, style=wx.LC_NO_HEADER)

        self.set_auto_resize_columns(0)
        self.font_bold = ubase.get_font().Bold()

    # ========== #

    def OnGetItemImage(self, item_id):
        """Overwrites original wx-method"""
        data = self.get_data_from_index(item_id)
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
            return super().OnGetItemImage(item_id)

    def OnGetItemAttr(self, item_id):
        """Overwrites original wx-method"""
        data = self.get_data_from_index(item_id)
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
        return self.get_item_attr(item_id, fgcolor=fgcolor, font=font)
