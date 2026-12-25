"""A dialog to create or edit one or many students."""

from typing import cast

import wx
from ablib.ui import theme
from ablib.ui.scaling import dlu, fit_notebook_pages
from wx.lib import scrolledpanel

from tmorganizer import conf, ui
from tmorganizer.core import units
from tmorganizer.ui import imglib
from tmorganizer.utils import ubase

# Button return values
ID_CANCEL = 0
ID_UPDATE = 1
ID_UNCHANGED = 2

_lastpage = [0]

# ============================================================================ #
# Helpers


def get_prio_string(prio_id: int) -> str:
    """Return the label of priority step ``prio_id``; -31 is mixed."""
    if prio_id == -31:
        label = "*"
    elif not prio_id:
        label = "[ " + _("Standard") + " ]"
    else:
        label = f"[{prio_id * 10:+d}%]"
    return label


def build_combined_student(students: list[units.Student]) -> units.Student:
    """Return the only student, or a new one with jokers for differences."""
    if len(students) <= 1:
        return students[0]

    combined_student = units.Student()
    for attr, default in (
        ("afname", conf.JOKER),
        ("male", wx.CHK_UNDETERMINED),
        ("female", wx.CHK_UNDETERMINED),
        ("extern", wx.CHK_UNDETERMINED),
        ("congregation", conf.JOKER),
        ("phone_no", conf.JOKER),
        ("mailto", conf.JOKER),
        ("mode", conf.JOKER),
        ("aprio", -310),
        ("amsg", conf.JOKER),
        ("comment", conf.JOKER),
    ):
        cur_value = getattr(students[0], attr)
        setattr(combined_student, attr, cur_value)
        for student in students[1:]:
            value = getattr(student, attr)
            if value != cur_value:
                setattr(combined_student, attr, default)
                break

    return combined_student


def build_combined_student_groups(
    students: list[units.Student],
) -> dict[int | str, int | None]:
    """Return {group: state}; mixed groups are undetermined."""
    categories = conf.get_active_project().properties.get("categories")
    groups = dict.fromkeys(categories.sgroups)
    for group in groups:
        for student in students:
            state = groups[group]
            if state == wx.CHK_UNDETERMINED:
                break
            newstate = bool(group in student.groups)
            if state is not None and state != newstate:
                groups[group] = wx.CHK_UNDETERMINED
                break
            groups[group] = newstate

    return groups


# ============================================================================ #
# Dialog


