"""Implement the mailing service for student notifications."""

from __future__ import annotations

import contextlib
import datetime
import hashlib
import logging
import re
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

from tmorganizer import PKG_INFO, conf
from tmorganizer.ui.dialogs import maildlg
from tmorganizer.utils import admin, replagent, ubase

if TYPE_CHECKING:
    from collections.abc import Callable

    from tmorganizer.core.agents import Combi
    from tmorganizer.core.units import Node
    from tmorganizer.ui.mainwin import BaseFrame

logger = logging.getLogger(__name__)

# Template definitions
HTML_WRAPPER = """
<html>
  <style>
    span {{white-space:pre;}}
  </style>
  <body style="font-family:{facename}; font-size:{size}pt;">
    {code}
  </body>
</html>
""".strip()

ICS_TEMPLATE = """
BEGIN:VCALENDAR
PRODID:-//{brand}//NONSGML {name}//EN
VERSION:2.0
CALSCALE:GREGORIAN
BEGIN:VEVENT
DTSTART:$DTSTART
DTEND:$DTEND
DTSTAMP:$DTSTAMP
ORGANIZER;CN=$ORGANIZER:MAILTO:$MAILTO
UID:$UID
DESCRIPTION:$DESCRIPTION
LAST-MODIFIED:$MODIFIED
LOCATION:$LOCATION
SEQUENCE:0
STATUS:CONFIRMED
SUMMARY:$SUMMARY
TRANSP:OPAQUE
BEGIN:VALARM
ACTION:DISPLAY
DESCRIPTION:This is an event reminder
TRIGGER:-P3D
END:VALARM
END:VEVENT
END:VCALENDAR
""".format(**PKG_INFO)

# Logging options
LOG_WIDTH = 111
LOG_INDENT = 31

# ============================================================================ #
# Notification texts (per active language)


def get_notify_subject() -> str:
    """Return the notification subject of the active language."""
    default = _("! Notification to your Assignment !")
    return conf.opt["email/notifySubj"].setdefault(
        conf.transl.language, default
    )


def get_notify_msg() -> str:
    """Return the notification message of the active language."""
    return conf.opt["email/notifyMsg"].setdefault(
        conf.transl.language, conf.NOTIFY_MSG_HTML
    )


def set_notify_subject(subject: str) -> None:
    """Set the current active language notification subject."""
    conf.opt["email/notifySubj"][conf.transl.language] = subject


