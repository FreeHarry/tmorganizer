#=============================================================================#
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
#=============================================================================#

"""
Contains the main window.
"""

import sys
import os
import re
import time
import datetime
import glob
import logging
import shutil
import tempfile
import threading
import subprocess
import webbrowser

import wx
import wx.lib.agw.aui as aui

import ablib.ui.statusbar
import ablib.progressbar
import ablib.ui.scrollmsgdialog
import ablib.ui.msgdialog
import ablib.etc
import ablib.ospath
import ablib.pkginfo

from tmorganizer import PKG_INFO, conf, i18n, imglib, mailing
from tmorganizer.core import units, agents, project
from tmorganizer.parsing import epubparser
from tmorganizer.utils import ubase, admin, replagent, asynchro
from tmorganizer.ui import scheduletree, searchctrl, dragging, nodelist
from tmorganizer.ui.panels import schedulepanel, detailspanel, allocationpanel
from tmorganizer.ui.manager import (
    studentmanager, nodemanager, mmodelmanager, absencemanager, blockermanager)
from tmorganizer.ui.dialogs import (
    optdlg, propdlg, importdlg, checkdlg, allocdlg, renamedlg, allocfilterdlg,
    conflictdlg)

logger = logging.getLogger(__name__)

#=============================================================================#


