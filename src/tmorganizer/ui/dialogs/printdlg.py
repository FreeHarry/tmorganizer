"""Dialogs to choose a print template, a date range and an output path."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, cast, override

import ablib.ui.console
import ablib.ui.msgdialog
import wx
import wx.adv
from ablib.ui.scaling import dlu
from wx.adv import BitmapComboBox, DatePickerCtrl

from tmorganizer import conf, ui
from tmorganizer.ui import baselist, imglib
from tmorganizer.ui.dialogs import checkdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    import datetime
    from collections.abc import Sequence

    from tmorganizer.core.units import Node

COLUMNS = (
    baselist.Column(
        _("Templates"),
        100,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d[1],
    ),
    baselist.Column(
        _("Output path"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: conf.opt["print/outputPaths"].get(d[0], ""),
    ),
)

# ============================================================================ #
# Selection history


class SelectionHistory:
    """Recently printed assignment types per template and priority."""

    def __init__(
        self, history: dict[str, dict[int, list[list[int | str]]]] | None = None
    ) -> None:
        """Use ``history`` in place, so the option keeps the changes."""
        if history is None:
            history = {}
        self.history = history  # {template: {prio: [[atype, ..], ..]}}
        self.default_prio = 1
        self.clean()

    # ========== #

    def clean(self) -> None:
        """Remove the assignment types no longer in the categories."""
        categories = conf.get_active_project().properties["categories"]
        active_atypes = set(categories.get_active_atypes())
        for template, prios in list(self.history.items()):
            if not template or not Path(template).exists():
                self.history.pop(template, None)
                continue
            for prio, atypes in prios.items():
                clean_atypes = []
                for data in atypes:
                    if set(data).issubset(active_atypes):
                        clean_atypes.append(data)
                prios[prio] = clean_atypes

    def clear(
        self, template: str | None = None, prio: int | None = None
    ) -> None:
        """Clear all, a ``template``'s, or a template's ``prio`` history."""
        if template is None and prio is None:
            self.history.clear()
        elif prio is None:
            self.history.pop(template, None)
        elif template is not None and prio is not None:
            prio_level = self.history.get(template)
            if prio_level:
                atypes_level = prio_level.get(prio)
                if atypes_level:
                    atypes_level.clear()

    def add(self, template: str, prio: int, atypes: list[int | str]) -> None:
        """Set a history item and update the history order."""
        prio_level = self.history.setdefault(template, {})
        atypes_level = prio_level.pop(prio, [[]])
        ubase.update_history(atypes_level, atypes.copy(), 10)
        prio_level[prio] = atypes_level

    def atypes(self, template: str, prio: int) -> list[list[int | str]]:
        """Return all assignment type sets in the history.

        The atypes of ``template`` and ``prio`` come first, then all others.
        """
        prio_level = self.history.setdefault(template, {})
        atypes_level = prio_level.setdefault(prio, [[]])

        atypes = []
        atypes.extend(atypes_level)
        for prios in self.history.values():
            for _subprio, subatypes in prios.items():
                for data in subatypes:
                    if data not in atypes:
                        atypes.append(data)

        return atypes

    def last_prio(self, template: str) -> int:
        """Return the last priority of ``template``, or the default."""
        prio_level = self.history.get(template)
        if prio_level:
            return list(prio_level.keys())[-1]
        return self.default_prio

    def last_atypes(self, template: str, prio: int) -> list[int | str]:
        """Return the last assignment types of ``template`` and ``prio``."""
        prio_level = self.history.get(template)
        if prio_level:
            atypes_level = prio_level.get(prio)
            if atypes_level:
                return atypes_level[0]
        return []


# ============================================================================ #
# Template list


class TemplateListCtrl(baselist.BaseList[tuple[str, str, bool]]):
    """List of print templates; standard ones in their own colour."""

    def __init__(self, parent: ChoiceTemplateDialog) -> None:
        super().__init__(parent, COLUMNS, style=wx.LC_SINGLE_SEL)

        self.set_auto_resize_columns(0)
        self.std_color = wx.Colour(conf.FG_COLOR_STD)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        return imglib.pos(r"stylesheet")

    @override
    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        if data[2]:
            return self.get_item_attr(item, fgcolor=self.std_color)
        else:
            return self.get_item_attr(item, fgcolor=conf.FG_COLOR_DEFAULT)


# ============================================================================ #
# Dialogs


class ChoiceTemplateDialog(wx.Dialog):
    """Dialog to choose a print template and what to print."""

    def __init__(
        self,
        parent: wx.Window,
        title: str,
        templates: list[tuple[str, str, bool]],
    ) -> None:
        """List ``templates``, tuples of (path, name, is standard)."""
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            (400, 380),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.templates = templates  # list like [(path, name, isstd), ..]
        self.sel_history = SelectionHistory(conf.opt["print/selHistory"])

        self.printlist = TemplateListCtrl(self)
        self.Bind(
            wx.EVT_LIST_ITEM_ACTIVATED, self.set_output_path, self.printlist
        )
        self.printlist.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK, self.list_item_popup)
        self.printlist.Bind(wx.EVT_LIST_ITEM_SELECTED, self.list_item_selection)
        self.printlist.Bind(wx.EVT_LIST_CACHE_HINT, self.cache_changed)

        self.cmb1 = BitmapComboBox(
            self, -1, "", size=dlu(self, (75, -1)), style=wx.CB_READONLY
        )
        self.cmb1.Append(_("Meetings"), imglib.bundle(r"tree-sel"))
        self.cmb1.Append(_("Single nodes"), imglib.bundle(r"list-sel"))
        self.cmb1.SetSelection(self.sel_history.default_prio)
        self.cmb1.SetToolTip(_("Selection priority"))
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.combo_box1)

        self.cmb2 = BitmapComboBox(
            self, -1, _("All"), size=dlu(self, (75, -1)), style=wx.CB_READONLY
        )
        self.cmb2.Append("", imglib.bundle(r"atype"))
        self.cmb2.SetSelection(0)
        self.cmb2.SetToolTip(_("Assignment type priority"))
        self.cmb2.Bind(wx.EVT_COMBOBOX, self.combo_box2)

        bmp = imglib.bundle(r"sel-types")
        self.btn1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn1.SetToolTip(_("Narrow down the printed assignment types"))
        self.btn1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.select_atypes, self.btn1)

        bmp = imglib.bundle(r"clear")
        self.btn2 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn2.SetToolTip(_("Clear the selection history"))
        self.btn2.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.clear_selection_history, self.btn2)

        # Cb (options)
        self.cb1 = wx.CheckBox(
            self, -1, _("Ignore foreground and background colours")
        )
        self.cb1.SetValue(conf.opt["print/ignColors"])

        self.cb2 = wx.CheckBox(
            self, -1, _("Open 'Save as' dialog before printing")
        )
        self.cb2.SetValue(conf.opt["print/openSaveDlg"])

        bmp = imglib.bundle(r"options-close")
        self.btn_opt = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn_opt.SetToolTip(_("Show/hide extra options"))
        self.btn_opt.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.show_options, self.btn_opt)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Print"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.cmb1, 0, wx.EXPAND | wx.TOP | wx.RIGHT, 2)
        sizer.Add(self.cmb2, 1, wx.EXPAND | wx.TOP | wx.RIGHT, 2)
        sizer.Add(self.btn1, 0, wx.ALIGN_CENTER_VERTICAL | wx.TOP, 2)
        sizer.Add(self.btn2, 0, wx.ALIGN_CENTER_VERTICAL | wx.TOP, 2)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(self.cb1, 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(self.cb2, 0, wx.EXPAND | wx.ALL, 2)
        sizer2.ShowItems(False)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(
            self.printlist, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 3
        )
        sizer3.Add(sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 3)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 3)

        sizer4 = wx.BoxSizer(wx.HORIZONTAL)
        sizer4.Add(self.btn_opt, 0, wx.LEFT | wx.ALL, 5)
        sizer4.Add(wx.Size(40, -1), 1, wx.EXPAND | wx.ALL, 5)
        sizer4.Add(self.btn_ok, 0, wx.LEFT | wx.ALL, 5)
        sizer4.Add(self.btn_close, 0, wx.LEFT | wx.ALL, 5)

        sizer5 = wx.BoxSizer(wx.VERTICAL)
        sizer5.Add(sizer3, 1, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(sizer4, 0, wx.EXPAND | wx.ALL, 2)

        self.sizer2 = sizer2

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer5)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        wx.CallAfter(self.update_list)

    # ========== #

    def cache_changed(self, evt: wx.ListEvent) -> None:
        """Enable the selection inputs only with a template."""
        selcount = self.printlist.GetSelectedItemCount()
        selstate = bool(selcount)
        if selstate != self.cmb1.IsEnabled():
            for obj in [self.cmb1, self.cmb2, self.btn1]:
                obj.Enable(selstate)
        evt.Skip()

    def list_item_popup(self, evt: wx.ListEvent) -> None:
        """Show the menu of a template."""
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit output path"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, self.set_output_path, item)

        self.printlist.PopupMenu(popupmenu)
        popupmenu.Destroy()
        self.Update()
        evt.Skip()

    def list_item_selection(self, evt: wx.ListEvent) -> None:
        """Restore the last selection of the template."""
        template = self.get_template_path()
        last_prio = self.sel_history.last_prio(template)
        last_atypes = self.sel_history.last_atypes(template, last_prio)

        self.sel_history.add(template, last_prio, last_atypes)
        self.cmb1.SetSelection(last_prio)
        self.build_atype_list()

        evt.Skip()

    def combo_box1(self, evt: wx.CommandEvent) -> None:
        """Switch between meetings and single nodes."""
        template = self.get_template_path()
        cur_prio = evt.GetSelection()
        last_atypes = self.sel_history.last_atypes(template, cur_prio)

        self.sel_history.add(template, cur_prio, last_atypes)
        self.build_atype_list()

        evt.Skip()

    def combo_box2(self, evt: wx.CommandEvent) -> None:
        """Use the chosen assignment types from the history."""
        template = self.get_template_path()
        last_prio = self.sel_history.last_prio(template)
        atypes = self.sel_history.atypes(template, last_prio)
        cur_atypes = atypes[evt.GetSelection()]

        self.sel_history.add(template, last_prio, cur_atypes)
        self.build_atype_list()

        evt.Skip()

    def select_atypes(self, evt: wx.CommandEvent) -> None:
        """Let the user choose the assignment types to print."""
        template = self.get_template_path()
        last_prio = self.sel_history.last_prio(template)
        last_atypes = self.sel_history.last_atypes(template, last_prio)

        self.sel_history.add(template, last_prio, last_atypes)

        btn = cast("wx.Window", evt.GetEventObject())

        categories = conf.get_active_project().properties["categories"]
        active_atypes = list(categories.get_active_atypes())
        active_atypes_str = [
            str(conf.ASSIGNMENT_TYPES.get(t, t)) for t in active_atypes
        ]

        cursel = [i for i, t in enumerate(active_atypes) if t in last_atypes]

        # Define execution function after closing the popup window
        def _endfunc(sel: list[int]) -> None:
            if sel != cursel:
                atypes = [active_atypes[i] for i in sel]
                self.sel_history.add(template, last_prio, atypes)
                self.build_atype_list()

        pos, size = btn.ClientToScreen((0, 0)), btn.GetSize()
        win = checkdlg.CheckPopup(self, active_atypes_str, endfunc=_endfunc)
        win.set_selection(cursel)
        win.Position(pos, (0, size.height))
        win.Popup()

    def clear_selection_history(self, evt: wx.CommandEvent | None) -> None:
        """Clear the selection history after a query."""
        template = self.get_template_path()
        last_prio = self.sel_history.last_prio(template)
        ids = [wx.NewIdRef() for i in range(2)]
        extra_buttons = []
        if template:
            extra_buttons.append((ids[0], _("From current selection")))
        extra_buttons.append((ids[1], _("Complete")))

        msgdlg = ablib.ui.msgdialog.MsgDlg(
            self,
            _("Clear the selection history?"),
            _("Clear?"),
            extra_buttons=extra_buttons,
            style=wx.CENTRE | wx.CANCEL | wx.ICON_INFORMATION,
        )
        msgdlg.set_buttons_style(wx.BU_EXACTFIT)
        msgdlg.SetMinSize(dlu(self, (200, -1)))
        msgdlg.Fit()
        retcode = msgdlg.ShowModal()
        msgdlg.Destroy()

        if retcode not in ids:
            return

        clear_complete = retcode == ids[1]
        if clear_complete:
            self.sel_history.clear()
        else:
            self.sel_history.clear(template, last_prio)
        self.cmb1.SetSelection(self.sel_history.default_prio)
        self.printlist.select_all(False)
        self.build_atype_list()

    def set_output_path(self, evt: wx.CommandEvent | None) -> None:
        """Let the user set the PDF path of the template; empty resets it."""
        item_id = self.printlist.GetFirstSelected()
        templpath, name, _isstd = self.printlist.get_data_from_index(item_id)
        path = conf.opt["print/outputPaths"].get(templpath)
        if not path:
            path = str(Path.home() / (name + ".pdf"))

        dlg = FilePickerDialog(
            self, _("Edit output path"), path, ubase.get_fd_wildcards("PDF")
        )
        if dlg.ShowModal() == wx.ID_OK:
            newpath = dlg.get_path()
            if not newpath:
                conf.opt["print/outputPaths"].pop(templpath, None)
            else:
                conf.opt["print/outputPaths"][templpath] = newpath
            self.printlist.Refresh()
        dlg.Destroy()

    def show_options(self, evt: wx.CommandEvent | None) -> None:
        """Show or hide the print options."""
        state = not self.cb1.IsShown()
        if state:
            self.btn_opt.SetBitmap(imglib.bundle(r"options-open"))
        else:
            self.btn_opt.SetBitmap(imglib.bundle(r"options-close"))
        self.sizer2.ShowItems(state)
        self.Layout()
        self.Refresh()
        self.printlist.SetFocus()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close with OK if a template is selected."""
        templpath = self.get_template_path()
        if templpath:
            self.close_window(evt, wx.ID_OK)
        else:
            msgdlg = wx.MessageDialog(
                self,
                _("You must select a template!"),
                _("Information"),
                wx.OK | wx.ICON_INFORMATION,
            )
            msgdlg.ShowModal()
            msgdlg.Destroy()

    def close_window(
        self,
        evt: wx.Event,
        returnid: int | None = None,
    ) -> None:
        conf.opt["dimensions"].save_dim(self)  # save dimension

        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def update_list(self) -> None:
        """Fill the list with the templates."""
        self.printlist.update_list(self.templates)

    def build_atype_list(self) -> None:
        """Fill the assignment type box from the history."""
        template = self.get_template_path()
        last_prio = self.sel_history.last_prio(template)
        last_atypes = self.sel_history.last_atypes(template, last_prio)
        atypes = self.sel_history.atypes(template, last_prio)
        sel = atypes.index(last_atypes)

        items = []
        for typs in atypes:
            items.append(
                ", ".join(str(conf.ASSIGNMENT_TYPES.get(t, t)) for t in typs)
            )

        self.cmb2.Freeze()
        self.cmb2.Clear()
        for item in items:
            self.cmb2.Append(item, imglib.bundle(r"atype"))
        self.cmb2.Select(sel)
        self.cmb2.Thaw()
        self.printlist.SetFocus()

    # ========== #

    def get_template_path(self) -> str:
        """Return the path of the selected template, or ""."""
        item_id = self.printlist.GetFirstSelected()
        if item_id >= 0:
            return self.printlist.get_data_from_index(item_id)[0]
        return ""

    def get_selection_prio(self) -> int:
        """Return 0 for meetings, 1 for single nodes."""
        template = self.get_template_path()
        return self.sel_history.last_prio(template)

    def get_atypes(self) -> list[int | str]:
        """Return the assignment types to print."""
        template = self.get_template_path()
        last_prio = self.sel_history.last_prio(template)
        return self.sel_history.last_atypes(template, last_prio)

    def is_ignore_fg_bg_colors(self) -> bool:
        """Return `True` to print without colours."""
        return bool(self.cb1.GetValue())

    def is_save_pdf_to_path(self) -> bool:
        """Return `True` to save the PDF to a path."""
        return bool(self.cb2.GetValue())


