# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        schedulepanel.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Build the schedule panel that is containing in the mainview. It list the whole
tmodata project separated into years and allows modifiying, creating, ...
of node objects.

"""

import wx

import hhCurry
import hhScrollMsgDlg
import hhMsgDlg

import tmoglob
import tmodata
import tmoimg

import printing
import mailing
import scheduletree
import nodeeditdlg
import blockdlg
import renamedlg
import studentmanager
import meetingmanager

#=============================================================================#

class SchedulePanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # variables
        self.parent = parent  # mainwin; must be instance of tmogui.TMOWin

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
        self.BoxAll.Add(self.scheduletree, 1, wx.EXPAND|wx.ALL, 0)

        self.SetSizer(self.BoxAll)

    #=========================================================================#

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

    #=========================================================================#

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

        #popupmenu.AppendSeparator()
        submenu1 = wx.Menu()
        if selcount == 2:
            self.SwapSubMenu(submenu1)
        item = wx.MenuItem(popupmenu, -1, _("Swap"), subMenu=submenu1)
        popupmenu.Append(item)
        item.Enable(selcount == 2)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Block/Unblock"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.BlockNodes, item)
        item.Enable(level.pos == 1)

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
            # reset quick access buffers
            tmoglob.p.meetings.reset_all()

            # set modify state, update allocationlist and refresh tree items
            self.scheduletree.RefreshTreeSelection()
            self.parent.UpdateMainView(tree=False)
            self.parent.SetModify(True)

        item = wx.MenuItem(popupmenu, -1, _("Students and assistants"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, hhCurry.fix(do_swap, 1), item)

        item = wx.MenuItem(popupmenu, -1, _("Students only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, hhCurry.fix(do_swap, 2), item)

        item = wx.MenuItem(popupmenu, -1, _("Assistants only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, hhCurry.fix(do_swap, 3), item)

    #=========================================================================#

    def OnSelChanged(self, event):
        if not self.scheduletree.IsFrozen() and \
             not self.scheduletree.IsDragging():
            def _reset():
                sel = self.scheduletree.GetSelectedLevelsData()
                lastsel = self.parent.globsel.get("tree")
                if sel != lastsel:
                    # currently this explicit refresh call is necessary,
                    # because of the last-row-remains-unrefreshed bug
                    self.scheduletree.Refresh()
                    self.parent.globsel = {"tree":sel}
                    self.parent.UpdateMainView(tree=False, alist=False)
            wx.CallAfter(_reset)
        event.Skip()

    def UpdateTree(self, year):
        self.scheduletree.UpdateTree(tmoglob.p.meetings.get2year(year,
            tmoglob.opt["display/scopeExtn"]))
        self.UpdateStatusbarInfo2Item()

    def UpdateStatusbarInfo2Item(self):
        sel = self.scheduletree.GetSelections()
        path = ""
        ridstr = atype_str = studycat = _("None")
        if len(sel) == 1:
            level = self.scheduletree.ItemToLevel(sel[0])
            node = level.data

            # find selection path
            parts = []
            while level.parent:
                parts.append(level.data.get_trimmed_title(1))
                level = level.parent
            path = " / ".join(parts[::-1])

            # find relation id
            categories = tmoglob.p.properties["categories"]
            rid = node.get_relation_id()
            ridstr = node.get_relation_id_str()

            # find current assignment typ and string to nodes relation id
            atype = categories.atype_rel.get(rid)
            atype_str = tmoglob.alloc_types.get(atype, atype or atype_str)

            # find current study mode dependend to nodes relation id
            if atype:
                studycat = tmoglob.study_categories.get(
                    categories.studycat_rel.get(atype), studycat)
        else:
            path = ("%i " % len(sel)) +  _("objects")

        self.parent.sb.SetStatusText(path, 0)
        self.parent.sb.SetStatusText(_("Id: {}").format(ridstr), 1)
        self.parent.sb.SetStatusText(_("Type: {}").format(atype_str), 2)
        self.parent.sb.SetStatusText(_("S-Cat: {}").format(studycat), 3)
        self.parent.sb.FitFields(1, 2, 3, maxsize=250)

    def ResetCopyBuffer(self):
        self.copybuf = None

    #=========================================================================#

    def GetPasteReference(self, node, pmode, show_err_msg=False):
        reference = (None, None)
        if isinstance(node.parent, tmodata.JNode):
            pass  # forbid paste into a jnode!
        elif pmode == 0:  # before
            if node.parent:
                reference = node.parent, node.pos
        elif pmode == 1:  # in
            if not isinstance(node, tmodata.JNode):
                reference = node, len(node.children)
        elif pmode == 2:  # after
            if node.parent:
                reference = node.parent, node.pos+1

        if show_err_msg and reference[0] == None:
            msg = _("Choosen paste mode not allowed on this position!")
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
                wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()

        return reference

    #=========================================================================#

    def EditNodes(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        dlg = nodeeditdlg.NodeEditDialog(self, nodes)
        if dlg.ShowModal() == wx.ID_OK:
            # !nodes are updated inside dialog!
            tmoglob.p.meetings.reset_all()
            self.parent.UpdateMainView(tree_only_refresh=True)
            self.parent.SetModify(True)
            self.ResetCopyBuffer()
        else:
            # update statusbar; because of potential changes resulting from a
            # subordinate call of studyeditdlg (e.g. study category changed)
            self.UpdateStatusbarInfo2Item()
        dlg.Destroy()

    def BlockNodes(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        # do blocking
        blocked = []
        illegal = []
        for node in nodes:
            if isinstance(node, tmodata.MNode):
                blocked.append(node)
                continue
            illegal.append(node)

        # update only if necessary
        if blocked:
            dlg = blockdlg.BlockMeetingDialog(self, blocked)
            if dlg.ShowModal() == wx.ID_OK:
                # !nodes are updated inside dialog!
                tmoglob.p.meetings.reset_all()
                self.parent.UpdateMainView()
                self.scheduletree.Select2Data(blocked)
                self.parent.SetModify(True)

        # show info message
        if illegal:
            msg = _("Only meeting nodes can be blocked.") + "\n"
            msg += ngettext(
                "One selected node is ignored!",
                "{num} selected nodes are ignored!",
                len(illegal)).format(num=len(illegal))
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
                wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()

    def AddNewMeetings(self, event):
        # determine low and high date, if there is data
        cursel = sorted(self.scheduletree.GetSelectedLevelsData(),
            key=lambda o:o.get_dt())
        dlow = dhigh = None
        if cursel:
            dlow, dhigh = cursel[0].get_dt(), cursel[-1].get_dt()

        dlg = meetingmanager.AddMeetingsDialog(self, dlow, dhigh)
        if dlg.ShowModal() == wx.ID_OK:
            meetings = dlg.GetNewMeetings()

            # set new meetings
            new_meetings = []
            exist_meetings = []
            for meeting in meetings:
                if tmoglob.p.meetings.has(meeting):
                    exist_meetings.append(meeting)
                else:
                    new_meetings.append(meeting)
                    tmoglob.p.meetings.set(meeting)

            # update views
            if new_meetings:
                self.parent.UpdateMainView()
                self.scheduletree.Select2Data(new_meetings)
                self.parent.SetModify(True)

            # show result message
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
                _("Meeting adding report"), wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()

        dlg.Destroy()

    def SaveAsMeetingModel(self, event):
        node = self.scheduletree.GetSelectedLevelData()
        if not node:
            return

        curmtyp = node.mtyp
        if not curmtyp or not isinstance(curmtyp, str):
            curmtyp = _("New model")

        dlg = renamedlg.NameDialog(self, _("Add meeting model"),
            curmtyp, checkbox=_("Without student dependent attributes"))
        if dlg.ShowModal() == wx.ID_OK:
            mtyp = dlg.GetValue()
            clearnames = dlg.GetCheckBox1Value()

            # name conflict message
            if mtyp in tmoglob.p.mmodels.models:
                msg = _("The model '{typ}' exist already.\n"
                    "Overwrite?").format(typ=mtyp)
                msgdlg = wx.MessageDialog(self, msg, _("Overwrite?"),
                   wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
                if msgdlg.ShowModal() != wx.ID_YES:
                    return

            # add/overwrite new meeting model
            newmnode = node.get_deepcopy()
            newmnode.dt = tmoglob.min_out_date

            # do clearing student dependent attributes, if ON
            if clearnames:
                newmnode.clear()
                for node in newmnode.iter_all():
                    node.clear()

            # connect and update
            tmoglob.p.mmodels.models[mtyp] = newmnode
            self.parent.SetModify(True)

        dlg.Destroy()

    def PasteNewNodes(self, event):
        node = self.scheduletree.GetSelectedLevelData()
        if not node:
            return

        # open paste dialog
        pos = self.scheduletree.GetSelectedItemRect(True).GetPosition()
        dlg = PasteDialog(self, _("Paste new nodes"), _("Paste:"), True,
            pos+(200, 50))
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

        # add new nodes and try to set existing assignment typ from relations
        newnodes = []
        atype_rel = tmoglob.p.properties["categories"].atype_rel
        for i in range(amount):
            newnode = inodetype(title=nodetitle)
            parentnode.add_child(newnode, ppos+i)
            rid = newnode.get_relation_id()
            newnode.typ = atype_rel.get(rid, 0)
            newnodes.append(newnode)

        # update
        tmoglob.p.meetings.reset_all()
        self.parent.UpdateMainView(alist=False)
        self.scheduletree.Select2Data(newnodes)
        self.parent.SetModify(True)

    def DuplicateNodes(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        atype_rel = tmoglob.p.properties["categories"].atype_rel

        # do duplicating
        duplicates = []
        illegal = []
        for node in nodes:
            if isinstance(node, tmodata.JNode):
                dnode = node.build_duplicate()
                if dnode:
                    duplicates.append(dnode)

                    # update relations
                    rid = dnode.get_relation_id()
                    atype_rel[rid] = node.typ

                    continue
            illegal.append(node)

        # update only if necessary
        if duplicates:
            tmoglob.p.meetings.reset_all()
            self.parent.UpdateMainView()
            self.scheduletree.Select2Data(duplicates)
            self.parent.SetModify(True)

        # show info message
        if illegal:
            msg = _("Only assignment nodes can have duplicates (maximum 2).")
            msg += "\n" + ngettext(
                "One selected node is ignored!",
                "{num} selected nodes are ignored!",
                len(illegal)).format(num=len(illegal))
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
                wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()

    def DeleteNodes(self, event):
        nodes = self.scheduletree.GetSelectedLevelsData()
        if not nodes:
            return

        # show info message
        msg = ngettext(
            "Clear the object?",
            "Clear {num} objects?",
            len(nodes)).format(num=len(nodes))
        msg += "\n" + _("It resets all student dependent attributes.")
        cbox = _("Delete completely")
        msgdlg = hhMsgDlg.MsgDlg(self.parent, msg, _("Clear/Delete?"),
            checks=[(cbox, 0)],
            style=wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
        msgdlg.SetMinSize((350, -1))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() == wx.ID_YES:
            delete_all = msgdlg.GetCheckBoxState(0)

            # delete objects completely
            if delete_all:
                # second user query for savety
                msg = ngettext(
                    "Delete the object completely?",
                    "Delete {num} objects completely?",
                    len(nodes)).format(num=len(nodes))
                msgdlg2 = wx.MessageDialog(self, msg, _("Delete completely?"),
                    wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
                if msgdlg2.ShowModal() != wx.ID_YES:
                    return

                # do deleting; topnodes!
                topnodes = self.scheduletree.GetSelectedTopLevelsData()
                for node in topnodes:
                    if isinstance(node, tmodata.MNode):
                        tmoglob.p.meetings.delete(node)
                    else:
                        node.parent.delete_child(node)
                # update
                tmoglob.p.meetings.reset_all()
                self.parent.UpdateMainView()
                self.ResetCopyBuffer()

            # clear only
            else:
                # do clear
                for node in nodes:
                    node.clear()
                # update
                tmoglob.p.meetings.reset_all()
                self.parent.UpdateMainView(tree_only_refresh=True)

            self.parent.SetModify(True)

    def CopyNodes(self, event, do_copy=True):
        topnodes = self.scheduletree.GetSelectedTopLevelsData()
        if not topnodes:
            return

        # show warning
        for node in topnodes:
            if isinstance(node, tmodata.MNode):
                msg = _("The selection contains Meeting nodes.\n"
                    "Copy and cut is not possible!")
                msgdlg = wx.MessageDialog(self, msg, _("Information"),
                    wx.OK|wx.ICON_INFORMATION)
                msgdlg.ShowModal()
                return

        # set copy/cut buffer
        self.copybuf = (topnodes, do_copy)

    def CutNodes(self, event):
        self.CopyNodes(None, False)

    def PasteNodes(self, event):
        node = self.scheduletree.GetSelectedLevelData()
        if not self.copybuf or not node:
            return

        pastenodes, do_copy = self.copybuf

        # open paste dialog
        pos = self.scheduletree.GetSelectedItemRect(True).GetPosition()
        msg = ngettext(
            "Paste node:",
            "Paste {num} nodes:",
            len(pastenodes)).format(num=len(pastenodes))
        dlg = PasteDialog(self, _("Paste"), msg, False, pos+(200, 50))
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        dlg.Destroy()

        pmode = dlg.GetPMode()
        parentnode, ppos = self.GetPasteReference(node, pmode, True)
        if parentnode is None:
            return

        if do_copy:
            # at copying: duplicate nodes before start pasting
            pastenodes = [n.get_deepcopy() for n in pastenodes]
        else:
            # at cutting: check self-liquidating collision
            checknode = parentnode
            while checknode:
                if checknode in pastenodes:
                    msg = _("Illegal operation: Destination inside source!")
                    msgdlg = wx.MessageDialog(self, msg, _("Information"),
                        wx.OK|wx.ICON_INFORMATION)
                    msgdlg.ShowModal()
                    return
                checknode = checknode.parent

        # do paste nodes
        for i, pastenode in enumerate(pastenodes):
            if not do_copy:
                if pastenode.parent == parentnode:
                    if pastenode.pos < ppos:
                        ppos -= 1  # correct pos at cutting, if parents equal
                pastenode.parent.delete_child(pastenode)
            parentnode.add_child(pastenode, ppos+i)

        # correct assignment typ in relations from node.typ
        atype_rel = tmoglob.p.properties["categories"].atype_rel
        for pastenode in pastenodes:
            if pastenode.typ:
                rid = pastenode.get_relation_id()
                atype_rel[rid] = pastenode.typ

        # clear copy buffer after cutting
        if not do_copy:
            self.ResetCopyBuffer()

        # update
        tmoglob.p.meetings.reset_all()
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
            dlg = studentmanager.ManageStudentDialog(self, names)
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
            dlg = studentmanager.ManageStudentDialog(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.parent.UpdateMainView(tree_only_refresh=True)
                self.parent.SetModify()
            dlg.Destroy()

    #=========================================================================#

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


class PasteDialog(wx.Dialog):
    def __init__(self, parent, title, message, do_add=False,
         pos=(-1, -1), style=wx.DEFAULT_DIALOG_STYLE):
        super().__init__(parent, -1, title,
            pos, (-1, -1), style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # variables
        self.parent = parent
        self.message = message
        self.do_add = do_add

        self.pmode_selection = 1

        # gui
        self.st1 = wx.StaticText(self, -1, _("Title:"))
        self.tc1 = wx.TextCtrl(self, -1, _("New node"), style=wx.TE_RICH2)
        self.st1.Show(do_add)
        self.tc1.Show(do_add)

        self.st2 = wx.StaticText(self, -1, message)

        self.sc1 = wx.SpinCtrl(self, -1, "1", size=(50, -1))
        self.sc1.SetRange(1, 100)
        self.sc1.SetToolTip(_("Amount of nodes"))

        ntypes = [_("Folder node"), _("Assignment node")]
        self.cb1 = wx.ComboBox(self, -1, "", size=(-1, -1),
            choices=ntypes, style=wx.CB_READONLY)
        self.cb1.SetSelection(1)

        bmp = tmoimg.bmp(r"insert-before")
        self.b1_before = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_before.SetToolTip(_("<before>"))
        self.b1_before.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1_before)

        bmp = tmoimg.bmp(r"insert-in")
        self.b1_in = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_in.SetToolTip(_("<in>"))
        self.b1_in.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1_in)

        bmp = tmoimg.bmp(r"insert-after")
        self.b1_after = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.b1_after.SetToolTip(_("<after>"))
        self.b1_after.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1_after)

        # events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyAll)

        # sizer
        self.Box30 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box30.Add(self.sc1, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box30.Add(self.cb1, 1, wx.EXPAND|wx.RIGHT, 0)
        self.Box30.ShowItems(do_add)

        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.b1_before, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box50.Add(self.b1_in, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box50.Add(self.b1_after, 0, wx.EXPAND|wx.RIGHT, 0)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.Box30, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box100.Add(self.Box50, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box200 = wx.GridBagSizer(2, 2)
        if do_add:
            self.Box200.Add(self.st1, (0, 0),
                flag=wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, border=3)
            self.Box200.Add(self.tc1, (0, 1), flag=wx.EXPAND)
        self.Box200.Add(self.st2, (int(do_add), 0),
            flag=wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, border=3)
        self.Box200.Add(self.Box100, (int(do_add), 1), flag=wx.EXPAND)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box200, 1, wx.EXPAND|wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())
        self.cb1.SetFocus()

    #=========================================================================#

    def OnKeyAll(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            event.SetId(wx.ID_CANCEL)
            self.OnClose(event)
        event.Skip()

    def GetAmount(self):
        return int(self.sc1.GetValue())

    def GetNTyp(self):
        sel = self.cb1.GetSelection()
        if sel == 0:
            return tmodata.FNode
        elif sel == 1:
            return tmodata.JNode

    def GetPMode(self):
        return self.pmode_selection

    def GetTitle(self):
        return self.tc1.GetValue().strip()

    def OnOk(self, event):
        if not self.GetTitle():
            return
        but = event.GetEventObject()
        if but == self.b1_before:
            self.pmode_selection = 0
        elif but == self.b1_in:
            self.pmode_selection = 1
        elif but == self.b1_after:
            self.pmode_selection = 2

        event.SetId(wx.ID_OK)
        self.OnClose(event)

    def OnClose(self, event):
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()


if __name__ == '__main__' :
    pass
