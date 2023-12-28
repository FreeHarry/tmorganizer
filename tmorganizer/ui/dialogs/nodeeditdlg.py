#=============================================================================#
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
#=============================================================================#

"""
Shows a dialog that allows editing of as many as you like Node objects.
"""

import datetime

import wx
from wx.lib import masked
from wx.adv import BitmapComboBox, DatePickerCtrl

from tmorganizer import conf, imglib
from tmorganizer.core import units
from tmorganizer.utils import ubase
from tmorganizer.ui.dialogs import nameeditdlg, studyeditdlg, conflictdlg

# Button return values
ID_CANCEL = 0
ID_UPDATE = 1
ID_UNCHANGED = 2

_lastpage = [0]

#=============================================================================#

def build_combined_node(nodes):
    # Make a copy of the first node
    combined_node = nodes[0].get_deepcopy()
    if len(nodes) <= 1:
        return combined_node

    # Combine the different attributes from all nodes to one node
    for attr, default in (
        ("dt", conf.MAX_OUT_DATE),
        ("mtyp", conf.JOKER),
        ("title", conf.JOKER),
        ("typ", conf.JOKER),
        ("name", (conf.JOKER, "")),
        ("scheme", conf.JOKER),
        ("study", conf.JOKER),
        ("study_src", conf.JOKER),
        ("comment", conf.JOKER),
        ("length", (0, conf.JOKER)),
        ("gap", -1),
        ):
        if hasattr(nodes[0], attr):
            cur_value = getattr(nodes[0], attr)
            setattr(combined_node, attr, cur_value)
            for node in nodes[1:]:
                if hasattr(node, attr):
                    value = getattr(node, attr)
                    if value != cur_value:
                        setattr(combined_node, attr, default)
                        break

    # Deal with assistants attribute in a more specific way
    default = {(conf.JOKER, ""): conf.JOKER}
    default_names = list(default.keys())
    default_types = list(default.values())

    names = list(nodes[0].assistants.keys())
    types = list(nodes[0].assistants.values())

    # Check the assistant names
    for node in nodes[1:]:
        value = list(node.assistants.keys())
        if value != names:
            names = default_names
            break

    # Check the assistant types
    if names == default_names:
        # Names are unequal: Try to find a combined type for all names
        for node in nodes[1:]:
            value = list(node.assistants.values())
            if value != types:
                types = default_types
                break

        if types.count(types[0]) != len(types):
            types = default_types
        combined_node.assistants = {names[0]: types[0]}
    else:
        # Names are equal: Try to find a combined type for each name
        resets_to_default = 0
        assistants = dict(zip(names, types))
        for node in nodes[1:]:
            for a in node.assistants:
                if node.assistants[a] != assistants[a]:
                    assistants[a] = default_types[0]
                    resets_to_default += 1
            if resets_to_default == len(assistants):
                break
        combined_node.assistants = assistants

    return combined_node


#=============================================================================#


