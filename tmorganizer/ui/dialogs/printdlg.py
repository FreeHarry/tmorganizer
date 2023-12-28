#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Contains some print-specific dialogs.
"""

import os

import wx
from wx.adv import BitmapComboBox, DatePickerCtrl

import aclib.ui.console

from tmorganizer import conf, imglib
from tmorganizer.utils import basic
from tmorganizer.ui import baselist
from tmorganizer.ui.dialogs import checkdlg


COLUMNS = (
    baselist.Column(_("Templates"), 200, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d[1],
                    ),
    baselist.Column(_("Output path"), 100, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: conf.opt["print/outputPaths"].get(
                        d[0].lower(), ""),
                    ),
)

#=============================================================================#


class TemplateListCtrl(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS, style=wx.LC_SINGLE_SEL)

        self.SetAutoResizeColumns(0)
        self.std_color = wx.Colour(conf.FG_COLOR_STD)

    #==========#

    def OnGetItemImage(self, item_id):
        return imglib.pos(r"stylesheet")

    def OnGetItemAttr(self, item_id):
        data = self.GetDataFromIndex(item_id)
        if data[2]:
            return self.GetItemAttr(item_id, fgcolor=self.std_color)
        else:
            return self.GetItemAttr(item_id, fgcolor=conf.FG_COLOR_DEFAULT)

#=============================================================================#


class ChoiceTemplateDialog(wx.Dialog):
    def __init__(self, parent, title, templates):
        super().__init__(parent, -1, title, (-1, -1), (400, 380),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.templates = templates  # list like [(path, name, isstd), ..]

        # Create widgets
        self.printlist = TemplateListCtrl(self)
        self.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.OnSetOutputPath,
                  self.printlist)
        self.printlist.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK, self.OnListItemPopup)
        self.printlist.Bind(wx.EVT_LIST_ITEM_SELECTED, self.OnListItemSelection)

        # Typ row
        self.cb1 = BitmapComboBox(self, -1, "", size=(150, -1),
                                  style=wx.CB_READONLY)
        self.cb1.Append(_("Meetings"), imglib.bmp(r"tree-sel"))
        self.cb1.Append(_("Single nodes"), imglib.bmp(r"list-sel"))
        self.cb1.SetSelection(conf.opt["print/lastSelPrio"])
        self.cb1.SetToolTip(_("Selection priority"))

        self.cb2 = BitmapComboBox(self, -1, _("All"), size=(150, -1),
                                  style=wx.CB_READONLY)
        self.BuildATypeList(conf.opt["print/lastSelAtypes"])
        self.cb2.SetToolTip(_("Assignment type priority"))
        self.cb2.Bind(wx.EVT_COMBOBOX, self.OnComboBox1)

        bmp = imglib.bmp(r"sel-types")
        self.but1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but1.SetToolTip(_("Narrow down the printed assignment types"))
        self.but1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnSelectATypes, self.but1)

        # Cb (options)
        self.checkb1 = wx.CheckBox(self, -1,
                                   _("Ignore foreground and background colors"))
        self.checkb1.SetValue(conf.opt["print/ignColors"])

        self.checkb2 = wx.CheckBox(self, -1,
                                   _("Open 'Save as' dialog before printing"))
        self.checkb2.SetValue(conf.opt["print/openSaveDlg"])

        bmp = imglib.bmp(r"options-close")
        self.butOpt = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butOpt.SetToolTip(_("Show/hide extra options"))
        self.butOpt.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnShowOptions, self.butOpt)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Print"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box30 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box30.Add(self.cb1, 0, wx.EXPAND | wx.TOP | wx.RIGHT, 2)
        self.Box30.Add(self.cb2, 1, wx.EXPAND | wx.TOP | wx.RIGHT, 2)
        self.Box30.Add(self.but1, 0, wx.ALIGN_CENTER_VERTICAL | wx.TOP, 2)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.checkb1, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.checkb2, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.ShowItems(False)

        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.printlist, 1, wx.EXPAND |
                        wx.LEFT | wx.RIGHT | wx.TOP, 3)
        self.Box100.Add(self.Box30, 0, wx.EXPAND |
                        wx.LEFT | wx.RIGHT | wx.BOTTOM, 3)
        self.Box100.Add(self.Box50, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 3)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.butOpt, 0, wx.LEFT | wx.ALL, 5)
        self.Box200.Add(wx.Size(40, -1), 1, wx.EXPAND | wx.ALL, 5)
        self.Box200.Add(self.buttonOk, 0, wx.LEFT | wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 0, wx.LEFT | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Update list
        wx.CallAfter(self.UpdateList)

    #==========#

    def OnListItemPopup(self, event):
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit output path"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.OnSetOutputPath, item)

        self.printlist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        event.Skip()

    def OnListItemSelection(self, event):
        item_id = self.printlist.GetFirstSelected()
        templpath, name, isstd = self.printlist.GetDataFromIndex(item_id)
        selprio = conf.opt["print/lastSelPrio2Template"].get(templpath)
        if selprio is not None:
            self.cb1.SetSelection(selprio)
        event.Skip()

    def OnComboBox1(self, event):
        if 2 < self.cb2.GetCount() == self.cb2.GetSelection()+1:
            msgdlg = wx.MessageDialog(
                self, _("Clear history list?"), _("Clear?"),
                wx.YES_NO | wx.YES_DEFAULT | wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_YES:
                self.cb2.SetSelection(conf.opt["print/lastSelAtypes"])
                return
            conf.opt["print/lastAtypes"].clear()  # clear current atypes!
            self.BuildATypeList()
        conf.opt["print/lastSelAtypes"] = self.cb2.GetSelection()
        event.Skip()

    def OnSetOutputPath(self, event):
        item_id = self.printlist.GetFirstSelected()
        templpath, name, isstd = self.printlist.GetDataFromIndex(item_id)
        key = templpath.lower()
        path = conf.opt["print/outputPaths"].get(key)
        if not path:
            path = os.path.join(os.path.expanduser("~"), name + ".pdf")

        dlg = FilePickerDialog(self, _("Edit output path"), path,
                               basic.get_fd_wildcards(5))
        if dlg.ShowModal() == wx.ID_OK:
            newpath = dlg.GetPath()
            if not newpath:
                conf.opt["print/outputPaths"].pop(key, None)
            conf.opt["print/outputPaths"][key] = newpath
            self.printlist.Refresh()
        dlg.Destroy()

    def OnShowOptions(self, event):
        state = self.checkb1.IsShown() ^ 1
        if state:
            self.butOpt.SetBitmap(imglib.bmp(r"options-open"))
        else:
            self.butOpt.SetBitmap(imglib.bmp(r"options-close"))
        self.Box50.ShowItems(state)
        self.Layout()
        self.Refresh()
        event.Skip()
        self.printlist.SetFocus()

    def OnSelectATypes(self, event):
        button = event.GetEventObject()

        # Find current active assignment types
        categories = conf.p.properties["categories"]
        active_atypes = list(categories.get_active_atypes())
        active_atypes_str = [conf.ASSIGNMENT_TYPES.get(t, t)
                             for t in active_atypes]

        # Find current cbox selection
        curatypes = self.GetATypes()
        cursel = [i for i, t in enumerate(active_atypes) if t in curatypes]

        # Define execution function after closing the popup window
        def _endfunc(sel):
            if sel != cursel:
                atypes = [active_atypes[i] for i in sel]
                if atypes:
                    basic.update_history(conf.opt["print/lastAtypes"],
                                         atypes, 10)
                self.BuildATypeList(int(bool(atypes)))

        # Show the popup right below or above the button
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()
        win = checkdlg.CheckPopup(self, active_atypes_str, endfunc=_endfunc)
        win.SetSelection(cursel)
        win.Position(pos, (0, size.height))
        win.Popup()

    #==========#

    def UpdateList(self):
        # Purge last-sel-2-prio-buffer
        templpaths = [data[0] for data in self.templates]
        for templpath in list(conf.opt["print/lastSelPrio2Template"]):
            if templpath not in templpaths:
                conf.opt["print/lastSelPrio2Template"].pop(templpath, None)

        # Do update
        self.printlist.UpdateList(self.templates)

    def BuildATypeList(self, sel=0):
        # Clean print assignment types
        categories = conf.p.properties["categories"]
        active_atypes = set(categories.get_active_atypes())
        clean_atypes = []
        for atypes in conf.opt["print/lastAtypes"]:
            if atypes:
                atypes_set = set(atypes)
                if atypes_set == atypes_set.intersection(active_atypes):
                    clean_atypes.append(atypes)
        conf.opt["print/lastAtypes"] = clean_atypes

        # Build combo list items
        items = [""]  # <= always at start!
        for atypes in clean_atypes:
            items.append(", ".join(conf.ASSIGNMENT_TYPES.get(t, t)
                                   for t in atypes))

        # Update combobox items
        self.cb2.Freeze()
        self.cb2.Clear()
        for item in items:
            self.cb2.Append(item, imglib.bmp(r"atype"))
        if clean_atypes:
            self.cb2.Append(_("Clear list ..."), imglib.bmp(r"clear"))
        self.cb2.Select(sel)
        self.cb2.Thaw()
        self.printlist.SetFocus()

    #==========#

    def GetTemplatePath(self):
        item_id = self.printlist.GetFirstSelected()
        if item_id >= 0:
            return self.printlist.GetDataFromIndex(item_id)[0]
        return ""

    def GetSelectionPrio(self):
        return self.cb1.GetSelection()

    def GetATypes(self):
        sel = self.cb2.GetSelection()
        return sel and conf.opt["print/lastAtypes"][sel-1] or []

    def IsIgnoreFgBgColors(self):
        return bool(self.checkb1.GetValue())

    def IsSavePdf2Path(self):
        return bool(self.checkb2.GetValue())

    def OnOk(self, event):
        templpath = self.GetTemplatePath()
        if templpath:
            selprio = self.GetSelectionPrio()
            conf.opt["print/lastSelPrio2Template"][templpath] = selprio
            self.OnClose(event, wx.ID_OK)
        else:
            dlg = wx.MessageDialog(
                self, _("You must select a template!"),
                _("Information"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()

    def OnClose(self, event, returnid=None):
        conf.opt["dimensions"].save_dim(self)  # save dimension
        conf.opt["print/lastSelPrio"] = self.cb1.GetSelection()  # save last
        conf.opt["print/lastSelAtypes"] = self.cb2.GetSelection()  # save last

        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()


class ChoiceDatesDialog(wx.Dialog):
    def __init__(self, parent, printdata=[]):
        super().__init__(parent, -1, title=_("Print range"),
                         style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.printdata = sorted(printdata, key=lambda o: o.get_dt())

        # Determine low and high date, if there is data
        wxdtlow = wxdthigh = None
        if self.printdata:
            dlow = self.printdata[0].get_dt()
            dhigh = self.printdata[-1].get_dt()
            wxdtlow = basic.conv_pydt2wxdt(dlow)
            wxdthigh = basic.conv_pydt2wxdt(dhigh)

        # Create widgets
        stbox1 = wx.StaticBox(self)

        self.dpc1 = DatePickerCtrl(self, -1, style=wx.adv.DP_DROPDOWN)
        if wxdtlow:
            self.dpc1.SetValue(wxdtlow)

        self.st1 = wx.StaticText(self, -1, conf.SYM_ARROW_RIGHT)

        self.dpc2 = DatePickerCtrl(self, -1, style=wx.adv.DP_DROPDOWN)
        if wxdthigh:
            self.dpc2.SetValue(wxdthigh)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.dpc1, 0, wx.EXPAND | wx.RIGHT, 10)
        self.Box50.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        self.Box50.Add(self.dpc2, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box100 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box100.Add(self.Box50, 0, wx.EXPAND | wx.ALL, 3)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND | wx.ALL, 3)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND | wx.ALL, 3)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()

    #==========#

    def GetMinMaxDate(self):
        wxdt1 = self.dpc1.GetValue()
        date1 = basic.conv_wxdt2pydt(wxdt1)
        wxdt2 = self.dpc2.GetValue()
        date2 = basic.conv_wxdt2pydt(wxdt2, 23, 59, 59)
        return date1, date2

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()


class ConsoleDialog(wx.Dialog):
    def __init__(self, parent, title):
        super().__init__(parent, -1, title, (-1, -1), (500, 300),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent

        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyAll)

        self.console = aclib.ui.console.Console(self, "")

        self.BoxAll = wx.BoxSizer(wx.HORIZONTAL)
        self.BoxAll.Add(self.console, 1, wx.EXPAND | wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    #==========#

    def OnKeyAll(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            self.OnClose(None)
        event.Skip()

    def FitWindow2Text(self, charlength):
        diff = self.GetSize().width - self.console.GetSize().width
        width = self.console.GetTextExtent("W"*charlength)[0]
        w = min(width + diff + 15, 1000)
        h = int(w * 0.6)
        optsize = wx.Size(w, h)
        if self.GetSize() != optsize:
            self.SetSize(optsize)
        self.CenterOnParent()

    def OnClose(self, event):
        # Save dimension
        conf.opt["dimensions"].save_dim(self)
        self.Destroy()


class FilePickerDialog(wx.Dialog):
    def __init__(self, parent, title, path="",
                 wildcards=basic.get_fd_wildcards(0)):
        super().__init__(parent, -1, title,
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.path = path

        # Widgets
        stbox1 = wx.StaticBox(self, -1, "")

        self.st1 = wx.StaticText(self, -1, _("Path:"))
        self.fbrowse1 = wx.FilePickerCtrl(
            self, -1, self.path, wildcard=wildcards, size=(350, -1),
            style=wx.FLP_USE_TEXTCTRL | wx.FLP_OPEN | wx.FLP_SMALL)
        self.fbrowse1.GetTextCtrl().SetToolTip(
            _("If empty, a temporary path is used"))

        # Events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # Sizer
        self.Box100 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box100.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box100.Add(self.fbrowse1, 1, wx.EXPAND)

        self.Box500 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box500.Add(self.b1, 1, wx.EXPAND | wx.ALL, 5)
        self.Box500.Add(self.b2, 1, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 0, wx.EXPAND |
                        wx.LEFT | wx.RIGHT | wx.TOP, 2)
        self.BoxAll.Add(self.Box500, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()
        self.Fit()

        w, h = self.GetBestSize()
        self.SetMinSize((w, h))
        self.SetMaxSize((-1, h))

    #==========#

    def GetPath(self):
        return self.fbrowse1.GetPath().strip()

    def OnOk(self, event):
        self.OnClose(event)

    def OnClose(self, event):
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()
