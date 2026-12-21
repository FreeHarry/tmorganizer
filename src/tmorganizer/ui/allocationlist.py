"""The list of the filtered students in the main view."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import wx

from tmorganizer.core import agents
from tmorganizer.ui import baselist, imglib

if TYPE_CHECKING:
    from tmorganizer.ui.panels.allocationpanel import AllocationPanel

COLUMNS = (
    baselist.Column(
        _("Name"),
        55,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.s.get_name_str(),
        sorter=lambda d: d.s.get_name_str(),
    ),
    baselist.Column(
        _("Next allocation"),
        40,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_dist2next_alloc_str(),
        sorter=lambda d: d.get_estimated_next_alloc(),
    ),
    baselist.Column(
        _("Allocation note"),
        15,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.s.amsg,
        sorter=lambda d: d.s.amsg,
        image=imglib.pos("alloc-hint"),
    ),
    baselist.Column(
        _("Comment"),
        15,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.s.comment,
        sorter=lambda d: d.s.comment,
        image=imglib.pos("comment"),
    ),
)

# ============================================================================ #
# Allocation list


class AllocationList(baselist.BaseList[agents.Allocator]):
    """List of the students that may be allocated to the selection."""

    def __init__(self, parent: AllocationPanel) -> None:
        super().__init__(parent, COLUMNS)

        self.set_auto_resize_columns(0)
        self.set_sort_state(1, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Overwrite the original wx method."""
        data = self.get_data_from_index(item)
        return data.s.get_gui_img()
