# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        studenteditdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for editing and creating tmodata student objects.

"""

import wx
import wx.lib.scrolledpanel as scrollPanel
import sys

import tmoglob
import tmodata
import tmoimg

_lastpage = [0]

def get_prio_string(prio_id):
    if prio_id == -31:
        label = "*"
    elif not prio_id:
        label = "[ " + _("Standard") + " ]"
    else:
        label = "[%+i%%]" % (prio_id*10)
    return label

#=============================================================================#

ID_CANCEL = 0
ID_UPDATE = 1
ID_UNCHANGED = 2

class StudentEditDialog(wx.Dialog):
    def __init__(self, parent, students, title=_("Edit student"),
         duplicate=False, style=wx.DEFAULT_DIALOG_STYLE):
        super().__init__(parent, -1, title,
            (-1, -1), (-1, -1), style=style)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # variables
        self.parent = parent
        self.students = students
        self.duplicate = duplicate

        # set title
        self.title_base = title
        self.ResetTitle(tmoglob.joinname(self.students[0].name))

        # collect default values
        if len(self.students) > 1:
            self.student = tmodata.Student()
            for attr, default in (
                 ("afname", tmoglob.joker),
                 ("male", wx.CHK_UNDETERMINED),
                 ("female", wx.CHK_UNDETERMINED),
                 ("phone_no", tmoglob.joker),
                 ("mailto", tmoglob.joker),
                 ("mode", tmoglob.joker),
                 ("smode", tmoglob.joker),
                 ("aprio", -310),
                 ("amsg", tmoglob.joker),
                 ("comment", tmoglob.joker)):
                cur_value = getattr(self.students[0], attr)
                setattr(self.student, attr, cur_value)
                for student in self.students[1:]:
                    value = getattr(student, attr)
                    if value != cur_value:
                        setattr(self.student, attr, default)
                        break
        else:
            self.student = self.students[0]
            if not self.student.name[0]:
                _lastpage[0] = 0

        # Groups will be managed here with a separate corresponding dict
        # like {group:state}. This allows editing of multiple students
        # having different groups. State can be True, False or
        # wx.CHK_UNDETERMINED
        categories = tmoglob.p.properties.get("categories")
        groups = dict([(g, None) for g in categories.sgroups])
        for group in groups:
            for student in self.students:
                state = groups[group]
                if state == wx.CHK_UNDETERMINED:
                    break
                newstate = bool(group in student.groups)
                if state is not None and state != newstate:
                    groups[group] = wx.CHK_UNDETERMINED
                    break
                groups[group] = newstate

        # widgets
        self.nb = wx.Notebook(self, -1, style=wx.NB_MULTILINE)

        self.win1 = Student(self.nb, self.student)
        self.nb.AddPage(self.win1, _("Student"))

        self.win2 = StudentGroups(self.nb, self.student, groups)
        self.nb.AddPage(self.win2, _("Groups"))

        self.win3 = StudentAllocation(self.nb, self.student)
        self.nb.AddPage(self.win3, _("Allocation"))

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # hide name fields, if there are multiple students
        if len(self.students) > 1:
            self.win1.EnableNameFields(False)

        # sizer
        self.Box2000 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box2000.Add(self.b1, 1, wx.EXPAND|wx.ALL, 5)
        self.Box2000.Add(self.b2, 1, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.nb, 1, wx.EXPAND|wx.ALL, 3)
        self.BoxAll.Add(self.Box2000, 0, wx.ALIGN_RIGHT|wx.ALL, 3)

        self.nb.SetSelection(_lastpage[0])
        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()
        self.Fit()
        self.CenterOnParent()

    #=========================================================================#

    def ResetTitle(self, name=""):
        if len(self.students) > 1:
            title = ngettext(
                "Edit student", "Edit {num} students",
                len(self.students)).format(num=len(self.students))
        elif not name.strip():
            title = self.title_base
        else:
            title = "%s - %s" % (self.title_base, name)
        self.SetTitle(title)

    def ResetStudents(self):
        # get values from pages
        name, afname, male, female, phone_no, mailto, comment = self.win1.GetValues()
        name = tuple([tmoglob.validname(n) for n in name])
        groups = self.win2.GetValues()
        mode, smode, aprio, amsg = self.win3.GetValues()

        is_changed = ID_UNCHANGED
        if len(self.students) == 1:
            # check completeness
            if not name[0]:
                msgdlg = wx.MessageDialog(self,
                    _("Student has no name. "
                    "The name is the basic condition for saving!"),
                    _("Error"), wx.OK|wx.ICON_ERROR)
                msgdlg.ShowModal()
                return ID_CANCEL

            # check existence
            oldname = self.student.name
            temp_student = tmodata.Student(name) # temporary student
            if self.duplicate or temp_student != self.student:
                if tmoglob.p.students.has(temp_student):
                    msgdlg = wx.MessageDialog(self,
                        _("Student exists already!"),
                        _("Error"), wx.OK|wx.ICON_ERROR)
                    msgdlg.ShowModal()
                    return ID_CANCEL

            # set new attributes
            cmp_attr = self.student.get_cmp_buffer()
            self.student.name = name
            self.student.afname = afname
            self.student.male = male
            self.student.female = female
            self.student.phone_no = phone_no
            self.student.mailto = mailto
            self.student.mode = mode
            self.student.groups = set(g for g, s in groups.items() if s)
            self.student.smode = smode
            self.student.aprio = aprio
            self.student.amsg = amsg
            self.student.comment = comment

            # set update state
            cmp_attr_updated = self.student.get_cmp_buffer()
            if self.duplicate or cmp_attr != cmp_attr_updated:
                is_changed = ID_UPDATE

            if not self.duplicate:
                # check, if node names should be snchronized
                if oldname[0] and self.student.name != oldname:
                    msgdlg = wx.MessageDialog(self,
                        _("Student name would changed.\n"
                         "Synchronize affected assignments?"),
                        _("Synchronize?"),
                        wx.YES_NO|wx.ICON_INFORMATION)
                    if msgdlg.ShowModal() == wx.ID_YES:
                        # update nodes
                        tmoglob.p.meetings.change_name(
                            oldname, self.student.name)
                        # update assignment types in meeting models
                        tmoglob.p.mmodels.change_name(
                            oldname, self.student.name)

        else:
            # set new attributes; only the changed ones
            for student in self.students:
                if is_changed == ID_UNCHANGED:
                    cmp_attr = student.get_cmp_buffer()

                if afname != tmoglob.joker:
                    student.afname = afname
                if male != wx.CHK_UNDETERMINED:
                    student.male = male
                if female != wx.CHK_UNDETERMINED:
                    student.female = female
                if phone_no != tmoglob.joker:
                    student.phone_no = phone_no
                if mailto != tmoglob.joker:
                    student.mailto = mailto
                if mode != tmoglob.joker:
                    student.mode = mode
                if smode != tmoglob.joker:
                    student.smode = smode
                if aprio > -310:
                    student.aprio = aprio
                if amsg != tmoglob.joker:
                    student.amsg = amsg
                if comment != tmoglob.joker:
                    student.comment = comment

                # reset groups
                newgroups = set()
                for group, state in groups.items():
                    if state != wx.CHK_UNDETERMINED:
                        if state:
                            newgroups.add(group)
                    elif group in student.groups:
                        newgroups.add(group)
                student.groups = newgroups

                # set update state
                if is_changed == ID_UNCHANGED:
                    cmp_attr_updated = student.get_cmp_buffer()
                    if cmp_attr != cmp_attr_updated:
                        is_changed = ID_UPDATE

        return is_changed

    def OnOk(self, event):
        value = self.ResetStudents()
        if value == ID_CANCEL:
            return
        elif value == ID_UNCHANGED:
            event.SetId(wx.ID_CANCEL)
        self.OnClose(event)

    def OnClose(self, event):
        _lastpage[0] = self.nb.GetSelection()
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

#=============================================================================#

class Student(wx.Panel):
    def __init__(self, parent, student):
        super().__init__(parent, -1)

        # variables
        self.parent = parent
        self.student = student

        # widgets
        stbox1 = wx.StaticBox(self)

        self.st1 = wx.StaticText(self, -1, _("Name:"))
        self.tc1 = wx.TextCtrl(self, -1, self.student.name[0], size=(-1, -1),
            style=wx.TE_RICH2)
        self.tc1.Bind(wx.EVT_TEXT, self.OnName)

        self.st2 = wx.StaticText(self, -1, _("Firstname:"))
        self.tc2 = wx.TextCtrl(self, -1, self.student.name[1], size=(-1, -1),
            style=wx.TE_RICH2)
        self.tc2.Bind(wx.EVT_TEXT, self.OnName)

        self.st3 = wx.StaticText(self, -1, _("Abbr.:"))
        self.tc3 = wx.TextCtrl(self, -1, self.student.afname, size=(80, -1),
            style=wx.TE_RICH2)
        self.tc3.Bind(wx.EVT_TEXT, self.OnAbbrvFristname)
        self.OnAbbrvFristname()
        if self.student.afname == tmoglob.joker:
            self.tc3.SetBackgroundColour(tmoglob.color_multi_values)

        bmp = tmoimg.bmp(r"abbreviate")
        self.but_gen_af = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_gen_af.SetToolTip(
            _("Auto-generate abbreviated firstname"))
        self.but_gen_af.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnGenFirstnameAbbreviation,
            self.but_gen_af)

        stbox2 = wx.StaticBox(self, -1, "")
        style = wx.CHK_3STATE
        if self.student.male == wx.CHK_UNDETERMINED:
            style = style|wx.CHK_ALLOW_3RD_STATE_FOR_USER
        self.cb1 = wx.CheckBox(self, -1, _("Male"), style=style)
        self.cb1.Set3StateValue(self.student.male)
        self.Bind(wx.EVT_CHECKBOX, self.OnCheckBox, self.cb1)

        style = wx.CHK_3STATE
        if self.student.female == wx.CHK_UNDETERMINED:
            style = style|wx.CHK_ALLOW_3RD_STATE_FOR_USER
        self.cb2 = wx.CheckBox(self, -1, _("Female"), style=style)
        self.cb2.Set3StateValue(self.student.female)
        self.Bind(wx.EVT_CHECKBOX, self.OnCheckBox, self.cb2)

        self.st4 = wx.StaticText(self, -1, _("Phone no.:"))
        self.tc4 = wx.TextCtrl(self, -1, self.student.phone_no, size=(-1, -1),
            style=wx.TE_RICH2)
        if self.student.phone_no == tmoglob.joker:
            self.tc4.SetBackgroundColour(tmoglob.color_multi_values)

        self.st5 = wx.StaticText(self, -1, _("E-Mail:"))
        self.tc5 = wx.TextCtrl(self, -1, self.student.mailto, size=(-1, -1),
            style=wx.TE_RICH2)
        if self.student.mailto == tmoglob.joker:
            self.tc5.SetBackgroundColour(tmoglob.color_multi_values)

        self.st6 = wx.StaticText(self, -1, _("Comment:"))
        self.tc6 = wx.TextCtrl(self, -1, self.student.comment,
            size=(400, 80), style=wx.TE_MULTILINE|wx.TE_RICH2)
        if self.student.comment == tmoglob.joker:
            self.tc6.SetBackgroundColour(tmoglob.color_multi_values)

        # sizer
        self.Box20 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box20.Add(self.cb1, 0, wx.EXPAND|wx.RIGHT, 15)
        self.Box20.Add(self.cb2, 0, wx.EXPAND|wx.LEFT, 0)

        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.tc2, 1, wx.EXPAND|wx.RIGHT, 5)
        self.Box10.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box10.Add(self.tc3, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box10.Add(self.but_gen_af, 0, wx.EXPAND|wx.RIGHT, 0)

        self.Box100 = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)
        self.Box100.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL)
        self.Box100.Add(self.tc1, 1, wx.EXPAND)
        self.Box100.Add(self.st2, 1, wx.ALIGN_CENTER_VERTICAL)
        self.Box100.Add(self.Box10, 1, wx.EXPAND)
        self.Box100.Add(wx.Size(-1, -1), 1, wx.ALIGN_CENTER_VERTICAL)
        self.Box100.Add(self.Box20, 0, wx.ALIGN_LEFT)
        self.Box100.Add(wx.StaticLine(self), 1, wx.EXPAND|wx.ALL, 4)
        self.Box100.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.ALL, 4)
        self.Box100.Add(self.st4, 1, wx.ALIGN_CENTER_VERTICAL)
        self.Box100.Add(self.tc4, 1, wx.EXPAND)
        self.Box100.Add(self.st5, 1, wx.ALIGN_CENTER_VERTICAL)
        self.Box100.Add(self.tc5, 1, wx.EXPAND)

        self.Box100.AddGrowableCol(1, 0)

        self.Box200 = wx.BoxSizer(wx.VERTICAL)
        self.Box200.Add(self.st6, 0, wx.EXPAND|wx.BOTTOM, 2)
        self.Box200.Add(self.tc6, 1, wx.EXPAND|wx.BOTTOM, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 1, wx.EXPAND|wx.ALL, 2)

        self.SetSizer(self.BoxAll)

    #=========================================================================#

    def EnableNameFields(self, state=True):
        for ctrl in [self.tc1, self.tc2, self.but_gen_af]:
            ctrl.Enable(state)

    def OnCheckBox(self, event):
        cb = event.GetEventObject()
        cb_inv = self.cb1 if cb == self.cb2 else self.cb2

        state = cb.Get3StateValue()
        if cb.Is3rdStateAllowedForUser() or cb_inv.Is3rdStateAllowedForUser():
            if state == wx.CHK_UNDETERMINED:
                cb_inv.Set3StateValue(wx.CHK_UNDETERMINED)
            else:
                cb_inv.Set3StateValue(False)
        elif state:
            cb_inv.Set3StateValue(False)

        event.Skip()

    def OnName(self, event):
        name = tmoglob.joinname((self.tc1.GetValue(), self.tc2.GetValue()))
        self.parent.GetParent().ResetTitle(name)
        event.Skip()

    def OnAbbrvFristname(self, event=None):
        familyname = self.tc1.GetValue().strip()
        exclude = tmoglob.p.students.get_abbreviations(self.student, familyname)

        abrev = self.tc3.GetValue()
        if abrev in exclude:
            self.tc3.SetForegroundColour("RED")
        else:
            self.tc3.SetForegroundColour(self.tc2.GetForegroundColour())

        event and event.Skip()

    def OnGenFirstnameAbbreviation(self, event):
        familyname = self.tc1.GetValue().strip()
        firstname = self.tc2.GetValue().strip()
        exclude = tmoglob.p.students.get_abbreviations(self.student, familyname)
        abbrevname = tmoglob.abbrevname(firstname, exclude)
        self.tc3.SetValue(abbrevname)

    def GetValues(self):
        name = (self.tc1.GetValue().strip(), self.tc2.GetValue().strip())
        afname = self.tc3.GetValue().strip()
        male = int(self.cb1.Get3StateValue())
        female = int(self.cb2.Get3StateValue())
        phone_num = self.tc4.GetValue().strip()
        mailto = self.tc5.GetValue().strip()
        comment = self.tc6.GetValue().rstrip()
        return name, afname, male, female, phone_num, mailto, comment


class StudentGroups(wx.Panel):
    def __init__(self, parent, student, groups):
        super().__init__(parent, -1)

        # variables
        self.parent = parent
        self.student = student
        self.groups = groups

        # widgets
        stbox1 = wx.StaticBox(self)
        self.spanel = scrollPanel.ScrolledPanel(self, -1)

        self.st1 = wx.StaticText(self, -1,
            _("(Note: The selection should not be contradictory!)"))

        # box for controls
        self.box1 = wx.BoxSizer(wx.VERTICAL)
        self.ctrls = []

        # add fields to scrolled panel
        self.spanel.SetSizer(self.box1)
        self.spanel.SetAutoLayout(1)
        self.spanel.SetupScrolling()

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.spanel, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.st1, 0, wx.EXPAND|wx.ALL, 2)

        self.SetSizer(self.BoxAll)
        self.SetGroups()

    #=========================================================================#

    def AddGroup(self, group, upd_layout=False):
        global_state = tmoglob.p.properties.get("categories").sgroups[group]
        state = self.groups[group]
        if group == 7:
            self.box1.Add(wx.StaticLine(self.spanel, size=(150, -1)), 0,
                wx.LEFT|wx.TOP|wx.BOTTOM, 5)
        if isinstance(group, int):
            group = tmoglob.student_groups[group]
        style = wx.CHK_3STATE
        if state == wx.CHK_UNDETERMINED:
            style = style|wx.CHK_ALLOW_3RD_STATE_FOR_USER
        cb = wx.CheckBox(self.spanel, -1, group, style=style)
        cb.Set3StateValue(state)
        if not global_state:
            cb.SetForegroundColour("GREY")
        self.box1.Add(cb)
        self.ctrls.append(cb)
        if upd_layout:
            self.Layout()
        self.spanel.SetFocus()

    def SetGroups(self):
        for group in tmoglob.tol_sorted(self.groups):
            self.AddGroup(group)

    def GetGroups(self):
        groups = {}
        std_groups = tmoglob.student_groups
        for group, cb in enumerate(self.ctrls):
            group += 1
            state = int(cb.Get3StateValue())
            if group not in std_groups:
                group = cb.GetLabel()
            if state != wx.CHK_UNDETERMINED:
                state = bool(state)
            groups[group] = state
        return groups

    def GetValues(self):
        return self.GetGroups()


class StudentAllocation(wx.Panel):
    def __init__(self, parent, student):
        super().__init__(parent, -1)

        # variables
        self.parent = parent
        self.student = student

        # is filled later
        self.modes = []
        self.study_modes = []

        # widgets
        stbox1 = wx.StaticBox(self)

        self.st1 = wx.StaticText(self, -1, _("Student mode:"))
        self.cb1 = wx.ComboBox(self, -1, "", style=wx.CB_READONLY)
        self.BuildStudentModeList()

        self.st2 = wx.StaticText(self, -1, _("Priority:"))
        self.slider = wx.Slider(self, -1, self.student.aprio/10,
            -31, 30, style=wx.SL_HORIZONTAL)
        self.slider.Bind(wx.EVT_SCROLL, self.ChangePriority)
        self.scroll_label = wx.StaticText(self, -1, 20*" ", size=(-1, -1),
            style=wx.ALIGN_RIGHT|wx.ST_NO_AUTORESIZE )
        self.scroll_label.Bind(wx.EVT_LEFT_DCLICK, self.OnSliderLeftDouble)

        self.st3 = wx.StaticText(self, -1, _("Study mode:"))
        self.cb2 = wx.ComboBox(self, -1, "", style=wx.CB_READONLY)
        self.BuildStudyModeList()

        self.st4 = wx.StaticText(self, -1, _("Allocation note:"))
        self.tc1 = wx.TextCtrl(self, -1, self.student.amsg,
            size=(-1, 80), style=wx.TE_MULTILINE|wx.TE_RICH2)
        if self.student.amsg == tmoglob.joker:
            self.tc1.SetBackgroundColour(tmoglob.color_multi_values)

        wx.CallAfter(self.ChangePriority, None) # set default state

        # sizer
        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.cb1, 0, wx.EXPAND|wx.RIGHT, 0)
        self.Box50.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
            wx.EXPAND|wx.RIGHT|wx.LEFT, 10)
        self.Box50.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box50.Add(self.slider, 1, wx.EXPAND|wx.RIGHT, 2)
        self.Box50.Add(self.scroll_label, 0,
            wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)

        self.Box100 = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)
        self.Box100.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box100.Add(self.Box50, 1, wx.EXPAND)
        self.Box100.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box100.Add(self.cb2, 1, wx.EXPAND)
        self.Box100.AddGrowableCol(1, 0)

        self.Box200 = wx.BoxSizer(wx.VERTICAL)
        self.Box200.Add(self.st4, 0, wx.EXPAND|wx.BOTTOM, 2)
        self.Box200.Add(self.tc1, 1, wx.EXPAND|wx.BOTTOM, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 1, wx.EXPAND|wx.ALL, 2)

        self.SetSizer(self.BoxAll)

    #=========================================================================#

    def BuildStudentModeList(self):
        # build smode buffer
        defaults = tmoglob.student_modes
        self.modes = [k for k in sorted(defaults)]
        if self.student.mode == tmoglob.joker:
            self.modes.insert(0, tmoglob.joker)

        # build item list
        sel = self.modes.index(self.student.mode)
        items = [defaults.get(m, m) or "" for m in self.modes]

        # set combobox items
        self.cb1.Freeze()
        self.cb1.SetItems(items)
        self.cb1.Select(sel)
        self.cb1.Thaw()

    def BuildStudyModeList(self):
        # build smode buffer
        defaults = tmoglob.study_modes
        self.study_modes = [k for k in sorted(defaults)]
        if self.student.smode == tmoglob.joker:
            self.study_modes.insert(0, tmoglob.joker)

        # build item list
        sel = self.study_modes.index(self.student.smode)
        items = [defaults.get(m, m) or "" for m in self.study_modes]

        # set combobox items
        self.cb2.Freeze()
        self.cb2.SetItems(items)
        self.cb2.Select(sel)
        self.cb2.Thaw()

    def ChangePriority(self, event):
        self.scroll_label.SetLabel(get_prio_string(self.slider.GetValue()))

    def OnSliderLeftDouble(self, event):
        self.slider.SetValue(0)
        self.ChangePriority(None)

    def GetValues(self):
        mode = self.modes[self.cb1.GetSelection()]
        smode = self.study_modes[self.cb2.GetSelection()]
        aprio = self.slider.GetValue() * 10
        amsg = self.tc1.GetValue().rstrip()
        return mode, smode, aprio, amsg

if __name__ == "__main__":
    pass






