"""Implement the mailing service for student notifications."""

from __future__ import annotations

import contextlib
import datetime
import hashlib
import logging
import smtplib
import textwrap
import traceback
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from typing import TYPE_CHECKING

import ablib.ui.repldialog
import ablib.ui.scrollmsgdialog
import wx
from ablib.ui.scaling import dlu

from tmorganizer import PKG_INFO, conf, templating
from tmorganizer.ui.dialogs import maildlg
from tmorganizer.utils import admin, ubase

if TYPE_CHECKING:
    from collections.abc import Callable

    from tmorganizer.core.agents import Combi
    from tmorganizer.core.units import Node
    from tmorganizer.ui.mainwin import BaseFrame

logger = logging.getLogger(__name__)

ICS_LINE_WIDTH = 75  # in bytes, without the line break

# Logging options
LOG_WIDTH = 111
LOG_INDENT = 31

# ============================================================================ #
# Notification texts (per active language)


def get_default_subject() -> str:
    """Return the default notification subject."""
    return _("! Notification to your Assignment !")


def get_default_msg() -> str:
    """Return the default html message as a template with visible variables."""
    return templating.render_scheme("notification.html.jinja")


def get_notify_subject() -> str:
    """Return the notification subject of the active language."""
    subjects = conf.opt["email/notifySubj"]
    return subjects.get(conf.GUI_LANGUAGE, get_default_subject())


def get_notify_msg() -> str:
    """Return the notification message of the active language."""
    return conf.opt["email/notifyMsg"].get(conf.GUI_LANGUAGE, get_default_msg())


def _set_text(option: str, text: str, default: str) -> None:
    """Save ``text`` for the active language; forget it if it's the default."""
    if text.split() == default.split():
        conf.opt[option].pop(conf.GUI_LANGUAGE, None)
    else:
        conf.opt[option][conf.GUI_LANGUAGE] = text


def set_notify_subject(subject: str) -> None:
    """Set the current active language notification subject."""
    _set_text("email/notifySubj", subject, get_default_subject())


def set_notify_msg(msg: str) -> None:
    """Set the current active language notification message."""
    _set_text("email/notifyMsg", msg, get_default_msg())


def fold_ics(text: str) -> str:
    """Return iCalendar ``text`` with its long lines folded."""
    lines = []
    for line in text.splitlines():
        part = ""
        for char in line:
            if len((part + char).encode()) > ICS_LINE_WIDTH:
                lines.append(part)
                part = " "
            part += char
        lines.append(part)
    return "\n".join(lines)


# ============================================================================ #
# Email notification logging


class MsgStream:
    """A file-like log target that keeps the text for the report."""

    def __init__(self) -> None:
        self.stream: list[str] = []
        self.buf: list[str] = []

    # ========== #

    def get_stream(self) -> str:
        """Return all text written since the last truncate."""
        return "".join(self.stream + self.buf)

    def write(self, s: str) -> None:
        self.buf.append(s)

    def read(self, *attr: object) -> str:
        return "".join(self.buf)

    def readlines(self, *attr: object) -> list[str]:
        return self.buf

    def flush(self, *attr: object) -> None:
        pass

    def truncate(self, *attr: object) -> None:
        self.stream = []
        self.buf = []

    def read_and_flush(self) -> str:
        """Return the text written since the last call and keep it."""
        s = "".join(self.buf)
        self.stream.extend(self.buf)
        self.buf = []
        return s


def log(logfunc: Callable[[str], None], msg: str) -> None:
    """Log a message wrapped."""
    msglines = []
    for line in msg.splitlines():
        msglines.extend(
            textwrap.wrap(
                line,
                width=LOG_WIDTH,
                initial_indent=" " * LOG_INDENT,
                subsequent_indent=" " * LOG_INDENT,
            )
        )
    logfunc("\n".join(msglines)[LOG_INDENT:])


# Create the logger. This logger is isolated and will not propagate to its
# parent. Only writes to the message dialog and the specific logfile.
logfrm = logging.Formatter(
    "%(asctime)s [%(levelname)-8s] %(message)s", "%Y-%m-%d %H:%M:%S"
)

logger.setLevel(logging.INFO)
logger.propagate = False

msg_stream = MsgStream()
sh = logging.StreamHandler(msg_stream)
sh.setFormatter(logfrm)
logger.addHandler(sh)