class NodeEditDialog(wx.Dialog):
    def __init__(self, parent, nodes):
        super().__init__(
            parent, -1, "", (-1, -1), (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Build the node type checker
        self.is_mnode = all(isinstance(n, units.MNode) for n in nodes)
        self.is_fnode = all(isinstance(n, units.FNode) for n in nodes)
        self.is_jnode = all(isinstance(n, units.JNode) for n in nodes)

        # Set title
        if self.is_mnode:
            self.SetTitle(ngettext(
                "Edit meeting", "Edit {num} meetings",
                len(nodes)).format(num=len(nodes)))
        elif self.is_fnode:
            self.SetTitle(ngettext(
                "Edit folder", "Edit {num} folder",
                len(nodes)).format(num=len(nodes)))
        elif self.is_jnode:
            self.SetTitle(ngettext(
                "Edit assignment", "Edit {num} assignments",
                len(nodes)).format(num=len(nodes)))
        else:
            self.SetTitle(_("Edit {num} nodes").format(
                num=len(nodes)))

        # Variables
        self.parent = parent
        self.nodes = nodes

        # Build a combined node; it is a deep copy of first node and reset with
        # defaults if necessary
        self.orgnode = build_combined_node(nodes)

        # Build the working node (a deep copy from orgnode)
        self.node = self.orgnode.get_deepcopy()

        # Widgets
        self.nb = wx.Notebook(self, -1, style=wx.NB_MULTILINE)

        self.win1 = Description(self.nb, self.node, self.nodes,
                                self.is_mnode, self.is_fnode, self.is_jnode)
        self.nb.AddPage(self.win1, _("Description"))

        self.win2 = Participants(self.nb, self.node)
        self.nb.AddPage(self.win2, _("Participants"))

        self.win3 = Comment(self.nb, self.node)
        self.nb.AddPage(self.win3, _("Comment"))

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # Sizer
        self.Box2000 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box2000.Add(self.b1, 1, wx.EXPAND | wx.ALL, 5)
        self.Box2000.Add(self.b2, 1, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.nb, 1, wx.EXPAND | wx.ALL, 3)
        self.BoxAll.Add(self.Box2000, 0, wx.ALIGN_RIGHT | wx.ALL, 3)

        self.nb.SetSelection(_lastpage[0])
        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    #==========#

    def ResetNode(self):
        # Update the working node to all modifications
        self.win1.ResetNode()
        self.win2.ResetNode()
        self.win3.ResetNode()

        # Ensure orgnode is also a joker if name was swaped into a joker.
        # Otherwise joker would be set as name, what is wrong.
        if self.node.name[0] == conf.JOKER:
            self.orgnode.name = self.node.name

        # Build compare buffers
        is_multi_edit = len(self.nodes) > 1
        attr_names = ["dt", "mtyp", "title", "typ", "name", "assistants",
                      "scheme", "study", "study_src", "comment", "length",
                      "gap"]
        cmp_buf = self.orgnode.get_cmp_buffer(
            attr_names, respect_dict_order=True)
        cmp_buf_updated = self.node.get_cmp_buffer(
            attr_names, respect_dict_order=True)

        # Update all given nodes
        if cmp_buf != cmp_buf_updated:
            # Check existing of modified meetings
            newdts = []
            if self.is_mnode and self.node.get_dt() != self.orgnode.get_dt():
                for node in self.nodes:
                    dt = self.node.get_dt()
                    if is_multi_edit:
                        # In multi mode only the time can changed
                        dt = node.get_dt().replace(hour=dt.hour,
                                                   minute=dt.minute)
                    existnode = conf.p.meetings.get(dt)
                    if existnode in (None, node) and dt not in newdts:
                        newdts.append(dt)
                        continue
                    msgdlg = wx.MessageDialog(
                        self,
                        _("Date or time modification not possible.\nThere is "
                          "already another meeting!"),
                        _("Date modification forbidden"),
                        wx.OK | wx.ICON_ERROR)
                    msgdlg.ShowModal()
                    return ID_CANCEL

            # Check and show warnings in an dialog if there are one
            if conf.opt["warning/atNodeDlg"] and len(self.nodes) == 1:
                if conflictdlg.FindConflicts(self.parent, self.node):
                    return ID_CANCEL

            # Do update
            for i, node in enumerate(self.nodes):
                node_modified = False
                for attr in attr_names:
                    if hasattr(node, attr) and hasattr(self.node, attr):
                        value = getattr(self.orgnode, attr)
                        newvalue = getattr(self.node, attr)

                        # Consider the dict order when comparing
                        if isinstance(value, dict):
                            equal = (list(value.items()) ==
                                     list(newvalue.items()))
                        else:
                            equal = (newvalue == value)

                        # Set modified values
                        if not equal:
                            if attr == "dt":
                                # Handle dt attribute specified
                                newvalue = newdts[i]
                            elif attr == "assistants":
                                # Handle assistants attribute specified
                                assistants = {}
                                for name, typ in newvalue.items():
                                    if ubase.joinname(name) == conf.JOKER:
                                        assistants.update(node.assistants)
                                        if typ != conf.JOKER:
                                            for a in node.assistants:
                                                assistants[a] = typ
                                    elif typ == conf.JOKER:
                                        assistants[name] = 0
                                    else:
                                        assistants[name] = typ
                                newvalue = assistants
                            setattr(node, attr, newvalue)
                            node_modified = True

                # Reset notify state too, if a future-date node was changed
                if node_modified and node.is_dt_in_future():
                    node.notified = []

            return ID_UPDATE
        return ID_UNCHANGED

    def OnOk(self, event):
        value = self.ResetNode()
        if value == ID_CANCEL:
            return
        elif value == ID_UNCHANGED:
            event.SetId(wx.ID_CANCEL)
        self.OnClose(event)

    def OnClose(self, event):
        _lastpage[0] = self.nb.GetSelection()
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()


class Description(wx.Panel):
    def __init__(self, parent, node, nodes, is_mnode, is_fnode, is_jnode):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.node = node
        self.nodes = nodes
        self.is_mnode = is_mnode
        self.is_fnode = is_fnode
        self.is_jnode = is_jnode

        # They are filled later
        self.mtypes = []
        self.atypes = []

        # Detect common time for [multiple] nodes
        common_time = datetime.time(0, 0)
        if self.is_mnode:
            times = sorted(n.get_dt().time() for n in self.nodes)
            if times[0] == times[-1]:
                common_time = times[0]
        elif len(self.nodes) == 1:
            common_time = self.node.get_exact_dt().time()

        #
        stbox1 = wx.StaticBox(self, -1, _("Date and Meeting type"))
        stbox1.SetForegroundColour(conf.FG_COLOR_TITLE)
        self.st1 = wx.StaticText(self, -1, "")
        self.st1.SetMinSize((max(self.st1.GetTextExtent(d)[0]
                                 for d in conf.DAYABBR), -1))
        self.st1.Show(len(self.nodes) == 1)
        self.dpc1 = DatePickerCtrl(self, -1, self.node.get_wx_dt(),
                                   style=wx.adv.DP_DROPDOWN)
        self.dpc1.Show(len(self.nodes) == 1)
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.OnDateChanged)

        self.tc1 = wx.TextCtrl(self, -1, conf.JOKER,
                               style=wx.TE_RICH2 | wx.TE_READONLY)
        self.tc1.Show(len(self.nodes) > 1)
        if len(self.nodes) > 1:
            self.tc1.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        self.spinb1 = wx.SpinButton(
            self, -1, size=(-1, self.dpc1.GetSize().height),
            style=wx.SP_VERTICAL)

        self.timectrl = masked.TimeCtrl(
            self, -1, fmt24hr=True, spinButton=self.spinb1,
            displaySeconds=False)
        self.timectrl.SetValue(ubase.uts(common_time, conf.TIME_FORM_HM))
        self.timectrl.SetFont(wx.NORMAL_FONT)
        self.OnDateChanged(None)

        self.cb1 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)
        self.BuildMTypeList()

        #
        stbox2 = wx.StaticBox(self, -1, _("Type, Title and Length"))
        stbox2.SetForegroundColour(conf.FG_COLOR_TITLE)
        self.cb2 = BitmapComboBox(self, -1, "", style=wx.CB_READONLY)

        self.tc2 = wx.TextCtrl(self, -1, self.node.title, size=(280, -1),
                               style=wx.TE_MULTILINE | wx.TE_RICH2)
        if self.node.title == conf.JOKER:
            self.tc2.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        bmp = imglib.bmp(r"stopwatch")
        length = self.node.length[1] or str(self.node.length[0])
        self.sb1 = wx.StaticBitmap(self, -1, bmp)
        self.tc3 = wx.TextCtrl(self, -1, length, size=(100, -1),
                               style=wx.TE_RIGHT)
        self.tc3.SetToolTip(_("Length (in minutes)"))
        self.tc3.Bind(wx.EVT_KEY_DOWN, self.OnKeyOwnSpinCtrl)
        self.spinb2 = wx.SpinButton(
            self, -1, size=(-1, self.tc3.GetSize().height),
            style=wx.SP_VERTICAL)
        self.spinb2.Bind(wx.EVT_SPIN_UP, self.OnSpinButton2Up)
        self.spinb2.Bind(wx.EVT_SPIN_DOWN, self.OnSpinButton2Down)
        if length == conf.JOKER:
            self.tc3.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        self.st_gap = wx.StaticText(self, -1, _("Extra:"))
        self.sc1 = wx.SpinCtrl(self, -1, str(self.node.gap))
        self.sc1.SetToolTip(
            _("Extra distance to the next assignment (in minutes)"))
        self.sc1.SetRange(self.node.gap == -1 and -1 or 0, 60)
        self.sc1.SetMinSize(self.sc1.GetSizeFromTextSize(
                            self.sc1.GetTextExtent('0' * 2)))
        if self.node.gap == -1:
            self.sc1.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        #
        stbox3 = wx.StaticBox(self, -1, _("Scheme"))
        stbox3.SetForegroundColour(conf.FG_COLOR_TITLE)
        self.tc4 = wx.TextCtrl(
            self, -1, self.node.scheme, size=(-1, 100),
            style=wx.TE_MULTILINE | wx.TE_RICH2)
        if self.node.scheme == conf.JOKER:
            self.tc4.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        #
        stbox4 = wx.StaticBox(self, -1, _("Study"))
        stbox4.SetForegroundColour(conf.FG_COLOR_TITLE)
        self.BuildATypeList()
        self.tc5 = wx.TextCtrl(
            self, -1, "", style=wx.TE_RICH2 | wx.TE_READONLY)

        bmp = imglib.bmp(r"study-edit")
        self.but_study = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_study.SetToolTip(_("Edit study"))
        self.but_study.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditStudy, self.but_study)
        self.but_study.Enable(self.is_jnode)
        if self.is_jnode:
            self.tc5.SetValue(self.node.get_study_str(mode=2))
            if conf.JOKER in (self.node.study_src, self.node.study):
                self.tc5.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        # Sizer
        self.Box10 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box10.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box10.Add(self.dpc1, 0, wx.EXPAND | wx.RIGHT, 0)
        self.Box10.Add(self.tc1, 0, wx.EXPAND | wx.RIGHT, 2)
        self.Box10.Add(self.timectrl, 0, wx.EXPAND | wx.RIGHT, 0)
        self.Box10.Add(self.spinb1, 0, wx.EXPAND | wx.RIGHT, 0)
        self.Box10.Add(self.cb1, 1, wx.EXPAND | wx.RIGHT, 2)
        if not self.is_mnode:
            for win in [self.dpc1, self.timectrl, self.spinb1, self.cb1]:
                win.Enable(False)

        self.Box20 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box20.Add(self.sb1, 0, wx.EXPAND | wx.ALL, 0)
        self.Box20.Add(self.tc3, 0, wx.EXPAND | wx.LEFT, 2)
        self.Box20.Add(self.spinb2, 0, wx.EXPAND | wx.LEFT, 1)

        self.Box21 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box21.Add(self.st_gap, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box21.Add(self.sc1, 0, wx.EXPAND | wx.ALL, 0)

        self.Box22 = wx.BoxSizer(wx.VERTICAL)
        self.Box22.Add(self.Box20, 0, wx.EXPAND | wx.BOTTOM, 2)
        self.Box22.Add(self.Box21, 0, wx.ALIGN_RIGHT | wx.ALL, 0)

        self.Box23 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box23.Add(self.tc2, 1, wx.EXPAND | wx.RIGHT, 5)
        self.Box23.Add(self.Box22, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box25 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box25.Add(self.cb2, 0, wx.EXPAND | wx.BOTTOM, 2)
        self.Box25.Add(self.Box23, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box30 = wx.StaticBoxSizer(stbox3, wx.VERTICAL)
        self.Box30.Add(self.tc4, 1, wx.EXPAND | wx.ALL, 0)

        self.Box40 = wx.StaticBoxSizer(stbox4, wx.HORIZONTAL)
        self.Box40.Add(self.tc5, 1, wx.EXPAND | wx.ALL, 0)
        self.Box40.Add(self.but_study, 0, wx.EXPAND | wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box10, 0, wx.EXPAND | wx.ALL, 5)
        self.BoxAll.Add(self.Box25, 0, wx.EXPAND | wx.ALL, 5)
        self.BoxAll.Add(self.Box30, 1, wx.EXPAND | wx.ALL, 5)
        self.BoxAll.Add(self.Box40, 0, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def OnKeyOwnSpinCtrl(self, event):
        key = event.GetKeyCode()
        if key in (wx.WXK_UP, wx.WXK_NUMPAD_UP):
            self.OnSpinButton2Up(event)
        elif key in (wx.WXK_DOWN, wx.WXK_NUMPAD_DOWN):
            self.OnSpinButton2Down(event)
        else:
            event.Skip()

    def OnDateChanged(self, event):
        self.st1.SetLabel(ubase.uts(self.GetFullDt(), "%a"))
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
            minutes = ubase.get_minutes2str(lstring)

        # Set new length with increment (+/-)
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

    def EditStudy(self, event):
        # Update the node.typ from temporary working node
        self.node.typ = self.atypes[self.cb2.GetSelection()]

        # Get student to current node name
        student = units.get_student2node(self.node.name)

        # Show study edit dialog
        dlg = studyeditdlg.StudyEditDialog(self, student, self.node)
        if dlg.ShowModal() == wx.ID_OK:
            self.node.set_study_id(dlg.GetSelectedStudyId())
            self.tc5.SetValue(self.node.get_study_str(mode=2))

        dlg.Destroy()

    def BuildMTypeList(self):
        curtyp = self.node.get_mtyp()
        defaults = conf.MEETING_TYPES
        self.mtypes = [0] + [k for k in sorted(defaults)]
        self.mtypes.extend(sorted(conf.p.mmodels.models))
        if curtyp not in self.mtypes:
            self.mtypes.append(curtyp)

        # Build item list
        sel = self.mtypes.index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.mtypes]

        # Set combobox items
        bmp = imglib.bmp(r"mnode")
        ubase.SetComboBoxItems(self.cb1, items, sel, bmp)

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
        ubase.SetComboBoxItems(self.cb2, items, sel, bmp)

    def GetHMTuple(self):
        return [int(v) for v in self.timectrl.GetValue().split(":")]

    def GetFullDt(self, dt=None):
        if dt is None:
            dt = ubase.conv_wxdt2pydt(self.dpc1.GetValue())
        h, m = self.GetHMTuple()
        return dt.replace(hour=h, minute=m)

    def ResetNode(self):
        # Update the working node.
        # Attributes study, study_src are already set during updating.
        self.node.title = self.tc2.GetValue().strip()
        self.node.typ = self.atypes[self.cb2.GetSelection()]
        self.node.scheme = self.tc4.GetValue().rstrip()
        self.node.reset_length(self.tc3.GetValue().strip())
        self.node.gap = int(self.sc1.GetValue())
        if self.is_mnode:
            self.node.dt = self.GetFullDt()
            self.node.mtyp = self.mtypes[self.cb1.GetSelection()]


class Participants(wx.Panel):
    def __init__(self, parent, node):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.node = node

        self.namepanel = nameeditdlg.NameEditPanel(self, self.node)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.namepanel, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def ResetNode(self):
        # Update the working node.
        # All attributes are already set during updating.
        # But remove empty assistant ...
        self.node.assistants.pop(("", ""), None)


class Comment(wx.Panel):
    def __init__(self, parent, node):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.node = node

        stbox1 = wx.StaticBox(self)

        self.tc1 = wx.TextCtrl(
            self, -1, self.node.comment, size=(-1, 60),
            style=wx.TE_MULTILINE | wx.TE_RICH2)
        if self.node.comment == conf.JOKER:
            self.tc1.SetBackgroundColour(conf.BG_COLOR_MULTI_VALUES)

        self.Box100 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box100.Add(self.tc1, 1, wx.EXPAND | wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def ResetNode(self):
        # Update the working node.
        self.node.comment = self.tc1.GetValue().rstrip()
