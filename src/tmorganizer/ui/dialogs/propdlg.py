"""The project properties dialog."""

from __future__ import annotations

import copy
import re
from typing import TYPE_CHECKING, cast

import ablib.etc
import wx
from ablib.ui import theme
from ablib.ui.scaling import dlu, fit_notebook_pages
from wx import stc as stc
from wx.adv import BitmapComboBox

from tmorganizer import conf, ui
from tmorganizer.ui import categorylist, imglib
from tmorganizer.ui.dialogs import renamedlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.core.project import Properties
    from tmorganizer.ui.mainwin import BaseFrame

_lastpage = [0]

# ============================================================================ #
# Helpers


def set_stc_linenum_margin_width(
    stc_ctrl: stc.StyledTextCtrl, lines: list[str]
) -> None:
    """Fit the line number margin to the number of ``lines``."""
    pos = len(str(len(lines) + 1)) + 1
    width = stc_ctrl.TextWidth(stc.STC_STYLE_LINENUMBER, "_" * pos)
    stc_ctrl.SetMarginWidth(1, width)


# ============================================================================ #
# Dialog


class PropertiesDialog(wx.Dialog):
    """Dialog to edit the project properties, one page per topic."""

    def __init__(
        self,
        parent: BaseFrame | wx.Frame,
        properties: Properties,
        page: int | None = None,
        title: str = _("Edit project properties"),
        style: int = wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
    ) -> None:
        """Show the given ``page``, or else the last one."""
        super().__init__(parent, -1, title, (-1, -1), (700, 550), style=style)
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.properties = properties
        self.org_properties = copy.deepcopy(properties)
        self.is_modify = False

        # Widgets
        self.nb = wx.Notebook(self, -1, style=wx.NB_MULTILINE)

        self.win1 = General(self.nb, properties)
        self.nb.AddPage(self.win1, _("General"))

        self.win2 = Categories(self.nb, properties)
        self.nb.AddPage(self.win2, _("Categories"))

        self.win3 = Studies(self.nb, properties)
        self.nb.AddPage(self.win3, _("Studies"))

        self.win4 = Topics(self.nb, properties)
        self.nb.AddPage(self.win4, _("Topics"))

        self.win5 = Notes(self.nb, properties)
        self.nb.AddPage(self.win5, _("Notes"))
        self.nb.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self.page_changed)

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b2)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.b1, 1, wx.EXPAND | wx.ALL, 5)
        sizer.Add(self.b2, 1, wx.EXPAND | wx.ALL, 5)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.nb, 1, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        if page is None:
            page = _lastpage[0]
        self.nb.SetSelection(page)
        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        fit_notebook_pages(self, self.nb)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def page_changed(self, evt: wx.BookCtrlEvent) -> None:
        """Focus the text view of the new page."""
        focus = getattr(self.nb.GetCurrentPage(), "focus_text_view", None)
        if callable(focus):
            wx.CallAfter(focus)
        evt.Skip()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Store all pages, note a modification, then close."""
        self.win1.reset_general()
        self.win2.reset_categories()
        self.win3.reset_studies()
        self.win4.reset_topics()
        self.win5.reset_notes()

        if not ubase.is_equal(self.properties, self.org_properties):
            self.is_modify = True

        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        """Remember the page and size; close with OK if modified."""
        _lastpage[0] = self.nb.GetSelection()
        conf.opt["dimensions"].save_dim(self)  # save dimension

        if self.is_modify:
            evt.SetId(wx.ID_OK)  # enforce modify!
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()


# ============================================================================ #
# Pages


class General(wx.Panel):
    """Page for congregation and description."""

    def __init__(self, parent: wx.Notebook, properties: Properties) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        stbox1 = wx.StaticBox(self, -1, _("Congregation"))
        self.tc1 = wx.TextCtrl(
            stbox1,
            -1,
            self.properties.get("congregation", ""),
            size=dlu(self, (150, -1)),
            style=wx.TE_RICH2,
        )

        stbox2 = wx.StaticBox(self, -1, _("Description"))
        self.tc2 = wx.TextCtrl(
            stbox2,
            -1,
            self.properties.get("description", ""),
            size=(-1, -1),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer.Add(self.tc1, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer2.Add(self.tc2, 1, wx.EXPAND | wx.ALL, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.ALL, 5)
        sizer3.Add(sizer2, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer3)

    # ========== #

    def reset_general(self) -> None:
        """Store the page; students of the old congregation move along."""
        congregation_old = self.properties.get("congregation", "")
        congregation_new = self.tc1.GetValue().strip()
        if congregation_new != congregation_old:
            self.properties["congregation"] = congregation_new
            for student in conf.get_active_project().students:
                if student.congregation == congregation_old:
                    student.congregation = congregation_new

        self.properties["description"] = self.tc2.GetValue()


class Categories(wx.Panel):
    """Page for student groups, assignment and assistant types."""

    def __init__(self, parent: wx.Notebook, properties: Properties) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        # The modification queue. It allows handling modifications on the
        # affected objects only if the user applies them when leaving this
        # dialog with 'Ok'.
        self.mod_queue = {0: [], 1: [], 2: []}

        # Widgets
        stbox0 = wx.StaticBox(self)

        self.categorylist = categorylist.CategoryList(stbox0, (380, 200))
        self.categorylist.set_item_state_images(
            [imglib.pos("box-empty"), imglib.pos("box-check")]
        )
        self.categorylist.Bind(
            wx.EVT_LIST_ITEM_ACTIVATED, ablib.etc.ffunc(self.rename_item)
        )

        self.st1 = wx.StaticText(
            stbox0, -1, _("Items in blue colour are standard values!")
        )

        self.tb1 = wx.ToolBar(stbox0, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new item"))
        self.Bind(wx.EVT_TOOL, self.popup_menu, item)

        bmp = imglib.bundle(r"rename")
        item = self.tb1.AddTool(-1, "", bmp, _("Rename item"))
        self.Bind(wx.EVT_TOOL, ablib.etc.ffunc(self.rename_item), item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete items"))
        self.Bind(wx.EVT_TOOL, ablib.etc.ffunc(self.delete_items), item)

        self.tb1.Realize()
        theme.set_bg(self.tb1, "BG_COLOR_WINDOW")

        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.categorylist, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 20)
        sizer2.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer2.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer3 = wx.StaticBoxSizer(stbox0, wx.VERTICAL)
        sizer3.Add(sizer, 1, wx.EXPAND | wx.BOTTOM, 5)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 0)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer4)
        wx.CallAfter(self.update_list)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Delete with Del, rename with F2."""
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_items()
        elif key == wx.WXK_F2:
            self.rename_item()
        else:
            evt.Skip()  # not for handled keys: GTK would send them again

    def popup_menu(self, evt: wx.CommandEvent) -> None:
        """Show the menu to add a category item."""
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Add student group"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(self.add_student_group), item)

        item = wx.MenuItem(popupmenu, -1, _("Add assignment type"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(self.add_assignment_type), item)

        item = wx.MenuItem(popupmenu, -1, _("Add assistant type"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(self.add_assistant_type), item)

        btn = cast("wx.Window", evt.GetEventObject())
        btn.PopupMenu(popupmenu, (0, btn.GetSize().height))
        popupmenu.Destroy()
        self.Update()
        evt.Skip()

    # ========== #

    def update_list(self) -> None:
        """Fill the list with the category items and their states."""
        datalist = []  # a list of instances CategoryData
        item_id_states = []

        sgroups = self.properties["categories"].sgroups
        atypes = self.properties["categories"].atypes
        asstypes = self.properties["categories"].asstypes
        sections = [
            # Category, title, buffer
            (0, _("Student groups"), sgroups),
            (1, _("Assignment types"), atypes),
            (2, _("Assistant types"), asstypes),
        ]

        for category, title, buf in sections:
            data = categorylist.CategoryData(category, 0, title)
            datalist.append(data)

            for value, state in buf.items():
                data = categorylist.CategoryData(category, 1, value)
                datalist.append(data)
                item_id_states.append((len(datalist) - 1, state))

            if category < 2:
                data = categorylist.CategoryData(category, 2, "")
                datalist.append(data)

        self.categorylist.update_list(datalist)
        for item_id, state in item_id_states:
            self.categorylist.set_item_image_state(item_id, state)
        self.categorylist.SetFocus()

    def is_list_name_existing(self, category: int, typ: int, name: str) -> bool:
        """Return `True` and tell the user if ``name`` exists already."""
        names = []
        for _item_id, data in self.categorylist.iter_data():
            if (
                data.category == category
                and data.typ == typ
                and not data.is_std()
            ):
                names.append(data.value)

        if name not in names:
            return False
        msgdlg = wx.MessageDialog(
            self,
            _("The item exists already!"),
            _("Error"),
            wx.OK | wx.ICON_ERROR,
        )
        msgdlg.ShowModal()
        msgdlg.Destroy()
        return True

    # ========== #

    def add_student_group(self) -> None:
        """Let the user add a student group."""
        dlg = renamedlg.NameDialog(self, _("Add student group"))
        if dlg.ShowModal() == wx.ID_OK:
            self.add_item(0, name=dlg.get_value())
        dlg.Destroy()

    def add_assignment_type(self) -> None:
        """Let the user add an assignment type."""
        dlg = renamedlg.NameDialog(self, _("Add assignment type"))
        if dlg.ShowModal() == wx.ID_OK:
            self.add_item(1, name=dlg.get_value())
        dlg.Destroy()

    def add_assistant_type(self) -> None:
        """Let the user add an assistant type."""
        dlg = renamedlg.NameDialog(self, _("Add assistant type"))
        if dlg.ShowModal() == wx.ID_OK:
            self.add_item(2, name=dlg.get_value())
        dlg.Destroy()

    def add_item(self, category: int, typ: int = 1, name: str = "") -> None:
        """Add an active item ``name`` at the end of ``category``."""
        if self.is_list_name_existing(category, typ, name):
            return

        insert_id = 0
        for item_id, data in self.categorylist.iter_data():
            if data.category == category and data.typ == 2:
                insert_id = item_id
                break

        data = categorylist.CategoryData(category, typ, name)
        if insert_id:
            self.categorylist.insert_virtual_item(insert_id, data)
        else:
            self.categorylist.append_virtual_item(data)
            insert_id = self.categorylist.GetItemCount() - 1
        self.categorylist.set_item_image_state(insert_id, 1)
        self.categorylist.Refresh()

    def rename_item(self) -> None:
        """Let the user rename the selected user-defined item."""
        sel = self.categorylist.get_selections_data()
        if len(sel) != 1:
            return

        data = sel[0]
        category = data.category
        if data.typ in (0, 2):
            if category == 0:
                self.add_student_group()
            elif category == 1:
                self.add_assignment_type()
            else:
                self.add_assistant_type()
            return
        elif data.is_std():
            return

        if category == 0:
            title = _("Rename student group")
        elif category == 1:
            title = _("Rename assignment type")
        else:
            title = _("Rename assistant type")

        oldname = str(data.value)
        dlg = renamedlg.NameDialog(self, title, oldname)
        if dlg.ShowModal() == wx.ID_OK:
            newname = dlg.get_value()

            if newname != oldname and not self.is_list_name_existing(
                category, data.typ, newname
            ):
                data.value = newname
                self.categorylist.Refresh()

                self.mod_queue[category].append([oldname, newname])

        dlg.Destroy()

    def delete_items(self) -> None:
        """Delete the selected user-defined items after a query."""
        item_ids = []
        sgroups = set()
        atypes = set()
        asstypes = set()
        for item_id, data in self.categorylist.get_selections_data_tuple():
            if data.typ == 1 and not data.is_std():
                if data.category == 0:
                    sgroups.add(data.value)
                elif data.category == 1:
                    atypes.add(data.value)
                else:
                    asstypes.add(data.value)
                item_ids.append(item_id)

        if not item_ids:
            return

        msg = ngettext("Delete item?", "Delete {num} items?", len(item_ids))
        msgdlg = wx.MessageDialog(
            self,
            msg.format(num=len(item_ids)),
            _("Delete items?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        answer = msgdlg.ShowModal()
        msgdlg.Destroy()
        if answer != wx.ID_YES:
            return

        self.categorylist.Freeze()
        for item_id in sorted(item_ids, reverse=True):
            self.categorylist.delete_virtual_item(item_id)
        self.categorylist.Thaw()
        self.categorylist.Refresh()

        for n, delbuf in enumerate([sgroups, atypes, asstypes]):
            if delbuf:
                self.mod_queue[n].append([delbuf, None])

    def apply_modifications(
        self,
        sgroups: dict[int | str, int],
        atypes: dict[int | str, int],
        asstypes: dict[int | str, int],
    ) -> None:
        """Apply the queued renames and deletions to students and nodes.

        A deletion is skipped for names that exist again by now.
        """
        for oldvalue, newvalue in self.mod_queue[0]:
            if newvalue is None:
                delvalue = oldvalue.difference(sgroups)
                if delvalue:
                    for student in conf.get_active_project().students:
                        student.groups.difference_update(delvalue)
            else:
                for student in conf.get_active_project().students:
                    if oldvalue in student.groups:
                        student.groups.remove(oldvalue)
                        student.groups.add(newvalue)

        for oldvalue, newvalue in self.mod_queue[1]:
            if newvalue is None:
                delvalue = oldvalue.difference(atypes)
                if delvalue:
                    for node in conf.get_active_project().meetings.sorted(True):
                        if node.typ in delvalue:
                            node.typ = 0
                    for node in conf.get_active_project().mmodels.iter_all():
                        if node.typ in delvalue:
                            node.typ = 0
            else:
                for node in conf.get_active_project().meetings.sorted(True):
                    if node.typ == oldvalue:
                        node.typ = newvalue
                for node in conf.get_active_project().mmodels.iter_all():
                    if node.typ == oldvalue:
                        node.typ = newvalue

        for oldvalue, newvalue in self.mod_queue[2]:
            if newvalue is None:
                delvalue = oldvalue.difference(asstypes)
                if delvalue:
                    for node in conf.get_active_project().meetings.sorted(True):
                        for a in node.assistants:
                            if node.assistants[a] in delvalue:
                                node.assistants[a] = 0
                    for node in conf.get_active_project().mmodels.iter_all():
                        for a in node.assistants:
                            if node.assistants[a] in delvalue:
                                node.assistants[a] = 0
            else:
                for node in conf.get_active_project().meetings.sorted(True):
                    for a in node.assistants:
                        if node.assistants[a] == oldvalue:
                            node.assistants[a] = newvalue
                for node in conf.get_active_project().mmodels.iter_all():
                    for a in node.assistants:
                        if node.assistants[a] == oldvalue:
                            node.assistants[a] = newvalue

    def reset_categories(self) -> None:
        """Store the categories and apply renames and deletions."""
        sgroups = {}
        atypes = {}
        asstypes = {}
        for item_id, data in self.categorylist.iter_data():
            if data.typ != 1:
                continue
            if data.category == 0:
                buf = sgroups
            elif data.category == 1:
                buf = atypes
            else:
                buf = asstypes
            state = bool(self.categorylist.get_item_image_state(item_id))
            buf[data.value] = state

        self.properties["categories"].sgroups = sgroups
        self.properties["categories"].atypes = atypes
        self.properties["categories"].asstypes = asstypes
        self.apply_modifications(sgroups, atypes, asstypes)


class Studies(wx.Panel):
    """Page for the studies of each study source."""

    def __init__(self, parent: wx.Notebook, properties: Properties) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        # Working buffers
        self.cursel = 0
        self.active_study_src = conf.opt["props/activeStudySrc"]
        self.studies = copy.deepcopy(self.properties["studies"])

        #
        stbox0 = wx.StaticBox(self)

        self.cmb1 = BitmapComboBox(stbox0, -1, "", style=wx.CB_READONLY)
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.combo_box1)

        self.cb1 = wx.CheckBox(stbox0, -1, _("Active"))
        self.cb1.Bind(wx.EVT_CHECKBOX, self.check_box1)

        self.tview = stc.StyledTextCtrl(stbox0)
        self.tview.SetUseHorizontalScrollBar(False)
        self.tview.SetMarginType(1, stc.STC_MARGIN_NUMBER)
        self.tview.SetFont(ubase.get_font())
        theme.set_stc_colors(self.tview)

        self.st1 = wx.StaticText(stbox0, -1, _("Define one study per line!"))

        self.tb1 = wx.ToolBar(stbox0, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"trim")
        item = self.tb1.AddTool(
            -1, "", bmp, _("Tidy up and trim pasted studies")
        )
        self.Bind(wx.EVT_TOOL, self.trim_studies, item)

        self.tb1.Realize()
        theme.set_bg(self.tb1, "BG_COLOR_WINDOW")

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 5)
        sizer.Add(self.cb1, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 25)
        sizer2.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer3 = wx.StaticBoxSizer(stbox0, wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.BOTTOM, 5)
        sizer3.Add(self.tview, 1, wx.EXPAND | wx.BOTTOM, 5)
        sizer3.Add(sizer2, 0, wx.EXPAND)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer4)

        self.fill_combo_box1()
        self.load_studies(self.cursel)
        wx.CallAfter(self.focus_text_view)

    # ========== #

    def combo_box1(self, evt: wx.CommandEvent) -> None:
        """Show the studies of the chosen source."""
        cursel = self.cursel
        newsel = self.cmb1.GetSelection()
        self.cursel = newsel

        self.save_studies(cursel)
        self.load_studies(newsel)

        study_src = conf.STUDY_SOURCES_LIST[newsel]
        state = bool(self.active_study_src == study_src)
        self.cb1.SetValue(state)

        evt.Skip()

    def check_box1(self, evt: wx.CommandEvent) -> None:
        """Make the shown source the active one, or none."""
        state = (evt.IsChecked() and conf.STUDY_SOURCES_LIST[self.cursel]) or ""
        self.active_study_src = state
        evt.Skip()

    def trim_studies(self, evt: wx.CommandEvent | None) -> None:
        """Drop leading numbering and extra spaces from the studies."""
        lines = []
        for line in self.tview.GetValue().splitlines():
            line = line.strip()
            while line:
                if not line[0].isalpha():
                    line = line[1:]
                else:
                    break
            if line:
                line = re.sub(r"\s+", " ", line)
                lines.append(line)
        self.tview.SetValue("\n".join(lines))

    # ========== #

    def fill_combo_box1(self) -> None:
        """Fill the source box; select the active source."""
        bmp = imglib.bundle("study-src")
        self.cmb1.Freeze()
        self.cmb1.Clear()
        study_sources = conf.STUDY_SOURCES_LIST
        for study_src in study_sources:
            self.cmb1.Append(conf.STUDY_SOURCES[study_src][1], bmp)
        try:
            self.cursel = study_sources.index(self.active_study_src)
            self.cb1.SetValue(True)
        except ValueError:
            self.cursel = 0
        self.cmb1.SetSelection(self.cursel)
        self.cmb1.Thaw()

    def focus_text_view(self) -> None:
        """Focus the text view, but only if it is visible (GTK ignores it)."""
        if self and self.tview.IsShownOnScreen():
            self.tview.SetFocus()

    def load_studies(self, selindex: int) -> None:
        """Show the studies of source ``selindex``."""
        study_src = conf.STUDY_SOURCES_LIST[selindex]
        linebuf = self.studies[study_src]
        self.tview.SetValue("\n".join(linebuf))
        set_stc_linenum_margin_width(self.tview, linebuf)

    def save_studies(self, selindex: int) -> None:
        """Keep the shown studies for source ``selindex``."""
        study_src = conf.STUDY_SOURCES_LIST[selindex]
        linebuf = self.studies[study_src]
        linebuf.clear()
        for line in self.tview.GetValue().splitlines():
            linebuf.append(line)

    def reset_studies(self) -> None:
        """Store the studies and the active source."""
        self.save_studies(self.cursel)
        self.properties["studies"].update(self.studies)
        conf.opt["props/activeStudySrc"] = self.active_study_src


class Topics(wx.Panel):
    """Page for the topic catalogue, one list per category."""

    def __init__(self, parent: wx.Notebook, properties: Properties) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        # Working buffers
        self.cursel = ""
        self.topics = copy.deepcopy(self.properties["topics"])

        #
        stbox0 = wx.StaticBox(self)

        self.cmb1 = BitmapComboBox(stbox0, -1, "", style=wx.CB_READONLY)
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.combo_box1)

        self.tb1 = wx.ToolBar(stbox0, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new category"))
        self.Bind(wx.EVT_TOOL, ablib.etc.ffunc(self.add_category), item)

        bmp = imglib.bundle(r"rename")
        item = self.tb1.AddTool(-1, "", bmp, _("Rename category"))
        self.Bind(wx.EVT_TOOL, ablib.etc.ffunc(self.rename_category), item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete category"))
        self.Bind(wx.EVT_TOOL, ablib.etc.ffunc(self.delete_category), item)

        self.tb1.Realize()
        theme.set_bg(self.tb1, "BG_COLOR_WINDOW")

        self.tview = stc.StyledTextCtrl(stbox0)
        self.tview.SetUseHorizontalScrollBar(False)
        self.tview.SetMarginType(1, stc.STC_MARGIN_NUMBER)
        self.tview.SetFont(ubase.get_font())
        theme.set_stc_colors(self.tview)

        self.st1 = wx.StaticText(stbox0, -1, _("Define one topic per line!"))

        self.tb2 = wx.ToolBar(stbox0, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"trim")
        item = self.tb2.AddTool(
            -1, "", bmp, _("Tidy up and trim pasted topics")
        )
        self.Bind(wx.EVT_TOOL, self.trim_topics, item)

        self.tb2.Realize()
        theme.set_bg(self.tb2, "BG_COLOR_WINDOW")

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 5)
        sizer.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 25)
        sizer2.Add(self.tb2, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer3 = wx.StaticBoxSizer(stbox0, wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.BOTTOM, 5)
        sizer3.Add(self.tview, 1, wx.EXPAND | wx.BOTTOM, 5)
        sizer3.Add(sizer2, 0, wx.EXPAND)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer4)

        self.update_view()
        wx.CallAfter(self.focus_text_view)

    # ========== #

    def combo_box1(self, evt: wx.CommandEvent) -> None:
        """Show the topics of the chosen category."""
        cursel = self.cursel
        newsel = evt.GetString()
        self.cursel = newsel

        self.save_topics(cursel)
        self.load_topics(newsel)

        evt.Skip()

    def trim_topics(self, evt: wx.CommandEvent | None) -> None:
        """Drop leading numbering and extra spaces from the topics."""
        lines = []
        for line in self.tview.GetValue().splitlines():
            line = line.strip()
            if line:
                line = re.sub(r"^[\d\s\.]+", "", line)
                line = re.sub(r"\s+", " ", line)
                lines.append(line)
        self.tview.SetValue("\n".join(lines))

    # ========== #

    def update_view(self, category: str | None = None) -> None:
        """Fill the category box and show ``category`` or the first one."""
        bmp = imglib.bundle("topic-catalog")
        self.cmb1.Freeze()
        self.cmb1.Clear()
        categories = sorted(self.topics.keys())
        for item in categories:
            self.cmb1.Append(item, bmp)
        if categories:
            if category is None or category not in categories:
                category = categories[0]
            self.cursel = category
            self.load_topics(self.cursel)
        else:
            self.cursel = ""
            self.cmb1.Append(self.cursel, bmp)
        self.cmb1.SetStringSelection(self.cursel)
        self.cmb1.Thaw()

    def is_category_existing(self, category: str) -> bool:
        """Return `True` and tell the user if ``category`` exists already."""
        if category not in self.topics:
            return False
        msgdlg = wx.MessageDialog(
            self,
            _("The category exists already!"),
            _("Error"),
            wx.OK | wx.ICON_ERROR,
        )
        msgdlg.ShowModal()
        msgdlg.Destroy()
        return True

    def add_category(self) -> None:
        """Let the user add a category."""
        dlg = renamedlg.NameDialog(self, _("Add new category"))
        dlg.set_allow_empty_value()
        dlg.set_name_collision_func(self.is_category_existing)
        if dlg.ShowModal() == wx.ID_OK:
            newname = dlg.get_value()
            if self.cursel in self.topics or not self.tview.IsEmpty():
                self.save_topics(self.cursel)
            self.topics.setdefault(newname, [])
            self.update_view(newname)
        dlg.Destroy()

    def rename_category(self) -> None:
        """Let the user rename the shown category."""
        oldname = self.cursel
        dlg = renamedlg.NameDialog(self, _("Rename category"), oldname)
        dlg.set_allow_empty_value()
        dlg.set_name_collision_func(
            lambda name: name != oldname and self.is_category_existing(name)
        )
        if dlg.ShowModal() == wx.ID_OK:
            newname = dlg.get_value()
            if newname != oldname:
                self.save_topics(oldname)
                self.topics[newname] = self.topics.pop(oldname)
                self.update_view(newname)
        dlg.Destroy()

    def delete_category(self) -> None:
        """Delete the shown category after a query."""
        if self.cursel not in self.topics and self.tview.IsEmpty():
            return
        msgdlg = wx.MessageDialog(
            self,
            _("Really delete the category?"),
            _("Delete category?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        answer = msgdlg.ShowModal()
        msgdlg.Destroy()
        if answer != wx.ID_YES:
            return
        self.tview.SetValue("")
        if self.cursel in self.topics:
            self.topics.pop(self.cursel)
            self.update_view()

    def focus_text_view(self) -> None:
        """Focus the text view, but only if it is visible (GTK ignores it)."""
        if self and self.tview.IsShownOnScreen():
            self.tview.SetFocus()

    def load_topics(self, category: str) -> None:
        """Show the topics of ``category``."""
        linebuf = self.topics.setdefault(category, [])
        self.tview.SetValue("\n".join(linebuf))
        set_stc_linenum_margin_width(self.tview, linebuf)

    def save_topics(self, category: str) -> None:
        """Keep the shown topics for ``category``."""
        linebuf = self.topics.setdefault(category, [])
        linebuf.clear()
        for line in self.tview.GetValue().splitlines():
            linebuf.append(line)

    def reset_topics(self) -> None:
        """Store the topic catalogue."""
        if self.topics or not self.tview.IsEmpty():
            self.save_topics(self.cursel)
        self.properties["topics"].clear()
        self.properties["topics"].update(self.topics)


class Notes(wx.Panel):
    """Page for the project notes."""

    def __init__(self, parent: wx.Notebook, properties: Properties) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.properties = properties

        stbox0 = wx.StaticBox(self)

        self.tc1 = wx.TextCtrl(
            stbox0,
            -1,
            self.properties.get("notes", ""),
            size=(-1, -1),
            style=wx.TE_MULTILINE | wx.HSCROLL | wx.TE_RICH2,
        )

        self.cb1 = wx.CheckBox(
            stbox0, -1, _("Show existing notes always when the project opens")
        )
        self.cb1.SetValue(conf.opt["props/showNotesAtOpen"])

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.tc1, 1, wx.EXPAND | wx.BOTTOM, 5)
        sizer.Add(self.cb1, 0, wx.EXPAND)

        sizer2 = wx.StaticBoxSizer(stbox0, wx.VERTICAL)
        sizer2.Add(sizer, 1, wx.EXPAND | wx.ALL, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer2, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer3)

    # ========== #

    def reset_notes(self) -> None:
        """Store the notes and whether to show them at opening."""
        self.properties["notes"] = self.tc1.GetValue()
        conf.opt["props/showNotesAtOpen"] = self.cb1.GetValue()
