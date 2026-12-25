"""The conflict check and its warning dialog."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.core import units
from tmorganizer.ui import baselist, imglib
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.core.units import Name, Node, Student

COLUMNS = (
    baselist.Column(
        _("Date"),
        75,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.n.get_exact_dt_str(conf.DT_FORM_NODE),
        sorter=[lambda d: d.n.get_exact_dt(), lambda d: d.get_name2typ()],
    ),
    baselist.Column(
        _("Title"),
        25,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.n.get_trimmed_title(t_mode=2),
        sorter=lambda d: d.n.title,
    ),
    baselist.Column(
        _("Type"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.n.get_type_str(),
        sorter=lambda d: d.n.get_type_str(),
    ),
    baselist.Column(
        _("Name"),
        60,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_name2typ(),
        sorter=lambda d: d.name,
    ),
    baselist.Column(
        _("Warning/Note"),
        100,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_conflict_msg(),
        sorter=lambda d: d.ctyp,
    ),
)

# ============================================================================ #
# Conflict list and dialog


class ConflictData:
    """One conflict of a node and a name."""

    def __init__(
        self,
        ctyp: int,
        node: Node,
        name: Name,
        is_assistant: bool,
        student: Student | None = None,
    ) -> None:
        """Set the conflict type and who is concerned.

        ``ctyp`` is one of the :data:`conf.CONFLICT_TYPES`. With
        ``is_assistant``, the name is an assistant of the node. ``student`` is
        `None` if the name is unknown.
        """
        self.ctyp = ctyp
        self.n = node
        self.name = name
        self.is_assistant = is_assistant
        self.student = student

    # ========== #

    def get_name2typ(self) -> str:
        """Return the name; family conflicts bracket the family name."""
        if self.ctyp == 2:
            name = (f"[{self.name[0]}]", self.name[1])
        else:
            name = self.name
        return ubase.dispname(name)

    def get_conflict_msg(self) -> str:
        """Return the warning text, with absence or allocation message."""
        if self.ctyp < 3:
            return conf.CONFLICT_TYPES[self.ctyp]
        elif self.ctyp == 3 and self.student:
            absence = self.student.get_absence(self.n.get_dt())
            if absence is None:
                return ""
            start, end, comment = absence
            date1 = ubase.uts(start, conf.DATE_FORM_STD)
            date2 = ubase.uts(end, conf.DATE_FORM_STD)
            msg = comment or _("Student absent")
            if date1 == date2:
                msg += f" ({date1})"
            else:
                msg += f" ({date1} {conf.SYM_RANGE} {date2})"
            return conf.CONFLICT_TYPES[self.ctyp].format(msg=msg)
        elif self.ctyp == 4 and self.student:
            return conf.CONFLICT_TYPES[self.ctyp].format(msg=self.student.amsg)
        return ""


class ConflictList(baselist.BaseList[ConflictData]):
    """List of conflicts with an icon per conflict type."""

    def __init__(self, parent: ConflictDialog) -> None:
        super().__init__(
            parent,
            COLUMNS,
            size=dlu(parent, (200, 105)),
            style=wx.LC_SINGLE_SEL,
        )

        self.set_auto_resize_columns(4)
        self.set_sort_state(0, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        mnemonic = ""
        if data.is_assistant:
            mnemonic += "-link"

        if data.ctyp == 1:
            return imglib.pos(r"warn-period" + mnemonic)
        elif data.ctyp == 2:
            return imglib.pos(r"warn-family" + mnemonic)
        elif data.ctyp == 3:
            return imglib.pos(r"warn-absence" + mnemonic)
        elif data.ctyp == 4:
            return imglib.pos(r"alloc-hint" + mnemonic)
        return -1  # no image


class ConflictDialog(wx.Dialog):
    """Dialog that shows the conflicts and asks whether to allocate."""

    def __init__(
        self, parent: wx.Window, title: str, conflicts: list[ConflictData]
    ) -> None:
        super().__init__(
            parent,
            -1,
            size=(-1, -1),
            pos=(-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.SetTitle(title)

        self.parent = parent
        self.conflicts = conflicts

        self.conflictlist = ConflictList(self)

        bmp = imglib.bundle(r"state-warning")
        self.sb1 = wx.StaticBitmap(self, -1, bmp)
        self.st1 = wx.StaticText(
            self, -1, _("Check the list of possible conflicts!")
        )

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Allocate"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.sb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.RIGHT, 20)
        sizer2.Add(wx.Size(), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer2.Add(self.btn_ok, 0, wx.EXPAND | wx.RIGHT, 5)
        sizer2.Add(self.btn_close, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(self.conflictlist, 1, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer3)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        self.conflictlist.update_list(conflicts)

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


# ============================================================================ #
# Conflict detection


def find_conflicts(
    parent: wx.Window | None, *newnodes: Node, **kwargs: bool
) -> bool:
    """Return `True` if a conflict stops the allocation of ``newnodes``.

    Pass one node to allocate or two to swap; more raise a :exc:`ValueError`.
    Without ``parent``, any conflict stops it; else the user decides in a
    dialog. The option 'ign_amsg' in ``kwargs`` ignores the allocation messages.
    """
    ign_amsg = kwargs.get("ign_amsg")
    if len(newnodes) > 2:
        raise ValueError("More than 2 nodes currently not supported!")

    names2newnode = []
    for newnode in newnodes:
        names = {**{newnode.name: 1}, **newnode.assistants}  # all names

        # Check, if only newly assigned names should be used; a node without a
        # meeting has no old names.
        if not conf.opt["warning/forAssigned"] and newnode.parent:
            oldnode = None
            top = newnode.get_top()
            if isinstance(top, units.MNode):
                oldnode = conf.get_active_project().meetings.get_node(
                    top.get_id(), newnode.get_index()
                )
            if oldnode:
                names = {}
                if newnode.name != oldnode.name:
                    names[newnode.name] = 1
                for assistant in newnode.assistants:
                    if assistant not in oldnode.assistants:
                        names[assistant] = 1

        names.pop(("", ""), None)  # remove empty name
        names2newnode.append((names, newnode))

    # Set conflict buffers; a set of tuples according to the arguments
    # of class ConflictData()
    conflicts1 = set()
    conflicts2 = set()
    conflicts3 = set()
    conflicts4 = set()

    wperiod = conf.opt["warning/period"]
    for names, newnode in names2newnode:
        dt = newnode.get_dt()
        min_dt = dt - datetime.timedelta(wperiod)
        max_dt = dt + datetime.timedelta(wperiod)
        students = [
            conf.get_active_project().students.get(name) for name in names
        ]

        for node in conf.get_active_project().meetings.get_nodes2period(
            min_dt, max_dt
        ):
            if node in newnodes:
                continue  # avoid checking nodes to themselves

            for name in names:
                if conf.opt["warning/stdntInPeriod"] and name == node.name:
                    conflicts1.add((node, name, False))

                if (
                    conf.opt["warning/assistInPeriod"]
                    and name in node.assistants
                ):
                    conflicts1.add((node, name, True))

                if node.get_dt() == dt:
                    if (
                        conf.opt["warning/familyNameToStdnt"]
                        and name[0] == node.name[0]
                    ):
                        conflicts2.add((node, node.name, False))

                    if conf.opt["warning/familyNameToAssist"]:
                        for a in node.assistants:
                            if name[0] == a[0]:
                                conflicts2.add((node, a, True))

        for student in students:
            if not student:
                continue
            name = student.name

            if student.get_absence(dt):
                if name == newnode.name:
                    conflicts3.add((newnode, name, False, student))
                if name in newnode.assistants:
                    conflicts3.add((newnode, name, True, student))

            if not ign_amsg and student.amsg:
                if conf.opt["warning/stdntAllocMsg"] and name == newnode.name:
                    conflicts4.add((newnode, name, False, student))
                if (
                    conf.opt["warning/assistAllocMsg"]
                    and name in newnode.assistants
                ):
                    conflicts4.add((newnode, name, True, student))

    # Purge duplicates and combine conflicts
    conflictdata = [ConflictData(1, *conflict) for conflict in conflicts1]
    for conflict in conflicts2:
        if conflict not in conflicts1:
            conflictdata.append(ConflictData(2, *conflict))
    for conflict in conflicts3:
        conflictdata.append(ConflictData(3, *conflict))
    for conflict in conflicts4:
        conflictdata.append(ConflictData(4, *conflict))

    if conflictdata:
        if parent is None:
            return True
        if len(newnodes) == 2:
            title = _("Warnings when swapping")
        else:
            title = _("Warnings when allocating")

        dlg = ConflictDialog(parent, title, conflictdata)
        answer = dlg.ShowModal()
        dlg.Destroy()
        if answer != wx.ID_OK:
            return True

    return False