# ============================================================================ #
# Session state and mailing

_password = [""]
_globalcomment = [""]


class Email:
    """An SMTP session over SSL for sending mails."""

    def __init__(self, host: str, port: int, username: str = "") -> None:
        self.host = host
        self.port = port
        self.username = username
        self.server: smtplib.SMTP_SSL | None = None

    # ========== #

    def __get_server(self) -> smtplib.SMTP_SSL:
        if self.server is None:
            raise RuntimeError("Not logged in.")
        return self.server

    # ========== #

    def login(self, emailadress: str, password: str) -> None:
        """Connect and log in with the local part of the address."""
        user = emailadress.split("@")[0]
        # Given a host, the constructor already connects
        server = smtplib.SMTP_SSL(self.host, self.port)
        server.login(user, password)
        self.server = server
        log(
            logger.info,
            f"Login to host '{self.host}' at port '{self.port:d}' as user "
            f"'{user} ({self.username})'",
        )

    def quit(self) -> None:
        """Close the server connection; a lost connection is fine."""
        with contextlib.suppress(smtplib.SMTPServerDisconnected):
            self.__get_server().quit()
        log(logger.info, "Quit server connection")

    def send(
        self,
        fromaddr: str,
        toaddr: str,
        ccaddr: str,
        subject: str,
        msg_part: MIMEText,
        ics_part: MIMEText | None = None,
    ) -> bool:
        """Send the message, with the ics part attached; return success.

        A failure is logged, so that the next mails can still go out.
        """
        toaddr_list = ubase.splitname(toaddr, ",")
        outer = MIMEMultipart("mixed")
        outer["Subject"] = subject.strip()
        outer["From"] = formataddr((self.username, fromaddr))
        outer["To"] = ", ".join(toaddr_list)
        if ccaddr:
            ccaddr_list = ubase.splitname(ccaddr, ",")
            outer["cc"] = ", ".join(ccaddr_list)
            toaddr_list.extend(ccaddr_list)  # add cc addresses to recipients

        outer.attach(msg_part)
        if ics_part is not None:
            ics_part.add_header(
                "Content-Disposition",
                "attachment",
                filename=_("Calendar entry") + ".ics",
            )
            outer.attach(ics_part)

        try:
            self.__get_server().sendmail(
                fromaddr, toaddr_list, outer.as_string()
            )
            log(
                logger.info,
                "Mail from '{}' to '{}' has been completely sent".format(
                    fromaddr, ", ".join(toaddr_list)
                ),
            )
            return True
        except (OSError, ValueError):
            err = traceback.format_exc(limit=0)
            log(
                logger.error,
                err.rstrip()
                + " -> check the e-mail addresses: '{}', '{}'".format(
                    fromaddr, ", ".join(toaddr_list)
                ),
            )
            return False


