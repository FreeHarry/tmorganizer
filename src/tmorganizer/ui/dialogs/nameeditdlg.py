"""Dialogs to choose the student and assistants of a node."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast, override

import ablib.etc
import wx
from ablib.ui import theme
from ablib.ui.scaling import dlu
from wx.adv import BitmapComboBox
from wx.lib import scrolledpanel

from tmorganizer import conf, ui
from tmorganizer.core import agents, units
from tmorganizer.ui import baselist, imglib
from tmorganizer.ui.dialogs import studenteditdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.dialogs.absenceeditdlg import AbsenceEditDialog
    from tmorganizer.ui.dialogs.allocdlg import AllocDialog
    from tmorganizer.ui.dialogs.nodeeditdlg import Participants

COLUMNS = (
    baselist.Column(
        _("Name"),
        75,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.s.get_name_str(),
        sorter=lambda d: d.s.get_name_str(),
    ),
    baselist.Column(
        _("Last assignment"),
        45,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.n.get_dt_str(conf.DATE_FORM_STD),
        sorter=[lambda d: d.last_alloc, lambda d: d.last_common_alloc],
    ),
    baselist.Column(
        _("Common assignments"),
        45,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.get_common_alloc_str(),
        sorter=[lambda d: d.last_common_alloc, lambda d: d.last_alloc],
    ),
    baselist.Column(
        _("Number of common assignments"),
        15,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(len(d.common_alloc)),
        sorter=lambda d: len(d.common_alloc),
    ),
    baselist.Column(
        _("Group"),
        15,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.s.get_groups_str(),
        sorter=lambda d: d.s.get_groups_str(),
        image=imglib.pos("group"),
    ),
    baselist.Column(
        _("Allocation note"),
        15,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.s.amsg,
        sorter=lambda d: d.s.amsg,
        image=imglib.pos("alloc-hint"),
    ),
    baselist.Column(
        _("Comment"),
        15,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.s.comment,
        sorter=lambda d: d.s.comment,
        image=imglib.pos("comment"),
    ),
)

# ============================================================================ #
# Names list and dialog


class NamesList(baselist.BaseList[agents.Allocator]):
    """List of students with their last and common assignments."""

    def __init__(self, parent: wx.StaticBox) -> None:
        super().__init__(parent, COLUMNS, size=dlu(parent, (215, 85)))

        self.set_auto_resize_columns(0)
        self.set_sort_state(0, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        return data.s.get_gui_img()

    @override
    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        color = data.s.get_fgcolor()
        return self.get_item_attr(item, fgcolor=color)


class NameEditPanel(wx.Panel):
    """Panel to edit the student and assistants of a node."""

    def __init__(
        self,
        parent: NameEditDialog | Participants,
        node: units.Node,
    ) -> None:
        """Edit ``node`` in place."""
        super().__init__(parent, -1)

        self.parent = parent
        self.node = node  # Can be modified inside this class!
        self.diff_assistants = (conf.JOKER, "") in self.node.assistants

        # Filled later
        self.asstypes = {}

        self.spanel = scrolledpanel.ScrolledPanel(
            self, -1, size=dlu(self, (150, 85))
        )

        stbox1 = wx.StaticBox(self.spanel, -1, _("Student"))
        theme.set_fg(stbox1, "FG_COLOR_TITLE")
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)

        stbox2 = wx.StaticBox(self.spanel, -1, _("Assistants (Name/Type)"))
        theme.set_fg(stbox2, "FG_COLOR_TITLE")
        sizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.BOTTOM, 10)
        sizer3.Add(sizer2, 1, wx.EXPAND | wx.BOTTOM, 0)

        self.sizer = sizer
        self.sizer2 = sizer2

        self.add_student_line()
        self.assistant_lines = []
        self.update_assistant_lines(upd_layout=False)

        self.spanel.SetSizer(sizer3)
        self.spanel.SetAutoLayout(True)
        self.spanel.SetupScrolling()

        # sizer
        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(self.spanel, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(sizer4)

    # ========== #

    def combo_box(self, evt: wx.CommandEvent, num: int) -> None:
        """Set the type of assistant ``num``."""
        cmb = cast("wx.ComboBox", evt.GetEventObject())
        names = self.get_name_list()
        assistant = names[num]
        asstyp = self.asstypes[num][cmb.GetSelection()]
        self.node.assistants[assistant] = asstyp
        evt.Skip()

    def popup_menu(self, evt: wx.CommandEvent, num: int) -> None:
        """Show the edit, remove, add and swap menu of name ``num``."""
        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Edit"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(self.edit_name, num), item)

        item = wx.MenuItem(popupmenu, -1, _("Remove"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(self.remove_name, num), item)

        popupmenu.AppendSeparator()
        item = wx.MenuItem(popupmenu, -1, _("Add new student"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(self.add_new_student, num), item)

        popupmenu.AppendSeparator()
        submenu = wx.Menu()
        for n, name in enumerate(self.get_name_list()):
            if n != num:
                namestr = ubase.dispname(name)
                if not namestr:
                    if n == 0:
                        namestr = _("Student")
                    elif num == 0:
                        namestr = _("{num}. Assistant").format(num=n)
                    else:
                        continue
                item = wx.MenuItem(submenu, -1, namestr)
                submenu.Append(item)
                self.Bind(
                    wx.EVT_MENU, ablib.etc.ffunc(self.swap_names, num, n), item
                )

        item = wx.MenuItem(popupmenu, -1, _("Swap with"), subMenu=submenu)
        popupmenu.Append(item)

        btn = cast("wx.Window", evt.GetEventObject())
        btn.PopupMenu(popupmenu, (0, btn.GetSize().height))
        popupmenu.Destroy()
        self.Update()
        evt.Skip()

    def add_new_student(self, num: int) -> None:
        """Create a student and put it at name ``num``."""
        student = units.Student()
        dlg = studenteditdlg.StudentEditDialog(
            self, [student], _("Add new student")
        )
        if dlg.ShowModal() == wx.ID_OK:
            conf.get_active_project().students.set(student)
            ui.get_main_frame().set_modify(True)
            newname = student.name
            if num == 0:
                self.set_student_name(newname)
            else:
                name = self.get_name_list()[num]
                self.replace_assistant(name, newname)

        dlg.Destroy()

    # ========== #

    def build_asstype_list(
        self, curtyp: int | str, cmb: BitmapComboBox, num: int
    ) -> None:
        """Fill ``cmb`` with the assistant types; select ``curtyp``."""
        defaults = conf.ASSISTANT_TYPES
        projecttypes = (
            conf.get_active_project().properties["categories"].asstypes
        )
        self.asstypes[num] = [0] + [k for k, v in projecttypes.items() if v]
        if curtyp not in self.asstypes[num]:
            self.asstypes[num].append(curtyp)

        sel = self.asstypes[num].index(curtyp)
        items = [defaults.get(t, t) or "" for t in self.asstypes[num]]

        bmp = imglib.bundle(r"asstype")
        ubase.set_combo_box_items(cmb, items, sel, bmp)

    def add_student_line(self) -> None:
        """Add the student's name field and buttons."""
        self.tc1 = wx.TextCtrl(
            self.sizer.GetStaticBox(),
            -1,
            self.node.get_name_str(),
            style=wx.TE_RICH2 | wx.TE_READONLY,
            # style=wx.TE_RICH2,
        )
        if self.node.name[0] == conf.JOKER:
            theme.set_bg(self.tc1, "BG_COLOR_MULTI_VALUES")

        # self.tc1.AutoComplete(
        #     [s.get_name_str() for s in conf.get_active_project().students]
        # )

        bmp = imglib.bundle(r"student")
        self.btn_edit = wx.Button(
            self.sizer.GetStaticBox(), -1, style=wx.BU_EXACTFIT
        )
        self.btn_edit.SetToolTip(_("Select name"))
        self.btn_edit.SetBitmap(bmp)
        self.Bind(
            wx.EVT_BUTTON, ablib.etc.ffunc(self.edit_name, 0), self.btn_edit
        )

        self.btn_menu = wx.Button(
            self.sizer.GetStaticBox(), -1, style=wx.BU_EXACTFIT
        )
        self.btn_menu.SetToolTip(_("Other operations"))
        self.btn_menu.SetBitmap(imglib.bundle(r"arrow-dn-small"))
        self.Bind(
            wx.EVT_BUTTON, ablib.etc.rfunc(self.popup_menu, 0), self.btn_menu
        )

        self.sizer.Add(self.tc1, 1, wx.EXPAND | wx.RIGHT, 2)
        self.sizer.Add(self.btn_edit, 0, wx.EXPAND | wx.RIGHT, 0)
        self.sizer.Add(self.btn_menu, 0, wx.EXPAND | wx.RIGHT, 0)

    def add_assistant_line(self, name: units.Name = ("", "")) -> None:
        """Add name, type, counter and buttons for an assistant."""
        namestr = ubase.dispname(name)
        asstyp = self.node.assistants.get(name, 0)
        num = len(self.assistant_lines) + 1

        tc1 = wx.TextCtrl(
            self.sizer2.GetStaticBox(),
            -1,
            namestr,
            style=wx.TE_RICH2 | wx.TE_READONLY,
        )
        if self.diff_assistants:
            theme.set_bg(tc1, "BG_COLOR_MULTI_VALUES")

        cmb1 = BitmapComboBox(
            self.sizer2.GetStaticBox(), -1, "", style=wx.CB_READONLY
        )
        cmb1.Bind(wx.EVT_COMBOBOX, ablib.etc.rfunc(self.combo_box, num))
        self.build_asstype_list(asstyp, cmb1, num)

        st1 = wx.StaticText(self.sizer2.GetStaticBox(), -1, "")
        st1.SetFont(st1.GetFont().Bold())
        self.update_common_assignment_counter(st1, name)

        bmp = imglib.bundle(r"assistant")
        butedit = wx.Button(
            self.sizer2.GetStaticBox(), -1, style=wx.BU_EXACTFIT
        )
        butedit.SetToolTip(_("Select name"))
        butedit.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, ablib.etc.ffunc(self.edit_name, num), butedit)

        butmenu = wx.Button(
            self.sizer2.GetStaticBox(), -1, style=wx.BU_EXACTFIT
        )
        butmenu.SetToolTip(_("Other operations"))
        butmenu.SetBitmap(imglib.bundle(r"arrow-dn-small"))
        self.Bind(wx.EVT_BUTTON, ablib.etc.rfunc(self.popup_menu, num), butmenu)

        sizer5 = wx.BoxSizer(wx.HORIZONTAL)
        sizer5.Add(tc1, 1, wx.EXPAND | wx.RIGHT, 2)
        sizer5.Add(cmb1, 1, wx.EXPAND | wx.RIGHT, 7)
        sizer5.Add(st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer5.Add(butedit, 0, wx.EXPAND | wx.RIGHT, 0)
        sizer5.Add(butmenu, 0, wx.EXPAND | wx.RIGHT, 0)

        line = [tc1, cmb1, st1, butedit, butmenu]
        self.assistant_lines.append(line)

        self.sizer2.Add(sizer5, 0, wx.EXPAND | wx.BOTTOM, 2)

    def update_assistant_lines(self, upd_layout: bool = True) -> None:
        """Rebuild the assistant lines plus an empty one."""
        self.Freeze()
        self.sizer2.Clear(True)
        self.assistant_lines.clear()

        self.node.assistants.pop(("", ""), None)
        self.node.assistants[("", "")] = 0
        for name in self.node.assistants:
            self.add_assistant_line(name)
        if upd_layout:
            self.Layout()
        self.Thaw()

    def update_common_assignment_counter(
        self, st_win: wx.StaticText, assistant: units.Name
    ) -> None:
        """Show the common assignments of the student and ``assistant``.

        The edited node itself is not counted.
        """
        nodes = set(
            conf.get_active_project().meetings.get_nodes2common_allocations(
                self.node.name, assistant, True
            )
        )
        nodes.discard(self.node)
        common_alloc_num = len(nodes)

        tooltip = _("Other common assignments of student and assistant.")
        if nodes:
            dt = ubase.uts(max(nodes).get_dt(), conf.DATE_FORM_STD)
            tooltip += "\n" + _("The last one was on {}.").format(dt)
        st_win.SetToolTip(tooltip)

        if common_alloc_num:
            theme.set_fg(st_win, "FG_COLOR_IMPORTANT")
        else:
            theme.set_fg(st_win, None)
        st_win.SetLabel(str(common_alloc_num))

    def set_student_name(self, name: units.Name) -> None:
        """Set the student; recount the common assignments."""
        self.node.name = name
        self.tc1.SetValue(ubase.dispname(name))
        self.update_assistant_lines()

    def replace_assistant(self, name: units.Name, newname: units.Name) -> None:
        """Replace assistant ``name``; the empty slot gets type 1."""
        self.node.replace_assistant(name, newname)
        if not self.node.assistants[newname]:
            self.node.assistants[newname] = 1
        self.update_assistant_lines()

    def get_name_list(self) -> list[units.Name]:
        """Return the student's name, then the assistants' names."""
        names = [self.node.name]
        names.extend(self.node.assistants.keys())
        return names

    # ========== #

    def remove_name(self, num: int) -> None:
        """Remove name ``num``; the empty last line stays."""
        if num == 0:
            self.set_student_name(("", ""))
        else:
            names = self.get_name_list()
            lastname = names[num]
            if num < len(names) - 1:
                self.node.assistants.pop(lastname)
                self.update_assistant_lines()

    def edit_name(self, num: int) -> None:
        """Let the user choose name ``num``; absent students are refused."""
        if num == 0:
            node = None
            name = self.node.name
            title = _("Select student")
        else:
            node = self.node
            name = self.get_name_list()[num]
            namestr = self.node.get_name_str()
            if namestr:
                title = _("Select assistant to {name}").format(name=namestr)
            else:
                title = _("Select assistant")

        students = list(conf.get_active_project().students)
        if not conf.get_active_project().students.has(name):
            students.append(units.Student(name))

        dlg = NameChoiceDialog(self, students, node)
        dlg.SetTitle(title)
        dlg.select_names([name])
        if dlg.ShowModal() == wx.ID_OK:
            selnames = dlg.get_selected_names()
            newname: units.Name = selnames[0] if selnames else ("", "")
            student = units.get_student2node(newname)
            if name == newname:
                pass
            elif student.get_absence(self.node.get_dt()):
                msg = _("Student is not available at this date!")
                msgdlg = wx.MessageDialog(
                    self, msg, _("Information"), wx.OK | wx.ICON_WARNING
                )
                msgdlg.ShowModal()
                msgdlg.Destroy()
            elif num == 0:
                self.set_student_name(newname)
            elif not max(newname):
                self.remove_name(num)
            elif newname not in self.node.assistants:
                self.replace_assistant(name, newname)

        dlg.Destroy()

    def swap_names(self, num1: int, num2: int) -> None:
        """Swap names ``num1`` and ``num2``."""
        names = self.get_name_list()
        if num1 == num2:
            return
        elif num1 == 0:
            self.node.name = names[num2]
            self.tc1.SetValue(self.node.get_name_str())
            self.node.replace_assistant(names[num2], names[num1])
        elif num2 == 0:
            self.node.name = names[num1]
            self.tc1.SetValue(self.node.get_name_str())
            self.node.replace_assistant(names[num1], names[num2])
        else:
            self.node.swap_assistants(names[num1], names[num2])

        self.update_assistant_lines()


class NameEditDialog(wx.Dialog):
    """Dialog to edit the student and assistants of a node."""

    def __init__(
        self, parent: AllocDialog | wx.Frame, node: units.Node
    ) -> None:
        """Edit a copy of ``node``."""
        super().__init__(
            parent,
            -1,
            "",
            (-1, -1),
            (450, 400),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        #
        self.parent = parent
        self.node = node.get_deepcopy()  # working copy

        self.SetTitle(_("Edit participants"))

        #
        self.namepanel = NameEditPanel(self, self.node)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.btn_ok, 0, wx.EXPAND | wx.ALL, 5)
        sizer.Add(self.btn_close, 0, wx.EXPAND | wx.ALL, 5)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.namepanel, 1, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt, wx.ID_OK)

    def close_window(
        self,
        evt: wx.Event,
        returnid: int | None = None,
    ) -> None:
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def get_name(self) -> units.Name:
        """Return the student's name."""
        return self.node.name

    def get_assistants(self) -> dict[units.Name, int | str]:
        """Return the assistants without the empty one."""
        self.node.assistants.pop(("", ""), None)  # remove empty one
        return self.node.assistants