class StudentEditDialog(wx.Dialog):
    """Dialog to create or edit students; mixed values show as jokers."""

    def __init__(
        self,
        parent: wx.Window | None,
        students: list[units.Student],
        title: str = pgettext("Singular", "Edit student"),
        duplicate: bool = False,
        style: int = wx.DEFAULT_DIALOG_STYLE,
    ) -> None:
        """Fill the fields with the values of ``students``.

        ``duplicate`` means that the student is a copy, so it is always new.
        """
        super().__init__(parent, -1, title, (-1, -1), (-1, -1), style=style)
        self.SetIcon(ui.get_main_frame().GetIcon())

        # Variables
        self.parent = parent
        self.students = students
        self.duplicate = duplicate

        self.title_base = title
        self.reset_title(ubase.dispname(self.students[0].name))

        # Build a combined student; it is reset to defaults if necessary
        self.student = build_combined_student(students)

        # {group: True, False or wx.CHK_UNDETERMINED} to edit many students
        groups = build_combined_student_groups(students)

        if len(self.students) <= 1 and not self.student.name[0]:
            _lastpage[0] = 0

        # Widgets
        self.nb = wx.Notebook(self, -1, style=wx.NB_MULTILINE)

        self.win1 = Student(self.nb, self.student)
        self.nb.AddPage(self.win1, _("Student"))

        self.win2 = StudentGroups(self.nb, self.student, groups)
        self.nb.AddPage(self.win2, _("Group"))

        self.win3 = StudentAllocation(self.nb, self.student)
        self.nb.AddPage(self.win3, _("Allocation"))

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b2)

        if len(self.students) > 1:
            self.win1.enable_name_fields(False)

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

        self.CenterOnParent()

    # ========== #

    def commit(self, evt: wx.CommandEvent) -> None:
        """Apply the changes and close, unless they are refused."""
        value = self.reset_students()
        if value == ID_CANCEL:
            return
        elif value == ID_UNCHANGED:
            evt.SetId(wx.ID_CANCEL)
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        """Remember the page, then close."""
        _lastpage[0] = self.nb.GetSelection()
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def reset_title(self, name: str = "") -> None:
        """Show ``name``, or the number of students, in the title."""
        if len(self.students) > 1:
            title = ngettext(
                "Edit student", "Edit {num} students", len(self.students)
            ).format(num=len(self.students))
        elif not name.strip():
            title = self.title_base
        else:
            title = f"{self.title_base} - {name}"
        self.SetTitle(title)

    def reset_students(self) -> int:
        """Apply the changes and return a dialog code; mixed values stay.

        It is :data:`ID_UPDATE`, :data:`ID_UNCHANGED`, or :data:`ID_CANCEL` if
        refused.
        """
        (
            name,
            afname,
            male,
            female,
            extern,
            congregation,
            phone_no,
            mailto,
            comment,
        ) = self.win1.get_values()
        name = (ubase.validname(name[0]), ubase.validname(name[1]))
        groups = self.win2.get_values()
        mode, aprio, amsg = self.win3.get_values()

        is_changed = ID_UNCHANGED
        if len(self.students) == 1:
            if not name[0]:
                msgdlg = wx.MessageDialog(
                    self,
                    _("Student has no name!"),
                    _("Error"),
                    wx.OK | wx.ICON_ERROR,
                )
                msgdlg.ShowModal()
                msgdlg.Destroy()
                return ID_CANCEL

            oldname = self.student.name
            temp_student = units.Student(name)  # temporary student
            if (
                self.duplicate or temp_student != self.student
            ) and conf.get_active_project().students.has(temp_student):
                msgdlg = wx.MessageDialog(
                    self,
                    _("Student exists already!"),
                    _("Error"),
                    wx.OK | wx.ICON_ERROR,
                )
                msgdlg.ShowModal()
                msgdlg.Destroy()
                return ID_CANCEL

            cmp_attr = self.student.get_cmp_buffer()
            self.student.name = name
            self.student.afname = afname
            self.student.male = bool(male)
            self.student.female = bool(female)
            self.student.extern = bool(extern)
            self.student.congregation = congregation
            self.student.phone_no = phone_no
            self.student.mailto = mailto
            if isinstance(mode, int):  # no joker for a single student
                self.student.mode = mode
            self.student.groups = {g for g, s in groups.items() if s}
            self.student.aprio = aprio
            self.student.amsg = amsg
            self.student.comment = comment

            cmp_attr_updated = self.student.get_cmp_buffer()
            if self.duplicate or cmp_attr != cmp_attr_updated:
                is_changed = ID_UPDATE

            if (
                not self.duplicate
                and oldname[0]
                and self.student.name != oldname
            ):
                msgdlg = wx.MessageDialog(
                    self,
                    _(
                        "Student name would be changed.\n"
                        "Synchronize affected assignments?"
                    ),
                    _("Synchronize?"),
                    wx.YES_NO | wx.ICON_INFORMATION,
                )
                if msgdlg.ShowModal() == wx.ID_YES:
                    conf.get_active_project().meetings.change_name(
                        oldname, self.student.name
                    )
                    conf.get_active_project().mmodels.change_name(
                        oldname, self.student.name
                    )
                msgdlg.Destroy()

        else:
            # Set new attributes; only the changed ones
            for student in self.students:
                if is_changed == ID_UNCHANGED:
                    cmp_attr = student.get_cmp_buffer()

                if afname != conf.JOKER:
                    student.afname = afname
                if male != wx.CHK_UNDETERMINED:
                    student.male = bool(male)
                if female != wx.CHK_UNDETERMINED:
                    student.female = bool(female)
                if extern != wx.CHK_UNDETERMINED:
                    student.extern = bool(extern)
                if congregation != conf.JOKER:
                    student.congregation = congregation
                if phone_no != conf.JOKER:
                    student.phone_no = phone_no
                if mailto != conf.JOKER:
                    student.mailto = mailto
                if isinstance(mode, int):  # no joker
                    student.mode = mode
                if aprio > -310:
                    student.aprio = aprio
                if amsg != conf.JOKER:
                    student.amsg = amsg
                if comment != conf.JOKER:
                    student.comment = comment

                newgroups = set()
                for group, state in groups.items():
                    if state != wx.CHK_UNDETERMINED:
                        if state:
                            newgroups.add(group)
                    elif group in student.groups:
                        newgroups.add(group)
                student.groups = newgroups

                if is_changed == ID_UNCHANGED:
                    cmp_attr_updated = student.get_cmp_buffer()
                    if cmp_attr != cmp_attr_updated:
                        is_changed = ID_UPDATE

        return is_changed


