"""A dialog to edit one or many nodes at once."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import wx
import wx.adv
from ablib.ui import theme
from ablib.ui.scaling import dlu, fit_notebook_pages
from wx.adv import BitmapComboBox, DatePickerCtrl, TimePickerCtrl

from tmorganizer import conf, ui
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
    from collections.abc import Sequence

# Button return values
ID_CANCEL = 0
ID_UPDATE = 1
ID_UNCHANGED = 2

_lastpage = [0]

# ============================================================================ #
# Helpers


def build_combined_node(nodes: Sequence[units.Node]) -> units.Node:
    """Return a copy of the first node; differing values become jokers."""
    first_node = nodes[0]
    remaining_nodes = nodes[1:]
    combined_node = first_node.get_deepcopy()
    if not remaining_nodes:
        return combined_node

    # Combine the different attributes from all nodes to one node
    for attr, default in (
        ("dt", conf.MAX_OUT_DATE),
        ("mtyp", conf.JOKER),
        ("title", conf.JOKER),
        ("title_id", conf.JOKER),
        ("typ", conf.JOKER),
        ("name", (conf.JOKER, "")),
        ("scheme", conf.JOKER),
        ("study", conf.JOKER),
        ("study_src", conf.JOKER),
        ("study_point", conf.JOKER),
        ("comment", conf.JOKER),
        ("length", (0, conf.JOKER)),
        ("gap", -1),
    ):
        # Note: The meeting type is set directly for that combined, intermediate
        # node, even if it is not a meeting node. This ensures proper handling
        # of the meeting type later on when editing the nodes.
        if hasattr(first_node, attr) or attr == "mtyp":
            if attr == "mtyp":
                cur_value = first_node.get_mtyp()
            else:
                cur_value = getattr(first_node, attr)
            setattr(combined_node, attr, cur_value)
            for node in remaining_nodes:
                if hasattr(node, attr) or attr == "mtyp":
                    if attr == "mtyp":
                        value = node.get_mtyp()
                    else:
                        value = getattr(node, attr)
                    if value != cur_value:
                        setattr(combined_node, attr, default)
                        break

    # Deal with assistants attribute in a more specific way
    default = {(conf.JOKER, ""): conf.JOKER}
    default_names = list(default.keys())
    default_types: list[int | str] = list(default.values())

    names = list(first_node.assistants.keys())
    types = list(first_node.assistants.values())

    for node in remaining_nodes:
        value = list(node.assistants.keys())
        if value != names:
            names = default_names
            break

    if names == default_names:
        # Names are unequal: Try to find a combined type for all names
        for node in remaining_nodes:
            value = list(node.assistants.values())
            if value != types:
                types = default_types
                break

        if types.count(types[0]) != len(types):
            types = default_types
        combined_node.assistants = {names[0]: types[0]}
    else:
        # Names are equal: Try to find a combined type for each name
        assistants = dict(zip(names, types, strict=False))
        for node in remaining_nodes:
            for a in node.assistants:
                if node.assistants[a] != assistants[a]:
                    assistants[a] = default_types[0]
        combined_node.assistants = assistants

    return combined_node


# ============================================================================ #
# Dialog


class NodeEditDialog(wx.Dialog):
    """Dialog to edit one or several nodes; differing values show as jokers."""

    def __init__(
        self,
        parent: wx.Window | None,
        nodes: Sequence[units.Node],
        is_mmodel: bool = False,
    ) -> None:
        """Set the nodes to edit.

        ``is_mmodel`` means nodes of a meeting model: their date and meeting
        type are neither shown nor changed, and there is no conflict check.
        """
        super().__init__(
            parent,
            -1,
            "",
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.is_mnode = all(isinstance(n, units.MNode) for n in nodes)
        self.is_fnode = all(isinstance(n, units.FNode) for n in nodes)
        self.is_jnode = all(isinstance(n, units.JNode) for n in nodes)

        if self.is_mnode:
            self.SetTitle(
                ngettext(
                    "Edit meeting", "Edit {num} meetings", len(nodes)
                ).format(num=len(nodes))
            )
        elif self.is_fnode:
            self.SetTitle(
                ngettext(
                    "Edit folder", "Edit {num} folders", len(nodes)
                ).format(num=len(nodes))
            )
        elif self.is_jnode:
            self.SetTitle(
                ngettext(
                    "Edit assignment", "Edit {num} assignments", len(nodes)
                ).format(num=len(nodes))
            )
        else:
            self.SetTitle(_("Edit {num} nodes").format(num=len(nodes)))

        # Variables
        self.parent = parent
        self.nodes = nodes
        self.is_mmodel = is_mmodel

        # Build a combined node; it is a deep copy of first node and reset to
        # defaults if necessary
        self.orgnode = build_combined_node(nodes)

        self.node = self.orgnode.get_deepcopy()

        # Widgets
        self.nb = wx.Notebook(self, -1, style=wx.NB_MULTILINE)

        self.win1 = Description(
            self.nb,
            self.node,
            self.nodes,
            self.is_mnode,
            self.is_fnode,
            self.is_jnode,
            is_mmodel,
        )
        self.nb.AddPage(self.win1, _("Description"))

        self.win2 = Participants(self.nb, self.node)
        self.nb.AddPage(self.win2, _("Participants"))

        self.win3 = Comment(self.nb, self.node)
        self.nb.AddPage(self.win3, _("Comment"))

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b2)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.b1, 1, wx.EXPAND | wx.ALL, 5)
        sizer.Add(self.b2, 1, wx.EXPAND | wx.ALL, 5)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.nb, 1, wx.EXPAND | wx.ALL, 3)
        sizer2.Add(sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 3)

        self.nb.SetSelection(_lastpage[0])
        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        fit_notebook_pages(self, self.nb)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def commit(self, evt: wx.CommandEvent) -> None:
        """Apply the changes and close, unless they are refused."""
        value = self.reset_node()
        if value == ID_CANCEL:
            return
        elif value == ID_UNCHANGED:
            evt.SetId(wx.ID_CANCEL)
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        """Remember the page and size, then close."""
        _lastpage[0] = self.nb.GetSelection()
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def reset_node(self) -> int:
        """Apply the changes to all nodes and return a dialog code.

        It is :data:`ID_UPDATE`, :data:`ID_UNCHANGED`, or :data:`ID_CANCEL` if
        refused.
        """
        self.win1.reset_node()
        self.win2.reset_node()
        self.win3.reset_node()

        # Ensure orgnode is also a joker if name was swapped into a joker.
        # Otherwise joker would be set as name, which is wrong.
        if self.node.name[0] == conf.JOKER:
            self.orgnode.name = self.node.name

        is_multi_edit = len(self.nodes) > 1
        attr_names = [
            "dt",
            "mtyp",
            "title",
            "title_id",
            "typ",
            "name",
            "assistants",
            "scheme",
            "study",
            "study_src",
            "study_point",
            "comment",
            "length",
            "gap",
        ]
        cmp_buf = self.orgnode.get_cmp_buffer(
            attr_names, respect_dict_order=True
        )
        cmp_buf_updated = self.node.get_cmp_buffer(
            attr_names, respect_dict_order=True
        )

        if cmp_buf != cmp_buf_updated:
            newidns = []
            if (
                self.is_mnode
                and isinstance(self.node, units.MNode)
                and self.node.get_id() != self.orgnode.get_id()
            ):
                for node in self.nodes:
                    dt = self.node.get_dt()
                    if dt == self.orgnode.get_dt():
                        dt = node.get_dt()
                    elif is_multi_edit:
                        # In multi mode only the time can be changed
                        dt = node.get_dt().replace(
                            hour=dt.hour, minute=dt.minute
                        )
                    mtyp = self.node.mtyp
                    if mtyp == conf.JOKER and isinstance(node, units.MNode):
                        mtyp = node.mtyp
                    idn = (dt, mtyp)
                    existnode = conf.get_active_project().meetings.get(idn)
                    if existnode in (None, node) and idn not in newidns:
                        newidns.append(idn)
                        continue
                    msgdlg = wx.MessageDialog(
                        self,
                        _(
                            "Date or time modification not possible.\nThere is "
                            "already another meeting!"
                        ),
                        _("Date modification forbidden"),
                        wx.OK | wx.ICON_ERROR,
                    )
                    msgdlg.ShowModal()
                    msgdlg.Destroy()
                    return ID_CANCEL

            # Check for warnings and show them in a dialog
            if (
                conf.opt["warning/atNodeDlg"]
                and not self.is_mmodel
                and len(self.nodes) == 1
                and conflictdlg.find_conflicts(self.parent, self.node)
            ):
                return ID_CANCEL

            for i, node in enumerate(self.nodes):
                node_modified = False
                for attr in attr_names:
                    if hasattr(node, attr) and hasattr(self.node, attr):
                        value = getattr(self.orgnode, attr)
                        newvalue = getattr(self.node, attr)

                        # Consider the dict order when comparing
                        if isinstance(value, dict):
                            equal = list(value.items()) == list(
                                newvalue.items()
                            )
                        else:
                            equal = newvalue == value

                        if not equal:
                            if attr == "dt":
                                # Handle dt attribute more specifically.
                                newvalue = newidns[i][0]
                            elif attr == "assistants":
                                # Handle assistants attribute more specifically.
                                assistants = {}
                                for name, typ in newvalue.items():
                                    if ubase.joinname(name) == conf.JOKER:
                                        assistants.update(node.assistants)
                                        if typ != conf.JOKER:
                                            for a in node.assistants:
                                                assistants[a] = typ
                                    elif typ == conf.JOKER:
                                        # Keep the own type
                                        assistants[name] = node.assistants.get(
                                            name, 0
                                        )
                                    else:
                                        assistants[name] = typ
                                newvalue = assistants
                            setattr(node, attr, newvalue)
                            node_modified = True

                # Reset notify state too, if a future-date node was changed
                if node_modified and node.is_dt_in_future():
                    node.notified = []

            return ID_UPDATE
        return ID_UNCHANGED


class Description(wx.Panel):
    """Page for date, types, title, length, scheme and study."""

    def __init__(
        self,
        parent: wx.Notebook,
        node: units.Node,
        nodes: Sequence[units.Node],
        is_mnode: bool,
        is_fnode: bool,
        is_jnode: bool,
        is_mmodel: bool = False,
    ) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.node = node
        self.nodes = nodes
        self.is_mnode = is_mnode
        self.is_fnode = is_fnode
        self.is_jnode = is_jnode
        self.is_mmodel = is_mmodel

        # They are filled later
        self.mtypes: list[int | str | None] = []
        self.atypes: list[int | str] = []

        # Detect common time for [multiple] nodes
        common_time = datetime.time(0, 0)
        if self.is_mnode:
            times = sorted(n.get_dt().time() for n in self.nodes)
            if times[0] == times[-1]:
                common_time = times[0]
        elif len(self.nodes) == 1:
            common_time = self.node.get_exact_dt().time()

        #
        stbox1 = wx.StaticBox(self, -1, _("Date and Meeting type"))
        theme.set_fg(stbox1, "FG_COLOR_TITLE")
        self.st1 = wx.StaticText(stbox1, -1, "")
        self.st1.SetMinSize(
            (max(self.st1.GetTextExtent(d)[0] for d in conf.DAYABBR), -1)
        )
        self.st1.Show(len(self.nodes) == 1)
        self.dpc1 = DatePickerCtrl(
            stbox1, -1, self.node.get_wx_dt(), style=wx.adv.DP_DROPDOWN
        )
        self.dpc1.Show(len(self.nodes) == 1)
        self.dpc1.Bind(wx.adv.EVT_DATE_CHANGED, self.date_changed)

        self.tc1 = wx.TextCtrl(
            stbox1, -1, conf.JOKER, style=wx.TE_RICH2 | wx.TE_READONLY
        )
        self.tc1.Show(len(self.nodes) > 1)
        if len(self.nodes) > 1:
            theme.set_bg(self.tc1, "BG_COLOR_MULTI_VALUES")

        self.timectrl = TimePickerCtrl(
            stbox1, size=(-1, -1), style=wx.adv.TP_DEFAULT
        )
        self.timectrl.SetTime(common_time.hour, common_time.minute, 0)
        self.common_hm = (common_time.hour, common_time.minute)
        self.Bind(wx.adv.EVT_TIME_CHANGED, self.time_changed, self.timectrl)
        self.date_changed(None)

        self.cmb1 = BitmapComboBox(stbox1, -1, "", style=wx.CB_READONLY)
        self.build_mtype_list()

        #
        stbox2 = wx.StaticBox(self, -1, _("Type, Title and Length"))
        theme.set_fg(stbox2, "FG_COLOR_TITLE")
        self.cmb2 = BitmapComboBox(stbox2, -1, "", style=wx.CB_READONLY)

        self.tc2 = wx.TextCtrl(
            stbox2,
            -1,
            self.node.title,
            size=dlu(self, (140, -1)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        if self.node.title == conf.JOKER:
            theme.set_bg(self.tc2, "BG_COLOR_MULTI_VALUES")
        self.tc2.Bind(wx.EVT_TEXT, self.title_changed)

        bmp = imglib.bundle(r"stopwatch")
        length = self.node.length[1] or str(self.node.length[0])
        self.sb1 = wx.StaticBitmap(stbox2, -1, bmp)
        self.tc3 = wx.TextCtrl(
            stbox2, -1, length, size=dlu(self, (50, -1)), style=wx.TE_RIGHT
        )
        self.tc3.SetToolTip(_("Length (in minutes)"))
        self.tc3.Bind(wx.EVT_KEY_DOWN, self.key_own_spin_ctrl)
        # The height is given by the sizer (same as the text control)
        self.spinb2 = wx.SpinButton(
            stbox2, -1, style=wx.SP_VERTICAL | wx.SP_WRAP
        )
        self.spinb2.Bind(wx.EVT_SPIN_UP, self.spin_button2_up)
        self.spinb2.Bind(wx.EVT_SPIN_DOWN, self.spin_button2_down)
        if length == conf.JOKER:
            theme.set_bg(self.tc3, "BG_COLOR_MULTI_VALUES")

        bmp = imglib.bundle(r"topic-catalog")
        self.btn_title = wx.Button(stbox2, -1, style=wx.BU_EXACTFIT)
        self.btn_title.SetToolTip(_("Choose title from topic catalogue"))
        self.btn_title.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.choose_title, self.btn_title)

        self.st_gap = wx.StaticText(stbox2, -1, _("Extra:"))
        self.sc1 = wx.SpinCtrl(
            stbox2,
            -1,
            min=-1 if self.node.gap == -1 else 0,
            max=60,
            initial=self.node.gap,
        )
        self.sc1.SetToolTip(
            _("Extra distance to the next assignment (in minutes)")
        )
        self.sc1.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc1.GetSizeFromTextSize(
                    self.sc1.GetTextExtent("0" * 2).width
                ).width,
                -1,
            )
        )
        if self.node.gap == -1:
            theme.set_bg(self.sc1, "BG_COLOR_MULTI_VALUES")

        #
        stbox3 = wx.StaticBox(self, -1, _("Scheme"))
        theme.set_fg(stbox3, "FG_COLOR_TITLE")
        self.tc4 = wx.TextCtrl(
            stbox3,
            -1,
            self.node.scheme,
            size=dlu(self, (-1, 40)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        if self.node.scheme == conf.JOKER:
            theme.set_bg(self.tc4, "BG_COLOR_MULTI_VALUES")

        #
        stbox4 = wx.StaticBox(self, -1, _("Study"))
        theme.set_fg(stbox4, "FG_COLOR_TITLE")
        self.build_atype_list()
        self.tc5 = wx.TextCtrl(
            stbox4, -1, "", style=wx.TE_RICH2 | wx.TE_READONLY
        )

        bmp = imglib.bundle(r"study-edit")
        self.btn_study = wx.Button(stbox4, -1, style=wx.BU_EXACTFIT)
        self.btn_study.SetToolTip(_("Edit study"))
        self.btn_study.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.edit_study, self.btn_study)
        self.btn_study.Enable(self.is_jnode)
        if self.is_jnode and isinstance(self.node, units.JNode):
            self.tc5.SetValue(self.node.get_study_str(mode=2))
            if conf.JOKER in (
                self.node.study_src,
                self.node.study,
                self.node.study_point,
            ):
                theme.set_bg(self.tc5, "BG_COLOR_MULTI_VALUES")

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer.Add(self.dpc1, 0, wx.EXPAND | wx.RIGHT, 0)
        sizer.Add(self.tc1, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer.Add(self.timectrl, 0, wx.EXPAND | wx.RIGHT, 0)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 2)
        if not self.is_mnode:
            for win in [self.dpc1, self.timectrl, self.cmb1]:
                win.Enable(False)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.sb1, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 2)
        sizer2.Add(self.tc3, 0, wx.EXPAND | wx.LEFT, 2)
        sizer2.Add(self.spinb2, 0, wx.EXPAND | wx.LEFT, 1)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.btn_title, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer3.Add(wx.Size(), 1, wx.EXPAND | wx.ALL, 0)
        sizer3.Add(self.st_gap, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer3.Add(self.sc1, 0, wx.EXPAND | wx.ALL, 0)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer2, 0, wx.EXPAND | wx.BOTTOM, 2)
        sizer4.Add(sizer3, 0, wx.EXPAND | wx.ALL, 0)

        sizer5 = wx.BoxSizer(wx.HORIZONTAL)
        sizer5.Add(self.tc2, 1, wx.EXPAND | wx.RIGHT, 2)
        sizer5.Add(sizer4, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer6 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer6.Add(self.cmb2, 0, wx.EXPAND | wx.BOTTOM, 2)
        sizer6.Add(sizer5, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer7 = wx.StaticBoxSizer(stbox3, wx.VERTICAL)
        sizer7.Add(self.tc4, 1, wx.EXPAND | wx.ALL, 0)

        sizer8 = wx.StaticBoxSizer(stbox4, wx.HORIZONTAL)
        sizer8.Add(self.tc5, 1, wx.EXPAND | wx.ALL, 0)
        sizer8.Add(self.btn_study, 0, wx.EXPAND | wx.ALL, 0)

        sizer9 = wx.BoxSizer(wx.VERTICAL)
        sizer9.Add(sizer, 0, wx.EXPAND | wx.ALL, 5)
        sizer9.Add(sizer6, 0, wx.EXPAND | wx.ALL, 5)
        sizer9.Add(sizer7, 1, wx.EXPAND | wx.ALL, 5)
        sizer9.Add(sizer8, 0, wx.EXPAND | wx.ALL, 5)

        sizer9.Show(sizer, not self.is_mmodel)

        self.SetSizer(sizer9)

    # ========== #

    def key_own_spin_ctrl(self, evt: wx.KeyEvent) -> None:
        """Change the length with the arrow keys."""
        key = evt.GetKeyCode()
        if key in (wx.WXK_UP, wx.WXK_NUMPAD_UP):
            self.spin_button2_up(evt)
        elif key in (wx.WXK_DOWN, wx.WXK_NUMPAD_DOWN):
            self.spin_button2_down(evt)
        else:
            evt.Skip()

    def date_changed(self, evt: wx.adv.DateEvent | None) -> None:
        """Show the weekday of the date."""
        self.st1.SetLabel(ubase.uts(self.get_full_dt(), "%a"))
        if evt:
            evt.Skip()

    def time_changed(self, evt: wx.adv.DateEvent) -> None:
        """Reset the seconds to zero."""
        value = self.timectrl.GetTime()
        if value[2] != 0:
            # Ignore the seconds; always reset them to zero.
            self.timectrl.SetTime(*value[:2], 0)
        evt.Skip()

    def title_changed(self, evt: wx.CommandEvent) -> None:
        """Drop the topic id; a typed title is not from the catalogue."""
        self.node.title_id = 0
        evt.Skip()

    def spin_button2_down(self, evt: wx.SpinEvent | wx.KeyEvent) -> None:
        """Shorten the length by a minute."""
        self.change_length(-1)
        evt.Skip()

    def spin_button2_up(self, evt: wx.SpinEvent | wx.KeyEvent) -> None:
        """Lengthen the length by a minute."""
        self.change_length(1)
        evt.Skip()

    def choose_title(self, evt: wx.CommandEvent | None) -> None:
        """Let the user choose the title from the topic catalogue."""
        dlg = topicdlg.TopicChoiceDialog(self, self.node)
        if dlg.ShowModal() == wx.ID_OK:
            self.node.title = dlg.get_selected_topic()
            self.node.title_id = dlg.get_selected_topic_id()
            self.tc2.ChangeValue(self.node.title)
        dlg.Destroy()

    def edit_study(self, evt: wx.CommandEvent | None) -> None:
        """Let the user choose the study of a part."""
        if not isinstance(self.node, units.JNode):
            return

        # Update the node.typ from temporary working node
        self.node.typ = self.atypes[self.cmb2.GetSelection()]

        student = units.get_student2node(self.node.name)

        dlg = studyeditdlg.StudyEditDialog(self, student, self.node)
        if dlg.ShowModal() == wx.ID_OK:
            self.node.set_study_id(dlg.get_selected_study_id())
            self.tc5.SetValue(self.node.get_study_str(mode=2))

        dlg.Destroy()

    # ========== #

    def change_length(self, inc: int) -> None:
        """Change the minutes in the length text by ``inc``."""
        lstring = self.tc3.GetValue().strip() or ((inc < 0 and "1") or "0")
        try:
            minutes = int(lstring)
        except ValueError:
            minutes = ubase.get_minutes2str(lstring)

        newminutes = minutes + inc
        if newminutes > -1:
            minutes, newminutes = str(minutes), str(newminutes)
            start = lstring.rfind(minutes)
            if start != -1:
                end = start + len(minutes)
                newlstring = lstring[:start] + newminutes + lstring[end:]
                if newlstring != lstring:
                    ins_point = self.tc3.GetInsertionPoint()
                    self.tc3.SetValue(newlstring)
                    self.tc3.SetInsertionPoint(ins_point)

    def build_mtype_list(self) -> None:
        """Fill the meeting type box; select the node's type."""
        curtyp = self.node.get_mtyp()
        defaults = conf.MEETING_TYPES
        self.mtypes = [0, *sorted(defaults)]
        self.mtypes.extend(conf.get_active_project().mmodels.get_types())
        if curtyp not in self.mtypes:
            self.mtypes.append(curtyp)

        sel = self.mtypes.index(curtyp)
        items = [str(defaults.get(t, t) or "") for t in self.mtypes]

        bmp = imglib.bundle(r"mnode")
        ubase.set_combo_box_items(self.cmb1, items, sel, bmp)

    def build_atype_list(self) -> None:
        """Fill the assignment type box; select the node's type."""
        curtyp = self.node.typ
        defaults = conf.ASSIGNMENT_TYPES
        projecttypes = conf.get_active_project().properties["categories"].atypes
        self.atypes = [0] + [k for k, v in projecttypes.items() if v]
        if curtyp not in self.atypes:
            self.atypes.append(curtyp)

        sel = self.atypes.index(curtyp)
        items = [str(defaults.get(t, t) or "") for t in self.atypes]

        bmp = imglib.bundle(r"atype")
        ubase.set_combo_box_items(self.cmb2, items, sel, bmp)

    def get_hm_tuple(self) -> tuple[int, int]:
        """Return the chosen (hour, minute)."""
        value = self.timectrl.GetTime()
        hm = value[:2]
        return hm

    def get_full_dt(
        self, dt: datetime.datetime | None = None
    ) -> datetime.datetime:
        """Return ``dt``, or the chosen date, at the chosen time."""
        if dt is None:
            dt = ubase.conv_wxdt2pydt(self.dpc1.GetValue())
        h, m = self.get_hm_tuple()
        return dt.replace(hour=h, minute=m)

    def reset_node(self) -> None:
        """Write the inputs to the working node; studies are set already."""
        self.node.title = self.tc2.GetValue().strip()
        self.node.typ = self.atypes[self.cmb2.GetSelection()]
        self.node.scheme = self.tc4.GetValue().rstrip()
        self.node.reset_length(self.tc3.GetValue().strip())
        self.node.gap = int(self.sc1.GetValue())
        if (
            self.is_mnode
            and not self.is_mmodel
            and isinstance(self.node, units.MNode)
        ):
            # Several meetings share only the time
            if len(self.nodes) == 1 or self.get_hm_tuple() != self.common_hm:
                self.node.dt = self.get_full_dt()
            mtyp = self.mtypes[self.cmb1.GetSelection()]
            if mtyp is not None:  # a meeting always has a type
                self.node.mtyp = mtyp


class Participants(wx.Panel):
    """Page for the student and assistants."""

    def __init__(self, parent: wx.Notebook, node: units.Node) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.node = node

        self.namepanel = nameeditdlg.NameEditPanel(self, self.node)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.namepanel, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer)

    # ========== #

    def reset_node(self) -> None:
        """Drop the empty assistant; the panel set the rest already."""
        self.node.assistants.pop(("", ""), None)


class Comment(wx.Panel):
    """Page for the comment."""

    def __init__(self, parent: wx.Notebook, node: units.Node) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.node = node

        stbox1 = wx.StaticBox(self)

        self.tc1 = wx.TextCtrl(
            stbox1,
            -1,
            self.node.comment,
            size=dlu(self, (-1, 25)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        if self.node.comment == conf.JOKER:
            theme.set_bg(self.tc1, "BG_COLOR_MULTI_VALUES")

        sizer = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer.Add(self.tc1, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(sizer, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer2)

    # ========== #

    def reset_node(self) -> None:
        """Write the comment to the working node."""
        self.node.comment = self.tc1.GetValue().rstrip()
