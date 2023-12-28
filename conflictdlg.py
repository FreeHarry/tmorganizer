# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        conflictdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows an conflict warning dialog.

"""

import wx
import datetime

import tmoimg
import tmodata
import tmoglob
import baselist


_columns = (
   # label, width, alignment, getter, sorter
    baselist.Column(_("Date"), 150, 0,
        lambda a:a.n.get_exact_dt_str(tmoglob.dt_form_node),
        lambda a:a.n.get_exact_dt(),
        sorter2=lambda a:a.get_name2typ()),  # secondary sorter
    baselist.Column(_("Title"), 50, 0,
        lambda a:a.n.get_trimmed_title(t_mode=2),
        lambda a:a.n.title),
    baselist.Column(_("Type"), 50, wx.LIST_FORMAT_CENTRE,
        lambda a:a.n.get_type_str(),
        lambda a:a.n.get_type_str()),
    baselist.Column(_("Name"), 120, 0,
        lambda a:a.get_name2typ(),
        lambda a:a.name),
    baselist.Column(_("Warning/Note"), 200, 0,
        lambda a:a.get_conflict_msg(),
        lambda a:a.ctyp,
        image="comment"),
    )

#=============================================================================#

class ConflictData:
    def __init__(self, ctyp, node, name, is_assistent, student=None):
        self.ctyp = ctyp
        self.n = node
        self.name = name
        self.is_assistent = is_assistent
        self.student = student

    def get_name2typ(self):
        if self.ctyp == 2:
            return "[{}] {}".format(*self.name)
        else:
            return tmoglob.joinname(self.name)

    def get_conflict_msg(self):
        if self.ctyp < 3:
            return tmoglob.conflict_types[self.ctyp]
        elif self.ctyp == 3:
            start, end, comment = self.student.get_absence(self.n.get_dt())
            date1 = tmoglob.uts(start, tmoglob.date_form_std)
            date2 = tmoglob.uts(end, tmoglob.date_form_std)
            msg = comment or _("Student absent")
            if date1 == date2:
                msg += " ({})".format(date1)
            else:
                msg += " ({} {} {})".format(date1, tmoglob.sym_arrow_right,
                    date2)
            return tmoglob.conflict_types[self.ctyp].format(msg=msg)
        elif self.ctyp == 4:
            return tmoglob.conflict_types[self.ctyp].format(
                msg=self.student.amsg)
        return ""


class ConflictList(baselist.BaseListSorted):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            size=(400, 250), style=wx.LC_REPORT|wx.LC_VIRTUAL|wx.LC_SINGLE_SEL)

        self.setResizeColumn(5)
        self.SetSortState(0, 1)

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]

        mnemonic = ""
        if data.is_assistent:
            mnemonic += "-link"

        if data.ctyp == 1:
            return tmoimg.num(r"warn-period"+mnemonic)
        elif data.ctyp == 2:
            return tmoimg.num(r"warn-family"+mnemonic)
        elif data.ctyp == 3:
            return tmoimg.num(r"warn-absence"+mnemonic)
        elif data.ctyp == 4:
            return tmoimg.num(r"alloc-hint"+mnemonic)


class ConflictDialog(wx.Dialog):
    def __init__(self, parent, title, conflicts):
        super().__init__(parent, -1, size=(-1, -1), pos=(-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.SetTitle(title)

        self.parent = parent
        self.conflicts = conflicts

        # create widgets
        self.conflictlist = ConflictList(self)

        bmp = tmoimg.bmp(r"state-warning")
        self.sb1 = wx.StaticBitmap(self, -1, bmp)
        self.st1 = wx.StaticText(self, -1, "", size=(-1, -1),
            style=wx.ALIGN_LEFT|wx.ST_ELLIPSIZE_MIDDLE)
        self.st1.SetLabel(_("Check the list, because some potential "
            "conflicts occurred at allocating!"))

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Allocate"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.sb1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box10.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.conflictlist, 1, wx.EXPAND|wx.ALL, 2)
        self.Box100.Add(self.Box10, 0, wx.EXPAND|wx.ALL, 2)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 0)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # update list ans set objects
        self.conflictlist.UpdateList(conflicts)

    #=========================================================================#

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        # save last pos, size and col widhts
        tmoglob.opt["dimensions"].save_dim(self)

        # close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

#=============================================================================#

def DoFindConflicts(parent, *newnodes, **kwargs):
    ask_before_swap = kwargs.get("ask_before_swap")
    ign_amsg = kwargs.get("ign_amsg")

    if len(newnodes) > 2:
        raise Exception("More than 2 nodes currently not supported!")

    # build a list of names2node tuples
    names2newnode = []
    for newnode in newnodes:
        # build name checking buffers
        names = newnode.assistants.union([newnode.name])  # all names

        # check, if only new assigned names should used
        if tmoglob.opt["warning/ignAssigned"]:
            oldnode = tmoglob.p.meetings.get_node(newnode.get_dt(),
                newnode.get_index())
            if oldnode:
                names = set()
                if newnode.name != oldnode.name:
                    names.add(newnode.name)
                for assistant in newnode.assistants:
                    if assistant not in oldnode.assistants:
                        names.add(assistant)

        names.discard(("", ""))  # remove empty name
        names2newnode.append((sorted(names), newnode))

    # build complete name strings
    namestrings = []
    for names, newnode in names2newnode:
        namestr = "+".join(tmoglob.joinname(n) for n in names)
        namestrings.append(namestr or _("No name"))

    # show swap message (optionally)
    if ask_before_swap and len(namestrings) == 2:
        msg = "{}\n{}{}\n{}".format(namestrings[1],
            tmoglob.sym_arrow_up, tmoglob.sym_arrow_down, namestrings[0])
        msgdlg = wx.MessageDialog(parent, msg,
            _("Swap assignments?"), wx.YES_NO|wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return False

    # set conflict buffers; a set of tuples according to the arguments
    # of class ConflictData()
    conflicts1 = set()
    conflicts2 = set()
    conflicts3 = set()
    conflicts4 = set()

    # find conflicts dependent on nodes and settings
    wperiod = tmoglob.opt["warning/period"]
    for names, newnode in names2newnode:
        dt = newnode.get_dt()
        min_dt = dt - datetime.timedelta(wperiod)
        max_dt = dt + datetime.timedelta(wperiod)
        students = [tmoglob.p.students.get(name) for name in names]

        # do collect period and family warnings
        for node in tmoglob.p.meetings.get_nodes2period(min_dt, max_dt):
            if node in newnodes:
                continue  # avoid checking nodes to themselves

            for name in names:
                if tmoglob.opt["warning/stdntInPeriod"]:
                    if name == node.name:
                        conflicts1.add((node, name, False))

                if tmoglob.opt["warning/assistInPeriod"]:
                    if name in node.assistants:
                        conflicts1.add((node, name, True))

                if node.get_dt() == dt:
                    if tmoglob.opt["warning/familyNameToStdnt"]:
                        if name[0] == node.name[0]:
                            conflicts2.add((node, node.name, False))

                    if tmoglob.opt["warning/familyNameToAssist"]:
                        for a in node.assistants:
                            if name[0] == a[0]:
                                conflicts2.add((node, a, True))

        # do collect student dependent warnings
        for student in students:
            if not student:
                continue
            name = student.name

            # do collect student absences
            if tmoglob.opt["warning/absences"] and student.get_absence(dt):
                if name == newnode.name:
                    conflicts3.add((newnode, name, False, student))
                if name in newnode.assistants:
                    conflicts3.add((newnode, name, True, student))

            # do collect student allocation notes
            if not ign_amsg and student.amsg:
                if tmoglob.opt["warning/stdntAllocMsg"]:
                    if name == newnode.name:
                        conflicts4.add((newnode, name, False, student))
                if tmoglob.opt["warning/assistAllocMsg"]:
                    if name in newnode.assistants:
                        conflicts4.add((newnode, name, True, student))

    # purge duplicates and combine conflicts
    conflictdata = [ConflictData(1, *conflict) for conflict in conflicts1]
    for conflict in conflicts2:
        if conflict not in conflicts1:
            conflictdata.append(ConflictData(2, *conflict))
    for conflict in conflicts3:
        conflictdata.append(ConflictData(3, *conflict))
    for conflict in conflicts4:
        conflictdata.append(ConflictData(4, *conflict))

    # show conflicts in a dialog
    if conflictdata:
        if len(namestrings) == 2:
            title = _("Warnings when swapping '{names1}' with '{names2}'")
            title = title.format(names1=namestrings[1], names2=namestrings[0])
        else:
            title = _("Warnings when allocating '{name}'")
            title = title.format(name=namestrings[0])

        dlg = ConflictDialog(parent, title, conflictdata)
        if dlg.ShowModal() != wx.ID_OK:
            return False
        dlg.Destroy()

    return True

if __name__ == '__main__' :
    pass