class NameChoiceDialog(wx.Dialog):
    """Dialog to choose names from a list of students."""

    def __init__(
        self,
        parent: AbsenceEditDialog | NameEditPanel | wx.Frame | None,
        students: list[units.Student],
        node: units.Node | None = None,
        hide_archived: bool = True,
    ) -> None:
        """List the ``students``.

        With ``node``, the common assignments with its student are shown.
        ``hide_archived`` leaves archived students out.
        """
        super().__init__(
            parent,
            -1,
            "",
            (-1, -1),
            (450, 400),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.SetTitle(_("Select names"))

        self.parent = parent
        self.students = [units.Student()]  # allow empty
        if hide_archived:
            self.students.extend(s for s in students if not s.is_archived())
        else:
            self.students.extend(students)
        self.node = node

        #
        stbox1 = wx.StaticBox(self)
        self.namelist = NamesList(stbox1)
        self.namelist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.commit)
        self.namelist.Bind(wx.EVT_LIST_CACHE_HINT, self.cache_changed)

        self.st1 = wx.StaticText(
            stbox1,
            -1,
            "",
            size=(-1, -1),
            style=wx.ALIGN_LEFT | wx.ST_ELLIPSIZE_END,
        )

        bmp = self.get_student_scope_bmp(conf.opt["nedlg/studentScope"])
        self.btn_student_scope = wx.Button(stbox1, -1, style=wx.BU_EXACTFIT)
        self.btn_student_scope.SetToolTip(
            _("Toggle student scope (All|Intern|Extern)")
        )
        self.btn_student_scope.SetBitmap(bmp)
        self.btn_student_scope.Bind(wx.EVT_BUTTON, self.toggle_student_scope)

        bmp = imglib.bundle(r"student-add")
        self.btn_add = wx.Button(stbox1, -1, style=wx.BU_EXACTFIT)
        self.btn_add.SetToolTip(_("Add a new student"))
        self.btn_add.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.add_new_student, self.btn_add)

        bmp = imglib.bundle(r"unselect")
        self.btn_del = wx.Button(stbox1, -1, style=wx.BU_EXACTFIT)
        self.btn_del.SetToolTip(_("Remove selection"))
        self.btn_del.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.clear_names, self.btn_del)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 30)
        sizer.Add(
            self.btn_student_scope, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2
        )
        sizer.Add(
            wx.StaticLine(self, style=wx.LI_VERTICAL), 0, wx.EXPAND | wx.ALL, 5
        )
        sizer.Add(self.btn_add, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer.Add(self.btn_del, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer2 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer2.Add(self.namelist, 1, wx.EXPAND | wx.ALL, 0)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.TOP, 2)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.btn_ok, 0, wx.EXPAND | wx.ALL, 5)
        sizer3.Add(self.btn_close, 0, wx.EXPAND | wx.ALL, 5)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer2, 1, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer3, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer4)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        self.update_list()

    # ========== #

    def cache_changed(self, evt: wx.ListEvent) -> None:
        """Show the selected names."""
        selcount = self.namelist.GetSelectedItemCount()
        if not selcount:
            info = _("No names selected")
        else:
            names = "; ".join(
                a.s.get_name_str() for a in self.namelist.get_selections_data()
            )
            info = ngettext(
                "Name: {names}", "{num} names: {names}", selcount
            ).format(num=selcount, names=names)

        self.st1.SetLabel(info)
        evt.Skip()

    def clear_names(self, evt: wx.CommandEvent | None) -> None:
        """Unselect all names."""
        self.namelist.select_all(False)
        self.namelist.SetFocus()

    def toggle_student_scope(self, evt: wx.CommandEvent | None) -> None:
        """Switch the scope: all, intern, extern students."""
        state = conf.opt["nedlg/studentScope"] + 1
        if state == 3:
            state = 0
        conf.opt["nedlg/studentScope"] = state
        bmp = self.get_student_scope_bmp(state)
        self.btn_student_scope.SetBitmap(bmp)
        self.update_list()

    def add_new_student(self, evt: wx.CommandEvent | None) -> None:
        """Create a student, add and select it."""
        student = units.Student()
        dlg = studenteditdlg.StudentEditDialog(
            self, [student], _("Add new student")
        )
        if dlg.ShowModal() == wx.ID_OK:
            conf.get_active_project().students.set(student)
            ui.get_main_frame().set_modify(True)
            self.students.append(student)
            self.update_list([student.get_name_str()])
        dlg.Destroy()

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt, wx.ID_OK)

    def close_window(
        self,
        evt: wx.Event,
        returnid: int | None = None,
    ) -> None:
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def select_names(self, names: list[units.Name]) -> None:
        """Select the students ``names``."""
        self.namelist.select_names(*[ubase.dispname(a) for a in names])
        self.namelist.ensure_selection_visible()
        self.namelist.SetFocus()

    def update_list(self, selnames: list[str] | None = None) -> None:
        """Fill the list with the students in scope; select ``selnames``."""
        if selnames is None:
            selnames = []
        meetings = conf.get_active_project().meetings
        if not selnames:
            selnames = self.namelist.get_selections_names()

        scope = conf.opt["nedlg/studentScope"]

        def scope_filter(x: units.Student) -> bool:
            return (
                (scope == 1 and not x.extern)
                or (scope == 2 and x.extern)
                or not scope
            )

        allocators = []
        for student in sorted(self.students):
            if not student.has_name():
                continue
            if not scope_filter(student):
                continue

            nodes = meetings.get_nodes2name(student.name)
            node = nodes[-1] if nodes else None

            allocator = agents.Allocator(student, node)
            if self.node:
                allocator.detect_common_alloc(self.node.name, meetings)
            allocators.append(allocator)

        self.namelist.update_list(allocators)
        self.namelist.select_names(*selnames)
        self.namelist.ensure_selection_visible()

    # ========== #

    def get_student_scope_bmp(self, state: int) -> wx.BitmapBundle:
        if state == 1:
            return imglib.bundle(r"intern")
        elif state == 2:
            return imglib.bundle(r"extern")
        else:
            return imglib.bundle(r"global")

    def get_selected_students(self) -> list[units.Student]:
        """Return the selected students."""
        return [a.s for a in self.namelist.get_selections_data()]

    def get_selected_names(self) -> list[units.Name]:
        """Return the names of the selected students."""
        return [a.s.name for a in self.namelist.get_selections_data()]