# ============================================================================ #
# Pages


class Student(wx.Panel):
    """Page for name, gender, congregation and contact data."""

    def __init__(self, parent: wx.Notebook, student: units.Student) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.student = student

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.st1 = wx.StaticText(stbox1, -1, _("Name:"))
        self.tc1 = wx.TextCtrl(
            stbox1, -1, self.student.name[0], size=(-1, -1), style=wx.TE_RICH2
        )
        self.tc1.Bind(wx.EVT_TEXT, self.change_name)

        self.st2 = wx.StaticText(stbox1, -1, _("Firstname:"))
        self.tc2 = wx.TextCtrl(
            stbox1, -1, self.student.name[1], size=(-1, -1), style=wx.TE_RICH2
        )
        self.tc2.Bind(wx.EVT_TEXT, self.change_name)

        self.st3 = wx.StaticText(stbox1, -1, _("Abbr.:"))
        self.tc3 = wx.TextCtrl(
            stbox1,
            -1,
            self.student.afname,
            size=dlu(self, (40, -1)),
            style=wx.TE_RICH2,
        )
        self.tc3.Bind(wx.EVT_TEXT, self.mark_used_abbrev)
        self.mark_used_abbrev()
        if self.student.afname == conf.JOKER:
            theme.set_bg(self.tc3, "BG_COLOR_MULTI_VALUES")

        bmp = imglib.bundle(r"abbreviate")
        self.btn_gen_af = wx.Button(stbox1, -1, style=wx.BU_EXACTFIT)
        self.btn_gen_af.SetToolTip(_("Auto-generate abbreviated firstname"))
        self.btn_gen_af.SetBitmap(bmp)
        self.Bind(
            wx.EVT_BUTTON, self.gen_firstname_abbreviation, self.btn_gen_af
        )

        stbox2 = wx.StaticBox(stbox1, -1, "")
        style = wx.CHK_3STATE
        if self.student.male == wx.CHK_UNDETERMINED:
            style = style | wx.CHK_ALLOW_3RD_STATE_FOR_USER
        self.cb1 = wx.CheckBox(stbox2, -1, _("Male"), style=style)
        self.cb1.Set3StateValue(self.student.male)
        self.Bind(wx.EVT_CHECKBOX, self.check_box, self.cb1)

        style = wx.CHK_3STATE
        if self.student.female == wx.CHK_UNDETERMINED:
            style = style | wx.CHK_ALLOW_3RD_STATE_FOR_USER
        self.cb2 = wx.CheckBox(stbox2, -1, _("Female"), style=style)
        self.cb2.Set3StateValue(self.student.female)
        self.Bind(wx.EVT_CHECKBOX, self.check_box, self.cb2)

        self.st4 = wx.StaticText(stbox1, -1, _("Congregation:"))
        self.tc4 = wx.TextCtrl(
            stbox1,
            -1,
            self.student.congregation,
            size=(-1, -1),
            style=wx.TE_RICH2,
        )
        if self.student.congregation == conf.JOKER:
            theme.set_bg(self.tc4, "BG_COLOR_MULTI_VALUES")

        style = wx.CHK_3STATE
        if self.student.extern == wx.CHK_UNDETERMINED:
            style = style | wx.CHK_ALLOW_3RD_STATE_FOR_USER
        self.cb3 = wx.CheckBox(stbox1, -1, _("Extern"), style=style)
        self.cb3.SetToolTip(
            _("Student is considered to be from another congregation.")
        )
        self.cb3.Set3StateValue(self.student.extern)

        bmp = imglib.bundle(r"properties-apply")
        self.btn_apply_fpp = wx.Button(stbox1, -1, style=wx.BU_EXACTFIT)
        self.btn_apply_fpp.SetToolTip(
            _("Apply the congregation from project properties")
        )
        self.btn_apply_fpp.SetBitmap(bmp)
        self.Bind(
            wx.EVT_BUTTON, self.apply_from_proj_properties, self.btn_apply_fpp
        )

        self.st5 = wx.StaticText(stbox1, -1, _("Phone no.:"))
        self.tc5 = wx.TextCtrl(
            stbox1, -1, self.student.phone_no, size=(-1, -1), style=wx.TE_RICH2
        )
        if self.student.phone_no == conf.JOKER:
            theme.set_bg(self.tc5, "BG_COLOR_MULTI_VALUES")

        self.st6 = wx.StaticText(stbox1, -1, _("E-Mail:"))
        self.tc6 = wx.TextCtrl(
            stbox1, -1, self.student.mailto, size=(-1, -1), style=wx.TE_RICH2
        )
        if self.student.mailto == conf.JOKER:
            theme.set_bg(self.tc6, "BG_COLOR_MULTI_VALUES")

        self.st7 = wx.StaticText(stbox1, -1, _("Comment:"))
        self.tc7 = wx.TextCtrl(
            stbox1,
            -1,
            self.student.comment,
            size=dlu(self, (200, 35)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        if self.student.comment == conf.JOKER:
            theme.set_bg(self.tc7, "BG_COLOR_MULTI_VALUES")

        # Sizing
        sizer = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        sizer.Add(self.cb1, 0, wx.EXPAND | wx.RIGHT, 15)
        sizer.Add(self.cb2, 0, wx.EXPAND | wx.LEFT, 0)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(sizer, 0, wx.ALIGN_CENTER_VERTICAL)

        sizer4 = wx.BoxSizer(wx.HORIZONTAL)
        sizer4.Add(self.tc2, 1, wx.EXPAND | wx.RIGHT, 5)
        sizer4.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer4.Add(self.tc3, 0, wx.EXPAND | wx.RIGHT, 2)
        sizer4.Add(self.btn_gen_af, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer4_1 = wx.BoxSizer(wx.HORIZONTAL)
        sizer4_1.Add(self.tc4, 1, wx.EXPAND | wx.RIGHT, 5)
        sizer4_1.Add(self.cb3, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer4_1.Add(
            self.btn_apply_fpp, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0
        )

        sizer5 = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)
        sizer5.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL)
        sizer5.Add(self.tc1, 1, wx.EXPAND)
        sizer5.Add(self.st2, 1, wx.ALIGN_CENTER_VERTICAL)
        sizer5.Add(sizer4, 1, wx.EXPAND)
        sizer5.Add(wx.Size(-1, -1), 1, wx.ALIGN_CENTER_VERTICAL)
        sizer5.Add(sizer3, 0, wx.EXPAND)
        sizer5.Add(wx.StaticLine(stbox1), 1, wx.EXPAND | wx.ALL, 4)
        sizer5.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.ALL, 4)
        sizer5.Add(self.st4, 1, wx.ALIGN_CENTER_VERTICAL)
        sizer5.Add(sizer4_1, 1, wx.EXPAND)
        sizer5.Add(self.st5, 1, wx.ALIGN_CENTER_VERTICAL)
        sizer5.Add(self.tc5, 1, wx.EXPAND)
        sizer5.Add(self.st6, 1, wx.ALIGN_CENTER_VERTICAL)
        sizer5.Add(self.tc6, 1, wx.EXPAND)

        sizer5.AddGrowableCol(1, 0)

        sizer6 = wx.BoxSizer(wx.VERTICAL)
        sizer6.Add(self.st7, 0, wx.EXPAND | wx.BOTTOM, 2)
        sizer6.Add(self.tc7, 1, wx.EXPAND | wx.BOTTOM, 2)

        sizer7 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer7.Add(sizer5, 0, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(sizer6, 1, wx.EXPAND | wx.ALL, 2)

        self.SetSizer(sizer7)

    # ========== #

    def check_box(self, evt: wx.CommandEvent) -> None:
        """Keep male and female exclusive."""
        cb = cast("wx.CheckBox", evt.GetEventObject())
        cb_inv = self.cb1 if cb == self.cb2 else self.cb2

        state = cb.Get3StateValue()
        if cb.Is3rdStateAllowedForUser() or cb_inv.Is3rdStateAllowedForUser():
            if state == wx.CHK_UNDETERMINED:
                cb_inv.Set3StateValue(wx.CHK_UNDETERMINED)
            else:
                cb_inv.Set3StateValue(False)
        elif state:
            cb_inv.Set3StateValue(False)

        evt.Skip()

    def change_name(self, evt: wx.CommandEvent) -> None:
        """Show the edited name in the title."""
        name = ubase.dispname((self.tc1.GetValue(), self.tc2.GetValue()))
        dlg = cast("StudentEditDialog", self.parent.GetParent())
        dlg.reset_title(name)
        evt.Skip()

    def mark_used_abbrev(self, evt: wx.CommandEvent | None = None) -> None:
        """Highlight an abbreviation that is taken in the family."""
        familyname = self.tc1.GetValue().strip()
        exclude = conf.get_active_project().students.get_abbreviations(
            self.student, familyname
        )

        abrev = self.tc3.GetValue()
        if abrev in exclude:
            theme.set_fg(self.tc3, "FG_COLOR_IMPORTANT")
        else:
            theme.set_fg(self.tc3, None)

    def gen_firstname_abbreviation(self, evt: wx.CommandEvent | None) -> None:
        """Fill in a free abbreviation of the first name."""
        familyname = self.tc1.GetValue().strip()
        firstname = self.tc2.GetValue().strip()
        exclude = conf.get_active_project().students.get_abbreviations(
            self.student, familyname
        )
        abbrevname = ubase.abbrevname(firstname, exclude)
        self.tc3.SetValue(abbrevname)

    def apply_from_proj_properties(self, evt: wx.CommandEvent | None) -> None:
        """Set the project's congregation; the student is intern."""
        congregation = conf.get_active_project().properties["congregation"]
        self.cb3.Set3StateValue(False)
        self.tc4.SetValue(congregation)

    # ========== #

    def enable_name_fields(self, state: bool = True) -> None:
        """Enable the name fields; off when editing many."""
        for ctrl in [self.tc1, self.tc2, self.btn_gen_af]:
            ctrl.Enable(state)

    def get_values(
        self,
    ) -> tuple[units.Name, str, int, int, int, str, str, str, str]:
        """Return the entered values in a fixed order."""
        name = (self.tc1.GetValue().strip(), self.tc2.GetValue().strip())
        afname = self.tc3.GetValue().strip()
        male = int(self.cb1.Get3StateValue())
        female = int(self.cb2.Get3StateValue())
        extern = int(self.cb3.Get3StateValue())
        congregation = self.tc4.GetValue().strip()
        phone_num = self.tc5.GetValue().strip()
        mailto = self.tc6.GetValue().strip()
        comment = self.tc7.GetValue().rstrip()
        return (
            name,
            afname,
            male,
            female,
            extern,
            congregation,
            phone_num,
            mailto,
            comment,
        )


class StudentGroups(wx.Panel):
    """Page for the student groups."""

    def __init__(
        self,
        parent: wx.Notebook,
        student: units.Student,
        groups: dict[int | str, int | None],
    ) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.student = student
        self.groups = groups

        # Widgets
        stbox1 = wx.StaticBox(self)
        self.spanel = scrolledpanel.ScrolledPanel(stbox1, -1)

        self.st1 = wx.StaticText(
            stbox1, -1, _("(Note: The selection should not be contradictory!)")
        )

        # Box for controls
        sizer2 = wx.BoxSizer(wx.VERTICAL)
        self.ctrls = []
        self.sizer2 = sizer2

        self.spanel.SetSizer(sizer2)
        self.spanel.SetAutoLayout(True)
        self.spanel.SetupScrolling()

        sizer2 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer2.Add(self.spanel, 1, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(self.st1, 0, wx.EXPAND | wx.ALL, 2)

        self.SetSizer(sizer2)
        self.set_groups()

    # ========== #

    def add_group(self, group: int | str, upd_layout: bool = False) -> None:
        """Add a check box for ``group``; greyed if the project disables it."""
        global_state = (
            conf.get_active_project()
            .properties.get("categories")
            .sgroups[group]
        )
        state = self.groups[group]
        if isinstance(group, int):
            group = conf.STUDENT_GROUPS[group]
        style = wx.CHK_3STATE
        if state == wx.CHK_UNDETERMINED:
            style = style | wx.CHK_ALLOW_3RD_STATE_FOR_USER
        cb = wx.CheckBox(self.spanel, -1, group, style=style)
        cb.Set3StateValue(state or wx.CHK_UNCHECKED)
        if not global_state:
            theme.set_fg(cb, "FG_COLOR_DISABLED")
        self.sizer2.Add(cb)
        self.ctrls.append(cb)
        if upd_layout:
            self.Layout()
        self.spanel.SetFocus()

    def set_groups(self) -> None:
        """Add all groups; user-defined ones below a line."""
        for n, group in enumerate(self.groups):
            if n == len(conf.STUDENT_GROUPS):
                self.sizer2.Add(
                    wx.StaticLine(self.spanel, size=dlu(self, (75, -1))),
                    0,
                    wx.LEFT | wx.TOP | wx.BOTTOM,
                    5,
                )
            self.add_group(group)

    def get_groups(self) -> dict[int | str, int]:
        """Return {group: state} from the check boxes."""
        groups = {}
        for group, cb in zip(self.groups, self.ctrls, strict=True):
            state = int(cb.Get3StateValue())
            if state != wx.CHK_UNDETERMINED:
                state = bool(state)
            groups[group] = state
        return groups

    def get_values(self) -> dict[int | str, int]:
        """Return the group states."""
        return self.get_groups()


class StudentAllocation(wx.Panel):
    """Page for mode, priority and allocation note."""

    def __init__(self, parent: wx.Notebook, student: units.Student) -> None:
        super().__init__(parent, -1)

        # Variables
        self.parent = parent
        self.student = student

        # Is filled later
        self.modes = []

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.st1 = wx.StaticText(stbox1, -1, _("Student mode:"))
        self.cmb1 = wx.ComboBox(stbox1, -1, "", style=wx.CB_READONLY)
        self.build_student_mode_list()

        self.st2 = wx.StaticText(stbox1, -1, _("Priority:"))
        self.slider = wx.Slider(
            stbox1,
            -1,
            int(self.student.aprio / 10),
            -31 if self.student.aprio == -310 else -30,
            30,
            style=wx.SL_HORIZONTAL,
        )
        self.slider.Bind(wx.EVT_SCROLL, self.change_priority)
        self.scroll_label = wx.StaticText(
            stbox1,
            -1,
            get_prio_string(0),
            size=(-1, -1),
            style=wx.ALIGN_RIGHT | wx.ST_NO_AUTORESIZE,
        )
        self.scroll_label.Bind(wx.EVT_LEFT_DCLICK, self.slider_left_double)

        self.st4 = wx.StaticText(stbox1, -1, _("Allocation note:"))
        self.tc1 = wx.TextCtrl(
            stbox1,
            -1,
            self.student.amsg,
            size=dlu(self, (-1, 35)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        if self.student.amsg == conf.JOKER:
            theme.set_bg(self.tc1, "BG_COLOR_MULTI_VALUES")

        wx.CallAfter(self.change_priority, None)  # set default state

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.cmb1, 0, wx.EXPAND | wx.RIGHT, 0)
        sizer.Add(
            wx.StaticLine(stbox1, style=wx.LI_VERTICAL),
            0,
            wx.EXPAND | wx.RIGHT | wx.LEFT,
            10,
        )
        sizer.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer.Add(self.slider, 1, wx.EXPAND | wx.RIGHT, 2)
        sizer.Add(self.scroll_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        sizer2 = wx.FlexGridSizer(cols=2, vgap=2, hgap=2)
        sizer2.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer2.Add(sizer, 1, wx.EXPAND)
        sizer2.AddGrowableCol(1, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(self.st4, 0, wx.EXPAND | wx.BOTTOM, 2)
        sizer3.Add(self.tc1, 1, wx.EXPAND | wx.BOTTOM, 2)

        sizer4 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer4.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.ALL, 2)

        self.SetSizer(sizer4)

    # ========== #

    def change_priority(self, evt: wx.ScrollEvent | None) -> None:
        """Show the chosen priority."""
        self.scroll_label.SetLabel(get_prio_string(self.slider.GetValue()))

    def slider_left_double(self, evt: wx.MouseEvent | None) -> None:
        """Reset the priority to standard."""
        self.slider.SetValue(0)
        self.change_priority(None)

    # ========== #

    def build_student_mode_list(self) -> None:
        """Fill the mode box; a joker for mixed modes."""
        defaults = conf.STUDENT_MODES
        self.modes = sorted(defaults)
        if self.student.mode == conf.JOKER:
            self.modes.insert(0, conf.JOKER)

        sel = self.modes.index(self.student.mode)
        items = [defaults.get(m, m) or "" for m in self.modes]

        self.cmb1.Freeze()
        self.cmb1.SetItems(items)
        self.cmb1.Select(sel)
        self.cmb1.Thaw()

    def get_values(self) -> tuple[int | str, int, str]:
        """Return mode, priority and allocation note."""
        mode = self.modes[self.cmb1.GetSelection()]
        aprio = self.slider.GetValue() * 10
        amsg = self.tc1.GetValue().rstrip()
        return mode, aprio, amsg
