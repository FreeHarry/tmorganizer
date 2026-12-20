# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""A window to list, edit, remove and print all nodes of a project."""

from __future__ import annotations

import datetime
import re
from typing import TYPE_CHECKING

import ablib.etc
import ablib.lrtscheduler
import ablib.ui.msgdialog
import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, imglib, mailing, printing, ui
from tmorganizer.core import units
from tmorganizer.ui import nodelist, searchctrl
from tmorganizer.ui.dialogs import checkdlg, nodeeditdlg
from tmorganizer.ui.manager import studentmanager
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Callable

    from tmorganizer.core.units import Node
    from tmorganizer.ui.mainwin import BaseFrame

# Temporary buffer for last column and filer settings
_column_width = []
_filter_cols = []

# The possible filter mode
FILTER_MODES = {
    0: _("All"),
    1: _("All open"),
    1.1: None,  # Separator
    2: _("Past week"),
    3: _("Current week"),
    4: _("Next week"),
    5: _("Current 3-week range"),
    5.1: None,  # Separator
    6: _("Past year"),
    7: _("Current year"),
    8: _("Next year"),
    9: _("Current 3-year range"),
}


class NodeManager(wx.Dialog):
    def __init__(
        self, parent: BaseFrame | wx.Frame, title: str = _("Manage assignments")
    ) -> None:
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            dlu(parent, (400, 210)),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        # Variables
        self.parent = parent
        self.stdtitle = title
        self.filter_cols = _filter_cols
        self.mtypes: list[int | str] = []

        self.is_modify = False

        # Create LRT-Scheduler
        self.lrt_scheduler = ablib.lrtscheduler.LrtScheduler()

        # Build widgets
        self.tb1 = wx.ToolBar(
            self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER | wx.TB_HORZ_TEXT
        )

        # Meeting context selection
        self.cmb1 = wx.ComboBox(self.tb1, -1, "", style=wx.CB_READONLY)
        self.cmb1.SetToolTip(_("Meeting context"))
        self.cmb1.SetValue("")
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.meeting_sel_changed)
        self.cmb1.SetSize((self.cmb1.GetTextExtent("0" * 40).x, -1))
        self.update_meeting_context()
        item = self.tb1.AddControl(self.cmb1)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"sel-columns")
        item = self.tb1.AddTool(-1, "", bmp, _("Choose filter columns"))
        self.Bind(wx.EVT_TOOL, self.set_filter_columns, item)
        self.choose_filter_cols_item = item

        self.tb1.Realize()

        self.searchc1 = searchctrl.SearchCtrl(self)
        self.searchc1.SetMenu(wx.Menu())
        self.searchc1.init_search_menu(self.update_filter_menu)
        self.searchc1.Bind(wx.EVT_TEXT, self.search)

        self.nodelist = nodelist.NodeList(self)
        self.nodelist.Bind(wx.EVT_RIGHT_DOWN, self.popup_node_list)
        self.nodelist.Bind(
            wx.EVT_LIST_ITEM_RIGHT_CLICK, self.popup_node_list_item
        )
        self.nodelist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_nodes)
        self.nodelist.Bind(wx.EVT_KEY_DOWN, self.key_node_list)
        self.nodelist.Bind(wx.EVT_LIST_CACHE_HINT, self.cache_changed)

        # Bind LRT-Scheduler (see baselist.BaseList for details)
        self.nodelist.lrt_scheduler = self.lrt_scheduler

        self.st2 = wx.StaticText(self, -1, "", style=wx.ST_NO_AUTORESIZE)
        self.b1 = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b1)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.tb1, 0, wx.EXPAND | wx.LEFT, 0)
        sizer.Add(self.searchc1, 1, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st2, 1, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        sizer2.Add(self.b1, 0, wx.EXPAND | wx.ALL, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(self.nodelist, 1, wx.EXPAND | wx.RIGHT | wx.LEFT, 2)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        self.Bind(wx.EVT_CLOSE, self.close_window)

        self.SetAutoLayout(True)
        self.SetSizer(sizer3)
        # The best size of nodelist is its whole content; so define the minimum
        self.nodelist.SetMinSize(dlu(self, (200, 85)))
        self.SetMinSize(sizer3.ComputeFittingWindowSize(self))
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Set last label widths
        for col, width in enumerate(_column_width):
            self.nodelist.SetColumnWidth(col, width)

        # Additional events
        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

        # Initialize search column state
        self.set_filter_columns(None, init=True)

        # Set start view
        self.set_filter_func_id(None, conf.opt["nlist/searchOpt"]["mode"])
        self.searchc1.SetFocus()

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        key = evt.GetKeyCode()
        if key == wx.WXK_F7:
            self.searchc1.SetFocus()
            self.searchc1.SetInsertionPointEnd()
        elif key == wx.WXK_F5:
            self.update_list()
        evt.Skip()

    def key_node_list(self, evt: wx.KeyEvent) -> None:
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_nodes(None)
        elif key == wx.WXK_F2:
            self.edit_nodes(None)
        evt.Skip()

    def meeting_sel_changed(self, evt: wx.CommandEvent) -> None:
        conf.opt["nlist/meetingContext"] = evt.GetString()
        self.update_list()
        evt.Skip()

    def set_filter_columns(
        self, evt: wx.CommandEvent | None, init: bool = False
    ) -> None:
        choices = [c.label for c in self.nodelist.columns]
        if not init:
            dlg = checkdlg.CheckDialog(self, _("Columns"), choices)
            dlg.set_selection(self.filter_cols)
            if dlg.ShowModal() != wx.ID_OK:
                return

            sel = dlg.get_selection()
            dlg.Destroy()
            if sel == self.filter_cols:
                return
            self.filter_cols.clear()
            if len(sel) < len(choices):
                self.filter_cols.extend(sel)

        # Reset button label
        label = ""
        if self.filter_cols:
            label = f"'{choices[self.filter_cols[0]]}'"
            if len(self.filter_cols) > 1:
                label += f" + {len(self.filter_cols) - 1} ..."
        self.choose_filter_cols_item.SetLabel(label)
        self.tb1.Realize()
        self.Layout()

        # Update list
        if not init:
            self.update_list()

    def update_meeting_context(self, sel: str | None = None) -> None:
        defaults = conf.MEETING_TYPES
        self.mtypes = [0, *sorted(defaults)]
        self.mtypes.extend(sorted(conf.get_active_project().mmodels.models))

        # Build item list
        items = [defaults.get(t, t) or _("All") for t in self.mtypes]

        # Ensure correct selection
        sel = conf.opt["nlist/meetingContext"] if sel is None else sel
        if sel not in items:
            sel = _("All")
        conf.opt["nlist/meetingContext"] = sel

        # Set combobox items
        bmp = imglib.bundle(r"mnode")
        ubase.set_combo_box_items(self.cmb1, items, sel, bmp=bmp)

    # ========== #

    def popup_node_list(self, evt: wx.MouseEvent) -> None:
        pos = evt.GetPosition()
        sel = self.nodelist.select_item_from_point(pos, on_item_label=True)
        if sel:
            evt.Skip()
        else:
            popupmenu = wx.Menu()
            submenu = wx.Menu()
            self.print_submenu(submenu)
            item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
            popupmenu.Append(item)

            self.nodelist.PopupMenu(popupmenu, pos)
            popupmenu.Destroy()
            self.Update()

    def popup_node_list_item(self, evt: wx.ListEvent) -> None:
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit") + "\tF2")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.edit_nodes, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Clear/Delete") + "\tDel")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.delete_nodes, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Name in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.show_names_in_student_manager, item)

        item = wx.MenuItem(popupmenu, -1, _("Assistant in Student manager"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.show_ass_in_student_manager, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Send e-mail notification"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.send_email_notification, item)

        item = wx.MenuItem(popupmenu, -1, _("Copy assignments to clipboard"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.copy_assignment_to_clp, item)

        popupmenu.AppendSeparator()
        submenu = wx.Menu()
        self.print_submenu(submenu)
        item = wx.MenuItem(popupmenu, -1, _("Print"), subMenu=submenu)
        popupmenu.Append(item)

        self.nodelist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        evt.Skip()

    def print_submenu(self, popupmenu: wx.Menu) -> None:
        item = wx.MenuItem(popupmenu, -1, _("Print...") + "\tCtrl+P")
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.choose_print_template, item)

        item = wx.MenuItem(popupmenu, -1, _("Print range..."))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.print_range, item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Save as XML file..."))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.save_as_xml_file, item)

    # ========== #

    def update_filter_menu(self, popupmenu: wx.Menu) -> None:
        call = ablib.etc.rfunc
        curmode = conf.opt["nlist/searchOpt"]["mode"]

        for mode in FILTER_MODES:
            if isinstance(mode, float):
                popupmenu.AppendSeparator()
                continue
            item = wx.MenuItem(
                popupmenu, -1, FILTER_MODES[mode] or "", kind=wx.ITEM_CHECK
            )
            popupmenu.Append(item)
            self.Bind(wx.EVT_MENU, call(self.set_filter_func_id, mode), item)
            item.Check(curmode == mode)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(
            popupmenu, -1, _("Show empty assignments"), kind=wx.ITEM_CHECK
        )
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.toggle_show_empty_nodes, item)
        item.Check(conf.opt["nlist/searchOpt"]["showempty"])

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Match case"), kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.toggle_match_case, item)
        item.Check(conf.opt["nlist/searchOpt"]["matchcase"])

        item = wx.MenuItem(
            popupmenu, -1, _("Use regular expressions"), kind=wx.ITEM_CHECK
        )
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.toggle_match_re, item)
        item.Check(conf.opt["nlist/searchOpt"]["re"])

        item = wx.MenuItem(popupmenu, -1, _("Inverse"), kind=wx.ITEM_CHECK)
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.toggle_inverse_mode, item)
        item.Check(conf.opt["nlist/searchOpt"]["inverse"])

    # ========== #

    def toggle_show_empty_nodes(self, evt: wx.CommandEvent) -> None:
        conf.opt["nlist/searchOpt"]["showempty"] = evt.IsChecked()
        self.update_title()
        self.update_list()

    def toggle_match_case(self, evt: wx.CommandEvent) -> None:
        conf.opt["nlist/searchOpt"]["matchcase"] = evt.IsChecked()
        self.update_list()

    def toggle_match_re(self, evt: wx.CommandEvent) -> None:
        conf.opt["nlist/searchOpt"]["re"] = evt.IsChecked()
        self.update_list()

    def toggle_inverse_mode(self, evt: wx.CommandEvent) -> None:
        conf.opt["nlist/searchOpt"]["inverse"] = evt.IsChecked()
        self.update_list()

    def get_search_func(
        self, filterstr: str
    ) -> Callable[[str], re.Match[str] | None] | None:
        flags = 0
        if not conf.opt["nlist/searchOpt"]["matchcase"]:
            flags = re.I

        # Build regular expression search filter function
        if conf.opt["nlist/searchOpt"]["re"]:
            try:
                regex = re.compile(filterstr, flags)
            except re.error:
                return None
            return regex.search

        # Build fnmatch-like search filter function; filters can
        # separated with "|"
        if not filterstr:
            return None
        else:
            regex = re.compile(ubase.get_enhanced_findstr(filterstr), flags)
            return regex.match

    # ========== #

    def cache_changed(self, evt: wx.ListEvent) -> None:
        c = self.nodelist.GetItemCount()
        selcount = self.nodelist.GetSelectedItemCount()
        info = ngettext(
            "{selnum} of {maxnum} object selected",
            "{selnum} of {maxnum} objects selected",
            c,
        ).format(selnum=selcount, maxnum=c)
        node = self.nodelist.get_selection_data() if selcount == 1 else None
        if node is not None:
            dtstr = node.get_exact_dt_str(conf.DT_FORM_NODE)
            room = str(node.get_room())
            info += f" »» {dtstr} | {room}"
        self.st2.SetLabel(info)
        evt.Skip()

    # ========== #

    def update_list(
        self, upd_func: Callable[..., object] | None = None, *args: object
    ) -> None:
        if not upd_func:
            upd_func = self.search_to_filter
        self.lrt_scheduler.add_wx(upd_func, *args)

    # ========== #

    def search(self, evt: wx.CommandEvent) -> None:
        self.update_list()
        evt.Skip()

    def update_title(self) -> None:
        subtitle = FILTER_MODES[conf.opt["nlist/searchOpt"]["mode"]] or ""
        if conf.opt["nlist/searchOpt"]["showempty"]:
            subtitle += "; {}".format(_("include empty"))
        else:
            subtitle += "; {}".format(_("exclude empty"))
        self.SetTitle(f"{self.stdtitle} [{subtitle}]")

    def set_filter_func_id(self, evt: wx.Event | None, func_id: int) -> None:
        conf.opt["nlist/searchOpt"]["mode"] = func_id  # save
        self.update_title()
        self.update_list()

    def get_filter_func(self, func_id: int) -> Callable[[Node], bool] | None:
        today = datetime.date.today()
        curweek = today - datetime.timedelta(today.weekday())
        if func_id == 0:
            # Filter all
            return None
        elif func_id == 1:
            # Filter all open
            return lambda node: node.get_dt().date() >= today
        elif func_id == 2:
            # Filter past week
            pastweek = curweek - datetime.timedelta(7)
            return lambda node: node.get_dt(True).date() == pastweek
        elif func_id == 3:
            # Filter current week
            return lambda node: node.get_dt(True).date() == curweek
        elif func_id == 4:
            # Filter next week
            nextweek = curweek + datetime.timedelta(7)
            return lambda node: node.get_dt(True).date() == nextweek
        elif func_id == 5:
            # Filter current 3-week range
            pastweek = curweek - datetime.timedelta(7)
            nextweek = curweek + datetime.timedelta(7)
            weekscope = (pastweek, curweek, nextweek)
            return lambda node: node.get_dt(True).date() in weekscope
        elif func_id == 6:
            # Filter past year
            return lambda node: node.get_dt().year == today.year - 1
        elif func_id == 7:
            # Filter current year
            return lambda node: node.get_dt().year == today.year
        elif func_id == 8:
            # Filter next year
            return lambda node: node.get_dt().year == today.year + 1
        elif func_id == 9:
            # Filter current 3-year range
            yearscope = (today.year - 1, today.year, today.year + 1)
            return lambda node: node.get_dt().year in yearscope
        return None

    def search_to_filter(self) -> None:
        # Get filter string and filter function
        filterstr = self.searchc1.GetValue()
        filter_func = self.get_filter_func(conf.opt["nlist/searchOpt"]["mode"])
        showempty = conf.opt["nlist/searchOpt"]["showempty"]
        try:
            mtyp = self.mtypes[self.cmb1.GetSelection()]
        except IndexError:
            mtyp = 0

        nodes = []
        if not filterstr:
            # Search without filter string
            for node in conf.get_active_project().meetings.sorted(True):
                self.lrt_scheduler.interrupt(wx_yield=True)
                if mtyp and node.get_mtyp() != mtyp:
                    continue
                if (showempty or not node.is_empty()) and (
                    not filter_func or filter_func(node)
                ):
                    nodes.append(node)
        else:
            # Search with filter string
            inverse = conf.opt["nlist/searchOpt"]["inverse"]
            search_func = self.get_search_func(filterstr)
            if search_func:
                # Set search columns
                columns = self.filter_cols
                if not columns:
                    columns = range(self.nodelist.GetColumnCount())

                # Filter
                for node in conf.get_active_project().meetings.sorted(True):
                    self.lrt_scheduler.interrupt(wx_yield=True)
                    if mtyp and node.get_mtyp() != mtyp:
                        continue
                    if (showempty or not node.is_empty()) and (
                        not filter_func or filter_func(node)
                    ):
                        # Combine the values of the selected columns,
                        # separated by one blank, to one single search
                        # value.
                        value = " ".join(
                            self.nodelist.get_item_text_from_data(node, col)
                            for col in columns
                        )
                        match = search_func(value)
                        if (match and not inverse) or (not match and inverse):
                            nodes.append(node)

        self.nodelist.update_list(nodes)

    # ========== #

    def edit_nodes(self, evt: wx.CommandEvent | None) -> None:
        nodes = self.nodelist.get_selections_data()
        if not nodes:
            return

        dlg = nodeeditdlg.NodeEditDialog(self, nodes)
        if dlg.ShowModal() == wx.ID_OK:
            # !nodes are updated inside dialog!
            conf.get_active_project().meetings.update_core_buffers()
            self.nodelist.Refresh()
            self.is_modify = True
        dlg.Destroy()

    def delete_nodes(self, evt: wx.CommandEvent | None) -> None:
        sel = self.nodelist.get_selections_data_tuple()
        if not sel:
            return

        # Show info message
        msg = ngettext(
            "Clear the object?", "Clear {num} objects?", len(sel)
        ).format(num=len(sel))
        msg += "\n" + _("It resets all student dependent attributes.")
        cbox = _("Delete completely")
        msgdlg = ablib.ui.msgdialog.MsgDlg(
            self,
            msg,
            _("Clear/Delete?"),
            checks=[(cbox, False)],
            style=wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        msgdlg.SetMinSize(dlu(self, (175, -1)))
        msgdlg.Fit()
        msgdlg.CenterOnParent()
        if msgdlg.ShowModal() == wx.ID_YES:
            delete_all = msgdlg.get_check_box_state(0)

            # Delete objects completely
            if delete_all:
                # Second user query for safety
                msg = ngettext(
                    "Delete the object completely?",
                    "Delete {num} objects completely?",
                    len(sel),
                ).format(num=len(sel))
                msgdlg = wx.MessageDialog(
                    self,
                    msg,
                    _("Delete completely?"),
                    wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
                )
                if msgdlg.ShowModal() != wx.ID_YES:
                    return

                # Do deleting
                self.nodelist.Freeze()
                while sel:
                    item_id, node = sel.pop(-1)
                    self.nodelist.delete_virtual_item(item_id)
                    if isinstance(node, units.MNode):
                        conf.get_active_project().meetings.delete(node)
                    else:
                        node.parent.delete_child(node)
                self.nodelist.Thaw()
                self.nodelist.Refresh()

                # Update
                conf.get_active_project().meetings.update_core_buffers()
                self.update_list()

            # Clear only
            else:
                # Do clear
                for item_id, node in sel:
                    node.clear()
                    self.nodelist.RefreshItem(item_id)
                # Update
                conf.get_active_project().meetings.update_core_buffers()

            self.is_modify = True

    def send_email_notification(self, evt: wx.CommandEvent | None) -> None:
        nodes = self.nodelist.get_selections_data()
        server = mailing.EmailNotification(self.parent)
        if server.arrange_and_send(nodes, True):
            self.is_modify = True

    def copy_assignment_to_clp(self, evt: wx.CommandEvent | None) -> None:
        nodes = self.nodelist.get_selections_data()
        ubase.set_clipbrd_text("\n".join(n.get_info_str() for n in nodes))

    def show_names_in_student_manager(
        self, evt: wx.CommandEvent | None
    ) -> None:
        names = []
        for node in self.nodelist.get_selections_data():
            if node.has_name():
                names.append(node.get_name_str())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.is_modify = True
            dlg.Destroy()

    def show_ass_in_student_manager(self, evt: wx.CommandEvent | None) -> None:
        names = []
        for node in self.nodelist.get_selections_data():
            if node.assistants:
                names.extend(node.get_assistants_str_list())

        if names:
            dlg = studentmanager.StudentManager(self, names)
            dlg.ShowModal()

            if dlg.is_modify:
                self.is_modify = True
            dlg.Destroy()

    # ========== #

    def choose_print_template(self, evt: wx.CommandEvent | None) -> None:
        nodes = self.nodelist.get_selections_data()
        title = _("Print")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it()

    def print_range(self, evt: wx.CommandEvent | None) -> None:
        nodes = self.nodelist.get_selections_data()
        title = _("Print range")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(whole_weeks=True)

    def save_as_xml_file(self, evt: wx.CommandEvent | None) -> None:
        nodes = self.nodelist.get_selections_data()
        title = _("Save as XML file")
        prtmp = printing.PrintTemplate(self, title, nodes)
        prtmp.print_it(xml_output=True)

    # ========== #

    def close_window(self, evt: wx.Event) -> None:
        # Terminate lrt scheduler
        self.lrt_scheduler.terminate()

        # Save dimension
        conf.opt["dimensions"].save_dim(self)

        # Save last label widths
        _column_width.clear()
        for col in range(self.nodelist.GetColumnCount()):
            _column_width.append(self.nodelist.GetColumnWidth(col))

        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()
