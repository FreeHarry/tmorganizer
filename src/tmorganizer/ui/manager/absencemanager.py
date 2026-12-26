"""A dialog to manage student absences."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.ui import baselist, imglib
from tmorganizer.ui.dialogs import absenceeditdlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Callable

    from tmorganizer.core.units import Name, Student
    from tmorganizer.ui.mainwin import BaseFrame

COLUMNS = (
    baselist.Column(
        _("Student"),
        75,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.student.get_name_str(),
        sorter=[lambda d: d.student.get_name_str(), lambda d: (d.end, d.start)],
    ),
    baselist.Column(
        _("Date"),
        85,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.get_dt_range_str(),
        sorter=[lambda d: (d.end, d.start), lambda d: d.student.get_name_str()],
    ),
    baselist.Column(
        _("Comment"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.comment,
        sorter=lambda d: d.comment,
    ),
)


# ============================================================================ #
# Helpers


def get_date_str(dt: datetime.date) -> str:
    """Return ``dt`` in the standard date format."""
    return ubase.uts(dt, conf.DATE_FORM_STD)


# ============================================================================ #
# Absence list and manager


class AbsenceData:
    """One absence: student, date range and comment."""

    def __init__(
        self,
        student: Student,
        start: datetime.date,
        end: datetime.date,
        comment: str = "",
    ) -> None:
        self.student = student
        self.start = start
        self.end = end
        self.comment = comment

    # ========== #

    def get_id(self) -> tuple[Name, datetime.date, datetime.date]:
        return (self.student.name, self.start, self.end)

    def get_dt_range_str(self) -> str:
        date1, date2 = get_date_str(self.start), get_date_str(self.end)
        if date1 == date2:
            return date1
        return f"{date1} {conf.SYM_RANGE} {date2}"


class AbsenceList(baselist.BaseList[AbsenceData]):
    """List of the absences; expired ones are greyed."""

    def __init__(self, parent: AbsenceManager) -> None:
        super().__init__(parent, COLUMNS, size=dlu(parent, (250, 105)))

        self.set_auto_resize_columns(-1)
        self.set_sort_state(0, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        return data.student.get_gui_img()

    @override
    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        if data.end < datetime.date.today():
            color = conf.FG_COLOR_PAST
        else:
            color = conf.FG_COLOR_DEFAULT
        return self.get_item_attr(item, fgcolor=color)


class AbsenceManager(wx.Dialog):
    """Dialog to add, edit and delete absences of students."""

    def __init__(
        self, parent: BaseFrame | wx.Frame, title: str = _("Manage absences")
    ) -> None:
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.is_modify = False

        self.absencelist = AbsenceList(self)
        self.absencelist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_absences)
        self.absencelist.Bind(wx.EVT_KEY_DOWN, self.absence_list_key)

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new absences"))
        self.Bind(wx.EVT_TOOL, self.insert_absences, item)

        bmp = imglib.bundle(r"edit")
        item = self.tb1.AddTool(-1, "", bmp, _("Edit absences"))
        self.Bind(wx.EVT_TOOL, self.edit_absences, item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete absences"))
        self.Bind(wx.EVT_TOOL, self.del_absences, item)

        bmp = imglib.bundle(r"clear")
        item = self.tb1.AddTool(-1, "", bmp, _("Clear expired absences"))
        self.Bind(wx.EVT_TOOL, self.clear_absences, item)

        self.tb1.Realize()

        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Close"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 20)
        sizer.Add(wx.Size(), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer.Add(self.btn_close, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.absencelist, 1, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)

        self.Bind(wx.EVT_CLOSE, self.close_window)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        wx.CallAfter(self.update_absence_list)

    # ========== #

    def absence_list_key(self, evt: wx.KeyEvent) -> None:
        """Handle Del (delete), F2 (edit) and F5 (reload)."""
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.del_absences(None)
        elif key == wx.WXK_F2:
            self.edit_absences(None)
        elif key == wx.WXK_F5:
            self.update_absence_list()
        else:
            evt.Skip()  # not for handled keys: GTK would send them again

    def insert_absences(self, evt: wx.CommandEvent | None) -> None:
        """Add an absence to students, starting today."""
        sel = self.absencelist.get_selections_data()
        students = [data.student for data in sel]
        today = datetime.date.today()

        dlg = absenceeditdlg.AbsenceEditDialog(
            self, _("Add absences"), start=today, end=today, students=students
        )
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        students = dlg.get_students()
        start = dlg.get_start_date()
        end = dlg.get_end_date()
        comment = dlg.get_comment()
        dlg.Destroy()
        if start is None or end is None:
            return  # not possible, the dialog starts with both dates
        end = max(start, end)  # avoid end < start

        selids = []
        dt_range = (start, end)
        for student in students:
            if dt_range in student.absences and not self.is_overwrite_ok(
                student, dt_range
            ):
                continue

            selids.append(AbsenceData(student, start, end, comment).get_id())
            student.absences[dt_range] = comment

        self.update_absence_list(selfunc=lambda x: x.get_id() in selids)
        self.is_modify = True

    def edit_absences(self, evt: wx.CommandEvent | None) -> None:
        """Edit the selected absences; unchanged fields keep their values.

        Removed students lose the absence, added ones get it.
        """
        sel = self.absencelist.get_selections_data()
        if not sel:
            return

        students = [data.student for data in sel]
        start0 = ubase.common_value([d.start for d in sel], None)
        end0 = ubase.common_value([d.end for d in sel], None)
        comment0 = ubase.common_value([d.comment for d in sel], conf.JOKER)
        attrs = {"start": start0, "end": end0, "comment": comment0}

        title = ngettext(
            "Edit absence", "Edit {num} absences", len(sel)
        ).format(num=len(sel))
        dlg = absenceeditdlg.AbsenceEditDialog(
            self,
            title,
            start=start0,
            end=end0,
            comment=comment0,
            students=students,
        )
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        newstudents = dlg.get_students()
        start = dlg.get_start_date()
        end = dlg.get_end_date()
        comment = dlg.get_comment()
        dlg.Destroy()

        newattrs = {"start": start, "end": end, "comment": comment}
        if set(newstudents) == set(students) and newattrs == attrs:
            return

        # Avoid end < start
        if end and start and start > end:
            end = start

        modified = False
        selids = []
        for data in sel:
            old_dt_range = (data.start, data.end)

            if data.student not in newstudents:
                data.student.absences.pop(old_dt_range, None)
                modified = True
                continue

            if data.start != start is not None and data.end != end is not None:
                dt_range = (start, end)
            elif data.start != start is not None:
                dt_range = (start, max(data.end, start))  # avoid end < start
            elif data.end != end is not None:
                # avoid end < start
                dt_range = (data.start, max(end, data.start))
            else:
                dt_range = old_dt_range

            if dt_range != old_dt_range:
                if (
                    dt_range in data.student.absences
                    and not self.is_overwrite_ok(data.student, dt_range)
                ):
                    selids.append((data.student.name, *old_dt_range))
                    continue
                data.student.absences.pop(old_dt_range, "")
                modified = True

            if data.comment != comment != conf.JOKER:
                data.student.absences[dt_range] = comment
                modified = True
            else:
                data.student.absences[dt_range] = data.comment
            selids.append((data.student.name, *dt_range))

        # Added students take the unchanged fields of the last selection
        last_student = sel[-1]
        dt_range = (start or last_student.start, end or last_student.end)
        if comment == conf.JOKER:
            comment = last_student.comment
        if None not in dt_range:
            for student in newstudents:
                if student not in students:
                    if (
                        dt_range in student.absences
                        and not self.is_overwrite_ok(student, dt_range)
                    ):
                        continue
                    student.absences[dt_range] = comment
                    selids.append((student.name, *dt_range))
                    modified = True

        if modified:
            self.update_absence_list(selfunc=lambda x: x.get_id() in selids)
            self.is_modify = True

    def del_absences(self, evt: wx.CommandEvent | None) -> None:
        """Delete the selected absences after a query."""
        sel = self.absencelist.get_selections_data_tuple()
        if not sel:
            return

        # Second user query for safety
        msg = ngettext(
            "Remove absence?", "Remove {num} absences?", len(sel)
        ).format(num=len(sel))
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Remove?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # Remove the selected absences from the students
        self.absencelist.Freeze()
        while sel:
            item_id, data = sel.pop(-1)
            dt_range = (data.start, data.end)
            self.absencelist.delete_virtual_item(item_id)
            data.student.absences.pop(dt_range, None)
        self.absencelist.Thaw()
        self.absencelist.Refresh()

        self.is_modify = True

    def clear_absences(self, evt: wx.CommandEvent | None) -> None:
        """Delete all expired absences after a query."""
        expired_absences = []
        today = datetime.date.today()
        for data in self.absencelist.get_all_data():
            if data.end < today:
                expired_absences.append(data)

        if not expired_absences:
            return

        # User query for safety
        msg = ngettext(
            "Remove one expired absence?",
            "Remove {num} expired absences?",
            len(expired_absences),
        ).format(num=len(expired_absences))
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Remove?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # Remove the expired absences from the students
        for data in expired_absences:
            dt_range = (data.start, data.end)
            data.student.absences.pop(dt_range, None)

        self.is_modify = True
        self.update_absence_list()

    def close_window(self, evt: wx.Event) -> None:
        """Save the size and end the dialog."""
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def update_absence_list(
        self, selfunc: Callable[[AbsenceData], bool] | None = None
    ) -> None:
        """Fill the list and select the absences that match ``selfunc``."""
        absencedata = []
        for student in conf.get_active_project().students:
            for dt_range, comment in student.absences.items():
                data = AbsenceData(student, dt_range[0], dt_range[1], comment)
                absencedata.append(data)

        self.absencelist.update_list(absencedata)
        if selfunc:
            self.absencelist.select_by_function(selfunc)
            self.absencelist.ensure_selection_visible()
        self.absencelist.SetFocus()

    def is_overwrite_ok(
        self, student: Student, dt_range: tuple[datetime.date, datetime.date]
    ) -> bool:
        """Ask whether to overwrite ``student``'s absence in ``dt_range``."""
        name = student.get_name_str()
        date1, date2 = get_date_str(dt_range[0]), get_date_str(dt_range[1])
        msg = _("The absence '{date}, {name}' exists already.\nOverwrite?")
        if date1 == date2:
            msg = msg.format(name=name, date=date1)
        else:
            msg = msg.format(
                name=name,
                date=f"{date1} {conf.SYM_RANGE} {date2}",
            )
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Overwrite?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        return msgdlg.ShowModal() == wx.ID_YES
