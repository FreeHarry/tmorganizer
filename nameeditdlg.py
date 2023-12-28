# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        nameeditdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog to select student and assistants.

"""

import wx
from wx.adv import BitmapComboBox

import tmoimg
import tmodata
import tmoglob
import baselist

_columns = (
    # label, width, alignment, getter, sorter
    baselist.Column(_("Assistant"), 150, 0,
        lambda a:a.s.get_name_str(),
        lambda a:a.s.get_name_str()),
    baselist.Column(_("Last assignment"), 90, wx.LIST_FORMAT_CENTRE,
        lambda a:a.n.get_dt_str(tmoglob.date_form_std),
        lambda a:a.last_alloc,
        sorter2=lambda a:a.last_common_alloc),  # secondary sorter,
    baselist.Column(_("Last common assignment"), 90, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_last_common_alloc_str(),
        lambda a:a.last_common_alloc,
        sorter2=lambda a:a.last_alloc),  # secondary sorter,
    baselist.Column(_("Number of common assignments"), 35, wx.LIST_FORMAT_CENTRE,
        lambda a:str(a.common_alloc or ""),
        lambda a:a.common_alloc),
    baselist.Column(_("Group"), -1, 0,
        lambda a:a.s.get_groups_str(),
        lambda a:a.s.get_groups_str()),
    baselist.Column(_("Allocation note"), 30, wx.LIST_FORMAT_CENTRE,
        lambda a:a.s.amsg,
        lambda a:a.s.amsg,
        image="alloc-hint"),
    baselist.Column(_("Comment"), 30, wx.LIST_FORMAT_CENTRE,
        lambda a:a.s.comment,
        lambda a:a.s.comment,
        image="comment"),
    )

#=============================================================================#

class AssistantList(baselist.BaseListSorted):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            size=(430, 200))

        self.setResizeColumn(1)
        self.SetSortState(0, 1)

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        return data.s.get_gui_img()

    def OnGetItemAttr(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        color = data.s.get_textcolor()
        return self.GetItemAttr(item_id, color)


class NameEditDialog(wx.Dialog):
    def __init__(self, parent, node, students, edit_name=True,
         edit_assistant=True, hide_archived=True):
        super().__init__(parent, -1, "", (-1, -1), (450, 400),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # set title
        self.SetTitle(_("Edit names"))

        # set variables
        self.parent = parent
        self.node = node
        self.students = [tmodata.Student()] # allow empty
        if hide_archived:
            self.students += [s for s in students if not s.is_archived()]
        else:
            self.students += list(students)

        # ensure node assistants are in student list
        for name in self.node.assistants.union([self.node.name]):
            if max(name):
                student = tmodata.Student(name)
                if student not in self.students:
                    if student in students:
                        self.students.append(students.get(student.get_id()))
                    else:
                        self.students.append(student)
        self.students = sorted(self.students)

        # create widgets
        stbox1 = wx.StaticBox(self, -1, _("Student name"))
        self.cb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.cb1.Bind(wx.EVT_COMBOBOX, self.OnComboBox1)
        self.FillComboBox()
        self.cb1.Enable(edit_name)

        bmp = tmoimg.bmp(r"delete")
        self.butdel1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel1.SetToolTip(_("Remove selection"))
        self.butdel1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.ClearName, self.butdel1)

        stbox2 = wx.StaticBox(self, -1, _("Assistants"))
        self.asslist = AssistantList(self)
        self.asslist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.OnOk)
        self.asslist.Enable(edit_assistant)
        self.asslist.Bind(wx.EVT_LIST_CACHE_HINT, self.OnCacheChanged)

        self.st1 = wx.StaticText(self, -1, "", size=(-1, -1),
            style=wx.ALIGN_LEFT|wx.ST_ELLIPSIZE_END)

        bmp = tmoimg.bmp(r"delete")
        self.butdel2 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel2.SetToolTip(_("Remove selection"))
        self.butdel2.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.ClearAssistants, self.butdel2)

        bmp = tmoimg.bmp(r"switch-student")
        self.butswap = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butswap.SetToolTip(_("Swap name and assistant"))
        self.butswap.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.SwapNames, self.butswap)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box50 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box50.Add(self.cb1, 1, wx.EXPAND|wx.ALL, 0)
        self.Box50.Add(self.butdel1, 0, wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)

        self.Box60 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box60.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 30)
        self.Box60.Add(self.butdel2, 0, wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)

        self.Box100 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box100.Add(self.asslist, 1, wx.EXPAND|wx.ALL, 0)
        self.Box100.Add(self.Box60, 0, wx.EXPAND|wx.TOP, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.butswap, 0, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(self.buttonOk, 0, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 0, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # update list
        self.UpdateList()
        self.SelectAssistants()
        self.cb1.SetFocus()  # set focus because of clarity!

    #=========================================================================#

    def OnCacheChanged(self, event):
        selcount = self.asslist.GetSelectedItemCount()
        if not selcount:
            info = _("No assistants selected")
        else:
            assistants = "; ".join(a.s.get_name_str()
                for a in self.asslist.GetSelectionsData())
            info = ngettext(
                "Assistant: {names}",
                "{num} assistants: {names}",
                selcount).format(num=selcount, names=assistants)

        self.st1.SetLabel(info)
        event.Skip()

    def OnComboBox1(self, event):
        self.UpdateList()
        event.Skip()

    def FillComboBox(self):
        sel = 0
        curname = self.node.get_name_str()

        self.cb1.Freeze()
        for i, s in enumerate(self.students):
            name = s.get_name_str()
            bmp = s.get_gui_img(tmoimg.bmp)
            if name == curname:
                sel = i
            self.cb1.Append(name, bmp)

        self.cb1.Select(sel)
        self.cb1.Thaw()

    def ClearName(self, event):
        self.cb1.SetSelection(0)
        self.asslist.SetFocus()

    def ClearAssistants(self, event):
        self.asslist.SetSelectAll(False)
        self.asslist.SetFocus()

    def SwapNames(self, event):
        name = self.cb1.GetStringSelection()
        assistants = self.asslist.GetSelectionsText()

        # do swapping
        newname = ""
        newassistants = [name]
        if assistants:
            if len(assistants) > 1:
                dlg = ChoiceNameDialog(self, assistants)
                if dlg.ShowModal() != wx.ID_OK:
                    return
                sel = dlg.GetSelection()
                newname = assistants[sel]
                newassistants = assistants
                newassistants[sel] = name
            else:
                newname = assistants[0]

        # update selections
        self.cb1.SetStringSelection(newname)
        self.asslist.Select2Text(*newassistants)
        self.asslist.SetFocus()

    def SelectAssistants(self):
        names = [tmoglob.joinname(a) for a in sorted(self.node.assistants)]
        self.asslist.Select2Text(*names)
        self.asslist.SetFocus()

    def UpdateList(self):
        curstudent = self.students[self.cb1.GetSelection()]
        meetings = tmoglob.p.meetings
        selnames = self.asslist.GetSelectionsText()

        # build allocation agents
        aagents = []
        for student in self.students:
            if not student.has_name():
                continue
            nodes = meetings.get_nodes2name(student.name)
            node = nodes and nodes[-1] or None

            aagent = tmodata.AllocationAgent(student, node)
            aagent.detect_common_alloc(curstudent.name, meetings)
            aagents.append(aagent)

        self.asslist.UpdateList(aagents)
        self.asslist.Select2Text(*selnames)
        self.asslist.SetFocus()

    #=========================================================================#

    def GetSelectedName(self):
        sel = self.cb1.GetSelection()
        return self.students[sel].name

    def GetSelectedAssistants(self):
        return set([a.s.name for a in self.asslist.GetSelectionsData()])

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        # save last pos, size
        tmoglob.opt["dimensions"].save_dim(self)

        # close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()


class ChoiceNameDialog(wx.Dialog):
    def __init__(self, parent, names):
        super().__init__(parent, -1, "",
            (-1, -1), (-1, -1), style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # set title
        self.SetTitle(_("Swap names"))

        # variables
        self.parent = parent
        self.names = names

        # gui
        stbox1 = wx.StaticBox(self, -1,
            _("Choose the assistant you want to swap"))
        self.cb1 = wx.ComboBox(self, -1, names[0], choices=names,
            size=(300, -1), style=wx.CB_READONLY)
        self.cb1.SetSelection(0)

        # events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # sizer
        self.Box100 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box100.Add(self.cb1, 1, wx.EXPAND|wx.ALL, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.Box100, 0, wx.EXPAND|wx.TOP, 5)

        self.Box500 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box500.Add(self.b1, 1, wx.EXPAND|wx.ALL, 5)
        self.Box500.Add(self.b2, 1, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box500, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()
        self.SetMinSize(self.GetBestSize())

    #=========================================================================#

    def GetSelection(self):
        return self.cb1.GetSelection()

    def OnOk(self, event):
        self.OnClose(event)

    def OnClose(self, event):
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

if __name__ == '__main__' :
    pass











