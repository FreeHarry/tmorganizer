# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        tmogui.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    30.05.2017
Copyright:   (C) 2017-2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.6.0
OS:          Windows
===============================================================================

Usage:
This application provides to manage and organize Theocratic Meetings of
Jehovahs Witnesses.

"""

__version__ =  "1.6.0"
__date__ = "30.05.2017"
__author__ = "Hanöfner Harald"

import wx
import wx.lib.agw.aui as aui
import sys
import os
import re
import zipfile
import pickle
import time
import datetime
import glob
import shutil
import tempfile
import threading
import subprocess
import webbrowser
import io
import queue

import hhOptFile
import hhStatusbar
import hhGuiDimension
import hhProgressBar
import hhScrollMsgDlg
import hhMsgDlg
import hhCurry

import tmoglob  # load first; set global options and installing translation!!!
import tmodata
import tmoimg
import tmoparse
import optdlg
import propdlg
import scheduletree
import schedulepanel
import detailspanel
import allocationpanel
import printing
import mailing
import searchctrl
import studentmanager
import nodemanager
import nodelist
import importdlg
import meetingmanager
import absencemanager
import checkdlg
import allocdlg


_search_modes = {
    0:_("Search in all"),
    1:_("Search in open"),
    2:_("Search until end"),
    }


#=============================================================================#

class TMOWin(wx.Frame):
    def __init__(self, parent, title, pos=(-1, -1), size=(700, 500)):
        super().__init__(parent, -1, title, pos, size,
            style=wx.DEFAULT_FRAME_STYLE)

        self.parent = parent
        self.win_title = title  # current name in window titlebar
        self.is_modify = False  # modify state of open file
        self.globsel = {}  # buffer for current selections
        self.cur_year = datetime.datetime.today().year  # current year in toolbar
        self.threads = []  # buffer for active threads
        self.search_cols = []  # buffer for choosen filter columns in searchbar

        # menu and toolbar item buffer, to change item states
        self.m_items_std = []  # menu items; disabled if no project opened
        self.t_items_std = []  # toolbar items; disabled if no project opened
        self.mt_items_save = []  # menu and toolbar items for saving
        self.mt_items_toogle = [] # menu and toolbar items for details win
        self.notifyitem = None  # toolbar item for notification

        # set program icon
        appicon = os.path.join(tmoglob.appdir, r"app.ico")
        if os.path.exists(appicon):
            self.SetIcon(wx.Icon(appicon, wx.BITMAP_TYPE_ICO))

        # set menubar
        self.menuBar = wx.MenuBar()

        # menu 1
        self.menu1 = wx.Menu()
        self.menuBar.Append(self.menu1, _("File"))

        item = wx.MenuItem(self.menu1, -1, _("New...") + "\tCtrl+N")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.NewProject, item)

        self.menu1.AppendSeparator()
        item = wx.MenuItem(self.menu1, -1, _("Open...") + "\tCtrl+O")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.OpenProject, item)

        item = wx.MenuItem(self.menu1, -1, _("Close") + "\tCtrl+W")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.CloseProject, item)
        self.m_items_std.append(item)

        self.menu1.AppendSeparator()
        item = wx.MenuItem(self.menu1, -1, _("Save") + "\tCtrl+S")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.SaveProject, item)
        self.m_items_std.append(item)
        self.mt_items_save.append(item)

        item = wx.MenuItem(self.menu1, -1, _("Save as..."))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.SaveProjectAs, item)
        self.m_items_std.append(item)

        self.menu1.AppendSeparator()
        self.m1_submenu1 = wx.Menu()
        item = wx.MenuItem(self.menu1, -1, _("Print"), subMenu=self.m1_submenu1)
        self.menu1.Append(item)
        self.m_items_std.append(item)

        self.menu1.AppendSeparator()
        item = wx.MenuItem(self.menu1, -1, _("Project info..."))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowInfoWin, item)
        self.m_items_std.append(item)

        item = wx.MenuItem(self.menu1, -1, _("Project properties...") + "\tCtrl+E")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.EditProperties, item)
        self.m_items_std.append(item)

        self.menu1.AppendSeparator()
        item = wx.MenuItem(self.menu1, -1, _("Exit"))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.OnClose, item)

        self.menu2 = wx.Menu()
        self.menuBar.Append(self.menu2, _("Meetings"))

        item = wx.MenuItem(self.menu2, -1, _("Manage models..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.OpenModelManager, item)

        self.menu2.AppendSeparator()
        item = wx.MenuItem(self.menu2, -1, _("Add new meetings..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.AddNewMeetings, item)

        self.m2_submenu1 = self.build_m2_submenu1()
        item = wx.MenuItem(self.menu2, -1,
            _("Import LM-Meetings from .epub"), subMenu=self.m2_submenu1)
        self.menu2.Append(item)

        self.menu3 = wx.Menu()
        self.menuBar.Append(self.menu3, _("Assignments"))

        item = wx.MenuItem(self.menu3, -1, _("Manage..."))
        self.menu3.Append(item)
        self.Bind(wx.EVT_MENU, self.EditAssignments, item)

        self.menu4 = wx.Menu()
        self.menuBar.Append(self.menu4, _("Students"))

        item = wx.MenuItem(self.menu4, -1, _("Manage..."))
        self.menu4.Append(item)
        self.Bind(wx.EVT_MENU, self.EditStudents, item)

        item = wx.MenuItem(self.menu4, -1, _("Absences..."))
        self.menu4.Append(item)
        self.Bind(wx.EVT_MENU, self.EditAbsences, item)

        self.menu4.AppendSeparator()
        item = wx.MenuItem(self.menu4, -1, _("Import from other project..."))
        self.menu4.Append(item)
        self.Bind(wx.EVT_MENU, self.ImportStudentsFromProject, item)
        self.m_items_std.append(item)

        self.menu5 = wx.Menu()
        self.menuBar.Append(self.menu5, _("View"))

        item = wx.MenuItem(self.menu5, -1, _("Layout 1"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective1, item)
        item.Check(tmoglob.opt["perspective"][0] == 1)

        item = wx.MenuItem(self.menu5, -1, _("Layout 2"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective2, item)
        item.Check(tmoglob.opt["perspective"][0] == 2)

        item = wx.MenuItem(self.menu5, -1, _("Layout 3"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective3, item)
        item.Check(tmoglob.opt["perspective"][0] == 3)

        item = wx.MenuItem(self.menu5, -1, _("Layout 4"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective4, item)
        item.Check(tmoglob.opt["perspective"][0] == 4)

        item = wx.MenuItem(self.menu5, -1, _("Layout 5"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective5, item)
        item.Check(tmoglob.opt["perspective"][0] == 5)

        item = wx.MenuItem(self.menu5, -1, _("Layout 6"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective6, item)
        item.Check(tmoglob.opt["perspective"][0] == 6)

        item = wx.MenuItem(self.menu5, -1, _("Layout 7"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective7, item)
        item.Check(tmoglob.opt["perspective"][0] == 7)

        item = wx.MenuItem(self.menu5, -1, _("Layout free configurable"),
            kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspectiveFree, item)
        item.Check(tmoglob.opt["perspective"][0] == "free")

        self.menu5.AppendSeparator()
        item = wx.MenuItem(self.menu5, -1, _("Show details"),
            kind=wx.ITEM_CHECK)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleDetails, item)
        item.Check(tmoglob.opt["view/showDetails"])
        self.mt_items_toogle.append(item)

        self.menu5.AppendSeparator()
        item = wx.MenuItem(self.menu5, -1, _("Show grid style"),
            kind=wx.ITEM_CHECK)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ToogleGridStyle, item)
        item.Check(tmoglob.opt["view/showGrid"])

        item = wx.MenuItem(self.menu5, -1, _("Show zebra style"),
            kind=wx.ITEM_CHECK)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ToogleZebraStyle, item)
        item.Check(tmoglob.opt["view/showZebra"])

        self.menu6 = wx.Menu()
        self.menuBar.Append(self.menu6, _("Extras"))

        item = wx.MenuItem(self.menu6, -1, _("Settings..."))
        self.menu6.Append(item)
        self.Bind(wx.EVT_MENU, self.OpenOptionDlg, item)

        # menu 6
        self.menu7 = wx.Menu()
        self.menuBar.Append(self.menu7, _("Info"))

        item = wx.MenuItem(self.menu7, -1, _("Help") + "\tF1")
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnHelp, item)

        self.menu7.AppendSeparator()
        item = wx.MenuItem(self.menu7, -1, _("Homepage"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnOpenHomepage, item)

        item = wx.MenuItem(self.menu7, -1, _("Check for updates..."))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnCheckForUpdates, item)

        self.menu7.AppendSeparator()
        item = wx.MenuItem(self.menu7, -1, _("Jw.org"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnOpenJwOrg, item)

        self.menu7.AppendSeparator()
        item = wx.MenuItem(self.menu7, -1, _("About TMOrganizer..."))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnInfo, item)

        # set menu-Bar
        self.SetMenuBar(self.menuBar)

        # set status bar
        self.sb = hhStatusbar.Statusbar(self, 5)
        self.SetStatusBar(self.sb)
        self.SetStatusBarPane(-1)
        self.sb.Bind(wx.EVT_LEFT_DOWN, self.OnStatusBarMouseLeftDown)

        # create progress view
        self.g1 = wx.Gauge(self.sb, -1)
        self.sb.SetChild(0, self.g1)
        self.sb.ShowChildren(0, state=False)
        self.progressbar = hhProgressBar.GuiBar(wxgauge=self.g1)

        # set statusbar timer
        self.timer = wx.PyTimer(self.notifyTime)
        self.timer.Start(1000)
        self.notifyTime()
        self.sb.FitFields(4)  # initialize the field width for the timer

        # set window manager
        self.mgr = aui.AuiManager()
        self.mgr.SetManagedWindow(self)
        self.mgr.SetDockSizeConstraint(0.5, 0.5)

        # tree, list, panel, details
        self.schedulepanel = schedulepanel.SchedulePanel(self)
        self.scheduletree = self.schedulepanel.scheduletree
        self.schedulepanel.PrintSubmenu(self.m1_submenu1) # add print menu to file menu

        self.allocationpanel = allocationpanel.AllocationPanel(self)
        self.allocationlist = self.allocationpanel.allocationlist
        self.allocationlist.Bind(wx.EVT_LIST_ITEM_SELECTED, self.OnAListSelChanged)
        self.allocationlist.Bind(wx.EVT_LEFT_DOWN, self.OnAListSelChanged)
        self.allocationlist.Bind(wx.EVT_RIGHT_DOWN, self.OnAListSelChanged)

        self.nodelist = nodelist.NodeList(self)
        self.nodelist.Bind(wx.EVT_LIST_ITEM_SELECTED, self.OnNListSelChanged)
        self.nodelist.Bind(wx.EVT_LEFT_DOWN, self.OnNListSelChanged)
        self.nodelist.Bind(wx.EVT_RIGHT_DOWN, self.OnNListSelChanged)

        self.detailswin = detailspanel.DetailsPanel(self)

        # drag and drop from list to tree
        dtarget = scheduletree.TreeDropTarget(self.allocationlist)
        self.allocationlist.SetDropTarget(dtarget)
        self.allocationlist.Bind(wx.EVT_LIST_BEGIN_DRAG,
            self.scheduletree.OnBeginDrag)
        self.allocationlist.Bind(scheduletree.EVT_DRAG_OVER,
            self.scheduletree.OnDragOver)

        # handle scrolling over windows havn't focus
        wx.GetApp().Bind(wx.EVT_MOUSEWHEEL, self.OnAppMouseWheel)

        # set events
        self.Bind(wx.EVT_CLOSE, self.OnClose)

        # add toolbar
        self.tb1 = aui.AuiToolBar(self, -1, wx.DefaultPosition, wx.DefaultSize,
            agwStyle=aui.AUI_TB_OVERFLOW|aui.AUI_TB_TEXT|aui.AUI_TB_HORZ_TEXT)
        self.tb1.SetToolBitmapSize(wx.Size(16, 16))

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"file-new")
        self.tb1.AddSimpleTool(idn, "", bmp, _("New...") + " (Ctrl+N)")
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.NewProject, id=idn)

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"file-open")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Open...") + " (Ctrl+O)")
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.OpenProject, id=idn)

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"file-save")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Save") + " (Ctrl+S)")
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.SaveProject, id=idn)
        self.t_items_std.append(idn)
        self.mt_items_save.append(idn)

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"file-close")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Close") + " (Ctrl+W)")
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.CloseProject, id=idn)
        self.t_items_std.append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = tmoimg.bmp(r"print")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Print..."))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.PrintNodes, id=idn)
        self.tb1.SetToolDropDown(idn, True)
        self.t_items_std.append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = tmoimg.bmp(r"project-info")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Project info..."))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.ShowInfoWin, id=idn)
        self.t_items_std.append(idn)

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"properties")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Project properties...") + " (Ctrl+E)")
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.EditProperties, id=idn)
        self.t_items_std.append(idn)

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"preferences")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Settings..."))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.OpenOptionDlg, id=idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = tmoimg.bmp(r"details")
        self.tb1.AddCheckTool(idn, "", bmp, bmp, _("Show details"))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.tb1.ToggleTool(idn, tmoglob.opt["view/showDetails"])
        self.Bind(wx.EVT_TOOL, self.ToggleDetails, id=idn)
        self.t_items_std.append(idn)
        self.mt_items_toogle.append(idn)

        self.tb1.AddSeparator()
        idn = self.notifyitem = wx.NewId()
        bmp = tmoimg.bmp(r"notify")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Send pending notifications..."))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.NotifyPendingStudents, id=idn)
        self.t_items_std.append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = tmoimg.bmp(r"view-tree")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Fold/unfold tree"))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.FoldUnfoldTree, id=idn)
        self.t_items_std.append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        label = _("Current year:")
        self.tb1.AddLabel(idn, label, self.tb1.GetTextExtent(label)[0])

        self.sc1 = wx.SpinCtrl(self.tb1, -1, "", size=(60, -1),
            style=wx.SP_ARROW_KEYS|wx.TE_PROCESS_ENTER)
        self.sc1.SetRange(2016, 2099)
        self.sc1.SetValue(self.cur_year)
        self.sc1.Bind(wx.EVT_SPINCTRL, self.OnSpinButton)
        self.sc1.Bind(wx.EVT_TEXT_ENTER, self.OnSpinButton)
        self.tb1.AddControl(self.sc1, _("Current Year:"))

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"today")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Select the current week"))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.SelectNodes, id=idn)
        self.tb1.SetToolDropDown(idn, True)
        self.t_items_std.append(idn)

        self.tb1.AddSeparator()
        self.searchc1 = searchctrl.SearchCtrl(self.tb1, size=(200, -1))
        self.searchc1.SetToolTip(_("Apply with ENTER for searching"))
        self.searchc1.SetDescriptiveText(
            _search_modes[tmoglob.opt["tree/searchOpt"]["mode"]])
        self.searchc1.SetMenu(wx.Menu())
        self.searchc1.Bind(wx.EVT_SEARCHCTRL_SEARCH_BTN, self.OnSetSearchMenu)
        self.searchc1.Bind(wx.EVT_TEXT_ENTER, self.MarkAllMatches)
        self.searchc1.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, self.ClearAllMatches)
        self.tb1.AddControl(self.searchc1, _("Search:"))

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"sel-columns")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Choose search columns"))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.OnSetColumns, id=idn)
        self.OnSetColumns(None, idn)  # initialize state
        self.t_items_std.append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = tmoimg.bmp(r"mark-all")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Mark all matches"))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.MarkAllMatches, id=idn)
        self.t_items_std.append(idn)

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"find-prev")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Previous match"))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.Go2PrevMatch, id=idn)
        self.t_items_std.append(idn)

        idn = wx.NewId()
        bmp = tmoimg.bmp(r"find-next")
        self.tb1.AddSimpleTool(idn, "", bmp, _("Next match"))
        self.tb1.SetToolDisabledBitmap(idn, bmp.ConvertToDisabled())
        self.Bind(wx.EVT_TOOL, self.Go2NextMatch, id=idn)
        self.t_items_std.append(idn)

        idn = wx.NewId()
        label = ""
        self.match_num_label = self.tb1.AddLabel(idn, label)
        self.tb1.Realize()

        # add toolbar panes
        self.mgr.AddPane(self.tb1,
            aui.AuiPaneInfo().ToolbarPane().Top().
            MinSize((-1, 0)).
            Dockable(False).
            Floatable(False).
            NotebookDockable(False).
            Gripper(False).
            Caption(_("Main toolbar")).
            Name("ToolBar1"))

        # save/create empty window layout (perspective)
        self.perspective0 = self.mgr.SavePerspective()

        # add further panes
        self.mgr.AddPane(self.schedulepanel,
            aui.AuiPaneInfo().CenterPane().
            Maximize().
            CaptionVisible(True).
            CloseButton(False).
            MinSize((400, 300)).
            Floatable(False).
            Dockable(False).
            NotebookDockable(False).
            Caption("").
            Name("SchedulePanel"))

        self.mgr.AddPane(self.allocationpanel,
            aui.AuiPaneInfo().Right().
            CaptionVisible(True).
            CloseButton(False).
            MinSize((100, 100)).
            BestSize((300, 150)).
            Floatable(False).
            Dockable(False).
            NotebookDockable(False).
            Caption("").
            Name("AllocationPanel"))

        self.mgr.AddPane(self.nodelist,
            aui.AuiPaneInfo().Right().
            CaptionVisible(True).
            CloseButton(False).
            MinSize((100, 100)).
            BestSize((300, 150)).
            Floatable(False).
            Dockable(False).
            NotebookDockable(False).
            Caption("").
            Name("NodePanel"))

        self.mgr.AddPane(self.detailswin,
            aui.AuiPaneInfo().Bottom().
            CaptionVisible(True).
            CloseButton(False).
            MinSize((100, 100)).
            BestSize((300, 150)).
            Floatable(False).
            Dockable(False).
            NotebookDockable(False).
            Caption("").
            Name("DetailsPanel"))

        # save/create standard layouts (perspectives)
        self.mgr.MaximizePane(self.mgr.GetPane(self.schedulepanel))
        self.mgr.RestorePane(self.mgr.GetPane(self.schedulepanel))
        self.perspective1 = self.mgr.SavePerspective()

        self.mgr.GetPane(self.nodelist).Bottom()
        self.perspective2 = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Left()
        self.perspective3 = self.mgr.SavePerspective()

        self.mgr.GetPane(self.nodelist).Left()
        self.perspective4 = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Bottom()
        self.mgr.GetPane(self.nodelist).Bottom()
        self.perspective5 = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Right().Layer(2)
        self.mgr.GetPane(self.detailswin).Bottom().Layer(1)
        self.perspective6 = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Left().Layer(2)
        self.perspective7 = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Floatable(True).Dockable(True).Left()
        self.mgr.GetPane(self.nodelist).Floatable(True).Dockable(True).Bottom()
        self.mgr.GetPane(self.detailswin).Floatable(True).Dockable(True).Bottom()
        self.perspectiveFree = self.mgr.SavePerspective()

        # set empty layout (perspective) as startup default
        self.mgr.LoadPerspective(self.perspective0, False)

        # load/set last dimension and perspective
        self.SetMinSize(self.GetSize())
        self.Fit()
        tmoglob.opt["dimensions"] = hhGuiDimension.Dimension(
            tmoglob.opt["dimensions"])
        tmoglob.opt["dimensions"].load_dim(self)
        tmoglob.opt["dimensions"].load_dim(self.mgr)

        # load/set current perspective
        if not tmoglob.opt["perspective"][1]:
            tmoglob.opt["perspective"] = [1, self.perspective1]  # layout 1

        self.HideMainView()  # default is hide; if no project is opened

        # additional events
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # buffer for initial start functions
        start_func = []

        # add 'check updates'-method to start buffer
        if tmoglob.opt["general/autoUpdCheck"]:
            start_func.append([self.OnCheckForUpdates, (None, True)])

        # add 'open project from cmd or last file'-method to start buffer
        if len(sys.argv) > 1:
            start_func.append([self.OpenProjectDirect,
                (sys.argv[1],)])
        elif tmoglob.opt["lastFile"][0] and tmoglob.opt["lastFile"][1]:
            start_func.append([self.OpenProjectDirect,
                (tmoglob.opt["lastFile"][1],)])

        # do start initial functions
        def execute_start_func():
            for func, args in start_func:
                func(*args)
        wx.CallAfter(execute_start_func)

    #=========================================================================#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ShiftDown() and key == wx.WXK_F3:
            self.Go2PrevMatch(event)
        elif key == wx.WXK_F3:
            self.Go2NextMatch(event)
        elif key == wx.WXK_F7:
            self.searchc1.SetFocus()
            self.searchc1.SetInsertionPointEnd()
        elif key == wx.WXK_F9:
            if self.schedulepanel.IsShown():
                centerpane = self.mgr.GetPane(self.schedulepanel)
                if centerpane.IsMaximized():
                    self.mgr.RestorePane(centerpane)
                else:
                    self.mgr.MaximizePane(centerpane)
                self.UpdateMainView(tree=False)
        event.Skip()

    def OnAppMouseWheel(self, event):
        if tmoglob.opt["general/advScroll"]:
            win2point, mousepoint = wx.FindWindowAtPointer()
            if win2point and win2point.IsEnabled() and not win2point.HasFocus():
                rotation = event.GetWheelRotation()
                lines = event.GetLinesPerAction()
                if hasattr(win2point, "ScrollList"):
                    if isinstance(win2point, tmoglob.ext_scrolling_wins):
                        win2point.ScrollList(0, -rotation)
                        return
                elif hasattr(win2point, "ScrollLines"):
                    if not isinstance(win2point, tmoglob.ext_scrolling_wins):
                        win2point = win2point.GetParent()
                    if isinstance(win2point, tmoglob.ext_scrolling_wins):
                        direction = rotation < 0
                        win2point.ScrollLines(lines and direction or -lines)
                        return
        event.Skip()

    def OnStatusBarMouseLeftDown(self, event):
        field = self.sb.GetFieldToPoint(event.GetPosition())
        if field == 3:
            self.EditStudyAllocSettings(None)
        event.Skip()

    def OnSpinButton(self, event):
        event.Skip()
        year = self.sc1.GetValue()
        if year == self.cur_year:
            return

        # year doesn't exist; detect next available year in selected direction
        yearlist = sorted(tmoglob.p.meetings.get2years().keys())
        if year not in yearlist:
            year = tmoglob.get_neighbor_value(yearlist, year,
                (year > self.cur_year))

        # year exist; set it
        if year in yearlist:
            self.Go2FirstMeetingOfYear(year)
        else:
            wx.CallAfter(self.sc1.SetValue, self.cur_year)  # reset if needful
            wx.CallAfter(self.scheduletree.SetFocus)

    def OnAListSelChanged(self, event):
        event.Skip()
        def _reset():
            sel = self.allocationlist.GetSelections()
            sel = sel[0] if len(sel) == 1 else None
            lastsel = self.globsel.get("alist")
            if sel != lastsel:
                self.globsel = {"alist":sel}
                self.UpdateMainView(tree=False, alist=False)
        wx.CallAfter(_reset)

    def OnNListSelChanged(self, event):
        event.Skip()
        def _reset():
            sel = self.nodelist.GetSelections()
            sel = sel[0] if len(sel) == 1 else None
            lastsel = self.globsel.get("nlist")
            if sel != lastsel:
                self.globsel = {"nlist":sel}
                self.UpdateMainView(tree=False, alist=False, nlist=False)
        wx.CallAfter(_reset)

    #=========================================================================#

    def start_threads(self):
        # Threads are only activ at a open project! Will be closed/restarted
        # at closing/opening projects
        # load bitmaps outside threads; inside loading can cause a crash
        self.notify_bmp1 = tmoimg.bmp(r"notify")
        self.notify_bmp2 = tmoimg.bmp(r"notify-green")

        # build threads
        self.threads = []
        for func in (self.NotifyAutomatic,):
            new_thread = tmoglob.MonitorThread(target=func)
            new_thread.daemon = True
            new_thread.start()
            self.threads.append(new_thread)

    def terminate_threads(self):
        for t in self.threads:
            t.terminate()
            t.join()
        self.threads = []

    #=========================================================================#

    def notifyTime(self):
        st = tmoglob.uts(time, tmoglob.dt_form_std_long)
        self.sb.SetStatusText(st, 4)

    def getCurWorkDir(self):
        return tmoglob.opt["lastDir"]

    def setProgress(self, curval=0, maxval=0, reset=False):
        if maxval:
            self.progressbar.reset(maxval)
            self.g1.Show()
            self.g1.Refresh()
        elif reset:
            self.g1.Hide()
        else:
            self.progressbar.set(curval)

    def build_m2_submenu1(self):
        submenu = wx.Menu()

        item = wx.MenuItem(submenu, -1, _("Auto detect language..."))
        submenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ImportLMMeetings, item)

        submenu.AppendSeparator()
        tparser = [(tmoglob.get_lang_name(p), p) for p in tmoparse.tp_models]
        for n, p in sorted(tparser, key=lambda x:x[0]):
            item = wx.MenuItem(submenu, -1, "{}...".format(n))
            submenu.Append(item)
            self.Bind(wx.EVT_MENU, hhCurry.right(self.ImportLMMeetings, p),
                item)

        return submenu

    def create_backup(self, fname):
        fpath = os.path.join(tmoglob.appdir, fname)
        try:
            # check backup dirs
            checkdir = os.path.dirname(fpath).lower()
            backupdirs = []
            for bpath in tmoglob.opt["backup/dirs"]:
                # check computername, if it given
                if "::" in bpath:
                    computer, bpath = bpath.split("::", 1)
                    cur_computer = str(
                        os.environ.get("COMPUTERNAME", "").lower())
                    if computer.lower() != cur_computer:
                        continue
                # check path
                bpath = bpath.strip()
                if bpath and not bpath.startswith("#"):
                    bpath = tmoglob.get_abs_dir(bpath)
                    # if file is a already backup file, pass backup creating
                    if checkdir.startswith(bpath.lower()):
                        return
                    backupdirs.append(bpath)

            # save file to backupdir(s) if they given
            maxnum = tmoglob.opt["backup/maxnum"]
            for backupdir in backupdirs:
                # create backup root
                if maxnum and not os.path.exists(backupdir):
                    os.makedirs(backupdir)

                if backupdir and os.path.exists(backupdir):
                    # subdir
                    path, ext = os.path.splitext(fpath)
                    dir, name = os.path.split(path)

                    # create backup dir with subroot
                    path_wo_drive = os.path.splitdrive(path)[-1].lstrip("\/")
                    filebackupdir = os.path.join(backupdir, path_wo_drive)
                    if maxnum and not os.path.exists(filebackupdir):
                        os.makedirs(filebackupdir)

                    # check if last file would changed
                    bfiles = glob.glob(r"%s\*.backup.tmo" % filebackupdir)
                    bfiles = sorted(bfiles, key=lambda x: os.path.getmtime(x))

                    # create new backup, if file was changed
                    if maxnum:
                        if not bfiles or int(os.path.getmtime(fname)) != \
                             int(os.path.getmtime(bfiles[-1])):
                            dt = tmoglob.uts(time, "%y.%m.%d_%H-%M-%S")
                            backupfname = os.path.join(filebackupdir,
                                "%s_%s.backup.tmo" % (name, dt))
                            shutil.copy2(fname, backupfname)
                            bfiles.append(backupfname)

                    # delete existing files until max num; start by the oldest
                    while bfiles and len(bfiles) > maxnum:
                        tmoglob.remove_path(bfiles.pop(0))

        except Exception as err:
            msgdlg = wx.MessageDialog(self,
                _("Backup creation error:") + "\n%s" % err,
                _("Backup error"), wx.OK|wx.ICON_ERROR)
            msgdlg.ShowModal()

    #=========================================================================#

    def ShowInfoWin(self, event):
        categories = tmoglob.p.properties["categories"]
        students = tmoglob.p.students

        # collect stundent groups
        groups = dict((g, 0) for g in categories.sgroups)
        for student in students:
            for group in student.groups:
                groups.setdefault(group, 0)
                groups[group] += 1

        # build student group html string
        cell = "<tr><td>{}:</td><td>{}</td></tr>"
        gcells = []
        for group, amount in tmoglob.tol_sorted(groups.items()):
            group = tmoglob.student_groups.get(group, group)
            gcells.append(cell.format(group, amount))

        # build assignment-typ/study-category correlation string
        rcells = []
        studycat2atypes = categories.get_studycat2atypes()
        for atype in tmoglob.tol_sorted(studycat2atypes):
            studycat = tmoglob.study_categories.get(
                studycat2atypes[atype], _("None"))
            atype_str = tmoglob.alloc_types.get(atype, atype or _("None"))
            rcells.append(cell.format(atype_str, studycat))

        # build variable mapping
        mapping = {
            "db_version": "%s" % tmoglob.p.get_version(True),
            "meetings": "%i" % len(tmoglob.p.meetings),
            "nodes": "%i" % len(tmoglob.p.meetings.filter_nodes()),
            "sgroups": "%i" % len(categories.sgroups),
            "atypes": "%i" % len(categories.atypes),
            "relations": "%i" % len(categories.atype_rel),
            "models": "%i" % len(tmoglob.p.mmodels.models),
            #
            "students": "%i" % len(students),
            "active": "%i" % len(students.get_active()),
            "inactive": "%i" % len(students.get_inactive()),
            "male": "%i" % len(students.get_males()),
            "female": "%i" % len(students.get_females()),
            "undefined": "%i" % len(students.get_undefined()),
            "groups": "\n".join(gcells),
            "atype_studycat_relations": "\n".join(rcells),
            }

        # replace variables
        replacer = tmoglob.VariableReplacer(0, escape_var_chars=False)
        replacer.set_mapping(mapping)
        htmlmsg = replacer.replace(tmoglob.project_info_template)[0]

        # show message
        title = _("Project info")
        dlg = hhScrollMsgDlg.ScrolledMessageDialog(self, title, htmlmsg,
            msgmode="WEBVIEW", size=(400, 400))
        dlg.SetFont(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT))
        dlg.CenterOnParent()
        dlg.ShowModal()

    def OpenOptionDlg(self, event):
        cur_lang = tmoglob.lang

        dlg = optdlg.OptionDlg(self, _("Settings"))
        if dlg.ShowModal() == wx.ID_OK:
            if tmoglob.p:
                # update view
                self.UpdateMainView()
                self.schedulepanel.ResetCopyBuffer()
                tmoglob.opt.save()  # write options back now
        dlg.Destroy()

        # check language modification
        if cur_lang != tmoglob.lang:
            msgdlg = wx.MessageDialog(self,
                _("You have chosen a different language.\n"
                "TMOrganizer will now restart!"),
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()

            # do restart
            self.OnClose(None, True)

    def OpenModelManager(self, event):
        dlg = meetingmanager.MeetingModelManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.SetModify()

        dlg.Destroy()

    def EditProperties(self, event, page=None):
        if tmoglob.p:
            properties = tmoglob.p.properties
            dlg = propdlg.PropertiesDialog(self, properties, page)
            if dlg.ShowModal() == wx.ID_OK:
                if dlg.is_modify:
                    self.UpdateMainView(tree_only_refresh=True)
                    self.SetModify()
                    self.schedulepanel.ResetCopyBuffer()
            dlg.Destroy()

    def EditStudyAllocSettings(self, event):
        if tmoglob.p:
            categories = tmoglob.p.properties["categories"]
            studycat2atypes = categories.get_studycat2atypes()
            dlg = propdlg.StudyAllocSettingDialog(self,
                studycat2atypes=studycat2atypes)
            if dlg.ShowModal() == wx.ID_OK:
                new_studycat2atypes = dlg.GetStudyCat2Atypes()
                if new_studycat2atypes != studycat2atypes:
                    categories.set_studycat2atypes(new_studycat2atypes)
                    self.schedulepanel.UpdateStatusbarInfo2Item()
                    self.SetModify()
            dlg.Destroy()

    def EditAssignments(self, event):
        dlg = nodemanager.ManageNodeDialog(self)
        dlg.ShowModal()

        if dlg.is_modify:
            self.UpdateMainView()
            self.SetModify()
            self.schedulepanel.ResetCopyBuffer()
        else:
            # update statusbar; because of potential changes resulting from a
            # subordinate call of studyeditdlg (e.g. study category changed)
            self.schedulepanel.UpdateStatusbarInfo2Item()

        dlg.Destroy()

    def EditStudents(self, event):
        dlg = studentmanager.ManageStudentDialog(self)
        dlg.ShowModal()

        if dlg.is_modify:
            self.UpdateMainView(tree_only_refresh=True)
            self.SetModify()
        dlg.Destroy()

    def EditAbsences(self, event):
        dlg = absencemanager.ManageAbsenceDialog(self)
        dlg.ShowModal()

        if dlg.is_modify:
            self.UpdateMainView(tree_only_refresh=True)
            self.SetModify()
        dlg.Destroy()

    #=========================================================================#

    def QuickAllocate(self, aagents):
        sellevels = self.scheduletree.GetSelectedLevels()
        if not len(sellevels):
            msgdlg = wx.MessageDialog(self,
                _("No selection in the Meeting tree.\n"
                "Please select at least one object!"),
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()
            return

        modified = False
        level = sellevels[0]
        adlg, go_forward, auto, pos, apos = None, True, False, 0, 0
        while True:
            # retrieve the allocation agent one after another in cycle. It also
            # do skipping absent students in any case!
            visited = 0
            while True:
                try:
                    aagent = aagents[apos]
                except IndexError:
                    apos, aagent = 0, aagents[0]
                apos += 1
                visited += 1
                isabsent = aagent.s.get_absence(level.data.get_dt())
                if not isabsent or visited > len(aagents):
                    break

            skip = visited > len(aagents)
            if not skip:
                # build allocation agent objects
                curitem = self.scheduletree.LevelToItem(level)
                if not auto:
                    self.scheduletree.SetCurrentItem(curitem)
                    self.scheduletree.EnsureVisible(curitem)
                dragdata = scheduletree.get_aagent(aagent)
                dropdata = scheduletree.get_aagent(level.data)

                # show the allocation dialog and obtain results
                if not adlg:
                    adlg = allocdlg.AllocDialog(self.scheduletree, dragdata,
                        dropdata, True)
                else:
                    adlg.InitializeAll(dragdata, dropdata)

                # get and evaluate dialog results
                if not auto:
                    result = adlg.ShowModal()
                    go_forward, newnode = True, None
                    if result == allocdlg.ID_PREVIOUS:
                        go_forward = False
                    elif result == allocdlg.ID_OK_PREVIOUS:
                        go_forward, newnode = False, adlg.GetNode()
                    elif result == allocdlg.ID_OK_NEXT:
                        newnode = adlg.GetNode()
                    elif result == allocdlg.ID_NEXT:
                        pass
                    elif result == allocdlg.ID_AUTO:
                        newnode = adlg.GetNode()
                        auto = True  # automatic is ON
                    else:
                        break
                    adlg.Hide()
                else:
                    go_forward, newnode = True, adlg.GetNode()

                # update node and views
                if newnode is not None:
                    # check if original student is allocated; if wasn't,
                    # decrease the aagent-pos, for using the current student
                    # once again at next allocating cycle
                    names = newnode.assistants.union([newnode.name])
                    if not aagent.s.name in names:
                        apos -= 1

                    # similar update concept as in scheduletree.ApplyDropData!
                    self.scheduletree.UpdateNode(newnode, dropdata.n)
                    tmoglob.p.meetings.reset_all()
                    self.scheduletree.RefreshItem(curitem)
                    modified = True

            # go to next pos and level
            try:
                if go_forward:
                    level = sellevels[pos+1]
                    pos += 1
                else:
                    if not pos:
                        raise IndexError
                    level = sellevels[pos-1]
                    pos -= 1
            except IndexError:
                if auto:
                    break  # finsih without message at automatic mode
                if adlg:
                    adlg.Show()
                if not go_forward:
                    msg = _("Start of selection reached!")
                else:
                    msg = _("End of selection reached!")
                msgdlg = wx.MessageDialog(adlg or self.scheduletree, msg,
                    _("Information"), wx.OK|wx.CANCEL|wx.ICON_INFORMATION)
                if msgdlg.ShowModal() != wx.ID_OK:
                    break

        # close dialog and reselect objects
        if adlg and adlg:
            adlg.Destroy()

        # update remain views and buffer at allocation finish
        if modified:
            self.UpdateMainView(tree=False)
            self.SetModify(True)
        self.scheduletree.SetFocus()

    #=========================================================================#

    def UpdateScheduleTree(self):
        # update schedule panel
        self.schedulepanel.UpdateTree(self.cur_year)

    def UpdateAllocationList(self):
        # update allocation panel
        self.allocationpanel.UpdateList()

        # update caption afterwards; because of correct indication of
        # student number
        num = self.allocationlist.GetItemCount()
        gender = tmoglob.opt["alist/gender"]
        log_op = tmoglob.opt["alist/sgroupsLogicOp"]
        op_sep = " {} ".format(log_op and _("and") or _("or"))
        sel_sgroups = tmoglob.opt["alist/sgroupsSel"]
        std_sgroups = tmoglob.student_groups
        sgroups = set(g for g, v in sel_sgroups.items() if v)

        if tmoglob.p:
            # remove potential obsolete sgroups; clear up
            categories = tmoglob.p.properties["categories"]
            sgroups.intersection_update(categories.get_active_sgroups())

        if sgroups:
            sgroupnames = []
            for g in tmoglob.tol_sorted(sgroups):
                gname = std_sgroups.get(g, g)
                if sel_sgroups[g] == 2:
                    gname = "!{}!".format(gname)
                sgroupnames.append("'{}'".format(gname))
            sgroupstr = op_sep.join(sgroupnames)
        else:
            sgroupstr = _("All")

        caption = _("Students")
        if gender == 1:
            caption = _("Male students")
        elif gender == 2:
            caption = _("Female students")
        caption += " [{}, {}]".format(num, sgroupstr)

        self.mgr.GetPane(self.allocationpanel).Caption(caption)

    def UpdateNodeList(self):
        name = ("", "")

        # get name from allocation list selection
        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                data = self.allocationlist.GetDataFromIndex(item)
                name = data.s.name

        # get name from schedule tree selection, if fails from above
        if not max(name):
            node = self.scheduletree.GetSelectedLevelData()
            if node:
                name = node.name

        # fill nodelist with nodes to name, if there is one. Otherwise fill it
        # with all selected nodes.
        if max(name):
            nodeset = set(tmoglob.p.meetings.get_nodes2name(name))
            nodeset.update(tmoglob.p.meetings.get_nodes2assistant(name))
            self.nodelist.SetAssistantChecker(name)
            caption = _("Assignments [{num}, {name}]").format(
                num=len(nodeset), name=tmoglob.joinname(name))
        else:
            self.nodelist.SetAssistantChecker(None)
            nodeset = []
            if not node:
                caption = _("Assignments [{num}, {name}]").format(
                    num=self.scheduletree.GetSelectedItemsCount(),
                    name=_("Unspecific selection"))
            else:
                caption = _("Assignments [{num}, {name}]").format(
                    num=0, name=_("No name"))

        # update node panel
        self.nodelist.UpdateList(nodeset)
        self.mgr.GetPane(self.nodelist).Caption(caption)

    def UpdateDetails(self):
        if not self.mgr.GetPane(self.detailswin).IsShown():
            return

        combi = None
        from_alist = False

        # get data from allocation list selection
        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                from_alist = True
                aagent = self.allocationlist.GetDataFromIndex(item)
                combi = tmodata.Combi(aagent.s, aagent.n)

        # get data from node list selection
        elif self.globsel.get("nlist") is not None:
            item = self.nodelist.GetFirstSelected()
            if item != -1:
                combi = self.nodelist.GetDataFromIndex(item).get_as_combi()

        # get data from schedule tree selection, if fails from above
        if combi is None:
            node = self.scheduletree.GetSelectedLevelData()
            if node:
                combi = node.get_as_combi()

        # build details and caption
        if combi:
            mapping = combi.get_unique_attr(True)
            replacer = tmoglob.VariableReplacer(0, escape_var_chars=True)
            replacer.set_mapping(mapping)

            if from_alist:
                # set details dependent to allocation list
                msg, used_vars = replacer.replace(tmoglob.details_s_template)
                title = combi.s.get_name_str()
            else:
                # set details dependent to schedule tree
                if combi.n.get_block():
                    msg, used_vars = replacer.replace(
                        tmoglob.details_n_template_with_blocker)
                else:
                    msg, used_vars = replacer.replace(
                        tmoglob.details_n_template)

                dtstr = tmoglob.uts(combi.n.get_exact_dt(),
                    tmoglob.dt_form_node)
                room = combi.n.get_room_str()
                typ = combi.n.get_type_str() or _("No type")
                minutes = combi.n.get_minutes_str()

                values = [dtstr, room, typ]
                if minutes:
                    values.append(minutes)
                title = " – ".join(values)

            caption = _("Details [{title}]").format(title=title)
        else:
            msg = ""
            caption = _("Details [{title}]").format(
                title=_("Unspecific selection"))

        # update detail panel
        self.detailswin.SetPage(msg)
        self.mgr.GetPane(self.detailswin).Caption(caption)

    def UpdateMainView(self, tree=True, alist=True, nlist=True, details=True,
         tree_only_refresh=False):
        self.ResetMainViewPaneCaptions(tree, alist, nlist, details)
        if tmoglob.p:
            if tree:
                if tree_only_refresh:
                    self.scheduletree.RefreshTreeSelection()
                else:
                    self.ResetGlobalSelectionBuffer()
                    self.UpdateScheduleTree()
                self.match_num_label.SetLabel("")  # clear match number label
            if alist:
                self.UpdateAllocationList()
            if nlist:
                self.UpdateNodeList()
            if details:
                self.UpdateDetails()

            self.schedulepanel.UpdateStatusbarInfo2Item()
        self.mgr.Update()

    def ShowMainView(self):
        self.mgr.LoadPerspective(self.perspective0, False)  # first reset to empty
        self.mgr.LoadPerspective(tmoglob.opt["perspective"][1])
        if not self.schedulepanel.IsShown():
            self.ShowPerspective1(None)
        self.mgr.GetPane(self.detailswin).Show(tmoglob.opt["view/showDetails"])
        self.mt_items_toogle[0].Check(tmoglob.opt["view/showDetails"])
        self.tb1.ToggleTool(self.mt_items_toogle[1], tmoglob.opt["view/showDetails"])
        self.ResetGlobalSelectionBuffer()
        self.ResetMainViewPaneIcons()
        self.ResetMenuAndToolbarStates(True)
        self.UpdateMainView()

    def HideMainView(self):
        if self.schedulepanel.IsShown():
            tmoglob.opt["perspective"][1] = self.mgr.SavePerspective()
            self.mgr.LoadPerspective(self.perspective0)
        self.ResetMenuAndToolbarStates(False)

    def ResetMenuAndToolbarStates(self, state):
        for item in self.m_items_std:
            item.Enable(state)
        for item in self.t_items_std:
            self.tb1.EnableTool(item, state)
        for menu in (1, 2, 3, 4):
            self.menuBar.EnableTop(menu, state)
        self.sc1.Enable(state)
        self.searchc1.Enable(state)
        self.SetModify(self.is_modify)

    def ResetMainViewPaneIcons(self):
        self.mgr.GetPane(self.schedulepanel).Icon(
            tmoimg.bmp(r"mnode"))
        self.mgr.GetPane(self.allocationpanel).Icon(
            tmoimg.bmp(r"group-male_female"))
        self.mgr.GetPane(self.nodelist).Icon(
            tmoimg.bmp(r"jnode-std"))

    def ResetMainViewPaneCaptions(self, tree=True, alist=True, nlist=True,
         details=True):
        # allocation panel
        if alist:
            caption = _("Students")
            self.mgr.GetPane(self.allocationpanel).Caption(caption)

        # schedulepanel panel
        if tree:
            caption = _("Meetings")
            self.mgr.GetPane(self.schedulepanel).Caption(caption)

        # nodelist panel
        if nlist:
            caption = _("Assignments [Unspecific selection]")
            self.mgr.GetPane(self.nodelist).Caption(caption)

        # details panel
        if details:
            caption = _("Details [Unspecific selection]")
            self.mgr.GetPane(self.detailswin).Caption(caption)

    def ResetMatchNumLabel(self, label=""):
        self.match_num_label.SetLabel(label)
        min_size = (self.tb1.GetTextExtent(label)[0], -1)
        self.match_num_label.SetMinSize(min_size)
        self.tb1.Realize()
        self.mgr.Update()

    def ResetGlobalSelectionBuffer(self):
        self.globsel = {}

    def SetModify(self, state=True):
        self.is_modify = state
        self.mt_items_save[0].Enable(state)
        self.tb1.EnableTool(self.mt_items_save[1], state)
        self.tb1.Realize()

    #=========================================================================#

    def ShowPerspective1(self, event):
        tmoglob.opt["perspective"] = [1, self.perspective1]
        self.ShowMainView()

    def ShowPerspective2(self, event):
        tmoglob.opt["perspective"] = [2, self.perspective2]
        self.ShowMainView()

    def ShowPerspective3(self, event):
        tmoglob.opt["perspective"] = [3, self.perspective3]
        self.ShowMainView()

    def ShowPerspective4(self, event):
        tmoglob.opt["perspective"] = [4, self.perspective4]
        self.ShowMainView()

    def ShowPerspective5(self, event):
        tmoglob.opt["perspective"] = [5, self.perspective5]
        self.ShowMainView()

    def ShowPerspective6(self, event):
        tmoglob.opt["perspective"] = [6, self.perspective6]
        self.ShowMainView()

    def ShowPerspective7(self, event):
        tmoglob.opt["perspective"] = [7, self.perspective7]
        self.ShowMainView()

    def ShowPerspectiveFree(self, event):
        tmoglob.opt["perspective"] = ["free", self.perspectiveFree]
        self.ShowMainView()

    def FoldUnfoldTree(self, event):
        if not self.schedulepanel.IsShown():
            return

        self.scheduletree.Freeze()

        # search all folded and unfolded items
        folded = []
        unfolded = []
        for item, level in self.scheduletree.IterTree():
            if level.children:
                if self.scheduletree.IsExpanded(item):
                    folded.append(item)
                else:
                    unfolded.append(item)

        # do folding/unfolding
        if not folded:
            self.scheduletree.SmartExpand()
        elif unfolded:
            for item in unfolded:
                self.scheduletree.Expand(item)  # expand all items
        else:
            for item, level in self.scheduletree.IterChildren():
                self.scheduletree.Collapse(item) # collapse only top items

        # ensure the selection is visible
        selitems = self.scheduletree.GetSelectedItems()
        if selitems and self.scheduletree.IsSelected(selitems[0]):
            self.scheduletree.EnsureVisible(selitems[0])

        self.scheduletree.Thaw()

    def ToggleDetails(self, event):
        if not self.schedulepanel.IsShown():
            return

        state = self.mgr.GetPane(self.detailswin).IsShown()^1
        tmoglob.opt["view/showDetails"] = state

        # before hide save current size of detail pane for later restore
        if not tmoglob.opt["view/showDetails"]:
            tmoglob.opt["perspective"][1] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.detailswin).Show(state)
        self.mt_items_toogle[0].Check(state)
        self.tb1.ToggleTool(self.mt_items_toogle[1], state)
        self.ResetMenuAndToolbarStates(True)
        self.UpdateMainView(tree=False, alist=False, nlist=False)

    def ToogleGridStyle(self, event):
        state = tmoglob.opt["view/showGrid"]^1
        tmoglob.opt["view/showGrid"] = state
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.ShowGridStyle(state)
            win.Refresh()

    def ToogleZebraStyle(self, event):
        state = tmoglob.opt["view/showZebra"]^1
        tmoglob.opt["view/showZebra"] = state
        self.scheduletree.ShowZebraStyle(state)
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.Refresh()

    #=========================================================================#

    def SaveAndMessage(self):
        if tmoglob.p and self.is_modify:
            msgdlg = wx.MessageDialog(self,
                _("Save opened TMO-Project?"),
                _("Save?"), wx.YES_NO|wx.CANCEL|wx.ICON_INFORMATION)

            returncode = msgdlg.ShowModal()
            if returncode == wx.ID_YES:
                return self.SaveProject(None)
            elif returncode == wx.ID_NO:
                return True
            elif returncode == wx.ID_CANCEL:
                return False
        return True

    def NewProject(self, event):
        if tmoglob.p and not self.is_modify:
            msgdlg = wx.MessageDialog(self,
                _("Close opened TMO-Project?"),
                _("Close?"), wx.YES_NO|wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_YES:
                return
        elif not self.CloseProject(None):
            return

        # create new
        self.ShowMainView()
        self.SetTitle("%s [%s]" % (self.win_title, _("*New TMO-Project")))
        tmoglob.set_activ_project(tmodata.TMOData(None, True))
        tmoglob.p.open()
        tmoglob.p.set_progress_func(self.setProgress)

        # load nodes in listctrl
        self.UpdateMainView()
        self.SetModify()
        self.schedulepanel.ResetCopyBuffer()

         # (re)starts thread
        self.start_threads()

    def OpenProjectDirect(self, path):
        path = os.path.join(tmoglob.appdir, path)
        if not os.path.exists(path):
            return

        self.ShowMainView()
        tmoglob.opt["lastDir"] = os.path.dirname(path)
        self.SetTitle("%s [%s]" % (self.win_title, path))

        # open project
        self.Enable(False)
        try:
            self.create_backup(path)  # evt. create a backup
            tmoglob.set_activ_project(tmodata.TMOData(path, True))
            if not tmoglob.p.open():
                self.FlushProject()
                return
            tmoglob.p.set_progress_func(self.setProgress)
            self.setProgress(maxval=tmoglob.p.get_elem_num())
            if not tmoglob.p.read():
                self.FlushProject()
                return
        finally:
            self.setProgress(reset=True)
            self.Enable(True)

        # reset current year here, then tree is always updated in the next
        # steps
        self.cur_year = None

        # load nodes in tree
        today = datetime.datetime.today()
        self.schedulepanel.ResetCopyBuffer()
        if tmoglob.opt["general/go2curWeekAtOpen"]:
            self.Go2NearestMeeting(today)
        else:
            self.Go2FirstMeetingOfYear(today.year)

        # (re)starts thread
        self.start_threads()

        # open notes contingently
        if tmoglob.opt["general/showNotesAtOpen"]:
            if tmoglob.p.properties.get("notes", ""):
                wx.CallAfter(self.EditProperties, None, 2)

    def OpenProject(self, event):
        # open new
        opendir = self.getCurWorkDir()
        fdlg = wx.FileDialog(self, _("Open TMO-Project"), opendir,
            wildcard=tmoglob.get_fd_wildcards(1,),
            style=wx.FD_OPEN|wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() != wx.ID_OK:
            return
        if not self.CloseProject(None):
            return
        self.OpenProjectDirect(fdlg.GetPath())

    def SaveProject(self, event):
        if not tmoglob.p.fname:
            return self.SaveProjectAs(None)
        elif self.is_modify:
            self.Enable(False)
            self.setProgress(maxval=tmoglob.p.get_elem_num())
            if tmoglob.p.save():
                self.SetModify(False)
            self.setProgress(reset=True)
            self.Enable(True)
        return True

    def SaveProjectAs(self, event):
        opendir = self.getCurWorkDir()
        fdlg = wx.FileDialog(self, _("Save TMO-Project as"), opendir,
            wildcard=tmoglob.get_fd_wildcards(1,),
            style=wx.FD_SAVE)
        if fdlg.ShowModal() != wx.ID_OK:
            return

        path = fdlg.GetPath()
        path = os.path.splitext(path)[0] + ".tmo"

        # ask, if file exist
        if os.path.exists(path):
            msgdlg = wx.MessageDialog(self,
                _("This TMO-Project exist already. Overwrite?"),
                _("Overwrite?"), wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_YES:
                return

        # save tmodata as
        tmoglob.p.set_fname(path)
        self.Enable(False)
        self.setProgress(maxval=tmoglob.p.get_elem_num())
        if tmoglob.p.save():
            self.SetModify(False)
        self.setProgress(reset=True)
        self.Enable(True)

        tmoglob.opt["lastDir"] = os.path.dirname(path)
        self.SetTitle("%s [%s]" % (self.win_title, path))
        return True

    def CloseProject(self, event):
        if not self.SaveAndMessage():
            return

        if tmoglob.p:
            tmoglob.opt["lastFile"][1] = tmoglob.p.fname
            if tmoglob.p.fname and tmoglob.opt["backup/atClosing"]:
                self.create_backup(tmoglob.p.fname)  # evt. make backup

            # save last perspective
            tmoglob.opt["dimensions"].save_dim(self.mgr)
        else:
            tmoglob.opt["lastFile"][1] = None
        tmoglob.p = None

        # reset list and project
        self.FlushProject()
        return True

    def FlushProject(self):
        # close running threads
        self.terminate_threads()

        # reset global selection buffer
        self.ResetGlobalSelectionBuffer()

        # clear search field and match number label
        self.searchc1.ChangeValue("")
        self.match_num_label.SetLabel("")

        # reset list and project, ergo flush it
        tmoglob.set_activ_project(tmodata.TMOData(None, True))
        tmoglob.p.open()
        self.UpdateMainView()
        tmoglob.set_activ_project(None)

        self.SetModify(False)
        self.HideMainView()
        self.SetTitle(self.win_title)
        return True

    #=========================================================================#

    def PrintNodes(self, event):
        if not tmoglob.p:
            return

        if event.IsDropDownClicked():
            tb = event.GetEventObject()
            tb.SetToolSticky(event.GetId(), True)

            # create the popup menu
            popupmenu = wx.Menu()
            self.schedulepanel.PrintSubmenu(popupmenu)

            # line up our menu with the button
            rect = tb.GetToolRect(event.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            pt = self.ScreenToClient(pt)

            self.PopupMenu(popupmenu, pt)

            # make sure the button is "un-stuck"
            tb.SetToolSticky(event.GetId(), False)

        else:
            self.schedulepanel.ChoosePrintTemplate(None)

    def SelectNodes(self, event):
        if not tmoglob.p:
            return

        if event.IsDropDownClicked():
            tb = event.GetEventObject()
            tb.SetToolSticky(event.GetId(), True)

            # create the popup menu
            popupmenu = wx.Menu()
            item = wx.MenuItem(popupmenu, -1,
                _("Select until end"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.SelectNodes2UntilEnd, item)

            item = wx.MenuItem(popupmenu, -1,
                _("Select all open weeks"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.SelectNodes2OpenWeeks, item)

            item = wx.MenuItem(popupmenu, -1,
                _("Select all open, occupied weeks"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU,
                hhCurry.right(self.SelectNodes2OpenWeeks, True), item)

            # line up our menu with the button
            rect = tb.GetToolRect(event.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            pt = self.ScreenToClient(pt)

            self.PopupMenu(popupmenu, pt)

            # make sure the button is "un-stuck"
            tb.SetToolSticky(event.GetId(), False)

        else:
            self.Go2NearestMeeting(datetime.datetime.today())

    #=========================================================================#

    def Go2FirstMeetingOfYear(self, year):
        if not tmoglob.p:
            return

        # reset filter and set current year
        if self.cur_year != year or self.searchc1.GetValue().strip():
            if self.cur_year != year:
                self.cur_year = year
                self.sc1.SetValue(year)
            self.searchc1.ChangeValue("")
            self.UpdateMainView()

        # find first meeting of year, if scope extension is ON
        selitem = None
        if tmoglob.opt["display/scopeExtn"]:
            for item, level in self.scheduletree.IterChildren():
                if level.data.get_dt().year == year:
                    selitem = item
                    break

        # select and make item visible
        self.scheduletree.Freeze()
        if selitem:
            self.scheduletree.EnsureVisibleAtDisplayLine(selitem)
            self.scheduletree.SelectSingle(selitem)
        else:
            self.scheduletree.SelectSingle(self.scheduletree.GetFirstItem())
        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def Go2NearestMeeting(self, today):
        if not tmoglob.p:
            return

        # reset filter and set current year
        year = today.year
        if self.cur_year != year or self.searchc1.GetValue().strip():
            if self.cur_year != year:
                self.cur_year = year
                self.sc1.SetValue(year)
            self.searchc1.ChangeValue("")
            self.UpdateMainView()

        # find start and end of current week
        start = tmoglob.conv_dt(today-datetime.timedelta(today.weekday()))
        end = tmoglob.conv_dt(start+datetime.timedelta(6), 23, 59, 59)

        # detect the nearest date to today (if possible in future)
        selitem = None
        for item, level in self.scheduletree.IterChildren():
            meeting_dt = level.data.dt
            if meeting_dt >= start and meeting_dt <= end:
                selitem = item
                if meeting_dt >= today:
                    break

        # select and make item visible
        if selitem:
            self.scheduletree.Freeze()
            self.scheduletree.EnsureVisibleAtDisplayLine(selitem)
            self.scheduletree.SelectSingle(selitem)
            self.scheduletree.Thaw()
            self.scheduletree.SetFocus()
        else:
            msgdlg = wx.MessageDialog(self,
                _("There is no meeting in current week!"),
                _("Note"), wx.OK|wx.ICON_EXCLAMATION)
            msgdlg.ShowModal()

    def SelectNodes2UntilEnd(self, event):
        if not tmoglob.p:
            return

        # select all with and above the first founded selected item
        self.scheduletree.Freeze()
        selitems = self.scheduletree.GetSelectedItems()
        if selitems:
            selitem = selitems[0]
            self.scheduletree.UnselectAll()
            for item, level in self.scheduletree.IterTree():
                if self.scheduletree.HasSelection() or item == selitem:
                    self.scheduletree.Select(item)
        else:
            self.scheduletree.SelectAll()

        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def SelectNodes2OpenWeeks(self, event, check_occupation=False):
        if not tmoglob.p:
            return

        # find start of current week
        today = datetime.datetime.today()
        start = tmoglob.conv_dt(today-datetime.timedelta(today.weekday()))

        # select all open or all open occupied weeks, depending on the calling
        # mode (occupied = weeks that have at least one name allocated)
        self.scheduletree.Freeze()
        self.scheduletree.UnselectAll()
        for item, level in self.scheduletree.IterChildren():
            data = level.data
            meeting_dt = data.get_dt()
            if meeting_dt >= start:
                # collect sub children
                items = [item]
                is_occupied = data.has_name() or data.assistants
                for subitem, sublevel in self.scheduletree.IterTree(item):
                    subdata = sublevel.data
                    items.append(subitem)
                    if not is_occupied:
                        is_occupied = subdata.has_name() or subdata.assistants

                # do select
                if not check_occupation or is_occupied:
                    for item in items:
                        if not self.scheduletree.HasSelection():
                            self.scheduletree.EnsureVisibleAtDisplayLine(item)
                        self.scheduletree.Select(item)

        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    #=========================================================================#

    def OnSetSearchMenu(self, event):
        self.searchc1.SetMenu(self.CreateSearchMenu(wx.Menu()))

    def CreateSearchMenu(self, popupmenu):
        call = hhCurry.right
        def setmode(event, mode):
            tmoglob.opt["tree/searchOpt"]["mode"] = mode
            self.searchc1.SetDescriptiveText(_search_modes[mode])
            if self.searchc1.GetValue().strip():
                self.MarkAllMatches()

        def setoption(event, opt):
            tmoglob.opt["tree/searchOpt"][opt] = event.IsChecked()
            if self.searchc1.GetValue().strip():
                self.MarkAllMatches()

        for mode in range(len(_search_modes)):
            item = wx.MenuItem(popupmenu, -1, _search_modes[mode],
                kind=wx.ITEM_CHECK)
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, call(setmode, mode), item)
            item.Check(tmoglob.opt["tree/searchOpt"]["mode"] == mode)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Match case"),
            kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, call(setoption, "matchcase"), item)
        item.Check(tmoglob.opt["tree/searchOpt"]["matchcase"])

        item = wx.MenuItem(popupmenu, -1, _("Inverse"),
            kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, call(setoption, "inverse"), item)
        item.Check(tmoglob.opt["tree/searchOpt"]["inverse"])

        return popupmenu

    def OnSetColumns(self, event, init_item=None):
        item = init_item or event.GetId()

        column_str = [_("All")]+ [c.label for c in scheduletree._columns]
        cursel = [i+1 for i in self.search_cols]
        if not cursel:
            cursel = [0]

        # function after closing the popup window or for initialization
        def _endfunc(sel):
            if cursel == sel and not init_item:
                return
            elif not sel or 0 in sel:
                if 0 in cursel:
                    return
                self.search_cols.clear()
                self.tb1.SetToolLabel(item, "")
            else:
                self.search_cols.clear()
                self.search_cols.extend(i-1 for i in sel)
                column = column_str[sel[0]]
                if len(sel) > 1:
                    column += " ..."
                self.tb1.SetToolLabel(item, _("in {col}").format(col=column))
            if not init_item:
                self.tb1.Realize()
                self.mgr.Update()
                if self.searchc1.GetValue().strip():
                    self.MarkAllMatches()

        # initialize the button state
        if init_item:
            _endfunc(cursel)
            return

        # show the popup right below or above the button
        rect = self.tb1.GetToolRect(item)
        pos, size = self.tb1.ClientToScreen(rect.GetPosition()), rect.GetSize()
        win = checkdlg.CheckPopup(self, column_str, cursel,  endfunc=_endfunc,
            first_item_represents_all=True)
        win.Position(pos, (0, size.height))
        win.Popup()

    #=========================================================================#

    def MarkAllMatches(self, event=None):
        self.SearchInSchedule(default=(event and "*"))
        event and event.Skip()

    def ClearAllMatches(self, event=None):
        self.ResetMatchNumLabel()  # clear label
        self.scheduletree.UnselectAll()
        self.scheduletree.SetFocus()
        event and event.Skip()

    def Go2PrevMatch(self, event=None):
        self.SearchInSchedule(-1, default=(event and "*"))

    def Go2NextMatch(self, event=None):
        self.SearchInSchedule(1, default=(event and "*"))

    def SearchInSchedule(self, direction=0, default=""):
        if not tmoglob.p:
            return

        # check direction: 0=mark all, -1=go back, 1=go ahead
        markall = not direction

        # initialize search mode
        searchmode = tmoglob.opt["tree/searchOpt"]["mode"]
        start_dt, until_end = None, False
        if searchmode == 1:
            start_dt = datetime.datetime.today()
        elif searchmode == 2:
            until_end = True

        # build search filter function; filters can separated with "|"
        findstr = self.searchc1.GetValue().strip()
        if not findstr and default:
            findstr = default
            self.searchc1.ChangeValue(findstr)
        elif not findstr and markall:
            self.ClearAllMatches(None)
            return
        elif not findstr:
            return

        inverse = tmoglob.opt["tree/searchOpt"]["inverse"]
        flags = re.A if tmoglob.opt["tree/searchOpt"]["matchcase"] else re.I|re.A
        regex = re.compile(tmoglob.get_enhanced_findstr(findstr), flags)
        search_filter = (lambda x:regex.match(x))

        # detect current selection
        cursel = self.scheduletree.GetSelections()
        curselnum = len(cursel)
        if curselnum != 1:
            curitem = self.scheduletree.GetCurrentItem()
        else:
            curitem = cursel[0]
        self.scheduletree.UnselectAll()

        # set search columns
        columns = self.search_cols
        if not columns:
            columns = range(self.scheduletree.GetColumnCount())

        # found all matching items
        area1, area2 = [], []  # 1 => before curitem, 2 => from curitem
        searchbuf = area1
        for item, level in self.scheduletree.IterTree():
            if start_dt:
                meeting_dt = level.data.get_dt()
                if meeting_dt < start_dt:
                    continue
            if item == curitem:
                searchbuf = area2

            anymatch = False
            for col in columns:
                value = self.scheduletree.pymodel.GetStrValue(item, col)
                if value and search_filter(value):
                    if not inverse:
                        searchbuf.append(item)
                        break
                    anymatch = True
            if inverse and not anymatch:
                searchbuf.append(item)

        # limit search buffer according to the searchmode
        if until_end:
            searchbuf = area2
            if not markall:
                if direction == -1:
                    curitem = None
                elif searchbuf and curselnum <= 1:
                    searchbuf.pop(0)
        else:
            searchbuf = area1 + area2

        # do mark
        total, selpos = len(searchbuf), None
        if searchbuf:
            if markall:
                # mark all and set visible item
                for item in searchbuf:
                    self.scheduletree.Select(item)
                curitem = area2[0] if area2 else area1[0]
                self.scheduletree.SetCurrentItem(curitem)
                self.scheduletree.EnsureVisible(curitem)
            else:
                # jump to next item in given direction
                if not curitem or len(searchbuf) == 1:
                    selitem = searchbuf[0]
                elif curselnum > 1 and curitem in searchbuf:
                    selitem = curitem
                else:
                    index = 0 if until_end else len(area1)
                    if direction == -1 or curitem in searchbuf:
                        index += direction  # correct index pos
                    try:
                        selitem = searchbuf[index]
                    except IndexError:
                        selitem = searchbuf[0]
                self.scheduletree.SelectSingle(selitem)
                selpos = searchbuf.index(selitem) + 1
        else:
            self.UpdateMainView(tree=False, alist=False)

        # update toolbar search-info label
        labelform = ngettext("[{num} match, {mode}]",
            "[{num} matches, {mode}]", total)
        modes = [_("in all"), _("in open"), _("until end")]
        if selpos is None:
            label = labelform.format(num=total, mode=modes[searchmode])
        else:
            label = labelform.format(num="{}|{}".format(selpos, total),
                mode=modes[searchmode])

        self.ResetMatchNumLabel(label)
        self.scheduletree.SetFocus()

    #=========================================================================#

    def ImportStudentsFromProject(self, event):
        if not tmoglob.p:
            return

        opendir = self.getCurWorkDir()
        fdlg = wx.FileDialog(self, _("Import students from TMO-Project"),
            opendir, wildcard=tmoglob.get_fd_wildcards(1,),
            style=wx.FD_OPEN|wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() != wx.ID_OK:
            return

        importpath = fdlg.GetPath()
        if tmoglob.p.fname:
            self.create_backup(tmoglob.p.fname)  # evt. create a backup

        # importing students
        try:
            imp_project = tmodata.TMOData(importpath)
            if not imp_project.read(imp_project.read_students):
                 return
            imp_students = imp_project.get_students()
            del imp_project

            # check update state
            new_students = set()
            upd_students = set()
            sgroups = set(tmoglob.p.properties["categories"].sgroups)
            for student in imp_students:
                student.groups.intersection_update(sgroups)  # remove bad groups
                if tmoglob.p.students.has(student):
                    upd_students.add(student)
                else:
                    new_students.add(student)

            # show import choice
            msg_n = ngettext("add one new", "add {num} new",
                    len(new_students)).format(num=len(new_students))
            msg_u = ngettext("overwrite one existing", "overwrite {num} existing",
                    len(upd_students)).format(num=len(upd_students))

            msgdlg = hhMsgDlg.MsgDlg(self,
                _("Select, which students you want to import ..."),
                _("Import choice"), [(bool(new_students), msg_n), (0, msg_u)],
                style=wx.OK|wx.CANCEL, bmp_style=wx.ICON_QUESTION)
            msgdlg.CenterOnParent()
            if msgdlg.ShowModal() == wx.ID_CANCEL:
                return

            # do import
            if msgdlg.GetCheckBoxState(0):
                tmoglob.p.students.update(new_students)
            else:
                new_students.clear()
            if msgdlg.GetCheckBoxState(1):
                tmoglob.p.students.update(upd_students)
            else:
                upd_students.clear()
            msgdlg.Destroy()

        except Exception as err:
            msgdlg = wx.MessageDialog(self, "{}".format(err),
                _("Import error"), wx.OK|wx.ICON_ERROR)
            msgdlg.ShowModal()
            return

        # update listctrl
        if new_students or upd_students:
            self.UpdateMainView(tree=False)
            self.SetModify()

        # state info message
        msg = _("Imported students: {add} added and {mod} updated!")
        msg = msg.format(add=len(new_students), mod=len(upd_students))
        dlg = wx.MessageDialog(self, msg,
            _("Summary"), wx.OK|wx.ICON_INFORMATION)
        dlg.ShowModal()

    #=========================================================================#

    def AddNewMeetings(self, event):
        if not tmoglob.p:
            return
        self.schedulepanel.AddNewMeetings(None)

    def ImportLMMeetings(self, event, lang=""):
        opendir = str(os.environ.get("USERPROFILE"))
        fdlg = wx.FileDialog(self, _("Import Life and Ministry Meetings"),
            opendir, wildcard=tmoglob.get_fd_wildcards(4,),
            style=wx.FD_OPEN|wx.FD_MULTIPLE|wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() == wx.ID_OK:
            paths = fdlg.GetPaths()

            # import meetings from given epub files
            try:
                epubdata = []  # list of tuples => [(meeting, metadata), ..]
                for path in paths:
                    epub = tmoparse.EpubImporter(path)
                    metadata = epub.get_metadata()
                    for meeting in epub.get_meetings(lang):
                        epubdata.append((meeting, metadata))
            except Exception as err:
                msgdlg = wx.MessageDialog(self,
                    _("Import error:") + "\n%s\n\n%s" % (err, _("Please "
                    "contact the author of TMOrganizer in case of unsolvable "
                    "problems.")), _("Import error"), wx.OK|wx.ICON_ERROR)
                msgdlg.ShowModal()
                return

            # open meeting import dialog
            mtyp = 1  # see tmoglob.meeting_types
            dlg = importdlg.ImportDialog(self, _("Import meetings"),
                epubdata, mtyp)
            if dlg.ShowModal() == wx.ID_OK:
                new_meetings, upd_meetings = dlg.GetSelSepMeetings()[:2]

                # set new meetings
                for meeting in new_meetings:
                    tmoglob.p.meetings.set(meeting)

                # update existing meetings
                for meeting in upd_meetings:
                    tmoglob.p.meetings.update(meeting)

                # update views
                self.UpdateMainView(alist=False)
                self.scheduletree.Select2Data(new_meetings+upd_meetings)
                self.SetModify()

                # show import result message
                msg = _("Imported meetings: {add} added and {mod} updated!")
                msg = msg.format(add=len(new_meetings), mod=len(upd_meetings))
                msgdlg = wx.MessageDialog(self, msg,
                    _("Meeting import report"), wx.OK|wx.ICON_INFORMATION)
                msgdlg.ShowModal()

    #=========================================================================#

    def GetPendingNotifyNodes(self):
        if tmoglob.p:
            mindt = datetime.datetime.today()
            maxdt = mindt + datetime.timedelta(tmoglob.opt["email/period"])
            pending_nodes = []
            for node in tmoglob.p.meetings.get_nodes2period(mindt, maxdt):
                mailto = tmodata.get_student2node(node).mailto
                if not mailto or node.is_dt_in_past() or \
                     node.is_notified_in_period(tmoglob.opt["email/period"]):
                    continue
                pending_nodes.append(node)
            return pending_nodes

    def NotifyAutomatic(self):
        bitmaps = [self.notify_bmp1, self.notify_bmp2]
        thread = threading.current_thread()
        rect = self.tb1.GetToolRect(self.notifyitem)

        # signalizing function
        def do_signal(bmp_num):
            if self.tb1.GetToolEnabled(self.notifyitem):
                self.tb1.SetToolNormalBitmap(self.notifyitem, bitmaps[bmp_num])
                self.RefreshRect(rect)

        # start observing signalizing
        try:
            while not thread.stop.wait(1):
                # signalizing pending nodes
                if tmoglob.opt["email/signalize"]:
                    if self.GetPendingNotifyNodes():
                        for i in range(1,11):
                            # signal blinking bitmap
                            wx.CallAfter(do_signal, i % 2)
                            if thread.stop.wait(0.4):
                                return
                    else:
                        # wait
                        if thread.stop.wait(4):
                            return

        except Exception as err:
            print("NotifyAutomaticError: %s" % err)

    def NotifyPendingStudents(self, event):
        pending_nodes = self.GetPendingNotifyNodes()

        # check pending notifications
        if not pending_nodes:
            dlg = wx.MessageDialog(self, _("No pending notifications!"),
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        server = mailing.EmailNotification(self)
        if server.arrange_and_send(pending_nodes):
            self.scheduletree.RefreshTreeSelection()
            self.scheduletree.SetFocus()
            self.SetModify(True)

    #=========================================================================#

    def OnHelp(self, event):
        for lang in (tmoglob.lang, "en"):
            chm = "TMOrganizer-{}.chm".format(lang)
            chmfile = os.path.join(tmoglob.appdir, "help", chm)

            if os.path.exists(chmfile):
                break
            elif lang == "en":
                return

            dlg = wx.MessageDialog(self,
                _("There is no helpfile in the current language!\n"
                "Would you open the English helpfile?"),
                _("Information"), wx.YES_NO|wx.ICON_INFORMATION)
            if dlg.ShowModal() != wx.ID_YES:
                return

        try:
            temp = os.path.join(tempfile.gettempdir(), chm)
            shutil.copy(chmfile, temp)
            os.startfile(temp)
        except OSError:
            dlg = wx.MessageDialog(self, _("Help is already opened."),
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()

    def OnOpenHomepage(self, event):
        webbrowser.open_new_tab(tmoglob.get_web_url_lang_domain())

    def OnOpenJwOrg(self, event):
        webbrowser.open_new_tab("https://www.jw.org")

    def OnCheckForUpdates(self, event=None, consider_interval=False):
        sec2epoche = time.time()

        # if consider_interval is True, then do checking only when necessary
        if consider_interval:
            if not tmoglob.opt["newUpdAvailable"]:
                if tmoglob.opt["lastUpdCheck"]+(3600*24*7) >= sec2epoche:
                    return
        tmoglob.opt["lastUpdCheck"] = sec2epoche

        # start update checking in a separate thread
        updater = tmoglob.UpdaterThread()
        updater.daemon = True
        updater.start()

        pdlg = None
        keepGoing = True
        while keepGoing:
            updater.join(0.5)
            wx.GetApp().Yield(onlyIfNeeded=False)
            if not updater.isAlive():
                break

            if not pdlg:
                # show first after two cycles
                pdlg = wx.ProgressDialog(_("Checking for updates"),
                    _("Wait until update check is finished ..."),
                    parent=self, style=0|wx.PD_APP_MODAL|wx.PD_CAN_ABORT)
            elif pdlg:
                keepGoing, skip = pdlg.Pulse()

        if pdlg:
            wx.MilliSleep(100)  # wait for closing the progress dialog
            pdlg.Destroy()

        # check results
        if updater.upd_err:
            msgdlg = wx.MessageDialog(self,
                _("Update check error:") + "\n%s" % updater.upd_err,
                _("Error"), wx.OK|wx.ICON_ERROR)
            msgdlg.ShowModal()
            return
        elif updater.upd_version:
            latestversion = updater.upd_version
        else:
            return

        # show results and reset version dependent options if necassary
        tmoglob.opt["newUpdAvailable"] = is_upd = (latestversion != __version__)
        if not is_upd and not event:
            return  # don't show 'no version msg' if method starts without evt
        elif not is_upd:
            msg = _("Update check: No new version found!")
            msgdlg = wx.MessageDialog(self, msg,
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()
            return

        # show update-message
        htmlmsg = tmoglob.update_info_template.format(
            newversion=latestversion,
            changelogurl=tmoglob.get_web_url_lang_domain("changelog.html"),
            downloadurl=tmoglob.get_web_url_lang_domain("download.html"),
            )

        title = _("Update info")
        dlg = hhScrollMsgDlg.ScrolledMessageDialog(self, title, htmlmsg,
            msgmode="HTML", size=(500, 220), style=wx.DEFAULT_DIALOG_STYLE)
        dlg.SetFont(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT))
        dlg.ShowGoButtons(False)
        dlg.CenterOnParent()
        dlg.ShowModal()

    def OnInfo(self, event):
        htmlmsg = tmoglob.about_info_template.format(
            name="TMOrganizer",
            changedate=__date__,
            version=__version__,
            weburl=tmoglob.get_web_url_lang_domain(),
            email="mailto:support@tmorganizer.4hy.de",
            licfile=r"license.txt",
            )

        title = _("About TMOrganizer")
        dlg = hhScrollMsgDlg.ScrolledMessageDialog(self, title, htmlmsg,
            msgmode="HTML", size=(400, 320), style=wx.DEFAULT_DIALOG_STYLE)
        dlg.SetFont(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT))
        dlg.ShowGoButtons(False)
        dlg.CenterOnParent()
        dlg.ShowModal()

    #=========================================================================#

    def OnClose(self, event, restart=False):
        # check user intervention
        if not self.CloseProject(None):
            if not restart:  # do restart at Cancel, too!
                return

        # terminate allocation list LRT scheduler
        self.allocationpanel.lrt_scheduler.terminate()

        # save dimension
        tmoglob.opt["dimensions"].save_dim(self)
        self.mgr.UnInit()

        # save last file relativ to appdir (if it is relativ!)
        if tmoglob.opt["lastFile"][1]:
            try:
                if tmoglob.opt["lastFile"][1].startswith(tmoglob.appdir):
                    tmoglob.opt["lastFile"][1] = os.path.relpath(
                        tmoglob.opt["lastFile"][1], tmoglob.appdir)
            except ValueError:
                pass

        # write last result to clipboard and avoid to clear it
        try:
            if not wx.TheClipboard.IsOpened():
                wx.TheClipboard.Open()
            wx.TheClipboard.Flush()
        finally:
            wx.TheClipboard.Close()

        # exit
        self.Destroy()
        try:
            sys.exit()
        finally:
            # restart the application
            if restart:
                try:
                    args = [sys.executable, __file__]
                except NameError:
                    # if __file__ isn't available, it was freezed with cx_Freeze
                    args = [sys.executable]
                if not tmoglob.opt["lastFile"][0]:
                    if tmoglob.opt["lastFile"][1]:
                        # open last file always if auto restart was triggered
                        args.append(tmoglob.opt["lastFile"][1])
                subprocess.Popen(args)


#=============================================================================#

class BaseApp(wx.App):
    def OnInit(self):
        # piping logging messages
        wx.Log.SetActiveTarget(wx.LogStderr())
        #wx.Log.SetLogLevel(0)

        # set wx locale
        self.locale = wx.Locale(tmoglob.langinfo.Language)

        # load global options
        self.loadOptions()

        # app naming
        appname = _("TMOrganizer")
        appid = "%s-%s" % (appname, wx.GetUserId())

        # show frame
        self.instance = wx.SingleInstanceChecker(appid)
        if not self.instance.IsAnotherRunning():
            app = TMOWin(None, appname)
            app.Show(True)

            self.SetTopWindow(app)
            self.MainLoop()

        else:
            msg = _("The {app} is already opened!").format(app=appname)
            msgdlg = wx.MessageDialog(None, msg,
                _("Information"), wx.OK|wx.ICON_EXCLAMATION)
            msgdlg.ShowModal()

        return True

    def loadOptions(self):
        cfgpath = os.path.join(tmoglob.configdir, r"options")
        default = tmoglob.default_opt

        opt = hhOptFile.OptFile(cfgpath)
        opt.load(default, sort=True)
        #opt.reset(default, "dimensions", "perspective")

        tmoglob.opt = opt  # set as global activ options
        if __version__ == opt.get("version"):
            return

        # update options, if old version
        curversion = [int(v) for v in (opt.get("version") or "0").split(".")]

        # reset options for version < 1.1.1
        if [0] < curversion < [1, 1, 1]:
            # reset some options
            opt.reset(default, "email/notifyMsg")

        # reset options for version < 1.3.0
        if [0] < curversion < [1, 3, 0]:
            opt.reset(default, "alist/sgroupsSel",
                "alist/atypesSel", "display/askAtSwap", "display/foldExpiredMtg",
                "email/notifySubj", "email/notifyMsg")

            # remove old/obsolete files
            tmoglob.remove_path(tmoglob.appdir, "license.txt")
            tmoglob.remove_path(tmoglob.configdir, "*.xsl")
            tmoglob.remove_path(tmoglob.templdir,
                "*Detailed*.xsl|UNI-Tree.xsl|*Larger*.xsl")

        # reset options for version < 1.4.0
        if [0] < curversion < [1, 4, 0]:
            # remove old/obsolete files
            tmoglob.remove_path(os.path.join(tmoglob.configdir, "schemes"),
                r"*\notification.ics")
            tmoglob.remove_path(os.path.join(tmoglob.configdir, "stylesheets"))

        # reset options for version < 1.4.3
        if [0] < curversion < [1, 4, 3]:
            # remove old/obsolete files
            tmoglob.remove_path(os.path.join(tmoglob.appdir,
                r"help\TMOrganizer.chm"))

        # reset options for version < 1.5
        if [0] < curversion < [1, 5, 0]:
            opt.reset(default, "dimensions", "perspective")

        # reset options for version < 1.6
        if [0] < curversion < [1, 6, 0]:
            old2new_names = {  # option renaming from up to this version!
                "lastupdcheck": "lastUpdCheck",
                "newupdavailable": "newUpdAvailable",
                "lastdir": "lastDir",
                "lastfile": "lastFile",
                "show_grid": "view/showGrid",
                "show_zebra": "view/showZebra",
                "show_details": "view/showDetails",
                "auto_upd_check": "general/autoUpdCheck",
                "show_notes_at_open_project": "general/showNotesAtOpen",
                "go2curweek_at_open": "general/go2curWeekAtOpen",
                "advancedScrolling": "general/advScroll",
                "hide_meeting_title": "display/hideMtgTitle",
                "show_exact_time": "display/show_exact_time",
                "details_at_dnd": "display/detailsAtDnd",
                "ask_before_swap": "display/askAtSwap",
                "menu_at_dnd": "display/popupAtDnd",
                "fold_blocked_meetings": "display/foldBlckMtg",
                "fold_expired_meetings": "display/foldExpiredMtg",
                "scope_extension": "display/scopeExtn",
                "print_usertemp_dir": "print/userTempDir",
                "converter_cmd": "print/convCmd",
                "ign_bg_fg_colors": "print/ignColors",
                "save_pdf2path": "print/pdfToPath",
                "show_print_status": "print/showStatus",
                "auto_close_print_status": "print/autoCloseStatus",
                "last_atypes": "print/lastAtypes",
                "check_stud_in_warn_period": "warning/stdntInPeriod",
                "check_asst_in_warn_period": "warning/assistInPeriod",
                "check_family2stud_at_day": "warning/familyNameToStdnt",
                "check_family2asst_at_day": "warning/familyNameToAssist",
                "check_student_amsg": "warning/stdntAllocMsg",
                "check_assistant_amsg": "warning/assistAllocMsg",
                "check_absences": "warning/absences",
                "ign_already_assigned": "warning/ignAssigned",
                "ign_amsg_at_new_assign": "warning/ignAllocMsgForNew",
                "warn_at_node_dlg": "warning/atNodeDlg",
                "warn_period": "warning/period",
                "email_username": "email/userName",
                "email_address": "email/address",
                "smtp_host": "email/smtpHost",
                "smtp_port": "email/smtpPort",
                "email_pwd_file": "email/pwdFile",
                "email_period": "email/period",
                "email_signalize": "email/signalize",
                "email_attach_ics": "email/attachIcs",
                "email_notify_subject": "email/notifySubj",
                "email_notify_msg": "email/notifyMsg",
                "email_notify_is_html": "email/notifyIsHtml",
                "email_font": "email/font",
                "email_fontsize": "email/fontSize",
                "mail_cc": "email/mailToCc",
                "backupdirs": "backup/dirs",
                "maxbackups": "backup/maxnum",
                "save_also_on_close": "backup/atClosing",
                "searchopt": "tree/searchOpt",
                "searchopt2": "nlist/searchOpt",
                "cur_sel_sgroups": "alist/sgroupsSel",
                "cur_sel_atypes": "alist/atypesSel",
                "student_groups_logical_op": "alist/sgroupsLogicOp",
                "gender": "alist/gender",
                "consider_allocation_as_assistant": "alist/mindAllocAsAssist",
                "show_inactiv_user": "slist/showInactvUser",
                }
            opt.rename(old2new_names)

        # set new version string
        opt["version"] = __version__

        # tidy obsolete options; do it if all modifications/adaptions done
        opt.tidy(default)

if __name__ == '__main__':
    BaseApp(redirect=False)


