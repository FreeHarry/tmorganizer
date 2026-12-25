"""A dialog to choose and send student notifications."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import ablib.ui.pwddialog
import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.ui import baselist, imglib

if TYPE_CHECKING:
    from tmorganizer.core.agents import Combi
    from tmorganizer.ui.mainwin import BaseFrame

COLUMNS = (
    baselist.Column(
        _("Date"),
        75,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.n.get_exact_dt_str(conf.DT_FORM_NODE),
        sorter=[lambda d: d.n.get_exact_dt(), lambda d: d.n.get_index()],
    ),
    baselist.Column(
        _("Title"),
        25,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.n.get_trimmed_title(t_mode=2),
        sorter=lambda d: d.n.get_trimmed_title(t_mode=2),
    ),
    baselist.Column(
        _("Type"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.n.get_type_str(),
        sorter=lambda d: d.n.get_type_str(),
    ),
    baselist.Column(
        _("Student"),
        60,
        wx.LIST_FORMAT_RIGHT,
        getter=lambda d: get_students_name_and_email(d),
        sorter=lambda d: d.n.get_name_str(),
    ),
    baselist.Column(
        _("Assistants"),
        60,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: get_assistant_names_and_emails(d),
        sorter=lambda d: d.n.get_assistants_str(),
    ),
    baselist.Column(
        _("Notified at"),
        45,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d.n.is_notified_str(),
        sorter=lambda d: d.n.is_notified(),
    ),
)


# ============================================================================ #
# Helpers


def get_students_name_and_email(data: Combi) -> str:
    """Return the student of the node with the e-mail address."""
    name = data.n.get_name_str()
    if not name:
        return ""
    return f"{name} [{data.s.mailto}]"


def get_assistant_names_and_emails(data: Combi) -> str:
    """Return the assistants of the node with their e-mail addresses."""
    assistants = [
        f"{a.get_name_str()} [{a.mailto}]"
        for a in data.n.get_assistant_students()
    ]
    return "; ".join(assistants)


# ============================================================================ #
# Notify list and dialog


class NotifyList(baselist.BaseList["Combi"]):
    """List of the notifications to send."""

    def __init__(self, parent: MailDialog) -> None:
        super().__init__(parent, COLUMNS, size=dlu(parent, (170, 115)))

        self.set_auto_resize_columns(1)
        self.set_sort_state(0, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        data = self.get_data_from_index(item)
        return data.n.get_gui_img()


class MailDialog(wx.Dialog):
    """Dialog to choose the notifications, the password and a comment."""

    def __init__(
        self,
        parent: BaseFrame | wx.Frame,
        title: str,
        combis: list[Combi],
        password: str = "",
        globalcomment: str = "",
        auto_select: bool = False,
    ) -> None:
        """List ``combis``, the node-student combinations to notify.

        ``auto_select`` selects all of them at start.
        """
        super().__init__(
            parent,
            -1,
            title,
            (-1, -1),
            (470, 400),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.combis = combis
        self.auto_select = auto_select

        self.notifylist = NotifyList(self)

        # The first control hides the password, the second shows it
        self.st2 = wx.StaticText(self, -1, _("Password:"))
        self.pwd_field = ablib.ui.pwddialog.PwdField(
            self, password, size=dlu(self, (125, -1))
        )

        self.cb1 = wx.CheckBox(self, -1, _("Mail 'Cc' to assistants, too"))
        self.cb1.SetValue(conf.opt["email/mailToCc"])

        self.tc1 = wx.TextCtrl(
            self,
            -1,
            globalcomment,
            size=dlu(self, (-1, 25)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        self.tc1.Show(False)

        self.btn_com = wx.ToggleButton(
            self, -1, _("Global comment"), style=wx.BU_EXACTFIT
        )
        self.btn_com.SetBitmap(imglib.bundle(r"arrow-up-small"))
        self.btn_com.SetValue(False)
        self.btn_com.SetToolTip(_("Open/close"))
        self.Bind(wx.EVT_TOGGLEBUTTON, self.show_comment_field, self.btn_com)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Send"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.notifylist, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        sizer2.Add(wx.Size(20, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer2.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer2.Add(self.pwd_field, 0, wx.EXPAND | wx.ALL, 0)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.btn_com, 0, wx.EXPAND | wx.ALL, 5)
        sizer3.Add(wx.Size(20, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer3.Add(self.btn_ok, 0, wx.EXPAND | wx.ALL, 5)
        sizer3.Add(self.btn_close, 0, wx.EXPAND | wx.ALL, 5)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer, 1, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(self.tc1, 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer3, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer4)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        wx.CallAfter(self.notifylist.update_list, combis)
        if globalcomment:
            wx.CallAfter(self.show_comment_field)
        if self.auto_select:
            wx.CallAfter(self.notifylist.select_all)

    # ========== #

    def show_comment_field(self, evt: wx.CommandEvent | None = None) -> None:
        """Show or hide the global comment field."""
        state = not self.tc1.IsShown()
        name = r"arrow-dn-small" if state else r"arrow-up-small"
        self.btn_com.SetBitmap(imglib.bundle(name))
        self.btn_com.SetValue(state)
        self.tc1.Show(state)
        if state:
            self.tc1.SetFocus()
        self.Layout()
        self.Refresh()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close with OK, if at least one notification is selected."""
        if self.notifylist.GetSelectedItemCount():
            self.close_window(evt, wx.ID_OK)
        else:
            dlg = wx.MessageDialog(
                self,
                _("You must select at least one student!"),
                _("Information"),
                wx.OK | wx.ICON_INFORMATION,
            )
            dlg.ShowModal()

    def close_window(
        self,
        evt: wx.Event,
        returnid: int | None = None,
    ) -> None:
        conf.opt["dimensions"].save_dim(self)
        conf.opt["email/mailToCc"] = self.is_mail_cc()

        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def get_password(self) -> str:
        return self.pwd_field.get_password()

    def get_global_comment(self) -> str:
        return self.tc1.GetValue()

    def get_selection_data(self) -> list[Combi]:
        return self.notifylist.get_selections_data()

    def is_mail_cc(self) -> bool:
        return self.cb1.GetValue()
