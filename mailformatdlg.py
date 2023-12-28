# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        mailformatdlg.py
Author:      Hanöfner Harald
Created:     14.01.2013
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog that allows the formatting of mail/notification templates.

"""

import wx
import wx.stc as stc
import sys
import re
import os
import tempfile
import urllib.request
import webbrowser

import tmoglob
import tmodata
import tmoimg

wildcard_html = "Html file (*.htm;*.html)|*.htm;*.html"

#=============================================================================#

class StcHtmlTextCtrl(stc.StyledTextCtrl):
    def __init__(self, parent, size=wx.DefaultSize, style=0):
        super().__init__(parent, size=size, style=style)
        self.SetMarginWidth(1, 0)  # switch off margin typ 1

        self.setLexHtml()
#        self.SetWrapMode(stc.STC_WRAP_WORD)
#        self.SetWrapIndentMode(stc.STC_WRAPINDENT_SAME)
        self.SetUseHorizontalScrollBar(False)
        self.SetIndent(2)
        self.SetUseTabs(False)
        self.setFont()

    def setLexHtml(self):
        self.SetLexer(stc.STC_LEX_HTML)
        self.StyleSetSpec(stc.STC_H_DEFAULT, "fore:#000000")
        self.StyleSetSpec(stc.STC_H_COMMENT, "fore:#008000")
        self.StyleSetSpec(stc.STC_H_NUMBER, "fore:#FF0000")
        self.StyleSetSpec(stc.STC_H_DOUBLESTRING, "fore:#8000FF")
        self.StyleSetSpec(stc.STC_H_SINGLESTRING, "fore:#8000FF")
        self.StyleSetSpec(stc.STC_H_TAG, "fore:#0000FF")
        self.StyleSetSpec(stc.STC_H_TAGEND, "fore:#0000FF")
        self.StyleSetSpec(stc.STC_H_TAGUNKNOWN, "fore:#000000")
        self.StyleSetSpec(stc.STC_H_ATTRIBUTE, "fore:#FF0000")
        self.StyleSetSpec(stc.STC_H_ATTRIBUTEUNKNOWN, "fore:#000000")
        self.StyleSetSpec(stc.STC_H_SGML_DEFAULT, "fore:#0000FF")
        self.StyleSetSpec(stc.STC_H_CDATA, "fore:#FF8000")
        self.StyleSetSpec(stc.STC_H_VALUE, "fore:#FF8000,back:#FEFDE0")
        self.StyleSetSpec(stc.STC_H_ENTITY, "italic,fore:#000000,back:#FEFDE0")

    def setFont(self, face="Consolas", size=9):
        for style in range(self.GetStyleBitsNeeded()):
            self.StyleSetFaceName(style, face)
            self.StyleSetSize(style, size)

#=============================================================================#

class MailFormatDialog(wx.Dialog):
    def __init__(self, parent, title, subject="", textmessage="",
        htmlmessage="", ishtml=False,
        pos=wx.DefaultPosition, size=(650, 500),
        style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER):
        super().__init__(parent, -1, title, pos, size, style)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # some variables
        self.parent = parent
        self.curfont = tmoglob.get_font(tmoglob.opt["email/fontSize"],
            tmoglob.opt["email/font"])

        # center window on screen on default
        x, y = pos
        if x == -1 and y == -1:
            self.CenterOnScreen(wx.BOTH)

        # build widgets now
        stbox1 = wx.StaticBox(self, -1, _("Subject"))
        self.subjectView = wx.TextCtrl(self, -1, subject, style=wx.TE_RICH)

        #
        stbox2 = wx.StaticBox(self, -1, _("Notification message"))

        self.nb = wx.Notebook(self, -1)
        self.nb.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self.OnPageChanging)

        # imagelist
        self.il = tmoimg.imagelist()
        self.nb.SetImageList(self.il)

        self.win1 = NormalText(self.nb, textmessage)
        self.nb.AddPage(self.win1, _("Normal text"))

        self.win2 = HTMLText(self.nb, htmlmessage)
        self.nb.AddPage(self.win2, _("Html code"))

        #
        self.st1 = wx.StaticText(self, -1, _("Font:"))

        fe = wx.FontEnumerator()
        fe.EnumerateFacenames()
        facenames = sorted([n for n in fe.GetFacenames()
            if not n.startswith("@")])
        self.cb1 = wx.ComboBox(self, -1, tmoglob.opt["email/font"],
            choices=facenames, size=(-1, -1), style=wx.CB_READONLY)
        self.cb1.Bind(wx.EVT_COMBOBOX, self.ChangeFontFacename)

        sizes = [str(i) for i in list(range(5, 13))+list(range(14, 30, 2))]
        self.cb2 = wx.ComboBox(self, -1, tmoglob.opt["email/fontSize"],
            choices=sizes, size=(50, -1))
        self.cb2.Bind(wx.EVT_TEXT, self.ChangeFontSize)

        # buttons
        self.previewHtml = wx.Button(self, -1, _("Preview"),
            style=wx.BU_EXACTFIT)
        self.previewHtml.SetToolTip(_("Preview html code in browser"))

        #
        self.defaultButton = wx.Button(self, -1, _("Set defaults"),
            style=wx.BU_EXACTFIT)
        self.defaultButton.SetToolTip(_("Set default text/code"))

        self.okButton = wx.Button(self, wx.ID_OK, _("Ok"))
        self.cancelButton = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.PreviewHtml, self.previewHtml)
        self.Bind(wx.EVT_BUTTON, self.SetDefaults, self.defaultButton)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.okButton)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.cancelButton)

        # sizer
        boxsizer1 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        boxsizer1.Add(self.subjectView, 0, wx.EXPAND|wx.ALL, 2)

        boxsizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        boxsizer2.Add(self.nb, 1, wx.EXPAND|wx.ALL, 2)

        boxsizer3 = self.fontsizer = wx.BoxSizer(wx.HORIZONTAL)
        boxsizer3.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 5)
        boxsizer3.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 5)
        boxsizer3.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL|wx.LEFT, 5)

        boxsizer4 = self.previewsizer = wx.BoxSizer(wx.HORIZONTAL)
        boxsizer4.Add(self.previewHtml, 0, wx.EXPAND|wx.LEFT, 5)

        btnsizer = wx.BoxSizer(wx.HORIZONTAL)
        btnsizer.Add(boxsizer3, 0, wx.EXPAND|wx.ALL, 0)
        btnsizer.Add(boxsizer4, 0, wx.EXPAND|wx.ALL, 0)
        btnsizer.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.LEFT|wx.RIGHT, 10)
        btnsizer.Add(self.defaultButton, 0, wx.EXPAND|wx.RIGHT|wx.LEFT, 10)
        btnsizer.Add(wx.StaticLine(self, style=wx.VERTICAL), 0,
            wx.EXPAND|wx.ALL, 1)
        btnsizer.Add(self.okButton, 0, wx.EXPAND|wx.LEFT, 10)
        btnsizer.Add(self.cancelButton, 0, wx.EXPAND|wx.LEFT, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(boxsizer1, 0, wx.EXPAND|wx.LEFT|wx.RIGHT|wx.TOP, 5)
        sizer.Add(boxsizer2, 1, wx.EXPAND|wx.LEFT|wx.RIGHT|wx.TOP, 5)
        sizer.Add(btnsizer, 0, wx.EXPAND|wx.ALL, 5)

        self.previewsizer.ShowItems(False)  # hide at initializing
        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.Layout()

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)
        self.SetMinSize(self.GetBestSize())

        # show correct page and font at start
        self.nb.ChangeSelection(int(ishtml))
        wx.CallAfter(self.OnPageChanging)

    #=========================================================================#

    def OnPageChanging(self, event=None):
        ishtml = self.IsMessageHtml()
        curpage = self.nb.GetCurrentPage()
        state = " {}".format(_("[Active]"))

        if ishtml:
            self.fontsizer.ShowItems(False)
            self.previewsizer.ShowItems(True)
        else:
            self.fontsizer.ShowItems(True)
            self.previewsizer.ShowItems(False)
            curpage.textView.SetFont(self.curfont)

        self.nb.SetPageText(0, _("Normal text") + (ishtml^1 and state or ""))
        self.nb.SetPageText(1, _("Html code") + (ishtml and state or ""))
        self.nb.SetPageImage(ishtml^1, tmoimg.num(r"state-cancel"))
        self.nb.SetPageImage(ishtml, tmoimg.num(r"state-apply"))

        self.Layout()
        self.Refresh()
        event and event.Skip()

    #=========================================================================#

    def PreviewHtml(self, event):
        curpage = self.nb.GetPage(1)
        buf = curpage.textView.GetTextRaw()

        name = None
        with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as f:
            f.write(buf)
            name = f.name

        if name:
            url = 'file:{}'.format(urllib.request.pathname2url(name))
            webbrowser.open(url)

    def ChangeFontFacename(self, event=None):
        curpage = self.nb.GetPage(0)
        facename = self.cb1.GetValue()
        self.curfont.SetFaceName(facename)
        curpage.textView.SetFont(self.curfont)
        curpage.textView.SetFocus()

    def ChangeFontSize(self, event=None):
        curpage = self.nb.GetPage(0)
        size = self.cb2.GetValue()
        if size.isdigit():
            size = int(size)
            if 4 < size < 30:
                self.curfont.SetPointSize(size)
                curpage.textView.SetFont(self.curfont)
                curpage.textView.SetFocus()

    def SetDefaults(self, event):
        ishtml = self.IsMessageHtml()
        curpage = self.nb.GetCurrentPage()
        subject = tmoglob.get_notify_subject2lang()

        self.subjectView.ChangeValue(subject)
        if ishtml:
            text = tmoglob.notify_msg_html
            curpage.textView.SetText(text)
        else:
            text = tmoglob.notify_msg
            curpage.textView.ChangeValue(text)

            facename = tmoglob.default_opt["email/font"]
            size = tmoglob.default_opt["email/fontSize"]
            self.cb1.SetValue(facename)
            self.cb2.SetValue(size)
            self.curfont.SetFaceName(facename)
            self.curfont.SetPointSize(int(size))
            curpage.textView.SetFont(self.curfont)
        curpage.textView.SetFocus()

    #=========================================================================#

    def GetSubject(self):
        return self.subjectView.GetValue()

    def GetTextMessage(self):
        page = self.nb.GetPage(0)
        return page.textView.GetValue()

    def GetHtmlMessage(self):
        page = self.nb.GetPage(1)
        return page.textView.GetText()

    def IsMessageHtml(self):
        ishtml = bool(self.nb.GetSelection())
        return ishtml

    def OnOk(self, event):
        facename = self.curfont.GetFaceName()
        size = str(self.curfont.GetPointSize())
        tmoglob.opt["email/font"] = facename
        tmoglob.opt["email/fontSize"] = size
        self.OnClose(event)

    def OnClose(self, event):
        # save last pos, size and col widhts
        tmoglob.opt["dimensions"].save_dim(self)

        if self.parent and self.IsModal():
            self.EndModal(event.GetId())
        else:
            self.SetReturnCode(event.GetId())
            self.Destroy()


class NormalText(wx.Panel):
    def __init__(self, parent, message):
        super().__init__(parent, -1)

        # widgets
        self.textView = wx.TextCtrl(self, -1, message,
            style=wx.TE_MULTILINE|wx.TE_RICH|wx.HSCROLL|wx.BORDER_NONE)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.textView, 1, wx.EXPAND|wx.ALL, 0)

        self.SetSizer(self.BoxAll)


class HTMLText(wx.Panel):
    def __init__(self, parent, message):
        super().__init__(parent, -1)

        # widgets
        self.textView = StcHtmlTextCtrl(self, style=wx.BORDER_NONE)
        self.textView.SetText(message)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.textView, 1, wx.EXPAND|wx.ALL, 0)

        self.SetSizer(self.BoxAll)


if __name__ == '__main__' :
    pass

