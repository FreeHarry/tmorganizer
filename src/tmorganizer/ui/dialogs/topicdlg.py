# ============================================================================ #
# Author and Copyright © 2024-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Shows a dialog for choosing a topic from the topic library.
"""

import wx
from wx.adv import BitmapComboBox

from tmorganizer import conf, imglib
from tmorganizer.ui import baselist
from tmorganizer.utils import ubase

COLUMNS = (
    baselist.Column(
        _("Id"),
        50,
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
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(d.number or ""),
        sorter=lambda d: d.number,
    ),
    baselist.Column(
        _("Date"),
        90,
        wx.LIST_FORMAT_RIGHT,
        getter=lambda d: d.get_dates_str(),
        sorter=lambda d: d.get_max_date(),
    ),
)

# ============================================================================ #


class TopicData:
    def __init__(self, idn, topic, number=0, dates=[]):
        self.idn = idn
        self.topic = topic
        self.number = number
        self.dates = dates

    def get_sort_key(self):
        if self.idn == conf.JOKER:
            return float("inf")
        return self.idn

    def get_dates_str(self):
        return ", ".join(ubase.uts(d, conf.DATE_FORM_STD) for d in self.dates)

    def get_max_date(self):
        if self.dates:
            return max(self.dates)
        return conf.EPOCHE_DATE


class TopicList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(
            parent, COLUMNS, size=(430, 200), style=wx.LC_SINGLE_SEL
        )

        self.set_auto_resize_columns(1)
        self.set_sort_state(0, reverse=False)

    # ========== #

    def OnGetItemImage(self, item_id):
        """Overwrites original wx-method"""
        return imglib.pos(r"topic")


class TopicChoiceDialog(wx.Dialog):
    def __init__(self, parent, node):
        super().__init__(
            parent,
            -1,
            "",
            (-1, -1),
            (450, 400),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Set title
        self.SetTitle(_("Choose a topic"))

        # Set variables
        self.parent = parent
        self.node = node

        # Create widgets
        stbox1 = wx.StaticBox(self, -1, _("Topic category"))
        self.cmb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.combo_box1)
        self.fill_combo_box1(conf.opt["tdlg/categorySel"])

        stbox2 = wx.StaticBox(self, -1, _("Topics"))
        self.topiclist = TopicList(self)
        self.topiclist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.commit)

        self.st1 = wx.StaticText(
            self,
            -1,
            _("Number and date are based on the selected meeting context."),
        )

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 2)

        sizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer2.Add(self.topiclist, 1, wx.EXPAND | wx.ALL, 0)
        sizer2.Add(self.st1, 0, wx.EXPAND | wx.TOP, 5)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.btn_ok, 1, wx.EXPAND | wx.ALL, 5)
        sizer3.Add(self.btn_close, 1, wx.EXPAND | wx.ALL, 5)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 2)
        sizer4.Add(sizer2, 1, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer3, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer4)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Update list
        self.build_title_map()
        self.update_list([self.node.title])

    # ========== #

    def combo_box1(self, evt):
        self.update_list()
        evt.Skip()

    def fill_combo_box1(self, category):
        bmp = imglib.bmp("topic-catalog")
        self.cmb1.Freeze()
        self.cmb1.Clear()
        categories = sorted(conf.p.properties["topics"].keys())
        for item in categories:
            self.cmb1.Append(item, bmp)
        if categories:
            sel = category if category in categories else categories[0]
        else:
            sel = ""
            self.cmb1.Append(sel, bmp)
        self.cmb1.SetStringSelection(sel)
        self.cmb1.Thaw()

    def build_title_map(self):
        # A dictionary like {mtyp: {title: [node, ..]}}
        self.title_map = {}
        for node in conf.p.meetings.sorted(True, reverse=True):
            title = node.title
            if not title:
                continue
            meetings = self.title_map.setdefault(node.get_mtyp(), {})
            nodes = meetings.setdefault(title, [])
            nodes.append(node)

    def update_list(self, selnames=[]):
        category = self.cmb1.GetStringSelection()
        topics = conf.p.properties["topics"].get(category, [])
        nodes_by_title = self.title_map.get(self.node.get_mtyp(), {})
        is_joker = self.node.title == conf.JOKER
        if is_joker:
            topics = topics + [conf.JOKER]

        datalist = []  # a list of instances TopicData
        for idn, topic in enumerate(topics):
            nodes = nodes_by_title.get(topic, [])
            number = len(nodes)
            dates = [n.get_dt() for n in nodes]
            data = TopicData(idn + 1, topic, number=number, dates=dates)
            datalist.append(data)
        if is_joker:
            # Set idn as joker, too.
            datalist[-1].idn = conf.JOKER

        self.topiclist.update_list(datalist)
        self.topiclist.select_names(*selnames, col=1)
        self.topiclist.ensure_selection_visible()
        self.topiclist.SetFocus()

    # ========== #

    def get_selected_topic(self):
        if not self.topiclist.GetItemCount():
            return self.node.title
        data = self.topiclist.get_selection_data()
        return data and data.topic or self.node.title

    def get_selected_topic_id(self):
        if not self.topiclist.GetItemCount():
            return None
        data = self.topiclist.get_selection_data()
        return data and data.idn or None

    def commit(self, evt):
        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt, returnid=None):
        # Save last pos, size and topic selection.
        conf.opt["dimensions"].save_dim(self)
        conf.opt["tdlg/categorySel"] = self.cmb1.GetStringSelection()

        # Close
        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()
