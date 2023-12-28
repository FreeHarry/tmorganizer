# ============================================================================ #
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Builds the allocation list that shows and filter the current students in the
main view.
"""

import wx

from tmorganizer import imglib
from tmorganizer.ui import baselist

COLUMNS = (
    baselist.Column(
        _("Name"),
        110,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.s.get_name_str(),
        sorter=lambda d: d.s.get_name_str(),
    ),
    baselist.Column(
        _("Next allocation"),
        80,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_dist2next_alloc_str(),
        sorter=lambda d: d.get_estimated_next_alloc(),
    ),
    baselist.Column(
        _("Allocation note"),
        30,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.s.amsg,
        sorter=lambda d: d.s.amsg,
        image=imglib.pos("alloc-hint"),
    ),
    baselist.Column(
        _("Comment"),
        30,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.s.comment,
        sorter=lambda d: d.s.comment,
        image=imglib.pos("comment"),
    ),
)

# ============================================================================ #


class AllocationList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS)

        self.set_auto_resize_columns(0)
        self.set_sort_state(1, reverse=False)

    # ========== #

    def OnGetItemImage(self, item_id):
        """Overwrites original wx-method"""
        data = self.get_data_from_index(item_id)
        return data.s.get_gui_img()
