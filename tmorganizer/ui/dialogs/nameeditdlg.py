#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog to select student and assistants.
"""

import wx
import wx.lib.scrolledpanel as scrollPanel
from wx.adv import BitmapComboBox

import aclib.etc

from tmorganizer import conf, imglib
from tmorganizer.core import units, agents
from tmorganizer.utils import basic
from tmorganizer.ui import baselist

COLUMNS = (
    baselist.Column(_("Name"), 150, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.s.get_name_str(),
                    sorter=lambda d: d.s.get_name_str(),
                    ),
    baselist.Column(_("Last assignment"), 90, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.n.get_dt_str(conf.DATE_FORM_STD),
                    sorter=[lambda d:d.last_alloc,
                            lambda d:d.last_common_alloc],
                    ),
    baselist.Column(_("Last common assignment"), 90, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.get_last_common_alloc_str(),
                    sorter=[lambda d:d.last_common_alloc,
                            lambda d:d.last_alloc],
                    ),
    baselist.Column(_("Number of common assignments"), 30, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: str(d.common_alloc or ""),
                    sorter=lambda d: d.common_alloc,
                    ),
    baselist.Column(_("Group"), 30, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.s.get_groups_str(),
                    sorter=lambda d: d.s.get_groups_str(),
                    image=imglib.pos("group"),
                    ),
    baselist.Column(_("Allocation note"), 30, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.s.amsg,
                    sorter=lambda d: d.s.amsg,
                    image=imglib.pos("alloc-hint"),
                    ),
    baselist.Column(_("Comment"), 30, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.s.comment,
                    sorter=lambda d: d.s.comment,
                    image=imglib.pos("comment"),
                    ),
)

#=============================================================================#


class NamesList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS, size=(430, 200))

        self.SetAutoResizeColumns(0)
        self.SetSortState(0, reverse=False)

    #==========#

    def OnGetItemImage(self, item_id):
        data = self.GetDataFromIndex(item_id)
        return data.s.get_gui_img()

    def OnGetItemAttr(self, item_id):
        data = self.GetDataFromIndex(item_id)
        color = data.s.get_fgcolor()
        return self.GetItemAttr(item_id, fgcolor=color)


class NameEditPanel(wx.Panel):
    def __init__(self, parent, node):
        super().__init__(parent, -1)

        # Set variables
        self.parent = parent
        self.node = node  # Can be modified inside this class!
        self.diff_assistants = (conf.JOKER, "") in self.node.assistants

        # Filled later
        self.asstypes = {}

        # Create widgets
        self.spanel = scrollPanel.ScrolledPanel(self, -1, size=(300, 200))

        stbox1 = wx.StaticBox(self.spanel, -1, _("Student"))
        stbox1.SetForegroundColour(conf.FG_COLOR_TITLE)
        self.box1 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.AddStudentLine()

        stbox2 = wx.StaticBox(self.spanel, -1, _("Assistants (Name/Type)"))
        stbox2.SetForegroundColour(conf.FG_COLOR_TITLE)
        self.box2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.assistant_lines = []
        self.UpdateAssistantLines(upd_layout=False)

        self.box3 = wx.BoxSizer(wx.VERTICAL)
        self.box3.Add(self.box1, 0, wx.EXPAND | wx.BOTTOM, 10)
        self.box3.Add(self.box2, 1, wx.EXPAND | wx.BOTTOM, 0)

        # Add fields to scrolled panel
        self.spanel.SetSizer(self.box3)
        self.spanel.SetAutoLayout(1)
        self.spanel.SetupScrolling()

        # sizer
        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.spanel, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(self.BoxAll)

    #==========#

    def OnComboBox(self, event, num):
        combobox = event.GetEventObject()
        names = self.GetNameList()
        assistant = names[num]
        asstyp = self.asstypes[num][combobox.GetSelection()]
        self.node.assistants[assistant] = asstyp
        event.Skip()

    def OnPopupMenu(self, event, num):
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(self.EditName, num), item)

        item = wx.MenuItem(popupmenu, -1, _("Remove"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(self.RemoveName, num), item)

        popupmenu.AppendSeparator()
        submenu = wx.Menu()
        for n, name in enumerate(self.GetNameList()):
            if n != num:
                namestr = basic.joinname(name)
                if not namestr:
                    if n == 0:
                        namestr = _("Student")
                    elif num == 0:
                        namestr = _("{num}. Assistant").format(num=n)
                    else:
                        continue
                item = wx.MenuItem(submenu, -1, namestr)
                submenu.Append(item)
                self.Bind(wx.EVT_MENU, aclib.etc.ffunc(self.SwapNames,
                                                       num, n), item)

        item = wx.MenuItem(popupmenu, -1, _("Swap with"), subMenu=submenu)
        popupmenu.Append(item)

        button = event.GetEventObject()
        button.PopupMenu(popupmenu, (0, button.GetSize().height))
        popupmenu.Destroy()
        self.Update()
        event.Skip()

    #==========#

    def BuildAssTypeList(self, curtyp, cbox, num):
        # Build atype buffer
        defaults = conf.ASSISTANT_TYPES
        projecttypes = conf.p.properties["categories"].asstypes
        self.asstypes[num] = [0] + [k for k, v in projecttypes.items() if v]
        if curtyp not in self.asstypes[num]:
            self.asstypes[num].append(curtyp)

        # Build item list
        sel = self.asstypes[num].index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.asstypes[num]]

        # Set combobox items
        bmp = imglib.bmp(r"asstype")
        basic.SetComboBoxItems(cbox, items, sel, bmp)

    def AddStudentLine(self):
        self.tc1 = wx.TextCtrl(self.spanel, -1, self.node.get_name_str(),
                               style=wx.TE_RICH2 | wx.TE_READONLY)
        if self.node.name[0] == conf.JOKER:
            self.tc1.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        bmp = imglib.bmp(r"student")
        self.butedit = wx.Button(self.spanel, -1, style=wx.BU_EXACTFIT)
        self.butedit.SetToolTip(_("Select name"))
        self.butedit.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, aclib.etc.ffunc(self.EditName, 0), self.butedit)

        self.butmenu = wx.Button(self.spanel, -1, style=wx.BU_EXACTFIT)
        self.butmenu.SetToolTip(_("Other operations"))
        self.butmenu.SetBitmap(conf.ARROW_DN_IMG.GetBitmap())
        self.Bind(wx.EVT_BUTTON, aclib.etc.rfunc(self.OnPopupMenu, 0),
                  self.butmenu)

        self.box1.Add(self.tc1, 1, wx.EXPAND | wx.RIGHT, 2)
        self.box1.Add(self.butedit, 0, wx.EXPAND | wx.RIGHT, 0)
        self.box1.Add(self.butmenu, 0, wx.EXPAND | wx.RIGHT, 0)

    def AddAssistantLine(self, name=("", "")):
        namestr = basic.joinname(name)
        asstyp = self.node.assistants.get(name, 0)
        num = len(self.assistant_lines) + 1

        tc1 = wx.TextCtrl(self.spanel, -1, namestr,
                          style=wx.TE_RICH2 | wx.TE_READONLY)
        if self.diff_assistants:
            tc1.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        cb1 = BitmapComboBox(self.spanel, -1, "",  style=wx.CB_READONLY)
        cb1.Bind(wx.EVT_COMBOBOX, aclib.etc.rfunc(self.OnComboBox, num))
        self.BuildAssTypeList(asstyp, cb1, num)

        bmp = imglib.bmp(r"assistant")
        butedit = wx.Button(self.spanel, -1, style=wx.BU_EXACTFIT)
        butedit.SetToolTip(_("Select name"))
        butedit.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, aclib.etc.ffunc(self.EditName, num),
                  butedit)

        butmenu = wx.Button(self.spanel, -1, style=wx.BU_EXACTFIT)
        butmenu.SetToolTip(_("Other operations"))
        butmenu.SetBitmap(conf.ARROW_DN_IMG.GetBitmap())
        self.Bind(wx.EVT_BUTTON, aclib.etc.rfunc(self.OnPopupMenu, num),
                  butmenu)

        linebox = wx.BoxSizer(wx.HORIZONTAL)
        linebox.Add(tc1, 1, wx.EXPAND | wx.RIGHT, 2)
        linebox.Add(cb1, 1, wx.EXPAND | wx.RIGHT, 2)
        linebox.Add(butedit, 0, wx.EXPAND | wx.RIGHT, 0)
        linebox.Add(butmenu, 0, wx.EXPAND | wx.RIGHT, 0)

        line = [tc1, cb1, butedit, butmenu]
        self.assistant_lines.append(line)

        self.box2.Add(linebox, 0, wx.EXPAND | wx.BOTTOM, 2)

    def UpdateAssistantLines(self, upd_layout=True):
        self.Freeze()
        self.box2.Clear(True)
        self.assistant_lines.clear()

        # Add empty assistant at the end and rebuild lines
        self.node.assistants.pop(("", ""), None)
        self.node.assistants[("", "")] = 0
        for name in self.node.assistants:
            self.AddAssistantLine(name)
        if upd_layout:
            self.Layout()
        self.Thaw()

    def GetNameList(self):
        names = [self.node.name]
        names.extend(self.node.assistants.keys())
        return names

    #==========#

    def RemoveName(self, num):
        if num == 0:
            self.node.name = ("", "")
            self.tc1.SetValue("")
        else:
            names = self.GetNameList()
            lastname = names[num]
            if num < len(names)-1:
                self.node.assistants.pop(lastname)
                self.UpdateAssistantLines()

    def EditName(self, num):
        if num == 0:
            node = None
            name = self.node.name
            title = _("Select student")
        else:
            node = self.node
            name = self.GetNameList()[num]
            namestr = self.node.get_name_str()
            if namestr:
                title = _("Select assistant to {name}").format(name=namestr)
            else:
                title = _("Select assistant")

        students = list(conf.p.students)
        if not conf.p.students.has(name):
            students.append(units.Student(name))

        dlg = NameChoiceDialog(self, students, node)
        dlg.SetTitle(title)
        dlg.SelectNames([name])
        if dlg.ShowModal() == wx.ID_OK:
            selnames = dlg.GetSelectedNames()
            newname = selnames and selnames[0] or ("", "")
            student = units.get_student2node(newname)
            if name == newname:
                pass
            elif student.get_absence(self.node.get_dt()):
                msg = _("Student is not available at this date!")
                dlg = wx.MessageDialog(
                    self, msg, _("Information"), wx.OK | wx.ICON_WARNING)
                dlg.ShowModal()
            elif num == 0:
                self.node.name = newname
                self.tc1.SetValue(basic.joinname(newname))
            elif newname not in self.node.assistants:
                self.node.replace_assistant(name, newname)
                self.node.assistants[newname] = 1
                self.UpdateAssistantLines()

        dlg.Destroy()

    def SwapNames(self, num1, num2):
        names = self.GetNameList()
        if num1 == num2:
            return
        elif num1 == 0:
            self.node.name = names[num2]
            self.tc1.SetValue(self.node.get_name_str())
            self.node.replace_assistant(names[num2], names[num1])
        elif num2 == 0:
            self.node.name = names[num1]
            self.tc1.SetValue(self.node.get_name_str())
            self.node.replace_assistant(names[num1], names[num2])
        else:
            self.node.swap_assistants(names[num1], names[num2])

        self.UpdateAssistantLines()


class NameEditDialog(wx.Dialog):
    def __init__(self, parent, node):
        super().__init__(parent, -1, "", (-1, -1), (450, 400),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        #
        self.parent = parent
        self.node = node.get_deepcopy()  # working copy

        # Set title
        self.SetTitle(_("Edit participants"))

        #
        self.namepanel = NameEditPanel(self, self.node)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.buttonOk, 0, wx.EXPAND | wx.ALL, 5)
        self.Box100.Add(self.buttonClose, 0, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.namepanel, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    #==========#

    def GetName(self):
        return self.node.name

    def GetAssistants(self):
        self.node.assistants.pop(("", ""), None)  # remove empty one
        return self.node.assistants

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


class NameChoiceDialog(wx.Dialog):
    def __init__(self, parent, students, node=None, hide_archived=True):
        super().__init__(parent, -1, "", (-1, -1), (450, 400),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Set title
        self.SetTitle(_("Select names"))

        # Set variables
        self.parent = parent
        self.students = [units.Student()]  # allow empty
        if hide_archived:
            self.students.extend(s for s in students if not s.is_archived())
        else:
            self.students.extend(students)
        self.node = node

        #
        stbox1 = wx.StaticBox(self)
        self.namelist = NamesList(self)
        self.namelist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.OnOk)
        self.namelist.Bind(wx.EVT_LIST_CACHE_HINT, self.OnCacheChanged)

        self.st1 = wx.StaticText(self, -1, "", size=(-1, -1),
                                 style=wx.ALIGN_LEFT | wx.ST_ELLIPSIZE_END)

        bmp = imglib.bmp(r"delete")
        self.butdel = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel.SetToolTip(_("Remove selection"))
        self.butdel.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.ClearNames, self.butdel)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 30)
        self.Box50.Add(self.butdel, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        self.Box100 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box100.Add(self.namelist, 1, wx.EXPAND | wx.ALL, 0)
        self.Box100.Add(self.Box50, 0, wx.EXPAND | wx.TOP, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 0, wx.EXPAND | wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 0, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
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
        self.UpdateList()

    #==========#

    def OnCacheChanged(self, event):
        selcount = self.namelist.GetSelectedItemCount()
        if not selcount:
            info = _("No names selected")
        else:
            names = "; ".join(a.s.get_name_str()
                                   for a in self.namelist.GetSelectionsData())
            info = ngettext(
                "Name: {names}",
                "{num} names: {names}",
                selcount).format(num=selcount, names=names)

        self.st1.SetLabel(info)
        event.Skip()

    def ClearNames(self, event):
        self.namelist.SelectAll(False)
        self.namelist.SetFocus()

    def SelectNames(self, names):
        names = [basic.joinname(a) for a in names]
        self.namelist.SelectNames(*names)
        self.namelist.EnsureSelectionVisible()
        self.namelist.SetFocus()

    def UpdateList(self):
        meetings = conf.p.meetings
        selnames = self.namelist.GetSelectionsNames()

        # Build allocation agents
        allocators = []
        for student in sorted(self.students):
            if not student.has_name():
                continue
            nodes = meetings.get_nodes2name(student.name)
            node = nodes and nodes[-1] or None

            allocator = agents.Allocator(student, node)
            if self.node:
                allocator.detect_common_alloc(self.node.name, meetings)
            allocators.append(allocator)

        self.namelist.UpdateList(allocators)
        self.namelist.SelectNames(*selnames)
        self.namelist.EnsureSelectionVisible()

    #==========#

    def GetSelectedStudents(self):
        return [a.s for a in self.namelist.GetSelectionsData()]

    def GetSelectedNames(self):
        return [a.s.name for a in self.namelist.GetSelectionsData()]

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
