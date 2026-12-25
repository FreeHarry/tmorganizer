"""Tests for the options dialog."""

import pytest
import wx

from tests.conftest import Modals, fake
from tmorganizer import conf, mailing
from tmorganizer.core import project
from tmorganizer.ui.dialogs import optdlg
from tmorganizer.utils import admin

# ============================================================================ #
# Helpers


def ok() -> wx.CommandEvent:
    """Return an OK button event."""
    return fake(wx.CommandEvent, GetId=wx.ID_OK)


# ============================================================================ #
# Tests


def test_options_are_stored(
    frame: wx.Frame,
    proj: project.Project,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(mailing, "_password", [""])
    dlg = optdlg.OptionDlg(frame, "Options")
    dlg.win1.cb10.SetValue(True)
    dlg.win1.check_box10(fake(wx.CommandEvent))
    assert modals.titles()[-1].startswith("Information")
    dlg.win1.tc1.SetValue("| Cloud A |\n\n\tCloud B")
    dlg.win5.tc2.SetValue(" me@example.org ")
    dlg.win5.pwd_field.set_password("secret")
    dlg.win6.tc1.SetValue("backup1\nbackup2")
    dlg.commit(ok())
    assert modals.ended[-1] == wx.ID_OK
    assert conf.opt["general/cloudCheck"]
    assert conf.opt["general/cloudDirs"] == ["Cloud A", "Cloud B"]
    assert conf.opt["email/address"] == "me@example.org"
    store = admin.PwdStore("me@example.org", conf.opt["email/pwdFile"])
    assert store.get_pwd() == "secret"
    assert mailing._password[0] == "secret"
    assert conf.opt["backup/dirs"] == ["backup1", "backup2"]
    dlg.Destroy()


def test_options_email_format_and_log(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = optdlg.OptionDlg(frame, "Options")
    subject = mailing.get_notify_subject()
    modals.push(wx.ID_CANCEL)
    dlg.win5.edit_email_format(fake(wx.CommandEvent))
    assert mailing.get_notify_subject() == subject
    modals.push(wx.ID_OK)
    dlg.win5.open_logfile(fake(wx.CommandEvent))
    assert modals.titles()[-1].startswith("E-mail notification report")
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))
    assert modals.ended[-1] == wx.ID_CANCEL
    dlg.Destroy()


def test_options_unchanged_keep_their_values(
    frame: wx.Frame, proj: project.Project
) -> None:
    values: dict[str, object] = {
        "display/scopeExtn": 365,
        "display/foldExpiredMtg": [True, 200],
        "warning/period": 180,
        "email/period": 150,
        "backup/dirs": [],
        "backup/maxnum": 100,
    }
    conf.opt.update(values)
    dlg = optdlg.OptionDlg(frame, "Options")
    dlg.commit(ok())
    assert {name: conf.opt[name] for name in values} == values
    dlg.Destroy()