class BaseFrame(wx.Frame):
    def __init__(self, parent, title, pos=(-1, -1), size=(700, 500)):
        super().__init__(parent, -1, title, pos, size,
                         style=wx.DEFAULT_FRAME_STYLE)

        self.parent = parent
        self.win_title = title  # current name in window titlebar
        self.is_modify = False  # modify state of open file
        self.cur_year = datetime.datetime.today().year  # current year in tbar
        self.globsel = {}  # buffer for current selections
        self.threads = []  # buffer for active threads
        self.permissions = admin.Permissions()  # current permissions
        self.search_cols = []  # buffer for choosen filter columns in searchbar

        # Menu and toolbar item buffers; offers separated access to specific
        #  item classes
        self.menu_items = {"project": [], "save": [], "toggle": []}
        self.tbar_items = {"project": [], "save": [], "toggle": [],
                           "notify": [], "user": []}

        # Set program icon
        if os.path.exists(conf.APPICON):
            self.SetIcon(wx.Icon(conf.APPICON, wx.BITMAP_TYPE_ICO))

        # Set menubar
        self.menuBar = wx.MenuBar()

        # Menu 1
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
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()
        item = wx.MenuItem(self.menu1, -1, _("Save") + "\tCtrl+S")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.SaveProject, item)
        self.menu_items["project"].append(item)
        self.menu_items["save"].append(item)

        item = wx.MenuItem(self.menu1, -1, _("Save as..."))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.SaveProjectAs, item)
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()
        self.m1_submenu1 = wx.Menu()
        item = wx.MenuItem(self.menu1, -1, _("Print"),
                           subMenu=self.m1_submenu1)
        self.menu1.Append(item)
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()
        item = wx.MenuItem(self.menu1, -1, _("Project info..."))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowInfoWin, item)
        self.menu_items["project"].append(item)

        item = wx.MenuItem(
            self.menu1, -1, _("Project properties...") + "\tCtrl+E")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.EditProperties, item)
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()
        item = wx.MenuItem(self.menu1, -1, _("Exit"))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.OnClose, item)

        # Menu 2
        self.menu2 = wx.Menu()
        self.menuBar.Append(self.menu2, _("Meetings"))

        item = wx.MenuItem(self.menu2, -1, _("Models..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.OpenModelManager, item)

        item = wx.MenuItem(self.menu2, -1, _("Blockers..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.OpenBlockerManger, item)

        self.menu2.AppendSeparator()
        item = wx.MenuItem(self.menu2, -1, _("Add new meetings..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.AddNewMeetings, item)

        self.m2_submenu1 = self.BuildMenu2Submenu1()
        item = wx.MenuItem(self.menu2, -1,
                           _("Import LM-Meetings from .epub"),
                           subMenu=self.m2_submenu1)
        self.menu2.Append(item)

        # Menu 3
        self.menu3 = wx.Menu()
        self.menuBar.Append(self.menu3, _("Assignments"))

        item = wx.MenuItem(self.menu3, -1, _("Manage..."))
        self.menu3.Append(item)
        self.Bind(wx.EVT_MENU, self.EditAssignments, item)

        # Menu 4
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
        self.menu_items["project"].append(item)

        # Menu 5
        self.menu5 = wx.Menu()
        self.menuBar.Append(self.menu5, _("View"))

        item = wx.MenuItem(self.menu5, -1, _("Layout 1"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective1, item)
        item.Check(conf.opt["perspective"][0] == 1)

        item = wx.MenuItem(self.menu5, -1, _("Layout 2"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective2, item)
        item.Check(conf.opt["perspective"][0] == 2)

        item = wx.MenuItem(self.menu5, -1, _("Layout 3"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective3, item)
        item.Check(conf.opt["perspective"][0] == 3)

        item = wx.MenuItem(self.menu5, -1, _("Layout 4"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective4, item)
        item.Check(conf.opt["perspective"][0] == 4)

        item = wx.MenuItem(self.menu5, -1, _("Layout 5"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective5, item)
        item.Check(conf.opt["perspective"][0] == 5)

        item = wx.MenuItem(self.menu5, -1, _("Layout 6"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective6, item)
        item.Check(conf.opt["perspective"][0] == 6)

        item = wx.MenuItem(self.menu5, -1, _("Layout 7"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspective7, item)
        item.Check(conf.opt["perspective"][0] == 7)

        item = wx.MenuItem(self.menu5, -1, _("Layout free configurable"),
                           kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ShowPerspectiveFree, item)
        item.Check(conf.opt["perspective"][0] == "free")

        self.menu5.AppendSeparator()
        item = wx.MenuItem(self.menu5, -1, _("Show details"),
                           kind=wx.ITEM_CHECK)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleDetails, item)
        item.Check(conf.opt["view/showDetails"])
        self.menu_items["toggle"].append(item)

        self.menu5.AppendSeparator()
        item = wx.MenuItem(self.menu5, -1, _("Show grid style"),
                           kind=wx.ITEM_CHECK)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleGridStyle, item)
        item.Check(conf.opt["view/showGrid"])

        item = wx.MenuItem(self.menu5, -1, _("Show zebra style"),
                           kind=wx.ITEM_CHECK)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.ToggleZebraStyle, item)
        item.Check(conf.opt["view/showZebra"])

        # Menu 6
        self.menu6 = wx.Menu()
        self.menuBar.Append(self.menu6, _("Extras"))

        item = wx.MenuItem(self.menu6, -1, _("Settings..."))
        self.menu6.Append(item)
        self.Bind(wx.EVT_MENU, self.OpenOptionDlg, item)

        # Menu 7
        self.menu7 = wx.Menu()
        self.menuBar.Append(self.menu7, _("Info"))

        item = wx.MenuItem(self.menu7, -1, _("Help") + "\tF1")
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnHelp, item)

        item = wx.MenuItem(self.menu7, -1, _("Changelog"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnChangelog, item)

        self.menu7.AppendSeparator()
        item = wx.MenuItem(self.menu7, -1, _("User directory"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnOpenUserConfigDir, item)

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
        item = wx.MenuItem(self.menu7, -1, _("About"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.OnInfo, item)

        # Set menu-bar
        self.SetMenuBar(self.menuBar)

        # Set status bar
        self.sb = ablib.ui.statusbar.Statusbar(self, 3)
        self.SetStatusBar(self.sb)
        self.SetStatusBarPane(-1)

        # Create progress view
        self.g1 = wx.Gauge(self.sb, -1)
        self.sb.SetChild(0, self.g1)
        self.sb.ShowChildren(0, state=False)
        self.progressbar = ablib.progressbar.GuiBar(wxgauge=self.g1)

        # Set statusbar timer
        self.timer = wx.PyTimer(self.NotifyTime)
        self.timer.Start(1000)
        self.NotifyTime()
        self.sb.FitFields(2)  # initialize the field width for the timer

        # Set window manager
        self.mgr = aui.AuiManager(
            agwFlags=aui.AUI_MGR_DEFAULT | aui.AUI_MGR_LIVE_RESIZE)
        self.mgr.SetManagedWindow(self)
        self.mgr.SetDockSizeConstraint(0.5, 0.5)

        # Tree, list, panel, details
        self.schedulepanel = schedulepanel.SchedulePanel(self)
        self.scheduletree = self.schedulepanel.scheduletree
        # Add print menu to file menu
        self.schedulepanel.PrintSubmenu(self.m1_submenu1)

        self.allocationpanel = allocationpanel.AllocationPanel(self)
        self.allocationlist = self.allocationpanel.allocationlist
        self.allocationlist.Bind(
            wx.EVT_LIST_ITEM_SELECTED, self.OnAListSelChanged)
        self.allocationlist.Bind(wx.EVT_LEFT_DOWN, self.OnAListSelChanged)
        self.allocationlist.Bind(wx.EVT_RIGHT_DOWN, self.OnAListSelChanged)

        self.nodelist = nodelist.NodeList(self)
        self.nodelist.Bind(wx.EVT_LIST_ITEM_SELECTED, self.OnNListSelChanged)
        self.nodelist.Bind(wx.EVT_LEFT_DOWN, self.OnNListSelChanged)
        self.nodelist.Bind(wx.EVT_RIGHT_DOWN, self.OnNListSelChanged)

        self.detailswin = detailspanel.DetailsPanel(self)

        # Drag and drop from list to tree
        dtarget = dragging.TreeDropTarget(self.allocationlist)
        self.allocationlist.SetDropTarget(dtarget)
        self.allocationlist.Bind(wx.EVT_LIST_BEGIN_DRAG,
                                 self.scheduletree.OnBeginDrag)
        self.allocationlist.Bind(dragging.EVT_DRAG_OVER,
                                 self.scheduletree.OnDragOver)

        # Handle scrolling over windows havn't focus
        wx.GetApp().Bind(wx.EVT_MOUSEWHEEL, self.OnAppMouseWheel)

        # Set events
        self.Bind(wx.EVT_CLOSE, self.OnClose)

        # Add toolbar
        self.tb1 = aui.AuiToolBar(
            self, -1, wx.DefaultPosition, wx.DefaultSize,
            agwStyle=aui.AUI_TB_OVERFLOW | aui.AUI_TB_HORZ_TEXT)
        self.tb1.SetToolBitmapSize(wx.Size(16, 16))

        idn = wx.NewId()
        bmp = imglib.bmp(r"file-new")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("New...") + " (Ctrl+N)")
        self.Bind(wx.EVT_TOOL, self.NewProject, id=idn)

        idn = wx.NewId()
        bmp = imglib.bmp(r"file-open")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Open...") + " (Ctrl+O)")
        self.Bind(wx.EVT_TOOL, self.OpenProject, id=idn)

        idn = wx.NewId()
        bmp = imglib.bmp(r"file-save")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Save") + " (Ctrl+S)")
        self.Bind(wx.EVT_TOOL, self.SaveProject, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["save"].append(idn)

        idn = wx.NewId()
        bmp = imglib.bmp(r"file-close")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Close") + " (Ctrl+W)")
        self.Bind(wx.EVT_TOOL, self.CloseProject, id=idn)
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = imglib.bmp(r"print")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Print..."))
        self.tb1.SetToolDropDown(idn, True)
        self.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.PrintNodes, id=idn)
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = imglib.bmp(r"project-info")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Project info..."))
        self.Bind(wx.EVT_TOOL, self.ShowInfoWin, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewId()
        bmp = imglib.bmp(r"properties")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Project properties...") + " (Ctrl+E)")
        self.Bind(wx.EVT_TOOL, self.EditProperties, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewId()
        bmp = imglib.bmp(r"preferences")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Settings..."))
        self.Bind(wx.EVT_TOOL, self.OpenOptionDlg, id=idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = imglib.bmp(r"details")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_CHECK,
                         _("Show details"))
        self.tb1.ToggleTool(idn, conf.opt["view/showDetails"])
        self.Bind(wx.EVT_TOOL, self.ToggleDetails, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["toggle"].append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = imglib.bmp(r"notify")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Send pending notifications..."))
        self.Bind(wx.EVT_TOOL, self.NotifyPendingStudents, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["notify"].append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = imglib.bmp(r"view-tree")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Fold/unfold tree"))
        self.Bind(wx.EVT_TOOL, self.FoldUnfoldTree, id=idn)
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        label = _("Year:")
        self.tb1.AddLabel(idn, label, self.tb1.GetTextExtent(label).width)

        self.sc1 = wx.SpinCtrl(self.tb1, -1, "",
                               style=wx.SP_ARROW_KEYS | wx.TE_PROCESS_ENTER)
        self.sc1.SetRange(2016, 2099)
        self.sc1.SetValue(self.cur_year)
        self.sc1.SetMinSize(self.sc1.GetSizeFromTextSize(
                            self.sc1.GetTextExtent('0' * 4)))
        self.sc1.Bind(wx.EVT_SPINCTRL, self.OnSpinButton)
        self.sc1.Bind(wx.EVT_TEXT_ENTER, self.OnSpinButton)
        self.tb1.AddControl(self.sc1)

        idn = wx.NewId()
        bmp = imglib.bmp(r"today")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Select the current week"))
        self.tb1.SetToolDropDown(idn, True)
        self.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.SelectNodes, id=idn)
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()
        self.searchc1 = searchctrl.SearchCtrl(self.tb1)
        self.searchc1.SetToolTip(_("Apply with ENTER for searching"))
        self.searchc1.SetDescriptiveText(
            conf.MW_SEARCH_MODES[conf.opt["tree/searchOpt"]["mode"]])
        self.searchc1.SetMinSize((self.sc1.GetTextExtent('0' * 40).x, -1))
        self.searchc1.SetMenu(wx.Menu())
        self.searchc1.Bind(wx.EVT_SEARCHCTRL_SEARCH_BTN, self.OnSetSearchMenu)
        self.searchc1.Bind(wx.EVT_TEXT_ENTER, self.MarkAllMatches)
        self.searchc1.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, self.ClearAllMatches)
        self.tb1.AddControl(self.searchc1, _("Search:"))


        idn = wx.NewId()
        bmp = imglib.bmp(r"sel-columns")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Choose search columns"))
        self.Bind(wx.EVT_TOOL, self.OnSetFilterColumns, id=idn)
        self.OnSetFilterColumns(None, init_id=idn)  # initialize state
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = imglib.bmp(r"mark-all")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Mark all matches"))
        self.Bind(wx.EVT_TOOL, self.MarkAllMatches, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewId()
        bmp = imglib.bmp(r"find-prev")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Previous match"))
        self.Bind(wx.EVT_TOOL, self.Go2PrevMatch, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewId()
        bmp = imglib.bmp(r"find-next")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Next match"))
        self.Bind(wx.EVT_TOOL, self.Go2NextMatch, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewId()
        label = ""
        self.match_num_label = self.tb1.AddLabel(idn, label)

        self.tb1.AddStretchSpacer()
        self.tb1.AddSeparator()

        idn = wx.NewId()
        bmp = imglib.bmp(r"user")
        self.tb1.AddTool(idn, ubase.get_user(), bmp, bmp.ConvertToDisabled(),
                         wx.ITEM_NORMAL, _("The current user"))
        self.Bind(wx.EVT_TOOL, self.SetUserName, id=idn)
        self.tbar_items["user"].append(idn)

        self.tb1.AddSeparator()
        idn = wx.NewId()
        bmp = imglib.bmp(r"write-off")
        self.tb1.AddTool(idn, "", bmp, bmp.ConvertToDisabled(), wx.ITEM_NORMAL,
                         _("Write permissions"))
        self.Bind(wx.EVT_TOOL, self.CheckPermissions, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["user"].append(idn)

        self.tb1.Realize()

        # Add toolbar panes
        self.mgr.AddPane(self.tb1,
                         aui.AuiPaneInfo().ToolbarPane().Top().
                         MinSize((-1, 0)).
                         Dockable(False).
                         Floatable(False).
                         NotebookDockable(False).
                         Gripper(False).
                         Caption(_("Main toolbar")).
                         Name("ToolBar1"))

        # Buffer for layout perspectives
        self.perspectives = {}
        self.perspectives[0] = self.mgr.SavePerspective()  # empty perspective

        # Add further panes
        self.mgr.AddPane(self.schedulepanel,
                         aui.AuiPaneInfo().CenterPane().Layer(0).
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
                         aui.AuiPaneInfo().Right().Layer(0).Position(0).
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
                         aui.AuiPaneInfo().Right().Layer(0).Position(1).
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
                         aui.AuiPaneInfo().Bottom().Layer(0).Position(2).
                         CaptionVisible(True).
                         CloseButton(False).
                         MinSize((100, 100)).
                         BestSize((300, 150)).
                         Floatable(False).
                         Dockable(False).
                         NotebookDockable(False).
                         Caption("").
                         Name("DetailsPanel"))

        # Save/create standard layouts (perspectives)
        self.perspectives[1] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.nodelist).Bottom()
        self.perspectives[2] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Left()
        self.perspectives[3] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.nodelist).Left()
        self.perspectives[4] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Bottom()
        self.mgr.GetPane(self.nodelist).Bottom()
        self.perspectives[5] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Right().Layer(2)
        self.mgr.GetPane(self.detailswin).Right().Bottom().Layer(1)
        self.perspectives[6] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Left().Layer(2)
        self.perspectives[7] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.allocationpanel).Floatable(True).Dockable(True)
        self.mgr.GetPane(self.nodelist).Floatable(True).Dockable(True)
        self.mgr.GetPane(self.detailswin).Floatable(True).Dockable(True)
        self.perspectives["free"] = self.mgr.SavePerspective()

        # Set empty layout (perspective) as startup default
        self.mgr.LoadPerspective(self.perspectives[0], False)

        # Load/set last dimension
        self.SetMinSize(self.GetSize())
        self.Fit()
        conf.opt["dimensions"].load_dim(self)

        self.HideMainView()  # default is hide; if no project is opened

        # Additional events
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # Buffer for initial start functions
        start_func = []

        # Add 'open project from cmd or last file' to start buffer
        if len(sys.argv) > 1:
            start_func.append([self.OpenProjectDirect,
                               (sys.argv[1],)])
        elif conf.opt["general/openLastFile"] and conf.opt["lastFile"]:
            start_func.append([self.OpenProjectDirect,
                               (conf.opt["lastFile"],)])

        # Add 'check updates' to start buffer
        if conf.opt["general/autoUpdCheck"]:
            start_func.append([self.OnCheckForUpdates, (None, True)])

        # Do start initial functions
        def execute_start_func():
            for func, args in start_func:
                func(*args)
        wx.CallAfter(execute_start_func)

    #==========#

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
            centerpane = self.mgr.GetPane(self.schedulepanel)
            if centerpane.IsShown():
                if centerpane.IsMaximized():
                    self.mgr.RestorePane(centerpane)
                else:
                    self.mgr.MaximizePane(centerpane)
                self.UpdateMainView(tree=False)
        event.Skip()

    def OnAppMouseWheel(self, event):
        if conf.opt["general/advScroll"]:
            win2point, mousepoint = wx.FindWindowAtPointer()
            if win2point and win2point.IsEnabled() and not win2point.HasFocus():
                rotation = event.GetWheelRotation()
                lines = event.GetLinesPerAction()
                if hasattr(win2point, "ScrollList"):
                    if isinstance(win2point, conf.EXT_SCROLLING_WINS):
                        win2point.ScrollList(0, -rotation)
                        return
                elif hasattr(win2point, "ScrollLines"):
                    if not isinstance(win2point, conf.EXT_SCROLLING_WINS):
                        win2point = win2point.GetParent()
                    if isinstance(win2point, conf.EXT_SCROLLING_WINS):
                        direction = rotation < 0
                        win2point.ScrollLines(lines and direction or -lines)
                        return
        event.Skip()

    def OnSpinButton(self, event):
        event.Skip()
        year = self.sc1.GetValue()
        if year == self.cur_year:
            return

        # Year doesn't exist; detect next available year in selected direction
        yearlist = sorted(conf.p.meetings.get2years().keys())
        if year not in yearlist:
            year = ubase.get_neighbor_value(yearlist, year,
                                            (year > self.cur_year))

        # Year exist; set it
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
                self.globsel = {"alist": sel}
                self.UpdateMainView(tree=False, alist=False)
        wx.CallAfter(_reset)

    def OnNListSelChanged(self, event):
        event.Skip()

        def _reset():
            sel = self.nodelist.GetSelections()
            sel = sel[0] if len(sel) == 1 else None
            lastsel = self.globsel.get("nlist")
            if sel != lastsel:
                self.globsel = {"nlist": sel}
                self.UpdateMainView(tree=False, alist=False, nlist=False)
        wx.CallAfter(_reset)

    #==========#

    def StartThreads(self):
        # Threads are only active at an opened project. They will be
        # closed/restarted at closing/opening projects.

        # 1. thread controls the notify automatic
        # Loading bitmaps outside the thread; do it inside can cause a crash!
        thread_1 = {
            "target": self.NotifyAutomatic,
            "name": "NotifyAutomatic",
            "args": (imglib.bmp(r"notify"), imglib.bmp(r"notify-green")),
            "kwargs": {},
        }

        # 2. thread controls the cloud checking
        # Loading bitmaps outside the thread; do it inside can cause a crash!
        thread_2 = {
            "target": self.CloudChecker,
            "name": "CloudChecker",
            "args": (imglib.bmp(r"write-on"), imglib.bmp(r"write-off"),
                     imglib.bmp(r"write-refresh")),
            "kwargs": {},
        }

        # Create and start threads
        self.threads = {}
        for data in [thread_1, thread_2]:
            thread = asynchro.MonitorThread(**data)
            thread.daemon = True
            thread.start()
            self.threads[thread.name] = thread
            logger.debug("Thread '{}' started.".format(thread.name))

    def TerminateThreads(self):
        while self.threads:
            name, thread = self.threads.popitem()
            if thread:
                thread.terminate()
                thread.join()
                logger.debug("Thread '{}' terminated.".format(name))

    #==========#

    def NotifyTime(self):
        st = ubase.uts(time, conf.DT_FORM_STD_LONG)
        self.sb.SetStatusText(st, 2)

    def GetCurWorkDir(self):
        return conf.opt["lastDir"]

    def SetProgress(self, curval=0, maxval=0, reset=False):
        if maxval:
            self.progressbar.reset(maxval)
            self.g1.Show()
            self.g1.Refresh()
        elif reset:
            self.g1.Hide()
        else:
            self.progressbar.set(curval)

    def BuildMenu2Submenu1(self):
        submenu = wx.Menu()

        item = wx.MenuItem(submenu, -1, _("Auto detect language..."))
        submenu.Append(item)
        self.Bind(wx.EVT_MENU, self.ImportLMMeetings, item)

        submenu.AppendSeparator()
        tparser = [
            (i18n.get_lang_name(p), p)
            for p in epubparser.REGISTERED_TP_MODELS]
        for n, p in sorted(tparser, key=lambda x: x[0]):
            item = wx.MenuItem(submenu, -1, "{}...".format(n))
            submenu.Append(item)
            self.Bind(wx.EVT_MENU, ablib.etc.rfunc(self.ImportLMMeetings, p),
                      item)

        return submenu

    def CreateBackup(self, fpath):
        if not conf.opt["backup/dirs"]:
            return
        try:
            # Collect proper backupdirs
            backupdirs = []
            for backupdir in conf.opt["backup/dirs"]:
                if not backupdir or backupdir.startswith("#"):
                    continue
                backupdir = ubase.get_abs_dir(backupdir,
                                              cwd=conf.CONFIGDIR_USER)
                if fpath.lower().startswith(backupdir.lower()):
                    return  # file is already a backup!
                elif backupdir not in backupdirs:
                    backupdirs.append(backupdir)

            # Save file to backupdirs
            maxnum = conf.opt["backup/maxnum"]
            dtstr = ubase.uts(time, "%Y-%m-%d-%H-%M-%S")
            for backupdir in backupdirs:
                # Create backup root
                if maxnum and not os.path.exists(backupdir):
                    os.makedirs(backupdir)

                if backupdir and os.path.exists(backupdir):
                    # Build subdir and name
                    path, ext = os.path.splitext(fpath)
                    base = os.path.basename(path)
                    subdir = re.sub(r"[\\/:]+", "-", path)
                    name = "{}_{}.backup.tmo".format(base, dtstr)

                    # Ensure the backup path will be no longer than 260 chars
                    max_subdir_len = 260 - len(backupdir) - len(name) - 2
                    subdir = ablib.ospath.trimname(
                        subdir, max_subdir_len, side="C")

                    # Extend backup dir with subdir and create it
                    backupdir = os.path.join(backupdir, subdir)
                    if maxnum and not os.path.exists(backupdir):
                        os.makedirs(backupdir)

                    # Check if last file would changed
                    backups = glob.glob(os.path.join(
                        backupdir, "*.backup.tmo"))
                    backups = sorted(
                        backups, key=lambda x: os.path.getmtime(x))

                    # Create new backup, if file was changed
                    if maxnum and not backups or \
                            int(os.path.getmtime(fpath)) != \
                            int(os.path.getmtime(backups[-1])):
                        backupfname = os.path.join(backupdir, name)
                        shutil.copy2(fpath, backupfname)
                        backups.append(backupfname)

                    # Delete existing files until max num; start by the oldest
                    while backups and len(backups) > maxnum:
                        ubase.remove_path(backups.pop(0))

        except Exception as err:
            msgdlg = wx.MessageDialog(
                self,
                _("Backup creation error:") + "\n{}".format(err),
                _("Backup error"), wx.OK | wx.ICON_ERROR)
            msgdlg.ShowModal()

    #==========#

    def SetUserName(self, event):
        toolid = event.GetId()
        dlg = renamedlg.NameDialog(self, _("Set user name"), ubase.get_user())
        dlg.SetAllowEmptyValue()
        if dlg.ShowModal() == wx.ID_OK:
            conf.opt["user"] = dlg.GetValue()
            self.tb1.SetToolLabel(toolid, ubase.get_user())
            self.UpdateToolbar()
            if conf.p:
                conf.p.lock(upd_mode=2)
        dlg.Destroy()

    def CheckPermissions(self, event):
        if not conf.p:
            return

        extra_buttons = []
        ids = [wx.NewId() for i in range(3)]
        if not self.permissions.in_progress and not self.permissions.write:
            extra_buttons.append([ids[0], _("Retry check")])
            extra_buttons.append([ids[1], _("Release")])
            extra_buttons.append(None)
        extra_buttons.append([ids[2], _("Close")])

        dlg = ablib.ui.msgdialog.MsgDlg(
            self, self.permissions.msg, _("Information"),
            extra_buttons=extra_buttons, style=wx.CENTRE | wx.ICON_INFORMATION)
        dlg.SetButtonsStyle(wx.BU_EXACTFIT)
        dlg.SetMinSize((400, -1))
        dlg.Fit()
        retcode = dlg.ShowModal()
        dlg.Destroy()

        # Reload the file and do retry the check
        if retcode == ids[0]:
            dlg = wx.MessageDialog(
                self,
                _("Before retrying the check, the project will be reloaded "
                    "automatically."),
                _("Information"), wx.OK | wx.CANCEL | wx.ICON_INFORMATION)
            if dlg.ShowModal() == wx.ID_CANCEL:
                return
            curname = conf.p.fname
            self.CloseProject(None)
            self.OpenProjectDirect(curname)

        # Release the file after user query
        elif retcode == ids[1]:
            msg = _("Are you really sure to release the TMO-Project for writing?")
            msg += "\n \n"
            msg += _("It can lead to data loss if another person had opened\n"
                     "the project at the same time!")
            dlg = wx.MessageDialog(
                self, msg,
                _("Information"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING)
            if dlg.ShowModal() == wx.ID_YES:
                self.tb1.SetToolNormalBitmap(self.tbar_items["user"][1],
                                             imglib.bmp(r"write-on"))
                self.permissions.update(
                    True, _("You had released the write permissions by hand!"))
                self.SetModify(self.is_modify)
                return True  # if write permissions are relased by hand

        return self.permissions.write  # return the state

    def ShowAllocFilterDialog(self, updatefunc=None, close=False, dlg=[None]):
        # Show or Close the dialog; it is also closed when the project
        # is closed.
        if dlg[0] or close:
            if dlg[0] and close:
                dlg[0].Close()
                dlg[0] = None
            return
        dlg[0] = allocfilterdlg.AllocFilterDialog(self, updatefunc=updatefunc)
        dlg[0].Show()

    def ShowInfoWin(self, event):
        categories = conf.p.properties["categories"]
        students = conf.p.students

        # Collect stundent groups
        groups = dict((g, 0) for g in categories.sgroups)
        for student in students:
            for group in student.groups:
                groups.setdefault(group, 0)
                groups[group] += 1

        # Build student group html string
        cell = "<tr><td>{}:</td><td>{}</td></tr>"
        gcells = []
        for group, amount in groups.items():
            group = conf.STUDENT_GROUPS.get(group, group)
            gcells.append(cell.format(group, amount))

        # Get revision info
        last_user = conf.p.revision.user or _("Unknown")
        last_modification = conf.p.revision.date
        if last_modification:
            last_modification = ubase.uts(ubase.iso2dt(last_modification),
                                          conf.DT_FORM_STD_LONG)
        else:
            last_modification = _("Unknown")

        # Build variable mapping
        mapping = {
            "last_rev_dt": str(last_modification),
            "last_rev_user": str(last_user),
            "db_version": str(conf.p.get_version(True)),
            "meetings": str(len(conf.p.meetings)),
            "nodes": str(len(conf.p.meetings.filter_nodes())),
            "sgroups": str(len(categories.sgroups)),
            "atypes": str(len(categories.atypes)),
            "asstypes": str(len(categories.asstypes)),
            "study_tables": str(len(conf.p.properties["studies"])),
            "models": str(len(conf.p.mmodels.models)),
            "blocker": str(len(conf.p.mblocker.blockers)),
            #
            "students": str(len(students)),
            "active": str(len([s for s in students if s.is_active()])),
            "passive": str(len([s for s in students if s.is_passive()])),
            "archived": str(len([s for s in students if s.is_archived()])),
            "male": str(len(students.get_males())),
            "female": str(len(students.get_females())),
            "undefined": str(len(students.get_undefined())),
            "groups": "\n".join(gcells),
        }

        # Replace variables
        replacer = replagent.Replacer(0, escape_var_chars=False)
        replacer.set_mapping(mapping)
        htmlmsg = replacer.replace(conf.PROJECT_INFO_TEMPLATE)[0]

        # Show message
        title = _("Project info")
        dlg = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self, title, htmlmsg, msgmode="WEBVIEW", size=(400, 400))
        dlg.SetFont(ubase.get_font())
        dlg.CenterOnParent()
        dlg.ShowModal()

    def OpenOptionDlg(self, event):
        lang = conf.transl.language
        cloud_opt = (conf.opt["general/cloudCheck"],
                     conf.opt["general/cloudDirs"])

        dlg = optdlg.OptionDlg(self, _("Settings"))
        if dlg.ShowModal() == wx.ID_OK:
            if conf.p:
                # Update view
                self.UpdateMainView()
                self.schedulepanel.ResetCopyBuffer()
                conf.opt.save()  # write options back now

                # Check cloud options
                new_cloud_opt = (conf.opt["general/cloudCheck"],
                                 conf.opt["general/cloudDirs"])
                if new_cloud_opt != cloud_opt:
                    self.TerminateThreads()
                    self.StartThreads()

        dlg.Destroy()

        # Check language modification
        if lang != conf.transl.language:
            msgdlg = wx.MessageDialog(
                self,
                _("You have chosen a different language.\n"
                  "{app} will now restart!").format(app=PKG_INFO["title"]),
                _("Information"), wx.OK | wx.ICON_INFORMATION)
            msgdlg.ShowModal()

            # Do restart
            self.OnClose(None, True)

    def OpenModelManager(self, event):
        dlg = mmodelmanager.MModelManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.scheduletree.RefreshTree()
            self.SetModify()
        dlg.Destroy()

    def OpenBlockerManger(self, event):
        dlg = blockermanager.BlockerManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.UpdateMainView()
            self.SetModify()
        dlg.Destroy()

    def EditProperties(self, event, page=None):
        if not conf.p:
            return
        self.ShowAllocFilterDialog(close=True)  # close it!
        properties = conf.p.properties
        dlg = propdlg.PropertiesDialog(self, properties, page)
        if dlg.ShowModal() == wx.ID_OK:
            if dlg.is_modify:
                self.UpdateMainView(tree_only_refresh=True)
                self.SetModify()
                self.schedulepanel.ResetCopyBuffer()
        dlg.Destroy()

    def EditAssignments(self, event):
        dlg = nodemanager.NodeManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.UpdateMainView()
            self.SetModify()
            self.schedulepanel.ResetCopyBuffer()
        dlg.Destroy()

    def EditStudents(self, event):
        dlg = studentmanager.StudentManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.UpdateMainView(tree_only_refresh=True)
            self.SetModify()
        dlg.Destroy()

    def EditAbsences(self, event):
        dlg = absencemanager.AbsenceManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.UpdateMainView(tree_only_refresh=True)
            self.SetModify()
        dlg.Destroy()

    #==========#

    def MultiAllocate(self, allocators):
        sellevels = self.scheduletree.GetSelectedLevels()
        if not len(sellevels):
            msgdlg = wx.MessageDialog(
                self,
                _("No selection in the Meeting tree.\n"
                  "Please select at least one object!"),
                _("Information"), wx.OK | wx.ICON_INFORMATION)
            msgdlg.ShowModal()
            return

        # Progress dialog caller
        pdlg = None
        def upd_progress(value):
            nonlocal pdlg
            msg = _("Wait until allocating is finished ...")
            total = len(sellevels)
            if not pdlg:
                pdlg = wx.ProgressDialog(
                    _("Multi-Allocate progress"), msg,
                    parent=self, style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT)
                pdlg.SetRange(total)
                return True
            else:
                msg = _("{msg} [{num} of {max} nodes]").format(
                    msg=msg, num=value, max=total)
                canceled, skipped = pdlg.Update(value, msg)
                pdlg.Fit()
                wx.GetApp().Yield()
                return canceled

        # Set working variables
        modified = False
        go_forward = True
        lpos, apos = 0, 0  # level-pos and allocator-pos

        # Initialize the allocation dialog and obtain results
        adlg = allocdlg.AllocDialog(self, multimode=True)
        adlg_return_id = adlg.ShowModal()
        if adlg_return_id not in (
            allocdlg.ID_NEXT, allocdlg.ID_PREVIOUS, allocdlg.ID_OK_NEXT,
            allocdlg.ID_OK_PREVIOUS, allocdlg.ID_AUTO):
            adlg.Destroy()
            return

        # Retrieve the allocation agent one after another in cycle.
        end_of_sel = False
        level = sellevels[lpos]
        while True:
            if not end_of_sel and adlg.IsShown():
                adlg.Hide()
            if adlg_return_id == allocdlg.ID_AUTO:
                if not upd_progress(lpos):
                    break

            # Find the next student
            visited, last_apos = 0, apos
            while not end_of_sel and visited <= len(allocators):
                try:
                    allocator = allocators[apos]
                except IndexError:
                    apos, allocator = 0, allocators[0]
                finally:
                    apos += 1
                    visited += 1

                # Build allocation agent objects and reset allocation dialog
                dragdata = agents.get_allocator(allocator)
                dropdata = agents.get_allocator(level.data)
                adlg.InitWorkMode(dragdata, dropdata)

                # Check which students are allowed at all
                isabsent = allocator.s.get_absence(level.data.get_dt())
                allowed = (not isabsent
                           or adlg_return_id in (allocdlg.ID_NEXT,
                                                 allocdlg.ID_PREVIOUS)
                           or (conf.opt["adlg/warnMode"] == 2
                               and adlg_return_id != allocdlg.ID_AUTO)
                )
                if allowed:
                    auto_mode = (conf.opt["adlg/warnMode"] >= 1
                                 and adlg_return_id == allocdlg.ID_AUTO)
                    user_mode = (conf.opt["adlg/warnMode"] == 1
                                 and adlg_return_id in (allocdlg.ID_OK_NEXT,
                                 allocdlg.ID_OK_PREVIOUS))
                    if auto_mode or user_mode:
                        if not conflictdlg.FindConflicts(
                             None, adlg.GetNode(),
                             ign_amsg=conf.opt["warning/ignAllocMsgForNew"]):
                            break
                    else:
                        break

            skip = visited > len(allocators)
            if skip:
                if adlg_return_id in (allocdlg.ID_OK_NEXT,
                                      allocdlg.ID_OK_PREVIOUS):
                    adlg.Show()
                    msgdlg = wx.MessageDialog(
                        adlg, _("No matching student found!"),
                        _("Information"), wx.OK | wx.ICON_INFORMATION)
                    msgdlg.ShowModal()

            # Do allocate
            if not skip or adlg.IsShown():
                curitem = self.scheduletree.LevelToItem(level)
                last_warn_mode = conf.opt["adlg/warnMode"]

                # Get and evaluate dialog results
                if not adlg_return_id == allocdlg.ID_AUTO:
                    self.scheduletree.SetCurrentItem(curitem)
                    self.scheduletree.EnsureVisible(curitem)

                    adlg_return_id = adlg.ShowModal()
                    go_forward, newnode = True, None
                    if adlg_return_id == allocdlg.ID_NEXT:
                        pass
                    elif adlg_return_id == allocdlg.ID_PREVIOUS:
                        go_forward = False
                    elif adlg_return_id == allocdlg.ID_OK_NEXT:
                        newnode = adlg.GetNode()
                    elif adlg_return_id == allocdlg.ID_OK_PREVIOUS:
                        go_forward, newnode = False, adlg.GetNode()
                    elif adlg_return_id == allocdlg.ID_AUTO:
                        newnode = adlg.GetNode()
                    else:
                        break

                    # Re-check changed warning mode handling
                    if conf.opt["adlg/warnMode"] != 1:
                        skip = False
                    elif conf.opt["adlg/warnMode"] != last_warn_mode:
                        apos = last_apos  # do it again!
                        continue
                else:
                    go_forward, newnode = True, adlg.GetNode()

                # Update node and views
                if newnode is not None and not skip:
                    # Check if original student is allocated; if wasn't,
                    # decrease the allocator-pos, for using the current student
                    # once again at next allocating cycle
                    name = allocator.s.name
                    if not (name in newnode.assistants or name == newnode.name):
                        apos -= 1

                    # Similar update concept as in scheduletree.ApplyDropData!
                    self.scheduletree.UpdateNode(newnode, dropdata.n)
                    conf.p.meetings.update_core_buffers()
                    self.scheduletree.RefreshItem(curitem)
                    modified = True

            # Go to next level-pos and level
            try:
                if go_forward:
                    level = sellevels[lpos+1]
                    lpos += 1
                else:
                    if not lpos:
                        raise IndexError
                    level = sellevels[lpos-1]
                    lpos -= 1
                end_of_sel = False
            except IndexError:
                end_of_sel = True
                if adlg_return_id == allocdlg.ID_AUTO:
                    break  # finsih without message at automatic mode

                adlg.Show()
                if go_forward:
                    msg = _("End of selection reached!")
                else:
                    msg = _("Start of selection reached!")
                msgdlg = wx.MessageDialog(
                    adlg, msg, _("Information"),
                    wx.OK | wx.ICON_INFORMATION)
                msgdlg.ShowModal()

        # Close progress dialog
        if pdlg:
            pdlg.Destroy()

        # Update remain views and buffer at allocation finish
        adlg.Destroy()
        if modified:
            self.UpdateMainView(tree=False)
            self.SetModify()
        self.scheduletree.SetFocus()

    #==========#

    def UpdateToolbar(self, upd_mgr=True):
        # Update/refresh the toolbar
        self.tb1.Freeze()
        self.tb1.Realize()
        self.tb1.Thaw()
        if upd_mgr:
            self.mgr.Update()

    def UpdateScheduleTree(self):
        # Update schedule panel
        self.schedulepanel.UpdateTree(self.cur_year)

    def UpdateAllocationList(self):
        # Update allocation panel
        self.allocationpanel.UpdateList()

        # Update caption afterwards; because of correct indication of
        # student number
        num = self.allocationlist.GetItemCount()
        gender = conf.opt["alist/gender"]
        log_op = conf.opt["alist/sgroupsLogicOp"]
        op_sep = " {} ".format(log_op and _("and") or _("or"))
        sel_sgroups = conf.opt["alist/sgroupsSel"]
        std_sgroups = conf.STUDENT_GROUPS
        sgroups = set(g for g, v in sel_sgroups.items() if v)

        if conf.p:
            # Remove potential obsolete sgroups; clear up
            categories = conf.p.properties["categories"]
            sgroups.intersection_update(categories.get_active_sgroups())

        if sgroups:
            sgroupnames = []
            for g in sgroups:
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

        # Get name from allocation list selection
        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                data = self.allocationlist.GetDataFromIndex(item)
                name = data.s.name

        # Get name from schedule tree selection, if fails from above
        if not max(name):
            node = self.scheduletree.GetSelectedLevelData()
            if node:
                name = node.name

        # Fill nodelist with nodes to name, if there is one. otherwise fill it
        # with all selected nodes.
        if max(name):
            nodeset = set(conf.p.meetings.get_nodes2name(name))
            nodeset.update(conf.p.meetings.get_nodes2assistant(name))
            self.nodelist.SetAssistantChecker(name)
            caption = _("Assignments [{num}, {name}]").format(
                num=len(nodeset), name=ubase.joinname(name))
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

        # Update node panel
        self.nodelist.UpdateList(nodeset)
        self.mgr.GetPane(self.nodelist).Caption(caption)

    def UpdateDetails(self):
        if not self.mgr.GetPane(self.detailswin).IsShown():
            return

        combi = None
        from_alist = False

        # Get data from allocation list selection
        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                from_alist = True
                allocator = self.allocationlist.GetDataFromIndex(item)
                combi = agents.Combi(allocator.s, allocator.n)

        # Get data from node list selection
        elif self.globsel.get("nlist") is not None:
            item = self.nodelist.GetFirstSelected()
            if item != -1:
                combi = self.nodelist.GetDataFromIndex(item).get_as_combi()

        # Get data from schedule tree selection, if fails from above
        if combi is None:
            node = self.scheduletree.GetSelectedLevelData()
            if node:
                combi = node.get_as_combi()

        # Build details and caption
        if combi:
            mapping = combi.get_unique_attr(True)
            replacer = replagent.Replacer(0, escape_var_chars=True)
            replacer.set_mapping(mapping)

            if from_alist:
                # Set details dependent to allocation list
                msg, used_vars = replacer.replace(conf.DETAILS_S_TEMPLATE)
                values = [combi.s.get_name_str(), combi.s.get_mode_str()]
                title = " – ".join(values)
            else:
                # Set details dependent to schedule tree
                if combi.n.is_blocked():
                    msg, used_vars = replacer.replace(
                        conf.DETAILS_N_TEMPLATE_WITH_BLOCKER)
                else:
                    msg, used_vars = replacer.replace(
                        conf.DETAILS_N_TEMPLATE)

                dtstr = ubase.uts(combi.n.get_exact_dt(),
                                  conf.DT_FORM_NODE)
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

        # Update detail panel
        self.detailswin.SetPage(msg)
        self.mgr.GetPane(self.detailswin).Caption(caption)

    def UpdateMainView(self, tree=True, alist=True, nlist=True, details=True,
                       tree_only_refresh=False):
        self.ResetMainViewPaneCaptions(tree, alist, nlist, details)
        if conf.p:
            if tree:
                if tree_only_refresh:
                    self.scheduletree.RefreshTree()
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
        # First reset to empty
        self.mgr.LoadPerspective(self.perspectives[0], False)
        self.mgr.LoadPerspective(conf.opt["perspective"][1], False)
        if not self.mgr.GetPane(self.schedulepanel).IsShown():
            # Load default perspective
            active = conf.opt["perspective"][0]
            conf.opt["perspective"] = [active, self.perspectives[active]]
            self.mgr.LoadPerspective(conf.opt["perspective"][1], False)
        self.mgr.GetPane(self.detailswin).Show(conf.opt["view/showDetails"])
        self.menu_items["toggle"][0].Check(conf.opt["view/showDetails"])
        self.tb1.ToggleTool(
            self.tbar_items["toggle"][0], conf.opt["view/showDetails"])
        self.ResetGlobalSelectionBuffer()
        self.ResetMainViewPaneIcons()
        self.ResetMenuAndToolbarStates(True)
        self.UpdateMainView()

    def HideMainView(self):
        if self.mgr.GetPane(self.schedulepanel).IsShown():
            conf.opt["perspective"][1] = self.mgr.SavePerspective()
            self.mgr.LoadPerspective(self.perspectives[0])
        self.ResetMenuAndToolbarStates(False)

    def ResetMenuAndToolbarStates(self, state):
        for item in self.menu_items["project"]:
            item.Enable(state)
        for item in self.tbar_items["project"]:
            self.tb1.EnableTool(item, state)
        for menu in (1, 2, 3, 4):
            self.menuBar.EnableTop(menu, state)
        self.sc1.Enable(state)
        self.searchc1.Enable(state)
        self.SetModify(self.is_modify)

    def ResetMainViewPaneIcons(self):
        self.mgr.GetPane(self.schedulepanel).Icon(
            imglib.bmp(r"mnode"))
        self.mgr.GetPane(self.allocationpanel).Icon(
            imglib.bmp(r"group-male_female"))
        self.mgr.GetPane(self.nodelist).Icon(
            imglib.bmp(r"jnode-std"))

    def ResetMainViewPaneCaptions(self, tree=True, alist=True, nlist=True,
                                  details=True):
        # Allocation panel
        if alist:
            caption = _("Students")
            self.mgr.GetPane(self.allocationpanel).Caption(caption)

        # Schedulepanel panel
        if tree:
            caption = _("Meetings")
            self.mgr.GetPane(self.schedulepanel).Caption(caption)

        # Nodelist panel
        if nlist:
            caption = _("Assignments [Unspecific selection]")
            self.mgr.GetPane(self.nodelist).Caption(caption)

        # Details panel
        if details:
            caption = _("Details [Unspecific selection]")
            self.mgr.GetPane(self.detailswin).Caption(caption)

    def ResetMatchNumLabel(self, label=""):
        self.match_num_label.SetLabel(label)
        min_size = (self.tb1.GetTextExtent(label)[0], -1)
        self.match_num_label.SetMinSize(min_size)
        self.UpdateToolbar()

    def ResetGlobalSelectionBuffer(self):
        self.globsel = {}

    def SetModify(self, state=True):
        self.is_modify = state
        if conf.opt["general/cloudCheck"]:
            if self.permissions.in_progress or not self.permissions.write:
                state = False
        for item in self.tbar_items["save"]:
            self.tb1.EnableTool(item, state)
        for item in self.menu_items["save"]:
            item.Enable(state)
        self.UpdateToolbar()

    #==========#

    def ShowPerspective1(self, event):
        conf.opt["perspective"] = [1, self.perspectives[1]]
        self.ShowMainView()

    def ShowPerspective2(self, event):
        conf.opt["perspective"] = [2, self.perspectives[2]]
        self.ShowMainView()

    def ShowPerspective3(self, event):
        conf.opt["perspective"] = [3, self.perspectives[3]]
        self.ShowMainView()

    def ShowPerspective4(self, event):
        conf.opt["perspective"] = [4, self.perspectives[4]]
        self.ShowMainView()

    def ShowPerspective5(self, event):
        conf.opt["perspective"] = [5, self.perspectives[5]]
        self.ShowMainView()

    def ShowPerspective6(self, event):
        conf.opt["perspective"] = [6, self.perspectives[6]]
        self.ShowMainView()

    def ShowPerspective7(self, event):
        conf.opt["perspective"] = [7, self.perspectives[7]]
        self.ShowMainView()

    def ShowPerspectiveFree(self, event):
        conf.opt["perspective"] = ["free", self.perspectives["free"]]
        self.ShowMainView()

    def FoldUnfoldTree(self, event):
        self.scheduletree.Freeze()

        # Search all folded and unfolded items
        folded = []
        unfolded = []
        for item, level in self.scheduletree.IterTree():
            if level.children:
                if self.scheduletree.IsExpanded(item):
                    folded.append(item)
                else:
                    unfolded.append(item)

        # Do folding/unfolding
        if not folded:
            self.scheduletree.SmartExpand()
        elif unfolded:
            for item in unfolded:
                self.scheduletree.Expand(item)  # expand all items
        else:
            for item, level in self.scheduletree.IterChildren():
                self.scheduletree.Collapse(item)  # collapse only top items

        # Ensure the selection is visible
        selitems = self.scheduletree.GetSelectedItems()
        if selitems and self.scheduletree.IsSelected(selitems[0]):
            self.scheduletree.EnsureVisible(selitems[0])

        self.scheduletree.Thaw()

    def ToggleDetails(self, event):
        state = self.mgr.GetPane(self.detailswin).IsShown() ^ 1
        conf.opt["view/showDetails"] = state

        # Before hide save current size of detail pane for later restore
        if not conf.opt["view/showDetails"]:
            conf.opt["perspective"][1] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.detailswin).Show(state)
        self.menu_items["toggle"][0].Check(state)
        self.tb1.ToggleTool(self.tbar_items["toggle"][0], state)
        self.ResetMenuAndToolbarStates(True)
        self.UpdateMainView(tree=False, alist=False, nlist=False)

    def ToggleGridStyle(self, event):
        state = conf.opt["view/showGrid"] ^ 1
        conf.opt["view/showGrid"] = state
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.EnableGridStyle(state)
            win.Refresh()

    def ToggleZebraStyle(self, event):
        state = conf.opt["view/showZebra"] ^ 1
        conf.opt["view/showZebra"] = state
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.EnableZebraStyle(state)
            win.Refresh()

    #==========#

    def NewProject(self, event):
        if conf.p and not self.is_modify:
            msgdlg = wx.MessageDialog(
                self,
                _("Close opened TMO-Project?"),
                _("Close?"), wx.YES_NO | wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_YES:
                return
        elif not self.CloseProject(None):
            return

        # Create new
        self.ShowMainView()
        self.SetTitle("{} [{}]".format(self.win_title, _("*New TMO-Project")))
        conf.set_activ_project(project.Project(None, True))
        conf.p.open()
        conf.p.set_progress_func(self.SetProgress)

        # Load nodes in listctrl
        self.UpdateMainView()
        self.SetModify()
        self.schedulepanel.ResetCopyBuffer()

        # (re)starts thread
        self.StartThreads()

    def OpenProjectDirect(self, path):
        path = ubase.get_abs_dir(path)
        if not os.path.exists(path):
            return

        self.ShowMainView()
        conf.opt["lastDir"] = os.path.dirname(path)
        self.SetTitle("{} [{}]".format(self.win_title, path))

        # Open project
        self.Enable(False)
        try:
            self.CreateBackup(path)  # evt. create a backup
            conf.set_activ_project(project.Project(path, True))
            if not conf.p.open():
                self.FlushProject()
                return
            conf.p.set_progress_func(self.SetProgress)
            self.SetProgress(maxval=conf.p.get_elem_num())
            if not conf.p.read():
                self.FlushProject()
                return
        finally:
            self.SetProgress(reset=True)
            self.Enable(True)

        # Reset current year here, then tree is always updated in the next
        # steps
        self.cur_year = None

        # Load nodes in tree
        today = datetime.datetime.today()
        self.schedulepanel.ResetCopyBuffer()
        if conf.opt["general/go2curWeekAtOpen"]:
            self.Go2NearestMeeting(today)
        else:
            self.Go2FirstMeetingOfYear(today.year)

        # (re)starts thread
        self.StartThreads()

        # Open notes contingently
        if conf.opt["props/showNotesAtOpen"]:
            if conf.p.properties.get("notes", ""):
                wx.CallAfter(self.EditProperties, None, 3)

    def OpenProject(self, event):
        # Open new
        opendir = self.GetCurWorkDir()
        fdlg = wx.FileDialog(self, _("Open TMO-Project"), opendir,
                             wildcard=ubase.get_fd_wildcards(1,),
                             style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() != wx.ID_OK:
            return
        if not self.CloseProject(None):
            return
        self.OpenProjectDirect(fdlg.GetPath())

    def SaveProject(self, event, called_at_closing=False):
        if not conf.p.fname:
            return self.SaveProjectAs(None, called_at_closing)
        elif not self.permissions.write:
            if not self.CheckPermissions(None):
                return False

        # Check permissions again (could be updated in above clause)
        if self.is_modify and self.permissions.write:
            self.Enable(False)
            self.SetProgress(maxval=conf.p.get_elem_num())
            if conf.p.save():
                self.SetModify(False)
            self.SetProgress(reset=True)
            self.Enable(True)
        return True

    def SaveProjectAs(self, event, called_at_closing=False):
        opendir = self.GetCurWorkDir()
        fdlg = wx.FileDialog(self, _("Save TMO-Project as"), opendir,
                             wildcard=ubase.get_fd_wildcards(1,),
                             style=wx.FD_SAVE)
        if fdlg.ShowModal() != wx.ID_OK:
            return

        oldpath = conf.p.fname
        path = fdlg.GetPath()
        path = os.path.splitext(path)[0] + ".tmo"
        fdlg.Destroy()

        # Ask, if file exist
        if os.path.exists(path):
            msgdlg = wx.MessageDialog(
                self,
                _("This TMO-Project exist already. Overwrite?"),
                _("Overwrite?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
            if msgdlg.ShowModal() != wx.ID_YES:
                return

        # Close running threads
        self.TerminateThreads()

        # Save project as
        conf.p.unlock()
        conf.p.set_fname(path)
        self.Enable(False)
        self.SetProgress(maxval=conf.p.get_elem_num())
        if conf.p.save():
            self.SetModify(False)
        self.SetProgress(reset=True)
        self.Enable(True)

        # (re)starts thread if application is not at closing
        if not called_at_closing:
            self.StartThreads()

        conf.opt["lastDir"] = os.path.dirname(path)
        self.SetTitle("{} [{}]".format(self.win_title, path))
        return True

    def SaveProjectAtClosing(self):
        if conf.p and self.is_modify and self.permissions.write:
            msgdlg = wx.MessageDialog(
                self,
                _("Save opened TMO-Project?"),
                _("Save?"), wx.YES_NO | wx.CANCEL | wx.ICON_INFORMATION)

            returncode = msgdlg.ShowModal()
            if returncode == wx.ID_YES:
                return self.SaveProject(None, called_at_closing=True)
            elif returncode == wx.ID_NO:
                return True
            elif returncode == wx.ID_CANCEL:
                return False
        return True

    def CloseProject(self, event):
        if not self.SaveProjectAtClosing():
            return

        if conf.p:
            conf.opt["lastFile"] = conf.p.fname
            if conf.p.fname and conf.opt["backup/atClosing"]:
                self.CreateBackup(conf.p.fname)  # evt. make backup

            # Restore the pane before save perspective
            centerpane = self.mgr.GetPane(self.schedulepanel)
            if centerpane.IsMaximized():
                self.mgr.RestorePane(centerpane)
            conf.opt["perspective"][1] = self.mgr.SavePerspective()

            conf.p.unlock()
        else:
            conf.opt["lastFile"] = None
        conf.p = None

        # Reset list and project
        self.FlushProject()
        return True

    def FlushProject(self):
        # Close running threads
        self.TerminateThreads()

        # Close possible opened filter dialog
        self.ShowAllocFilterDialog(close=True)

        # Reset global selection buffer
        self.ResetGlobalSelectionBuffer()

        # Clear search field and match number label
        self.searchc1.ChangeValue("")
        self.match_num_label.SetLabel("")

        # Reset notify item
        self.tb1.SetToolNormalBitmap(self.tbar_items["notify"][0],
                                     imglib.bmp(r"notify"))

        # Reset list and project, ergo flush it
        conf.set_activ_project(project.Project(None, True))
        conf.p.open()
        self.UpdateMainView()
        conf.set_activ_project(None)

        self.permissions.update(False, in_progress=True)
        self.SetModify(False)
        self.HideMainView()
        self.SetTitle(self.win_title)
        return True

    #==========#

    def PrintNodes(self, event):
        if not conf.p:
            return

        if event.IsDropDownClicked():
            tb = event.GetEventObject()
            tb.SetToolSticky(event.GetId(), True)

            # Create the popup menu
            popupmenu = wx.Menu()
            self.schedulepanel.PrintSubmenu(popupmenu)

            # Line up our menu with the button
            rect = tb.GetToolRect(event.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            pt = self.ScreenToClient(pt)

            self.PopupMenu(popupmenu, pt)

            # Make sure the button is "un-stuck"
            tb.SetToolSticky(event.GetId(), False)

        else:
            self.schedulepanel.ChoosePrintTemplate(None)

    def SelectNodes(self, event):
        if not conf.p:
            return

        if event.IsDropDownClicked():
            tb = event.GetEventObject()
            tb.SetToolSticky(event.GetId(), True)

            # Create the popup menu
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
                      ablib.etc.rfunc(self.SelectNodes2OpenWeeks, True), item)

            # Line up our menu with the button
            rect = tb.GetToolRect(event.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            pt = self.ScreenToClient(pt)

            self.PopupMenu(popupmenu, pt)

            # Make sure the button is "un-stuck"
            tb.SetToolSticky(event.GetId(), False)

        else:
            self.Go2NearestMeeting(datetime.datetime.today())

    #==========#

    def Go2FirstMeetingOfYear(self, year):
        if not conf.p:
            return

        # Reset filter and set current year
        if self.cur_year != year or self.searchc1.GetValue():
            if self.cur_year != year:
                self.cur_year = year
                self.sc1.SetValue(year)
            self.searchc1.ChangeValue("")
            self.UpdateMainView()

        # Find first meeting of year, if scope extension is on
        selitem = None
        if conf.opt["display/scopeExtn"]:
            for item, level in self.scheduletree.IterChildren():
                if level.data.get_dt().year == year:
                    selitem = item
                    break

        # Select and make item visible
        self.scheduletree.Freeze()
        if selitem:
            self.scheduletree.EnsureVisibleAtDisplayLine(selitem)
            self.scheduletree.SelectSingle(selitem)
        else:
            self.scheduletree.SelectSingle(self.scheduletree.GetFirstItem())
        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def Go2NearestMeeting(self, today):
        if not conf.p:
            return

        # Reset filter and set current year
        year = today.year
        if self.cur_year != year or self.searchc1.GetValue():
            if self.cur_year != year:
                self.cur_year = year
                self.sc1.SetValue(year)
            self.searchc1.ChangeValue("")
            self.UpdateMainView()

        # Find start and end of current week
        start = ubase.conv_dt(today-datetime.timedelta(today.weekday()))
        end = ubase.conv_dt(start+datetime.timedelta(6), 23, 59, 59)

        # Detect the nearest date to today (if possible in future)
        selitem = None
        for item, level in self.scheduletree.IterChildren():
            meeting_dt = level.data.dt
            if meeting_dt >= start and meeting_dt <= end:
                selitem = item
                if meeting_dt >= today:
                    break

        # Select and make item visible
        if selitem:
            self.scheduletree.Freeze()
            self.scheduletree.EnsureVisibleAtDisplayLine(selitem)
            self.scheduletree.SelectSingle(selitem)
            self.scheduletree.Thaw()
            self.scheduletree.SetFocus()
        else:
            msgdlg = wx.MessageDialog(
                self,
                _("There is no meeting in current week!"),
                _("Note"), wx.OK | wx.ICON_EXCLAMATION)
            msgdlg.ShowModal()

    def SelectNodes2UntilEnd(self, event):
        if not conf.p:
            return

        # Select all with and above the first founded selected item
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
        if not conf.p:
            return

        # Find start of current week
        today = datetime.datetime.today()
        start = ubase.conv_dt(today-datetime.timedelta(today.weekday()))

        # Select all open or all open occupied weeks, depending on the calling
        # mode (occupied = weeks that have at least one name allocated)
        self.scheduletree.Freeze()
        self.scheduletree.UnselectAll()
        for item, level in self.scheduletree.IterChildren():
            data = level.data
            meeting_dt = data.get_dt()
            if meeting_dt >= start:
                # Collect sub children
                items = [item]
                is_occupied = data.has_name() or data.assistants
                for subitem, sublevel in self.scheduletree.IterTree(item):
                    subdata = sublevel.data
                    items.append(subitem)
                    if not is_occupied:
                        is_occupied = subdata.has_name() or subdata.assistants

                # Do select
                if not check_occupation or is_occupied:
                    for item in items:
                        if not self.scheduletree.HasSelection():
                            self.scheduletree.EnsureVisibleAtDisplayLine(item)
                        self.scheduletree.Select(item)

        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    #==========#

    def OnSetSearchMenu(self, event):
        self.searchc1.SetMenu(self.CreateSearchMenu(wx.Menu()))

    def CreateSearchMenu(self, popupmenu):
        call = ablib.etc.rfunc

        def setmode(event, mode):
            conf.opt["tree/searchOpt"]["mode"] = mode
            self.searchc1.SetDescriptiveText(conf.MW_SEARCH_MODES[mode])
            if self.searchc1.GetValue():
                self.MarkAllMatches()

        def setoption(event, opt):
            conf.opt["tree/searchOpt"][opt] = event.IsChecked()
            if self.searchc1.GetValue():
                self.MarkAllMatches()

        for mode in range(len(conf.MW_SEARCH_MODES)):
            item = wx.MenuItem(popupmenu, -1, conf.MW_SEARCH_MODES[mode],
                               kind=wx.ITEM_CHECK)
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, call(setmode, mode), item)
            item.Check(conf.opt["tree/searchOpt"]["mode"] == mode)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Match case"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, call(setoption, "matchcase"), item)
        item.Check(conf.opt["tree/searchOpt"]["matchcase"])

        item = wx.MenuItem(popupmenu, -1, _("Inverse"),
                           kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, call(setoption, "inverse"), item)
        item.Check(conf.opt["tree/searchOpt"]["inverse"])

        return popupmenu

    def OnSetFilterColumns(self, event, init_id=None):
        item = init_id or event.GetId()

        choices = [c.label for c in scheduletree.COLUMNS]
        if init_id is None:
            dlg = checkdlg.CheckDialog(self, _("Columns"), choices,
                                       add_multi_item=True)
            dlg.SetSelection(self.search_cols)
            if dlg.ShowModal() != wx.ID_OK:
                return

            sel = dlg.GetSelection()
            dlg.Destroy()
            if sel == self.search_cols:
                return
            self.search_cols.clear()
            if len(sel) < len(choices):
                self.search_cols.extend(sel)

        # Reset button label
        label = ""
        if self.search_cols:
            label = "'{}'".format(choices[self.search_cols[0]])
            if len(self.search_cols) > 1:
                label += " + {} ...".format(len(self.search_cols)-1)
        self.tb1.SetToolLabel(item, label)
        self.Layout()

        # Update list
        if init_id is None:
            self.UpdateToolbar()
            if self.searchc1.GetValue():
                self.MarkAllMatches()

    #==========#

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
        if not conf.p:
            return

        # Check direction: 0=mark all, -1=go back, 1=go ahead
        markall = not direction

        # Initialize search mode
        searchmode = conf.opt["tree/searchOpt"]["mode"]
        start_dt, until_end = None, False
        if searchmode == 1:
            start_dt = datetime.datetime.today()
        elif searchmode == 2:
            until_end = True

        # Build search filter function; filters can separated with "|"
        findstr = self.searchc1.GetValue()
        if not findstr and default:
            findstr = default
            self.searchc1.ChangeValue(findstr)
        elif not findstr and markall:
            self.ClearAllMatches(None)
            return
        elif not findstr:
            return

        inverse = conf.opt["tree/searchOpt"]["inverse"]
        flags = (0 if conf.opt["tree/searchOpt"]["matchcase"]
                 else re.I)
        regex = re.compile(ubase.get_enhanced_findstr(findstr), flags)
        search_filter = (lambda x: regex.match(x))

        # Detect current selection
        cursel = self.scheduletree.GetSelections()
        curselnum = len(cursel)
        if curselnum != 1:
            curitem = self.scheduletree.GetCurrentItem()
        else:
            curitem = cursel[0]
        self.scheduletree.UnselectAll()

        # Set search columns
        columns = self.search_cols
        if not columns:
            columns = range(self.scheduletree.GetColumnCount())

        # Found all matching items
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
                if search_filter(value):
                    if not inverse:
                        searchbuf.append(item)
                        break
                    anymatch = True
            if inverse and not anymatch:
                searchbuf.append(item)

        # Limit search buffer according to the searchmode
        if until_end:
            searchbuf = area2
            if not markall:
                if direction == -1:
                    curitem = None
                elif searchbuf and curselnum <= 1:
                    searchbuf.pop(0)
        else:
            searchbuf = area1 + area2

        # Do mark
        total, selpos = len(searchbuf), None
        if searchbuf:
            if markall:
                # Mark all and set visible item
                for item in searchbuf:
                    self.scheduletree.Select(item)
                curitem = area2[0] if area2 else area1[0]
                self.scheduletree.SetCurrentItem(curitem)
                self.scheduletree.EnsureVisible(curitem)
            else:
                # Jump to next item in given direction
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

        # Update toolbar search-info label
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

    #==========#

    def ImportStudentsFromProject(self, event):
        if not conf.p:
            return

        opendir = self.GetCurWorkDir()
        fdlg = wx.FileDialog(self, _("Import students from TMO-Project"),
                             opendir, wildcard=ubase.get_fd_wildcards(1,),
                             style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() != wx.ID_OK:
            return

        importpath = fdlg.GetPath()
        if conf.p.fname:
            self.CreateBackup(conf.p.fname)  # evt. create a backup

        # Importing students
        try:
            imp_project = project.Project(importpath)
            if not imp_project.read(imp_project.read_students):
                return
            imp_students = imp_project.get_students()
            del imp_project

            # Check update state
            new_students = set()
            upd_students = set()
            sgroups = set(conf.p.properties["categories"].sgroups)
            for student in imp_students:
                # Remove 'bad' groups before importing!
                student.groups.intersection_update(sgroups)
                if conf.p.students.has(student):
                    upd_students.add(student)
                else:
                    new_students.add(student)

            # Show import choice
            msg_n = ngettext("add one new", "add {num} new",
                             len(new_students)).format(num=len(new_students))
            msg_u = ngettext("overwrite one existing",
                             "overwrite {num} existing",
                             len(upd_students)).format(num=len(upd_students))

            msgdlg = ablib.ui.msgdialog.MsgDlg(
                self,
                _("Select, which students you want to import ..."),
                _("Import choice"),
                checks=[(msg_n, bool(new_students)), (msg_u, 0)],
                style=wx.OK | wx.CANCEL | wx.ICON_QUESTION)
            msgdlg.CenterOnParent()
            if msgdlg.ShowModal() == wx.ID_CANCEL:
                return

            # Do import
            if msgdlg.GetCheckBoxState(0):
                conf.p.students.update(new_students)
            else:
                new_students.clear()
            if msgdlg.GetCheckBoxState(1):
                conf.p.students.update(upd_students)
            else:
                upd_students.clear()

        except Exception as err:
            msgdlg = wx.MessageDialog(
                self, "{}".format(err),
                _("Import error"), wx.OK | wx.ICON_ERROR)
            msgdlg.ShowModal()
            return

        # Update listctrl
        if new_students or upd_students:
            self.UpdateMainView(tree=False)
            self.SetModify()

        # State info message
        msg = _("Imported students: {add} added and {mod} updated!")
        msg = msg.format(add=len(new_students), mod=len(upd_students))
        dlg = wx.MessageDialog(self, msg,
                               _("Summary"), wx.OK | wx.ICON_INFORMATION)
        dlg.ShowModal()

    #==========#

    def AddNewMeetings(self, event):
        if not conf.p:
            return
        self.schedulepanel.AddNewMeetings(None)

    def ImportLMMeetings(self, event, lang=""):
        opendir = os.path.expanduser("~")
        fdlg = wx.FileDialog(
            self, _("Import Life and Ministry Meetings"),
            opendir, wildcard=ubase.get_fd_wildcards(4,),
            style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST)
        if fdlg.ShowModal() == wx.ID_OK:
            paths = fdlg.GetPaths()

            # Import meetings from given epub files
            try:
                epubdata = []  # list of tuples => [(meeting, metadata), ..]
                for path in paths:
                    epub = epubparser.EpubImporter(path)
                    metadata = epub.get_metadata()
                    study_src = (conf.opt["props/activeStudySrc"] or
                                 conf.STUDY_SOURCES_LIST[0])
                    for meeting in epub.get_meetings(lang, study_src):
                        epubdata.append((meeting, metadata))
            except Exception as err:
                contact_info = _("Please contact the author of {app} in case "
                                 "of unsolvable problems.").format(
                                 app=PKG_INFO["title"])
                msgdlg = wx.MessageDialog(
                    self,
                    _("Import error:") + "\n{}\n\n{}".format(err, contact_info),
                    _("Import error"), wx.OK | wx.ICON_ERROR)
                msgdlg.ShowModal()
                return

            # Open meeting import dialog
            mtyp = 1  # see conf.MEETING_TYPES
            dlg = importdlg.ImportDialog(self, _("Import meetings"),
                                         epubdata, mtyp)
            if dlg.ShowModal() == wx.ID_OK:
                new_meetings, upd_meetings = dlg.GetSelSepMeetings()[:2]

                # Set new meetings
                for meeting in new_meetings:
                    conf.p.meetings.set(meeting)

                # Update existing meetings
                for meeting in upd_meetings:
                    conf.p.meetings.update(meeting)

                # Update views
                self.UpdateMainView(alist=False)
                self.scheduletree.Select2Data(new_meetings+upd_meetings)
                self.SetModify()

                # Show import result message
                msg = _("Imported meetings: {add} added and {mod} updated!")
                msg = msg.format(add=len(new_meetings), mod=len(upd_meetings))
                msgdlg = wx.MessageDialog(
                    self, msg,
                    _("Meeting import report"), wx.OK | wx.ICON_INFORMATION)
                msgdlg.ShowModal()

    #==========#

    def GetPendingNotifyNodes(self):
        if conf.p:
            mindt = datetime.datetime.today()
            maxdt = mindt + datetime.timedelta(conf.opt["email/period"])
            pending_nodes = []
            for node in conf.p.meetings.get_nodes2period(mindt, maxdt):
                mailto = units.get_student2node(node).mailto
                if not mailto or node.is_dt_in_past() or \
                        node.is_notified_in_period(conf.opt["email/period"]):
                    continue
                pending_nodes.append(node)
            return pending_nodes

    def NotifyAutomatic(self, bmp_red, bmp_green):
        thread = threading.current_thread()
        bitmaps = [bmp_red, bmp_green]
        item = self.tbar_items["notify"][0]
        rect = self.tb1.GetToolRect(item)

        # Signalizing function
        def do_signal(bmp_num):
            if self.tb1.GetToolEnabled(item):
                self.tb1.SetToolNormalBitmap(item, bitmaps[bmp_num])
                self.RefreshRect(rect)

        # Start observing signalizing
        try:
            thread.wait(1)
            while not thread.terminated:
                # Signalizing pending nodes
                if conf.opt["email/signalize"]:
                    if self.GetPendingNotifyNodes():
                        for i in range(1, 11):
                            # Signal blinking bitmap
                            wx.CallAfter(do_signal, i % 2)
                            if thread.wait(0.5) or \
                                    not conf.opt["email/signalize"]:
                                wx.CallAfter(do_signal, 0)
                                break
                    else:
                        thread.wait(5)
                thread.wait(1)

        except Exception as err:
            logger.error("NotifyAutomaticError: {}".format(err))

    def CloudChecker(self, bmp_on, bmp_off, bmp_refresh):
        thread = threading.current_thread()
        bitmaps = [bmp_on, bmp_off, bmp_refresh]
        item = self.tbar_items["user"][1]
        rect = self.tb1.GetToolRect(item)
        check_interval = 20

        # Change bitmap
        def change_bmp(bmp_num):
            if self.tb1.GetToolEnabled(item):
                self.tb1.SetToolNormalBitmap(item, bitmaps[bmp_num])
                self.SetModify(self.is_modify)

        # Message dialog
        def show_read_only_msg():
            self.permissions.add_msg(
                "\n \n",
                _("The TMO-Project is opened only in read mode.\n"
                  "Subsequent modifications cannot be saved!"))
            dlg = ablib.ui.msgdialog.MsgDlg(
                self, self.permissions.msg,
                _("Information"),
                style=wx.OK | wx.CENTRE | wx.STAY_ON_TOP | wx.ICON_INFORMATION)
            dlg.SetButtonsStyle(wx.BU_EXACTFIT)
            dlg.SetMinSize((400, -1))
            dlg.Fit()
            dlg.ShowModal()
            dlg.Destroy()

        # Start cloud checking
        try:
            self.permissions.update(False, in_progress=True)
            wx.CallAfter(change_bmp, 2)
            thread.wait()
            while not thread.terminated:
                if not conf.p:
                    self.permissions.update(False, in_progress=True)
                    wx.CallAfter(change_bmp, 1)

                elif not conf.p.fname:
                    self.permissions.update(
                        True,
                        _("The TMO-Project has not yet been saved."),
                        in_progress=True)
                    wx.CallAfter(change_bmp, 0)

                elif not conf.opt["general/cloudCheck"]:
                    conf.p.unlock()
                    self.permissions.update(
                        True,
                        _("The checking of write permissions in cloud folders\n"
                          "is disabled in the settings."),
                        in_progress=True)
                    wx.CallAfter(change_bmp, 0)

                elif not ubase.is_cloud_dir(conf.p.fname):
                    conf.p.unlock()
                    self.permissions.update(
                        True,
                        _("The checking of write permissions in cloud folders\n"
                          "is not active on this TMO-Project path."),
                        in_progress=True)
                    wx.CallAfter(change_bmp, 0)

                elif not ubase.is_cloud_accessible(conf.p.fname):
                    if not conf.p or not conf.opt["general/cloudCheck"]:
                        # If project was closed or cloud check was disabled
                        # during the running cloud check!
                        continue
                    conf.p.unlock()
                    self.permissions.update(
                        False,
                        _("It seems there is no cloud access. Please check\n"
                          "your internet connection."))
                    wx.CallAfter(change_bmp, 1)
                    wx.CallAfter(show_read_only_msg)

                else:
                    conf.p.lock(upd_mode=1)
                    if not thread.wait(timeout=check_interval):
                        info = conf.p.get_access_info(exclude_self=True)
                        if info:
                            conf.p.unlock()
                            user = [v.user for v in info.values()]
                            self.permissions.update(
                                False,
                                _("This TMO-Project is already opened by:\n"
                                  "{user}").format(user=", ".join(user)))
                            wx.CallAfter(change_bmp, 1)
                            wx.CallAfter(show_read_only_msg)
                        else:
                            self.permissions.update(True)
                            wx.CallAfter(change_bmp, 0)
                    else:
                        wx.CallAfter(change_bmp, 0)

                thread.wait()

        except Exception as err:
            logger.error("CloudCheckerError: {}".format(err))

    def NotifyPendingStudents(self, event):
        pending_nodes = self.GetPendingNotifyNodes()

        # Check pending notifications
        if not pending_nodes:
            dlg = wx.MessageDialog(
                self, _("No pending notifications!"),
                _("Information"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        server = mailing.EmailNotification(self)
        if server.arrange_and_send(pending_nodes):
            self.scheduletree.RefreshTree()
            self.scheduletree.SetFocus()
            self.SetModify()

    #==========#

    def OnHelp(self, event):
        chm = "{}.chm".format(PKG_INFO["label"])
        for lang in (conf.transl.language, "en"):
            chmfile = os.path.join(conf.APPDIR, "doc", lang, chm)

            if os.path.exists(chmfile):
                break
            elif lang == "en":
                return

            dlg = wx.MessageDialog(
                self,
                _("There is no helpfile in the current language!\n"
                  "Would you open the English helpfile?"),
                _("Information"), wx.YES_NO | wx.ICON_INFORMATION)
            if dlg.ShowModal() != wx.ID_YES:
                return

        try:
            temp = os.path.join(tempfile.gettempdir(), chm)
            ablib.ospath.copyfile(chmfile, temp)
            ablib.ospath.startfile(temp)
        except OSError:
            dlg = wx.MessageDialog(
                self, _("Help is already opened!"),
                _("Information"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()

    def OnChangelog(self, event):
        name = os.path.splitext(os.path.basename(conf.CHANGELOGFILE))[0]
        temp = os.path.join(tempfile.gettempdir(), "{}.txt".format(name))
        with open(conf.CHANGELOGFILE, "r", encoding="utf-8") as f, \
                open(temp, "w", encoding=f.encoding) as f_temp:
            f_temp.write(f.read())
            ablib.ospath.startfile(f_temp.name)

    def OnOpenHomepage(self, event):
        webbrowser.open_new_tab(ubase.get_web_url_lang_domain())

    def OnOpenJwOrg(self, event):
        webbrowser.open_new_tab("https://www.jw.org")

    def OnCheckForUpdates(self, event=None, consider_interval=False):
        sec2epoche = time.time()

        # If consider_interval is true, then do checking only when necessary
        if consider_interval:
            if not conf.opt["newUpdAvailable"]:
                if conf.opt["lastUpdCheck"]+(3600*24*7) >= sec2epoche:
                    return
        conf.opt["lastUpdCheck"] = sec2epoche

        # Start update checking in a separate thread
        updater = asynchro.UpdaterThread()
        updater.daemon = True
        updater.start()

        pdlg = None
        keepGoing = True
        while keepGoing:
            wx.GetApp().Yield()
            updater.join(0.1)
            if not updater.is_alive():
                break

            if not pdlg:
                # Show first after two cycles
                pdlg = wx.ProgressDialog(
                    _("Checking for updates"),
                    _("Wait until update check is finished ..."),
                    parent=self, style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT)
            elif pdlg:
                keepGoing, skip = pdlg.Pulse()

        if pdlg:
            wx.MilliSleep(100)  # wait for closing the progress dialog
            pdlg.Destroy()

        # Check results
        if updater.upd_err:
            msgdlg = wx.RichMessageDialog(
                self,
                _("The update check has failed!"),
                _("Error"), wx.OK | wx.ICON_ERROR)
            msgdlg.ShowDetailedText("{}".format(updater.upd_err))
            msgdlg.ShowModal()
            return
        elif updater.upd_version:
            latestversion = ablib.pkginfo.Version(updater.upd_version)
        else:
            return

        # Show results and reset version dependent options if necassary
        curversion = ablib.pkginfo.Version(PKG_INFO["version"])
        is_upd = latestversion > curversion
        conf.opt["newUpdAvailable"] = is_upd
        if not is_upd and not event:
            return  # don't show 'no version msg' if method starts without evt
        elif not is_upd:
            msg = _("No new version found!\n"
                    "The {app} is up to date.").format(app=PKG_INFO["title"])
        else:
            msg = _("There is an update for the {app} available!\n"
                    "You can download it from the homepage.").format(
                        app=PKG_INFO["title"])

        # Show update-message
        msg = ubase.escape_html(msg, {ord("\n"): "<br>"})
        htmlmsg = conf.UPDATE_INFO_TEMPLATE.format(
            message=msg,
            newversion=str(latestversion),
            downloadurl=ubase.get_web_url_lang_domain("download.html"),
            iconfile=conf.UPDICON,
        )

        title = _("Update info")
        dlg = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self, title, htmlmsg,
            msgmode="HTML", size=(500, 220), style=wx.DEFAULT_DIALOG_STYLE)
        dlg.SetFont(ubase.get_font())
        dlg.ShowViewPosButton(False)
        dlg.CenterOnParent()
        dlg.ShowModal()

    def OnOpenUserConfigDir(self, event):
        ablib.ospath.startfile(conf.CONFIGDIR_USER)

    def OnInfo(self, event):
        htmlmsg = conf.ABOUT_INFO_TEMPLATE.format(
            name=PKG_INFO["title"],
            changedate=PKG_INFO["date"],
            version=PKG_INFO["version"],
            web_url=ubase.get_web_url_lang_domain(),
            email="mailto:{}".format(PKG_INFO["author_email"]),
            licfile=conf.LICENSEFILE,
            iconfile=conf.APPICON,
        )

        title = _("About {app}").format(app=PKG_INFO["title"])
        dlg = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self, title, htmlmsg,
            msgmode="HTML", size=(400, 320), style=wx.DEFAULT_DIALOG_STYLE)
        dlg.SetFont(ubase.get_font())
        dlg.ShowViewPosButton(False)
        dlg.CenterOnParent()
        dlg.ShowModal()

    #==========#

    def OnClose(self, event, restart=False):
        # Check user intervention
        if not self.CloseProject(None):
            if not restart:  # do restart anyhow at Cancel!
                return

        # Terminate allocation list lrt scheduler
        self.allocationpanel.lrt_scheduler.terminate()

        # Save dimension
        conf.opt["dimensions"].save_dim(self)
        self.mgr.UnInit()

        # Save last file relativ to appdir (if is relative!)
        if conf.opt["lastFile"]:
            try:
                if conf.opt["lastFile"].startswith(conf.APPDIR):
                    conf.opt["lastFile"] = os.path.relpath(
                        conf.opt["lastFile"], conf.APPDIR)
            except ValueError:
                pass

        # Write last result to clipboard and avoid to clear it
        try:
            if not wx.TheClipboard.IsOpened():
                wx.TheClipboard.Open()
            wx.TheClipboard.Flush()
        finally:
            wx.TheClipboard.Close()

        # Exit
        self.Destroy()
        try:
            sys.exit()
        finally:
            # Restart the application
            if restart:
                args = [sys.executable]
                if not hasattr(sys, "frozen"):
                    args.append(sys.argv[0])  # if not freezed with cx_freeze
                if not conf.opt["general/openLastFile"]:
                    if conf.opt["lastFile"]:
                        # Open last file always if auto restart was triggered
                        args.append(conf.opt["lastFile"])
                subprocess.Popen(args)


#=============================================================================#

class BaseApp(wx.App):
    def OnInit(self):
        # Piping logging messages
        wx.Log.SetActiveTarget(wx.LogStderr())
        # wx.Log.SetLogLevel(0)

        # Set wx locale
        self.locale = wx.Locale(conf.transl.wx_language_info.Language)

        # App naming
        appid = "{}-{}".format(PKG_INFO["name"], wx.GetUserId())

        # Show frame
        tempdir = wx.StandardPaths.Get().GetTempDir()
        self.instance = wx.SingleInstanceChecker(appid, path=tempdir)
        if not self.instance.IsAnotherRunning():
            app = BaseFrame(None, PKG_INFO["title"])
            app.Show(True)
            self.SetTopWindow(app)
        else:
            msg = _("The {app} is already opened!").format(app=PKG_INFO["title"])
            msgdlg = wx.MessageDialog(
                None, msg, _("Information"), wx.OK | wx.ICON_EXCLAMATION)
            msgdlg.ShowModal()

        return True
