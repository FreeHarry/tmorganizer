# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Contains the main window.
"""

import csv
import datetime
import glob
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import ablib.etc
import ablib.ospath
import ablib.pkginfo
import ablib.progressbar
import ablib.ui.busywin
import ablib.ui.msgdialog
import ablib.ui.scrollmsgdialog
import ablib.ui.statusbar
import wx
import wx.aui as aui
from ablib.ui.scaling import dlu

from tmorganizer import PKG_INFO, conf, i18n, imglib, mailing
from tmorganizer.core import agents, project, units
from tmorganizer.parsing import epubparser
from tmorganizer.ui import dragging, nodelist, scheduletree, searchctrl, theme
from tmorganizer.ui.dialogs import (
    allocdlg,
    allocfilterdlg,
    checkdlg,
    conflictdlg,
    importdlg,
    optdlg,
    propdlg,
    renamedlg,
    topicdlg,
)
from tmorganizer.ui.manager import (
    absencemanager,
    blockermanager,
    mmodelmanager,
    nodemanager,
    studentmanager,
)
from tmorganizer.ui.panels import allocationpanel, detailspanel, schedulepanel
from tmorganizer.utils import (
    admin,
    asynchro,
    auto_update,
    fileio,
    replagent,
    ubase,
)

logger = logging.getLogger(__name__)

# ============================================================================ #


class MainToolBar(aui.AuiToolBar):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.bundles = {}  # the current tool images; they aren't retrievable

    # ========== #

    def AddTool(self, idn, label, bundle, *args, **kwargs):
        """Overwrites original wx-method"""
        self.bundles[int(idn)] = bundle
        return super().AddTool(idn, label, bundle, *args, **kwargs)

    def SetToolBitmap(self, idn, bundle):
        """Overwrites original wx-method"""
        self.bundles[int(idn)] = bundle
        super().SetToolBitmap(idn, bundle)

    # ========== #

    def theme_changed(self):
        """Adapt the images to the current theme"""
        for idn, bundle in list(self.bundles.items()):
            self.SetToolBitmap(idn, imglib.adapt(bundle))


# ============================================================================ #


class BaseFrame(wx.Frame):
    def __init__(self, parent, title, pos=(-1, -1), size=(350, 210)):
        super().__init__(parent, -1, title, pos, style=wx.DEFAULT_FRAME_STYLE)
        self.SetSize(dlu(self, size))

        self.parent = parent
        self.win_title = title  # current name in window titlebar
        self.is_modify = False  # modify state of open file
        self.cur_year = datetime.datetime.today().year  # current year in tbar
        self.globsel = {}  # buffer for current selections
        self.threads = []  # buffer for active threads
        self.permissions = admin.Permissions()  # current permissions
        self.search_cols = []  # buffer for chosen filter columns in searchbar
        self.mtypes = []  # Contains current available meetings in opened project.

        # Menu and toolbar item buffers; offers separated access to specific
        #  item classes
        self.menu_items = {"project": [], "save": [], "toggle": []}
        self.tbar_items = {
            "project": [],
            "save": [],
            "toggle": [],
            "notify": [],
            "user": [],
        }

        # Set program icon
        if os.path.exists(conf.APPICON):
            self.SetIcon(wx.Icon(conf.APPICON, wx.BITMAP_TYPE_ICO))

        # Set menubar
        self.menubar = wx.MenuBar()

        # Menu 1
        self.menu1 = wx.Menu()
        self.menubar.Append(self.menu1, _("File"))

        item = wx.MenuItem(self.menu1, -1, _("New...") + "\tCtrl+N")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.new_project, item)

        self.menu1.AppendSeparator()

        item = wx.MenuItem(self.menu1, -1, _("Open...") + "\tCtrl+O")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.open_project, item)

        item = wx.MenuItem(self.menu1, -1, _("Close") + "\tCtrl+W")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.close_project, item)
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()

        item = wx.MenuItem(self.menu1, -1, _("Save") + "\tCtrl+S")
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.save_project, item)
        self.menu_items["project"].append(item)
        self.menu_items["save"].append(item)

        item = wx.MenuItem(self.menu1, -1, _("Save as..."))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.save_project_as, item)
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()

        self.m1_submenu1 = wx.Menu()
        item = wx.MenuItem(self.menu1, -1, _("Print"), subMenu=self.m1_submenu1)
        self.menu1.Append(item)
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()

        item = wx.MenuItem(self.menu1, -1, _("Project info..."))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.show_info_win, item)
        self.menu_items["project"].append(item)

        item = wx.MenuItem(
            self.menu1, -1, _("Project properties...") + "\tCtrl+E"
        )
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.edit_properties, item)
        self.menu_items["project"].append(item)

        self.menu1.AppendSeparator()

        item = wx.MenuItem(self.menu1, -1, _("Exit"))
        self.menu1.Append(item)
        self.Bind(wx.EVT_MENU, self.close_window, item)

        # Menu 2
        self.menu2 = wx.Menu()
        self.menubar.Append(self.menu2, _("Meetings"))

        item = wx.MenuItem(self.menu2, -1, _("Blockers..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.open_blocker_manger, item)

        self.menu2.AppendSeparator()

        item = wx.MenuItem(self.menu2, -1, _("Models..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.open_model_manager, item)

        item = wx.MenuItem(self.menu2, -1, _("Add new meetings..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.add_new_meetings, item)

        self.menu2.AppendSeparator()

        # !Just temporary!
        # item = wx.MenuItem(self.menu2, -1, _("Import from csv..."))
        # self.menu2.Append(item)
        # self.Bind(wx.EVT_MENU, self.import_meetings_from_csv, item)

        self.m2_submenu_1 = self.build_lmm_import_submenu()
        item = wx.MenuItem(
            self.menu2,
            -1,
            _("Import LM-Meetings from .epub"),
            subMenu=self.m2_submenu_1,
        )
        self.menu2.Append(item)

        # Menu 3
        self.menu3 = wx.Menu()
        self.menubar.Append(self.menu3, _("Assignments"))

        item = wx.MenuItem(self.menu3, -1, _("Manage..."))
        self.menu3.Append(item)
        self.Bind(wx.EVT_MENU, self.edit_assignments, item)

        item = wx.MenuItem(self.menu3, -1, _("Topic catalog..."))
        self.menu3.Append(item)
        self.Bind(wx.EVT_MENU, self.show_allocated_topics, item)

        # Menu 4
        self.menu4 = wx.Menu()
        self.menubar.Append(self.menu4, _("Students"))

        item = wx.MenuItem(self.menu4, -1, _("Manage..."))
        self.menu4.Append(item)
        self.Bind(wx.EVT_MENU, self.edit_students, item)

        item = wx.MenuItem(self.menu4, -1, _("Absences..."))
        self.menu4.Append(item)
        self.Bind(wx.EVT_MENU, self.edit_absences, item)

        self.menu4.AppendSeparator()

        item = wx.MenuItem(self.menu4, -1, _("Import from other project..."))
        self.menu4.Append(item)
        self.Bind(wx.EVT_MENU, self.import_students_from_project, item)
        self.menu_items["project"].append(item)

        # Menu 5
        self.menu5 = wx.Menu()
        self.menubar.Append(self.menu5, _("View"))

        item = wx.MenuItem(self.menu5, -1, _("Layout 1"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective1, item)
        item.Check(conf.opt["perspective"][0] == 1)

        item = wx.MenuItem(self.menu5, -1, _("Layout 2"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective2, item)
        item.Check(conf.opt["perspective"][0] == 2)

        item = wx.MenuItem(self.menu5, -1, _("Layout 3"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective3, item)
        item.Check(conf.opt["perspective"][0] == 3)

        item = wx.MenuItem(self.menu5, -1, _("Layout 4"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective4, item)
        item.Check(conf.opt["perspective"][0] == 4)

        item = wx.MenuItem(self.menu5, -1, _("Layout 5"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective5, item)
        item.Check(conf.opt["perspective"][0] == 5)

        item = wx.MenuItem(self.menu5, -1, _("Layout 6"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective6, item)
        item.Check(conf.opt["perspective"][0] == 6)

        item = wx.MenuItem(self.menu5, -1, _("Layout 7"), kind=wx.ITEM_RADIO)
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective7, item)
        item.Check(conf.opt["perspective"][0] == 7)

        item = wx.MenuItem(
            self.menu5, -1, _("Layout free configurable"), kind=wx.ITEM_RADIO
        )
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.show_perspective_free, item)
        item.Check(conf.opt["perspective"][0] == "free")

        self.menu5.AppendSeparator()

        item = wx.MenuItem(
            self.menu5, -1, _("Show details"), kind=wx.ITEM_CHECK
        )
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.toggle_details, item)
        item.Check(conf.opt["view/showDetails"])
        self.menu_items["toggle"].append(item)

        self.menu5.AppendSeparator()

        item = wx.MenuItem(
            self.menu5, -1, _("Show grid style"), kind=wx.ITEM_CHECK
        )
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.toggle_grid_style, item)
        item.Check(conf.opt["view/showGrid"])

        item = wx.MenuItem(
            self.menu5, -1, _("Show zebra style"), kind=wx.ITEM_CHECK
        )
        self.menu5.Append(item)
        self.Bind(wx.EVT_MENU, self.toggle_zebra_style, item)
        item.Check(conf.opt["view/showZebra"])

        # Menu 6
        self.menu6 = wx.Menu()
        self.menubar.Append(self.menu6, _("Extras"))

        item = wx.MenuItem(self.menu6, -1, _("Settings..."))
        self.menu6.Append(item)
        self.Bind(wx.EVT_MENU, self.open_option_dlg, item)

        self.menu6.AppendSeparator()

        item = wx.MenuItem(self.menu6, -1, _("Export NWScheduler Csv-files..."))
        self.menu6.Append(item)
        self.Bind(wx.EVT_MENU, self.export_nwscheduler_csv_files, item)
        self.menu_items["project"].append(item)

        # Menu 7
        self.menu7 = wx.Menu()
        self.menubar.Append(self.menu7, _("Info"))

        item = wx.MenuItem(self.menu7, -1, _("Help") + "\tF1")
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.show_help, item)

        item = wx.MenuItem(self.menu7, -1, _("Changelog"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.show_changelog, item)

        self.menu7.AppendSeparator()

        item = wx.MenuItem(self.menu7, -1, _("User directory"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.show_user_configdir, item)

        item = wx.MenuItem(self.menu7, -1, _("Application directory"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.show_application_dir, item)

        self.menu7.AppendSeparator()

        item = wx.MenuItem(self.menu7, -1, _("Homepage"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.open_homepage, item)

        item = wx.MenuItem(self.menu7, -1, _("Check for updates..."))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.check_for_updates, item)

        self.menu7.AppendSeparator()

        item = wx.MenuItem(self.menu7, -1, _("Jw.org"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.open_jw_org, item)

        self.menu7.AppendSeparator()

        item = wx.MenuItem(self.menu7, -1, _("About"))
        self.menu7.Append(item)
        self.Bind(wx.EVT_MENU, self.show_about, item)

        # Set menu-bar
        self.SetMenuBar(self.menubar)

        # Set status bar
        self.sb = ablib.ui.statusbar.Statusbar(self, 3)
        self.SetStatusBar(self.sb)
        self.SetStatusBarPane(-1)

        # Create progress view
        self.g1 = wx.Gauge(self.sb, -1)
        self.sb.set_child(0, self.g1)
        self.sb.show_children(0, state=False)
        self.progressbar = ablib.progressbar.GuiBar(wxgauge=self.g1)

        # Saves the current system theme to recognize changes
        self.theme_state = theme.get_state()

        # Set statusbar timer
        self.timer = wx.PyTimer(self.notify_time)
        self.timer.Start(1000)
        self.notify_time()
        self.sb.fit_fields(
            2, space=dlu(self, 20)
        )  # initialize the field width for the timer

        # Set window manager
        self.mgr = aui.AuiManager(
            flags=aui.AUI_MGR_DEFAULT | aui.AUI_MGR_LIVE_RESIZE
        )
        self.mgr.SetManagedWindow(self)
        self.mgr.SetDockSizeConstraint(0.5, 0.5)

        self.set_dock_art()

        # Tree, list, panel, details
        self.schedulepanel = schedulepanel.SchedulePanel(self)
        self.scheduletree = self.schedulepanel.scheduletree
        # Add print menu to file menu
        self.schedulepanel.print_submenu(self.m1_submenu1)

        self.allocationpanel = allocationpanel.AllocationPanel(self)
        self.allocationlist = self.allocationpanel.allocationlist
        self.allocationlist.Bind(
            wx.EVT_LIST_ITEM_SELECTED, self.alist_sel_changed
        )
        self.allocationlist.Bind(wx.EVT_LEFT_DOWN, self.alist_sel_changed)
        self.allocationlist.Bind(wx.EVT_RIGHT_DOWN, self.alist_sel_changed)

        self.nodelist = nodelist.NodeList(self)
        self.nodelist.Bind(wx.EVT_LIST_ITEM_SELECTED, self.nlist_sel_changed)
        self.nodelist.Bind(wx.EVT_LEFT_DOWN, self.nlist_sel_changed)
        self.nodelist.Bind(wx.EVT_RIGHT_DOWN, self.nlist_sel_changed)

        self.detailswin = detailspanel.DetailsPanel(self)

        # Drag and drop from list to tree
        dtarget = dragging.TreeDropTarget(self.allocationlist)
        self.allocationlist.SetDropTarget(dtarget)
        self.allocationlist.Bind(
            wx.EVT_LIST_BEGIN_DRAG, self.scheduletree.begin_drag
        )
        self.allocationlist.Bind(
            dragging.EVT_DRAG_OVER, self.scheduletree.drag_over
        )

        # Handle scrolling over windows havn't focus
        wx.GetApp().Bind(wx.EVT_MOUSEWHEEL, self.app_mouse_wheel)

        # Set events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, self.sys_colour_changed)

        # Add toolbar
        self.tb1 = MainToolBar(
            self,
            -1,
            wx.DefaultPosition,
            wx.DefaultSize,
            style=aui.AUI_TB_OVERFLOW | aui.AUI_TB_HORZ_TEXT,
        )

        # Various toolbar buttons
        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"file-new")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("New...") + " (Ctrl+N)",
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.new_project, id=idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"file-open")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Open...") + " (Ctrl+O)",
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.open_project, id=idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"file-save")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Save") + " (Ctrl+S)",
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.save_project, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["save"].append(idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"file-close")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Close") + " (Ctrl+W)",
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.close_project, id=idn)
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"print")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Print..."),
            wx.ITEM_NORMAL,
        )
        self.tb1.SetToolDropDown(idn, True)
        self.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.print_nodes, id=idn)
        self.tbar_items["project"].append(idn)

        ### TESTING NEW PRINT FUNCTIONALITY ###

        # idn = wx.NewIdRef()
        # bmp = imglib.bundle(r"print")
        # self.tb1.AddTool(
        #     idn,
        #     "",
        #     bmp,
        #     _("Print with Jinja") + " (Ctrl+W)",
        #     wx.ITEM_NORMAL,
        # )
        # self.Bind(
        #     wx.EVT_TOOL, self.schedulepanel.choose_print_template_new, id=idn
        # )
        # self.tbar_items["project"].append(idn)

        ### TESTING NEW PRINT FUNCTIONALITY ###

        self.tb1.AddSeparator()

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"project-info")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Project info..."),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.show_info_win, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"properties")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Project properties...") + " (Ctrl+E)",
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.edit_properties, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"preferences")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Settings..."),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.open_option_dlg, id=idn)

        self.tb1.AddSeparator()

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"details")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Show details"),
            wx.ITEM_CHECK,
        )
        self.tb1.ToggleTool(idn, conf.opt["view/showDetails"])
        self.Bind(wx.EVT_TOOL, self.toggle_details, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["toggle"].append(idn)

        self.tb1.AddSeparator()

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"notify")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Send pending notifications..."),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.notify_pending_students, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["notify"].append(idn)

        self.tb1.AddSeparator()

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"view-tree")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Fold/unfold tree"),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.fold_unfold_tree, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"today")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Select the current week"),
            wx.ITEM_NORMAL,
        )
        self.tb1.SetToolDropDown(idn, True)
        self.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.select_nodes, id=idn)
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()

        # Year selection
        self.sc1 = wx.SpinCtrl(
            self.tb1, -1, "", style=wx.SP_ARROW_KEYS | wx.TE_PROCESS_ENTER
        )
        self.sc1.SetRange(2016, 2099)
        self.sc1.SetValue(self.cur_year)
        self.sc1.Bind(wx.EVT_SPINCTRL, self.spin_button)
        self.sc1.Bind(wx.EVT_TEXT_ENTER, self.spin_button)
        item = self.tb1.AddControl(self.sc1)

        # Meeting context selection
        self.cmb1 = wx.ComboBox(self.tb1, -1, "", style=wx.CB_READONLY)
        self.cmb1.SetToolTip(_("Meeting context"))
        self.cmb1.SetValue("")
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.meeting_sel_changed)
        self.cmb1.SetMinSize((self.cmb1.GetTextExtent("0" * 40).x, -1))
        item = self.tb1.AddControl(self.cmb1)

        self.tb1.AddSeparator()

        # Search field and controls
        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"sel-columns")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Choose search columns"),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.set_filter_columns, id=idn)
        self.set_filter_columns(None, init_id=idn)  # initialize state
        self.tbar_items["project"].append(idn)

        self.searchc1 = searchctrl.SearchCtrl(self.tb1)
        self.searchc1.SetToolTip(
            _("Meeting filter (apply with ENTER for searching)")
        )
        self.searchc1.SetDescriptiveText(
            conf.MW_SEARCH_MODES[conf.opt["tree/searchOpt"]["mode"]]
        )
        self.searchc1.init_search_menu(self.update_search_menu)
        self.searchc1.Bind(wx.EVT_KEY_UP, self.search)
        self.searchc1.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, self.clear_all_matches)
        item = self.tb1.AddControl(self.searchc1, _("Search:"))
        item.SetProportion(1)
        item.SetMinSize(
            wx.Size(dlu(self, 75), self.searchc1.GetBestSize().height)
        )

        idn = wx.NewIdRef()
        self.match_num_label = self.tb1.AddLabel(idn, "")

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"mark-all")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Mark all matches"),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.mark_all_matches, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"find-prev")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Previous match"),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.goto_prev_match, id=idn)
        self.tbar_items["project"].append(idn)

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"find-next")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Next match"),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.goto_next_match, id=idn)
        self.tbar_items["project"].append(idn)

        self.tb1.AddSeparator()

        # User and permission display
        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"user")
        self.tb1.AddTool(
            idn,
            ubase.get_user(),
            bmp,
            _("The current user"),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.set_user_name, id=idn)
        self.tbar_items["user"].append(idn)

        self.tb1.AddSeparator()

        idn = wx.NewIdRef()
        bmp = imglib.bundle(r"write-off")
        self.tb1.AddTool(
            idn,
            "",
            bmp,
            _("Write permissions"),
            wx.ITEM_NORMAL,
        )
        self.Bind(wx.EVT_TOOL, self.check_permissions, id=idn)
        self.tbar_items["project"].append(idn)
        self.tbar_items["user"].append(idn)

        self.tb1.Realize()

        # Add toolbar panes
        self.mgr.AddPane(
            self.tb1,
            aui.AuiPaneInfo()
            .ToolbarPane()
            .Top()
            .MinSize((-1, 0))
            .Dockable(False)
            .Floatable(False)
            .BottomDockable(False)
            .Gripper(False)
            .Caption(_("Main toolbar"))
            .Name("ToolBar1"),
        )

        # Buffer for layout perspectives
        self.perspectives = {}
        self.perspectives[0] = self.mgr.SavePerspective()  # empty perspective

        # Add further panes
        self.mgr.AddPane(
            self.schedulepanel,
            aui.AuiPaneInfo()
            .CenterPane()
            .Layer(0)
            .CaptionVisible(True)
            .CloseButton(False)
            .MaximizeButton(True)
            .MinSize(dlu(self, (200, 125)))
            .Floatable(False)
            .Dockable(False)
            .BottomDockable(False)
            .Caption("")
            .Name("SchedulePanel"),
        )

        self.mgr.AddPane(
            self.allocationpanel,
            aui.AuiPaneInfo()
            .Right()
            .Layer(0)
            .Position(0)
            .CaptionVisible(True)
            .CloseButton(False)
            .MinSize(dlu(self, (50, 40)))
            .BestSize(dlu(self, (150, 65)))
            .Floatable(False)
            .Dockable(False)
            .BottomDockable(False)
            .Caption("")
            .Name("AllocationPanel"),
        )

        self.mgr.AddPane(
            self.nodelist,
            aui.AuiPaneInfo()
            .Right()
            .Layer(0)
            .Position(1)
            .CaptionVisible(True)
            .CloseButton(False)
            .MinSize(dlu(self, (50, 40)))
            .BestSize(dlu(self, (150, 65)))
            .Floatable(False)
            .Dockable(False)
            .BottomDockable(False)
            .Caption("")
            .Name("NodePanel"),
        )

        self.mgr.AddPane(
            self.detailswin,
            aui.AuiPaneInfo()
            .Bottom()
            .Layer(0)
            .Position(2)
            .CaptionVisible(True)
            .CloseButton(False)
            .MinSize(dlu(self, (50, 40)))
            .BestSize(dlu(self, (150, 65)))
            .Floatable(False)
            .Dockable(False)
            .BottomDockable(False)
            .Caption("")
            .Name("DetailsPanel"),
        )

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

        self.hide_main_view()  # default is hide; if no project is opened

        # Additional events
        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

        # Buffer for initial start functions
        start_func = []

        # Add 'open project from cmd or last file' to start buffer
        if len(sys.argv) > 1:
            start_func.append([self.open_project_direct, (sys.argv[1],)])
        elif conf.opt["general/openLastFile"] and conf.opt["lastFile"]:
            start_func.append(
                [self.open_project_direct, (conf.opt["lastFile"],)]
            )

        # Add 'check updates' to start buffer
        if conf.opt["general/autoUpdCheck"]:
            start_func.append([self.check_for_updates, (None, True)])

        # Do start initial functions
        def execute_start_func():
            for func, args in start_func:
                func(*args)

        # We will execute these function afterwards to allow potential dialogs
        # to be shown above the main window.
        wx.CallAfter(execute_start_func)

    # ========== #

    def key_stroke(self, evt):
        key = evt.GetKeyCode()
        if evt.ShiftDown() and key == wx.WXK_F3:
            self.goto_prev_match(evt)
        elif key == wx.WXK_F3:
            self.goto_next_match(evt)
        elif key == wx.WXK_F7:
            self.searchc1.SetFocus()
            self.searchc1.SetInsertionPointEnd()
        elif key == wx.WXK_F9:
            centerpane = self.mgr.GetPane(self.schedulepanel)
            if centerpane.IsShown():
                if not self.mgr.GetPane(self.allocationpanel).IsShown():
                    self.mgr.RestorePane(centerpane)
                else:
                    self.mgr.MaximizePane(centerpane)
                wx.CallAfter(self.update_main_view, tree=False)
        evt.Skip()

    def app_mouse_wheel(self, evt):
        if conf.opt["general/advScroll"]:
            win2point, mousepoint = wx.FindWindowAtPointer()
            if win2point and win2point.IsEnabled() and not win2point.HasFocus():
                rotation = evt.GetWheelRotation()
                lines = evt.GetLinesPerAction()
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
        evt.Skip()

    def spin_button(self, evt):
        evt.Skip()
        year = self.sc1.GetValue()
        if year == self.cur_year:
            return

        # Year doesn't exist; detect next available year in selected direction
        yearlist = sorted(conf.p.meetings.get2years().keys())
        if year not in yearlist:
            year = ubase.get_neighbor_value(
                yearlist, year, (year > self.cur_year)
            )

        # Year exist; set it
        if year in yearlist:
            self.goto_first_meeting_of_year(year)
        else:
            wx.CallAfter(self.sc1.SetValue, self.cur_year)  # reset if needful
            wx.CallAfter(self.scheduletree.SetFocus)

    def meeting_sel_changed(self, evt):
        conf.opt["meetingContext"] = evt.GetString()
        self.update_main_view(alist=False)
        evt.Skip()

    def alist_sel_changed(self, evt):
        evt.Skip()

        def _reset():
            sel = self.allocationlist.get_selections()
            sel = sel[0] if len(sel) == 1 else None
            lastsel = self.globsel.get("alist")
            if sel != lastsel:
                self.globsel = {"alist": sel}
                self.update_main_view(tree=False, alist=False)

        wx.CallAfter(_reset)

    def nlist_sel_changed(self, evt):
        evt.Skip()

        def _reset():
            sel = self.nodelist.get_selections()
            sel = sel[0] if len(sel) == 1 else None
            lastsel = self.globsel.get("nlist")
            if sel != lastsel:
                self.globsel = {"nlist": sel}
                self.update_main_view(tree=False, alist=False, nlist=False)

        wx.CallAfter(_reset)

    def search(self, evt):
        key = evt.GetKeyCode()
        is_enter = key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
        if is_enter or not self.searchc1.GetValue():
            # We trigger a search only if we got a return or enter key, or if
            # the search control is empty.
            self.search_in_schedule()
        evt.Skip()

    def sys_colour_changed(self, evt):
        wx.CallAfter(self.check_theme)
        evt.Skip()

    # ========== #

    def start_threads(self):
        # Threads are only active at an opened project. They will be
        # closed/restarted at closing/opening projects.

        # 1. thread controls the notify automatic
        # Loading bitmaps outside the thread; do it inside can cause a crash!
        thread_1 = {
            "target": self.notify_automatic,
            "name": "NotifyAutomatic",
            "args": (
                imglib.bundle(r"notify"),
                imglib.bundle(r"notify-green"),
            ),
            "kwargs": {},
        }

        # 2. thread controls the cloud checking
        # Loading bitmaps outside the thread; do it inside can cause a crash!
        thread_2 = {
            "target": self.cloud_checker,
            "name": "CloudChecker",
            "args": (
                imglib.bundle(r"write-on"),
                imglib.bundle(r"write-off"),
                imglib.bundle(r"write-refresh"),
            ),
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

    def terminate_threads(self):
        while self.threads:
            name, thread = self.threads.popitem()
            if thread:
                thread.terminate()
                thread.join()
                logger.debug("Thread '{}' terminated.".format(name))

    # ========== #

    def notify_time(self):
        st = ubase.uts(time, conf.DT_FORM_STD_LONG)
        self.sb.SetStatusText(st, 2)
        self.check_theme()  # not all platforms are sending an event for it

    def check_theme(self):
        """Adapt all windows if the user has switched the system theme"""
        state = theme.get_state()
        if self and state != self.theme_state:
            self.theme_state = state
            theme.update_windows()

    def theme_changed(self):
        """Adapt the window manager to the current theme"""
        self.set_dock_art()
        self.reset_main_view_pane_icons()
        self.mgr.Update()

    def set_dock_art(self):
        """
        Set a new art provider for the panes, which reads the current system
        colors. The pane captions get enough space for the icon and the text.
        """
        art = aui.AuiDefaultDockArt()
        art.SetMetric(
            aui.AUI_DOCKART_CAPTION_SIZE,
            max(self.FromDIP(imglib.size()).height, self.GetCharHeight()) + 2,
        )
        # Some GTK themes give caption text colors, which don't fit to these
        for bg, fg in (
            (
                aui.AUI_DOCKART_ACTIVE_CAPTION_COLOUR,
                aui.AUI_DOCKART_ACTIVE_CAPTION_TEXT_COLOUR,
            ),
            (
                aui.AUI_DOCKART_INACTIVE_CAPTION_COLOUR,
                aui.AUI_DOCKART_INACTIVE_CAPTION_TEXT_COLOUR,
            ),
        ):
            art.SetColour(fg, theme.get_contrast_color(art.GetColour(bg)))
        self.mgr.SetArtProvider(art)

    def get_cur_work_dir(self):
        return conf.opt["lastDir"]

    def set_progress(self, curval=0, maxval=0, reset=False):
        if maxval:
            self.progressbar.reset(maxval)
            self.g1.Show()
            self.g1.Refresh()
        elif reset:
            self.g1.Hide()
        else:
            self.progressbar.set(curval)

    def build_lmm_import_submenu(self):
        submenu = wx.Menu()

        item = wx.MenuItem(submenu, -1, _("Auto detect language..."))
        submenu.Append(item)
        self.Bind(wx.EVT_MENU, self.import_lm_meetings, item)

        submenu.AppendSeparator()
        tparser = [
            (i18n.get_lang_name(p), p) for p in epubparser.SUPPORTED_LANGUAGES
        ]
        for n, p in sorted(tparser, key=lambda x: x[0]):
            item = wx.MenuItem(submenu, -1, "{}...".format(n))
            submenu.Append(item)
            self.Bind(
                wx.EVT_MENU, ablib.etc.rfunc(self.import_lm_meetings, p), item
            )

        return submenu

    def create_backup(self, fpath):
        if not conf.opt["backup/dirs"]:
            return
        try:
            # Collect proper backupdirs
            backupdirs = []
            for backupdir in conf.opt["backup/dirs"]:
                if not backupdir or backupdir.startswith("#"):
                    continue
                backupdir = ubase.get_abs_dir(
                    backupdir, cwd=conf.CONFIGDIR_USER
                )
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
                        subdir, max_subdir_len, side="C"
                    )

                    # Extend backup dir with subdir and create it
                    backupdir = os.path.join(backupdir, subdir)
                    if maxnum and not os.path.exists(backupdir):
                        os.makedirs(backupdir)

                    # Check if last file would changed
                    backups = glob.glob(os.path.join(backupdir, "*.backup.tmo"))
                    backups = sorted(backups, key=lambda x: os.path.getmtime(x))

                    # Create new backup, if file was changed
                    if (
                        maxnum
                        and not backups
                        or int(os.path.getmtime(fpath))
                        != int(os.path.getmtime(backups[-1]))
                    ):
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
                _("Backup error"),
                wx.OK | wx.ICON_ERROR,
            )
            msgdlg.ShowModal()

    # ========== #

    def set_user_name(self, evt):
        toolid = evt.GetId()
        dlg = renamedlg.NameDialog(self, _("Set user name"), ubase.get_user())
        dlg.set_allow_empty_value()
        if dlg.ShowModal() == wx.ID_OK:
            conf.opt["user"] = dlg.get_value()
            self.tb1.SetToolLabel(toolid, ubase.get_user())
            self.update_toolbar()
            if conf.p:
                conf.p.lock(upd_mode=2)
        dlg.Destroy()

    def check_permissions(self, evt):
        if not conf.p:
            return

        extra_buttons = []
        ids = [wx.NewIdRef() for i in range(3)]
        if not self.permissions.in_progress and not self.permissions.write:
            extra_buttons.append([ids[0], _("Retry check")])
            extra_buttons.append([ids[1], _("Force release")])
            extra_buttons.append(None)
        extra_buttons.append([ids[2], _("Close")])

        dlg = ablib.ui.msgdialog.MsgDlg(
            self,
            self.permissions.msg,
            _("Information"),
            extra_buttons=extra_buttons,
            style=wx.CENTRE | wx.ICON_INFORMATION,
        )
        dlg.set_buttons_style(wx.BU_EXACTFIT)
        dlg.SetMinSize(dlu(self, (200, -1)))
        dlg.Fit()
        retcode = dlg.ShowModal()
        dlg.Destroy()

        # Reload the file and do retry the check
        if retcode == ids[0]:
            dlg = wx.MessageDialog(
                self,
                _(
                    "Before retrying the check, the project will be reloaded "
                    "automatically."
                ),
                _("Information"),
                wx.OK | wx.CANCEL | wx.ICON_INFORMATION,
            )
            if dlg.ShowModal() == wx.ID_CANCEL:
                return
            curname = conf.p.fname
            self.close_project(None)
            self.open_project_direct(curname)

        # Release the file after user query
        elif retcode == ids[1]:
            msg = _(
                "Are you really sure to release the TMO-Project for writing?"
            )
            msg += "\n \n"
            msg += _(
                "It can lead to data loss if another person had opened\n"
                "the project at the same time!"
            )
            dlg = wx.MessageDialog(
                self,
                msg,
                _("Information"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
            )
            if dlg.ShowModal() == wx.ID_YES:
                self.tb1.SetToolBitmap(
                    self.tbar_items["user"][1],
                    imglib.bundle(r"write-on"),
                )
                self.permissions.update(
                    True, _("You had released the write permissions by hand!")
                )
                self.set_modify(self.is_modify)
                return True  # if write permissions are relased by hand

        return self.permissions.write  # return the state

    def show_alloc_filter_dialog(
        self, updatefunc=None, close=False, dlg=[None]
    ):
        # Show or Close the dialog; it is also closed when the project
        # is closed.
        if dlg[0] or close:
            if dlg[0] and close:
                dlg[0].Close()
                dlg[0] = None
            return
        dlg[0] = allocfilterdlg.AllocFilterDialog(self, updatefunc=updatefunc)
        dlg[0].Show()

    def show_info_win(self, evt):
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
            last_modification = ubase.uts(
                ubase.iso2dt(last_modification), conf.DT_FORM_STD_LONG
            )
        else:
            last_modification = _("Unknown")

        # Build variable mapping
        mapping = {
            "last_rev_dt": str(last_modification),
            "last_rev_user": str(last_user),
            "app_version": str(PKG_INFO["version"]),
            "db_version": str(conf.p.get_version(True)),
            "meetings": str(len(conf.p.meetings)),
            "nodes": str(len(conf.p.meetings.find_nodes())),
            "sgroups": str(len(categories.sgroups)),
            "atypes": str(len(categories.atypes)),
            "asstypes": str(len(categories.asstypes)),
            "study_tables": str(len(conf.p.properties["studies"])),
            "topic_categories": str(len(conf.p.properties["topics"])),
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
            self,
            title,
            theme.adapt_html(htmlmsg),
            msgmode="WEBVIEW",
            size=dlu(self, (200, 170)),
        )
        dlg.CenterOnParent()
        dlg.ShowModal()

    def open_option_dlg(self, evt):
        lang = conf.transl.language
        theme_name = conf.opt["display/theme"]
        cloud_opt = (
            conf.opt["general/cloudCheck"],
            conf.opt["general/cloudDirs"],
        )

        dlg = optdlg.OptionDlg(self, _("Settings"))
        if dlg.ShowModal() == wx.ID_OK:
            if conf.p:
                # Update view
                self.update_main_view()
                self.schedulepanel.reset_copy_buffer()
                conf.opt.save()  # write options back now

                # Check cloud options
                new_cloud_opt = (
                    conf.opt["general/cloudCheck"],
                    conf.opt["general/cloudDirs"],
                )
                if new_cloud_opt != cloud_opt:
                    self.terminate_threads()
                    self.start_threads()

        dlg.Destroy()

        # Check language or theme modification
        if lang != conf.transl.language:
            msg = _(
                "You have chosen a different language.\n{app} will now restart!"
            ).format(app=PKG_INFO["title"])
        elif theme_name != conf.opt["display/theme"]:
            conf.opt.save()  # the restart needs the new theme
            msg = _(
                "You have chosen a different theme.\n{app} will now restart!"
            ).format(app=PKG_INFO["title"])
        else:
            msg = ""
        if msg:
            msgdlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
            )
            msgdlg.ShowModal()

            # Do restart
            self.close_window(None, restart=True)

    def open_model_manager(self, evt):
        dlg = mmodelmanager.MModelManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_meeting_context()
            self.update_main_view()
            self.set_modify()
        dlg.Destroy()

    def open_blocker_manger(self, evt):
        dlg = blockermanager.BlockerManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view()
            self.set_modify()
        dlg.Destroy()

    def edit_properties(self, evt, page=None):
        if not conf.p:
            return
        self.show_alloc_filter_dialog(close=True)  # close it!
        properties = conf.p.properties
        dlg = propdlg.PropertiesDialog(self, properties, page)
        if dlg.ShowModal() == wx.ID_OK:
            if dlg.is_modify:
                self.update_main_view(tree_only_refresh=True)
                self.set_modify()
                self.schedulepanel.reset_copy_buffer()
        dlg.Destroy()

    def edit_assignments(self, evt):
        dlg = nodemanager.NodeManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view()
            self.set_modify()
            self.schedulepanel.reset_copy_buffer()
        dlg.Destroy()

    def edit_students(self, evt):
        dlg = studentmanager.StudentManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view(tree_only_refresh=True)
            self.set_modify()
        dlg.Destroy()

    def edit_absences(self, evt):
        dlg = absencemanager.AbsenceManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view(tree_only_refresh=True)
            self.set_modify()
        dlg.Destroy()

    def show_allocated_topics(self, evt):
        mnode = units.MNode()
        mnode.mtyp = conf.opt["tdlg/meetingContext"]
        dlg = topicdlg.TopicListDialog(self, mnode)
        dlg.ShowModal()
        dlg.Destroy()

    # ========== #

    def multi_allocate(self, allocators):
        sellevels = self.scheduletree.get_selected_levels()
        if not len(sellevels):
            msgdlg = wx.MessageDialog(
                self,
                _(
                    "No selection in the Meeting tree.\n"
                    "Please select at least one object!"
                ),
                _("Information"),
                wx.OK | wx.ICON_INFORMATION,
            )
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
                    _("Multi-Allocate progress"),
                    msg,
                    parent=self,
                    style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT,
                )
                pdlg.SetRange(total)
                return True
            else:
                msg = _("{msg} [{num} of {max} nodes]").format(
                    msg=msg, num=value, max=total
                )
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
            allocdlg.ID_NEXT,
            allocdlg.ID_PREVIOUS,
            allocdlg.ID_OK_NEXT,
            allocdlg.ID_OK_PREVIOUS,
            allocdlg.ID_AUTO,
        ):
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
                adlg.init_work_mode(dragdata, dropdata)

                # Check which students are allowed at all
                isabsent = allocator.s.get_absence(level.data.get_dt())
                allowed = (
                    not isabsent
                    or adlg_return_id
                    in (allocdlg.ID_NEXT, allocdlg.ID_PREVIOUS)
                    or (
                        conf.opt["adlg/warnMode"] == 2
                        and adlg_return_id != allocdlg.ID_AUTO
                    )
                )
                if allowed:
                    auto_mode = (
                        conf.opt["adlg/warnMode"] >= 1
                        and adlg_return_id == allocdlg.ID_AUTO
                    )
                    user_mode = conf.opt[
                        "adlg/warnMode"
                    ] == 1 and adlg_return_id in (
                        allocdlg.ID_OK_NEXT,
                        allocdlg.ID_OK_PREVIOUS,
                    )
                    if auto_mode or user_mode:
                        if not conflictdlg.find_conflicts(
                            None,
                            adlg.get_node(),
                            ign_amsg=conf.opt["warning/ignAllocMsgForNew"],
                        ):
                            break
                    else:
                        break

            skip = visited > len(allocators)
            if skip:
                if adlg_return_id in (
                    allocdlg.ID_OK_NEXT,
                    allocdlg.ID_OK_PREVIOUS,
                ):
                    adlg.Show()
                    msgdlg = wx.MessageDialog(
                        adlg,
                        _("No matching student found!"),
                        _("Information"),
                        wx.OK | wx.ICON_INFORMATION,
                    )
                    msgdlg.ShowModal()

            # Do allocate
            if not skip or adlg.IsShown():
                curitem = self.scheduletree.level_to_item(level)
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
                        newnode = adlg.get_node()
                    elif adlg_return_id == allocdlg.ID_OK_PREVIOUS:
                        go_forward, newnode = False, adlg.get_node()
                    elif adlg_return_id == allocdlg.ID_AUTO:
                        newnode = adlg.get_node()
                    else:
                        break

                    # Re-check changed warning mode handling
                    if conf.opt["adlg/warnMode"] != 1:
                        skip = False
                    elif conf.opt["adlg/warnMode"] != last_warn_mode:
                        apos = last_apos  # do it again!
                        continue
                else:
                    go_forward, newnode = True, adlg.get_node()

                # Update node and views
                if newnode is not None and not skip:
                    # Check if original student is allocated; if wasn't,
                    # decrease the allocator-pos, for using the current student
                    # once again at next allocating cycle
                    name = allocator.s.name
                    if not (name in newnode.assistants or name == newnode.name):
                        apos -= 1

                    # Similar update concept as in scheduletree.apply_drop_data!
                    self.scheduletree.update_node(newnode, dropdata.n)
                    conf.p.meetings.update_core_buffers()
                    self.scheduletree.refresh_item(curitem)
                    modified = True

            # Go to next level-pos and level
            try:
                if go_forward:
                    level = sellevels[lpos + 1]
                    lpos += 1
                else:
                    if not lpos:
                        raise IndexError
                    level = sellevels[lpos - 1]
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
                    adlg, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
                )
                msgdlg.ShowModal()

        # Close progress dialog
        if pdlg:
            pdlg.Destroy()

        # Update remain views and buffer at allocation finish
        adlg.Destroy()
        if modified:
            self.update_main_view(tree=False)
            self.set_modify()
        self.scheduletree.SetFocus()

    # ========== #

    def update_toolbar(self, upd_mgr=True):
        # Update/refresh the toolbar
        self.tb1.Freeze()
        self.tb1.Realize()
        self.tb1.Thaw()
        if upd_mgr:
            self.mgr.Update()

    def update_meeting_context(self, sel=None):
        defaults = conf.MEETING_TYPES
        self.mtypes = [0] + [k for k in sorted(defaults)]
        self.mtypes.extend(sorted(conf.p.mmodels.models))

        # Build item list
        items = [defaults.get(t, t) or _("All") for t in self.mtypes]

        # Ensure correct selection
        sel = conf.opt["meetingContext"] if sel is None else sel
        if sel not in items:
            sel = _("All")
        conf.opt["meetingContext"] = sel

        # Set combobox items
        bmp = imglib.bundle(r"mnode")
        ubase.set_combo_box_items(self.cmb1, items, sel, bmp=bmp)

    def update_schedule_tree(self):
        # Update schedule panel
        meeting_types = []
        try:
            meeting_typ = self.mtypes[self.cmb1.GetSelection()]
            if meeting_typ:
                meeting_types.append(meeting_typ)
        except IndexError:
            pass
        self.schedulepanel.update_tree(self.cur_year, meeting_types)

    def update_allocation_list(self):
        # Update allocation panel
        self.allocationpanel.update_list()

        # Update caption afterwards; because of correct indication of
        # student number
        num = self.allocationlist.GetItemCount()
        scope = conf.opt["alist/studentScope"]
        gender = conf.opt["alist/gender"]
        log_op = conf.opt["alist/sgroupsLogicOp"]
        op_sep = " {} ".format(log_op and _("and") or _("or"))
        sel_sgroups = conf.opt["alist/sgroupsSel"]
        std_sgroups = conf.STUDENT_GROUPS
        sgroups = set(g for g, v in sel_sgroups.items() if v)
        if scope == 1:
            scope_str = ", {}".format(_("intern"))
        elif scope == 2:
            scope_str = ", {}".format(_("extern"))
        else:
            scope_str = ""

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
            sgroupstr = _("All groups")

        caption = _("Students")
        if gender == 1:
            caption = _("Male students")
        elif gender == 2:
            caption = _("Female students")
        caption += "{} [{}, {}]".format(scope_str, num, sgroupstr)

        self.mgr.GetPane(self.allocationpanel).Caption(caption)

    def update_node_list(self):
        name = ("", "")

        # Get name from allocation list selection
        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                data = self.allocationlist.get_data_from_index(item)
                name = data.s.name

        # Get name from schedule tree selection, if fails from above
        if not max(name):
            node = self.scheduletree.get_selected_level_data()
            if node:
                name = node.name

        # Fill nodelist with nodes to name, if there is one. otherwise fill it
        # with all selected nodes.
        if max(name):
            nodeset = set(conf.p.meetings.get_nodes2name(name))
            nodeset.update(conf.p.meetings.get_nodes2assistant(name))
            self.nodelist.set_assistant_checker(name)
            caption = _("Assignments [{num}, {name}]").format(
                num=len(nodeset), name=ubase.dispname(name)
            )
        else:
            self.nodelist.set_assistant_checker(None)
            nodeset = []
            if not node:
                caption = _("Assignments [{num}, {name}]").format(
                    num=self.scheduletree.GetSelectedItemsCount(),
                    name=_("Unspecific selection"),
                )
            else:
                caption = _("Assignments [{num}, {name}]").format(
                    num=0, name=_("No name")
                )

        # Update node panel
        self.nodelist.update_list(nodeset)
        self.mgr.GetPane(self.nodelist).Caption(caption)

    def update_details(self):
        if not self.mgr.GetPane(self.detailswin).IsShown():
            return

        combi = None
        from_alist = False

        # Get data from allocation list selection
        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                from_alist = True
                allocator = self.allocationlist.get_data_from_index(item)
                combi = agents.Combi(allocator.s, allocator.n)

        # Get data from node list selection
        elif self.globsel.get("nlist") is not None:
            item = self.nodelist.GetFirstSelected()
            if item != -1:
                combi = self.nodelist.get_data_from_index(item).get_as_combi()

        # Get data from schedule tree selection, if fails from above
        if combi is None:
            node = self.scheduletree.get_selected_level_data()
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
                        conf.DETAILS_N_TEMPLATE_WITH_BLOCKER
                    )
                else:
                    msg, used_vars = replacer.replace(conf.DETAILS_N_TEMPLATE)

                dtstr = ubase.uts(combi.n.get_exact_dt(), conf.DT_FORM_NODE)
                room = combi.n.get_room_str()
                typ = combi.n.get_type_str() or ""
                minutes = combi.n.get_minutes_str()

                values = [dtstr, room, typ]
                if minutes:
                    values.append(minutes)
                title = " – ".join(values)

            caption = _("Details [{title}]").format(title=title)
        else:
            msg = ""
            caption = _("Details [{title}]").format(
                title=_("Unspecific selection")
            )

        # Update detail panel
        self.detailswin.set_page(msg)
        self.mgr.GetPane(self.detailswin).Caption(caption)

    def update_main_view(
        self,
        tree=True,
        alist=True,
        nlist=True,
        details=True,
        tree_only_refresh=False,
    ):
        self.reset_main_view_pane_captions(tree, alist, nlist, details)
        if conf.p:
            if tree:
                if tree_only_refresh:
                    self.scheduletree.refresh_tree()
                else:
                    self.reset_global_selection_buffer()
                    self.update_schedule_tree()
                self.reset_match_num_label()
            if alist:
                self.update_allocation_list()
            if nlist:
                self.update_node_list()
            if details:
                self.update_details()

            self.schedulepanel.update_statusbar_info_to_item()
        self.mgr.Update()

    def show_main_view(self):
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
            self.tbar_items["toggle"][0], conf.opt["view/showDetails"]
        )
        self.reset_global_selection_buffer()
        self.reset_main_view_pane_icons()
        self.reset_menu_and_toolbar_states(True)
        self.update_main_view()

    def hide_main_view(self):
        if self.mgr.GetPane(self.schedulepanel).IsShown():
            conf.opt["perspective"][1] = self.mgr.SavePerspective()
            self.mgr.LoadPerspective(self.perspectives[0])
        self.reset_menu_and_toolbar_states(False)

    def reset_menu_and_toolbar_states(self, state):
        for item in self.menu_items["project"]:
            item.Enable(state)
        for item in self.tbar_items["project"]:
            self.tb1.EnableTool(item, state)
        for menu in (1, 2, 3, 4):
            self.menubar.EnableTop(menu, state)
        self.sc1.Enable(state)
        self.cmb1.Enable(state)
        self.searchc1.Enable(state)
        self.set_modify(self.is_modify)

    def reset_main_view_pane_icons(self):
        self.mgr.GetPane(self.schedulepanel).Icon(imglib.bundle(r"mnode"))
        self.mgr.GetPane(self.allocationpanel).Icon(
            imglib.bundle(r"group-male_female")
        )
        self.mgr.GetPane(self.nodelist).Icon(imglib.bundle(r"jnode-std"))

    def reset_main_view_pane_captions(
        self, tree=True, alist=True, nlist=True, details=True
    ):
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

    def reset_match_num_label(self, label=""):
        self.match_num_label.SetLabel(label)
        min_size = (self.tb1.GetTextExtent(label)[0], -1)
        self.match_num_label.SetMinSize(min_size)
        self.update_toolbar()

    def reset_global_selection_buffer(self):
        self.globsel = {}

    def set_modify(self, state=True):
        self.is_modify = state
        if not (conf.p and conf.p.fname) or ubase.is_cloud_dir(conf.p.fname):
            if self.permissions.in_progress or not self.permissions.write:
                state = False
        for item in self.tbar_items["save"]:
            self.tb1.EnableTool(item, state)
        for item in self.menu_items["save"]:
            item.Enable(state)
        self.update_toolbar()

    # ========== #

    def show_perspective1(self, evt):
        conf.opt["perspective"] = [1, self.perspectives[1]]
        self.show_main_view()

    def show_perspective2(self, evt):
        conf.opt["perspective"] = [2, self.perspectives[2]]
        self.show_main_view()

    def show_perspective3(self, evt):
        conf.opt["perspective"] = [3, self.perspectives[3]]
        self.show_main_view()

    def show_perspective4(self, evt):
        conf.opt["perspective"] = [4, self.perspectives[4]]
        self.show_main_view()

    def show_perspective5(self, evt):
        conf.opt["perspective"] = [5, self.perspectives[5]]
        self.show_main_view()

    def show_perspective6(self, evt):
        conf.opt["perspective"] = [6, self.perspectives[6]]
        self.show_main_view()

    def show_perspective7(self, evt):
        conf.opt["perspective"] = [7, self.perspectives[7]]
        self.show_main_view()

    def show_perspective_free(self, evt):
        conf.opt["perspective"] = ["free", self.perspectives["free"]]
        self.show_main_view()

    def fold_unfold_tree(self, evt):
        self.scheduletree.Freeze()

        # Search all folded and unfolded items
        folded = []
        unfolded = []
        for item, level in self.scheduletree.iter_tree():
            if level.children:
                if self.scheduletree.IsExpanded(item):
                    folded.append(item)
                else:
                    unfolded.append(item)

        # Do folding/unfolding
        if not folded:
            self.scheduletree.smart_expand()
        elif unfolded:
            for item in unfolded:
                self.scheduletree.Expand(item)  # expand all items
        else:
            for item, level in self.scheduletree.iter_children():
                self.scheduletree.Collapse(item)  # collapse only top items

        # Ensure the selection is visible
        selitems = self.scheduletree.get_selected_items()
        if selitems and self.scheduletree.IsSelected(selitems[0]):
            self.scheduletree.EnsureVisible(selitems[0])

        self.scheduletree.Thaw()

    def toggle_details(self, evt):
        state = self.mgr.GetPane(self.detailswin).IsShown() ^ 1
        conf.opt["view/showDetails"] = state

        # Before hide save current size of detail pane for later restore
        if not conf.opt["view/showDetails"]:
            conf.opt["perspective"][1] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.detailswin).Show(state)
        self.menu_items["toggle"][0].Check(state)
        self.tb1.ToggleTool(self.tbar_items["toggle"][0], state)
        self.reset_menu_and_toolbar_states(True)
        self.update_main_view(tree=False, alist=False, nlist=False)

    def toggle_grid_style(self, evt):
        state = conf.opt["view/showGrid"] ^ 1
        conf.opt["view/showGrid"] = state
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.enable_grid_style(state)
            win.Refresh()

    def toggle_zebra_style(self, evt):
        state = conf.opt["view/showZebra"] ^ 1
        conf.opt["view/showZebra"] = state
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.enable_zebra_style(state)
            win.Refresh()

    # ========== #

    def new_project(self, evt):
        if conf.p and not self.is_modify:
            msgdlg = wx.MessageDialog(
                self,
                _("Close opened TMO-Project?"),
                _("Close?"),
                wx.YES_NO | wx.ICON_INFORMATION,
            )
            if msgdlg.ShowModal() != wx.ID_YES:
                return
        elif not self.close_project(None):
            return

        # Create new
        self.show_main_view()
        self.SetTitle("{} [{}]".format(self.win_title, _("*New TMO-Project")))
        conf.set_activ_project(project.Project(None, True))
        conf.p.open()
        conf.p.set_progress_func(self.set_progress)

        # Load nodes in listctrl
        self.update_main_view()
        self.set_modify()
        self.schedulepanel.reset_copy_buffer()

        # (re)starts thread
        self.start_threads()

    def open_project_direct(self, path):
        path = ubase.get_abs_dir(path)
        if not os.path.exists(path):
            return

        self.show_main_view()
        conf.opt["lastDir"] = os.path.dirname(path)
        self.SetTitle("{} [{}]".format(self.win_title, path))

        # Open project
        self.Enable(False)
        try:
            self.create_backup(path)  # evt. create a backup
            conf.set_activ_project(project.Project(path, True))
            if not conf.p.open():
                self.flush_project()
                return
            conf.p.set_progress_func(self.set_progress)
            self.set_progress(maxval=conf.p.get_elem_num())
            if not conf.p.read():
                self.flush_project()
                return
        finally:
            self.set_progress(reset=True)
            self.Enable(True)

        # Reset current year here, then tree is always updated in the next
        # steps
        self.cur_year = None

        # Reset/Update the meeting context
        self.update_meeting_context()

        # Load nodes in tree
        today = datetime.datetime.today()
        self.schedulepanel.reset_copy_buffer()
        if conf.opt["general/go2curWeekAtOpen"]:
            self.goto_nearest_meeting(today)
        else:
            self.goto_first_meeting_of_year(today.year)

        # (re)starts thread
        self.start_threads()

        # Open notes contingently
        if conf.opt["props/showNotesAtOpen"]:
            if conf.p.properties.get("notes", ""):
                wx.CallAfter(self.edit_properties, None, 3)

    def open_project(self, evt):
        # Open new
        opendir = self.get_cur_work_dir()
        fdlg = wx.FileDialog(
            self,
            _("Open TMO-Project"),
            opendir,
            wildcard=ubase.get_fd_wildcards("TMO"),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        )
        if fdlg.ShowModal() != wx.ID_OK:
            return
        if not self.close_project(None):
            return
        self.open_project_direct(fdlg.GetPath())

    def save_project(self, evt, called_at_closing=False):
        if not conf.p.fname:
            return self.save_project_as(None, called_at_closing)
        elif not self.permissions.write:
            if not self.check_permissions(None):
                return False

        # Check permissions again (could be updated in above clause)
        if self.is_modify and self.permissions.write:
            self.Enable(False)
            self.set_progress(maxval=conf.p.get_elem_num())
            if conf.p.save():
                self.set_modify(False)
            self.set_progress(reset=True)
            self.Enable(True)
        return True

    def save_project_as(self, evt, called_at_closing=False):
        opendir = self.get_cur_work_dir()
        fdlg = wx.FileDialog(
            self,
            _("Save TMO-Project as"),
            opendir,
            wildcard=ubase.get_fd_wildcards("TMO"),
            style=wx.FD_SAVE,
        )
        if fdlg.ShowModal() != wx.ID_OK:
            return

        path = fdlg.GetPath()
        path = os.path.splitext(path)[0] + ".tmo"
        fdlg.Destroy()

        # Ask, if file exist
        if os.path.exists(path):
            msgdlg = wx.MessageDialog(
                self,
                _("This TMO-Project exist already. Overwrite?"),
                _("Overwrite?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
            )
            if msgdlg.ShowModal() != wx.ID_YES:
                return

        # Close running threads
        self.terminate_threads()

        # Save project as
        conf.p.unlock()
        conf.p.set_fname(path)
        self.Enable(False)
        self.set_progress(maxval=conf.p.get_elem_num())
        if conf.p.save():
            self.set_modify(False)
        self.set_progress(reset=True)
        self.Enable(True)

        # (re)starts thread if application is not at closing
        if not called_at_closing:
            self.start_threads()

        conf.opt["lastDir"] = os.path.dirname(path)
        self.SetTitle("{} [{}]".format(self.win_title, path))
        return True

    def save_project_at_closing(self):
        if conf.p and self.is_modify and self.permissions.write:
            msgdlg = wx.MessageDialog(
                self,
                _("Save opened TMO-Project?"),
                _("Save?"),
                wx.YES_NO | wx.CANCEL | wx.ICON_INFORMATION,
            )

            returncode = msgdlg.ShowModal()
            if returncode == wx.ID_YES:
                return self.save_project(None, called_at_closing=True)
            elif returncode == wx.ID_NO:
                return True
            elif returncode == wx.ID_CANCEL:
                return False
        return True

    def close_project(self, evt):
        if not self.save_project_at_closing():
            return False

        if conf.p:
            conf.opt["lastFile"] = conf.p.fname
            if conf.p.fname and conf.opt["backup/atClosing"]:
                self.create_backup(conf.p.fname)  # evt. make backup

            # Restore the pane before save perspective
            centerpane = self.mgr.GetPane(self.schedulepanel)
            self.mgr.RestorePane(centerpane)
            conf.opt["perspective"][1] = self.mgr.SavePerspective()

            conf.p.unlock()
        else:
            conf.opt["lastFile"] = None

        # Reset list and project
        self.flush_project()

        # Clear project linkage.
        conf.p = None
        return True

    def flush_project(self):
        # Close running threads
        self.terminate_threads()

        # Close possible opened filter dialog
        self.show_alloc_filter_dialog(close=True)

        # Reset global selection buffer
        self.reset_global_selection_buffer()

        # Reset meeting context in toolbar.
        self.mtypes.clear()
        self.cmb1.Clear()

        # Clear search field and match number label
        self.searchc1.ChangeValue("")
        self.reset_match_num_label()

        # Reset notify item
        self.tb1.SetToolBitmap(
            self.tbar_items["notify"][0], imglib.bundle(r"notify")
        )

        # Reset list and project, ergo flush it
        conf.set_activ_project(project.Project(None, True))
        conf.p.open()
        self.update_main_view()
        conf.set_activ_project(None)

        self.permissions.update(False, in_progress=True)
        self.set_modify(False)
        self.hide_main_view()
        self.SetTitle(self.win_title)
        return True

    # ========== #

    def print_nodes(self, evt):
        if not conf.p:
            return

        if evt.IsDropDownClicked():
            tb = evt.GetEventObject()
            tb.SetToolSticky(evt.GetId(), True)

            # Create the popup menu
            popupmenu = wx.Menu()
            self.schedulepanel.print_submenu(popupmenu)

            # Line up our menu with the button
            rect = tb.GetToolRect(evt.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            pt = self.ScreenToClient(pt)

            self.PopupMenu(popupmenu, pt)

            # Make sure the button is "un-stuck"
            tb.SetToolSticky(evt.GetId(), False)

        else:
            self.schedulepanel.choose_print_template(None)

    def select_nodes(self, evt):
        if not conf.p:
            return

        if evt.IsDropDownClicked():
            tb = evt.GetEventObject()
            tb.SetToolSticky(evt.GetId(), True)

            # Create the popup menu
            popupmenu = wx.Menu()
            item = wx.MenuItem(popupmenu, -1, _("Select until end"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.select_nodes_until_end, item)

            item = wx.MenuItem(popupmenu, -1, _("Select all open weeks"))
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, self.select_nodes_to_open_weeks, item)

            item = wx.MenuItem(
                popupmenu, -1, _("Select all open, occupied weeks")
            )
            popupmenu.Append(item)
            self.Bind(
                wx.EVT_MENU,
                ablib.etc.rfunc(self.select_nodes_to_open_weeks, True),
                item,
            )

            # Line up our menu with the button
            rect = tb.GetToolRect(evt.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            pt = self.ScreenToClient(pt)

            self.PopupMenu(popupmenu, pt)

            # Make sure the button is "un-stuck"
            tb.SetToolSticky(evt.GetId(), False)

        else:
            self.goto_nearest_meeting(datetime.datetime.today())

    # ========== #

    def goto_first_meeting_of_year(self, year):
        if not conf.p:
            return

        # Reset filter and set current year
        if self.cur_year != year or self.searchc1.GetValue():
            if self.cur_year != year:
                self.cur_year = year
                self.sc1.SetValue(year)
            self.searchc1.ChangeValue("")
            self.update_main_view()

        # Find first meeting of year, if scope extension is on
        selitem = None
        if conf.opt["display/scopeExtn"]:
            for item, level in self.scheduletree.iter_children():
                if level.data.get_dt().year == year:
                    selitem = item
                    break

        # Select and make item visible
        self.scheduletree.Freeze()
        if selitem:
            self.scheduletree.ensure_visible_at_display_line(selitem)
            self.scheduletree.select_single(selitem)
        else:
            self.scheduletree.select_single(self.scheduletree.get_first_item())
        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def goto_nearest_meeting(self, today):
        if not conf.p:
            return

        # Reset filter and set current year
        year = today.year
        if self.cur_year != year or self.searchc1.GetValue():
            if self.cur_year != year:
                self.cur_year = year
                self.sc1.SetValue(year)
            self.searchc1.ChangeValue("")
            self.update_main_view()

        # Find start and end of current week
        start = ubase.conv_dt(today - datetime.timedelta(today.weekday()))
        end = ubase.conv_dt(start + datetime.timedelta(6), 23, 59, 59)

        # Detect the nearest date to today (if possible in future)
        selitem = None
        for item, level in self.scheduletree.iter_children():
            meeting_dt = level.data.dt
            if meeting_dt >= start and meeting_dt <= end:
                selitem = item
                if meeting_dt >= today:
                    break

        # Select and make item visible
        if selitem:
            self.scheduletree.Freeze()
            self.scheduletree.ensure_visible_at_display_line(selitem)
            self.scheduletree.select_single(selitem)
            self.scheduletree.Thaw()
            self.scheduletree.SetFocus()
        else:
            msgdlg = wx.MessageDialog(
                self,
                _("There is no meeting in current week!"),
                _("Note"),
                wx.OK | wx.ICON_EXCLAMATION,
            )
            msgdlg.ShowModal()

    def select_nodes_until_end(self, evt):
        if not conf.p:
            return

        # Select all with and above the first founded selected item
        self.scheduletree.Freeze()
        selitems = self.scheduletree.get_selected_items()
        if selitems:
            selitem = selitems[0]
            self.scheduletree.UnselectAll()
            for item, level in self.scheduletree.iter_tree():
                if self.scheduletree.HasSelection() or item == selitem:
                    self.scheduletree.Select(item)
        else:
            self.scheduletree.SelectAll()

        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def select_nodes_to_open_weeks(self, evt, check_occupation=False):
        if not conf.p:
            return

        # Find start of current week
        today = datetime.datetime.today()
        start = ubase.conv_dt(today - datetime.timedelta(today.weekday()))

        # Select all open or all open occupied weeks, depending on the calling
        # mode (occupied = weeks that have at least one name allocated)
        self.scheduletree.Freeze()
        self.scheduletree.UnselectAll()
        for item, level in self.scheduletree.iter_children():
            data = level.data
            meeting_dt = data.get_dt()
            if meeting_dt >= start:
                # Collect sub children
                items = [item]
                is_occupied = data.has_name() or data.assistants
                for subitem, sublevel in self.scheduletree.iter_tree(item):
                    subdata = sublevel.data
                    items.append(subitem)
                    if not is_occupied:
                        is_occupied = subdata.has_name() or subdata.assistants

                # Do select
                if not check_occupation or is_occupied:
                    for item in items:
                        if not self.scheduletree.HasSelection():
                            self.scheduletree.ensure_visible_at_display_line(
                                item
                            )
                        self.scheduletree.Select(item)

        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    # ========== #

    def update_search_menu(self, popupmenu):
        call = ablib.etc.rfunc

        def setmode(evt, mode):
            conf.opt["tree/searchOpt"]["mode"] = mode
            self.searchc1.SetDescriptiveText(conf.MW_SEARCH_MODES[mode])
            if self.searchc1.GetValue():
                self.search_in_schedule()

        def setoption(evt, opt):
            conf.opt["tree/searchOpt"][opt] = evt.IsChecked()
            if self.searchc1.GetValue():
                self.search_in_schedule()

        for mode in range(len(conf.MW_SEARCH_MODES)):
            item = wx.MenuItem(
                popupmenu, -1, conf.MW_SEARCH_MODES[mode], kind=wx.ITEM_CHECK
            )
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, call(setmode, mode), item)
            item.Check(conf.opt["tree/searchOpt"]["mode"] == mode)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Match case"), kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, call(setoption, "matchcase"), item)
        item.Check(conf.opt["tree/searchOpt"]["matchcase"])

        item = wx.MenuItem(popupmenu, -1, _("Inverse"), kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, call(setoption, "inverse"), item)
        item.Check(conf.opt["tree/searchOpt"]["inverse"])

    def set_filter_columns(self, evt, init_id=None):
        item = init_id or evt.GetId()

        choices = [c.label for c in scheduletree.COLUMNS]
        if init_id is None:
            dlg = checkdlg.CheckDialog(self, _("Columns"), choices)
            dlg.set_selection(self.search_cols)
            if dlg.ShowModal() != wx.ID_OK:
                return

            sel = dlg.get_selection()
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
                label += " + {} ...".format(len(self.search_cols) - 1)
        self.tb1.SetToolLabel(item, label)
        self.Layout()

        # Update list
        if init_id is None:
            self.update_toolbar()
            if self.searchc1.GetValue():
                self.search_in_schedule()

    # ========== #

    def mark_all_matches(self, evt=None):
        self.search_in_schedule(default="*")
        self.scheduletree.SetFocus()
        evt and evt.Skip()

    def clear_all_matches(self, evt=None):
        self.reset_match_num_label()  # clear label
        self.scheduletree.UnselectAll()
        if evt:
            self.scheduletree.SetFocus()
        evt and evt.Skip()

    def goto_prev_match(self, evt=None):
        self.search_in_schedule(-1, default="*")
        self.scheduletree.SetFocus()

    def goto_next_match(self, evt=None):
        self.search_in_schedule(1, default="*")
        self.scheduletree.SetFocus()

    def search_in_schedule(self, direction=0, default=""):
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
            self.clear_all_matches()
            return
        elif not findstr:
            return

        inverse = conf.opt["tree/searchOpt"]["inverse"]
        flags = 0 if conf.opt["tree/searchOpt"]["matchcase"] else re.I
        regex = re.compile(ubase.get_enhanced_findstr(findstr), flags)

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
        for item, level in self.scheduletree.iter_tree():
            if start_dt:
                meeting_dt = level.data.get_dt()
                if meeting_dt < start_dt:
                    continue
            if item == curitem:
                searchbuf = area2

            # Combine the values of the selected columns, separated by one
            # blank, to one single search value.
            value = " ".join(
                self.scheduletree.pymodel.get_str_value(item, col)
                for col in columns
            )
            match = regex.match(value)
            if match and not inverse or not match and inverse:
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
                self.scheduletree.select_single(selitem)
                selpos = searchbuf.index(selitem) + 1
        else:
            self.update_main_view(tree=False, alist=False)

        # Update toolbar search-info label
        labelform = ngettext(
            "[{num} match, {mode}]", "[{num} matches, {mode}]", total
        )
        modes = [_("in all"), _("in open"), _("until end")]
        if selpos is None:
            label = labelform.format(num=total, mode=modes[searchmode])
        else:
            label = labelform.format(
                num="{}|{}".format(selpos, total), mode=modes[searchmode]
            )

        self.reset_match_num_label(label)

    # ========== #

    def import_students_from_project(self, evt):
        if not conf.p:
            return

        opendir = self.get_cur_work_dir()
        fdlg = wx.FileDialog(
            self,
            _("Import students from TMO-Project"),
            opendir,
            wildcard=ubase.get_fd_wildcards("TMO"),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        )
        if fdlg.ShowModal() != wx.ID_OK:
            return

        importpath = fdlg.GetPath()
        if conf.p.fname:
            self.create_backup(conf.p.fname)  # evt. create a backup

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
            msg_n = ngettext(
                "add one new", "add {num} new", len(new_students)
            ).format(num=len(new_students))
            msg_u = ngettext(
                "overwrite one existing",
                "overwrite {num} existing",
                len(upd_students),
            ).format(num=len(upd_students))

            msgdlg = ablib.ui.msgdialog.MsgDlg(
                self,
                _("Select, which students you want to import ..."),
                _("Import choice"),
                checks=[(msg_n, bool(new_students)), (msg_u, 0)],
                style=wx.OK | wx.CANCEL | wx.ICON_QUESTION,
            )
            msgdlg.CenterOnParent()
            if msgdlg.ShowModal() == wx.ID_CANCEL:
                return

            # Do import
            if msgdlg.get_check_box_state(0):
                conf.p.students.update(new_students)
            else:
                new_students.clear()
            if msgdlg.get_check_box_state(1):
                conf.p.students.update(upd_students)
            else:
                upd_students.clear()

        except Exception as err:
            msgdlg = wx.MessageDialog(
                self, "{}".format(err), _("Import error"), wx.OK | wx.ICON_ERROR
            )
            msgdlg.ShowModal()
            return

        # Update listctrl
        if new_students or upd_students:
            self.update_main_view(tree=False)
            self.set_modify()

        # State info message
        msg = _("Imported students: {add} added and {mod} updated!")
        msg = msg.format(add=len(new_students), mod=len(upd_students))
        dlg = wx.MessageDialog(
            self, msg, _("Summary"), wx.OK | wx.ICON_INFORMATION
        )
        dlg.ShowModal()

    # ========== #

    def import_meetings_from_csv(self, evt):
        # Note: Just a temporary function to import meetings from csv.
        mmodel_name = "Öffentlicher Vortrag und WT-Studium"
        mmodel = conf.p.mmodels.models.get(mmodel_name)
        if mmodel is None:
            return

        # Read themes
        themes = conf.p.properties["topics"]["Öffentliche Vorträge"]
        themes_map = dict((i + 1, t) for i, t in enumerate(themes))

        # Read csv-file.
        opendir = os.path.expanduser("~/Downloads")
        fdlg = wx.FileDialog(
            self,
            _("Import Meetings from csv-file"),
            opendir,
            wildcard=ubase.get_fd_wildcards("CSV"),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        )
        if fdlg.ShowModal() == wx.ID_OK:
            path = fdlg.GetPath()
        else:
            return

        with open(path, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile, delimiter=";")
            impdata = [row for row in reader]

        # Create meetings for each import row by model data.
        skip_nums = (34, 47)
        for row in impdata:
            dt = datetime.datetime.fromisoformat(row["Date"])
            num = int(row["Number"] or 0)
            theme = row["Theme"]
            song = row["Song"]
            chair = row["Chair"]
            speaker = row["Speaker"]
            congregation = row["Congregation"]
            time_tuple = (9, 30) if dt.month < 10 and dt.month > 3 else (17, 30)
            dt = dt.replace(hour=time_tuple[0], minute=time_tuple[1])
            if num and num not in skip_nums:
                theme = themes_map[num]

            # Get/Create students
            chair_id = tuple(ubase.validname(chair, split=True))
            if chair:
                chair_student = conf.p.students.get(chair_id)
                if chair_student is None:
                    chair_student = units.Student(chair_id)
                    chair_student.extern = True
                    chair_student.male = True
                    chair_student.groups.add(1)
                    conf.p.students.set(chair_student)
            speaker_id = tuple(ubase.validname(speaker, split=True))
            if speaker:
                speaker_student = conf.p.students.get(speaker_id)
                if speaker_student is None:
                    speaker_student = units.Student(speaker_id)
                    speaker_student.congregation = congregation
                    speaker_student.extern = True
                    speaker_student.male = True
                    speaker_student.groups.add(1)
                    conf.p.students.set(speaker_student)

            # Meeting => dt: dt, name: chair
            #  0 => title: Lied <song> und Gebet
            #  1 => title: theme, name: speaker, scheme: "Essen:"
            meeting = mmodel.get_deepcopy()
            meeting.mtyp = mmodel_name
            meeting.title = mmodel_name
            meeting.dt = dt

            meeting_exists = False
            if conf.p.meetings.has(meeting):
                if meeting.mtyp != mmodel_name:
                    raise ValueError("Existing meeting has different type.")
                meeting = conf.p.meetings.get(meeting.get_id())
                meeting_exists = True

            meeting.name = chair_id
            node_0 = meeting.children[0]
            node_0.title = f"Lied {song or '???'} und Gebet"
            node_1 = meeting.children[1]
            node_1.title = theme or "Thema"
            node_1.title_id = num
            node_1.name = speaker_id
            node_1.scheme = ""

            if not meeting_exists:
                conf.p.meetings.set(meeting)

        # Update views
        conf.p.meetings.update_core_buffers()
        self.update_meeting_context(mmodel_name)
        self.update_main_view()
        self.set_modify(True)

    def add_new_meetings(self, evt):
        if not conf.p:
            return
        self.schedulepanel.add_new_meetings(None)

    def import_lm_meetings(self, evt, lang=""):
        opendir = os.path.expanduser("~")
        fdlg = wx.FileDialog(
            self,
            _("Import Life and Ministry Meetings"),
            opendir,
            wildcard=ubase.get_fd_wildcards("EPUB"),
            style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST,
        )
        if fdlg.ShowModal() == wx.ID_OK:
            paths = fdlg.GetPaths()

            # Import meetings from given epub files
            try:
                epubdata = []  # list of tuples => [(meeting, metadata), ..]
                for path in paths:
                    epub = epubparser.EpubImporter(path)
                    metadata = epub.get_metadata()
                    for meeting in epub.get_meetings(lang):
                        epubdata.append((meeting, metadata))
            except Exception as err:
                contact_info = _(
                    "Please contact the author of {app} in case "
                    "of unsolvable problems."
                ).format(app=PKG_INFO["title"])
                msgdlg = wx.MessageDialog(
                    self,
                    _("Import error:") + "\n{}\n\n{}".format(err, contact_info),
                    _("Import error"),
                    wx.OK | wx.ICON_ERROR,
                )
                msgdlg.ShowModal()
                return

            # Open meeting import dialog
            mtyp = 1  # see conf.MEETING_TYPES
            dlg = importdlg.ImportDialog(
                self, _("Import meetings"), epubdata, mtyp
            )
            if dlg.ShowModal() == wx.ID_OK:
                new_meetings, upd_meetings = dlg.get_sel_sep_meetings()[:2]

                # Set new meetings
                for meeting in new_meetings:
                    conf.p.meetings.set(meeting)

                # Update existing meetings
                for meeting in upd_meetings:
                    conf.p.meetings.update(meeting)

                # Update views
                self.update_main_view(alist=False)
                self.scheduletree.select_to_data(new_meetings + upd_meetings)
                self.set_modify()

                # Show import result message
                msg = _("Imported meetings: {add} added and {mod} updated!")
                msg = msg.format(add=len(new_meetings), mod=len(upd_meetings))
                msgdlg = wx.MessageDialog(
                    self,
                    msg,
                    _("Meeting import report"),
                    wx.OK | wx.ICON_INFORMATION,
                )
                msgdlg.ShowModal()

    # ========== #

    def export_nwscheduler_csv_files(self, evt):
        dname = os.path.expanduser("~")
        dlg = wx.DirDialog(
            self,
            _("Select an export directory for the csv-files"),
            dname,
            style=wx.DD_DEFAULT_STYLE,
        )
        if dlg.ShowModal() != wx.ID_OK:
            return
        outdir = dlg.GetPath()

        # Output students csv-file.
        name = "{}-persons.csv".format(PKG_INFO["name"])
        outpath = os.path.join(outdir, name)
        students = [s for s in conf.p.students if not s.extern]
        fileio.write_nwscheduler_csv_persons(outpath, students)

        # Output public talk schedule csv-file.
        name = "{}-public_talk_schedule.csv".format(PKG_INFO["name"])
        outpath = os.path.join(outdir, name)
        nodes = conf.p.meetings.sorted(subnodes=True)
        fileio.write_nwscheduler_csv_public_talk_schedule(outpath, nodes)

        # Output public speakers csv-file, for each topic category.
        for category in conf.p.properties["topics"]:
            suffix = category.lower().replace(" ", "_")
            name = f"{PKG_INFO['name']}-public_speakers_{suffix}.csv"
            outpath = os.path.join(outdir, name)
            nodes = conf.p.meetings.sorted(subnodes=True)
            students = conf.p.students
            fileio.write_nwscheduler_csv_public_speakers(
                outpath, nodes, students, category
            )

        # Output LMM schedule csv-file.
        name = "{}-lmm_schedule.csv".format(PKG_INFO["name"])
        outpath = os.path.join(outdir, name)
        mnodes = conf.p.meetings.sorted(subnodes=False)
        fileio.write_nwscheduler_csv_lmm_schedule(outpath, mnodes)

    # ========== #

    def get_pending_notify_nodes(self):
        if conf.p:
            mindt = datetime.datetime.today()
            maxdt = mindt + datetime.timedelta(conf.opt["email/period"])
            pending_nodes = []
            for node in conf.p.meetings.get_nodes2period(mindt, maxdt):
                mailto = units.get_student2node(node).mailto
                if (
                    not mailto
                    or node.is_dt_in_past()
                    or node.is_notified_in_period(conf.opt["email/period"])
                ):
                    continue
                pending_nodes.append(node)
            return pending_nodes

    def notify_automatic(self, bmp_red, bmp_green):
        thread = threading.current_thread()
        bitmaps = [bmp_red, bmp_green]
        item = self.tbar_items["notify"][0]

        # Signalizing function; runs in the main thread by wx.CallAfter
        def do_signal(bmp_num):
            if self.tb1.GetToolEnabled(item):
                self.tb1.SetToolBitmap(item, bitmaps[bmp_num])
                self.RefreshRect(self.tb1.GetToolRect(item))

        # Start observing signalizing
        try:
            thread.wait(1)
            while not thread.terminated:
                # Signalizing pending nodes
                if conf.opt["email/signalize"]:
                    if self.get_pending_notify_nodes():
                        for i in range(1, 11):
                            # Signal blinking bitmap
                            wx.CallAfter(do_signal, i % 2)
                            if (
                                thread.wait(0.5)
                                or not conf.opt["email/signalize"]
                            ):
                                wx.CallAfter(do_signal, 0)
                                break
                    else:
                        thread.wait(5)
                thread.wait(1)

        except Exception as err:
            logger.error("NotifyAutomaticError: {}".format(err))

    def cloud_checker(self, bmp_on, bmp_off, bmp_refresh):
        thread = threading.current_thread()
        bitmaps = [bmp_on, bmp_off, bmp_refresh]
        item = self.tbar_items["user"][1]
        check_interval = 20

        # Change bitmap
        def change_bmp(bmp_num):
            if self.tb1.GetToolEnabled(item):
                self.tb1.SetToolBitmap(item, bitmaps[bmp_num])
                self.set_modify(self.is_modify)

        # Message dialog
        def show_read_only_msg():
            self.permissions.add_msg(
                "\n \n",
                _(
                    "The TMO-Project is opened only in read mode.\n"
                    "Subsequent modifications cannot be saved!"
                ),
            )
            dlg = ablib.ui.msgdialog.MsgDlg(
                self,
                self.permissions.msg,
                _("Information"),
                style=wx.OK | wx.CENTRE | wx.STAY_ON_TOP | wx.ICON_INFORMATION,
            )
            dlg.set_buttons_style(wx.BU_EXACTFIT)
            dlg.SetMinSize(dlu(self, (200, -1)))
            dlg.Fit()
            dlg.ShowModal()
            dlg.Destroy()

        # Start cloud checking
        try:
            self.permissions.update(False, in_progress=True)
            wx.CallAfter(change_bmp, 2)
            while not thread.terminated:
                thread.wait()
                if thread.terminated:
                    break

                if not conf.p:
                    self.permissions.update(False, in_progress=True)
                    wx.CallAfter(change_bmp, 1)
                    continue

                if not conf.p.fname:
                    self.permissions.update(
                        True,
                        _("The TMO-Project has not yet been saved."),
                        in_progress=True,
                    )
                    wx.CallAfter(change_bmp, 0)
                    continue

                if not conf.opt["general/cloudCheck"]:
                    conf.p.unlock()
                    self.permissions.update(
                        True,
                        _(
                            "The checking of write permissions in cloud folders\n"
                            "is disabled in the settings."
                        ),
                        in_progress=True,
                    )
                    wx.CallAfter(change_bmp, 0)
                    continue

                if not ubase.is_cloud_dir(conf.p.fname):
                    conf.p.unlock()
                    self.permissions.update(
                        True,
                        _(
                            "The checking of write permissions in cloud folders\n"
                            "is not active on this TMO-Project path."
                        ),
                        in_progress=True,
                    )
                    wx.CallAfter(change_bmp, 0)
                    continue

                cloud_app = ubase.get_cloud_dir_match(conf.p.fname)[1]
                if cloud_app and not ubase.is_cloud_app_running(cloud_app):
                    conf.p.unlock()
                    self.permissions.update(
                        False,
                        _(
                            "No running process does match the filter '{cloud_app}'.\n"
                            "Please check if the cloud application is running."
                        ).format(cloud_app=cloud_app),
                    )
                    wx.CallAfter(change_bmp, 1)
                    wx.CallAfter(show_read_only_msg)
                    continue

                if not ubase.is_cloud_accessible(conf.p.fname):
                    if not conf.p or not conf.opt["general/cloudCheck"]:
                        # If project was closed or cloud check was disabled in
                        # the meantime!
                        thread.release()  # Do not block next call of '.wait()'
                        continue
                    conf.p.unlock()
                    self.permissions.update(
                        False,
                        _(
                            "It seems there is no cloud access. Please check\n"
                            "your internet connection."
                        ),
                    )
                    wx.CallAfter(change_bmp, 1)
                    wx.CallAfter(show_read_only_msg)
                    continue

                # Final check if somebody else has already open the project
                conf.p.lock(upd_mode=1)
                if not thread.wait(timeout=check_interval):
                    info = conf.p.get_access_info(exclude_self=True)
                    if info:
                        conf.p.unlock()
                        user = [v.user for v in info.values()]
                        self.permissions.update(
                            False,
                            _(
                                "This TMO-Project is already opened by:\n{user}"
                            ).format(user=", ".join(user)),
                        )
                        wx.CallAfter(change_bmp, 1)
                        wx.CallAfter(show_read_only_msg)
                    else:
                        self.permissions.update(True)
                        wx.CallAfter(change_bmp, 0)
                else:
                    wx.CallAfter(change_bmp, 0)

        except Exception as err:
            logger.error("CloudCheckerError: {}".format(err))

    def notify_pending_students(self, evt):
        pending_nodes = self.get_pending_notify_nodes()

        # Check pending notifications
        if not pending_nodes:
            dlg = wx.MessageDialog(
                self,
                _("No pending notifications!"),
                _("Information"),
                wx.OK | wx.ICON_INFORMATION,
            )
            dlg.ShowModal()
            return

        server = mailing.EmailNotification(self)
        if server.arrange_and_send(pending_nodes):
            self.scheduletree.refresh_tree()
            self.scheduletree.SetFocus()
            self.set_modify()

    # ========== #

    def show_help(self, evt):
        subpath = os.path.join("index.html")
        ubase.open_docu_path(subpath)

    def show_changelog(self, evt):
        subpath = os.path.join("pages", "md-includes", "changelog.html")
        ubase.open_docu_path(subpath)

    def show_user_configdir(self, evt):
        ablib.ospath.startfile(conf.CONFIGDIR_USER)

    def show_application_dir(self, evt):
        ablib.ospath.startfile(conf.APPDIR)

    def open_homepage(self, evt):
        ablib.ospath.open_default_webbrowser(ubase.get_web_url_lang_domain())

    def check_for_updates(self, evt=None, consider_interval=False):
        sec2epoche = time.time()

        # If consider_interval is true, then do checking only when necessary
        if consider_interval:
            if not conf.opt["newUpdAvailable"]:
                if conf.opt["lastUpdCheck"] + (3600 * 24 * 1) >= sec2epoche:
                    return
        conf.opt["lastUpdCheck"] = sec2epoche

        # Start update checking in a separate thread
        updater = asynchro.UpdaterThread()
        updater.daemon = True
        updater.start()

        pdlg = None
        keep_going = True
        while keep_going:
            wx.GetApp().Yield()
            updater.join(0.1)
            if not updater.is_alive():
                break

            if not pdlg:
                # Show first after two cycles
                pdlg = wx.ProgressDialog(
                    _("Checking for updates"),
                    _("Wait until update check is finished ..."),
                    parent=self,
                    style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT,
                )
            elif pdlg:
                keep_going, skip = pdlg.Pulse()

        if pdlg:
            wx.MilliSleep(100)  # wait for closing the progress dialog
            pdlg.Destroy()

        # Check results
        if updater.upd_err:
            msgdlg = wx.RichMessageDialog(
                self,
                _("The update check has failed!"),
                _("Error"),
                wx.OK | wx.ICON_ERROR,
            )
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
        if not is_upd and not evt:
            # Don't show No-Version-Msg if method starts without 'evt' and no
            # update is available.
            return
        elif not is_upd:
            msg = _("No new version found!\nThe {app} is up to date.").format(
                app=PKG_INFO["title"]
            )
        else:
            msg = _(
                "There is an update for the {app} available!\n"
                "You can download it from the homepage."
            ).format(app=PKG_INFO["title"])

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
            self,
            title,
            theme.adapt_html(htmlmsg),
            msgmode="HTML",
            size=dlu(self, (250, 95)),
        )
        dlg.set_font(ubase.get_font())
        dlg.show_view_pos_button(False)
        if os.name == "nt" and is_upd:
            # Allow auto-updating for MS-Windows. For other platforms the button
            # is simply hidden.
            dlg.show_extra_button(True)
            dlg.set_extra_button_text(_("Auto-update"))
        dlg.CenterOnParent()
        if dlg.ShowModal() != wx.ID_MORE:
            # Auto-update not selected or not needed.
            return

        # Trigger auto updating
        try:
            msg = _(
                "The new version will be installed. "
                "Please wait until it is downloaded..."
            )
            busycursor = wx.BusyCursor()
            busydlg = ablib.ui.busywin.BusyWindow(self, msg)
            update_func = auto_update.do_update(str(latestversion))
        except Exception as err:
            msgdlg = wx.RichMessageDialog(
                self,
                _(
                    "The auto-update process failed!\n"
                    "Please try to download and install it manually."
                ),
                _("Error"),
                wx.OK | wx.ICON_ERROR,
            )
            msgdlg.ShowDetailedText(str(err))
            msgdlg.ShowModal()
            return
        finally:
            del busycursor
            busydlg.Destroy()

        self.close_window(None, update_func=update_func)

    def open_jw_org(self, evt):
        ablib.ospath.open_default_webbrowser("https://www.jw.org")

    def show_about(self, evt):
        try:
            build = time.strftime(
                "%a-%d-%b-%Y-%H:%M:%S", time.localtime(int(PKG_INFO["build"]))
            )
        except (OSError, ValueError):
            build = _("Unknown")

        htmlmsg = conf.ABOUT_INFO_TEMPLATE.format(
            name=PKG_INFO["title"],
            version=PKG_INFO["version"],
            build=build,
            web_url=ubase.get_web_url_lang_domain(),
            email=f"mailto:{conf.SUPPORT_EMAIL}",
            licfile=Path(conf.LICENSEFILE).as_uri(),
            iconfile=conf.APPICON,
        )

        title = _("About {app}").format(app=PKG_INFO["title"])
        dlg = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self,
            title,
            theme.adapt_html(htmlmsg),
            msgmode="HTML",
            size=dlu(self, (200, 145)),
        )
        dlg.set_font(ubase.get_font())
        dlg.show_view_pos_button(False)
        dlg.CenterOnParent()
        dlg.ShowModal()

    # ========== #

    def close_window(self, evt, restart=False, update_func=None):
        # Check user intervention
        if not self.close_project(None):
            # If user canceled the intervention we skip closing the application,
            # except 'restart' is True or 'update_func' is given.
            if not (restart or update_func):
                return

        # Terminate allocation list lrt scheduler
        self.allocationpanel.lrt_scheduler.terminate()

        # Stop the timer
        self.timer.Stop()

        # Save dimension
        conf.opt["dimensions"].save_dim(self)

        # Save last file relativ to appdir (if relative!)
        if conf.opt["lastFile"]:
            try:
                if conf.opt["lastFile"].startswith(str(conf.APPDIR)):
                    conf.opt["lastFile"] = os.path.relpath(
                        conf.opt["lastFile"], conf.APPDIR
                    )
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

        # Update or restart the application. Updating is prioritized, since it
        # will also allow to restart afterwards.
        if update_func:
            update_func()
        elif restart:
            args = [sys.executable]
            if not hasattr(sys, "frozen"):
                args.append(sys.argv[0])  # if not freezed with cx_freeze
            if not conf.opt["general/openLastFile"]:
                if conf.opt["lastFile"]:
                    # Open last file always if auto restart was triggered
                    args.append(conf.opt["lastFile"])
            subprocess.Popen(args)


# ============================================================================ #


class BaseApp(wx.App):
    def OnInit(self):
        """Overwrites original wx-method"""
        # Piping logging messages
        wx.Log.SetActiveTarget(wx.LogStderr())

        # Set the theme. This must be done before the first window is created.
        name = conf.opt["display/theme"]
        self.SetAppearance(theme.THEMES.get(name, theme.THEMES["system"]))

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
            msg = _("The {app} is already opened!").format(
                app=PKG_INFO["title"]
            )
            msgdlg = wx.MessageDialog(
                None, msg, _("Information"), wx.OK | wx.ICON_EXCLAMATION
            )
            msgdlg.ShowModal()

        return True

    def OnExit(self):
        """Overwrites original wx-method"""
        # Ensure to remove the related file of the instance checker
        del self.instance
        return super().OnExit()

    def InitLocale(self):
        """Overwrites original wx-method"""
        super().InitLocale()
        self.locale = conf.transl.init_wx_locale()
