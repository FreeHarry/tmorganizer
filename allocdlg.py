# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        allocdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    22.07.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows the allocation dialog that is shown during drag-and-drop operation.

"""

import wx
import wx.lib.masked as masked
from wx.adv import BitmapComboBox
import copy

import hhScrollMsgDlg

import tmoimg
import tmoglob
import tmodata
import nameeditdlg
import studyeditdlg
import conflictdlg

#=============================================================================#
ID_NEXT = wx.NewId()
ID_PREVIOUS = wx.NewId()
ID_OK_NEXT = wx.NewId()
ID_OK_PREVIOUS = wx.NewId()
ID_AUTO = wx.NewId()

temp_nstudy_memory = {}

class AllocDialog(wx.Dialog):
    def __init__(self, parent, dragaagent, dropaagent, quickmode=False):
        super().__init__(parent, -1, "",
            (-1, -1), (-1, -1), style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # title will be set/update later
        # variables
        self.parent = parent
        self.orgnode = dropaagent.n
        self.student = dragaagent.s
        self.quickmode = quickmode

        #
        stbox1 = wx.StaticBox(self, -1, _("Assignment"))
        self.st1 = wx.StaticText(self, -1, "", size=(-1, 32),
            style=wx.ALIGN_LEFT|wx.ST_ELLIPSIZE_MIDDLE)
        self.st1.SetForegroundColour("Blue")

        stbox2 = wx.StaticBox(self, -1, _("Type and mode"))
        self.cb1 = BitmapComboBox(self, -1, "", size=(150, -1),
            style=wx.CB_READONLY)
        self.cb1.Bind(wx.EVT_COMBOBOX, self.OnComboBox1)

        self.cb2 = BitmapComboBox(self, -1, "", size=(150, -1),
            style=wx.CB_READONLY)
        self.cb2.Bind(wx.EVT_COMBOBOX, self.OnComboBox2)

        self.st2 = wx.StaticText(self, -1, "")
        self.st2.SetFont(self.st2.GetFont().Bold())
        self.st2.SetToolTip(_("Number of common assignments of current "
            "student and assistants"))

        bmp = tmoimg.bmp(r"group-edit")
        self.but_names = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_names.SetToolTip(_("Edit names"))
        self.but_names.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditNames, self.but_names)

        stbox3 = wx.StaticBox(self, -1, _("Study"))
        self.tc1 = wx.TextCtrl(self, -1, "", style=wx.TE_RICH2|wx.TE_READONLY)
        self.tc1.Bind(wx.EVT_KEY_DOWN, self.OnKeyTextCtrl)

        bmp = tmoimg.bmp(r"study-edit")
        self.but_study = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_study.SetToolTip(_("Edit study"))
        self.but_study.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditStudy, self.but_study)

        stbox4 = wx.StaticBox(self, -1, _("Allocation note"))
        self.tc2 = wx.TextCtrl(self, -1, "", size=(-1, 60),
            style=wx.TE_MULTILINE|wx.TE_RICH2)
        self.tc2.SetForegroundColour("Red")
        self.tc2.SetToolTip(_("This field is not only for information. You "
            "can also modify the note for the next allocation if you want."))

        # set and initialize all settings!
        self.InitializeAll()

        # action buttons and events
        if self.quickmode:
            bmp = tmoimg.bmp(r"state-information")
            self.b_info = wx.Button(self, -1, style=wx.BU_EXACTFIT)
            self.b_info.SetToolTip(_("Show information"))
            self.b_info.SetBitmap(bmp)
            self.Bind(wx.EVT_BUTTON, self.ShowQuickAllocateInfo, self.b_info)

            bmp = tmoimg.bmp(r"prev-job")
            self.b1 = wx.Button(self, ID_PREVIOUS, style=wx.BU_EXACTFIT)
            self.b1.SetToolTip(_("Go to previous assignment"))
            self.b1.SetBitmap(bmp)
            self.b1.Bind(wx.EVT_BUTTON, self.OnOk)

            bmp = tmoimg.bmp(r"add-and-prev-job")
            self.b2 = wx.Button(self, ID_OK_PREVIOUS, style=wx.BU_EXACTFIT)
            self.b2.SetToolTip(_("Allocate and go to previous assignment"))
            self.b2.SetBitmap(bmp)
            self.b2.Bind(wx.EVT_BUTTON, self.OnOk)

            self.b_auto = wx.Button(self, ID_AUTO, _("Automatic"),
                style=wx.BU_EXACTFIT)
            self.b_auto.SetToolTip(_("Allocate all at once"))
            self.b_auto.Bind(wx.EVT_BUTTON, self.OnOk)

            bmp = tmoimg.bmp(r"add-and-next-job")
            self.b3 = wx.Button(self, ID_OK_NEXT, style=wx.BU_EXACTFIT)
            self.b3.SetToolTip(_("Allocate and go to next assignment"))
            self.b3.SetBitmap(bmp)
            self.b3.Bind(wx.EVT_BUTTON, self.OnOk)

            bmp = tmoimg.bmp(r"next-job")
            self.b4 = wx.Button(self, ID_NEXT, style=wx.BU_EXACTFIT)
            self.b4.SetToolTip(_("Go to next assignment"))
            self.b4.SetBitmap(bmp)
            self.b4.Bind(wx.EVT_BUTTON, self.OnOk)
        else:
            self.b_ok = wx.Button(self, wx.ID_OK, _("Ok"))
            self.Bind(wx.EVT_BUTTON, self.OnOk, self.b_ok)

        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.b_cancel = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b_cancel)

        # sizer
        self.Box50 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box50.Add(self.st1, 1, wx.EXPAND|wx.RIGHT, 2)

        self.Box100 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box100.Add(self.cb1, 1, wx.EXPAND|wx.RIGHT, 2)
        self.Box100.Add(self.cb2, 1, wx.EXPAND|wx.RIGHT, 7)
        self.Box100.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box100.Add(self.but_names, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box200 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        self.Box200.Add(self.tc1, 1, wx.EXPAND|wx.RIGHT, 2)
        self.Box200.Add(self.but_study, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box300 = wx.StaticBoxSizer(stbox4, wx.VERTICAL)
        self.Box300.Add(self.tc2, 1, wx.EXPAND|wx.ALL, 0)

        self.Box350 = wx.BoxSizer(wx.HORIZONTAL)
        if self.quickmode:
            self.Box350.Add(self.b_info, 0, wx.EXPAND|wx.LEFT, 0)
            self.Box350.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
                wx.EXPAND|wx.LEFT|wx.RIGHT, 5)
            self.Box350.Add(self.b1, 0, wx.EXPAND|wx.LEFT, 0)
            self.Box350.Add(self.b2, 0, wx.EXPAND|wx.LEFT, 2)
            self.Box350.Add(self.b_auto, 0, wx.EXPAND|wx.LEFT, 5)
            self.Box350.Add(self.b3, 0, wx.EXPAND|wx.LEFT, 5)
            self.Box350.Add(self.b4, 0, wx.EXPAND|wx.LEFT, 2)
            self.Box350.Add(wx.Size(-1,-1), 1, wx.EXPAND|wx.LEFT|wx.RIGHT, 15)

        self.Box400 = wx.BoxSizer(wx.HORIZONTAL)
        if self.quickmode:
            self.Box400.Add(self.Box350, 1, wx.EXPAND|wx.ALL, 5)
        else:
            self.Box400.Add(self.b_ok, 0, wx.ALIGN_RIGHT|wx.ALL, 5)
        self.Box400.Add(self.b_cancel, 0, wx.ALIGN_RIGHT|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box300, 1, wx.EXPAND|wx.ALL, 2)
        if self.quickmode:
            self.BoxAll.Add(self.Box400, 0, wx.EXPAND|wx.ALL, 2)
        else:
            self.BoxAll.Add(self.Box400, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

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
            if win == self.tc1:
                self.node.study = 0
                self.tc1.SetValue("")
        event.Skip()

    def OnComboBox1(self, event=None):
        sel = self.cb1.GetSelection()
        self.node.typ = self.atypes[sel]
        name = self.node.name
        if not self.node.typ or not max(name) or not self.is_drag2jnode:
            self.tc1.Enable(False)
            self.but_study.Enable(False)
        else:
            self.tc1.Enable(True)
            self.but_study.Enable(True)

            # try to find/update next study
            if event:
                self.SetNextStudy()
                self.UpdateGui()

        event and event.Skip()

    def OnComboBox2(self, event=None):
        sel = self.cb2.GetSelection()
        curamode = self.amodes[sel]

        # correct names
        self.node.name = self.amode_dict[curamode][0]
        self.node.assistants = self.amode_dict[curamode][1]

        # try to find/update next study
        self.SetNextStudy()

        # update the gui
        self.UpdateGui()

        event and event.Skip()

    def InitializeAll(self, dragaagent=None, dropaagent=None):
        if dragaagent is not None:
            self.student = dragaagent.s
        if dropaagent is not None:
            self.orgnode = dropaagent.n

        # build the working node
        self.node = copy.deepcopy(self.orgnode)
        self.is_drag2jnode = isinstance(self.node, tmodata.JNode)

        # build the amode dict
        self.BuildAModeDict()

        # build the atype and amode lists
        self.atypes = []
        self.amodes = []
        self.BuildATypeList()
        self.BuildAModeList()

        # initialize start settings
        self.OnComboBox2()  # first do that, because of name correcting!
        self.OnComboBox1()
        self.cb2.Enable(True)  # switch On if was off from previous setting!

    def ShowQuickAllocateInfo(self, event):
        title = _("Information")
        dlg = hhScrollMsgDlg.ScrolledMessageDialog(self, title,
            tmoglob.quick_allocate_info_template, msgmode="WEBVIEW",
            size=(350, 300))
        dlg.SetFont(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT))
        dlg.CenterOnParent()
        dlg.ShowModal()

    def EditNames(self, event):
        sel = self.cb2.GetSelection()
        curamode = self.amodes[sel]

        # show name edit dialog
        dlg = nameeditdlg.NameEditDialog(self, self.node, tmoglob.p.students)
        if dlg.ShowModal() == wx.ID_OK:

            oldname = self.node.name
            newname = dlg.GetSelectedName()
            newassistants = dlg.GetSelectedAssistants()
            if newname != oldname or \
                 newassistants != self.node.assistants:

                # write [modified] allocation note back, when student changed
                self.student.amsg = self.tc2.GetValue().strip()

                # do update
                self.student = tmodata.get_student2node(newname)
                self.node.name = newname
                self.node.assistants = newassistants

                # lock combo box 2
                self.SetComboBoxItems(self.cb2, [_("User selection")],
                    [tmoimg.bmp(r"group-error-male_female")], 0)
                self.cb2.Enable(False)

                # try to find/update next study, if name was changed
                if newname != oldname:
                    self.SetNextStudy()

                # reset amode dict and update gui
                self.BuildAModeDict()
                self.OnComboBox1()
                self.UpdateGui()

        dlg.Destroy()

    def EditStudy(self, event):
        # get job type
        atype = self.atypes[self.cb1.GetSelection()]

        # get studycat to current job type
        studycat_rel = tmoglob.p.properties["categories"].studycat_rel
        studycat = studycat_rel.get(atype, int(bool(self.node.study)))

        # get student to current working node name
        student = tmodata.get_student2node(self.node.name)

        # collect studies
        studies = list(tmoglob.studies.keys())

        # show study edit dialog
        dlg = studyeditdlg.StudyEditDialog(self, student, self.node,
            studycat, studies)
        dlg.SelectStudy(self.node.study)
        if dlg.ShowModal() == wx.ID_OK:
            self.node.study = dlg.GetSelectedStudy()

            studycat_change_state = dlg.GetStudyCatChangeState()
            if studycat_change_state == 1:
                studycat_rel[atype] = dlg.GetSelectedStudyCat()

            # update study in gui
            self.UpdateStudyStr()

        dlg.Destroy()

    #=========================================================================#

    def UpdateGui(self):
        self.UpdateTitle()
        self.UpdateNames()
        self.UpdateCommonAssignmentCounter()
        self.UpdateStudyStr()
        self.UpdateAllocMsg()

    def UpdateTitle(self):
        name = self.student.get_name_str()
        self.SetTitle(_("Allocate {name}").format(name=name))

    def UpdateNames(self):
        title = self.node.get_trimmed_title(1)
        name = self.node.get_name_str() or _("No name")
        assistants = self.node.get_assistants_str()
        msg = "{}\n{}".format(title, name)
        if assistants:
            msg += " + " + assistants
        self.st1.SetLabel(msg)

    def UpdateCommonAssignmentCounter(self):
        # check common assignments; exclude original node!
        common_alloc = 0
        for assistant in self.node.assistants:
            nodes = tmoglob.p.meetings.get_nodes2common_allocations(
                self.node.name, assistant, True)
            common_alloc = max([common_alloc,
                len(nodes)-int(self.node in nodes)])

        # update label
        if common_alloc:
            self.st2.SetForegroundColour("Red")
        else:
            self.st2.SetForegroundColour(wx.NullColour)
        self.st2.SetLabel(str(common_alloc))

    def UpdateStudyStr(self):
        study = self.is_drag2jnode and self.node.study or 0
        studystr = tmoglob.get_study_str(study, True)
        self.tc1.SetValue(studystr)

    def UpdateAllocMsg(self):
        self.tc2.SetValue(self.student.amsg)

    #=========================================================================#

    def SetComboBoxItems(self, cbox, items, bitmaps, sel=None):
        cbox.Freeze()
        if sel is None:
            sel = cbox.GetSelection()
        cbox.Clear()
        for item, bmp in zip(items, bitmaps):
            cbox.Append(item, bmp)
        if isinstance(sel, int):
            cbox.Select(sel)
        else:
            cbox.SetStringSelection(sel)
        cbox.Thaw()

    def BuildAModeDict(self):
        # establish some corrections
        nname = self.node.name
        if nname == self.student.name:
            nname = ("", "")  # clear if equal

        tidy_assistants = self.node.assistants
        if nname and self.student.name in tidy_assistants:
            tidy_assistants = tidy_assistants.difference(
                [self.student.name])  # subtract
            if not tidy_assistants:
                tidy_assistants = set([nname])  # swap names

        # save the available allocation modes to the correct name swap
        self.amode_dict = {
            1: (self.student.name, set(tidy_assistants)),
            2: (nname, set([self.student.name])),
            3: (nname, self.node.assistants.union([self.student.name])),
            }

    def BuildATypeList(self):
        # detect correct typ
        if not self.node.typ:
            # try to preselect the node type from saved relations
            atype_rel = tmoglob.p.properties["categories"].atype_rel
            rid = self.node.get_relation_id()
            if rid in atype_rel:
                self.node.typ = atype_rel[rid]

        # build atype buffer
        curtyp = self.node.typ
        defaults = tmoglob.alloc_types
        projecttypes = tmoglob.p.properties["categories"].atypes
        self.atypes = [0] + tmoglob.tol_sorted(k for k, v in
            projecttypes.items() if v)
        if curtyp not in self.atypes:
            self.atypes.append(curtyp)

        # build item list
        sel = self.atypes.index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.atypes]

        # set combobox items
        bitmaps = [tmoimg.bmp(r"atype")] * len(items)
        self.SetComboBoxItems(self.cb1, items, bitmaps, sel)

    def BuildAModeList(self):
        # build amode buffer
        defaults = tmoglob.alloc_modes
        self.amodes = [k for k in sorted(defaults)]

        # get current sel
        if self.student.name == self.node.name or not self.node.has_name() \
             and not self.student.name in self.node.assistants:
            sel = self.amodes.index(1)
        elif self.student.name in self.node.assistants \
             and len(self.node.assistants) == 1 or not self.node.assistants :
            sel = self.amodes.index(2)
        else:
            sel = self.amodes.index(3)

        # build item list
        items = [defaults.get(m, m) or "" for m in self.amodes]

        # set combobox items
        bitmaps = [tmoimg.bmp(r"student"),
            tmoimg.bmp(r"group"), tmoimg.bmp(r"group-add")]
        self.SetComboBoxItems(self.cb2, items, bitmaps, sel)

    def SetNextStudy(self):
        if self.is_drag2jnode:
            amode_sel = self.cb2.GetSelection()
            atype = self.atypes[self.cb1.GetSelection()]
            curamode = self.amodes[self.cb2.GetSelection()]
            if curamode == 1 and (self.orgnode.study == 0 or
                 self.node.name != self.orgnode.name or
                 self.node.typ != self.orgnode.typ):
                if atype:
                    # get study category to current job type
                    studycat_rel = tmoglob.p.properties["categories"].studycat_rel
                    studycat = studycat_rel.get(atype, 0)  # study category

                    # Detect next study from student in current node; exclude
                    # original node at next study searching!
                    # Avoid assigning if study category is 0 ('None')!
                    if studycat:
                        student = tmodata.get_student2node(self.node.name)
                        self.node.study = student.get_next_study(studycat,
                            tmoglob.p.meetings, ign_nodes=[self.node])
            else:
                self.node.study = self.orgnode.study

    #=========================================================================#

    def GetNode(self):
        return self.node

    def IsUnchanged(self):
        attr_names = ["typ", "name", "assistants", "study"]
        cmp_buf = self.orgnode.get_cmp_buffer(attr_names)
        cmp_buf_updated = self.node.get_cmp_buffer(attr_names)
        return cmp_buf == cmp_buf_updated

    def OnOk(self, event):
        idn = event.GetId()
        if idn == ID_AUTO:
            msgdlg = wx.MessageDialog(self,
                _("The automatic mode will do exactly the same as when \n"
                "you walk manually through the objects, BUT without any \n"
                "warnings or corrections. Only absences are observed.\n\n"
                "Accordingly you have to validate the allocations\n"
                "for yourself after exiting the automatic!"),
                _("Start automatic allocation?"),
                wx.OK|wx.CANCEL|wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_OK:
                return

        # write [modified] allocation note back; always
        self.student.amsg = self.tc2.GetValue().strip()

        # check if nothing would changed and reset event ids
        if self.IsUnchanged():
            if self.quickmode:
                if idn == ID_OK_NEXT:
                    event.SetId(ID_NEXT)
                elif idn == ID_OK_PREVIOUS:
                    event.SetId(ID_PREVIOUS)
            else:
                event.SetId(wx.ID_CANCEL)

        # check and show conflict warnings
        if event.GetId() not in (wx.ID_CANCEL, ID_NEXT, ID_PREVIOUS, ID_AUTO):
            if not conflictdlg.DoFindConflicts(self.parent, self.node,
                 ign_amsg=tmoglob.opt["warning/ignAllocMsgForNew"]):
                return

        # check the prioritized next study
        if event.GetId() not in (wx.ID_CANCEL, ID_NEXT, ID_PREVIOUS):
            tmoglob.p.reset_nstudy_memory(self.orgnode, self.node)

        self.OnClose(event)

    def OnClose(self, event):
        tmoglob.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()


if __name__ == "__main__":
    pass


