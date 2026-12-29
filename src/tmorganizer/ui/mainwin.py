"""The main window and the application object."""

import contextlib
import csv
import datetime
import logging
import os
import re
import shutil
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import cast, override

import ablib.etc
import ablib.ospath
import ablib.pkginfo
import ablib.progressbar
import ablib.ui.busywin
import ablib.ui.clipboard
import ablib.ui.msgdialog
import ablib.ui.restart
import ablib.ui.scrollmsgdialog
import ablib.ui.statusbar
import wx
import wx.aui as aui
from ablib.ui import theme
from ablib.ui.scaling import dlu

from tmorganizer import PKG_INFO, conf, i18n, mailing, templating
from tmorganizer.core import agents, project, units
from tmorganizer.parsing import epubparser
from tmorganizer.ui import dragging, imglib, nodelist, scheduletree, searchctrl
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
    ubase,
)

logger = logging.getLogger(__name__)

# ============================================================================ #
# Main window


class BaseFrame(wx.Frame):
    """The main window: schedule tree, student list, node list and details."""

    def __init__(
        self,
        parent: wx.Window | None,
        title: str,
        pos: tuple[int, int] = (-1, -1),
        size: tuple[int, int] = (350, 210),
    ) -> None:
        super().__init__(parent, -1, title, pos, style=wx.DEFAULT_FRAME_STYLE)
        self.SetSize(dlu(self, size))

        self.parent = parent
        self.win_title = title  # current name in window titlebar
        self.is_modify = False  # modify state of open file
        # Current year in tbar
        self.cur_year: int | None = datetime.datetime.today().year
        self.globsel = {}  # buffer for current selections
        self.threads: dict[str, asynchro.MonitorThread] = {}
        self.alloc_filter_dlg: allocfilterdlg.AllocFilterDialog | None = None
        self.permissions = admin.Permissions()  # current permissions
        self.search_cols = []  # buffer for chosen filter columns in searchbar
        # The meeting types available in the opened project
        self.mtypes: list[int | str] = []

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

        if conf.APPICON.exists():
            self.SetIcon(wx.Icon(str(conf.APPICON), wx.BITMAP_TYPE_ICO))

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
        self.Bind(wx.EVT_MENU, self.open_blocker_manager, item)

        self.menu2.AppendSeparator()

        item = wx.MenuItem(self.menu2, -1, _("Models..."))
        self.menu2.Append(item)
        self.Bind(wx.EVT_MENU, self.open_mmodel_manager, item)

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

        item = wx.MenuItem(self.menu3, -1, _("Topic catalogue..."))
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

        self.SetMenuBar(self.menubar)

        self.sb = ablib.ui.statusbar.Statusbar(self, 3)
        self.SetStatusBar(self.sb)
        self.SetStatusBarPane(-1)

        self.g1 = wx.Gauge(self.sb, -1)
        self.sb.set_child(0, self.g1)
        self.sb.show_children(0, state=False)
        self.progressbar = ablib.progressbar.GuiBar(wxgauge=self.g1)

        # Show a message if the user switches the system theme
        theme.watch_system_theme(
            self,
            PKG_INFO["title"],
            self.restart,
            option=conf.opt["display/theme"],
        )

        self.timer = wx.PyTimer(self.notify_time)
        self.timer.Start(1000)
        self.notify_time()
        self.sb.fit_fields(
            2, space=dlu(self, 20)
        )  # initialize the field width for the timer

        self.mgr = aui.AuiManager(
            flags=aui.AUI_MGR_DEFAULT | aui.AUI_MGR_LIVE_RESIZE
        )
        self.mgr.SetManagedWindow(self)
        self.mgr.SetDockSizeConstraint(0.5, 0.5)

        self.mgr.SetArtProvider(theme.get_dock_art(self))

        # Tree, list, panel, details
        self.schedulepanel = schedulepanel.SchedulePanel(self)
        self.scheduletree = self.schedulepanel.scheduletree
        self.schedulepanel.add_print_items(self.m1_submenu1)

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

        # Handle scrolling over windows without focus
        wx.GetApp().Bind(wx.EVT_MOUSEWHEEL, self.app_mouse_wheel)

        self.Bind(wx.EVT_CLOSE, self.close_window)

        self.tb1 = aui.AuiToolBar(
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
            self.tb1,
            style=wx.SP_ARROW_KEYS | wx.TE_PROCESS_ENTER,
            min=2016,
            max=2099,
            initial=datetime.datetime.today().year,
        )
        self.sc1.SetMinSize(
            # Only the width; GTK clips the year without a spare digit
            wx.Size(
                self.sc1.GetSizeFromTextSize(
                    self.sc1.GetTextExtent("0" * 5).width
                ).width,
                -1,
            )
        )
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
        # Next to the node list, the details get a third of the width
        node_pane = self.mgr.GetPane(self.nodelist)
        details_pane = self.mgr.GetPane(self.detailswin)
        details_pane.dock_proportion = node_pane.dock_proportion // 2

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

        if conf.opt["general/autoUpdCheck"]:
            start_func.append([self.check_for_updates, (None, True)])

        def execute_start_func() -> None:
            for func, args in start_func:
                func(*args)

        # Execute these functions afterwards to allow potential dialogs
        # to be shown above the main window.
        wx.CallAfter(execute_start_func)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Handle the global shortcuts F3, Shift+F3, F7 and F9."""
        key = evt.GetKeyCode()
        if evt.ShiftDown() and key == wx.WXK_F3:
            self.goto_prev_match()
        elif key == wx.WXK_F3:
            self.goto_next_match()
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

    def app_mouse_wheel(self, evt: wx.MouseEvent) -> None:
        """Scroll the list under the pointer, if advanced scrolling is on."""
        if conf.opt["general/advScroll"]:
            win2point, _mousepoint = wx.FindWindowAtPointer()
            if win2point and win2point.IsEnabled() and not win2point.HasFocus():
                rotation = evt.GetWheelRotation()
                lines = evt.GetLinesPerAction()
                if hasattr(win2point, "ScrollList"):
                    if isinstance(win2point, conf.EXT_SCROLLING_WINS):
                        cast("wx.ListCtrl", win2point).ScrollList(0, -rotation)
                        return
                elif hasattr(win2point, "ScrollLines"):
                    if not isinstance(win2point, conf.EXT_SCROLLING_WINS):
                        win2point = win2point.GetParent()
                    if isinstance(win2point, conf.EXT_SCROLLING_WINS):
                        down = rotation < 0
                        win2point.ScrollLines(lines if down else -lines)
                        return
        evt.Skip()

    def spin_button(self, evt: wx.CommandEvent) -> None:
        """Go to the chosen year, or to the next year that has meetings."""
        evt.Skip()
        year = self.sc1.GetValue()
        if year == self.cur_year:
            return

        # Year doesn't exist; detect next available year in selected direction
        yearlist = sorted(conf.get_active_project().meetings.get2years().keys())
        if year not in yearlist:
            higher = self.cur_year is None or year > self.cur_year
            year = ubase.get_neighbor_value(yearlist, year, higher)

        # Year exists; set it
        if year is not None and year in yearlist:
            self.goto_first_meeting_of_year(year)
        else:
            if self.cur_year is not None:
                wx.CallAfter(self.sc1.SetValue, self.cur_year)  # reset
            wx.CallAfter(self.scheduletree.SetFocus)

    def meeting_sel_changed(self, evt: wx.CommandEvent) -> None:
        """Show the meetings of the chosen meeting context."""
        conf.opt["meetingContext"] = evt.GetString()
        self.update_main_view(alist=False)
        evt.Skip()

    def alist_sel_changed(self, evt: wx.ListEvent | wx.MouseEvent) -> None:
        """Update the other views when the student selection changes."""
        evt.Skip()

        def _reset() -> None:
            sel = self.allocationlist.get_selections()
            sel = sel[0] if len(sel) == 1 else None
            lastsel = self.globsel.get("alist")
            if sel != lastsel:
                self.globsel = {"alist": sel}
                self.update_main_view(tree=False, alist=False)

        wx.CallAfter(_reset)

    def nlist_sel_changed(self, evt: wx.ListEvent | wx.MouseEvent) -> None:
        """Update the details when the node list selection changes."""
        evt.Skip()

        def _reset() -> None:
            sel = self.nodelist.get_selections()
            sel = sel[0] if len(sel) == 1 else None
            lastsel = self.globsel.get("nlist")
            if sel != lastsel:
                self.globsel = {"nlist": sel}
                self.update_main_view(tree=False, alist=False, nlist=False)

        wx.CallAfter(_reset)

    def search(self, evt: wx.KeyEvent) -> None:
        """Search on Enter, or when the search field was cleared."""
        key = evt.GetKeyCode()
        is_enter = key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
        if is_enter or not self.searchc1.GetValue():
            # We trigger a search only if we got a return or enter key, or if
            # the search control is empty.
            self.search_in_schedule()
        evt.Skip()

    def set_user_name(self, evt: wx.CommandEvent) -> None:
        """Ask for the user name that marks the project revisions."""
        toolid = evt.GetId()
        dlg = renamedlg.NameDialog(self, _("Set user name"), ubase.get_user())
        dlg.set_allow_empty_value()
        if dlg.ShowModal() == wx.ID_OK:
            conf.opt["user"] = dlg.get_value()
            self.tb1.SetToolLabel(toolid, ubase.get_user())
            self.update_toolbar()
            if conf.p:
                conf.get_active_project().lock(upd_mode=2)
        dlg.Destroy()

    def check_permissions(self, evt: wx.CommandEvent | None) -> bool:
        """Show the write permission state; offer to retry or force it.

        Return `True` if the project may be written.
        """
        if not conf.p:
            return False

        extra_buttons: list[tuple[int, str | None] | None] = []
        ids = [wx.NewIdRef() for i in range(3)]
        if not self.permissions.in_progress and not self.permissions.write:
            extra_buttons.append((ids[0], _("Retry check")))
            extra_buttons.append((ids[1], _("Force release")))
            extra_buttons.append(None)
        extra_buttons.append((ids[2], _("Close")))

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

        # Reload the file and retry the check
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
                return False
            curname = conf.get_active_project().fname
            self.close_project(None)
            if curname:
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
                return True  # if write permissions are released by hand

        return self.permissions.write  # return the state

    def show_info_win(self, evt: wx.CommandEvent) -> None:
        """Show the statistics of the open project."""
        categories = conf.get_active_project().properties["categories"]
        students = conf.get_active_project().students

        groups = dict.fromkeys(categories.sgroups, 0)
        for student in students:
            for group in student.groups:
                groups.setdefault(group, 0)
                groups[group] += 1

        named_groups = [
            (conf.STUDENT_GROUPS.get(group, group), amount)
            for group, amount in groups.items()
        ]

        last_user = conf.get_active_project().revision.user or _("Unknown")
        last_modification = conf.get_active_project().revision.date
        if last_modification:
            last_modification = ubase.uts(
                ubase.iso2dt(last_modification), conf.DT_FORM_STD_LONG
            )
        else:
            last_modification = _("Unknown")

        mapping = {
            "last_rev_dt": str(last_modification),
            "last_rev_user": str(last_user),
            "app_version": str(PKG_INFO["version"]),
            "db_version": str(conf.get_active_project().get_version(True)),
            "meetings": str(len(conf.get_active_project().meetings)),
            "nodes": str(len(conf.get_active_project().meetings.find_nodes())),
            "sgroups": str(len(categories.sgroups)),
            "atypes": str(len(categories.atypes)),
            "asstypes": str(len(categories.asstypes)),
            "study_tables": str(
                len(conf.get_active_project().properties["studies"])
            ),
            "topic_categories": str(
                len(conf.get_active_project().properties["topics"])
            ),
            "models": str(len(conf.get_active_project().mmodels.models)),
            "blocker": str(len(conf.get_active_project().mblocker.blockers)),
            #
            "students": str(len(students)),
            "active": str(len([s for s in students if s.is_active()])),
            "passive": str(len([s for s in students if s.is_passive()])),
            "archived": str(len([s for s in students if s.is_archived()])),
            "male": str(len(students.get_males())),
            "female": str(len(students.get_females())),
            "undefined": str(len(students.get_undefined())),
        }
        htmlmsg = templating.render_scheme(
            "project_info.html.jinja", groups=named_groups, **mapping
        )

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

    def open_option_dlg(self, evt: wx.CommandEvent) -> None:
        """Edit the settings; offer a restart if language or theme changed."""
        lang = conf.transl.language
        theme_name = conf.opt["display/theme"]
        cloud_opt = (
            conf.opt["general/cloudCheck"],
            conf.opt["general/cloudDirs"],
        )

        dlg = optdlg.OptionDlg(self, _("Settings"))
        if dlg.ShowModal() == wx.ID_OK and conf.p:
            self.update_main_view()
            self.schedulepanel.reset_copy_buffer()
            conf.opt.save()  # write options back now

            new_cloud_opt = (
                conf.opt["general/cloudCheck"],
                conf.opt["general/cloudDirs"],
            )
            if new_cloud_opt != cloud_opt:
                self.terminate_threads()
                self.start_threads()

        dlg.Destroy()

        # Check language or theme modification; they are used after a restart
        if lang != conf.transl.language:
            msg = _(
                "You have chosen a different language.\nThe new language is "
                "used after restarting the {app}."
            ).format(app=PKG_INFO["title"])
            if not i18n.has_system_locale(conf.transl.language):
                msg += "\n\n" + _(
                    "The system locale of this language is not installed.\n"
                    "Dates are shown in the format of the system."
                )
        elif theme_name != conf.opt["display/theme"]:
            conf.opt.save()  # write options back now
            msg = _(
                "You have chosen a different theme.\nThe new theme is used "
                "after restarting the {app}."
            ).format(app=PKG_INFO["title"])
        else:
            msg = ""
        if msg:
            ablib.ui.restart.offer(self, msg, self.restart)

    def open_mmodel_manager(self, evt: wx.CommandEvent) -> None:
        dlg = mmodelmanager.MModelManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_meeting_context()
            self.update_main_view()
            self.set_modify()
        dlg.Destroy()

    def open_blocker_manager(self, evt: wx.CommandEvent) -> None:
        dlg = blockermanager.BlockerManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view()
            self.set_modify()
        dlg.Destroy()

    def edit_properties(
        self, evt: wx.CommandEvent | None, page: int | None = None
    ) -> None:
        """Edit the project properties, optionally on dialog page ``page``."""
        if not conf.p:
            return
        self.show_alloc_filter_dialog(close=True)  # close it!
        properties = conf.get_active_project().properties
        dlg = propdlg.PropertiesDialog(self, properties, page)
        if dlg.ShowModal() == wx.ID_OK and dlg.is_modify:
            self.update_main_view(tree_only_refresh=True)
            self.set_modify()
            self.schedulepanel.reset_copy_buffer()
        dlg.Destroy()

    def edit_assignments(self, evt: wx.CommandEvent) -> None:
        dlg = nodemanager.NodeManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view()
            self.set_modify()
            self.schedulepanel.reset_copy_buffer()
        dlg.Destroy()

    def edit_students(self, evt: wx.CommandEvent) -> None:
        dlg = studentmanager.StudentManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view(tree_only_refresh=True)
            self.set_modify()
        dlg.Destroy()

    def edit_absences(self, evt: wx.CommandEvent) -> None:
        dlg = absencemanager.AbsenceManager(self)
        dlg.ShowModal()
        if dlg.is_modify:
            self.update_main_view(tree_only_refresh=True)
            self.set_modify()
        dlg.Destroy()

    def show_allocated_topics(self, evt: wx.CommandEvent) -> None:
        """Show the topic catalogue with the allocated topics."""
        mnode = units.MNode()
        mnode.mtyp = conf.opt["tdlg/meetingContext"]
        dlg = topicdlg.TopicListDialog(self, mnode)
        dlg.ShowModal()
        dlg.Destroy()

    def show_perspective1(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = [1, self.perspectives[1]]
        self.show_main_view()

    def show_perspective2(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = [2, self.perspectives[2]]
        self.show_main_view()

    def show_perspective3(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = [3, self.perspectives[3]]
        self.show_main_view()

    def show_perspective4(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = [4, self.perspectives[4]]
        self.show_main_view()

    def show_perspective5(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = [5, self.perspectives[5]]
        self.show_main_view()

    def show_perspective6(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = [6, self.perspectives[6]]
        self.show_main_view()

    def show_perspective7(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = [7, self.perspectives[7]]
        self.show_main_view()

    def show_perspective_free(self, evt: wx.CommandEvent) -> None:
        conf.opt["perspective"] = ["free", self.perspectives["free"]]
        self.show_main_view()

    def fold_unfold_tree(self, evt: wx.CommandEvent) -> None:
        """Collapse the expanded tree, else expand it by options or fully."""
        self.scheduletree.Freeze()

        folded = []
        unfolded = []
        for item, level in self.scheduletree.iter_tree():
            if level.children:
                if self.scheduletree.IsExpanded(item):
                    folded.append(item)
                else:
                    unfolded.append(item)

        if not folded:
            self.scheduletree.smart_expand()
        elif unfolded:
            for item in unfolded:
                self.scheduletree.Expand(item)  # expand all items
        else:
            for item, _level in self.scheduletree.iter_children():
                self.scheduletree.Collapse(item)  # collapse only top items

        # Ensure the selection is visible
        selitems = self.scheduletree.get_selected_items()
        if selitems and self.scheduletree.IsSelected(selitems[0]):
            self.scheduletree.EnsureVisible(selitems[0])

        self.scheduletree.Thaw()

    def toggle_details(self, evt: wx.CommandEvent) -> None:
        state = not self.mgr.GetPane(self.detailswin).IsShown()
        conf.opt["view/showDetails"] = state

        # Before hiding, save the current size of detail pane for later restore
        if not conf.opt["view/showDetails"]:
            conf.opt["perspective"][1] = self.mgr.SavePerspective()

        self.mgr.GetPane(self.detailswin).Show(state)
        self.menu_items["toggle"][0].Check(state)
        self.tb1.ToggleTool(self.tbar_items["toggle"][0], state)
        self.reset_menu_and_toolbar_states(True)
        self.update_main_view(tree=False, alist=False, nlist=False)

    def toggle_grid_style(self, evt: wx.CommandEvent) -> None:
        state = conf.opt["view/showGrid"] ^ 1
        conf.opt["view/showGrid"] = state
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.enable_grid_style(state)
            win.Refresh()

    def toggle_zebra_style(self, evt: wx.CommandEvent) -> None:
        state = conf.opt["view/showZebra"] ^ 1
        conf.opt["view/showZebra"] = state
        for win in [self.allocationlist, self.scheduletree, self.nodelist]:
            win.enable_zebra_style(state)
            win.Refresh()

    # ========== #

    def new_project(self, evt: wx.CommandEvent | None) -> None:
        """Close the open project and start a new, unsaved one."""
        if conf.p and not self.is_modify:
            msgdlg = wx.MessageDialog(
                self,
                _("Close opened TMO-Project?"),
                _("Close?"),
                wx.YES_NO | wx.ICON_INFORMATION,
            )
            if msgdlg.ShowModal() != wx.ID_YES:
                return
        if not self.close_project(None):
            return

        self.show_main_view()
        self.SetTitle("{} [{}]".format(self.win_title, _("*New TMO-Project")))
        conf.set_activ_project(project.Project(None, True))
        conf.get_active_project().open()
        conf.get_active_project().set_progress_func(self.set_progress)

        self.update_main_view()
        self.set_modify()
        self.schedulepanel.reset_copy_buffer()

        # (re)starts thread
        self.start_threads()

    def open_project(self, evt: wx.CommandEvent) -> None:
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

    def save_project(
        self, evt: wx.CommandEvent | None, called_at_closing: bool = False
    ) -> bool:
        """Save the project if it is modified and writable.

        Without a file name it asks for one. Return `False` if cancelled or
        failed.
        """
        if not conf.get_active_project().fname:
            return self.save_project_as(None, called_at_closing)
        elif not self.permissions.write and not self.check_permissions(None):
            return False

        # Check permissions again (could be updated in above clause)
        saved = True
        if self.is_modify and self.permissions.write:
            self.Enable(False)
            self.set_progress(maxval=conf.get_active_project().get_elem_num())
            saved = bool(conf.get_active_project().save())
            if saved:
                self.set_modify(False)
            self.set_progress(reset=True)
            self.Enable(True)
        return saved

    def save_project_as(
        self, evt: wx.CommandEvent | None, called_at_closing: bool = False
    ) -> bool:
        """Ask for a file name and save the project there.

        Return `False` if cancelled or failed; the old name is kept then.
        """
        opendir = self.get_cur_work_dir()
        fdlg = wx.FileDialog(
            self,
            _("Save TMO-Project as"),
            opendir,
            wildcard=ubase.get_fd_wildcards("TMO"),
            style=wx.FD_SAVE,
        )
        if fdlg.ShowModal() != wx.ID_OK:
            return False

        path = fdlg.GetPath()
        if Path(path).suffix.lower() != ".tmo":
            path += ".tmo"  # not with_suffix(): the name may contain dots
        fdlg.Destroy()

        # Ask before overwriting an existing file
        if Path(path).exists():
            msgdlg = wx.MessageDialog(
                self,
                _("This TMO-Project exists already. Overwrite?"),
                _("Overwrite?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
            )
            if msgdlg.ShowModal() != wx.ID_YES:
                return False

        self.terminate_threads()

        conf.get_active_project().unlock()
        oldname = conf.get_active_project().fname
        conf.get_active_project().set_fname(path)
        self.Enable(False)
        self.set_progress(maxval=conf.get_active_project().get_elem_num())
        saved = bool(conf.get_active_project().save())
        if saved:
            self.set_modify(False)
        else:
            conf.get_active_project().set_fname(oldname)
        self.set_progress(reset=True)
        self.Enable(True)

        # (re)starts thread if application is not at closing
        if not saved or not called_at_closing:
            self.start_threads()
        if not saved:
            return False

        conf.opt["lastDir"] = str(Path(path).parent)
        self.SetTitle(f"{self.win_title} [{path}]")
        return True

    def close_project(self, evt: wx.CommandEvent | None) -> bool:
        """Close the project after asking to save.

        Return `False` if the user cancelled.
        """
        if not self.save_project_at_closing():
            return False

        if conf.p:
            fname = conf.get_active_project().fname
            conf.opt["lastFile"] = fname
            if fname and conf.opt["backup/atClosing"]:
                self.create_backup(fname)  # make a backup, if necessary

            centerpane = self.mgr.GetPane(self.schedulepanel)
            self.mgr.RestorePane(centerpane)
            conf.opt["perspective"][1] = self.mgr.SavePerspective()

            conf.get_active_project().unlock()
        else:
            conf.opt["lastFile"] = None

        self.flush_project()

        # Clear project linkage.
        conf.p = None
        return True

    def print_nodes(self, evt: aui.AuiToolBarEvent) -> None:
        """Print the selection, or show the print menu at the arrow."""
        if not conf.p:
            return

        if evt.IsDropDownClicked():
            tb = cast("aui.AuiToolBar", evt.GetEventObject())
            tb.SetToolSticky(evt.GetId(), True)

            popupmenu = wx.Menu()
            self.schedulepanel.add_print_items(popupmenu)

            # Line up our menu with the button
            rect = tb.GetToolRect(evt.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            pt = self.ScreenToClient(pt)

            self.PopupMenu(popupmenu, pt)

            # Make sure the button is "un-stuck"
            tb.SetToolSticky(evt.GetId(), False)

        else:
            self.schedulepanel.choose_print_template(None)

    def select_nodes(self, evt: aui.AuiToolBarEvent) -> None:
        """Select the current week, or show the selection menu."""
        if not conf.p:
            return

        if evt.IsDropDownClicked():
            tb = cast("aui.AuiToolBar", evt.GetEventObject())
            tb.SetToolSticky(evt.GetId(), True)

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

    def select_nodes_until_end(self, evt: wx.CommandEvent) -> None:
        """Select everything from the first selected item to the end."""
        if not conf.p:
            return

        # Select all from the first found selected item
        self.scheduletree.Freeze()
        selitems = self.scheduletree.get_selected_items()
        if selitems:
            selitem = selitems[0]
            self.scheduletree.UnselectAll()
            for item, _level in self.scheduletree.iter_tree():
                if self.scheduletree.HasSelection() or item == selitem:
                    self.scheduletree.Select(item)
        else:
            self.scheduletree.SelectAll()

        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def select_nodes_to_open_weeks(
        self, evt: wx.CommandEvent, check_occupation: bool = False
    ) -> None:
        """Select all weeks from the current one.

        With ``check_occupation``, only weeks with an allocated name.
        """
        if not conf.p:
            return

        today = datetime.datetime.today()
        start = ubase.conv_dt(today - datetime.timedelta(today.weekday()))

        # Select all open or all open occupied weeks, depending on the calling
        # mode (occupied = weeks that have at least one name allocated)
        self.scheduletree.Freeze()
        self.scheduletree.UnselectAll()
        for item, level in self.scheduletree.iter_children():
            data = level.get_data()
            meeting_dt = data.get_dt()
            if meeting_dt >= start:
                items = [item]
                is_occupied = data.has_name() or data.assistants
                for subitem, sublevel in self.scheduletree.iter_tree(item):
                    subdata = sublevel.get_data()
                    items.append(subitem)
                    if not is_occupied:
                        is_occupied = subdata.has_name() or subdata.assistants

                if not check_occupation or is_occupied:
                    for item in items:
                        if not self.scheduletree.HasSelection():
                            self.scheduletree.ensure_visible_at_display_line(
                                item
                            )
                        self.scheduletree.Select(item)

        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def set_filter_columns(
        self, evt: wx.CommandEvent | None, init_id: wx.WindowIDRef | None = None
    ) -> None:
        """Let the user choose the columns the search looks into.

        With ``init_id``, the toolbar id, only the label of the tool is set.
        """
        if init_id is not None:
            item = init_id.GetValue()
        elif evt is not None:
            item = evt.GetId()
        else:
            return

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

        label = ""
        if self.search_cols:
            label = f"'{choices[self.search_cols[0]]}'"
            if len(self.search_cols) > 1:
                label += f" + {len(self.search_cols) - 1} ..."
        self.tb1.SetToolLabel(item, label)
        self.Layout()

        if init_id is None:
            self.update_toolbar()
            if self.searchc1.GetValue():
                self.search_in_schedule()

    # ========== #

    def mark_all_matches(self, evt: wx.CommandEvent | None = None) -> None:
        """Select all search matches."""
        self.search_in_schedule(default="*")
        self.scheduletree.SetFocus()
        if evt:
            evt.Skip()

    def clear_all_matches(self, evt: wx.CommandEvent | None = None) -> None:
        """Clear the search matches and the selection."""
        self.reset_match_num_label()  # clear label
        self.scheduletree.UnselectAll()
        if evt:
            self.scheduletree.SetFocus()
            evt.Skip()

    def goto_prev_match(self, evt: wx.CommandEvent | None = None) -> None:
        self.search_in_schedule(-1, default="*")
        self.scheduletree.SetFocus()

    def goto_next_match(self, evt: wx.CommandEvent | None = None) -> None:
        self.search_in_schedule(1, default="*")
        self.scheduletree.SetFocus()

    def import_students_from_project(self, evt: wx.CommandEvent) -> None:
        """Import new or changed students from another project file."""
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
        fname = conf.get_active_project().fname
        if fname:
            self.create_backup(fname)  # Create a backup, if necessary

        # Importing students
        try:
            imp_project = project.Project(importpath, True)
            if not imp_project.read(imp_project.read_students):
                return
            imp_students = imp_project.get_students()
            del imp_project

            new_students = set()
            upd_students = set()
            sgroups = set(
                conf.get_active_project().properties["categories"].sgroups
            )
            for student in imp_students:
                # Remove 'bad' groups before importing!
                student.groups.intersection_update(sgroups)
                if conf.get_active_project().students.has(student):
                    upd_students.add(student)
                else:
                    new_students.add(student)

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
                checks=[(msg_n, bool(new_students)), (msg_u, False)],
                style=wx.OK | wx.CANCEL | wx.ICON_QUESTION,
            )
            msgdlg.CenterOnParent()
            if msgdlg.ShowModal() == wx.ID_CANCEL:
                return

            if msgdlg.get_check_box_state(0):
                conf.get_active_project().students.update(new_students)
            else:
                new_students.clear()
            if msgdlg.get_check_box_state(1):
                conf.get_active_project().students.update(upd_students)
            else:
                upd_students.clear()

        # Boundary of a user action: any error goes to the user.
        except Exception as err:
            logger.exception("Student import error")
            msgdlg = wx.MessageDialog(
                self,
                _("Import failed with error:")
                + f"\n{i18n.get_error_text(err)}",
                _("Import error"),
                wx.OK | wx.ICON_ERROR,
            )
            msgdlg.ShowModal()
            return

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

    def import_meetings_from_csv(self, evt: wx.Event) -> None:
        """Import public talks from a csv file; temporary, not in the menu.

        Raise :exc:`ValueError` if a meeting exists with another type.
        """
        mmodel_name = "Öffentlicher Vortrag und WT-Studium"
        mmodel = conf.get_active_project().mmodels.models.get(mmodel_name)
        if mmodel is None:
            return

        themes = conf.get_active_project().properties["topics"][
            "Öffentliche Vorträge"
        ]
        themes_map = {i + 1: t for i, t in enumerate(themes)}

        # Read CSV file.
        opendir = str(Path.home() / "Downloads")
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

        with Path(path).open(newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile, delimiter=";")
            impdata = list(reader)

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

            familyname, firstname = ubase.validname(chair, split=True)
            chair_id = (familyname, firstname)
            if chair:
                chair_student = conf.get_active_project().students.get(chair_id)
                if chair_student is None:
                    chair_student = units.Student(chair_id)
                    chair_student.extern = True
                    chair_student.male = True
                    chair_student.groups.add(1)
                    conf.get_active_project().students.set(chair_student)
            familyname, firstname = ubase.validname(speaker, split=True)
            speaker_id = (familyname, firstname)
            if speaker:
                speaker_student = conf.get_active_project().students.get(
                    speaker_id
                )
                if speaker_student is None:
                    speaker_student = units.Student(speaker_id)
                    speaker_student.congregation = congregation
                    speaker_student.extern = True
                    speaker_student.male = True
                    speaker_student.groups.add(1)
                    conf.get_active_project().students.set(speaker_student)

            # Meeting => dt: dt, name: chair
            #  0 => title: Lied <song> und Gebet
            #  1 => title: theme, name: speaker, scheme: "Essen:"
            meeting = mmodel.get_deepcopy()
            meeting.mtyp = mmodel_name
            meeting.title = mmodel_name
            meeting.dt = dt

            meeting_exists = False
            if conf.get_active_project().meetings.has(meeting):
                if meeting.mtyp != mmodel_name:
                    raise ValueError("Existing meeting has different type.")
                existing = conf.get_active_project().meetings.get(
                    meeting.get_id()
                )
                if existing is not None:
                    meeting = existing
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
                conf.get_active_project().meetings.set(meeting)

        conf.get_active_project().meetings.update_core_buffers()
        self.update_meeting_context(mmodel_name)
        self.update_main_view()
        self.set_modify(True)

    def add_new_meetings(self, evt: wx.CommandEvent) -> None:
        if not conf.p:
            return
        self.schedulepanel.add_new_meetings(None)

    def import_lm_meetings(self, evt: wx.CommandEvent, lang: str = "") -> None:
        """Import meetings from workbook epub files.

        Without ``lang``, the workbook language is detected.
        """
        opendir = str(Path.home())
        fdlg = wx.FileDialog(
            self,
            _("Import Life and Ministry Meetings"),
            opendir,
            wildcard=ubase.get_fd_wildcards("EPUB"),
            style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST,
        )
        if fdlg.ShowModal() == wx.ID_OK:
            paths = fdlg.GetPaths()

            try:
                epubdata = []  # list of tuples => [(meeting, metadata), ..]
                for path in paths:
                    epub = epubparser.EpubImporter(Path(path))
                    metadata = epub.get_metadata()
                    for meeting in epub.get_meetings(lang):
                        epubdata.append((meeting, metadata))
            # Boundary of a user action: any error goes to the user.
            except Exception as err:
                logger.exception("Meeting import error")
                contact_info = _(
                    "Please contact the author of {app} in case "
                    "of unsolvable problems."
                ).format(app=PKG_INFO["title"])
                msgdlg = wx.MessageDialog(
                    self,
                    _("Import error:")
                    + f"\n{i18n.get_error_text(err)}\n\n{contact_info}",
                    _("Import error"),
                    wx.OK | wx.ICON_ERROR,
                )
                msgdlg.ShowModal()
                return

            mtyp = 1  # see conf.MEETING_TYPES
            dlg = importdlg.ImportDialog(
                self, _("Import meetings"), epubdata, mtyp
            )
            if dlg.ShowModal() == wx.ID_OK:
                new_meetings, upd_meetings = dlg.get_sel_sep_meetings()[:2]

                for meeting in new_meetings:
                    conf.get_active_project().meetings.set(meeting)

                for meeting in upd_meetings:
                    conf.get_active_project().meetings.update(meeting)

                self.update_main_view(alist=False)
                self.scheduletree.select_to_data(new_meetings + upd_meetings)
                self.set_modify()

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

    def export_nwscheduler_csv_files(self, evt: wx.CommandEvent) -> None:
        """Export students and schedules as csv files for NW Scheduler."""
        dname = str(Path.home())
        dlg = wx.DirDialog(
            self,
            _("Select an export directory for the csv-files"),
            dname,
            style=wx.DD_DEFAULT_STYLE,
        )
        if dlg.ShowModal() != wx.ID_OK:
            return
        outdir = dlg.GetPath()

        # Output students CSV file.
        name = "{}-persons.csv".format(PKG_INFO["name"])
        outpath = Path(outdir, name)
        students = [
            s for s in conf.get_active_project().students if not s.extern
        ]
        fileio.write_nwscheduler_csv_persons(outpath, students)

        # Output public talk schedule CSV file.
        name = "{}-public_talk_schedule.csv".format(PKG_INFO["name"])
        outpath = Path(outdir, name)
        nodes = conf.get_active_project().meetings.sorted(subnodes=True)
        fileio.write_nwscheduler_csv_public_talk_schedule(outpath, nodes)

        # Output public speakers CSV file, for each topic category.
        for category in conf.get_active_project().properties["topics"]:
            suffix = category.lower().replace(" ", "_")
            name = f"{PKG_INFO['name']}-public_speakers_{suffix}.csv"
            outpath = Path(outdir, name)
            nodes = conf.get_active_project().meetings.sorted(subnodes=True)
            students = conf.get_active_project().students
            fileio.write_nwscheduler_csv_public_speakers(
                outpath, nodes, students, category
            )

        # Output LMM schedule CSV file.
        name = "{}-lmm_schedule.csv".format(PKG_INFO["name"])
        outpath = Path(outdir, name)
        mnodes = conf.get_active_project().meetings.sorted(subnodes=False)
        fileio.write_nwscheduler_csv_lmm_schedule(outpath, mnodes)

    def notify_pending_students(self, evt: wx.CommandEvent) -> None:
        """Send the notifications that are due within the notify period."""
        pending_nodes = self.get_pending_notify_nodes()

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

    def show_help(self, evt: wx.CommandEvent) -> None:
        ablib.ospath.open_default_webbrowser(ubase.get_manual_url())

    def show_changelog(self, evt: wx.CommandEvent) -> None:
        url = ubase.get_manual_url(conf.WEB_PAGE_CHANGELOG)
        ablib.ospath.open_default_webbrowser(url)

    def show_user_configdir(self, evt: wx.CommandEvent) -> None:
        ablib.ospath.startfile(conf.CONFIGDIR_USER)

    def show_application_dir(self, evt: wx.CommandEvent) -> None:
        ablib.ospath.startfile(conf.APPDIR)

    def open_homepage(self, evt: wx.CommandEvent) -> None:
        ablib.ospath.open_default_webbrowser(ubase.get_web_url_lang_domain())

    def check_for_updates(
        self,
        evt: wx.CommandEvent | None = None,
        consider_interval: bool = False,
    ) -> None:
        """Look for a new version on GitHub and report it.

        On Windows, the update can be installed right away. With
        ``consider_interval``, it checks at most once a day.
        """
        sec2epoche = time.time()

        # If consider_interval is true, then do checking only when necessary
        if (
            consider_interval
            and not conf.opt["newUpdAvailable"]
            and conf.opt["lastUpdCheck"] + (3600 * 24 * 1) >= sec2epoche
        ):
            return
        conf.opt["lastUpdCheck"] = sec2epoche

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
                keep_going, _skip = pdlg.Pulse()

        if pdlg:
            wx.MilliSleep(100)  # wait for closing the progress dialog
            pdlg.Destroy()

        if updater.upd_err:
            msgdlg = wx.RichMessageDialog(
                self,
                _("The update check has failed!"),
                _("Error"),
                wx.OK | wx.ICON_ERROR,
            )
            msgdlg.ShowDetailedText(f"{updater.upd_err}")
            msgdlg.ShowModal()
            return
        elif updater.upd_version:
            latestversion = ablib.pkginfo.Version(updater.upd_version)
        else:
            return

        # Show results and reset version dependent options if necessary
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

        htmlmsg = templating.render_scheme(
            "update_info.html.jinja",
            message=msg,
            newversion=str(latestversion),
            downloadurl=ubase.get_web_url_lang_domain(conf.WEB_PAGE_DOWNLOAD),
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
        msg = _(
            "The new version will be installed. "
            "Please wait until it is downloaded..."
        )
        busycursor = wx.BusyCursor()
        busydlg = ablib.ui.busywin.BusyWindow(self, msg)
        try:
            update_func = auto_update.do_update(str(latestversion))
        # Boundary of a user action: any error goes to the user.
        except Exception as err:
            logger.exception("Auto-update error")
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

    def open_jw_org(self, evt: wx.CommandEvent) -> None:
        ablib.ospath.open_default_webbrowser("https://www.jw.org")

    def show_about(self, evt: wx.CommandEvent) -> None:
        try:
            build = time.strftime(
                "%a-%d-%b-%Y-%H:%M:%S", time.localtime(int(PKG_INFO["build"]))
            )
        except (OSError, ValueError):
            build = _("Unknown")

        htmlmsg = templating.render_scheme(
            "about_info.html.jinja",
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

    def close_window(
        self,
        evt: wx.Event | None,
        update_func: Callable[[], None] | None = None,
        restart: bool = False,
    ) -> None:
        """Close the project and the window.

        ``update_func`` runs after closing and installs an update. With
        ``restart``, the application starts again.
        """
        if not self.close_project(None) and not update_func:
            # If the user cancelled, skip closing the application, unless
            # 'update_func' is given.
            return

        # Terminate allocation list lrt scheduler
        self.allocationpanel.lrt_scheduler.terminate()

        # Stop the timer
        self.timer.Stop()

        conf.opt["dimensions"].save_dim(self)

        # Save last file relative to appdir (if relative!)
        if conf.opt["lastFile"]:
            with contextlib.suppress(ValueError):
                conf.opt["lastFile"] = str(
                    Path(conf.opt["lastFile"]).relative_to(conf.APPDIR)
                )

        # Keep the last clipboard data after exit
        ablib.ui.clipboard.flush_data()

        # Exit
        if restart:
            ablib.ui.restart.request()  # see 'launcher'
        self.Destroy()

        if update_func:
            update_func()

    # ========== #

    def start_threads(self) -> None:
        """Start the threads for notify signalling and cloud checking.

        They only run while a project is open: closing a project stops them,
        opening one restarts them.
        """
        # The first thread controls the automatic notifications.
        # Load bitmaps outside the thread; inside it can cause a crash!
        thread_1 = asynchro.MonitorThread(
            self.notify_automatic,
            "NotifyAutomatic",
            (imglib.bundle(r"notify"), imglib.bundle(r"notify-green")),
        )

        # The second thread controls the cloud checking.
        # Load bitmaps outside the thread; inside it can cause a crash!
        thread_2 = asynchro.MonitorThread(
            self.cloud_checker,
            "CloudChecker",
            (
                imglib.bundle(r"write-on"),
                imglib.bundle(r"write-off"),
                imglib.bundle(r"write-refresh"),
            ),
        )

        self.threads = {}
        for thread in [thread_1, thread_2]:
            thread.daemon = True
            thread.start()
            self.threads[thread.name] = thread
            logger.debug("Thread '%s' started.", thread.name)

    def terminate_threads(self) -> None:
        """Stop all threads and wait for them."""
        while self.threads:
            name, thread = self.threads.popitem()
            if thread:
                thread.terminate()
                thread.join()
                logger.debug("Thread '%s' terminated.", name)

    # ========== #

    def notify_time(self) -> None:
        st = ubase.uts(datetime.datetime.now(), conf.DT_FORM_STD_LONG)
        self.sb.SetStatusText(st, 2)

    def get_cur_work_dir(self) -> str:
        return conf.opt["lastDir"]

    def set_progress(
        self, curval: int = 0, maxval: int = 0, reset: bool = False
    ) -> None:
        """Set up, advance or hide the progress gauge in the status bar."""
        if maxval:
            self.progressbar.reset(maxval)
            self.g1.Show()
            self.g1.Refresh()
        elif reset:
            self.g1.Hide()
        else:
            self.progressbar.set(curval)

    def build_lmm_import_submenu(self) -> wx.Menu:
        """Return the epub import menu with one item per language."""
        submenu = wx.Menu()

        item = wx.MenuItem(submenu, -1, _("Auto detect language..."))
        submenu.Append(item)
        self.Bind(wx.EVT_MENU, self.import_lm_meetings, item)

        submenu.AppendSeparator()
        tparser = [
            (i18n.get_lang_name(p), p) for p in epubparser.SUPPORTED_LANGUAGES
        ]
        for n, p in sorted(tparser, key=lambda x: x[0]):
            item = wx.MenuItem(submenu, -1, f"{n}...")
            submenu.Append(item)
            self.Bind(
                wx.EVT_MENU, ablib.etc.rfunc(self.import_lm_meetings, p), item
            )

        return submenu

    def create_backup(self, fpath: str) -> None:
        """Copy ``fpath`` into each backup directory, keeping the newest ones.

        No copy is made if the newest backup has the same modification time.
        """
        if not conf.opt["backup/dirs"]:
            return
        try:
            backupdirs = []
            for backupdir in conf.opt["backup/dirs"]:
                if not backupdir or backupdir.startswith("#"):
                    continue
                backupdir = ubase.get_abs_dir(
                    backupdir, cwd=conf.CONFIGDIR_USER
                )
                if Path(fpath.lower()).is_relative_to(backupdir.lower()):
                    return  # file is already a backup!
                elif backupdir not in backupdirs:
                    backupdirs.append(backupdir)

            maxnum = conf.opt["backup/maxnum"]
            dtstr = ubase.uts(datetime.datetime.now(), "%Y-%m-%d-%H-%M-%S")
            for backupdir in backupdirs:
                if maxnum and not Path(backupdir).exists():
                    Path(backupdir).mkdir(parents=True)

                if backupdir and Path(backupdir).exists():
                    path = str(Path(fpath).with_suffix(""))
                    base = Path(path).name
                    subdir = re.sub(r"[\\/:]+", "-", path)
                    name = f"{base}_{dtstr}.backup.tmo"

                    # Ensure the backup path is no longer than 260 chars
                    max_subdir_len = 260 - len(backupdir) - len(name) - 2
                    subdir = ablib.ospath.trimname(
                        subdir, max_subdir_len, side="C"
                    )

                    # Extend backup dir with subdir and create it
                    backupdir = str(Path(backupdir, subdir))
                    if maxnum and not Path(backupdir).exists():
                        Path(backupdir).mkdir(parents=True)

                    # Check if the last file would change; skip hidden files
                    # like glob.glob did
                    backups = [
                        str(p)
                        for p in Path(backupdir).glob("*.backup.tmo")
                        if not p.name.startswith(".")
                    ]
                    backups = sorted(
                        backups, key=lambda x: Path(x).stat().st_mtime
                    )

                    if maxnum and (
                        not backups
                        or int(Path(fpath).stat().st_mtime)
                        != int(Path(backups[-1]).stat().st_mtime)
                    ):
                        backupfname = str(Path(backupdir, name))
                        shutil.copy2(fpath, backupfname)
                        backups.append(backupfname)

                    # Delete existing files until max num; start by the oldest
                    while backups and len(backups) > maxnum:
                        ubase.remove_path(backups.pop(0))

        except OSError as err:
            msgdlg = wx.MessageDialog(
                self,
                _("Backup creation error:") + f"\n{err}",
                _("Backup error"),
                wx.OK | wx.ICON_ERROR,
            )
            msgdlg.ShowModal()

    def show_alloc_filter_dialog(
        self,
        updatefunc: Callable[[], None] | None = None,
        close: bool = False,
    ) -> None:
        """Show the allocation filter dialog, or close it with ``close``."""
        # The dialog is also closed when the project is closed.
        # A destroyed dialog is falsy.
        dlg = self.alloc_filter_dlg
        if dlg or close:
            if dlg and close:
                dlg.Close()
                self.alloc_filter_dlg = None
            return
        dlg = allocfilterdlg.AllocFilterDialog(self, updatefunc=updatefunc)
        self.alloc_filter_dlg = dlg
        dlg.Show()

    def multi_allocate(self, allocators: list[agents.Allocator]) -> None:
        """Allocate ``allocators`` to the selected nodes one after another.

        The allocation dialog steps through the nodes; in auto mode, the
        first student without conflicts is taken.
        """
        sellevels = self.scheduletree.get_selected_levels()
        if not allocators:
            msgdlg = wx.MessageDialog(
                self,
                _("No students in the list!"),
                _("Information"),
                wx.OK | wx.ICON_INFORMATION,
            )
            msgdlg.ShowModal()
            return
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

        def upd_progress(value: int) -> bool:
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
                canceled, _skipped = pdlg.Update(value, msg)
                pdlg.Fit()
                wx.GetApp().Yield()
                return canceled

        modified = False
        go_forward = True
        lpos, apos = 0, 0  # level-pos and allocator-pos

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

        # Retrieve the allocation agents one after another in a cycle.
        end_of_sel = False
        level = sellevels[lpos]
        while True:
            if not end_of_sel and adlg.IsShown():
                adlg.Hide()
            if adlg_return_id == allocdlg.ID_AUTO and not upd_progress(lpos):
                break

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
                dropdata = agents.get_allocator(level.get_data())
                adlg.init_work_mode(dragdata, dropdata)

                isabsent = allocator.s.get_absence(level.get_data().get_dt())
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
            if skip and adlg_return_id in (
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

            if not skip or adlg.IsShown():
                curitem = self.scheduletree.level_to_item(level)
                last_warn_mode = conf.opt["adlg/warnMode"]

                if adlg_return_id != allocdlg.ID_AUTO:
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

                if newnode is not None and not skip:
                    # If the original student wasn't allocated, decrease the
                    # allocator-pos to use the student again in the next
                    # allocation cycle
                    name = allocator.s.name
                    if not (name in newnode.assistants or name == newnode.name):
                        apos -= 1

                    # Similar update concept as in scheduletree.apply_drop_data!
                    self.scheduletree.update_node(newnode, dropdata.n)
                    conf.get_active_project().meetings.update_core_buffers()
                    self.scheduletree.refresh_item(curitem)
                    modified = True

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
                    break  # finish without a message in automatic mode

                adlg.Show()
                if go_forward:
                    msg = _("End of selection reached!")
                else:
                    msg = _("Start of selection reached!")
                msgdlg = wx.MessageDialog(
                    adlg, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
                )
                msgdlg.ShowModal()

        if pdlg:
            pdlg.Destroy()

        adlg.Destroy()
        if modified:
            self.update_main_view(tree=False)
            self.set_modify()
        self.scheduletree.SetFocus()

    # ========== #

    def update_toolbar(self, upd_mgr: bool = True) -> None:
        """Re-layout the toolbar and optionally the docking manager."""
        self.tb1.Freeze()
        self.tb1.Realize()
        self.tb1.Thaw()
        if upd_mgr:
            self.mgr.Update()

    def update_meeting_context(self, sel: str | None = None) -> None:
        """Fill the meeting context box with the meeting types."""
        defaults = conf.MEETING_TYPES
        self.mtypes = [0, *sorted(defaults)]
        self.mtypes.extend(conf.get_active_project().mmodels.get_types())

        items = [str(defaults.get(t, t) or _("All")) for t in self.mtypes]

        # Ensure correct selection
        sel = conf.opt["meetingContext"] if sel is None else sel
        if sel not in items:
            sel = _("All")
        conf.opt["meetingContext"] = sel

        bmp = imglib.bundle(r"mnode")
        ubase.set_combo_box_items(self.cmb1, items, sel, bmp=bmp)

    def update_schedule_tree(self) -> None:
        """Rebuild the tree with the year and meeting context."""
        meeting_types = []
        try:
            meeting_typ = self.mtypes[self.cmb1.GetSelection()]
            if meeting_typ:
                meeting_types.append(meeting_typ)
        except IndexError:
            pass
        self.schedulepanel.update_tree(self.cur_year, meeting_types)

    def update_allocation_list(self) -> None:
        """Rebuild the student list and its caption with the filters."""
        self.allocationpanel.update_list()

        # Update caption afterwards; because of correct indication of
        # student number
        num = self.allocationlist.GetItemCount()
        scope = conf.opt["alist/studentScope"]
        gender = conf.opt["alist/gender"]
        log_op = conf.opt["alist/sgroupsLogicOp"]
        op_sep = " {} ".format((log_op and _("and")) or _("or"))
        sel_sgroups = conf.opt["alist/sgroupsSel"]
        std_sgroups = conf.STUDENT_GROUPS
        sgroups = {g for g, v in sel_sgroups.items() if v}
        if scope == 1:
            scope_str = ", {}".format(_("intern"))
        elif scope == 2:
            scope_str = ", {}".format(_("extern"))
        else:
            scope_str = ""

        if conf.p:
            # Remove potentially obsolete sgroups; clear up
            categories = conf.get_active_project().properties["categories"]
            sgroups.intersection_update(categories.get_active_sgroups())

        if sgroups:
            sgroupnames = []
            for g in sgroups:
                gname = std_sgroups.get(g, g)
                if sel_sgroups[g] == 2:
                    gname = f"!{gname}!"
                sgroupnames.append(f"'{gname}'")
            sgroupstr = op_sep.join(sgroupnames)
        else:
            sgroupstr = _("All groups")

        caption = _("Students")
        if gender == 1:
            caption = _("Male students")
        elif gender == 2:
            caption = _("Female students")
        caption += f"{scope_str} [{num}, {sgroupstr}]"

        self.mgr.GetPane(self.allocationpanel).Caption(caption)

    def update_node_list(self) -> None:
        """Show the nodes of the selected student or node name."""
        name: units.Name = ("", "")
        node = None

        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                data = self.allocationlist.get_data_from_index(item)
                name = data.s.name

        # Get name from schedule tree selection, if the above fails
        if not max(name):
            node = self.scheduletree.get_selected_level_data()
            if node:
                name = node.name

        # Fill nodelist with nodes to name, if there is one, otherwise fill it
        # with all selected nodes.
        if max(name):
            nodeset = set(
                conf.get_active_project().meetings.get_nodes2name(name)
            )
            nodeset.update(
                conf.get_active_project().meetings.get_nodes2assistant(name)
            )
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

        self.nodelist.update_list(nodeset)
        self.mgr.GetPane(self.nodelist).Caption(caption)

    def update_details(self) -> None:
        """Show the details of the current selection."""
        if not self.mgr.GetPane(self.detailswin).IsShown():
            return

        combi = None
        from_alist = False

        if self.globsel.get("alist") is not None:
            item = self.allocationlist.GetFirstSelected()
            if item != -1:
                from_alist = True
                allocator = self.allocationlist.get_data_from_index(item)
                combi = agents.Combi(allocator.s, allocator.n)

        elif self.globsel.get("nlist") is not None:
            item = self.nodelist.GetFirstSelected()
            if item != -1:
                combi = self.nodelist.get_data_from_index(item).get_as_combi()

        # Get data from schedule tree selection, if the above fails
        if combi is None:
            node = self.scheduletree.get_selected_level_data()
            if node:
                combi = node.get_as_combi()

        if combi:
            mapping = combi.get_unique_attr(True)
            if from_alist:
                msg = templating.render_scheme(
                    "details_student.html.jinja", **mapping
                )
                values = [combi.s.get_name_str(), combi.s.get_mode_str()]
                title = " – ".join(values)
            else:
                msg = templating.render_scheme(
                    "details_node.html.jinja", **mapping
                )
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

        self.detailswin.set_page(msg)
        self.mgr.GetPane(self.detailswin).Caption(caption)

    def update_main_view(
        self,
        tree: bool = True,
        alist: bool = True,
        nlist: bool = True,
        details: bool = True,
        tree_only_refresh: bool = False,
    ) -> None:
        """Update the chosen views of the main window.

        With ``tree_only_refresh``, the tree is refreshed and keeps its items.
        """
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

    def show_main_view(self) -> None:
        """Show the views in the saved layout."""
        # First reset to empty
        self.mgr.LoadPerspective(self.perspectives[0], False)
        self.mgr.LoadPerspective(conf.opt["perspective"][1], False)
        if not self.mgr.GetPane(self.schedulepanel).IsShown():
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

    def hide_main_view(self) -> None:
        """Hide the views and disable the project commands."""
        if self.mgr.GetPane(self.schedulepanel).IsShown():
            conf.opt["perspective"][1] = self.mgr.SavePerspective()
            self.mgr.LoadPerspective(self.perspectives[0])
        self.reset_menu_and_toolbar_states(False)

    def reset_menu_and_toolbar_states(self, state: bool) -> None:
        """Enable or disable the project commands."""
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

    def reset_main_view_pane_icons(self) -> None:
        """Set the icons of the panes."""
        self.mgr.GetPane(self.schedulepanel).Icon(imglib.bundle(r"mnode"))
        self.mgr.GetPane(self.allocationpanel).Icon(
            imglib.bundle(r"group-male_female")
        )
        self.mgr.GetPane(self.nodelist).Icon(imglib.bundle(r"jnode-std"))

    def reset_main_view_pane_captions(
        self,
        tree: bool = True,
        alist: bool = True,
        nlist: bool = True,
        details: bool = True,
    ) -> None:
        """Reset the captions of the chosen panes."""
        # Allocation panel
        if alist:
            caption = _("Students")
            self.mgr.GetPane(self.allocationpanel).Caption(caption)

        # Schedule panel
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

    def reset_match_num_label(self, label: str = "") -> None:
        """Show ``label`` as the search match count."""
        self.match_num_label.SetLabel(label)
        min_size = (self.tb1.GetTextExtent(label)[0], -1)
        self.match_num_label.SetMinSize(min_size)
        self.update_toolbar()

    def reset_global_selection_buffer(self) -> None:
        self.globsel = {}

    def set_modify(self, state: bool = True) -> None:
        """Set the modified state; saving is enabled only if allowed."""
        self.is_modify = state
        fname = conf.get_active_project().fname if conf.p else None
        if (not fname or ubase.is_cloud_dir(fname)) and (
            self.permissions.in_progress or not self.permissions.write
        ):
            state = False
        for item in self.tbar_items["save"]:
            self.tb1.EnableTool(item, state)
        for item in self.menu_items["save"]:
            item.Enable(state)
        self.update_toolbar()

    def open_project_direct(self, path: str) -> None:
        """Open the project at ``path`` and show its current year."""
        path = ubase.get_abs_dir(path)
        if not Path(path).exists():
            return

        self.show_main_view()
        conf.opt["lastDir"] = str(Path(path).parent)
        self.SetTitle(f"{self.win_title} [{path}]")

        self.Enable(False)
        try:
            self.create_backup(path)  # Create a backup, if necessary
            conf.set_activ_project(project.Project(path, True))
            if not conf.get_active_project().open():
                self.flush_project()
                return
            conf.get_active_project().set_progress_func(self.set_progress)
            self.set_progress(maxval=conf.get_active_project().get_elem_num())
            if not conf.get_active_project().read():
                self.flush_project()
                return
        finally:
            self.set_progress(reset=True)
            self.Enable(True)

        # Reset current year here, then tree is always updated in the next
        # steps
        self.cur_year = None

        self.update_meeting_context()

        today = datetime.datetime.today()
        self.schedulepanel.reset_copy_buffer()
        if conf.opt["general/go2curWeekAtOpen"]:
            self.goto_nearest_meeting(today)
        else:
            self.goto_first_meeting_of_year(today.year)

        # (re)starts thread
        self.start_threads()

        if conf.opt[
            "props/showNotesAtOpen"
        ] and conf.get_active_project().properties.get("notes", ""):
            wx.CallAfter(self.edit_properties, None, 3)

    def save_project_at_closing(self) -> bool:
        """Ask to save a modified project; return `False` if cancelled."""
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

    def flush_project(self) -> bool:
        """Stop the threads and clear the views of the closed project."""
        self.terminate_threads()

        self.show_alloc_filter_dialog(close=True)

        self.reset_global_selection_buffer()

        # Reset meeting context in toolbar.
        self.mtypes.clear()
        self.cmb1.Clear()

        self.searchc1.ChangeValue("")
        self.reset_match_num_label()

        self.tb1.SetToolBitmap(
            self.tbar_items["notify"][0], imglib.bundle(r"notify")
        )

        conf.set_activ_project(project.Project(None, True))
        conf.get_active_project().open()
        self.update_main_view()
        conf.set_activ_project(None)

        self.permissions.update(False, in_progress=True)
        self.set_modify(False)
        self.hide_main_view()
        self.SetTitle(self.win_title)
        return True

    def goto_first_meeting_of_year(self, year: int) -> None:
        """Show ``year`` and select its first meeting."""
        if not conf.p:
            return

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
                if level.get_data().get_dt().year == year:
                    selitem = item
                    break

        self.scheduletree.Freeze()
        if selitem:
            self.scheduletree.ensure_visible_at_display_line(selitem)
            self.scheduletree.select_single(selitem)
        else:
            self.scheduletree.select_single(self.scheduletree.get_first_item())
        self.scheduletree.Thaw()
        self.scheduletree.SetFocus()

    def goto_nearest_meeting(self, today: datetime.datetime) -> None:
        """Select the meeting in ``today``'s week, preferably a later one."""
        if not conf.p:
            return

        year = today.year
        if self.cur_year != year or self.searchc1.GetValue():
            if self.cur_year != year:
                self.cur_year = year
                self.sc1.SetValue(year)
            self.searchc1.ChangeValue("")
            self.update_main_view()

        start = ubase.conv_dt(today - datetime.timedelta(today.weekday()))
        end = ubase.conv_dt(start + datetime.timedelta(6), 23, 59, 59)

        # Detect the nearest date to today (if possible in future)
        selitem = None
        for item, level in self.scheduletree.iter_children():
            meeting_dt = level.get_data().get_dt()
            if meeting_dt >= start and meeting_dt <= end:
                selitem = item
                if meeting_dt >= today:
                    break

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

    def update_search_menu(self, popupmenu: wx.Menu) -> None:
        """Fill the search options menu."""
        call = ablib.etc.rfunc

        def setmode(evt: wx.CommandEvent, mode: int) -> None:
            conf.opt["tree/searchOpt"]["mode"] = mode
            self.searchc1.SetDescriptiveText(conf.MW_SEARCH_MODES[mode])
            if self.searchc1.GetValue():
                self.search_in_schedule()

        def setoption(evt: wx.CommandEvent, opt: str) -> None:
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

    def search_in_schedule(self, direction: int = 0, default: str = "") -> None:
        """Search the tree for the search text, or ``default`` if it is empty.

        ``direction`` 0 marks all matches, 1 goes to the next, -1 to the
        previous one.
        """
        if not conf.p:
            return

        # Check direction: 0=mark all, -1=go back, 1=go ahead
        markall = not direction

        searchmode = conf.opt["tree/searchOpt"]["mode"]
        start_dt, until_end = None, False
        if searchmode == 1:
            start_dt = datetime.datetime.today()
        elif searchmode == 2:
            until_end = True

        # Build search filter function; filters can be separated with "|"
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

        columns = self.search_cols
        if not columns:
            columns = range(self.scheduletree.GetColumnCount())

        # Find all matching items
        area1, area2 = [], []  # 1 => before curitem, 2 => from curitem
        searchbuf = area1
        for item, level in self.scheduletree.iter_tree():
            if start_dt:
                meeting_dt = level.get_data().get_dt()
                if meeting_dt < start_dt:
                    continue
            if item == curitem:
                searchbuf = area2

            # Combine the values of the selected columns, separated by one
            # blank, to a single search value.
            value = " ".join(
                self.scheduletree.dvmodel.get_str_value(item, col)
                for col in columns
            )
            match = regex.match(value)
            if (match and not inverse) or (not match and inverse):
                searchbuf.append(item)

        # Limit search buffer according to the searchmode
        if until_end:
            searchbuf = area2
            if not markall:
                if direction == -1:
                    curitem = None
                elif curitem in searchbuf and curselnum <= 1:
                    searchbuf.pop(0)
        else:
            searchbuf = area1 + area2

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

        labelform = ngettext(
            "[{num} match, {mode}]", "[{num} matches, {mode}]", total
        )
        modes = [_("in all"), _("in open"), _("until end")]
        if selpos is None:
            label = labelform.format(num=total, mode=modes[searchmode])
        else:
            label = labelform.format(
                num=f"{selpos}|{total}", mode=modes[searchmode]
            )

        self.reset_match_num_label(label)

    def get_pending_notify_nodes(self) -> list[units.Node]:
        """Return the nodes whose notification is due and not sent yet."""
        if conf.p:
            mindt = datetime.datetime.today()
            maxdt = mindt + datetime.timedelta(conf.opt["email/period"])
            pending_nodes = []
            for node in conf.get_active_project().meetings.get_nodes2period(
                mindt, maxdt
            ):
                mailto = units.get_student2node(node).mailto
                if (
                    not mailto
                    or node.is_dt_in_past()
                    or node.is_notified_in_period(conf.opt["email/period"])
                ):
                    continue
                pending_nodes.append(node)
            return pending_nodes
        return []

    def notify_automatic(
        self, bmp_red: wx.BitmapBundle, bmp_green: wx.BitmapBundle
    ) -> None:
        """Let the notify tool blink while notifications are pending.

        Runs in its own thread; the bitmaps are loaded outside.
        """
        thread = cast("asynchro.MonitorThread", threading.current_thread())
        bitmaps = [bmp_red, bmp_green]
        item = self.tbar_items["notify"][0]

        # Signalling function; runs in the main thread by wx.CallAfter
        def do_signal(bmp_num: int) -> None:
            if self.tb1.GetToolEnabled(item):
                self.tb1.SetToolBitmap(item, bitmaps[bmp_num])
                self.RefreshRect(self.tb1.GetToolRect(item))

        try:
            thread.wait(1)
            while not thread.terminated:
                # Signalling pending nodes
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

        # Thread boundary: log any error, keep the app alive.
        except Exception:
            logger.exception("NotifyAutomaticError")

    def cloud_checker(
        self,
        bmp_on: wx.BitmapBundle,
        bmp_off: wx.BitmapBundle,
        bmp_refresh: wx.BitmapBundle,
    ) -> None:
        """Check the write permission of a project in a cloud folder.

        Runs in its own thread; the bitmaps are loaded outside.
        """
        thread = cast("asynchro.MonitorThread", threading.current_thread())
        bitmaps = [bmp_on, bmp_off, bmp_refresh]
        item = self.tbar_items["user"][1]
        check_interval = 20

        def change_bmp(bmp_num: int) -> None:
            if self.tb1.GetToolEnabled(item):
                self.tb1.SetToolBitmap(item, bitmaps[bmp_num])
                self.set_modify(self.is_modify)

        # Message dialog
        def show_read_only_msg() -> None:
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

                fname = conf.get_active_project().fname
                if not fname:
                    self.permissions.update(
                        True,
                        _("The TMO-Project has not yet been saved."),
                        in_progress=True,
                    )
                    wx.CallAfter(change_bmp, 0)
                    continue

                if not conf.opt["general/cloudCheck"]:
                    conf.get_active_project().unlock()
                    self.permissions.update(
                        True,
                        _(
                            "The checking of write permissions in cloud "
                            "folders\nis disabled in the settings."
                        ),
                        in_progress=True,
                    )
                    wx.CallAfter(change_bmp, 0)
                    continue

                if not ubase.is_cloud_dir(fname):
                    conf.get_active_project().unlock()
                    self.permissions.update(
                        True,
                        _(
                            "The checking of write permissions in cloud "
                            "folders\nis not active on this TMO-Project path."
                        ),
                        in_progress=True,
                    )
                    wx.CallAfter(change_bmp, 0)
                    continue

                cloud_app = ubase.get_cloud_dir_match(fname)[1]
                if cloud_app and not ubase.is_cloud_app_running(cloud_app):
                    conf.get_active_project().unlock()
                    self.permissions.update(
                        False,
                        _(
                            "No running process does match the filter "
                            "'{cloud_app}'.\n"
                            "Please check if the cloud application is running."
                        ).format(cloud_app=cloud_app),
                    )
                    wx.CallAfter(change_bmp, 1)
                    wx.CallAfter(show_read_only_msg)
                    continue

                if not ubase.is_cloud_accessible(fname):
                    if not conf.p or not conf.opt["general/cloudCheck"]:
                        # If project was closed or cloud check was disabled in
                        # the meantime!
                        thread.release()  # Do not block next call of '.wait()'
                        continue
                    conf.get_active_project().unlock()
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

                # Final check if somebody else has opened the project
                conf.get_active_project().lock(upd_mode=1)
                if not thread.wait(timeout=check_interval):
                    info = conf.get_active_project().get_access_info(
                        exclude_self=True
                    )
                    if info:
                        conf.get_active_project().unlock()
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

        # Thread boundary: log any error, keep the app alive.
        except Exception:
            logger.exception("CloudCheckerError")

    def restart(self) -> None:
        """Close the application and restart it.

        See :mod:`tmorganizer.launcher`.
        """
        self.close_window(None, restart=True)


# ============================================================================ #
# Application


class BaseApp(wx.App):
    """The application; it allows only one running instance."""

    @override
    def OnInit(self) -> bool:
        """Override the original wx method."""
        # Piping logging messages
        wx.Log.SetActiveTarget(wx.LogStderr())

        # Set the theme. This must be done before the first window is created.
        name = conf.opt["display/theme"]
        self.SetAppearance(theme.THEMES.get(name, theme.THEMES["system"]))

        # App naming
        appid = "{}-{}".format(PKG_INFO["name"], wx.GetUserId())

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

    @override
    def OnExit(self) -> int:
        """Override the original wx method."""
        # Ensure to remove the related file of the instance checker
        del self.instance
        return super().OnExit()

    @override
    def InitLocale(self) -> None:
        """Override the original wx method."""
        super().InitLocale()
        language = conf.transl.language
        if i18n.has_system_locale(language):
            self.locale = conf.transl.init_wx_locale()
            return
        logger.warning("The system locale for '%s' isn't installed.", language)
        # Still loads the translations of wx; hide its error dialog
        no_log = wx.LogNull()
        self.locale = conf.transl.init_wx_locale()
        del no_log
