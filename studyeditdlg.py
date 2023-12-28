# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        studyeditdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    16.05.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for finding and selecting assignment studies.

"""

import sys
import wx
from wx.adv import BitmapComboBox, DatePickerCtrl
import datetime

import tmoimg
import tmodata
import tmoglob
import baselist


_columns = (
    # label, width, alignment, getter, sorter
    baselist.Column(_("Study"), -1, 0,
        lambda a:tmoglob.get_study_str(a.study, True),
        lambda a:a.get_sort_key(),
        image=r"study"),
    baselist.Column(_("Counter"), 50, wx.LIST_FORMAT_CENTRE,
        lambda a:str(a.number or ""),
        lambda a:a.number),
    baselist.Column(_("Last date"), 90, wx.LIST_FORMAT_RIGHT,
        lambda a:tmoglob.uts(a.dt, tmoglob.date_form_std),
        lambda a:a.dt or tmoglob.epoche_date),
    )

#=============================================================================#

class StudyData:
    def __init__(self, study, dt, sdone=False, edone=False, islock=False,
         isopen=False, number=0, student=None):
        self.study = study
        self.dt = dt
        self.sdone = sdone
        self.edone = edone
        self.islock = islock
        self.isopen = isopen
        self.number = number
        self.student = student

    def get_dt(self):
        return self.dt

    def get_sort_key(self):
        if self.study == tmoglob.joker:
            return sys.maxsize
        return self.study


class StudyList(baselist.BaseListSorted):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            size=(430, 200), style=wx.LC_REPORT|wx.LC_VIRTUAL|wx.LC_SINGLE_SEL)

        self.setResizeColumn(1)
        self.SetSortState(0, 1)

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        if data.islock:
            return tmoimg.num(r"study-locked")
        elif data.student and data.study == data.student.nstudy:
            return tmoimg.num(r"study-next")
        elif data.number and data.isopen:
            return tmoimg.num(r"study-open")  # used for a REAL OPEN study
        else:
            return tmoimg.num(r"study")

    def OnGetItemAttr(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        if data.dt and data.dt > datetime.datetime.today():
            color = tmoglob.color_future
        elif data.number and not data.sdone:
            color = tmoglob.color_study_undone  # used for a UNDONE study
        else:
            color = tmoglob.color_default
        return self.GetItemAttr(item_id, color)


class StudyEditDialog(wx.Dialog):
    def __init__(self, parent, student, node, studycat, studies=None):
        super().__init__(parent, -1, "", (-1, -1), (450, 400),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # set title
        self.SetTitle(_("Edit study for {name}").format(
            name=student.get_name_str()))

        # set variables
        self.parent = parent
        self.student = student
        self.node = node  # important for auto-finding the next study
        self.studycat = studycat
        self.studies = studies or list(tmoglob.studies.keys())
        self.studycat_change_state = 0

        # create widgets
        stbox1 = wx.StaticBox(self, -1, _("Study category and mode"))
        self.cb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.cb1.Bind(wx.EVT_COMBOBOX, self.OnComboBox1)
        self.FillComboBox1()

        self.cb2 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.cb2.Bind(wx.EVT_COMBOBOX, self.OnComboBox2)
        self.FillComboBox2()

        bmp = tmoimg.bmp(r"study-auto")
        self.but_auto_study = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_auto_study.SetToolTip(_("Find next study automatically.\n"
            "(Open and reserved studies will be considered)"))
        self.but_auto_study.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.AutoSetStudy, self.but_auto_study)

        stbox2 = wx.StaticBox(self, -1, _("Studies"))
        self.studylist = StudyList(self)
        self.studylist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.OnOk)

        self.st1 = wx.StaticText(self, -1,
            _("(You can select a study automatically or manually)"),
            size=(-1, -1), style=wx.ALIGN_LEFT)

        bmp = tmoimg.bmp(r"delete")
        self.butdel1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel1.SetToolTip(_("Remove selection"))
        self.butdel1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.ClearStudy, self.butdel1)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box50 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box50.Add(self.cb1, 1, wx.EXPAND|wx.RIGHT, 2)
        self.Box50.Add(self.cb2, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box50.Add(self.but_auto_study, 0, wx.EXPAND|wx.ALL, 0)

        self.Box60 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box60.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 30)
        self.Box60.Add(self.butdel1, 0, wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)

        self.Box100 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box100.Add(self.studylist, 1, wx.EXPAND|wx.ALL, 0)
        self.Box100.Add(self.Box60, 0, wx.EXPAND|wx.TOP, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 0, wx.EXPAND|wx.LEFT|wx.RIGHT|wx.TOP, 2)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # update list
        self.UpdateList()

    #=========================================================================#

    def OnComboBox1(self, event):
        self.studycat = self.cb1.GetSelection()
        self.UpdateList()
        event.Skip()

    def OnComboBox2(self, event):
        self.studylist.SetFocus()
        event.Skip()

    def FillComboBox1(self):
        bmp = tmoimg.bmp(r"study-category")
        self.cb1.Freeze()
        self.cb1.Append(_("None"), bmp)
        for i, label in sorted(tmoglob.study_categories.items()):
            self.cb1.Append(label, bmp)
        self.cb1.Select(self.studycat)
        self.cb1.Thaw()

    def FillComboBox2(self):
        bmp = tmoimg.bmp(r"study-mode")
        self.cb2.Freeze()
        for i, m in sorted(tmoglob.study_modes.items()):
            self.cb2.Append(m, bmp)
        self.cb2.Select(self.student.smode-1)
        self.cb2.Thaw()

    def ClearStudy(self, event):
        self.studylist.SetSelectAll(False)

    def AutoSetStudy(self, event):
        studycat = self.cb1.GetSelection()
        if not studycat:
            return
        smode = self.cb2.GetSelection()+1

        # detect study from student; exclude current node!
        study = self.student.get_next_study(studycat, tmoglob.p.meetings,
            smode, [self.node])
        self.SelectStudy(study)

    def SelectStudy(self, study):
        studystr = tmoglob.get_study_str(study, True)
        self.studylist.Select2Text(studystr)
        self.studylist.SetFocus()

    def UpdateList(self):
        # collect all dates to studies from this student
        studies = tmoglob.study_ranges.get(self.studycat, set())
        lstudies = self.student.lstudies
        meetings = tmoglob.p.meetings

        # get all dts to studies from student; exclude current node!
        dts2studies = self.student.get_dts2studies(meetings, True, [self.node])
        ostudies = self.student.get_split_studies(dts2studies)[2]

        datalist = [] # a list of instances StudyData
        for study in tmoglob.tol_sorted(self.studies):
            if study != tmoglob.joker and study not in studies:
                # ensure to allow 'joker', but ignore studies outside of the
                # current choosen study category!
                continue

            dts = dts2studies.get(study, [])
            islock, isopen = study in lstudies, study in ostudies
            if dts:
                lastdtdata = max(dts)
                dt, sdone, edone, linked_node = lastdtdata
                data = StudyData(study, dt, sdone, edone, islock, isopen,
                    len(dts), student=self.student)
            else:
                data = StudyData(study, None, False, False, islock, isopen, 0,
                    student=self.student)
            datalist.append(data)

        selnames = self.studylist.GetSelectionsText()
        self.studylist.UpdateList(datalist)
        self.studylist.Select2Text(*selnames)
        self.studylist.SetFocus()

    #=========================================================================#

    def GetSelectedStudy(self):
        data = self.studylist.GetSelectionData()
        return data and data.study or 0

    def GetSelectedStudyCat(self):
        return self.cb1.GetSelection()

    def GetStudyCatChangeState(self):
        return self.studycat_change_state

    def OnOk(self, event):
        atype = self.node.typ
        categories = tmoglob.p.properties["categories"]

        # ask for a study category change
        new_studycat = self.GetSelectedStudyCat()
        old_studycat = categories.studycat_rel.get(atype, 0)
        if atype not in (0, tmoglob.joker) and new_studycat != old_studycat:
            msg = _("Should the choosen study category be set as default for\n"
                "the assignment type '{atype}'?").format(
                atype=tmoglob.alloc_types.get(atype, atype or _("None")))
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
               wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
            if msgdlg.ShowModal() == wx.ID_YES:
                self.studycat_change_state = 1

        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        # save last pos, size
        tmoglob.opt["dimensions"].save_dim(self)

        # close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()


#=============================================================================#

_default_ustudydata = StudyData(0, datetime.datetime.today())  # defaults

class UnlinkedStudyEditDialog(wx.Dialog):
    def __init__(self, parent, studydata=None, title=_("Edit unlinked study")):
        super().__init__(parent, -1, title, (-1, -1), (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        if not studydata: # instance StudyData
            studydata = _default_ustudydata
        self.studydata = studydata

        # create widgets
        stbox1 = wx.StaticBox(self)

        wxdate = tmoglob.conv_pydt2wxdt(studydata.dt)
        self.dpc = DatePickerCtrl(self, -1, style=wx.adv.DP_DROPDOWN)
        self.dpc.SetValue(wxdate)

        self.cb1 = wx.CheckBox(self, -1, _("Study closed"))
        self.cb1.SetValue(self.studydata.sdone)
        self.cb2 = wx.CheckBox(self, -1, _("Exercise done"))
        self.cb2.SetValue(self.studydata.edone)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.buttonOk.SetDefault()

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.dpc, 0, wx.EXPAND|wx.RIGHT, 5)
        self.Box50.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box50.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box100 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box100.Add(self.Box50, 0, wx.EXPAND|wx.ALL, 3)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND|wx.ALL, 3)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND|wx.ALL, 3)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()

    #=========================================================================#

    def GetStudyData(self):
        # save also to default and return it
        dt = tmoglob.conv_wxdt2pydt(self.dpc.GetValue())
        _default_ustudydata.dt = tmoglob.conv_dt(dt)
        _default_ustudydata.study = self.studydata.study
        _default_ustudydata.sdone = self.cb1.GetValue()
        _default_ustudydata.edone = self.cb2.GetValue()
        return _default_ustudydata

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()


if __name__ == "__main__":
    pass