class EmailNotification(Email):
    """Notify students of their assignments by e-mail."""

    def __init__(self, parent: BaseFrame | wx.Frame) -> None:
        super().__init__(
            conf.opt["email/smtpHost"],
            conf.opt["email/smtpPort"],
            conf.opt["email/userName"],
        )

        self.parent = parent

    # ========== #

    def form_subject(self, mapping: dict[str, str]) -> str:
        """Return the notification subject with ``mapping``, in one line."""
        subject = templating.render_text(get_notify_subject(), mapping)
        return " ".join(subject.split())

    def form_message(self, mapping: dict[str, str]) -> str:
        """Return the html message with ``mapping``."""
        return templating.render_text(get_notify_msg(), mapping, html=True)

    def form_ics(
        self, combi: Combi, mailfrom: str, mapping: dict[str, str]
    ) -> str:
        """Return the iCalendar entry for the node of ``combi``."""
        dtform = "%Y%m%dT%H%M%SZ"
        utcnow = datetime.datetime.now(tz=datetime.UTC)
        utcstart = combi.n.get_exact_dt().astimezone(tz=datetime.UTC)

        dtinit = ubase.uts(combi.n.get_dt(), dtform)
        dtstart = ubase.uts(utcstart, dtform)
        dlength = datetime.timedelta(minutes=combi.n.length[0])
        dtend = ubase.uts(utcstart + dlength, dtform)
        dtstamp = ubase.uts(utcnow, dtform)

        uid = "{}@{}".format(str(dtinit + mapping["n_index"]), PKG_INFO["name"])
        uid = hashlib.md5(
            uid.encode("utf-8"), usedforsecurity=False
        ).hexdigest()

        sender = self.username
        curuser = ubase.get_user("")
        if curuser and curuser != sender:
            sender = f"{curuser} ({sender})"
        form = _("{mtyp}: {title} ({typ}) [!]")
        summary = form.format(
            mtyp=mapping["n_mtyp_str"],
            title=mapping["n_title"],
            typ=mapping["n_typ_str"],
        )

        description = templating.render_scheme(
            "notification_desc.txt.jinja", **mapping
        )
        ics = templating.render_scheme(
            "notification.ics.jinja",
            brand=PKG_INFO["brand"],
            app=PKG_INFO["name"],
            start=dtstart,
            end=dtend,
            stamp=dtstamp,
            organizer=sender,
            mailto=mailfrom,
            uid=uid,
            description=description,
            location=mapping["p_congregation"],
            summary=summary,
        )
        return fold_ics(ics)

    def arrange_and_send(
        self, nodes: list[Node], check_notify_state: bool = False
    ) -> bool | None:
        """Let the user choose notifications for ``nodes`` and send them.

        With ``check_notify_state``, only nodes not notified yet are
        preselected, and the user is asked before notifying again.

        Return `True` if at least one mail was sent, `False` if none, and `None`
        if the user cancelled or chose nothing.
        """
        combis = [n.get_as_combi() for n in nodes]

        # Get email password and save it to password buffer
        if not _password[0]:
            pwdstore = admin.PwdStore(
                conf.opt["email/address"], conf.opt["email/pwdFile"]
            )
            _password[0] = pwdstore.get_pwd()

        # User query for combi selection, password and mail comment
        dlg = maildlg.MailDialog(
            self.parent,
            _("E-mail notification"),
            combis,
            _password[0],
            _globalcomment[0],
            auto_select=check_notify_state,
        )
        if dlg.ShowModal() != wx.ID_OK:
            return

        _password[0] = dlg.get_password()
        _globalcomment[0] = dlg.get_global_comment()
        selcombis = dlg.get_selection_data()
        is_mail_cc = dlg.is_mail_cc()
        dlg.Destroy()
        if not selcombis:
            return

        msgtitle = _("Wait for sending e-mail notifications ...")
        msgview = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self.parent, msgtitle, "", size=dlu(self.parent, (425, 210))
        )
        msgview.set_font(ubase.get_mono_font())
        msgview.CenterOnParent()
        msgview.Disable()
        msgview.Show()

        mailed_names = []
        mailed_names_problems = []
        msg_stream.truncate()
        msg_stream.write(("*" * LOG_WIDTH) + "\n")
        log(logger.info, "Start e-mail notification")

        msgview.append_message(msg_stream.read_and_flush())
        wx.GetApp().Yield(onlyIfNeeded=False)
        try:
            # Login to server
            self.login(conf.opt["email/address"], _password[0])

            # Send notifications to students, by combi information
            notify_again = wx.ID_YES
            for combi in selcombis:
                msgview.append_message(msg_stream.read_and_flush())
                wx.GetApp().Yield(onlyIfNeeded=False)

                name = combi.n.get_name_str()
                dtstr = combi.n.get_dt_str(conf.DT_FORM_NODE)
                blocked = combi.n.is_blocked()
                mailto = combi.s.mailto
                mailto_cc = ""
                if is_mail_cc:
                    mailto_cc = ", ".join(
                        s.mailto
                        for s in combi.n.get_assistant_students()
                        if s.mailto
                    )
                if blocked:
                    log(
                        logger.error,
                        f"Mail to '{name}' failed: Meeting at '{dtstr}' "
                        f"is blocked ({combi.n.get_blocker_comment()})",
                    )
                    mailed_names_problems.append(name)
                    continue
                elif not mailto:
                    log(
                        logger.error,
                        f"Mail to '{name}' failed: No existing email address",
                    )
                    mailed_names_problems.append(name)
                    continue
                elif combi.n.is_dt_in_past():
                    log(
                        logger.warning,
                        f"Mail to '{name}' skipped: The date '{dtstr}' is in "
                        "the past",
                    )
                    mailed_names_problems.append(name)
                    continue
                elif combi.n.is_notified():
                    if notify_again in (wx.ID_NOTOALL, wx.ID_YESTOALL):
                        pass
                    elif (
                        check_notify_state
                        or not combi.n.is_notified_in_period(
                            conf.opt["email/period"]
                        )
                    ):
                        msgdlg = ablib.ui.repldialog.ReplDialog(
                            self.parent,
                            _("Notify again?"),
                            msg=_(
                                "{student} is is already notified!\n"
                                "Notify again?"
                            ).format(student=name),
                        )
                        msgdlg.CenterOnScreen()
                        notify_again = msgdlg.ShowModal()
                        msgdlg.Destroy()

                    if notify_again in (wx.ID_NO, wx.ID_NOTOALL, wx.ID_CANCEL):
                        log(
                            logger.warning,
                            f"Mail to '{mailto} ({name})' is already sent",
                        )
                        if notify_again != wx.ID_NOTOALL:
                            notify_again = wx.ID_YES
                        mailed_names_problems.append(name)
                        continue

                # Map the unique attributes, to access them as variables
                mapping = {}
                mapping.update(conf.get_active_project().get_unique_attr())
                mapping.update(combi.get_unique_attr())
                mapping.update(globalcomment=_globalcomment[0])

                # Form and build subject
                subject = self.form_subject(mapping)

                # Form and build html-message
                msg = self.form_message(mapping)
                msg_part = MIMEText(msg, _subtype="html", _charset="utf-8")
                log(
                    logger.info,
                    f"Building notification to '{name}', for "
                    f"assignment '{combi.n.get_trimmed_title()}' in room "
                    f"'{combi.n.get_room():d}' at {dtstr}, is finished",
                )

                # Form and build ics-attachment
                ics_part = None
                if conf.opt["email/attachIcs"]:
                    ics = self.form_ics(
                        combi, conf.opt["email/address"], mapping=mapping
                    )
                    ics_part = MIMEText(
                        ics,
                        _subtype="calendar;method=REQUEST",
                        _charset="utf-8",
                    )
                    log(logger.info, "Adding iCalendar (.ics) information")

                if not self.send(
                    conf.opt["email/address"],
                    mailto,
                    mailto_cc,
                    subject,
                    msg_part,
                    ics_part,
                ):
                    mailed_names_problems.append(name)
                    continue

                combi.n.notified.append(datetime.datetime.today())
                mailed_names.append(name)

            # Summary messages
            log(
                logger.info,
                "The notification was sent to: {}".format(
                    ", ".join(mailed_names) or "---"
                ),
            )
            if mailed_names_problems:
                log(
                    logger.info,
                    "Some notifications were cancelled for: {}. See messages "
                    "above for more details.".format(
                        ", ".join(mailed_names_problems)
                    ),
                )

        except Exception:  # noqa: BLE001 - user action; logged to the mail report
            err = traceback.format_exc(limit=0)
            log(
                logger.critical,
                err.rstrip() + " -> check your mailing configuration",
            )

        finally:
            # Quit server session
            if self.server is not None:
                self.quit()
                self.server = None

        msgview.append_message(msg_stream.read_and_flush())
        msgview.SetTitle(_("E-mail notification report"))
        msgview.Hide()
        msgview.Enable()
        msgview.ShowModal()

        self.write_logfile()

        return bool(mailed_names)

    def write_logfile(self) -> None:
        """Append the log of this session to the e-mail logfile."""
        header = ""
        if (
            not conf.EMAIL_LOGFILE.exists()
            or not conf.EMAIL_LOGFILE.stat().st_size
        ):
            title = "* {app} e-mail notification report *".format(
                app=PKG_INFO["title"]
            )
            sep = "*" * len(title)
            header = f"{sep}\n{title}\n{sep}\n\n"

        try:
            logmsg = msg_stream.get_stream()
            with conf.EMAIL_LOGFILE.open("a", encoding="utf-8") as f:
                if header:
                    f.write(header)
                f.write(logmsg)
        except OSError:
            err = traceback.format_exc(limit=0)
            log(
                logger.critical,
                err.rstrip()
                + f" -> can't write logfile '{conf.EMAIL_LOGFILE}'",
            )
