"""The list of nodes."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import wx

from tmorganizer import conf
from tmorganizer.core import units
from tmorganizer.ui import baselist, imglib

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame
    from tmorganizer.ui.manager.nodemanager import NodeManager

COLUMNS = (
    baselist.Column(
        _("Date"),
        75,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_exact_dt_str(conf.DT_FORM_NODE),
        sorter=[lambda d: d.get_exact_dt(), lambda d: d.get_index()],
    ),
    baselist.Column(
        _("Meeting"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_mtyp_str(),
        sorter=lambda d: d.get_mtyp_str(),
    ),
    baselist.Column(
        _("Room"),
        12,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(d.get_room()),
        sorter=lambda d: d.get_room(),
        image=imglib.pos("door"),
    ),
    baselist.Column(
        _("Title"),
        150,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_trimmed_title(),
        sorter=lambda d: d.title,
    ),
    baselist.Column(
        _("Scheme"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.scheme,
        sorter=lambda d: d.scheme,
    ),
    baselist.Column(
        _("Length"),
        40,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_minutes_str(),
        sorter=lambda d: (d.length[0], d.gap),
    ),
    baselist.Column(
        _("Type"),
        40,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_type_str(),
        sorter=lambda d: d.get_type_str(),
    ),
    baselist.Column(
        _("Student"),
        60,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_name_str(),
        sorter=lambda d: d.get_name_str(),
    ),
    baselist.Column(
        _("Assistants"),
        60,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_assistants_str_full(),
        sorter=lambda d: d.get_assistants_str_full(),
    ),
    baselist.Column(
        _("Study no."),
        40,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: (
            (isinstance(d, units.JNode) and d.get_study_str(mode=1)) or ""
        ),
        image=imglib.pos("study"),
    ),
    baselist.Column(
        _("Notified at"),
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.is_notified_str(),
        sorter=lambda d: d.is_notified(),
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

# NOTE: The minimal column definitions are depending on the number and order of
# COLUMNS definition. Be aware of this if you change it.
REDUCED_COLUMNS = (
    COLUMNS[0],
    COLUMNS[7],
    COLUMNS[1],
    COLUMNS[3],
    COLUMNS[4],
    COLUMNS[6],
    COLUMNS[11],
)

# ============================================================================ #
# Node list


class NodeList(baselist.BaseList[units.Node]):
    """List of nodes with date, title, names and state."""

    def __init__(
        self,
        parent: BaseFrame | NodeManager | wx.StaticBox,
        columns: tuple[baselist.Column[units.Node], ...] = COLUMNS,
        size: wx.Size = wx.DefaultSize,
    ) -> None:
        super().__init__(parent, columns, size=size)

        self.set_auto_resize_columns(-1)
        self.set_sort_state(0, reverse=True)
        self.set_assistant_checker()

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Overwrite the original wx method."""
        data = self.get_data_from_index(item)
        return data.get_gui_img(is_assistant=self.is_assistant(data))

    @override
    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Overwrite the original wx method."""
        data = self.get_data_from_index(item)
        color = data.get_fgcolor()
        return self.get_item_attr(item, fgcolor=color)

    # ========== #

    def set_assistant_checker(self, name: units.Name | None = None) -> None:
        """Mark the nodes where ``name`` is an assistant, not the student."""
        if name is None:
            self.assistant_checker = None
        else:
            self.assistant_checker = name

    def is_assistant(self, data: units.Node) -> bool | None:
        """Return `True` if the checked name is an assistant of ``data``."""
        if (
            self.assistant_checker
            and self.assistant_checker in data.assistants
            and self.assistant_checker != data.name
        ):
            return True
