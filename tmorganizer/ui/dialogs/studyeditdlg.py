#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for finding and selecting assignment studies.
"""

import datetime

import wx
from wx.adv import BitmapComboBox

from tmorganizer import conf, imglib
from tmorganizer.core import units
from tmorganizer.utils import basic
from tmorganizer.ui import baselist

COLUMNS = (
    baselist.Column(_("Study"), -1, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.node.get_study_str(mode=2),
                    sorter=lambda d: d.get_sort_key(),
                    image=imglib.pos(r"study"),
                    ),
    baselist.Column(_("Counter"), 50, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: str(d.number or ""),
                    sorter=lambda d: d.number,
                    ),
    baselist.Column(_("Last date"), 90, wx.LIST_FORMAT_RIGHT,
                    getter=lambda d: basic.uts(d.dt, conf.DATE_FORM_STD),
                    sorter=lambda d: d.dt or conf.EPOCHE_DATE,
                    ),
)

#=============================================================================#


class StudyData:
    def __init__(self, node, number=0, student=None):
        self.node = node
        self.number = number
        self.student = student

        self.dt = self.node.get_dt(default=None)

    def get_sort_key(self):
        if self.node.study == conf.JOKER:
            return float("inf")
        return self.node.study


class StudyList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS,
                         size=(430, 200), style=wx.LC_SINGLE_SEL)

        self.SetAutoResizeColumns(0)
        self.SetSortState(0, reverse=False)

    #==========#

    def OnGetItemImage(self, item_id):
        data = self.GetDataFromIndex(item_id)
        return imglib.pos(r"study")

    def OnGetItemAttr(self, item_id):
        data = self.GetDataFromIndex(item_id)
        if data.dt and data.dt > datetime.datetime.today():
            color = conf.FG_COLOR_FUTURE
        else:
            color = conf.FG_COLOR_DEFAULT
        return self.GetItemAttr(item_id, fgcolor=color)


class StudyEditDialog(wx.Dialog):
    def __init__(self, parent, student, node):
        super().__init__(parent, -1, "", (-1, -1), (450, 400),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Set title
        self.SetTitle(_("Edit study for {name}").format(
            name=student.get_name_str()))

        # Set variables
        self.parent = parent
        self.student = student
        self.node = node
        self.study_sources = {}

        # Create widgets
        stbox1 = wx.StaticBox(self, -1, _("Study source"))
        self.cb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.cb1.Bind(wx.EVT_COMBOBOX, self.OnComboBox1)
        self.FillComboBox1()

        stbox2 = wx.StaticBox(self, -1, _("Studies"))
        self.studylist = StudyList(self)
        self.studylist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.OnOk)

        bmp = imglib.bmp(r"delete")
        self.butdel1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel1.SetToolTip(_("Remove selection"))
        self.butdel1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.ClearStudy, self.butdel1)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box50 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box50.Add(self.cb1, 1, wx.EXPAND | wx.RIGHT, 2)

        self.Box60 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box60.Add(self.butdel1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        self.Box100 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box100.Add(self.studylist, 1, wx.EXPAND | wx.ALL, 0)
        self.Box100.Add(self.Box60, 0, wx.ALIGN_RIGHT | wx.TOP, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND | wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 0, wx.EXPAND |
                        wx.LEFT | wx.RIGHT | wx.TOP, 2)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Update list
        self.UpdateList([self.node.get_study_str(mode=2)])

    #==========#

    def OnComboBox1(self, event):
        self.UpdateList()
        event.Skip()

    def FillComboBox1(self):
        bmp = imglib.bmp(r"study-src")
        self.cb1.Freeze()
        self.cb1.Clear()

        study_sources = conf.STUDY_SOURCES_LIST
        for study_src in study_sources:
            self.cb1.Append(conf.STUDY_SOURCES[study_src][1], bmp)
        if self.node.study_src == conf.JOKER:
            study_sources = study_sources + [conf.JOKER]
            self.cb1.Append(conf.JOKER, bmp)

        if self.node.study_src in study_sources:
            selindex = study_sources.index(self.node.study_src)
        else:
            try:
                selindex = study_sources.index(conf.opt["props/activeStudySrc"])
            except ValueError:
                selindex = 0

        self.cb1.SetSelection(selindex)
        self.cb1.Thaw()

    def ClearStudy(self, event):
        self.studylist.SelectAll(False)

    def UpdateList(self, selnames=[]):
        study_src = self.GetSelectedStudySource()
        studies = []
        if study_src in conf.STUDY_SOURCES:
            studies = conf.STUDY_SOURCES[study_src][0]
        if self.node.study == conf.JOKER:
            studies = studies + [conf.JOKER]

        # Get all dts to studies from student; exclude current node!
        meetings = conf.p.meetings
        nodes2studies = meetings.get_nodes2studies(
            self.student.name, True, [self.node])

        datalist = []  # a list of instances StudyData
        for study in studies:
            study_id = (study_src, study)
            nodes = nodes2studies.get(study_id, [])
            if nodes:
                lastnode = max(nodes)
                data = StudyData(lastnode, len(nodes), self.student)
            else:
                temp_node = units.JNode()
                temp_node.set_study_id(study_id)
                data = StudyData(temp_node, 0, self.student)
            datalist.append(data)

        selnames = selnames or self.studylist.GetSelectionsNames()
        self.studylist.UpdateList(datalist)
        self.studylist.SelectNames(*selnames)
        self.studylist.EnsureSelectionVisible()
        self.studylist.SetFocus()

    #==========#

    def GetSelectedStudyId(self):
        study = self.GetSelectedStudy()
        study_src = self.GetSelectedStudySource()
        if not study or not study_src:
            study_src, study = "", 0
        return (study_src, study)

    def GetSelectedStudy(self):
        data = self.studylist.GetSelectionData()
        return data and data.node.study or 0

    def GetSelectedStudySource(self):
        study_sources = conf.STUDY_SOURCES_LIST
        try:
            study_src = study_sources[self.cb1.GetSelection()]
        except IndexError:
            study_src = conf.JOKER
        return study_src

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        # Save last pos, size
        conf.opt["dimensions"].save_dim(self)

        # Close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()