class ChoiceDatesDialog(wx.Dialog):
    """Dialog to choose the date range to print."""

    def __init__(
        self,
        parent: wx.Window | None,
        printdata: Sequence[Node] | None = None,
    ) -> None:
        """Take the default range from the dates of ``printdata``."""
        if printdata is None:
            printdata = []
        super().__init__(
            parent, -1, title=_("Print range"), style=wx.DEFAULT_DIALOG_STYLE
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.printdata = sorted(printdata, key=lambda o: o.get_dt())

        # Determine low and high date, if there is data
        wxdtlow = wxdthigh = None
        if self.printdata:
            dlow = self.printdata[0].get_dt()
            dhigh = self.printdata[-1].get_dt()
            wxdtlow = ubase.conv_pydt2wxdt(dlow)
            wxdthigh = ubase.conv_pydt2wxdt(dhigh)

        stbox1 = wx.StaticBox(self)

        self.dpc1 = DatePickerCtrl(stbox1, -1, style=wx.adv.DP_DROPDOWN)
        if wxdtlow:
            self.dpc1.SetValue(wxdtlow)

        self.sbmp1 = wx.StaticBitmap(
            stbox1, -1, imglib.bundle(r"arrow-rt-small")
        )

        self.dpc2 = DatePickerCtrl(stbox1, -1, style=wx.adv.DP_DROPDOWN)
        if wxdthigh:
            self.dpc2.SetValue(wxdthigh)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.dpc1, 0, wx.EXPAND | wx.RIGHT, 10)
        sizer.Add(self.sbmp1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        sizer.Add(self.dpc2, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 3)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.btn_ok, 1, wx.EXPAND | wx.ALL, 3)
        sizer3.Add(self.btn_close, 1, wx.EXPAND | wx.ALL, 3)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer2, 1, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer3, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer4)
        self.Layout()

        self.CenterOnParent()

    # ========== #

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt, wx.ID_OK)

    def close_window(
        self,
        evt: wx.Event,
        returnid: int | None = None,
    ) -> None:
        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def get_min_max_date(self) -> tuple[datetime.datetime, datetime.datetime]:
        """Return the start of the first and the end of the last day."""
        wxdt1 = self.dpc1.GetValue()
        date1 = ubase.conv_wxdt2pydt(wxdt1)
        wxdt2 = self.dpc2.GetValue()
        date2 = ubase.conv_wxdt2pydt(wxdt2, 23, 59, 59)
        return date1, date2


