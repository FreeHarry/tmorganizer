# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        nodeeditdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    22.07.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog that allows editing of as many as you like tmodata node objects.

"""

import wx
from wx.adv import BitmapComboBox, DatePickerCtrl
import wx.lib.masked as masked
import datetime

import tmoimg
import tmoglob
import tmodata
import nameeditdlg
import studyeditdlg
import conflictdlg

ID_CANCEL = 0
ID_UPDATE = 1
ID_UNCHANGED = 2

#=============================================================================#

class NodeEditDialog(wx.Dialog):
    def __init__(self, parent, nodes):
        super().__init__(parent, -1, "",
            (-1, -1), (-1, -1), style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # build the node type checker
        self.is_mnode = all(isinstance(n, tmodata.MNode) for n in nodes)
        self.is_fnode = all(isinstance(n, tmodata.FNode) for n in nodes)
        self.is_jnode = all(isinstance(n, tmodata.JNode) for n in nodes)

        # set title
        dt = nodes[0].get_exact_dt_str(tmoglob.dt_form_meeting)
        if self.is_mnode:
            self.SetTitle(ngettext(
                "Edit meeting from {dt}", "Edit {num} meetings",
                len(nodes)).format(num=len(nodes), dt=dt))
        elif self.is_fnode:
            self.SetTitle(ngettext(
                "Edit folder from {dt}", "Edit {num} folder",
                len(nodes)).format(num=len(nodes), dt=dt))
        elif self.is_jnode:
            self.SetTitle(ngettext(
                "Edit assignment from {dt}", "Edit {num} assignments",
                len(nodes)).format(num=len(nodes), dt=dt))
        else:
            self.SetTitle(_("Edit {num} nodes").format(
                num=len(nodes)))

        # variables
        self.parent = parent
        self.nodes = nodes

        # build a combined node; it is a deep copy of first node and reset with
        # defaults if necessary
        self.orgnode = nodes[0].get_deepcopy()
        for attr, default in (
             ("dt", tmoglob.max_out_date),
             ("mtyp", tmoglob.joker),
             ("title", tmoglob.joker),
             ("typ", tmoglob.joker),
             ("name", (tmoglob.joker, "")),
             ("assistants", set([(tmoglob.joker, "")])),
             ("scheme", tmoglob.joker),
             ("study", tmoglob.joker),
             ("sdone", wx.CHK_UNDETERMINED),
             ("edone", wx.CHK_UNDETERMINED),
             ("comment", tmoglob.joker),
             ("length", (0, tmoglob.joker)),
             ("gap", -1),
             ):
            if hasattr(self.nodes[0], attr):
                cur_value = getattr(self.nodes[0], attr)
                setattr(self.orgnode, attr, cur_value)
                for orgnode in self.nodes[1:]:
                    if hasattr(orgnode, attr):
                        value = getattr(orgnode, attr)
                        if value != cur_value:
                            setattr(self.orgnode, attr, default)
                            break

        # build the modification node (a deep copy from orgnode)
        self.node = self.orgnode.get_deepcopy()

        # detect common time for [multiple] nodes
        self.time = datetime.time(0, 0)
        if self.is_mnode:
            times = sorted(n.get_dt().time() for n in self.nodes)
            if times[0] == times[-1]:
                self.time = times[0]

        # they are filled later
        self.mtypes = []
        self.atypes = []
        self.studies = []

        #
        stbox1 = wx.StaticBox(self)
        self.st1 = wx.StaticText(self, -1, "")
        self.st1.SetMinSize((max(self.st1.GetTextExtent(d)[0]
            for d in tmoglob.dayabbr), -1))
        self.st1.Show(len(self.nodes) == 1)
        self.dpc1 = DatePickerCtrl(self, -1, self.node.get_wx_dt(),
            style=wx.adv.DP_DROPDOWN)
        self.dpc1.Show(len(self.nodes) == 1)
        self.dpc1.SetToolTip(_("Meeting date"))
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.OnDateChanged)

        self.tc1 = wx.TextCtrl(self, -1, tmoglob.joker,
            style=wx.TE_RICH2|wx.TE_READONLY)
        self.tc1.SetToolTip(_("Meeting date"))
        self.tc1.Show(len(self.nodes) > 1)
        if len(self.nodes) > 1:
            self.tc1.SetBackgroundColour(tmoglob.color_multi_values)

        self.spinb1 = wx.SpinButton( self, -1,
            size=(-1, self.dpc1.GetSize().height), style=wx.SP_VERTICAL)

        self.timectrl = masked.TimeCtrl(self, -1, fmt24hr=True,
            spinButton=self.spinb1, displaySeconds=False)
        self.timectrl.SetValue(tmoglob.uts(self.time, tmoglob.time_form_hm))
        self.timectrl.SetFont(wx.NORMAL_FONT)
        self.timectrl.SetToolTip(_("Meeting time"))
        self.OnDateChanged(None)

        self.cb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.BuildMTypeList()
        self.cb1.SetToolTip(_("Meeting type"))

        stbox2 = wx.StaticBox(self)
        self.st2 = wx.StaticText(self, -1, _("Title:"))
        self.tc2 = wx.TextCtrl(self, -1, self.node.title, size=(280, -1),
            style=wx.TE_MULTILINE|wx.TE_RICH2)
        if self.node.title == tmoglob.joker:
            self.tc2.SetBackgroundColour(tmoglob.color_multi_values)

        bmp = tmoimg.bmp(r"clock")
        length = self.node.length[1] or str(self.node.length[0])
        self.sb1 = wx.StaticBitmap(self, -1, bmp)
        self.tc3 = wx.TextCtrl(self, -1, length, size=(100, -1),
            style=wx.TE_RIGHT)
        self.tc3.SetToolTip(_("Length (in minutes)"))
        self.tc3.Bind(wx.EVT_KEY_DOWN, self.OnKeyOwnSpinCtrl)
        self.spinb2 = wx.SpinButton( self, -1,
            size=(-1, self.tc3.GetSize().height), style=wx.SP_VERTICAL)
        self.spinb2.Bind(wx.EVT_SPIN_UP, self.OnSpinButton2Up)
        self.spinb2.Bind(wx.EVT_SPIN_DOWN, self.OnSpinButton2Down)
        if length == tmoglob.joker:
            self.tc3.SetBackgroundColour(tmoglob.color_multi_values)

        self.st_gap = wx.StaticText(self, -1, _("Extra:"))
        self.sc1 = wx.SpinCtrl(self, -1, str(self.node.gap),
            size=(40, -1))
        self.sc1.SetToolTip(
            _("Extra distance to the next assignment (in minutes)"))
        self.sc1.SetRange(self.node.gap == -1 and -1 or 0, 60)
        if self.node.gap == -1:
            self.sc1.SetBackgroundColour(tmoglob.color_multi_values)

        self.st3 = wx.StaticText(self, -1, _("Type:"))
        self.cb2 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.BuildATypeList()

        self.st4 = wx.StaticText(self, -1, _("Scheme:"))
        self.tc4 = wx.TextCtrl(self, -1, self.node.scheme,
            size=(-1, 100), style=wx.TE_MULTILINE|wx.TE_RICH2)
        if self.node.scheme == tmoglob.joker:
            self.tc4.SetBackgroundColour(tmoglob.color_multi_values)

        self.st5 = wx.StaticText(self, -1, _("Student:"))
        self.tc5 = wx.TextCtrl(self, -1, self.node.get_name_str(),
            style=wx.TE_RICH2|wx.TE_READONLY)
        if self.node.get_name_str() == tmoglob.joker:
            self.tc5.SetBackgroundColour(tmoglob.color_multi_values)
        self.tc5.Bind(wx.EVT_KEY_DOWN, self.OnKeyTextCtrl)

        bmp = tmoimg.bmp(r"group-edit")
        self.but_names = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_names.SetToolTip(_("Edit names"))
        self.but_names.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditNames, self.but_names)

        self.st6 = wx.StaticText(self, -1, _("Assistants:"))
        self.tc6 = wx.TextCtrl(self, -1, self.node.get_assistants_str(),
            style=wx.TE_RICH2|wx.TE_READONLY)
        if self.node.get_assistants_str() == tmoglob.joker:
            self.tc6.SetBackgroundColour(tmoglob.color_multi_values)
        self.tc6.Bind(wx.EVT_KEY_DOWN, self.OnKeyTextCtrl)

        self.st7 = wx.StaticText(self, -1, _("Study:"))
        self.tc7 = wx.TextCtrl(self, -1, "", style=wx.TE_RICH2|wx.TE_READONLY)
        self.tc7.Bind(wx.EVT_KEY_DOWN, self.OnKeyTextCtrl)

        bmp = tmoimg.bmp(r"study-edit")
        self.but_study = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_study.SetToolTip(_("Edit study"))
        self.but_study.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditStudy, self.but_study)
        self.but_study.Enable(self.is_jnode)

        style = wx.CHK_3STATE
        if self.is_jnode and self.node.sdone == wx.CHK_UNDETERMINED:
            style = style|wx.CHK_ALLOW_3RD_STATE_FOR_USER
        self.checkb1 = wx.CheckBox(self, -1,
            _("Study closed with this assignment"), style=style)
        self.checkb1.Enable(self.is_jnode)

        style = wx.CHK_3STATE
        if self.is_jnode and self.node.edone == wx.CHK_UNDETERMINED:
            style = style|wx.CHK_ALLOW_3RD_STATE_FOR_USER
        self.checkb2 = wx.CheckBox(self, -1,
            _("Exercise is done"), style=style)
        self.checkb2.Enable(self.is_jnode)

        if self.is_jnode:
            self.tc7.SetValue(self.node.get_study_str(True))
            if self.node.get_study_str(True) == tmoglob.joker:
                self.tc7.SetBackgroundColour(tmoglob.color_multi_values)
            self.checkb1.Set3StateValue(self.node.sdone)
            self.checkb2.Set3StateValue(self.node.edone)

        stbox3 = wx.StaticBox(self)
        self.st8 = wx.StaticText(self, -1, _("Comment:"))
        self.tc8 = wx.TextCtrl(self, -1, self.node.comment,
            size=(-1, 60), style=wx.TE_MULTILINE|wx.TE_RICH2)
        if self.node.comment == tmoglob.joker:
            self.tc8.SetBackgroundColour(tmoglob.color_multi_values)

        # close buttons and events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box10.Add(self.dpc1, 0, wx.EXPAND|wx.ALL, 0)
        self.Box10.Add(self.tc1, 0, wx.EXPAND|wx.ALL, 0)

        self.Box20 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box20.Add(self.timectrl, 0, wx.EXPAND|wx.ALL, 0)
        self.Box20.Add(self.spinb1, 0, wx.EXPAND|wx.ALL, 0)

        self.Box21 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box21.Add(self.sb1, 0, wx.EXPAND|wx.ALL, 0)
        self.Box21.Add(self.tc3, 0, wx.EXPAND|wx.LEFT, 2)
        self.Box21.Add(self.spinb2, 0, wx.EXPAND|wx.LEFT, 1)

        self.Box22 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box22.Add(self.st_gap, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box22.Add(self.sc1, 0, wx.EXPAND|wx.ALL, 0)

        self.Box23 = wx.BoxSizer(wx.VERTICAL)
        self.Box23.Add(self.Box21, 0, wx.EXPAND|wx.BOTTOM, 2)
        self.Box23.Add(self.Box22, 0, wx.ALIGN_RIGHT|wx.ALL, 0)

        self.Box25 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box25.Add(self.tc2, 1, wx.EXPAND|wx.RIGHT, 5)
        self.Box25.Add(self.Box23, 0, wx.EXPAND|wx.RIGHT, 0)

        self.Box30 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box30.Add(self.tc5, 1, wx.EXPAND|wx.ALL, 0)
        self.Box30.Add(self.but_names, 0, wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)

        self.Box40 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box40.Add(self.tc7, 1, wx.EXPAND|wx.ALL, 0)
        self.Box40.Add(self.but_study, 0, wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)

        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.checkb1, 0, wx.EXPAND|wx.RIGHT, 10)
        self.Box50.Add(self.checkb2, 0, wx.EXPAND)

        self.Box100 = wx.FlexGridSizer(cols=3, vgap=2, hgap=2)
        self.Box100.Add(self.Box10, 0, wx.EXPAND)
        self.Box100.Add(self.Box20, 0, wx.EXPAND)
        self.Box100.Add(self.cb1, 1, wx.EXPAND)
        self.Box100.AddGrowableCol(2, 0)

        self.Box200 = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)
        self.Box200.Add(self.st2, 0, wx.ALIGN_TOP)
        self.Box200.Add(self.Box25, 0, wx.EXPAND)
        self.Box200.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL)
        self.Box200.Add(self.cb2, 1, wx.EXPAND)
        self.Box200.Add(self.st4, 0, wx.ALIGN_TOP)
        self.Box200.Add(self.tc4, 1, wx.EXPAND)
        self.Box200.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 4)
        self.Box200.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.ALL, 4)
        self.Box200.Add(self.st5, 0, wx.ALIGN_CENTER_VERTICAL)
        self.Box200.Add(self.Box30, 1, wx.EXPAND)
        self.Box200.Add(self.st6, 0, wx.ALIGN_CENTER_VERTICAL)
        self.Box200.Add(self.tc6, 1, wx.EXPAND)
        self.Box200.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 4)
        self.Box200.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.ALL, 4)
        self.Box200.Add(self.st7, 0, wx.ALIGN_CENTER_VERTICAL)
        self.Box200.Add(self.Box40, 1, wx.EXPAND)
        self.Box200.Add(wx.Size(-1, -1), 0, wx.EXPAND)
        self.Box200.Add(self.Box50, 1, wx.ALIGN_CENTER_VERTICAL)
        self.Box200.AddGrowableCol(1, 0)
        self.Box200.AddGrowableRow(2, 0)

        self.Box300 = wx.FlexGridSizer(cols=1, vgap=2, hgap=2)
        self.Box300.Add(self.st8, 0, wx.ALIGN_LEFT)
        self.Box300.Add(self.tc8, 1, wx.EXPAND)
        self.Box300.AddGrowableCol(0, 0)
        self.Box300.AddGrowableRow(1, 0)

        self.Box500 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box500.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        if not self.is_mnode:
            self.Box500.ShowItems(False)  # hide meeting line!

        self.Box600 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box600.Add(self.Box200, 1, wx.EXPAND|wx.ALL, 2)

        self.Box700 = wx.StaticBoxSizer(stbox3, wx.VERTICAL)
        self.Box700.Add(self.Box300, 1, wx.EXPAND|wx.ALL, 2)

        self.Box800 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box800.Add(self.b1, 0, wx.ALIGN_RIGHT|wx.ALL, 5)
        self.Box800.Add(self.b2, 0, wx.ALIGN_RIGHT|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box500, 0, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.BoxAll.Add(self.Box600, 5, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.BoxAll.Add(self.Box700, 2, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.BoxAll.Add(self.Box800, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

    #=========================================================================#

    def OnKeyTextCtrl(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            win = event.GetEventObject()
            if win == self.tc5:
                self.node.name = ("", "")
                self.tc5.SetValue("")
            elif win == self.tc6:
                self.node.assistants = set()
                self.tc6.SetValue("")
            elif win == self.tc7:
                self.node.study = 0
                self.tc7.SetValue("")
        event.Skip()

    def OnKeyOwnSpinCtrl(self, event):
        key = event.GetKeyCode()
        if key in (wx.WXK_UP, wx.WXK_NUMPAD_UP):
            self.OnSpinButton2Up(event)
        elif key in (wx.WXK_DOWN, wx.WXK_NUMPAD_DOWN):
            self.OnSpinButton2Down(event)
        else:
            event.Skip()

    def OnDateChanged(self, event):
        self.st1.SetLabel(tmoglob.uts(self.GetFullDt(), "%a"))
        event and event.Skip()

    def OnSpinButton2Down(self, event):
        self.ChangeLength(-1)
        event.Skip()

    def OnSpinButton2Up(self, event):
        self.ChangeLength(1)
        event.Skip()

    def ChangeLength(self, inc):
        lstring = self.tc3.GetValue().strip() or (inc < 0 and "1" or "0")
        try:
            minutes = int(lstring)
        except ValueError:
            minutes = tmoglob.get_minutes2str(lstring)

        # set new length with increment (+/-)
        newminutes = minutes + inc
        if newminutes > -1:
            minutes, newminutes = str(minutes), str(newminutes)
            start = lstring.rfind(minutes)
            if start != -1:
                end = start + len(minutes)
                newlstring = lstring[:start] + newminutes + lstring[end:]
                if newlstring != lstring:
                    ins_point = self.tc3.GetInsertionPoint()
                    self.tc3.SetValue(newlstring)
                    self.tc3.SetInsertionPoint(ins_point)

    def EditNames(self, event):
        # show name edit dialog
        dlg = nameeditdlg.NameEditDialog(self, self.node, tmoglob.p.students)
        if dlg.ShowModal() == wx.ID_OK:

            newname = dlg.GetSelectedName()
            if newname != self.node.name:
                self.node.name = newname
                self.tc5.SetValue(self.node.get_name_str())

            newassistants = dlg.GetSelectedAssistants()
            if newassistants != self.node.assistants:
                self.node.assistants = newassistants
                self.tc6.SetValue(self.node.get_assistants_str())

        dlg.Destroy()

    def EditStudy(self, event):
        # update the node.typ from temporary modification node (that is
        # important for connecting to the right study category at
        # StudyEditDialog)
        self.node.typ = self.atypes[self.cb2.GetSelection()]

        # get category to current job type
        studycat_rel = tmoglob.p.properties["categories"].studycat_rel
        studycat = studycat_rel.get(self.node.typ, int(bool(self.node.study)))

        # get student to current node name
        student = tmodata.get_student2node(self.node.name)

        # collect studies
        studies = list(tmoglob.studies.keys())
        if self.node.study == tmoglob.joker:
            studies.append(tmoglob.joker)

        # show study edit dialog
        dlg = studyeditdlg.StudyEditDialog(self, student, self.node, studycat,
            studies)
        dlg.SelectStudy(self.node.study)
        if dlg.ShowModal() == wx.ID_OK:
            newstudy = dlg.GetSelectedStudy()
            self.node.study = newstudy
            self.tc7.SetValue(self.node.get_study_str(True))

            studycat_change_state = dlg.GetStudyCatChangeState()
            if studycat_change_state == 1:
                studycat_rel[self.node.typ] = dlg.GetSelectedStudyCat()

        dlg.Destroy()

    def SetComboBoxItems(self, cbox, items, sel=None, bmp=None):
        cbox.Freeze()
        if sel is None:
            sel = cbox.GetSelection()
        cbox.Clear()
        if bmp:
            for item in items:
                cbox.Append(item, bmp)
        else:
            cbox.SetItems(items)
        if isinstance(sel, int):
            cbox.Select(sel)
        else:
            cbox.SetStringSelection(sel)
        cbox.Thaw()

    def BuildMTypeList(self):
        curtyp = self.node.get_mtyp()
        defaults = tmoglob.meeting_types
        self.mtypes = [0] + [k for k in sorted(defaults)]
        self.mtypes.extend(sorted(tmoglob.p.mmodels.models))
        if curtyp == tmoglob.joker:
            self.mtypes.insert(0, tmoglob.joker)
        elif curtyp not in self.mtypes:
            self.mtypes.append(curtyp)

        # build item list
        sel = self.mtypes.index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.mtypes]

        # set combobox items
        bmp = tmoimg.bmp(r"mnode")
        self.SetComboBoxItems(self.cb1, items, sel, bmp)

    def BuildATypeList(self):
        # build atype buffer
        curtyp = self.node.typ
        defaults = tmoglob.alloc_types
        projecttypes = tmoglob.p.properties["categories"].atypes
        self.atypes = [0] + tmoglob.tol_sorted(k for k, v in
            projecttypes.items() if v)
        if curtyp == tmoglob.joker:
            self.atypes.insert(0, tmoglob.joker)
        elif curtyp not in self.atypes:
            self.atypes.append(curtyp)

        # build item list
        sel = self.atypes.index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.atypes]

        # set combobox items
        bmp = tmoimg.bmp(r"atype")
        self.SetComboBoxItems(self.cb2, items, sel, bmp)

    def GetHMTuple(self):
        return [int(v) for v in self.timectrl.GetValue().split(":")]

    def GetFullDt(self, dt=None):
        if dt is None:
            dt = tmoglob.conv_wxdt2pydt(self.dpc1.GetValue())
        h, m = self.GetHMTuple()
        return dt.replace(hour=h, minute=m)

    def ResetNode(self):
        # update the modification node
        # attr (name, assistants, study) are already set when updated
        self.node.title = self.tc2.GetValue().strip()
        self.node.typ = self.atypes[self.cb2.GetSelection()]
        self.node.scheme = self.tc4.GetValue().rstrip()
        self.node.comment = self.tc8.GetValue().rstrip()
        self.node.reset_length(self.tc3.GetValue().strip())
        self.node.gap = int(self.sc1.GetValue())
        if self.is_mnode:
            self.node.dt = self.GetFullDt()
            self.node.mtyp = self.mtypes[self.cb1.GetSelection()]
        if self.is_jnode:
            if not self.node.study:
                self.node.sdone = False
                self.node.edone = False
            else:
                self.node.sdone = int(self.checkb1.Get3StateValue())
                self.node.edone = int(self.checkb2.Get3StateValue())

        # get relations
        atype_rel = tmoglob.p.properties["categories"].atype_rel

        # build compare buffers
        is_multi_edit = len(self.nodes) > 1
        attr_names = ["dt", "mtyp", "title", "typ", "name", "assistants",
            "scheme", "study", "sdone", "edone", "comment", "length", "gap"]
        cmp_buf = self.orgnode.get_cmp_buffer(attr_names)
        cmp_buf_updated = self.node.get_cmp_buffer(attr_names)

        # update all given nodes
        if cmp_buf != cmp_buf_updated:
            # check existing of modified meetings
            newdts = []
            if self.is_mnode and self.node.get_dt() != self.orgnode.get_dt():
                for node in self.nodes:
                    if not is_multi_edit:
                        dt = self.node.get_dt()  # date and time is changed
                    else:
                        dt = self.GetFullDt(node.get_dt())  # only time is changed
                    existnode = tmoglob.p.meetings.get(dt)
                    if existnode in (None, node) and dt not in newdts:
                        newdts.append(dt)
                        continue
                    msgdlg = wx.MessageDialog(self,
                        _("Date or time modification not possible.\nThere is "
                        "already another meeting!"),
                        _("Date modification forbidden"), wx.OK|wx.ICON_ERROR)
                    msgdlg.ShowModal()
                    return ID_CANCEL

            # check and show warnings in an dialog if there are one
            if tmoglob.opt["warning/atNodeDlg"] and len(self.nodes) == 1:
                if not conflictdlg.DoFindConflicts(self.parent, self.node):
                    return ID_CANCEL

            # check the prioritized next study; it is sufficent to do that here
            # only for single node modification
            if len(self.nodes) == 1:
                tmoglob.p.reset_nstudy_memory(self.orgnode, self.node)

            # do update
            for i, node in enumerate(self.nodes):
                # reset notify state too, if a future-date is changed
                if node.is_dt_in_future():
                    node.notified = []

                for attr in attr_names:
                    if hasattr(node, attr) and hasattr(self.node, attr):
                        value = getattr(self.orgnode, attr)
                        newvalue = getattr(self.node, attr)
                        if newvalue != value:
                            if attr == "dt":
                                newvalue = newdts[i]  # update specific
                            elif attr == "typ" and newvalue != tmoglob.joker:
                                rid = node.get_relation_id()
                                atype_rel[rid] = newvalue  # update relations
                            elif attr in ["sdone", "edone"]:
                                if not getattr(node, "study"):
                                    newvalue = False  # clear if no study
                            setattr(node, attr, newvalue)
            return ID_UPDATE
        return ID_UNCHANGED

    #=========================================================================#

    def OnOk(self, event):
        value = self.ResetNode()
        if value == ID_CANCEL:
            return
        elif value == ID_UNCHANGED:
            event.SetId(wx.ID_CANCEL)
        self.OnClose(event)

    def OnClose(self, event):
        tmoglob.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()


if __name__ == "__main__":
    pass


