# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Builds a specific listctrl for showing student objects."""

import wx

from tmorganizer import imglib
from tmorganizer.ui import baselist

COLUMNS = (
    baselist.Column(
        _("Name"),
        75,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_name_str(),
        sorter=lambda d: d.get_name_str(),
    ),
    baselist.Column(
        _("Abbr. firstname"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.afname,
        sorter=lambda d: d.afname,
    ),
    baselist.Column(
        _("Mode"),
        30,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_mode_str(),
        sorter=lambda d: d.get_mode_str(),
    ),
    baselist.Column(
        _("Group"),
        75,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_groups_str(),
        sorter=lambda d: d.get_groups_str(),
    ),
    baselist.Column(
        _("Congregation"),
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.congregation,
        sorter=lambda d: d.congregation,
    ),
    baselist.Column(
        _("Extern"),
        30,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_extern_str(),
        sorter=lambda d: d.extern,
    ),
    baselist.Column(
        _("Priority"),
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_aprio_str(),
        sorter=lambda d: d.aprio,
    ),
    baselist.Column(
        _("Phone no."),
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.phone_no,
        sorter=lambda d: d.phone_no,
    ),
    baselist.Column(
        _("E-Mail"),
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.mailto,
        sorter=lambda d: d.mailto,
    ),
    baselist.Column(
        _("Gender"),
        40,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_gender_str(),
        sorter=lambda d: d.get_gender_str(),
    ),
    baselist.Column(
        _("Allocation note"),
        75,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.amsg,
        sorter=lambda d: d.amsg,
        image=imglib.pos("alloc-hint"),
    ),
    baselist.Column(
        _("Comment"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.comment,
        sorter=lambda d: d.comment,
        image=imglib.pos("comment"),
    ),
)

# ============================================================================ #


class StudentList(baselist.BaseList):
    def __init__(
        self, parent: wx.SplitterWindow, columns: tuple = COLUMNS
    ) -> None:
        super().__init__(parent, columns)

        self.set_sort_state(0, reverse=False)

    # ========== #

    def OnGetItemImage(self, item: int) -> int:
        """Overwrites original wx-method."""
        data = self.get_data_from_index(item)
        return data.get_gui_img()

    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Overwrites original wx-method."""
        data = self.get_data_from_index(item)
        color = data.get_fgcolor()
        return self.get_item_attr(item, fgcolor=color)
