#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Build the schedule panel that is containing in the mainview. It list the whole
project separated into years and allows modifiying, creating, ... node objects.
"""

import wx

import aclib.etc
import aclib.ui.msgdialog

from tmorganizer import conf, printing, mailing
from tmorganizer.core import units
from tmorganizer.ui import scheduletree
from tmorganizer.ui.dialogs import (
    nodeeditdlg, blockereditdlg, renamedlg, pastedlg, addmeetingdlg)
from tmorganizer.ui.manager import studentmanager

#=============================================================================#


class SchedulePanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Variables
        self.parent = parent  # mainwin; must be instance of mainwin.BaseFrame

        self.copybuf = None

        self.scheduletree = scheduletree.ScheduleTree(self, self.parent)
        self.scheduletree.Bind(wx.dataview.EVT_DATAVIEW_ITEM_ACTIVATED,
                               self.EditNodes)
        self.scheduletree.Bind(wx.dataview.EVT_DATAVIEW_SELECTION_CHANGED,
                               self.OnSelChanged)
        self.scheduletree.Bind(wx.dataview.EVT_DATAVIEW_ITEM_CONTEXT_MENU,
                               self.PopupTree)

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.scheduletree, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(self.BoxAll)

    #==========#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("C"):
                self.CopyNodes(None)
            elif key == ord("D"):
                self.DuplicateNodes(None)
            elif key == ord("I"):
                self.PasteNewNodes(None)
            elif key == ord("V"):
                self.PasteNodes(None)
            elif key == ord("X"):
                self.CutNodes(None)
        elif key == wx.WXK_DELETE:
            self.DeleteNodes(None)
        elif key == wx.WXK_F2:
            self.EditNodes(None)
        event.Skip()

    #==========#

    def PopupTree(self, event):
        win = self.scheduletree
        win.SetFocus()

        treeitem = event.GetItem()
        if not treeitem:
            return

        studentlist_selcount = self.parent.allocationlist.GetSelectedItemCount()
        selcount = win.GetSelectedItemsCount()
        level = win.ItemToLevel(treeitem)

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit") + "\tF2")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.EditNodes, item)

        # popupmenu.AppendSeparator()
        submenu1 = wx.Menu()
        if selcount == 2:
            self.SwapSubMenu(submenu1)
        item = wx.MenuItem(popupmenu, -1, _("Swap"), subMenu=submenu1)
        popupmenu.Append(item)
        item.Enable(selcount == 2)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Block"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.BlockNode, item)
        item.Enable(level.pos == 1 and selcount == 1
                    and not level.data.is_blocked())

        item = wx.MenuItem(popupmenu, -1, _("Add new meetings"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.AddNewMeetings, item)
        item.Enable(level.pos == 1)

        item = wx.MenuItem(popupmenu, -1, _("Save as meeting model"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.SaveAsMeetingModel, item)
        item.Enable(level.pos == 1 and selcount == 1)

        item = wx.MenuItem(popupmenu, -1,
                           _("Duplicate for new room") + "\tCtrl+D")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.DuplicateNodes, item)
        item.Enable(level.pos > 1)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Paste new nodes") + "\tCtrl+I")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.PasteNewNodes, item)
        item.Enable(selcount == 1)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Cut") + "\tCtrl+X")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.CutNodes, item)
        item.Enable(level.pos > 1)

        item = wx.MenuItem(popupmenu, -1, _("Copy") + "\tCtrl+C")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.CopyNodes, item)
        item.Enable(level.pos > 1)

        item = wx.MenuItem(popupmenu, -1, _("Paste") + "\tCtrl+V")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.PasteNodes, item)
        item.Enable(selcount == 1 and bool(self.copybuf))

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Clear/Delete") + "\tDel")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.DeleteNodes, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Name in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowNamesInStudentManager, item)

        item = wx.MenuItem(popupmenu, -1,
                           _("Assistant in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowAssInStudentManager, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Send e-mail notification"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.SendEmailNotification, item)

        popupmenu.AppendSeparator()
        submenu2 = wx.Menu()
        self.PrintSubmenu(submenu2)
        item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu2)
        popupmenu.Append(item)
        item.Enable(bool(selcount))

        self.PopupMenu(popupmenu)
        popupmenu.Destroy()
        event.Skip()

    def PrintSubmenu(self, popupmenu):
        item = wx.MenuItem(popupmenu, -1,
                           _("Print...") + "\tCtrl+P")
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.ChoosePrintTemplate, item)

        item = wx.MenuItem(popupmenu, -1, _("Print range..."))
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.PrintRange, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1,  _("Save as XML file..."))
        popupmenu.Append(item)
        self.parent.Bind(wx.EVT_MENU, self.SaveAsXMLFile, item)

    def SwapSubMenu(self, popupmenu):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if len(nodes) != 2:
            return

        def do_swap(mode):
            if not self.scheduletree.SwapNodes(*(nodes+[mode])):
                return
            # Reset quick access buffers
            conf.p.meetings.update_core_buffers()

            # Set modify state, update allocationlist and refresh tree items
            self.scheduletree.RefreshTreeSelection()
            self.parent.UpdateMainView(tree=False)
            self.parent.SetModify(True)

        item = wx.MenuItem(popupmenu, -1, _("Students and assistants"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(do_swap, 1), item)

        item = wx.MenuItem(popupmenu, -1, _("Students only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(do_swap, 2), item)

        item = wx.MenuItem(popupmenu, -1, _("Assistants only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, aclib.etc.ffunc(do_swap, 3), item)

    #==========#

    def OnSelChanged(self, event):
        if not self.scheduletree.IsFrozen() and \
                not self.scheduletree.IsDragging():
            def _reset():
                sel = self.scheduletree.GetSelectedLevelsData()
                lastsel = self.parent.globsel.get("tree")
                if sel != lastsel:
                    # Currently this explicit refresh call is necessary,
                    # because of the last-row-remains-unrefreshed bug
                    self.scheduletree.Refresh()
                    self.parent.globsel = {"tree": sel}
                    self.parent.UpdateMainView(tree=False, alist=False)
            wx.CallAfter(_reset)
        event.Skip()

    def UpdateTree(self, year):
        self.scheduletree.UpdateTree(
            conf.p.meetings.get2year(year, conf.opt["display/scopeExtn"]))
        self.UpdateStatusbarInfo2Item()

    def UpdateStatusbarInfo2Item(self):
        sel = self.scheduletree.GetSelections()
        path = ""
        ridstr = _("None")
        if len(sel) == 1:
            level = self.scheduletree.ItemToLevel(sel[0])
            node = level.data

            # Find selection path
            parts = []
            while level.parent:
                parts.append(level.data.get_trimmed_title(1))
                level = level.parent
            path = " / ".join(parts[::-1])

            # Find node relation id
            ridstr = node.get_relation_id_str()
        else:
            path = "{} ".format(len(sel)) + _("objects")

        self.parent.sb.SetStatusText(path, 0)
        self.parent.sb.SetStatusText(_("Id: {}").format(ridstr), 1)
        self.parent.sb.FitFields(1, maxsize=250)

    def ResetCopyBuffer(self):
        self.copybuf = None

    #==========#

    def GetPasteReference(self, node, pmode, show_err_msg=False):
        reference = (None, None)
        if isinstance(node.parent, units.JNode):
            pass  # forbid paste into a jnode!
        elif pmode == 0:  # before
            if node.parent:
                reference = node.parent, node.pos
        elif pmode == 1:  # in
            if not isinstance(node, units.JNode):
                reference = node, len(node.children)
        elif pmode == 2:  # after
            if node.parent:
                reference = node.parent, node.pos+1

        if show_err_msg and reference[0] == None:
            msg = _("Choosen paste mode not allowed on this position!")
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
                                      wx.OK | wx.ICON_INFORMATION)
            msgdlg.ShowModal()

        return reference

    #==========#

    def EditNodes(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        dlg = nodeeditdlg.NodeEditDialog(self, nodes)
        if dlg.ShowModal() == wx.ID_OK:
            # !nodes are updated inside dialog!
            conf.p.meetings.update_core_buffers()
            self.parent.UpdateMainView(tree_only_refresh=True)
            self.parent.SetModify(True)
            self.ResetCopyBuffer()
        dlg.Destroy()

    def BlockNode(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        # Show blocker edit dialog
        node = nodes[0]
        if node.is_blocked():
            return

        mtyp = node.get_mtyp()
        start = node.get_dt().date()
        end = start

        dlg = blockereditdlg.BlockerEditDialog(
            self, _("Block meeting"), mtyp=mtyp, start=start, end=end)
        dlg.DisableMtypAndDatesEdit()
        if dlg.ShowModal() != wx.ID_OK:
            return

        comment = dlg.GetComment()
        dlg.Destroy()

        # Update blockers
        block_id = (mtyp, start, end)
        conf.p.mblocker.blockers[block_id] = comment
        conf.p.mblocker.update_core_buffers()

        # Check if already assigned names should be cleared
        occupied = set()
        if node.has_name() or node.assistants:
            occupied.add(node)
        for subnode in node.iter_all():
            if subnode.has_name() or subnode.assistants:
                occupied.add(node)
                break
        if occupied:
            # Show info message
            msg = _("The meeting has already allocated names.\n"
                    "Clear names at blocking?")
            msgdlg = wx.MessageDialog(
                self, msg, _("Clear names?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
            if msgdlg.ShowModal() == wx.ID_YES:
                node.clear()
                for subnode in node.iter_all():
                    subnode.clear()
                conf.p.meetings.update_core_buffers()

        # Update meeting tree
        self.parent.UpdateMainView()
        self.scheduletree.Select2Data(nodes)
        self.parent.SetModify(True)

    def AddNewMeetings(self, event):
        # Determine low and high date, if there is data
        cursel = sorted(self.scheduletree.GetSelectedLevelsData(),
                        key=lambda o: o.get_dt())
        dlow = dhigh = None
        if cursel:
            dlow, dhigh = cursel[0].get_dt(), cursel[-1].get_dt()

        dlg = addmeetingdlg.AddMeetingDialog(self, dlow, dhigh)
        if dlg.ShowModal() == wx.ID_OK:
            meetings = dlg.GetNewMeetings()

            # Set new meetings
            new_meetings = []
            exist_meetings = []
            for meeting in meetings:
                if conf.p.meetings.has(meeting):
                    exist_meetings.append(meeting)
                else:
                    new_meetings.append(meeting)
                    conf.p.meetings.set(meeting)

            # Update views
            if new_meetings:
                self.parent.UpdateMainView()
                self.scheduletree.Select2Data(new_meetings)
                self.parent.SetModify(True)

            # Show result message
            msg = ngettext(
                "One new meeting added!",
                "{num} new meetings added!",
                len(new_meetings)).format(num=len(new_meetings))
            if exist_meetings:
                msg += "\n" + ngettext(
                    "One meeting is ignored, because it exist already!",
                    "{num} meetings are ignored, because they exist already!",
                    len(exist_meetings)).format(num=len(exist_meetings))
            msgdlg = wx.MessageDialog(self, msg,
                                      _("Meeting adding report"),
                                      wx.OK | wx.ICON_INFORMATION)
            msgdlg.ShowModal()

        dlg.Destroy()

    def SaveAsMeetingModel(self, event):
        node = self.scheduletree.GetSelectedLevelData()
        if not node:
            return

        curmtyp = node.mtyp
        if not curmtyp or not isinstance(curmtyp, str):
            curmtyp = _("New model")

        dlg = renamedlg.NameDialog(
            self, _("Add meeting model"),
            curmtyp, checkbox=_("Without student dependent attributes"))
        if dlg.ShowModal() == wx.ID_OK:
            mtyp = dlg.GetValue()
            clearnames = dlg.GetCheckBox1Value()

            # Name conflict message
            if mtyp in conf.p.mmodels.models:
                msg = _("The model '{typ}' exist already.\n"
                        "Overwrite?").format(typ=mtyp)
                msgdlg = wx.MessageDialog(
                    self, msg, _("Overwrite?"),
                    wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
                if msgdlg.ShowModal() != wx.ID_YES:
                    return

            # Add/overwrite new meeting model
            newmnode = node.get_deepcopy()
            newmnode.dt = conf.MIN_OUT_DATE
            newmnode.mtyp = mtyp

            # Do clearing student dependent attributes, if on
            if clearnames:
                newmnode.clear()
                for node in newmnode.iter_all():
                    node.clear()

            # Connect and update
            conf.p.mmodels.models[mtyp] = newmnode
            self.parent.SetModify(True)

        dlg.Destroy()

    def PasteNewNodes(self, event):
        node = self.scheduletree.GetSelectedLevelData()
        if not node:
            return

        # Open paste dialog
        pos = self.scheduletree.GetSelectedItemRect(True).GetPosition()
        dlg = pastedlg.PasteDialog(self, _("Paste new nodes"), _("Paste:"),
                                   True, pos+(200, 50))
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        dlg.Destroy()

        amount = dlg.GetAmount()
        inodetype = dlg.GetNTyp()
        pmode = dlg.GetPMode()
        nodetitle = dlg.GetTitle()
        parentnode, ppos = self.GetPasteReference(node, pmode, True)
        if parentnode is None:
            return

        # Add new nodes
        newnodes = []
        for i in range(amount):
            newnode = inodetype(title=nodetitle)
            parentnode.add_child(newnode, ppos+i)
            newnodes.append(newnode)

        # Update
        conf.p.meetings.update_core_buffers()
        self.parent.UpdateMainView(alist=False)
        self.scheduletree.Select2Data(newnodes)
        self.parent.SetModify(True)

    def DuplicateNodes(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        # Do duplicating
        duplicates = []
        illegal = []
        for node in nodes:
            if isinstance(node, units.JNode):
                dnode = node.build_duplicate()
                if dnode:
                    duplicates.append(dnode)
                    continue
            illegal.append(node)

        # Update only if necessary
        if duplicates:
            conf.p.meetings.update_core_buffers()
            self.parent.UpdateMainView()
            self.scheduletree.Select2Data(duplicates)
            self.parent.SetModify(True)

        # Show info message
        if illegal:
            msg = _("Only assignment nodes can have duplicates (maximum 2).")
            msg += "\n" + ngettext(
                "One selected node is ignored!",
                "{num} selected nodes are ignored!",
                len(illegal)).format(num=len(illegal))
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
                                      wx.OK | wx.ICON_INFORMATION)
            msgdlg.ShowModal()

    def DeleteNodes(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        # Show info message
        msg = ngettext(
            "Clear the object?",
            "Clear {num} objects?",
            len(nodes)).format(num=len(nodes))
        msg += "\n" + _("It resets all student dependent attributes.")
        cbox = _("Delete completely")
        msgdlg = aclib.ui.msgdialog.MsgDlg(
            self.parent, msg, _("Clear/Delete?"),
            checks=[(cbox, 0)],
            style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
        msgdlg.SetMinSize((350, -1))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() == wx.ID_YES:
            delete_all = msgdlg.GetCheckBoxState(0)

            # Delete objects completely
            if delete_all:
                # Second user query for savety
                msg = ngettext(
                    "Delete the object completely?",
                    "Delete {num} objects completely?",
                    len(nodes)).format(num=len(nodes))
                msgdlg2 = wx.MessageDialog(
                    self, msg, _("Delete completely?"),
                    wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
                if msgdlg2.ShowModal() != wx.ID_YES:
                    return

                # Do deleting; topnodes!
                topnodes = self.scheduletree.GetSelectedTopLevelsData()
                for node in topnodes:
                    if isinstance(node, units.MNode):
                        conf.p.meetings.delete(node)
                    else:
                        node.parent.delete_child(node)
                # Update
                conf.p.meetings.update_core_buffers()
                self.parent.UpdateMainView()
                self.ResetCopyBuffer()

            # Clear only
            else:
                # Do clear
                for node in nodes:
                    node.clear()
                # Update
                conf.p.meetings.update_core_buffers()
                self.parent.UpdateMainView(tree_only_refresh=True)

            self.parent.SetModify(True)

    def CopyNodes(self, event, do_copy=True):
        topnodes = self.scheduletree.GetSelectedTopLevelsData()
        if not topnodes:
            return

        # Show warning
        for node in topnodes:
            if isinstance(node, units.MNode):
                msg = _("The selection contains Meeting nodes.\n"
                        "Copy and cut is not possible!")
                msgdlg = wx.MessageDialog(self, msg, _("Information"),
                                          wx.OK | wx.ICON_INFORMATION)
                msgdlg.ShowModal()
                return

        # Set copy/cut buffer
        self.copybuf = (topnodes, do_copy)

    def CutNodes(self, event):
        self.CopyNodes(None, False)

    def PasteNodes(self, event):
        node = self.scheduletree.GetSelectedLevelData()
        if not self.copybuf or not node:
            return

        pastenodes, do_copy = self.copybuf

        # Open paste dialog
        pos = self.scheduletree.GetSelectedItemRect(True).GetPosition()
        msg = ngettext(
            "Paste node:",
            "Paste {num} nodes:",
            len(pastenodes)).format(num=len(pastenodes))
        dlg = pastedlg.PasteDialog(self, _("Paste"), msg, False, pos+(200, 50))
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        dlg.Destroy()

        pmode = dlg.GetPMode()
        parentnode, ppos = self.GetPasteReference(node, pmode, True)
        if parentnode is None:
            return

        if do_copy:
            # At copying: duplicate nodes before start pasting
            pastenodes = [n.get_deepcopy() for n in pastenodes]
        else:
            # At cutting: check self-liquidating collision
            checknode = parentnode
            while checknode:
                if checknode in pastenodes:
                    msg = _("Illegal operation: Destination inside source!")
                    msgdlg = wx.MessageDialog(self, msg, _("Information"),
                                              wx.OK | wx.ICON_INFORMATION)
                    msgdlg.ShowModal()
                    return
                checknode = checknode.parent

        # Do paste nodes
        for i, pastenode in enumerate(pastenodes):
            if not do_copy:
                if pastenode.parent == parentnode:
                    if pastenode.pos < ppos:
                        ppos -= 1  # correct pos at cutting, if parents equal
                pastenode.parent.delete_child(pastenode)
            parentnode.add_child(pastenode, ppos+i)

        # Clear copy buffer after cutting
        if not do_copy:
            self.ResetCopyBuffer()

        # Update
        conf.p.meetings.update_core_buffers()
        self.parent.UpdateMainView()
        self.scheduletree.Select2Data(pastenodes)
        self.parent.SetModify(True)

    def SendEmailNotification(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        server = mailing.EmailNotification(self.parent)
        if server.arrange_and_send(nodes, True):
            self.scheduletree.RefreshTreeSelection()
            self.parent.SetModify(True)

    def ShowNamesInStudentManager(self, event):
        names = []
        for node in self.scheduletree.GetSelectedLevelsData():
            if node.has_name():
                names.append(node.get_name_str())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.parent.UpdateMainView(tree_only_refresh=True)
                self.parent.SetModify()
            dlg.Destroy()

    def ShowAssInStudentManager(self, event):
        names = []
        for node in self.scheduletree.GetSelectedLevelsData():
            if node.assistants:
                names.extend(node.get_assistants_str_list())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.parent.UpdateMainView(tree_only_refresh=True)
                self.parent.SetModify()
            dlg.Destroy()

    #==========#

    def ChoosePrintTemplate(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        title = _("Print")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it()

    def PrintRange(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        title = _("Print range")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(whole_weeks=True)

    def SaveAsXMLFile(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        title = _("Save as XML file")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(xml_output=True)