class ConsoleDialog(wx.Dialog):
    """Window that shows the converter output.

    It can't be closed while :attr:`busy` is set.
    """

    def __init__(self, parent: wx.Window, title: str) -> None:
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            dlu(parent, (250, 125)),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.busy = False

        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_CHAR_HOOK, self.keystroke_all)

        self.console = ablib.ui.console.Console(self, "")

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.console, 1, wx.EXPAND | wx.ALL, 5)

        self.SetEscapeId(wx.ID_NONE)
        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.SetMinSize(dlu(self, (125, 65)))
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def keystroke_all(self, evt: wx.KeyEvent) -> None:
        """Close with Escape."""
        key = evt.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            self.close_window(None)
        else:
            evt.Skip()

    def close_window(self, evt: wx.Event | None) -> None:
        """Save the size and close, unless busy."""
        if self.busy:
            return
        conf.opt["dimensions"].save_dim(self)
        if self.IsModal():
            self.EndModal(wx.ID_CANCEL)
        else:
            self.Destroy()

    # ========== #

    def fit_window_to_text(self, charlength: int) -> None:
        """Fit the width to ``charlength`` characters."""
        diff = self.GetSize().width - self.console.GetSize().width
        width = self.console.GetTextExtent("W" * charlength)[0]
        w = min(width + diff + self.FromDIP(15), dlu(self, 500))
        h = int(w * 0.6)
        optsize = wx.Size(w, h)
        if self.GetSize() != optsize:
            self.SetSize(optsize)
        self.CenterOnParent()


