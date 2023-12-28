#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for listing all nodes in a project. Allows also
modifying, removing, printing and other node depending functions.
"""

import re
import datetime

import wx

import aclib.etc
import aclib.ui.msgdialog
import aclib.lrtscheduler

from tmorganizer import conf, imglib, printing, mailing
from tmorganizer.core import units
from tmorganizer.utils import basic
from tmorganizer.ui import nodelist, searchctrl
from tmorganizer.ui.dialogs import nodeeditdlg, checkdlg
from tmorganizer.ui.manager import studentmanager

# Temporary buffer for last column and filer settings
_column_width = []
_filter_cols = []

# The possible filter mode
FILTER_MODES = {
    0: _("Filter all"),
    1: _("Filter all open"),
    2: _("Filter last week"),
    3: _("Filter current week"),
    4: _("Filter next week"),
    5: _("Filter last year"),
    6: _("Filter current year"),
    7: _("Filter last 3 years"),
}


class NodeManager(wx.Dialog):
    def __init__(self, parent, title=_("Manage assignments")):
        super().__init__(
            parent, -1, title, (-1, -1), (800, 500),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Variables
        self.parent = parent
        self.stdtitle = title
        self.filter_cols = _filter_cols

        self.is_modify = False

        # Create lrt scheduler
        self.lrt_scheduler = aclib.lrtscheduler.LrtScheduler()

        # Build widgets

        self.searchc1 = searchctrl.SearchCtrl(self)
        self.searchc1.SetMenu(wx.Menu())
        self.searchc1.Bind(wx.EVT_SEARCHCTRL_SEARCH_BTN, self.OnSetFilterMenu)
        self.searchc1.Bind(wx.EVT_TEXT, self.OnSearch)

        bmp = imglib.bmp(r"sel-columns")
        self.column_but = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.column_but.SetToolTip(_("Choose filter columns"))
        self.column_but.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnSetFilterColumns, self.column_but)

        self.nodelist = nodelist.NodeList(self)
        self.nodelist.Bind(wx.EVT_RIGHT_DOWN, self.PopupNodeList)
        self.nodelist.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK,
                           self.PopupNodeListItem)
        self.nodelist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.EditNodes)
        self.nodelist.Bind(wx.EVT_KEY_DOWN, self.OnKeyNodeList)
        self.nodelist.Bind(wx.EVT_LIST_CACHE_HINT, self.OnCacheChanged)
        self.nodelist.lrt_scheduler = self.lrt_scheduler  # bind LrtScheduler

        self.st2 = wx.StaticText(self, -1, "", style=wx.ST_NO_AUTORESIZE)
        self.b1 = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b1)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.searchc1, 1, wx.EXPAND | wx.LEFT, 0)
        self.Box100.Add(self.column_but, 0,
                        wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 2)

        self.Box500 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box500.Add(self.st2, 1, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        self.Box500.Add(self.b1, 0, wx.EXPAND | wx.ALL, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.nodelist, 1, wx.EXPAND | wx.RIGHT | wx.LEFT, 2)
        self.BoxAll.Add(self.Box500, 0, wx.EXPAND | wx.ALL, 2)

        self.Bind(wx.EVT_CLOSE, self.OnClose)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Set last label widths
        for col, width in enumerate(_column_width):
            self.nodelist.SetColumnWidth(col, width)

        # Additional events
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # Initialize search column state
        self.OnSetFilterColumns(None, init=True)

        # Set start view
        self.SetFilterFuncId(None, conf.opt["nlist/searchOpt"]["mode"])
        self.searchc1.SetFocus()

    #==========#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_F7:
            self.searchc1.SetFocus()
            self.searchc1.SetInsertionPointEnd()
        elif key == wx.WXK_F5:
            self.UpdateList()
        event.Skip()

    def OnKeyNodeList(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.DeleteNodes(None)
        elif key == wx.WXK_F2:
            self.EditNodes(None)
        event.Skip()

    def OnSetFilterColumns(self, event, init=False):
        choices = [c.label for c in self.nodelist.columns]
        if not init:
            dlg = checkdlg.CheckDialog(self, _("Columns"), choices,
                                       add_multi_item=True)
            dlg.SetSelection(self.filter_cols)
            if dlg.ShowModal() != wx.ID_OK:
                return

            sel = dlg.GetSelection()
            dlg.Destroy()
            if sel == self.filter_cols:
                return
            self.filter_cols.clear()
            if len(sel) < len(choices):
                self.filter_cols.extend(sel)

        # Reset button label
        label = ""
        if self.filter_cols:
            label = "'{}'".format(choices[self.filter_cols[0]])
            if len(self.filter_cols) > 1:
                label += " + {} ...".format(len(self.filter_cols)-1)
        self.column_but.SetLabel(label)
        self.Layout()

        # Update list
        if not init:
            self.UpdateList()

    #==========#

    def PopupNodeList(self, event):
        pos = event.GetPosition()
        sel = self.nodelist.SelectItemFromPoint(pos, on_item_label=True)
        if sel:
            event.Skip()
        else:
            popupmenu = wx.Menu()
            submenu = wx.Menu()
            self.PrintSubmenu(submenu)
            item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
            popupmenu.Append(item)

            self.nodelist.PopupMenu(popupmenu, pos)
            popupmenu.Destroy()
            self.Update()

    def PopupNodeListItem(self, event):
        sel = self.nodelist.GetSelections()
        selcount = len(sel)

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit") + "\tF2")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.EditNodes, item)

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
        submenu = wx.Menu()
        self.PrintSubmenu(submenu)
        item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
        popupmenu.Append(item)

        self.nodelist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        event.Skip()

    def PrintSubmenu(self, popupmenu):
        item = wx.MenuItem(popupmenu, -1,
                           _("Print...") + "\tCtrl+P")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ChoosePrintTemplate, item)

        item = wx.MenuItem(popupmenu, -1, _("Print range..."))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.PrintRange, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1,  _("Save as XML file..."))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.SaveAsXMLFile, item)

    #==========#

    def OnSetFilterMenu(self, event):
        self.searchc1.SetMenu(self.CreateFilterMenu(wx.Menu()))

    def CreateFilterMenu(self, popupmenu):
        call = aclib.etc.rfunc
        curmode = conf.opt["nlist/searchOpt"]["mode"]

        for mode in range(len(FILTER_MODES)):
            item = wx.MenuItem(popupmenu, -1, FILTER_MODES[mode],
                               kind=wx.ITEM_CHECK)
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, call(self.SetFilterFuncId, mode), item)
            item.Check(curmode == mode)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Show empty assignments"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleShowEmptyNodes, item)
        item.Check(conf.opt["nlist/searchOpt"]["showempty"])

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Match case"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleMatchCase, item)
        item.Check(conf.opt["nlist/searchOpt"]["matchcase"])

        item = wx.MenuItem(popupmenu, -1, _("Use regular expressions"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleMatchRE, item)
        item.Check(conf.opt["nlist/searchOpt"]["re"])

        item = wx.MenuItem(popupmenu, -1, _("Inverse"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleInverseMode, item)
        item.Check(conf.opt["nlist/searchOpt"]["inverse"])

        return popupmenu

    #==========#

    def ToggleShowEmptyNodes(self, event):
        conf.opt["nlist/searchOpt"]["showempty"] = event.IsChecked()
        self.UpdateTitle()
        self.UpdateList()

    def ToggleMatchCase(self, event):
        conf.opt["nlist/searchOpt"]["matchcase"] = event.IsChecked()
        self.UpdateList()

    def ToggleMatchRE(self, event):
        conf.opt["nlist/searchOpt"]["re"] = event.IsChecked()
        self.UpdateList()

    def ToggleInverseMode(self, event):
        conf.opt["nlist/searchOpt"]["inverse"] = event.IsChecked()
        self.UpdateList()

    def GetSearchFunc(self, filterstr):
        flags = 0
        if not conf.opt["nlist/searchOpt"]["matchcase"]:
            flags = re.I

        # Build regular expression search filter function
        if conf.opt["nlist/searchOpt"]["re"]:
            try:
                regex = re.compile(filterstr, flags)
            except Exception as err:
                return
            return regex.search

        # Build fnmatch-like search filter function; filters can
        # separated with "|"
        if not filterstr:
            return
        else:
            regex = re.compile(basic.get_enhanced_findstr(filterstr), flags)
            return regex.match

    #==========#

    def OnCacheChanged(self, event):
        c = self.nodelist.GetItemCount()
        selcount = self.nodelist.GetSelectedItemCount()
        info = ngettext(
            "{selnum} of {maxnum} object selected",
            "{selnum} of {maxnum} objects selected",
            c).format(selnum=selcount, maxnum=c)
        if selcount == 1:
            node = self.nodelist.GetSelectionData()
            dtstr = node.get_exact_dt_str(conf.DT_FORM_NODE)
            room = str(node.get_room())
            info += " »» {} | {}".format(dtstr, room)
        self.st2.SetLabel(info)
        event.Skip()

    #==========#

    def UpdateList(self, upd_func=None, *args):
        if not upd_func:
            upd_func = self.Search2Filter
        self.lrt_scheduler.add_wx(upd_func, *args)

    #==========#

    def OnSearch(self, event):
        self.UpdateList()
        event.Skip()

    def UpdateTitle(self):
        subtitle = FILTER_MODES[conf.opt["nlist/searchOpt"]["mode"]]
        if conf.opt["nlist/searchOpt"]["showempty"]:
            subtitle += "; {}".format(_("include empty"))
        else:
            subtitle += "; {}".format(_("exclude empty"))
        self.SetTitle("{} [{}]".format(self.stdtitle, subtitle))

    def SetFilterFuncId(self, event, func_id):
        conf.opt["nlist/searchOpt"]["mode"] = func_id  # save
        self.UpdateTitle()
        self.UpdateList()

    def GetFilterFunc(self, func_id):
        today = datetime.date.today()
        if func_id == 0:
            return None
        elif func_id == 1:
            return lambda node: node.get_dt().date() >= today
        elif func_id == 2:
            weekdate = today - datetime.timedelta(today.weekday()+7)
            return lambda node: node.get_dt(True).date() == weekdate
        elif func_id == 3:
            weekdate = today - datetime.timedelta(today.weekday())
            return lambda node: node.get_dt(True).date() == weekdate
        elif func_id == 4:
            weekdate = today - datetime.timedelta(today.weekday()-7)
            return lambda node: node.get_dt(True).date() == weekdate
        elif func_id == 5:
            return lambda node: node.get_dt().year == today.year-1
        elif func_id == 6:
            return lambda node: node.get_dt().year == today.year
        elif func_id == 7:
            last3years = (today.year-2, today.year-1, today.year, today.year+1)
            return lambda node: node.get_dt().year in last3years

    def Search2Filter(self):
        # Get filter string and filter function
        filterstr = self.searchc1.GetValue()
        filter_func = self.GetFilterFunc(conf.opt["nlist/searchOpt"]["mode"])
        showempty = conf.opt["nlist/searchOpt"]["showempty"]

        nodes = []
        if not filterstr:
            # Search without filter string
            for node in conf.p.meetings.sorted(True):
                self.lrt_scheduler.interrupt(wx_yield=True)
                if showempty or not node.is_empty():
                    if not filter_func or filter_func(node):
                        nodes.append(node)

        else:
            # Search with filter string
            inverse = conf.opt["nlist/searchOpt"]["inverse"]
            search_func = self.GetSearchFunc(filterstr)
            if search_func:
                # Set search columns
                columns = self.filter_cols
                if not columns:
                    columns = range(self.nodelist.GetColumnCount())

                # Filter
                for node in conf.p.meetings.sorted(True):
                    self.lrt_scheduler.interrupt(wx_yield=True)
                    if showempty or not node.is_empty():
                        if not filter_func or filter_func(node):
                            anymatch = False
                            for col in columns:
                                value = self.nodelist.GetItemTextFromData(
                                    node, col)
                                if search_func(value):
                                    if not inverse:
                                        nodes.append(node)
                                        break
                                    anymatch = True
                            if inverse and not anymatch:
                                nodes.append(node)

        self.nodelist.UpdateList(nodes)

    #==========#

    def EditNodes(self, event):
        nodes = self.nodelist.GetSelectionsData()
        if not nodes:
            return

        dlg = nodeeditdlg.NodeEditDialog(self, nodes)
        if dlg.ShowModal() == wx.ID_OK:
            # !nodes are updated inside dialog!
            conf.p.meetings.update_core_buffers()
            self.nodelist.Refresh()
            self.is_modify = True
        dlg.Destroy()

    def DeleteNodes(self, event):
        sel = self.nodelist.GetSelectionsDataTuple()
        if not sel:
            return

        # Show info message
        msg = ngettext(
            "Clear the object?",
            "Clear {num} objects?",
            len(sel)).format(num=len(sel))
        msg += "\n" + _("It resets all student dependent attributes.")
        cbox = _("Delete completely")
        msgdlg = aclib.ui.msgdialog.MsgDlg(
            self, msg, _("Clear/Delete?"), checks=[(cbox, 0)],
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
                    len(sel)).format(num=len(sel))
                msgdlg = wx.MessageDialog(
                    self, msg, _("Delete completely?"),
                    wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
                if msgdlg.ShowModal() != wx.ID_YES:
                    return

                # Do deleting
                self.nodelist.Freeze()
                while sel:
                    item_id, node = sel.pop(-1)
                    self.nodelist.DeleteVirtualItem(item_id)
                    if isinstance(node, units.MNode):
                        conf.p.meetings.delete(node)
                    else:
                        node.parent.delete_child(node)
                self.nodelist.Thaw()
                self.nodelist.Refresh()

                # Update
                conf.p.meetings.update_core_buffers()
                self.UpdateList()

            # Clear only
            else:
                # Do clear
                for item_id, node in sel:
                    node.clear()
                    self.nodelist.RefreshItem(item_id)
                # Update
                conf.p.meetings.update_core_buffers()

            self.is_modify = True

    def SendEmailNotification(self, event):
        nodes = self.nodelist.GetSelectionsData()
        server = mailing.EmailNotification(self.parent)
        if server.arrange_and_send(nodes, True):
            self.is_modify = True

    def ShowNamesInStudentManager(self, event, item=None):
        names = []
        for node in self.nodelist.GetSelectionsData():
            if node.has_name():
                names.append(node.get_name_str())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.is_modify = True
            dlg.Destroy()

    def ShowAssInStudentManager(self, event, item=None):
        names = []
        for node in self.nodelist.GetSelectionsData():
            if node.assistants:
                names.extend(node.get_assistants_str_list())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.is_modify = True
            dlg.Destroy()

    #==========#

    def ChoosePrintTemplate(self, event):
        nodes = self.nodelist.GetSelectionsData()
        title = _("Print")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it()

    def PrintRange(self, event):
        nodes = self.nodelist.GetSelectionsData()
        title = _("Print range")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(whole_weeks=True)

    def SaveAsXMLFile(self, event):
        nodes = self.nodelist.GetSelectionsData()
        title = _("Save as XML file")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(xml_output=True)

    #==========#

    def OnClose(self, event):
        # Terminate lrt scheduler
        self.lrt_scheduler.terminate()

        # Save dimension
        conf.opt["dimensions"].save_dim(self)

        # Save last label widths
        _column_width.clear()
        for col in range(self.nodelist.GetColumnCount()):
            _column_width.append(self.nodelist.GetColumnWidth(col))

        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
