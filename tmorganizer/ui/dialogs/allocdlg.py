#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows the allocation dialog that is shown during drag-and-drop operation.
"""

import copy

import wx
from wx.adv import BitmapComboBox

import aclib.ui.scrollmsgdialog

from tmorganizer import conf, imglib
from tmorganizer.core import units
from tmorganizer.utils import basic
from tmorganizer.ui.dialogs import nameeditdlg, studyeditdlg, conflictdlg

#=============================================================================#

# Multi-Allocate mode button ID's
ID_NEXT = wx.NewId()
ID_PREVIOUS = wx.NewId()
ID_OK_NEXT = wx.NewId()
ID_OK_PREVIOUS = wx.NewId()
ID_AUTO = wx.NewId()


class AllocDialog(wx.Dialog):
    def __init__(self, parent, multimode=False):
        super().__init__(
            parent, -1, "", (-1, -1), (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Title will be set/update later
        # variables
        self.parent = parent
        self.multimode = multimode

        # They are filled later; see InitWorkMode
        self.node = None
        self.orgnode = None
        self.student = None

        #
        stbox1 = wx.StaticBox(self, -1, _("Assignment"))
        self.st1 = wx.StaticText(self, -1, "", size=(-1, 32),
                                 style=wx.ALIGN_LEFT | wx.ST_ELLIPSIZE_MIDDLE)
        self.st1.SetForegroundColour(conf.FG_COLOR_TITLE)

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

        bmp = imglib.bmp(r"group-edit")
        self.but_names = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_names.SetToolTip(_("Edit names"))
        self.but_names.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditNames, self.but_names)

        stbox3 = wx.StaticBox(self, -1, _("Study"))
        self.tc1 = wx.TextCtrl(
            self, -1, "", style=wx.TE_RICH2 | wx.TE_READONLY)

        bmp = imglib.bmp(r"study-edit")
        self.but_study = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_study.SetToolTip(_("Edit study"))
        self.but_study.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditStudy, self.but_study)

        stbox4 = wx.StaticBox(self, -1, _("Allocation note"))
        self.tc2 = wx.TextCtrl(self, -1, "", size=(-1, 60),
                               style=wx.TE_MULTILINE | wx.TE_RICH2)
        self.tc2.SetForegroundColour(conf.FG_COLOR_IMPORTANT)
        self.tc2.SetToolTip(
            _("This field is not only for information. You "
              "can also modify the note for the next allocation if you want."))

        # Action buttons and events
        if self.multimode:
            self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
            self.tb1.SetToolBitmapSize((16, 16))

            bmp = imglib.bmp(r"state-information")
            item = self.tb1.AddTool(-1, "", bmp,
                _("Show information and control options"),
                kind=wx.ITEM_DROPDOWN)
            self.Bind(wx.EVT_TOOL, self.ShowMultiAllocateInfo, item)
            self.Bind(wx.EVT_TOOL_DROPDOWN, self.OnControlMenu, item)

            self.tb1.AddSeparator()

            bmp = imglib.bmp(r"prev-job")
            item = self.tb1.AddTool(
                ID_PREVIOUS, "", bmp, _("Go to previous assignment"))
            self.Bind(wx.EVT_TOOL, self.OnOk, item)

            bmp = imglib.bmp(r"add-and-prev-job")
            item = self.tb1.AddTool(
                ID_OK_PREVIOUS, "", bmp,
                _("Allocate and go to previous assignment"))
            self.Bind(wx.EVT_TOOL, self.OnOk, item)

            self.tb1.AddSeparator()

            bmp = imglib.bmp(r"automatic")
            item = self.tb1.AddTool(
                ID_AUTO, "", bmp, _("Automatic mode - allocate all at once"))
            self.Bind(wx.EVT_TOOL, self.OnOk, item)

            self.tb1.AddSeparator()

            bmp = imglib.bmp(r"add-and-next-job")
            item = self.tb1.AddTool(
                ID_OK_NEXT, "", bmp, _("Allocate and go to next assignment"))
            self.Bind(wx.EVT_TOOL, self.OnOk, item)

            bmp = imglib.bmp(r"next-job")
            item = self.tb1.AddTool(
                ID_NEXT, "", bmp, _("Go to next assignment"))
            self.Bind(wx.EVT_TOOL, self.OnOk, item)

            self.tb1.Realize()
        else:
            self.b_ok = wx.Button(self, wx.ID_OK, _("Ok"))
            self.Bind(wx.EVT_BUTTON, self.OnOk, self.b_ok)

        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.b_cancel = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b_cancel)

        # Sizer
        self.Box50 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box50.Add(self.st1, 1, wx.EXPAND | wx.RIGHT, 2)

        self.Box100 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box100.Add(self.cb1, 1, wx.EXPAND | wx.RIGHT, 2)
        self.Box100.Add(self.cb2, 1, wx.EXPAND | wx.RIGHT, 7)
        self.Box100.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box100.Add(self.but_names, 0,
                        wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.Box200 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        self.Box200.Add(self.tc1, 1, wx.EXPAND | wx.RIGHT, 2)
        self.Box200.Add(self.but_study, 0,
                        wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.Box300 = wx.StaticBoxSizer(stbox4, wx.VERTICAL)
        self.Box300.Add(self.tc2, 1, wx.EXPAND | wx.ALL, 0)


        self.Box400 = wx.BoxSizer(wx.HORIZONTAL)
        if self.multimode:
            self.Box400.Add(self.tb1, 1, wx.EXPAND | wx.ALL, 5)
        else:
            self.Box400.Add(self.b_ok, 0, wx.ALIGN_RIGHT | wx.ALL, 5)
        self.Box400.Add(self.b_cancel, 0, wx.ALIGN_RIGHT | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box300, 1, wx.EXPAND | wx.ALL, 2)
        if self.multimode:
            self.BoxAll.Add(self.Box400, 0, wx.EXPAND | wx.ALL, 2)
        else:
            self.BoxAll.Add(self.Box400, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.EnableWorkMode(False)
        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    #==========#

    def OnComboBox1(self, event=None):
        sel = self.cb1.GetSelection()
        self.node.typ = self.atypes[sel]
        name = self.node.name
        if not max(name) or not self.is_drag2jnode:
            self.tc1.Enable(False)
            self.but_study.Enable(False)
        else:
            self.tc1.Enable(True)
            self.but_study.Enable(True)

            # Try to find/update next study
            if event:
                self.UpdateGui()

        event and event.Skip()

    def OnComboBox2(self, event=None):
        sel = self.cb2.GetSelection()

        # Correct names
        self.node.name = self.amodes[sel][1]
        self.node.assistants = self.amodes[sel][2]

        # Update the gui
        self.UpdateGui()

        event and event.Skip()

    def OnControlMenu(self, event):
        popupmenu = wx.Menu()

        def switch_mode(mode):
            conf.opt["adlg/warnMode"] = mode

        item = wx.MenuItem(popupmenu, -1, _("Ignore warnings"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(switch_mode, 0), item)
        item.Check(conf.opt["adlg/warnMode"] == 0)

        item = wx.MenuItem(popupmenu, -1, _("Respect warnings"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(switch_mode, 1), item)
        item.Check(conf.opt["adlg/warnMode"] == 1)

        item = wx.MenuItem(popupmenu, -1, _("Show warnings (Manual mode)"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(switch_mode, 2), item)
        item.Check(conf.opt["adlg/warnMode"] == 2)

        rect = self.tb1.GetRect()
        self.PopupMenu(popupmenu, rect.GetBottomLeft())
        popupmenu.Destroy()
        self.Update()

    def EnableWorkMode(self, state=True):
        if self.multimode and not state:
            self.SetTitle(_("Multi-Allocate"))
            msg = _("Multi-Allocate mode is active.\n"
                    "You can control it with the buttons below.")
            self.st1.SetLabel(msg)

        if bool(state) != bool(self.cb1.IsEnabled()):
            for sizer in (self.Box100, self.Box200, self.Box300):
                for item in sizer.GetChildren():
                    item.GetWindow().Enable(state)

    def InitWorkMode(self, dragallocator=None, dropallocator=None):
        # Initialize/set/update all settings and input fields for working.
        if dragallocator is not None:
            self.student = dragallocator.s
        if dropallocator is not None:
            self.orgnode = dropallocator.n
        if self.orgnode is None or self.student is None:
            return

        self.EnableWorkMode(True)

        # Build the working node
        self.node = copy.deepcopy(self.orgnode)
        self.is_drag2jnode = isinstance(self.node, units.JNode)

        # Build the atype and amode lists
        self.atypes = []
        self.amodes = []
        self.BuildATypeList()
        self.BuildAModeList()

        # Initialize start settings
        self.OnComboBox2()  # first do that, because of name correcting!
        self.OnComboBox1()

    def ShowMultiAllocateInfo(self, event):
        title = _("Information")
        dlg = aclib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self, title,
            conf.MULTI_ALLOCATE_INFO_TEMPLATE, msgmode="WEBVIEW",
            size=(400, 350))
        dlg.SetFont(basic.get_font())
        dlg.CenterOnParent()
        dlg.ShowModal()

    def EditNames(self, event):
        # Show name edit dialog
        dlg = nameeditdlg.NameEditDialog(self, self.node)
        if dlg.ShowModal() == wx.ID_OK:

            old_sname = self.student.name
            old_nname = self.node.name
            old_assistants = self.node.assistants
            new_name = dlg.GetName()
            new_assistants = dlg.GetAssistants()
            if new_name != old_nname or \
                list(new_assistants.items()) != list(old_assistants.items()):

                # Write [modified] allocation note back, in the case the
                # student changed
                self.student.amsg = self.tc2.GetValue().strip()

                # Find the right student according the modifications
                new_sname = ("", "")
                if old_sname == new_name or old_sname in new_assistants:
                    new_sname = old_sname
                elif new_name != old_nname and max(new_name):
                    new_sname = new_name
                else:
                    for name in new_assistants:
                        if name not in old_assistants:
                            new_sname = name
                            break
                    if not max(new_sname):
                        names = list(new_assistants)
                        if names:
                            new_sname = names[0]

                # Do update
                self.student = units.get_student2node(new_sname)
                self.node.name = new_name
                self.node.assistants = new_assistants

                # Reset amode buffer and update gui
                self.BuildAModeList()
                self.OnComboBox2()  # first do that, because of name correcting!
                self.OnComboBox1()
                self.UpdateGui()

        dlg.Destroy()

    def EditStudy(self, event):
        # Get student to current working node name
        student = units.get_student2node(self.node.name)

        # Show study edit dialog
        dlg = studyeditdlg.StudyEditDialog(self, student, self.node)
        if dlg.ShowModal() == wx.ID_OK:
            self.node.set_study_id(dlg.GetSelectedStudyId())

            # Update study in gui
            self.UpdateStudyStr()

        dlg.Destroy()

    #==========#

    def UpdateGui(self):
        self.UpdateTitle()
        self.UpdateNames()
        self.UpdateCommonAssignmentCounter()
        self.UpdateStudyStr()
        self.UpdateAllocMsg()

    def UpdateTitle(self):
        name = self.student.get_name_str()
        if self.multimode:
            msg = _("Multi-Allocate - {name}")
        else:
            msg = _("Allocate - {name}")
        self.SetTitle(msg.format(name=name))

    def UpdateNames(self):
        title = self.node.get_trimmed_title(1)
        name = self.node.get_name_str() or _("No name")
        assistants = self.node.get_assistants_str_full()
        msg = "{}\n{}".format(title, name)
        if assistants:
            msg += " + " + assistants
        self.st1.SetLabel(msg)

    def UpdateCommonAssignmentCounter(self):
        # Check common assignments; exclude original node!
        common_alloc = 0
        for assistant in self.node.assistants:
            nodes = conf.p.meetings.get_nodes2common_allocations(
                self.node.name, assistant, True)
            common_alloc = max([common_alloc,
                                len(nodes)-int(self.node in nodes)])

        # Update label
        if common_alloc:
            self.st2.SetForegroundColour(conf.FG_COLOR_IMPORTANT)
        else:
            self.st2.SetForegroundColour(wx.NullColour)
        self.st2.SetLabel(str(common_alloc))

    def UpdateStudyStr(self):
        if self.is_drag2jnode:
            studystr = self.node.get_study_str(mode=2)
        else:
            studystr = ""
        self.tc1.SetValue(studystr)

    def UpdateAllocMsg(self):
        self.tc2.SetValue(self.student.amsg)

    #==========#

    def BuildATypeList(self):
        # Build atype buffer
        curtyp = self.node.typ
        defaults = conf.ASSIGNMENT_TYPES
        projecttypes = conf.p.properties["categories"].atypes
        self.atypes = [0] + [k for k, v in projecttypes.items() if v]
        if curtyp not in self.atypes:
            self.atypes.append(curtyp)

        # Build item list
        sel = self.atypes.index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.atypes]

        # Set combobox items
        bmp = imglib.bmp(r"atype")
        basic.SetComboBoxItems(self.cb1, items, sel, bmp)

    def BuildAModeList(self):
        sname = self.student.name
        nname = self.node.name

        # Build the amode buffer like [[label, name, assistants], ..]
        # The sort order is Student, Assistants, Reader
        self.amodes.clear()

        # Add student to the buffer
        items = list(self.node.assistants.items())
        if sname in self.node.assistants:
            n = list(self.node.assistants).index(sname)
            items = items[:n] + [(nname, items[n][1])] + items[n+1:]
        self.amodes.append([
                _("Student"),
                sname,
                dict(items),
            ])

        # Add assistants to the buffer
        items = [i for i in self.node.assistants.items() if sname != i[0]]
        for n in range(len(items)+1):
            name = nname
            if sname == nname:
                try:
                    name = items[n][0]
                except IndexError:
                    name = ("", "")
            self.amodes.append([
                _("{num}. Assistant").format(num=n+1),
                name,
                dict(items[:n] + [(sname, 1)] + items[n+1:])
            ])

        # Replace existing reader or add it at the end of the buffer
        replaced = False
        name = nname
        items2 = []
        for assistant, typ in items:
            if typ == 2:
                if replaced:
                    continue  # allow only one reader in assistants
                elif sname == nname:
                    name = assistant
                assistant = sname
                replaced = True
            items2.append((assistant, typ))
        if not replaced:
            if sname == nname:
                name = ("", "")
            items2.append((sname, 2))
        self.amodes.append([
            _("Reader"),
            name,
            dict(items2)
        ])

        # Prepare for combobox filling
        items = [m[0] for m in self.amodes]
        bitmaps = [imglib.bmp(r"student")]
        bitmaps += [imglib.bmp(r"assistant")] * (len(items)-1)

        # Find proper selection
        sel = 0
        if sname != nname:
            try:
                sel = list(self.node.assistants).index(sname) + 1
            except ValueError:
                if max(nname):
                    sel = len(items) - 2

        basic.SetComboBoxItems(self.cb2, items, sel, bitmaps)

    #==========#

    def GetNode(self):
        return self.node

    def IsUnchanged(self):
        if self.orgnode is None:
            return False
        attr_names = ["typ", "name", "assistants", "study", "study_src"]
        cmp_buf = self.orgnode.get_cmp_buffer(
            attr_names, respect_dict_order=True)
        cmp_buf_updated = self.node.get_cmp_buffer(
            attr_names, respect_dict_order=True)
        return cmp_buf == cmp_buf_updated

    def OnOk(self, event):
        idn = event.GetId()

        # Write [modified] allocation note back; always
        if self.student is not None:
            self.student.amsg = self.tc2.GetValue().strip()

        # Check if nothing would changed and reset event ids
        if self.IsUnchanged():
            if self.multimode:
                if idn == ID_OK_NEXT:
                    event.SetId(ID_NEXT)
                elif idn == ID_OK_PREVIOUS:
                    event.SetId(ID_PREVIOUS)
            else:
                event.SetId(wx.ID_CANCEL)
            idn = event.GetId()

        # Check and show conflict warnings
        if self.orgnode is not None:
            if not self.multimode or conf.opt["adlg/warnMode"] == 2:
                if idn not in (wx.ID_CANCEL, ID_NEXT, ID_PREVIOUS, ID_AUTO):
                    if conflictdlg.FindConflicts(
                            self.parent, self.node,
                            ign_amsg=conf.opt["warning/ignAllocMsgForNew"]):
                        return

        self.OnClose(event)

    def OnClose(self, event):
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
