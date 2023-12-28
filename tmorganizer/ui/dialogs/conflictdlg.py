#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows an conflict warning dialog.
"""

import datetime

import wx

from tmorganizer import conf, imglib
from tmorganizer.utils import basic
from tmorganizer.ui import baselist


COLUMNS = (
    baselist.Column(_("Date"), 150, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.n.get_exact_dt_str(conf.DT_FORM_NODE),
                    sorter=[lambda d:d.n.get_exact_dt(
                    ), lambda d:d.get_name2typ()],
                    ),
    baselist.Column(_("Title"), 50, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.n.get_trimmed_title(t_mode=2),
                    sorter=lambda d: d.n.title,
                    ),
    baselist.Column(_("Type"), 50, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.n.get_type_str(),
                    sorter=lambda d: d.n.get_type_str(),
                    ),
    baselist.Column(_("Name"), 120, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.get_name2typ(),
                    sorter=lambda d: d.name,
                    ),
    baselist.Column(_("Warning/Note"), 200, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.get_conflict_msg(),
                    sorter=lambda d: d.ctyp,
                    ),
)

#=============================================================================#


class ConflictData:
    def __init__(self, ctyp, node, name, is_assistant, student=None):
        self.ctyp = ctyp
        self.n = node
        self.name = name
        self.is_assistant = is_assistant
        self.student = student

    def get_name2typ(self):
        if self.ctyp == 2:
            return "[{}] {}".format(*self.name)
        else:
            return basic.joinname(self.name)

    def get_conflict_msg(self):
        if self.ctyp < 3:
            return conf.CONFLICT_TYPES[self.ctyp]
        elif self.ctyp == 3:
            start, end, comment = self.student.get_absence(self.n.get_dt())
            date1 = basic.uts(start, conf.DATE_FORM_STD)
            date2 = basic.uts(end, conf.DATE_FORM_STD)
            msg = comment or _("Student absent")
            if date1 == date2:
                msg += " ({})".format(date1)
            else:
                msg += " ({} {} {})".format(date1, conf.SYM_ARROW_RIGHT,
                                            date2)
            return conf.CONFLICT_TYPES[self.ctyp].format(msg=msg)
        elif self.ctyp == 4:
            return conf.CONFLICT_TYPES[self.ctyp].format(
                msg=self.student.amsg)
        return ""


class ConflictList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS,
                         size=(400, 250), style=wx.LC_SINGLE_SEL)

        self.SetAutoResizeColumns(4)
        self.SetSortState(0, reverse=False)

    #==========#

    def OnGetItemImage(self, item_id):
        data = self.GetDataFromIndex(item_id)
        mnemonic = ""
        if data.is_assistant:
            mnemonic += "-link"

        if data.ctyp == 1:
            return imglib.pos(r"warn-period"+mnemonic)
        elif data.ctyp == 2:
            return imglib.pos(r"warn-family"+mnemonic)
        elif data.ctyp == 3:
            return imglib.pos(r"warn-absence"+mnemonic)
        elif data.ctyp == 4:
            return imglib.pos(r"alloc-hint"+mnemonic)


class ConflictDialog(wx.Dialog):
    def __init__(self, parent, title, conflicts):
        super().__init__(parent, -1, size=(-1, -1), pos=(-1, -1),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.SetTitle(title)

        self.parent = parent
        self.conflicts = conflicts

        # Create widgets
        self.conflictlist = ConflictList(self)

        bmp = imglib.bmp(r"state-warning")
        self.sb1 = wx.StaticBitmap(self, -1, bmp)
        self.st1 = wx.StaticText(
            self, -1,  _("Check the list of possible conflicts!"))

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Allocate"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.sb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box10.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.Box10, 0, wx.EXPAND | wx.RIGHT, 20)
        self.Box100.Add(wx.Size(), 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box100.Add(self.buttonOk, 0, wx.EXPAND | wx.RIGHT, 5)
        self.Box100.Add(self.buttonClose, 0, wx.EXPAND | wx.RIGHT, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.conflictlist, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Update list ans set objects
        self.conflictlist.UpdateList(conflicts)

    #==========#

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        # Save last pos, size and col widhts
        conf.opt["dimensions"].save_dim(self)

        # Close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

#=============================================================================#


def FindConflicts(parent, *newnodes, **kwargs):
    """Returns True if there are conflicts and otherwise False."""
    ask_before_swap = kwargs.get("ask_before_swap")
    ign_amsg = kwargs.get("ign_amsg")

    if len(newnodes) > 2:
        raise Exception("More than 2 nodes currently not supported!")

    # Build a list of names2node tuples
    names2newnode = []
    for newnode in newnodes:
        # Build name checking buffers
        names = {**newnode.assistants, **{newnode.name: 1}}  # all names

        # Check, if only new assigned names should used
        if conf.opt["warning/ignAssigned"]:
            oldnode = conf.p.meetings.get_node(newnode.get_dt(),
                                               newnode.get_index())
            if oldnode:
                names = {}
                if newnode.name != oldnode.name:
                    names[newnode.name] = 1
                for assistant in newnode.assistants:
                    if assistant not in oldnode.assistants:
                        names[assistant] = 1

        names.pop(("", ""), None)  # remove empty name
        names2newnode.append((names, newnode))

    # Build complete name strings
    namestrings = []
    for names, newnode in names2newnode:
        namestr = "+".join(basic.joinname(n) for n in names)
        namestrings.append(namestr or _("No name"))

    # Show swap message (optionally)
    if parent is not None and ask_before_swap and len(namestrings) == 2:
        msg = "{}\n{}{}\n{}".format(
            namestrings[1], conf.SYM_ARROW_UP, conf.SYM_ARROW_DOWN,
            namestrings[0])
        msgdlg = wx.MessageDialog(
            parent, msg, _("Swap assignments?"),
            wx.YES_NO | wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return True

    # Set conflict buffers; a set of tuples according to the arguments
    # of class ConflictData()
    conflicts1 = set()
    conflicts2 = set()
    conflicts3 = set()
    conflicts4 = set()

    # Find conflicts dependent on nodes and settings
    wperiod = conf.opt["warning/period"]
    for names, newnode in names2newnode:
        dt = newnode.get_dt()
        min_dt = dt - datetime.timedelta(wperiod)
        max_dt = dt + datetime.timedelta(wperiod)
        students = [conf.p.students.get(name) for name in names]

        # Do collect period and family warnings
        for node in conf.p.meetings.get_nodes2period(min_dt, max_dt):
            if node in newnodes:
                continue  # avoid checking nodes to themselves

            for name in names:
                if conf.opt["warning/stdntInPeriod"]:
                    if name == node.name:
                        conflicts1.add((node, name, False))

                if conf.opt["warning/assistInPeriod"]:
                    if name in node.assistants:
                        conflicts1.add((node, name, True))

                if node.get_dt() == dt:
                    if conf.opt["warning/familyNameToStdnt"]:
                        if name[0] == node.name[0]:
                            conflicts2.add((node, node.name, False))

                    if conf.opt["warning/familyNameToAssist"]:
                        for a in node.assistants:
                            if name[0] == a[0]:
                                conflicts2.add((node, a, True))

        # Do collect student dependent warnings
        for student in students:
            if not student:
                continue
            name = student.name

            # Do collect student absences
            if conf.opt["warning/absences"] and student.get_absence(dt):
                if name == newnode.name:
                    conflicts3.add((newnode, name, False, student))
                if name in newnode.assistants:
                    conflicts3.add((newnode, name, True, student))

            # Do collect student allocation notes
            if not ign_amsg and student.amsg:
                if conf.opt["warning/stdntAllocMsg"]:
                    if name == newnode.name:
                        conflicts4.add((newnode, name, False, student))
                if conf.opt["warning/assistAllocMsg"]:
                    if name in newnode.assistants:
                        conflicts4.add((newnode, name, True, student))

    # Purge duplicates and combine conflicts
    conflictdata = [ConflictData(1, *conflict) for conflict in conflicts1]
    for conflict in conflicts2:
        if conflict not in conflicts1:
            conflictdata.append(ConflictData(2, *conflict))
    for conflict in conflicts3:
        conflictdata.append(ConflictData(3, *conflict))
    for conflict in conflicts4:
        conflictdata.append(ConflictData(4, *conflict))

    # Show conflicts in a dialog
    if conflictdata:
        if parent is None:
            return True

        if len(namestrings) == 2:
            title = _("Warnings when swapping '{names1}' with '{names2}'")
            title = title.format(names1=namestrings[1], names2=namestrings[0])
        else:
            title = _("Warnings when allocating '{name}'")
            title = title.format(name=namestrings[0])

        dlg = ConflictDialog(parent, title, conflictdata)
        if dlg.ShowModal() != wx.ID_OK:
            return True
        dlg.Destroy()

    return False
