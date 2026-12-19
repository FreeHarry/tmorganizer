# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Implement the mailing service for student notifications.
"""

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

import ablib.ui.repldialog
import ablib.ui.scrollmsgdialog
import wx
from ablib.ui.scaling import dlu

from tmorganizer import PKG_INFO, conf
from tmorganizer.ui.dialogs import maildlg
from tmorganizer.utils import admin, replagent, ubase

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


def get_notify_subject():
    """Returns the notification subject to the current active language"""
    default = _("! Notification to your Assignment !")
    return conf.opt["email/notifySubj"].setdefault(
        conf.transl.language, default
    )


def get_notify_msg():
    """Returns the notification message to the current active language"""
    return conf.opt["email/notifyMsg"].setdefault(
        conf.transl.language, conf.NOTIFY_MSG_HTML
    )


def set_notify_subject(subject):
    """Set the current active language notification subject"""
    conf.opt["email/notifySubj"][conf.transl.language] = subject


def set_notify_msg(msg):
    """Set the current active language notification message"""
    conf.opt["email/notifyMsg"][conf.transl.language] = msg


# ============================================================================ #
# Email notification logging


class MsgStream:
    """Pseudo file like object"""

    def __init__(self):
        self.stream = []
        self.buf = []

    def get_stream(self):
        return "".join(self.stream + self.buf)

    def write(self, s):
        self.buf.append(s)

    def read(self, *attr):
        return "".join(self.buf)

    def readlines(self, *attr):
        return self.buf

    def flush(self, *attr):
        pass

    def truncate(self, *attr):
        self.stream = []
        self.buf = []

    def read_and_flush(self):
        s = "".join(self.buf)
        self.stream.extend(self.buf)
        self.buf = []
        return s


def log(logfunc, msg):
    """logs a message wraped"""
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

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.propagate = False

msg_stream = MsgStream()
sh = logging.StreamHandler(msg_stream)
sh.setFormatter(logfrm)
logger.addHandler(sh)

# ============================================================================ #

_password = [""]
_globalcomment = [""]


class Email:
    def __init__(self, host, port, username=""):
        self.host = host
        self.port = port
        self.username = username
        self.server = None

    def login(self, emailadress, password):
        user = emailadress.split("@")[0]
        self.server = smtplib.SMTP_SSL(host=self.host)
        self.server.connect(self.host, self.port)
        self.server.login(user, password)
        log(
            logger.info,
            "Login to host '{0}' at port '{1:d}' as user '{2} ({3})'".format(
                self.host, self.port, user, self.username
            ),
        )

    def quit(self):
        try:
            self.server.quit()
        except smtplib.SMTPServerDisconnected:
            pass
        log(logger.info, "Quit server connection")

    def send(self, fromaddr, toaddr, ccaddr, subject, msg_part, ics_part=None):
        toaddr_list = ubase.splitname(toaddr, ",")
        outer = MIMEMultipart("mixed")
        outer["Subject"] = subject.strip()
        outer["From"] = formataddr((self.username, fromaddr))
        outer["To"] = ", ".join(toaddr_list)
        if ccaddr:
            ccaddr_list = ubase.splitname(ccaddr, ",")
            outer["cc"] = ", ".join(ccaddr_list)
            toaddr_list.extend(ccaddr_list)  # add cc adresses to recipients

        # Add attachments
        outer.attach(msg_part)
        if ics_part is not None:
            ics_part.add_header(
                "Content-Disposition",
                "attachment",
                filename=_("Calendar entry") + ".ics",
            )
            outer.attach(ics_part)

        try:
            self.server.sendmail(fromaddr, toaddr_list, outer.as_string())
            log(
                logger.info,
                "Mail from '{0}' to '{1}' has been completely sent".format(
                    fromaddr, ", ".join(toaddr_list)
                ),
            )
        except Exception:
            err = traceback.format_exc(limit=0)
            log(
                logger.error,
                err.rstrip()
                + " -> check the e-mail addresses: '{0}', '{1}'".format(
                    fromaddr, ", ".join(toaddr_list)
                ),
            )


class EmailNotification(Email):
    _find_options = re.compile(r"(.*)\$([0-9]*)\:?([0-9]*)\??([0-9]*)$")

    def __init__(self, parent):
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
        self, msg, wrap=False, return_html=False, linesep="\n", mapping={}
    ):
        """
        Rules for line wrap and indentation ...

        These rules allows to set the line length and the hanging indentation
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

        # Reset mapping for the replacer
        self.replacer.set_mapping(mapping)

        # Split message to lines
        lines = msg.splitlines()

        # Tidy and maybe wrap message lines
        tidylines = []
        ignore_lines = 0
        for line in lines:
            # Check if line ignoring mode is activ
            if ignore_lines:
                ignore_lines -= 1
                continue

            # Remove trailing white spaces
            line = line.rstrip()

            # Add empty line
            if not line:
                tidylines.append(line)
                continue

            # Check formatting options and add formated line(s)
            match = self._find_options.search(line)
            if match:
                # Find and set options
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

            # Check wrapping mode and add lines
            flines = replline.splitlines()  # maybe var values have line sep's
            if wrap and width > 0:
                for n, fline in enumerate(flines):
                    if not fline:
                        tidylines.append(fline)  # add empty line always
                        continue
                    elif n:
                        fline = " " * indent + fline  # set indent from line 1

                    # Do wrapping
                    wlines = textwrap.wrap(
                        fline, width=width, subsequent_indent=" " * indent
                    )
                    tidylines.extend(wlines)
            else:
                tidylines.extend(flines)

        # Build text
        if return_html:
            font = ubase.get_font()  # as default font in html
            code = ["    <span>{}</span><br>".format(s) for s in tidylines]
            text = HTML_WRAPPER.format(
                facename=font.GetFaceName(),
                size=font.GetPointSize(),
                code="\n".join(code),
            )
        else:
            text = linesep.join(tidylines)

        return text

    def form_html(self, msg, mapping={}):
        # Reset mapping for the replacer
        self.html_replacer.set_mapping(mapping)
        replmsg, used_vars = self.html_replacer.replace(msg)
        return replmsg

    def form_ics(self, combi, mailfrom, mapping={}):
        # Build ics keywords
        dtform = "%Y%m%dT%H%M%SZ"
        utcnow = datetime.datetime.now(tz=datetime.UTC)
        utcstart = combi.n.get_exact_dt().astimezone(tz=datetime.timezone.utc)

        dtinit = ubase.uts(combi.n.get_dt(), dtform)
        dtstart = ubase.uts(utcstart, dtform)
        dlength = datetime.timedelta(minutes=combi.n.length[0])
        dtend = ubase.uts(utcstart + dlength, dtform)
        dtstamp = ubase.uts(utcnow, dtform)
        dtmodified = dtstamp

        uid = "{}@{}".format(str(dtinit + mapping["n_index"]), PKG_INFO["name"])
        uid = hashlib.md5(uid.encode("utf-8")).hexdigest()

        sender = self.username
        curuser = ubase.get_user("")
        if curuser and curuser != sender:
            sender = "{} ({})".format(curuser, sender)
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
            formed_description += "{}\\n\n".format(line)

        # Build ics mapping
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

    def arrange_and_send(self, nodes, check_notify_state=False):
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

        # Show message view
        msgtitle = _("Wait for sending e-mail notifications ...")
        msgview = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self.parent, msgtitle, "", size=dlu(self.parent, (425, 210))
        )
        msgview.set_font(ubase.get_mono_font())
        msgview.CenterOnParent()
        msgview.Disable()
        msgview.Show()

        # Initialize logging
        mailed_names = []
        mailed_names_problems = []
        msg_stream.truncate()
        msg_stream.write(("*" * LOG_WIDTH) + "\n")
        log(logger.info, "Start e-mail notification")

        # Update message view
        msgview.append_message(msg_stream.read_and_flush())
        wx.GetApp().Yield(onlyIfNeeded=False)
        try:
            # Login to server
            self.login(conf.opt["email/address"], _password[0])

            # Send notifications to students, by combi information
            notify_again = wx.ID_YES
            for combi in selcombis:
                # Update message view
                msgview.append_message(msg_stream.read_and_flush())
                wx.GetApp().Yield(onlyIfNeeded=False)

                # Check data for notification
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
                        "Mail to '{}' failed: Meeting at '{}' "
                        "is blocked ({})".format(
                            name, dtstr, combi.n.get_blocker_comment()
                        ),
                    )
                    mailed_names_problems.append(name)
                    continue
                elif not mailto:
                    log(
                        logger.error,
                        "Mail to '{}' failed: No existing email address".format(
                            name
                        ),
                    )
                    mailed_names_problems.append(name)
                    continue
                elif combi.n.is_dt_in_past():
                    log(
                        logger.warning,
                        "Mail to '{}' skipped: The date '{}' is in the "
                        "past".format(name, dtstr),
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
                            "Mail to '{} ({})' is already sent".format(
                                mailto, name
                            ),
                        )
                        if notify_again != wx.ID_NOTOALL:
                            notify_again = wx.ID_YES
                        mailed_names_problems.append(name)
                        continue

                # Build the mapping holds unique attributes in a dict, for
                # accessing variables
                mapping = {}
                mapping.update(conf.p.get_unique_attr())
                mapping.update(combi.get_unique_attr())
                mapping.update(globalcomment=_globalcomment[0])

                # Form and build subject
                subject = self.form_text(get_notify_subject(), mapping=mapping)

                # Form and build html-message
                msg = self.form_html(get_notify_msg(), mapping=mapping)
                msg_part = MIMEText(msg, _subtype="html", _charset="utf-8")
                log(
                    logger.info,
                    "Building notification to '{0}', for "
                    "assignment '{1}' in room '{2:d}' at {3}, is "
                    "finished".format(
                        name,
                        combi.n.get_trimmed_title(),
                        combi.n.get_room(),
                        dtstr,
                    ),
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

                # Send message to server
                self.send(
                    conf.opt["email/address"],
                    mailto,
                    mailto_cc,
                    subject,
                    msg_part,
                    ics_part,
                )

                # Set combi state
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

        except Exception:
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

        # Update message view
        msgview.append_message(msg_stream.read_and_flush())
        msgview.SetTitle(_("E-mail notification report"))
        msgview.Hide()
        msgview.Enable()
        msgview.ShowModal()

        # Write logging messages to logfile
        self.write_logfile()

        return bool(mailed_names)

    def write_logfile(self):
        # Build header
        header = ""
        if (
            not conf.EMAIL_LOGFILE.exists()
            or not conf.EMAIL_LOGFILE.stat().st_size
        ):
            title = "* {app} e-mail notification report *".format(
                app=PKG_INFO["title"]
            )
            sep = "*" * len(title)
            header = "{}\n{}\n{}\n\n".format(sep, title, sep)

        # Write logging to file
        try:
            logmsg = msg_stream.get_stream()
            with conf.EMAIL_LOGFILE.open("a", encoding="utf-8") as f:
                if header:
                    f.write(header)
                f.write(logmsg)
        except Exception:
            err = traceback.format_exc(limit=0)
            log(
                logger.critical,
                err.rstrip()
                + " -> can't write logfile '{}'".format(conf.EMAIL_LOGFILE),
            )
