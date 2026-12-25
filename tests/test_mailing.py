"""Tests for e-mail notifications with a fake SMTP server."""

import datetime
import smtplib
from collections.abc import Callable
from typing import ClassVar

import pytest
import wx
from hypothesis import given
from hypothesis import strategies as st

from tests import factory
from tests.conftest import Modals, fake, flush_events
from tmorganizer import conf, i18n, mailing
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import maildlg

TODAY = factory.FIRST_MEETING - datetime.timedelta(days=7)


# ============================================================================ #
# Fakes and helpers


class FakeSMTP:
    """SMTP session that records logins and mails instead of sending them."""

    sent: ClassVar[list[tuple[str, list[str], str]]] = []
    fail_to: ClassVar[set[str]] = set()

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port

    # ========== #

    def login(self, user: str, password: str) -> None:
        """Pretend to log in."""

    def sendmail(self, fromaddr: str, toaddrs: list[str], msg: str) -> None:
        """Record the mail, or fail for addresses in 'fail_to'."""
        if self.fail_to & set(toaddrs):
            raise smtplib.SMTPRecipientsRefused({})
        self.sent.append((fromaddr, toaddrs, msg))

    def quit(self) -> None:
        """Disconnect like a server that has already gone."""
        raise smtplib.SMTPServerDisconnected


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    """Install the fake server, pin today and reset the mail state."""
    FakeSMTP.sent = []
    FakeSMTP.fail_to = set()
    monkeypatch.setattr(mailing.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(
        units.Node,
        "is_dt_in_past",
        lambda self, tolerance=None: self.get_dt() < TODAY,
    )
    monkeypatch.setattr(mailing, "_password", [""])
    monkeypatch.setattr(mailing, "_globalcomment", [""])
    conf.opt["email/address"] = "sender@example.org"
    conf.opt["email/attachIcs"] = True
    return FakeSMTP


def select_all(cc: bool = True) -> Callable[[maildlg.MailDialog], int]:
    """Return a dialog answer that selects every notification."""

    def answer(dlg: maildlg.MailDialog) -> int:
        dlg.notifylist.update_list(dlg.combis)
        dlg.notifylist.select_all()
        dlg.cb1.SetValue(cc)
        dlg.tc1.SetValue("See you")
        return wx.ID_OK

    return answer


def week(proj: project.Project, n: int) -> list[units.Node]:
    """Return the nodes of meeting week ``n``."""
    meetings = [
        m for m in proj.meetings.sorted() if m.get_mtyp() == factory.LMM
    ]
    return list(meetings[n])


# ============================================================================ #
# Tests


def test_notify_texts_per_language() -> None:
    default = mailing.get_default_msg()
    assert mailing.get_notify_subject() == mailing.get_default_subject()
    assert mailing.get_notify_msg() == default
    # Reading must not store the defaults, or later ones would never apply
    assert conf.opt["email/notifySubj"] == conf.opt["email/notifyMsg"] == {}
    mailing.set_notify_subject("Hello")
    mailing.set_notify_msg("<p>Hi</p>")
    assert mailing.get_notify_subject() == "Hello"
    assert mailing.get_notify_msg() == "<p>Hi</p>"
    mailing.set_notify_subject(mailing.get_default_subject())
    mailing.set_notify_msg(default + "\n")
    assert conf.opt["email/notifySubj"] == conf.opt["email/notifyMsg"] == {}


@pytest.mark.parametrize("language", i18n.LANGS)
def test_default_message_shows_its_variables(
    language: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conf, "GUI_LANGUAGE", language)
    msg = mailing.get_default_msg()
    greetings = {
        "en": "Dear",
        "de": "Liebe(r)",
        "pt_PT": "Caro(a)",
        "tr": "Sevgili",
    }
    greeting = greetings[language]
    assert f"{greeting} {{{{ n_firstname }}}}," in msg
    assert "{{ globalcomment }}" in msg
    assert "{%" not in msg


def test_msg_stream() -> None:
    stream = mailing.MsgStream()
    stream.write("a")
    assert stream.read() == "a"
    assert stream.readlines() == ["a"]
    stream.flush()
    assert stream.read_and_flush() == "a"
    stream.write("b")
    assert stream.get_stream() == "ab"
    stream.truncate()
    assert stream.get_stream() == ""


def test_form_subject_and_message(
    frame: wx.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    for option in ("email/notifySubj", "email/notifyMsg"):
        monkeypatch.setitem(conf.opt, option, {})
    notification = mailing.EmailNotification(frame)
    mailing.set_notify_subject("For {{ n_name }}: {{ n_x }}")
    mailing.set_notify_msg("<b>{{ n_name }}</b>")
    mapping = {"n_name": "A <b>\nC"}
    # A line break would allow to inject mail headers
    assert notification.form_subject(mapping) == "For A <b> C: {{ n_x }}"
    assert notification.form_message(mapping) == "<b>A &lt;b&gt;<br>C</b>"


def test_form_ics(frame: wx.Frame, proj: project.Project) -> None:
    notification = mailing.EmailNotification(frame)
    notification.username = 'The "Sender"'
    node = week(proj, 0)[3]
    node.scheme = "one, two; three\nfour \\ five " + "ü" * 60
    combi = node.get_as_combi()
    mapping = dict(proj.get_unique_attr()) | combi.get_unique_attr(True)
    mapping["globalcomment"] = "See you"
    ics = notification.form_ics(combi, "me@example.org", mapping)
    lines = ics.split("\n")
    assert lines[0] == "BEGIN:VCALENDAR"
    assert lines[-1] == "END:VCALENDAR"
    assert all(len(line.encode()) <= 75 for line in lines)
    unfolded = ics.replace("\n ", "")
    assert "one\\, two\\; three\\nfour \\\\ five üü" in unfolded
    assert "\\n\\nSee you\\n\\nMEETING:" in unfolded
    assert """The 'Sender')":MAILTO:me@example.org""" in unfolded
    mapping["globalcomment"] = ""
    ics = notification.form_ics(combi, "me@example.org", mapping)
    assert "ASSIGNMENT*\\n\\nMEETING:" in ics.replace("\n ", "")


@given(st.text(st.characters(codec="utf-8", exclude_categories=["C", "Z"])))
def test_fold_ics_keeps_the_text(text: str) -> None:
    folded = mailing.fold_ics(text)
    assert folded.replace("\n ", "") == text
    assert all(len(line.encode()) <= 75 for line in folded.split("\n"))


def test_send_notifications(
    frame: wx.Frame, proj: project.Project, smtp: type[FakeSMTP], modals: Modals
) -> None:
    nodes = week(proj, 0)
    conversation = nodes[6]
    modals.push(select_all(), wx.ID_YESTOALL)
    notification = mailing.EmailNotification(frame)
    assert notification.arrange_and_send([nodes[0], nodes[3], conversation])
    flush_events()
    receivers = [to for _, to, _ in smtp.sent]
    assert receivers == [
        ["anton@example.org"],
        ["carl@example.org"],
        ["berta@example.org", "dora@example.org"],
    ]
    assert "Content-Type: text/calendar" in smtp.sent[0][2]
    assert len(conversation.notified) == 2
    assert modals.titles()[-1] == "E-mail notification report"
    log = conf.EMAIL_LOGFILE.read_text(encoding="utf-8")
    assert "e-mail notification report" in log
    assert "has been completely sent" in log


def test_send_skips_problem_nodes(
    frame: wx.Frame, proj: project.Project, smtp: type[FakeSMTP], modals: Modals
) -> None:
    factory.present(proj.students.get(("Cedar", "Carl"))).mailto = ""
    blocked = week(proj, factory.BLOCKED_WEEK)[0]
    blocked.name = ("Alder", "Anton")
    past = units.JNode("Old part")
    past.name = ("Alder", "Anton")
    old = units.MNode(TODAY - datetime.timedelta(days=1))
    old.add_child(past)
    nodes = week(proj, 0)
    conversation = nodes[6]
    smtp.fail_to = {"anton@example.org"}
    modals.push(select_all(cc=False), wx.ID_NO)
    notification = mailing.EmailNotification(frame)
    sent = notification.arrange_and_send(
        [blocked, nodes[3], past, conversation, nodes[0]],
        check_notify_state=True,
    )
    # The only mail to send was refused
    assert sent is False
    assert smtp.sent == []
    assert not nodes[0].notified
    log = mailing.msg_stream.get_stream()
    assert "is blocked" in log
    assert "No existing email address" in log
    assert "is in the past" in log
    assert "is already sent" in log
    assert "check the e-mail addresses" in log
    assert "Some notifications were cancelled" in log


def test_send_login_failure_and_cancel(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    nodes = week(proj, 0)
    notification = mailing.EmailNotification(frame)
    assert notification.arrange_and_send(nodes[:1]) is None
    modals.push(select_all())
    assert notification.arrange_and_send(nodes[:1]) is False
    assert "check your mailing configuration" in (
        mailing.msg_stream.get_stream()
    )


def test_send_nothing_selected(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    modals.push(wx.ID_OK)
    notification = mailing.EmailNotification(frame)
    assert notification.arrange_and_send(week(proj, 0)[:1]) is None


def test_logfile_error_is_logged(
    frame: wx.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conf, "EMAIL_LOGFILE", conf.CONFIGDIR_USER / "no/x")
    mailing.msg_stream.truncate()
    mailing.EmailNotification(frame).write_logfile()
    assert "can't write logfile" in mailing.msg_stream.get_stream()


def test_mail_dialog(frame: wx.Frame, proj: project.Project) -> None:
    combis = [n.get_as_combi() for n in week(proj, 0)[:4]]
    dlg = maildlg.MailDialog(frame, "t", combis, "pw", "hi", auto_select=True)
    flush_events()
    assert dlg.tc1.IsShown()
    assert dlg.btn_com.GetValue()
    assert dlg.btn_com.GetBitmap().IsOk()
    label = dlg.btn_com.GetLabel()
    dlg.show_comment_field()
    assert not dlg.tc1.IsShown()
    assert dlg.btn_com.GetLabel() == label == "Global comment"
    assert dlg.get_password() == "pw"
    assert dlg.get_global_comment() == "hi"
    assert len(dlg.get_selection_data()) == 4
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    dlg.notifylist.select_all(False)
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))
    assert dlg.notifylist.OnGetItemImage(0) >= 0