class FilePickerDialog(wx.Dialog):
    """Dialog to enter or browse for a file path."""

    def __init__(
        self,
        parent: ChoiceTemplateDialog | None,
        title: str,
        path: str = "",
        wildcards: str | None = None,
    ) -> None:
        super().__init__(
            parent, -1, title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.path = path

        # Widgets
        stbox1 = wx.StaticBox(self, -1, "")

        self.st1 = wx.StaticText(stbox1, -1, _("Path:"))
        self.fbrowse1 = wx.FilePickerCtrl(
            stbox1,
            -1,
            self.path,
            wildcard=wildcards or ubase.get_fd_wildcards("ALL"),
            size=dlu(self, (175, -1)),
            style=wx.FLP_USE_TEXTCTRL | wx.FLP_OPEN | wx.FLP_SMALL,
        )
        self.fbrowse1.GetTextCtrl().SetToolTip(
            _("If empty, a temporary path is used")
        )

        # Events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b2)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer.Add(self.fbrowse1, 1, wx.EXPAND)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.b1, 1, wx.EXPAND | wx.ALL, 5)
        sizer2.Add(self.b2, 1, wx.EXPAND | wx.ALL, 5)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 2)
        sizer3.Add(sizer2, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer3)
        self.Layout()

        # Allow resizing only horizontally
        self.SetMaxSize((-1, self.GetSize().height))

    # ========== #

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def get_path(self) -> str:
        """Return the entered path."""
        return self.fbrowse1.GetPath().strip()