def set_notify_msg(msg: str) -> None:
    """Set the current active language notification message."""
    conf.opt["email/notifyMsg"][conf.transl.language] = msg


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

    _find_options = re.compile(r"(.*)\$([0-9]*)\:?([0-9]*)\??([0-9]*)$")

    def __init__(self, parent: BaseFrame | wx.Frame) -> None:
        super().__init__(
            conf.opt["email/smtpHost"],
            conf.opt["email/smtpPort"],
            conf.opt["email/userName"],
        )

        self.parent = parent
        self.replacer = replagent.Replacer()
        self.html_replacer = replagent.Replacer(0, escape_var_chars=True)

    # ========== #

    def form_text(
        self,
        msg: str,
        wrap: bool = False,
        return_html: bool = False,
        linesep: str = "\n",
        mapping: dict[str, str] | None = None,
    ) -> str:
        """Return ``msg`` with variables replaced, wrapped by its line rules.

        These rules allow to set the line length and the hanging indentation
        for pure text messages. It makes it possible to control the line length
        even when using variables, because it can have a variable length.
        Moreover there is a chance to ignore a single line (and also its
        trailing lines) completely, if the used variables within these lines are
        all empty. Altogether this makes the formatting very flexible.

        The specification is: $[Line length][:indentation][?:line skip]
        Note: The formatting definition has to always be positioned at the end!

        Examples:
        - If you want to wrap a long line after 79 characters, then add to the
          line end: "$79"
        - If you need additional a hanging indentation of 10 characters, add to
          the line end: "$79:10"
        - In case you want to skip the current and the next line and if it is
          possible that all used variables are empty, add: "$?2"
          The counter represents the skipped lines, if all used variables are
          empty.
        - A complete line with variable and line wrapping might look like:
          "SCHEME:    $n_scheme $79:10"
        - A complete line with variable, line wrapping and line skipping might
          look like: "COMMENT: $n_comment $79:9?2"
        """
        if mapping is None:
            mapping = {}
        self.replacer.set_mapping(mapping)

        lines = msg.splitlines()

        # Tidy and maybe wrap message lines
        tidylines = []
        ignore_lines = 0
        for line in lines:
            if ignore_lines:
                ignore_lines -= 1
                continue

            line = line.rstrip()

            if not line:
                tidylines.append(line)
                continue

            match = self._find_options.search(line)
            if match:
                pureline, width, indent, ignore = match.groups()
                pureline = pureline.rstrip()
                width = int(width or 0)
                indent = int(indent or 0)
                ignore = int(ignore or line.endswith("?"))
            else:
                pureline, width, indent, ignore = line, 0, 0, 0

            # Replace variables in pure line
            replline, used_vars = self.replacer.replace(pureline)

            # Check ignore state; ignore mode is only active, if the initial
            # line has existing variables and all of it are empty
            if ignore and used_vars and not any(used_vars.values()):
                ignore_lines = ignore - 1
                continue

            flines = replline.splitlines()  # maybe var values have line sep's
            if wrap and width > 0:
                for n, fline in enumerate(flines):
                    if not fline:
                        tidylines.append(fline)  # add empty line always
                        continue
                    elif n:
                        fline = " " * indent + fline  # set indent from line 1

                    wlines = textwrap.wrap(
                        fline, width=width, subsequent_indent=" " * indent
                    )
                    tidylines.extend(wlines)
            else:
                tidylines.extend(flines)

        if return_html:
            font = ubase.get_font()  # as default font in html
            code = [f"    <span>{s}</span><br>" for s in tidylines]
            text = HTML_WRAPPER.format(
                facename=font.GetFaceName(),
                size=font.GetPointSize(),
                code="\n".join(code),
            )
        else:
            text = linesep.join(tidylines)

        return text

    def form_html(self, msg: str, mapping: dict[str, str] | None = None) -> str:
        """Return the html message ``msg`` with its variables replaced."""
        if mapping is None:
            mapping = {}
        self.html_replacer.set_mapping(mapping)
        replmsg, _used_vars = self.html_replacer.replace(msg)
        return replmsg

    def form_ics(
        self, combi: Combi, mailfrom: str, mapping: dict[str, str] | None = None
    ) -> str:
        """Return the iCalendar entry for the node of ``combi``."""
        if mapping is None:
            mapping = {}
        dtform = "%Y%m%dT%H%M%SZ"
        utcnow = datetime.datetime.now(tz=datetime.UTC)
        utcstart = combi.n.get_exact_dt().astimezone(tz=datetime.UTC)

        dtinit = ubase.uts(combi.n.get_dt(), dtform)
        dtstart = ubase.uts(utcstart, dtform)
        dlength = datetime.timedelta(minutes=combi.n.length[0])
        dtend = ubase.uts(utcstart + dlength, dtform)
        dtstamp = ubase.uts(utcnow, dtform)
        dtmodified = dtstamp

        uid = "{}@{}".format(str(dtinit + mapping["n_index"]), PKG_INFO["name"])
        uid = hashlib.md5(
            uid.encode("utf-8"), usedforsecurity=False
        ).hexdigest()

        sender = self.username
        curuser = ubase.get_user("")
        if curuser and curuser != sender:
            sender = f"{curuser} ({sender})"
        location = mapping["p_congregation"]
        form = _("{mtyp}: {title} ({typ}) [!]")
        summary = form.format(
            mtyp=mapping["n_mtyp_str"],
            title=mapping["n_title"],
            typ=mapping["n_typ_str"],
        )

        description = self.form_text(
            conf.NOTIFY_ICS_DESC, True, mapping=mapping
        )
        formed_description = ""
        for line in description.splitlines():
            if formed_description:
                formed_description += " "
            formed_description += f"{line}\\n\n"

        ics_mapping = {
            "DTSTART": dtstart,
            "ORGANIZER": sender,
            "LOCATION": location,
            "DTEND": dtend,
            "DTSTAMP": dtstamp,
            "MAILTO": mailfrom,
            "UID": uid,
            "MODIFIED": dtmodified,
            "SUMMARY": summary,
            "DESCRIPTION": formed_description.rstrip(),
        }

        # Formatting
        ics = self.form_text(ICS_TEMPLATE.strip(), mapping=ics_mapping)
        return ics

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

                # Build the mapping holds unique attributes in a dict, for
                # accessing variables
                mapping = {}
                mapping.update(conf.get_active_project().get_unique_attr())
                mapping.update(combi.get_unique_attr())
                mapping.update(globalcomment=_globalcomment[0])

                # Form and build subject
                subject = self.form_text(get_notify_subject(), mapping=mapping)

                # Form and build html-message
                msg = self.form_html(get_notify_msg(), mapping=mapping)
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
                    "Some notifications were canceled for: {}. See messages "
                    "above for more details.".format(
                        ", ".join(mailed_names_problems)
                    ),
                )

        # Boundary of a user action: any error goes to the user.
        except Exception:  # noqa: BLE001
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
