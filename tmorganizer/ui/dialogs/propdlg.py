#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for listing and editing project properties.
"""

import copy
import re

import wx
import wx.stc as stc
from wx.adv import BitmapComboBox

import aclib.etc

from tmorganizer import conf, imglib
from tmorganizer.utils import basic
from tmorganizer.ui.dialogs import renamedlg
from tmorganizer.ui import categorylist

_lastpage = [0]


class PropertiesDialog(wx.Dialog):
    def __init__(self, parent, properties, page=None,
                 title=_("Edit project properties"),
                 style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER):
        super().__init__(parent, -1, title,
                         (-1, -1), (700, 550), style=style)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.properties = properties
        self.org_properties = copy.deepcopy(properties)
        self.is_modify = False

        # Widgets
        self.nb = wx.Notebook(self, -1, style=wx.NB_MULTILINE)

        self.win1 = General(self.nb, properties)
        self.nb.AddPage(self.win1, _("General"))

        self.win2 = Categories(self.nb, properties)
        self.nb.AddPage(self.win2, _("Categories"))

        self.win3 = Studies(self.nb, properties)
        self.nb.AddPage(self.win3, _("Studies"))

        self.win4 = Notes(self.nb, properties)
        self.nb.AddPage(self.win4, _("Notes"))

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # Sizer
        self.Box2000 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box2000.Add(self.b1, 1, wx.EXPAND | wx.ALL, 5)
        self.Box2000.Add(self.b2, 1, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.nb, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box2000, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        if page is None:
            page = _lastpage[0]
        self.nb.SetSelection(page)
        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    def OnOk(self, event):
        self.win1.ResetGeneral()
        self.win2.ResetCategories()
        self.win3.ResetStudies()
        self.win4.ResetNotes()

        # Set update state
        if not basic.is_equal(self.properties, self.org_properties):
            self.is_modify = True

        self.OnClose(event)

    def OnClose(self, event):
        _lastpage[0] = self.nb.GetSelection()
        conf.opt["dimensions"].save_dim(self)  # save dimension

        if self.is_modify:
            event.SetId(wx.ID_OK)  # enforce modify!
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

#=============================================================================#


class General(wx.Panel):
    def __init__(self, parent, properties):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        stbox1 = wx.StaticBox(self, -1, _("Congregation"))
        self.tc1 = wx.TextCtrl(self, -1,
                               self.properties.get("congregation", ""),
                               size=(300, -1), style=wx.TE_RICH2)

        stbox2 = wx.StaticBox(self, -1, _("Description"))
        self.tc2 = wx.TextCtrl(self, -1,
                               self.properties.get("description", ""),
                               size=(-1, -1),
                               style=wx.TE_MULTILINE | wx.TE_RICH2)

        # Sizer
        self.Box50 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box50.Add(self.tc1, 1, wx.EXPAND | wx.ALL, 0)

        self.Box60 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box60.Add(self.tc2, 1, wx.EXPAND | wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 0, wx.EXPAND | wx.ALL, 5)
        self.BoxAll.Add(self.Box60, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def ResetGeneral(self):
        self.properties["congregation"] = self.tc1.GetValue().strip()
        self.properties["description"] = self.tc2.GetValue()


class Categories(wx.Panel):
    def __init__(self, parent, properties):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        # The modification queue. It allows to handle modifications on the
        # affected objects only if the user applied it at leaving this
        # dialog with 'Ok'.
        self.mod_queue = {0: [], 1: [], 2: []}

        # Widgets
        stbox0 = wx.StaticBox(self)

        self.categorylist = categorylist.CategoryList(self, (380, 200))
        self.categorylist.SetItemStateImages(
            [imglib.pos("box-empty"), imglib.pos("box-check")])
        self.categorylist.Bind(wx.EVT_LIST_ITEM_ACTIVATED,
                                aclib.etc.ffunc(self.RenameItem))

        self.st1 = wx.StaticText(self, -1,
            _("Items in orange color are standard values!"))

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        self.tb1.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new item"))
        self.Bind(wx.EVT_TOOL, self.OnPopupMenu, item)

        bmp = imglib.bmp(r"rename")
        item = self.tb1.AddTool(-1, "", bmp, _("Rename item"))
        self.Bind(wx.EVT_TOOL, aclib.etc.ffunc(self.RenameItem), item)

        self.tb1.AddSeparator()

        bmp = imglib.bmp(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete items"))
        self.Bind(wx.EVT_TOOL, aclib.etc.ffunc(self.DeleteItems), item)

        self.tb1.Realize()
        self.tb1.SetBackgroundColour(
            wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # Sizer
        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.categorylist, 1, wx.EXPAND | wx.ALL, 0)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 20)
        self.Box200.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box200.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box300 = wx.StaticBoxSizer(stbox0, wx.VERTICAL)
        self.Box300.Add(self.Box100, 1, wx.EXPAND | wx.BOTTOM, 5)
        self.Box300.Add(self.Box200, 0, wx.EXPAND | wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box300, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)
        wx.CallAfter(self.UpdateList)

    #==========#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.DeleteItems()
        elif key == wx.WXK_F2:
            self.RenameItem()
        event.Skip()

    def OnPopupMenu(self, event):
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Add student group"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(self.AddStudentGroup), item)

        item = wx.MenuItem(popupmenu, -1, _("Add assignment type"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(self.AddAssignmentType), item)

        item = wx.MenuItem(popupmenu, -1, _("Add assistant type"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(self.AddAssistantType), item)

        button = event.GetEventObject()
        button.PopupMenu(popupmenu, (0, button.GetSize().height))
        popupmenu.Destroy()
        self.Update()
        event.Skip()

    #==========#

    def UpdateList(self):
        datalist = []  # a list of instances CategoryData
        item_id_states = []

        sgroups = self.properties["categories"].sgroups
        atypes = self.properties["categories"].atypes
        asstypes = self.properties["categories"].asstypes
        sections = [
            # Category, title, buffer
            [0, _("Student groups"), sgroups],
            [1, _("Assignment types"), atypes],
            [2, _("Assistant types"), asstypes],
        ]

        # Build data lines
        for category, title, buf in sections:
            # Add title line
            data = categorylist.CategoryData(category, 0, title)
            datalist.append(data)

            # Add value lines
            for value, state in buf.items():
                data = categorylist.CategoryData(category, 1, value)
                datalist.append(data)
                item_id_states.append((len(datalist)-1, state))

            # Add separator line
            data = categorylist.CategoryData(category, 2, "")
            datalist.append(data)

        # Build the list
        self.categorylist.UpdateList(datalist)
        for item_id, state in item_id_states:
            self.categorylist.SetItemImageState(item_id, state)
        self.categorylist.SetFocus()

    def IsListNameExisting(self, category, typ, name):
        names = []
        for item_id, data in self.categorylist.IterData():
            if data.category == category and data.typ == typ:
                if not data.is_std():
                    names.append(data.value)

        if name not in names:
            return False
        msgdlg = wx.MessageDialog(
            self, _("The item exist already!"),
            _("Error"), wx.OK | wx.ICON_ERROR)
        msgdlg.ShowModal()
        return True

    #==========#

    def AddStudentGroup(self):
        dlg = renamedlg.NameDialog(self, _("Add student group"))
        if dlg.ShowModal() == wx.ID_OK:
            self.AddItem(0, name=dlg.GetValue())
        dlg.Destroy()

    def AddAssignmentType(self):
        dlg = renamedlg.NameDialog(self, _("Add assignment type"))
        if dlg.ShowModal() == wx.ID_OK:
            self.AddItem(1, name=dlg.GetValue())
        dlg.Destroy()

    def AddAssistantType(self):
        dlg = renamedlg.NameDialog(self, _("Add assistant type"))
        if dlg.ShowModal() == wx.ID_OK:
            self.AddItem(2, name=dlg.GetValue())
        dlg.Destroy()

    def AddItem(self, category, typ=1, name=""):
        if self.IsListNameExisting(category, typ, name):
            return

        insert_id = 0
        for item_id, data in self.categorylist.IterData():
            if data.category == category:
                if data.typ == 2:
                    insert_id = item_id
                    break

        data = categorylist.CategoryData(category, typ, name)
        self.categorylist.InsertVirtualItem(insert_id, data)
        self.categorylist.SetItemImageState(insert_id, 1)
        self.categorylist.Refresh()

    def RenameItem(self):
        # Do some checks
        sel = self.categorylist.GetSelectionsData()
        if len(sel) != 1:
            return

        data = sel[0]
        category = data.category
        if data.typ in (0, 2):
            if category == 0:
                self.AddStudentGroup()
            elif category == 1:
                self.AddAssignmentType()
            else:
                self.AddAssistantType()
            return
        elif data.is_std():
            return

        # Show dialog
        if category == 0:
            title = _("Rename student group")
        elif category == 1:
            title = _("Rename assignment type")
        else:
            title = _("Rename assistant type")

        oldname = data.value
        dlg = renamedlg.NameDialog(self, title, oldname)
        if dlg.ShowModal() == wx.ID_OK:
            newname = dlg.GetValue()

            # Do rename
            if not self.IsListNameExisting(category, data.typ, newname):
                data.value = newname
                self.categorylist.Refresh()

                # Add modification to the queue
                self.mod_queue[category].append([oldname, newname])

        dlg.Destroy()

    def DeleteItems(self):
        # Collect, separate and check
        item_ids = []
        sgroups = set()
        atypes = set()
        asstypes = set()
        for item_id, data in self.categorylist.GetSelectionsDataTuple():
            if data.typ == 1 and not data.is_std():
                if data.category == 0:
                    sgroups.add(data.value)
                elif data.category == 1:
                    atypes.add(data.value)
                else:
                    asstypes.add(data.value)
                item_ids.append(item_id)

        if not item_ids:
            return

        # Show dialog
        msg = ngettext("Delete item?", "Delete {num} items?", len(item_ids))
        msgdlg = wx.MessageDialog(
            self, msg.format(num=len(item_ids)),
            _("Delete items?"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # Do delete
        self.categorylist.Freeze()
        for item_id in sorted(item_ids, reverse=True):
            self.categorylist.DeleteVirtualItem(item_id)
        self.categorylist.Thaw()
        self.categorylist.Refresh()

        # Add modifications to the queue
        for n, delbuf in enumerate([sgroups, atypes, asstypes]):
            if delbuf:
                self.mod_queue[n].append([delbuf, None])

    def ApplyModifications(self, sgroups, atypes, asstypes):
        # Applying modifications include rename and delete operations from the
        # queue. Only needful delete operations are executed, that means if the
        # name is really exist anymore at this point.

        # Do modify student groups
        for oldvalue, newvalue in self.mod_queue[0]:
            if newvalue == None:
                delvalue = oldvalue.difference(sgroups)
                if delvalue:
                    for student in conf.p.students:
                        student.groups.difference_update(delvalue)
            else:
                for student in conf.p.students:
                    if oldvalue in student.groups:
                        student.groups.remove(oldvalue)
                        student.groups.add(newvalue)

        # Do modify assignment types
        for oldvalue, newvalue in self.mod_queue[1]:
            if newvalue == None:
                delvalue = oldvalue.difference(atypes)
                if delvalue:
                    for node in conf.p.meetings.sorted(True):
                        if node.typ in delvalue:
                            node.typ = 0
                    for node in conf.p.mmodels.iter_all():
                        if node.typ in delvalue:
                            node.typ = 0
            else:
                for node in conf.p.meetings.sorted(True):
                    if node.typ == oldvalue:
                        node.typ = newvalue
                for node in conf.p.mmodels.iter_all():
                    if node.typ == oldvalue:
                        node.typ = newvalue

        # Do modify assistant types
        for oldvalue, newvalue in self.mod_queue[2]:
            if newvalue == None:
                delvalue = oldvalue.difference(asstypes)
                if delvalue:
                    for node in conf.p.meetings.sorted(True):
                        for a in node.assistants:
                            if node.assistants[a] in delvalue:
                                node.assistants[a] = 0
                    for node in conf.p.mmodels.iter_all():
                        for a in node.assistants:
                            if node.assistants[a] in delvalue:
                                node.assistants[a] = 0
            else:
                for node in conf.p.meetings.sorted(True):
                    for a in node.assistants:
                        if node.assistants[a] == oldvalue:
                            node.assistants[a] = newvalue
                for node in conf.p.mmodels.iter_all():
                    for a in node.assistants:
                        if node.assistants[a] == oldvalue:
                            node.assistants[a] = newvalue

    def ResetCategories(self):
        sgroups = {}
        atypes = {}
        asstypes = {}
        for item_id, data in self.categorylist.IterData():
            if data.typ != 1:
                continue
            if data.category == 0:
                buf = sgroups
            elif data.category == 1:
                buf = atypes
            else:
                buf = asstypes
            state = bool(self.categorylist.GetItemImageState(item_id))
            buf[data.value] = state

        self.properties["categories"].sgroups = sgroups
        self.properties["categories"].atypes = atypes
        self.properties["categories"].asstypes = asstypes
        self.ApplyModifications(sgroups, atypes, asstypes)


class Studies(wx.Panel):
    def __init__(self, parent, properties):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        # Working buffers
        self.cursel = 0
        self.active_study_src = conf.opt["props/activeStudySrc"]
        self.studies = copy.deepcopy(self.properties["studies"])

        #
        stbox0 = wx.StaticBox(self)

        self.cb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.cb1.Bind(wx.EVT_COMBOBOX, self.OnComboBox1)

        self.cbox1 = wx.CheckBox(self, -1, _("Active"))
        self.cbox1.Bind(wx.EVT_CHECKBOX, self.OnCheckBox1)

        self.tview = stc.StyledTextCtrl(self,)
        self.tview.SetUseHorizontalScrollBar(False)
        self.tview.SetMarginType(1, stc.STC_MARGIN_NUMBER)
        self.tview.SetFont(basic.get_font())
        self.tview.SetFocus()

        self.st1 = wx.StaticText(self, -1,
            _("Define one study per line!"))

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        self.tb1.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"trim")
        item = self.tb1.AddTool(-1, "", bmp,
                                _("Tidy up and trim pasted studies"))
        self.Bind(wx.EVT_TOOL, self.TrimStudies, item)

        self.tb1.Realize()
        self.tb1.SetBackgroundColour(
            wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))

        # Sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.cb1, 1, wx.EXPAND | wx.RIGHT, 5)
        self.Box10.Add(self.cbox1, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box20 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box20.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 25)
        self.Box20.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box50 = wx.StaticBoxSizer(stbox0, wx.VERTICAL)
        self.Box50.Add(self.Box10, 0, wx.EXPAND | wx.BOTTOM, 5)
        self.Box50.Add(self.tview, 1, wx.EXPAND | wx.BOTTOM, 5)
        self.Box50.Add(self.Box20, 0, wx.EXPAND)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

        # Do apply initial states
        self.FillComboBox1()
        self.LoadStudies(self.cursel)

    def OnComboBox1(self, event):
        cursel = self.cursel
        newsel = self.cb1.GetSelection()
        self.cursel = newsel

        self.SaveStudies(cursel)
        self.LoadStudies(newsel)

        study_src = conf.STUDY_SOURCES_LIST[newsel]
        state = bool(self.active_study_src == study_src)
        self.cbox1.SetValue(state)

        event.Skip()

    def OnCheckBox1(self, event):
        state = (event.IsChecked() and
                 conf.STUDY_SOURCES_LIST[self.cursel] or "")
        self.active_study_src = state
        event.Skip()

    def LoadStudies(self, selindex):
        study_src = conf.STUDY_SOURCES_LIST[selindex]
        linebuf = self.studies[study_src]
        self.tview.SetValue("\n".join(linebuf))

    def SaveStudies(self, selindex):
        study_src = conf.STUDY_SOURCES_LIST[selindex]
        linebuf = self.studies[study_src]
        linebuf.clear()
        for line in self.tview.GetValue().splitlines():
            linebuf.append(line)

    def FillComboBox1(self):
        bmp = imglib.bmp("study-src")
        self.cb1.Freeze()
        self.cb1.Clear()
        study_sources = conf.STUDY_SOURCES_LIST
        for study_src in study_sources:
            self.cb1.Append(conf.STUDY_SOURCES[study_src][1], bmp)
        try:
            self.cursel = study_sources.index(self.active_study_src)
            self.cbox1.SetValue(True)
        except ValueError:
            self.cursel = 0
        self.cb1.SetSelection(self.cursel)
        self.cb1.Thaw()

    def TrimStudies(self, event):
        lines = []
        for line in self.tview.GetValue().splitlines():
            line = line.strip()
            while line:
                if not line[0].isalpha():
                    line = line[1:]
                else:
                    break
            if line:
                line = re.sub(r"\s+", " ", line)
                lines.append(line)
        self.tview.SetValue("\n".join(lines))

    def ResetStudies(self):
        self.SaveStudies(self.cursel)
        self.properties["studies"].update(self.studies)
        conf.opt["props/activeStudySrc"] = self.active_study_src


class Notes(wx.Panel):
    def __init__(self, parent, properties):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        stbox0 = wx.StaticBox(self)

        self.tc1 = wx.TextCtrl(
            self, -1, self.properties.get("notes", ""), size=(-1, -1),
            style=wx.TE_MULTILINE | wx.HSCROLL | wx.TE_RICH2)

        self.cb1 = wx.CheckBox(
            self, -1, _("Show existing notes always when the project opens"))
        self.cb1.SetValue(conf.opt["props/showNotesAtOpen"])

        # Sizer
        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.tc1, 1, wx.EXPAND | wx.BOTTOM, 5)
        self.Box50.Add(self.cb1, 0, wx.EXPAND)

        self.Box100 = wx.StaticBoxSizer(stbox0, wx.VERTICAL)
        self.Box100.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def ResetNotes(self):
        self.properties["notes"] = self.tc1.GetValue()
        conf.opt["props/showNotesAtOpen"] = self.cb1.GetValue()
