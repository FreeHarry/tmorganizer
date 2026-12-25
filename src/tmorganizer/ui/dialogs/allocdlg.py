"""The allocation dialog shown when a student is dropped on a node."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING

import ablib.etc
import ablib.ui.scrollmsgdialog
import wx
from ablib.ui import theme
from ablib.ui.scaling import dlu
from wx.adv import BitmapComboBox

from tmorganizer import conf, templating, ui
from tmorganizer.core import units
from tmorganizer.ui import imglib
from tmorganizer.ui.dialogs import (
    conflictdlg,
    nameeditdlg,
    studyeditdlg,
    topicdlg,
)
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.core.agents import Allocator
    from tmorganizer.ui.mainwin import BaseFrame

# Multi-Allocate mode button IDs
ID_NEXT = wx.NewIdRef()
ID_PREVIOUS = wx.NewIdRef()
ID_OK_NEXT = wx.NewIdRef()
ID_OK_PREVIOUS = wx.NewIdRef()
ID_AUTO = wx.NewIdRef()


# ============================================================================ #
# Dialog


class AllocDialog(wx.Dialog):
    """Dialog to allocate a student to a node, in single or multi mode.

    In multi mode it stays open and steps through the nodes.
    """

    # Set by init_work_mode
    node: units.Node
    student: units.Student

    def __init__(
        self, parent: BaseFrame | wx.Frame, multimode: bool = False
    ) -> None:
        super().__init__(
            parent,
            -1,
            "",
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        # The title is set and updated later
        # variables
        self.parent = parent
        self.multimode = multimode

        # Filled later; see init_work_mode
        self.orgnode: units.Node | None = None

        #
        stbox1 = wx.StaticBox(self, -1, _("Assignment"))
        self.st1 = wx.StaticText(
            stbox1,
            -1,
            "",
            size=(-1, 2 * self.GetCharHeight()),
            style=wx.ALIGN_LEFT | wx.ST_ELLIPSIZE_MIDDLE,
        )
        theme.set_fg(self.st1, "FG_COLOR_TITLE")

        stbox2 = wx.StaticBox(self, -1, _("Type and mode"))
        self.cmb1 = BitmapComboBox(
            stbox2, -1, "", size=dlu(self, (75, -1)), style=wx.CB_READONLY
        )
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.combo_box1)

        self.cmb2 = BitmapComboBox(
            stbox2, -1, "", size=dlu(self, (75, -1)), style=wx.CB_READONLY
        )
        self.cmb2.Bind(wx.EVT_COMBOBOX, self.combo_box2)

        self.st2 = wx.StaticText(stbox2, -1, "")
        self.st2.SetFont(self.st2.GetFont().Bold())

        bmp = imglib.bundle(r"group-edit")
        self.btn_names = wx.Button(stbox2, -1, style=wx.BU_EXACTFIT)
        self.btn_names.SetToolTip(_("Edit names"))
        self.btn_names.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.edit_names, self.btn_names)

        stbox3 = wx.StaticBox(self, -1, _("Study"))
        self.tc1 = wx.TextCtrl(
            stbox3, -1, "", style=wx.TE_RICH2 | wx.TE_READONLY
        )

        bmp = imglib.bundle(r"study-edit")
        self.btn_study = wx.Button(stbox3, -1, style=wx.BU_EXACTFIT)
        self.btn_study.SetToolTip(_("Edit study"))
        self.btn_study.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.edit_study, self.btn_study)

        stbox4 = wx.StaticBox(self, -1, _("Allocation note"))
        self.tc2 = wx.TextCtrl(
            stbox4,
            -1,
            "",
            size=dlu(self, (-1, 25)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        theme.set_fg(self.tc2, "FG_COLOR_IMPORTANT")
        self.tc2.SetToolTip(
            _(
                "This field is not only for information. You "
                "can also modify the note for the next allocation if you want."
            )
        )

        # Action buttons and events
        if self.multimode:
            self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

            bmp = imglib.bundle(r"state-information")
            item = self.tb1.AddTool(
                -1,
                "",
                bmp,
                _("Show information and control options"),
                kind=wx.ITEM_DROPDOWN,
            )
            self.Bind(wx.EVT_TOOL, self.show_multi_allocate_info, item)
            self.Bind(wx.EVT_TOOL_DROPDOWN, self.control_menu, item)

            self.tb1.AddSeparator()

            bmp = imglib.bundle(r"prev-job")
            item = self.tb1.AddTool(
                ID_PREVIOUS, "", bmp, _("Go to previous assignment")
            )
            self.Bind(wx.EVT_TOOL, self.commit, item)

            bmp = imglib.bundle(r"add-and-prev-job")
            item = self.tb1.AddTool(
                ID_OK_PREVIOUS,
                "",
                bmp,
                _("Allocate and go to previous assignment"),
            )
            self.Bind(wx.EVT_TOOL, self.commit, item)

            self.tb1.AddSeparator()

            bmp = imglib.bundle(r"automatic")
            item = self.tb1.AddTool(
                ID_AUTO, "", bmp, _("Automatic mode - allocate all at once")
            )
            self.Bind(wx.EVT_TOOL, self.commit, item)

            self.tb1.AddSeparator()

            bmp = imglib.bundle(r"add-and-next-job")
            item = self.tb1.AddTool(
                ID_OK_NEXT, "", bmp, _("Allocate and go to next assignment")
            )
            self.Bind(wx.EVT_TOOL, self.commit, item)

            bmp = imglib.bundle(r"next-job")
            item = self.tb1.AddTool(
                ID_NEXT, "", bmp, _("Go to next assignment")
            )
            self.Bind(wx.EVT_TOOL, self.commit, item)

            self.tb1.Realize()
        else:
            bmp = imglib.bundle(r"topic-catalog")
            self.btn_title = wx.Button(self, -1, style=wx.BU_EXACTFIT)
            self.btn_title.SetToolTip(_("Change title from topic catalogue"))
            self.btn_title.SetBitmap(bmp)
            self.Bind(wx.EVT_BUTTON, self.edit_title, self.btn_title)

            self.b_ok = wx.Button(self, wx.ID_OK, _("Ok"))
            self.Bind(wx.EVT_BUTTON, self.commit, self.b_ok)

        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.b_cancel = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b_cancel)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.st1, 1, wx.EXPAND | wx.RIGHT, 2)

        sizer2 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        sizer2.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 2)
        sizer2.Add(self.cmb2, 1, wx.EXPAND | wx.RIGHT, 7)
        sizer2.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer2.Add(self.btn_names, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer3 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        sizer3.Add(self.tc1, 1, wx.EXPAND | wx.RIGHT, 2)
        sizer3.Add(self.btn_study, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer4 = wx.StaticBoxSizer(stbox4, wx.VERTICAL)
        sizer4.Add(self.tc2, 1, wx.EXPAND | wx.ALL, 0)

        sizer5 = wx.BoxSizer(wx.HORIZONTAL)
        if self.multimode:
            sizer5.Add(self.tb1, 1, wx.EXPAND | wx.ALL, 5)
        else:
            sizer5.Add(self.btn_title, 0, wx.ALL, 5)
            sizer5.Add(wx.Size(-1, -1), 1, wx.ALL, 5)
            sizer5.Add(self.b_ok, 0, wx.ALL, 5)
        sizer5.Add(self.b_cancel, 0, wx.ALL, 5)

        sizer6 = wx.BoxSizer(wx.VERTICAL)
        sizer6.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)
        sizer6.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)
        sizer6.Add(sizer3, 0, wx.EXPAND | wx.ALL, 2)
        sizer6.Add(sizer4, 1, wx.EXPAND | wx.ALL, 2)
        sizer6.Add(sizer5, 0, wx.EXPAND | wx.ALL, 2)

        self.sizer2 = sizer2
        self.sizer3 = sizer3
        self.sizer4 = sizer4

        self.enable_work_mode(False)
        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer6)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def combo_box1(self, evt: wx.CommandEvent | None = None) -> None:
        """Set the assignment type; studies only for named parts."""
        sel = self.cmb1.GetSelection()
        self.node.typ = self.atypes[sel]
        name = self.node.name
        if not max(name) or not self.is_drag2jnode:
            self.tc1.Enable(False)
            self.btn_study.Enable(False)
        else:
            self.tc1.Enable(True)
            self.btn_study.Enable(True)

            if evt:
                self.update_gui()

        if evt:
            evt.Skip()

    def combo_box2(self, evt: wx.CommandEvent | None = None) -> None:
        """Apply the chosen mode: student, assistant or reader."""
        sel = self.cmb2.GetSelection()

        # Correct names
        self.node.name = self.amodes[sel][1]
        self.node.assistants = self.amodes[sel][2]

        self.update_gui()

        if evt:
            evt.Skip()

    def control_menu(self, evt: wx.CommandEvent | None) -> None:
        """Let the user choose how multi mode handles warnings."""
        popupmenu = wx.Menu()

        def switch_mode(mode: int) -> None:
            conf.opt["adlg/warnMode"] = mode

        item = wx.MenuItem(
            popupmenu, -1, _("Ignore warnings"), kind=wx.ITEM_CHECK
        )
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(switch_mode, 0), item)
        item.Check(conf.opt["adlg/warnMode"] == 0)

        item = wx.MenuItem(
            popupmenu, -1, _("Respect warnings"), kind=wx.ITEM_CHECK
        )
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(switch_mode, 1), item)
        item.Check(conf.opt["adlg/warnMode"] == 1)

        item = wx.MenuItem(
            popupmenu, -1, _("Show warnings (Manual mode)"), kind=wx.ITEM_CHECK
        )
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, ablib.etc.ffunc(switch_mode, 2), item)
        item.Check(conf.opt["adlg/warnMode"] == 2)

        rect = self.tb1.GetRect()
        self.PopupMenu(popupmenu, rect.GetBottomLeft())
        popupmenu.Destroy()
        self.Update()

    def show_multi_allocate_info(self, evt: wx.CommandEvent | None) -> None:
        """Show how multi mode works."""
        title = _("Information")
        dlg = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self,
            title,
            theme.adapt_html(
                templating.render_scheme("multi_allocate_info.html.jinja")
            ),
            msgmode="WEBVIEW",
            size=dlu(self, (200, 145)),
        )
        dlg.set_font(ubase.get_font())
        dlg.CenterOnParent()
        dlg.ShowModal()
        dlg.Destroy()

    def edit_names(self, evt: wx.CommandEvent | None) -> None:
        """Let the user edit student and assistants of the node."""
        dlg = nameeditdlg.NameEditDialog(self, self.node)
        if dlg.ShowModal() == wx.ID_OK:
            old_sname = self.student.name
            old_nname = self.node.name
            old_assistants = self.node.assistants
            new_name = dlg.get_name()
            new_assistants = dlg.get_assistants()
            if new_name != old_nname or list(new_assistants.items()) != list(
                old_assistants.items()
            ):
                # The student may change below
                self.store_alloc_note()

                # Find the right student according to the modifications
                new_sname: units.Name = ("", "")
                if old_sname == new_name or old_sname in new_assistants:
                    new_sname = old_sname
                elif new_name != old_nname and max(new_name):
                    new_sname = new_name
                else:
                    for name in new_assistants:
                        if name not in old_assistants:
                            new_sname = name
                            break
                    if not max(new_sname):
                        names = list(new_assistants)
                        if names:
                            new_sname = names[0]

                self.student = units.get_student2node(new_sname)
                self.node.name = new_name
                self.node.assistants = new_assistants

                self.build_amode_list()
                self.combo_box2()  # first do that, as it corrects the names!
                self.combo_box1()
                self.update_gui()

        dlg.Destroy()

    def edit_study(self, evt: wx.CommandEvent | None) -> None:
        """Let the user choose the study of a part."""
        if not isinstance(self.node, units.JNode):
            return

        student = units.get_student2node(self.node.name)

        dlg = studyeditdlg.StudyEditDialog(self, student, self.node)
        if dlg.ShowModal() == wx.ID_OK:
            self.node.set_study_id(dlg.get_selected_study_id())

            self.update_study_str()

        dlg.Destroy()

    def edit_title(self, evt: wx.CommandEvent | None) -> None:
        """Let the user choose the title from the topic catalogue."""
        dlg = topicdlg.TopicChoiceDialog(self, self.node)
        if dlg.ShowModal() == wx.ID_OK:
            self.node.title = dlg.get_selected_topic()
            self.node.title_id = dlg.get_selected_topic_id()
            self.update_names()
        dlg.Destroy()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close, unless conflicts are found and the user goes back."""
        idn = evt.GetId()

        if getattr(self, "student", None) is not None:
            self.store_alloc_note()

        if self.is_unchanged():
            if self.multimode:
                if idn == ID_OK_NEXT:
                    evt.SetId(ID_NEXT)
                elif idn == ID_OK_PREVIOUS:
                    evt.SetId(ID_PREVIOUS)
            else:
                evt.SetId(wx.ID_CANCEL)
            idn = evt.GetId()

        if (
            self.orgnode is not None
            and (not self.multimode or conf.opt["adlg/warnMode"] == 2)
            and idn not in (wx.ID_CANCEL, ID_NEXT, ID_PREVIOUS, ID_AUTO)
            and conflictdlg.find_conflicts(
                self.parent,
                self.node,
                ign_amsg=conf.opt["warning/ignAllocMsgForNew"],
            )
        ):
            return

        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        """Save the size and end the modal loop."""
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def store_alloc_note(self) -> None:
        """Write a changed allocation note back to the student."""
        amsg = self.tc2.GetValue().strip()
        if amsg != self.student.amsg:
            self.student.amsg = amsg
            ui.get_main_frame().set_modify(True)

    def enable_work_mode(self, state: bool = True) -> None:
        """Enable the inputs, or show the idle multi mode text."""
        if self.multimode and not state:
            self.SetTitle(_("Multi-Allocate"))
            msg = _(
                "Multi-Allocate mode is active.\n"
                "You can control it with the buttons below."
            )
            self.st1.SetLabel(msg)

        if bool(state) != bool(self.cmb1.IsEnabled()):
            for sizer in (self.sizer2, self.sizer3, self.sizer4):
                for item in sizer.GetChildren():
                    item.GetWindow().Enable(state)

    def init_work_mode(
        self,
        dragallocator: Allocator | None = None,
        dropallocator: Allocator | None = None,
    ) -> None:
        """Load the dragged student and a copy of the dropped node."""
        if dragallocator is not None:
            self.student = dragallocator.s
        if dropallocator is not None:
            self.orgnode = dropallocator.n
        if self.orgnode is None or getattr(self, "student", None) is None:
            return

        self.enable_work_mode(True)

        self.node = copy.deepcopy(self.orgnode)
        self.is_drag2jnode = isinstance(self.node, units.JNode)

        self.atypes = []
        self.amodes = []
        self.build_atype_list()
        self.build_amode_list()

        self.combo_box2()  # first do that, as it corrects the names!
        self.combo_box1()

    def update_gui(self) -> None:
        """Refresh all texts from the node and student."""
        self.update_title()
        self.update_names()
        self.update_common_assignment_counter()
        self.update_study_str()
        self.update_alloc_msg()

    def update_title(self) -> None:
        """Show the student in the title."""
        name = self.student.get_name_str()
        if self.multimode:
            msg = _("Multi-Allocate - {name}")
        else:
            msg = _("Allocate - {name}")
        self.SetTitle(msg.format(name=name))

    def update_names(self) -> None:
        """Show title, student and assistants of the node."""
        title = self.node.get_trimmed_title(1)
        name = self.node.get_name_str() or _("No name")
        assistants = self.node.get_assistants_str_full()
        msg = f"{title}\n{name}"
        if assistants:
            msg += " + " + assistants
        self.st1.SetLabel(msg)

    def update_common_assignment_counter(self) -> None:
        """Show how often student and assistants were allocated together."""
        # Check common assignments; original node is EXCLUDED here.
        all_nodes = set()
        for assistant in self.node.assistants:
            all_nodes.update(
                conf.get_active_project().meetings.get_nodes2common_allocations(
                    self.node.name, assistant, True
                )
            )
        all_nodes.discard(self.node)
        common_alloc_num = len(all_nodes)

        tooltip = _("Other common assignments of student and all assistants.")
        if all_nodes:
            dt = ubase.uts(max(all_nodes).get_dt(), conf.DATE_FORM_STD)
            tooltip += "\n" + _("The last one was on {}.").format(dt)
        self.st2.SetToolTip(tooltip)

        if common_alloc_num:
            theme.set_fg(self.st2, "FG_COLOR_IMPORTANT")
        else:
            theme.set_fg(self.st2, None)
        self.st2.SetLabel(str(common_alloc_num))

    def update_study_str(self) -> None:
        """Show the study of the node."""
        studystr = ""
        if isinstance(self.node, units.JNode):
            studystr = self.node.get_study_str(mode=2)
        self.tc1.SetValue(studystr)

    def update_alloc_msg(self) -> None:
        """Show the student's allocation note."""
        self.tc2.SetValue(self.student.amsg)

    # ========== #

    def build_atype_list(self) -> None:
        """Fill the type box with the project's assignment types."""
        curtyp = self.node.typ
        defaults = conf.ASSIGNMENT_TYPES
        projecttypes = conf.get_active_project().properties["categories"].atypes
        self.atypes = [0] + [k for k, v in projecttypes.items() if v]
        if curtyp not in self.atypes:
            self.atypes.append(curtyp)

        sel = self.atypes.index(curtyp)
        items = [str(defaults.get(t, t) or "") for t in self.atypes]

        bmp = imglib.bundle(r"atype")
        ubase.set_combo_box_items(self.cmb1, items, sel, bmp)

    def build_amode_list(self) -> None:
        """Fill the mode box: student, each assistant slot, reader."""
        sname = self.student.name
        nname = self.node.name

        # Build the amode buffer like [[label, name, assistants], ..]
        # The sort order is Student, Assistants, Reader
        self.amodes.clear()

        items = list(self.node.assistants.items())
        if sname in self.node.assistants:
            n = list(self.node.assistants).index(sname)
            items = [*items[:n], (nname, items[n][1]), *items[n + 1 :]]
        self.amodes.append([_("Student"), sname, dict(items)])

        items = [i for i in self.node.assistants.items() if sname != i[0]]
        for n in range(len(items) + 1):
            name = nname
            if sname == nname:
                try:
                    name = items[n][0]
                except IndexError:
                    name = ("", "")
            self.amodes.append(
                [
                    _("{num}. Assistant").format(num=n + 1),
                    name,
                    dict([*items[:n], (sname, 1), *items[n + 1 :]]),
                ]
            )

        # Replace existing reader or add it at the end of the buffer
        replaced = False
        name = nname
        items2 = []
        for assistant, typ in items:
            if typ == 2:
                if replaced:
                    continue  # allow only one reader in assistants
                elif sname == nname:
                    name = assistant
                assistant = sname
                replaced = True
            items2.append((assistant, typ))
        if not replaced:
            if sname == nname:
                name = ("", "")
            items2.append((sname, 2))
        self.amodes.append([_("Reader"), name, dict(items2)])

        items = [m[0] for m in self.amodes]
        bitmaps = [imglib.bundle(r"student")]
        bitmaps += [imglib.bundle(r"assistant")] * (len(items) - 1)

        sel = 0
        if self.node.assistants.get(sname) == 2:
            sel = len(items) - 1
        elif sname != nname:
            try:
                sel = list(self.node.assistants).index(sname) + 1
            except ValueError:
                if max(nname):
                    sel = len(items) - 2

        ubase.set_combo_box_items(self.cmb2, items, sel, bitmaps)

    # ========== #

    def get_node(self) -> units.Node:
        """Return the edited copy of the node."""
        return self.node

    def is_unchanged(self) -> bool:
        """Return `True` if the edited copy equals the original node."""
        if self.orgnode is None:
            return False
        attr_names = [
            "title",
            "title_id",
            "typ",
            "name",
            "assistants",
            "study",
            "study_src",
            "study_point",
        ]
        cmp_buf = self.orgnode.get_cmp_buffer(
            attr_names, respect_dict_order=True
        )
        cmp_buf_updated = self.node.get_cmp_buffer(
            attr_names, respect_dict_order=True
        )
        return cmp_buf == cmp_buf_updated
