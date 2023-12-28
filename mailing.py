# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        mailing.py
Author:      Hanöfner Harald
Created:     14.01.2013
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Implement the mailing service for student notifications.

"""

import wx
import sys
import re
import os
import time
import datetime
import smtplib
import traceback
import textwrap
import logging
import hashlib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import hhScrollMsgDlg

import tmoglob
import tmodata
import notifydlg

hmtl_wrapper = """
<html>
  <style>
    span {{white-space:pre;}}
  </style>
  <body style="font-family:{facename}; font-size:{size}pt;">
    {code}
  </body>
</html>
""".strip()

ics_template = """
BEGIN:VCALENDAR
PRODID:-//HarryH Software//NONSGML TMOrganizer//EN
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
"""

#=============================================================================#
# email notification logging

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


logwidth = 111
logindent = 31
def log(logfunc, msg):
    """logs a message wraped"""
    msglines = []
    for line in msg.splitlines():
        msglines.extend(textwrap.wrap(line, width=logwidth,
            initial_indent=' '*logindent, subsequent_indent=' '*logindent))
    logfunc("\n".join(msglines)[logindent:])

# create logger
logger = logging.getLogger('email_notification')
logger.setLevel(logging.DEBUG)

msg_stream = MsgStream()
sh = logging.StreamHandler(msg_stream)

frm = logging.Formatter("%(asctime)s [%(levelname)-8s] %(message)s",
    "%d.%m.%Y %H:%M:%S")
sh.setFormatter(frm)

logger.addHandler(sh)

#=============================================================================#

_password = [""]
_globalcomment = [""]

class Email:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.server = None

    def login(self, emailadress, password, name=""):
        user = emailadress.split("@")[0]
        self.server = smtplib.SMTP_SSL()
        self.server.connect(self.host, self.port)
        self.server.login(user, password)
        log(logger.info,
            "Login to host '{0}' at port '{1:d}' as user '{2} ({3})'".format(
            self.host, self.port, user, name))

    def quit(self):
        try:
            self.server.quit()
        except smtplib.SMTPServerDisconnected:
            pass
        log(logger.info, "* Quit server connection *")

    def send(self, fromaddr, toaddr, ccaddr, subject, msg_part, ics_part=None):
        toaddr_list = tmoglob.splitname(toaddr, ",")
        outer = MIMEMultipart("mixed")
        outer['Subject'] = subject.strip()
        outer['From'] = fromaddr
        outer['To'] = ", ".join(toaddr_list)
        if ccaddr:
            ccaddr_list = tmoglob.splitname(ccaddr, ",")
            outer['cc'] = ", ".join(ccaddr_list)
            toaddr_list.extend(ccaddr_list)  # add cc adresses to recipients

        # add attachments
        outer.attach(msg_part)
        if ics_part is not None:
            ics_part.add_header('Content-Disposition', 'attachment',
                filename=_("Calendar entry") + ".ics")
            outer.attach(ics_part)

        try:
            self.server.sendmail(fromaddr, toaddr_list, outer.as_string())
            log(logger.info,
                "Mail from '{0}' to '{1}' has been completely sent".format(
                fromaddr, ", ".join(toaddr_list)))
        except:
            err = traceback.format_exc(0).split("\n", 1)[1]
            log(logger.error, err.rstrip() +
                " -> check the e-mail addresses: '{0}', '{1}'".format(
                fromaddr, ", ".join(toaddr_list)))


class EmailNotification(Email):
    def __init__(self, parent):
        super().__init__(tmoglob.opt["email/smtpHost"], tmoglob.opt["email/smtpPort"])

        self.parent = parent
        self.__find_opt = re.compile("(.*)\$([0-9]*)\:?([0-9]*)\??([0-9]*)$")
        self.replacer = tmoglob.VariableReplacer()
        self.html_replacer = tmoglob.VariableReplacer(0, escape_var_chars=True)

    #=========================================================================#

    def form_text(self, msg, wrap=False, return_html=False, linesep="\n",
         mapping={}):
        # reset mapping for the replacer
        self.replacer.set_mapping(mapping)

        # split message to lines
        lines = msg.splitlines()

        # tidy and maybe wrap message lines
        tidylines = []
        ignore_lines = 0
        for line in lines:
            # check if line ignoring mode is activ
            if ignore_lines:
                ignore_lines -= 1
                continue

            # remove trailing white spaces
            line = line.rstrip()

            # add empty line
            if not line:
                tidylines.append(line)
                continue

            # check formatting options and add formated line(s)
            match = self.__find_opt.search(line)
            if match:
                # find and set options
                pureline, width, indent, ignore = match.groups()
                pureline = pureline.rstrip()
                width = int(width or 0)
                indent = int(indent or 0)
                ignore = int(ignore or line.endswith("?"))
            else:
                pureline, width, indent, ignore = line, 0, 0, 0

            # replace variables in pure line
            replline, used_vars = self.replacer.replace(pureline)

            # check ignore state; ignore mode is only active, if the initial
            # line has existing variables and all of it are empty
            if ignore and used_vars and not any(used_vars.values()):
                ignore_lines = ignore-1
                continue

            # check wrapping mode and add lines
            flines = replline.splitlines()  # maybe var values have line sep's
            if wrap and width > 0:
                for n, fline in enumerate(flines):
                    if not fline:
                        tidylines.append(fline)  # add empty line always
                        continue
                    elif n:
                        fline = ' '*indent + fline  # set indent from line 1

                    # do wrapping
                    wlines = textwrap.wrap(fline, width=width,
                        subsequent_indent=' '*indent)
                    tidylines.extend(wlines)
            else:
                tidylines.extend(flines)

        # build text
        if return_html:
            code = ["    <span>{}</span><br>".format(l) for l in tidylines]
            text = hmtl_wrapper.format(facename=tmoglob.opt["email/font"],
                size=tmoglob.opt["email/fontSize"], code="\n".join(code))
        else:
            text = linesep.join(tidylines)

        return text

    def form_html(self, msg, mapping={}):
        # reset mapping for the replacer
        self.html_replacer.set_mapping(mapping)
        replmsg, used_vars = self.html_replacer.replace(msg)
        return replmsg

    def form_ics(self, combi, mailfrom, mapping={}):
        # build ics keywords
        dtform = "%Y%m%dT%H%M%SZ"
        utcnow = datetime.datetime.utcnow()
        offset = utcnow - datetime.datetime.now()

        dtinit = tmoglob.uts(combi.n.get_dt(), dtform)
        dtstart = tmoglob.uts(combi.n.get_exact_dt() + offset, dtform)
        dlength = datetime.timedelta(minutes=combi.n.length[0])
        dtend = tmoglob.uts(combi.n.get_exact_dt() + offset + dlength, dtform)
        dtstamp = tmoglob.uts(utcnow, dtform)
        dtmodified = dtstamp

        uid = "%s@TMOrganizer" % str(dtinit+mapping["n_index"])
        uid = hashlib.md5(uid.encode("utf-8")).hexdigest()
        sender = mapping["sendername"]
        location = mapping["p_congregation"]

        form = _("{mtyp}: {title} ({typ}) [!]")
        summary = form.format(mtyp=mapping["n_mtyp_str"],
            title=mapping["n_title"], typ=mapping["n_typ_str"])

        description = self.form_text(tmoglob.notify_ics_desc, True,
            mapping=mapping)
        formed_description = ""
        for line in description.splitlines():
            if formed_description:
                formed_description += " "
            formed_description += "%s\\n\n" % line

        # build ics mapping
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

        # formatting
        ics = self.form_text(ics_template.strip(), mapping=ics_mapping)
        return ics

    def arrange_and_send(self, nodes, check_notify_state=False):
        combis = [n.get_as_combi() for n in nodes]

        # get email password and save it to password buffer
        if not _password[0]:
            pwdfile = tmoglob.PwdFile(tmoglob.opt["email/pwdFile"])
            _password[0] = pwdfile.get_pwd()

        # user query for combi selection, password and mail comment
        dlg = notifydlg.NotifyDialog(self.parent,
            _("E-mail notification"),
            combis, _password[0], _globalcomment[0],
            auto_select=check_notify_state)
        if dlg.ShowModal() != wx.ID_OK:
            return

        _password[0] = dlg.GetPassword()
        _globalcomment[0] = dlg.GetGlobalComment()
        selcombis = dlg.GetSelectionData()
        is_mail_cc = dlg.IsMailCc()
        dlg.Destroy()
        if not selcombis:
            return

        # show message view
        msgtitle = _("Wait for sending e-mail notifications ...")
        msgview = hhScrollMsgDlg.ScrolledMessageDialog(self.parent,
            msgtitle, "", size=(850, 500))
        msgview.SetFont(tmoglob.get_font())
        msgview.CenterOnParent()
        msgview.Disable()
        msgview.Show()

        # initialize logging
        mailed_names = []
        msg_stream.truncate()
        msg_stream.write(("*"*logwidth) + "\n")
        log(logger.info, "* Start e-mail notification *")

        # update message view
        msgview.AppendMessage(msg_stream.read_and_flush())
        wx.GetApp().Yield(onlyIfNeeded=False)
        try:
            # login to server
            self.login(tmoglob.opt["email/address"], _password[0],
                tmoglob.opt["email/userName"])

            # send notifications to students, by combi information
            for combi in selcombis:
                # update message view
                msgview.AppendMessage(msg_stream.read_and_flush())
                wx.GetApp().Yield(onlyIfNeeded=False)

                # check data for notification
                name = combi.n.get_name_str()
                dtstr = combi.n.get_dt_str(tmoglob.dt_form_node)
                block = combi.n.get_block()
                mailto = combi.s.mailto
                mailto_cc = ""
                if is_mail_cc:
                    mailto_cc = ", ".join(s.mailto for s in
                        combi.n.get_assistant_students() if s.mailto)
                if block:
                    log(logger.error, "Mailing failed: meeting at '{}' "
                        "is blocked ({})".format(dtstr, block))
                    continue
                elif not mailto:
                    log(logger.error, "Mail to '{}' failed: no existing email "
                        "address".format(name))
                    continue
                elif combi.n.is_dt_in_past():
                    log(logger.warning, "The date '{}' is in the past".format(
                        dtstr))
                    continue
                elif combi.n.is_notified():
                    jump = True
                    if check_notify_state or not combi.n.is_notified_in_period(
                        tmoglob.opt["email/period"]):
                        msgdlg = wx.MessageDialog(msgview,
                            _("{student} is is already notified! "
                            "Notify again?").format(student=name),
                            _("Notify again?"), wx.YES_NO|wx.ICON_INFORMATION)
                        if msgdlg.ShowModal() == wx.ID_YES:
                            jump = False
                    if jump:
                        log(logger.warning,
                            "Mail to '{0} ({1})' is already sent".format(
                            mailto, name))
                        continue

                # build the mapping holds unique attributes in a dict, for
                # accessing variables
                mapping = {}
                mapping.update(tmoglob.p.get_unique_attr())
                mapping.update(combi.get_unique_attr())
                mapping.update(
                    globalcomment=_globalcomment[0],
                    sendername=tmoglob.opt["email/userName"])

                # form and build subject
                subject = self.form_text(tmoglob.get_notify_subject2lang(),
                    mapping=mapping)

                # form and build html-message
                if tmoglob.opt["email/notifyIsHtml"]:
                    msg = self.form_html(tmoglob.get_notify_msg2lang(True),
                        mapping=mapping)
                else:
                    msg = self.form_text(tmoglob.get_notify_msg2lang(),
                         True, True, mapping=mapping)
                msg_part = MIMEText(msg, _subtype="html", _charset="utf-8")
                log(logger.info, "Building notification to '{0}', for "
                    "assignment '{1}' in room '{2:d}' at {3}, is "
                    "finished".format(name, combi.n.get_trimmed_title(),
                        combi.n.get_room(), dtstr))

                # form and build ics-attachment
                ics_part = None
                if tmoglob.opt["email/attachIcs"]:
                    ics = self.form_ics(combi, tmoglob.opt["email/address"],
                        mapping=mapping)
                    ics_part = MIMEText(ics, _subtype="calendar;method=REQUEST",
                        _charset="utf-8")
                    log(logger.info, "Adding iCalendar (.ics) information")

                # send message to server
                self.send(tmoglob.opt["email/address"], mailto, mailto_cc,
                    subject, msg_part, ics_part)

                # set combi state
                combi.n.notified.append(datetime.datetime.today())
                mailed_names.append(name)

            # quit server session
            log(logger.info, "The notification was sent to: {}".format(
                ", ".join(mailed_names) or "---"))

        except Exception as err:
            err = traceback.format_exc(0).split("\n", 1)[1]
            log(logger.critical, err.rstrip() +
                " -> check your mailing configuration")
        finally:
            if self.server is not None:
                self.quit()
                self.server = None

        # update message view
        msgview.AppendMessage(msg_stream.read_and_flush())
        msgview.SetTitle(_("E-mail notification report"))
        msgview.Hide()
        msgview.Enable()
        msgview.ShowModal()

        # write logging messages to logfile
        self.write_logfile()

        return bool(mailed_names)

    def write_logfile(self):
        # build header
        header = ""
        if not os.path.exists(tmoglob.email_logfile) or not \
            os.path.getsize(tmoglob.email_logfile):
            header += "******************************************\n"
            header += "* TMOrganizer e-mail notification report *\n"
            header += "******************************************\n\n"

        # write logging to file
        try:
            logmsg = msg_stream.get_stream()
            with open(tmoglob.email_logfile, "a", encoding="utf-8") as f:
                if header:
                    f.write(header)
                f.write(logmsg)
        except:
            err = traceback.format_exc(0).split("\n", 1)[1]
            log(logger.critical, err.rstrip() +
                " -> can't write logfile '{}'".format(tmoglob.email_logfile))

if __name__ == '__main__' :
    pass

