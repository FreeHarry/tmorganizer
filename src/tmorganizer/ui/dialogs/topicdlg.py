"""Dialogs to choose a topic from the topic catalogue."""

from __future__ import annotations

import datetime
import fnmatch
from typing import TYPE_CHECKING, override

import ablib.lrtscheduler
import wx
from ablib.ui.scaling import dlu
from wx.adv import BitmapComboBox

from tmorganizer import conf, ui
from tmorganizer.ui import baselist, imglib, nodelist, searchctrl
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.core.units import Node
    from tmorganizer.ui.dialogs.allocdlg import AllocDialog
    from tmorganizer.ui.dialogs.nodeeditdlg import Description
    from tmorganizer.ui.mainwin import BaseFrame

COLUMNS = (
    baselist.Column(
        _("Id"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(d.idn),
        sorter=lambda d: d.get_sort_key(),
    ),
    baselist.Column(
        _("Topic"),
        -1,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.topic,
        sorter=lambda d: d.get_sort_key(),
    ),
    baselist.Column(
        _("Counter"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(d.number or ""),
        sorter=lambda d: d.number,
    ),
    baselist.Column(
        _("Last date"),
        45,
        wx.LIST_FORMAT_RIGHT,
        getter=lambda d: d.get_max_date_str(),
        sorter=lambda d: d.get_max_date(),
    ),
)

# ============================================================================ #
# Topic list and dialog


class TopicData:
    """One topic of the catalogue with the nodes it is allocated to."""

    def __init__(
        self,
        idn: int | str,
        topic: str,
        number: int = 0,
        nodes: set[Node] | None = None,
    ) -> None:
        if nodes is None:
            nodes = set()
        self.idn = idn
        self.topic = topic
        self.number = number
        self.nodes = nodes
        #
        self.dates = sorted((n.get_dt() for n in nodes), reverse=True)

    # ========== #

    def get_sort_key(self) -> float:
        """Return the topic id; others sort last."""
        return self.idn if isinstance(self.idn, int) else float("inf")

    def get_dates_str(self) -> str:
        """Return the allocation dates, newest first."""
        return ", ".join(ubase.uts(d, conf.DATE_FORM_STD) for d in self.dates)

    def get_max_date(self) -> datetime.datetime:
        """Return the last allocation date, or the epoch."""
        if self.dates:
            return max(self.dates)
        return conf.EPOCHE_DATE

    def get_max_date_str(self) -> str:
        """Return the last allocation date, or an empty string."""
        if self.dates:
            return ubase.uts(max(self.dates), conf.DATE_FORM_STD)
        return ""


class TopicList(baselist.BaseList[TopicData]):
    """List of the topics of a category."""

    def __init__(self, parent: wx.StaticBox) -> None:
        super().__init__(
            parent, COLUMNS, size=dlu(parent, (215, 85)), style=wx.LC_SINGLE_SEL
        )

        self.set_auto_resize_columns(1)
        self.set_sort_state(0, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        return imglib.pos(r"topic")


class TopicChoiceDialog(wx.Dialog):
    """Dialog to choose a topic from the catalogue for ``node``.

    Counter and last date show its allocations in the meeting context.
    """

    def __init__(
        self,
        parent: AllocDialog | Description | BaseFrame | wx.Frame,
        node: Node,
    ) -> None:
        super().__init__(
            parent,
            -1,
            "",
            (-1, -1),
            (450, 400),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.SetTitle(_("Topic catalogue - Choose a default topic"))

        self.parent = parent
        self.node = node
        self.mtypes: list[int | str] = []

        self.lrt_scheduler = ablib.lrtscheduler.LrtScheduler()

        stbox1 = wx.StaticBox(self, -1, _("Meeting context and Topic category"))

        # Meeting context selection
        self.cmb1 = wx.ComboBox(stbox1, -1, "", style=wx.CB_READONLY)
        self.cmb1.SetToolTip(_("Meeting context"))
        self.cmb1.SetValue("")
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.meeting_context_sel_changed)
        self.cmb1.SetMinSize((self.cmb1.GetTextExtent("0" * 40).x, -1))
        self.update_meeting_context(self.node.get_mtyp_str())

        # Category selection
        self.cmb2 = BitmapComboBox(stbox1, -1, "", style=wx.CB_READONLY)
        self.cmb2.Bind(wx.EVT_COMBOBOX, self.topic_category_sel_changed)
        self.cmb2.SetMinSize((self.cmb2.GetTextExtent("0" * 40).x, -1))
        self.update_topic_category_list(conf.opt["tdlg/categorySel"])

        # Topic search
        stbox2 = wx.StaticBox(self, -1, _("Topics"))
        self.searchc1 = searchctrl.SearchCtrl(stbox2)
        self.searchc1.Bind(wx.EVT_TEXT, self.search)

        # Lists
        self.topiclist = TopicList(stbox2)
        self.topiclist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.commit)
        self.topiclist.Bind(wx.EVT_LIST_ITEM_SELECTED, self.topic_sel_changed)

        # Bind LRT-Scheduler (see baselist.BaseList for details)
        self.topiclist.lrt_scheduler = self.lrt_scheduler

        self.nodelist = nodelist.NodeList(
            stbox2, columns=nodelist.REDUCED_COLUMNS, size=dlu(self, (25, -1))
        )

        self.st1 = wx.StaticText(
            stbox2,
            -1,
            _("Number and date are based on the selected meeting context."),
        )

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.cmb1, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer.Add(self.cmb2, 1, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer2.Add(self.searchc1, 0, wx.EXPAND | wx.BOTTOM, 2)
        sizer2.Add(self.topiclist, 1, wx.EXPAND | wx.ALL, 0)
        sizer2.Add(self.nodelist, 0, wx.EXPAND | wx.TOP, 2)
        sizer2.Add(self.st1, 0, wx.EXPAND | wx.TOP, 5)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.btn_ok, 1, wx.EXPAND | wx.ALL, 5)
        sizer3.Add(self.btn_close, 1, wx.EXPAND | wx.ALL, 5)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer2, 1, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer3, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer4)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        self.build_mtyp_title_map()
        self.update_topic_list([self.node.title])
        self.topiclist.SetFocus()

    # ========== #

    def meeting_context_sel_changed(self, evt: wx.CommandEvent) -> None:
        """Recount the topics for the chosen meeting context."""
        self.update_topic_list()
        self.topiclist.SetFocus()
        evt.Skip()

    def topic_category_sel_changed(self, evt: wx.CommandEvent) -> None:
        """Show the topics of the chosen category."""
        self.update_topic_list()
        self.topiclist.SetFocus()
        evt.Skip()

    def topic_sel_changed(self, evt: wx.ListEvent) -> None:
        """Show the nodes of the selected topic."""
        self.update_node_list()
        evt.Skip()

    def search(self, evt: wx.CommandEvent) -> None:
        """Filter the topics in the background."""
        self.lrt_scheduler.add_wx(self.update_topic_list)
        evt.Skip()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close with OK, unless the dialog only lists."""
        if self.btn_ok.IsShown():
            self.close_window(evt, wx.ID_OK)

    def close_window(self, evt: wx.Event, returnid: int | None = None) -> None:
        """Remember size, context and category, then close."""
        # Save last pos, size and topic selection.
        conf.opt["dimensions"].save_dim(self)
        conf.opt["tdlg/meetingContext"] = self.cmb1.GetStringSelection()
        conf.opt["tdlg/categorySel"] = self.cmb2.GetStringSelection()

        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def build_mtyp_title_map(self) -> None:
        """Map {mtyp: {title or title_id: [node, ..]}} of titled nodes."""
        self.mtyp_title_map = {}
        for node in conf.get_active_project().meetings.sorted(
            True, reverse=True
        ):
            if not node.title:
                continue
            meetings = self.mtyp_title_map.setdefault(node.get_mtyp(), {})
            nodes = meetings.setdefault(node.title, [])
            nodes.append(node)
            if node.title_id:
                nodes = meetings.setdefault(node.title_id, [])
                nodes.append(node)

    def get_nodes_by_title(self) -> dict[int | str, list[Node]]:
        """Return the title map of the context; all contexts merged for 0."""
        try:
            mtyp = self.mtypes[self.cmb1.GetSelection()]
        except IndexError:
            mtyp = 0
        if mtyp:
            nodes_by_title = self.mtyp_title_map.get(mtyp, {})
        else:
            nodes_by_title = {}
            for title_map in self.mtyp_title_map.values():
                for title in title_map:
                    nodes = nodes_by_title.setdefault(title, [])
                    nodes.extend(title_map[title])
        return nodes_by_title

    def update_meeting_context(self, sel: str | None = None) -> None:
        """Fill the meeting context box with the meeting types and models."""
        defaults = conf.MEETING_TYPES
        self.mtypes = [0, *sorted(defaults)]
        self.mtypes.extend(sorted(conf.get_active_project().mmodels.models))

        items = [str(defaults.get(t, t) or _("All")) for t in self.mtypes]

        # Ensure correct selection
        sel = conf.opt["tdlg/meetingContext"] if sel is None else sel
        if sel not in items:
            sel = _("All")
        conf.opt["tdlg/meetingContext"] = sel

        bmp = imglib.bundle(r"mnode")
        ubase.set_combo_box_items(self.cmb1, items, sel, bmp=bmp)

    def update_topic_category_list(self, category: str) -> None:
        """Fill the category box and select ``category`` or the first one."""
        bmp = imglib.bundle("topic-catalog")
        self.cmb2.Freeze()
        self.cmb2.Clear()
        categories = sorted(
            conf.get_active_project().properties["topics"].keys()
        )
        for item in categories:
            self.cmb2.Append(item, bmp)
        if categories:
            sel = category if category in categories else categories[0]
        else:
            sel = ""
            self.cmb2.Append(sel, bmp)
        self.cmb2.SetStringSelection(sel)
        self.cmb2.Thaw()

    def update_topic_list(self, selnames: list[str] | None = None) -> None:
        """Fill the list with the filtered topics; select ``selnames``."""
        if selnames is None:
            selnames = []
        category = self.cmb2.GetStringSelection()
        topics = (
            conf.get_active_project().properties["topics"].get(category, [])
        )
        nodes_by_title = self.get_nodes_by_title()
        is_joker = self.node.title == conf.JOKER
        if is_joker:
            topics = [*topics, conf.JOKER]

        filterstr = self.searchc1.GetValue().lower()
        if filterstr:
            filterstr = ubase.get_tolerant_findstr(filterstr)
        datalist = []  # a list of instances TopicData
        for idn, topic in enumerate(topics):
            if filterstr and not fnmatch.fnmatch(topic.lower(), filterstr):
                continue
            # We collect assigned nodes by 'title' or 'title_id'.
            nodes = set(nodes_by_title.get(topic, []))
            nodes.update(nodes_by_title.get(idn + 1, []))
            # Create topic data.
            data = TopicData(idn + 1, topic, number=len(nodes), nodes=nodes)
            datalist.append(data)
        if is_joker and datalist and datalist[-1].topic == conf.JOKER:
            # The search may have dropped the joker entry
            datalist[-1].idn = conf.JOKER

        self.topiclist.update_list(datalist)
        self.topiclist.select_names(*selnames, col=1)
        self.topiclist.ensure_selection_visible()
        self.update_node_list()

    def update_node_list(self) -> None:
        """Show the nodes of the selected topic."""
        data = self.topiclist.get_selection_data()
        nodes = [] if data is None else data.nodes
        self.nodelist.update_list(nodes)

    # ========== #

    def get_selected_topic(self) -> str:
        """Return the selected topic, or the node's title."""
        if not self.topiclist.GetItemCount():
            return self.node.title
        data = self.topiclist.get_selection_data()
        return (data.topic if data else "") or self.node.title

    def get_selected_topic_id(self) -> int | str:
        """Return the selected topic id, or the node's one."""
        if not self.topiclist.GetItemCount():
            return self.node.title_id
        data = self.topiclist.get_selection_data()
        return (data.idn if data else 0) or self.node.title_id


class TopicListDialog(TopicChoiceDialog):
    """Topic catalogue that only lists the allocated topics."""

    def __init__(self, parent: BaseFrame | wx.Frame, node: Node) -> None:
        super().__init__(parent, node)
        self.SetTitle(_("Topic catalogue - Allocated default topics"))
        self.btn_ok.Hide()
        self.btn_close.SetLabelText(_("Close"))
