#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog that allows the formatting of mail/notification templates.
"""

import tempfile
import urllib.request
import webbrowser

import wx
import wx.stc as stc

from tmorganizer import conf, i18n
from tmorganizer.utils import basic


#=============================================================================#


class StcHtmlTextCtrl(stc.StyledTextCtrl):
    def __init__(self, parent, size=wx.DefaultSize, style=0):
        super().__init__(parent, size=size, style=style)
        self.SetMarginWidth(1, 0)  # switch off margin typ 1

        self.setLexHtml()
        self.SetUseHorizontalScrollBar(False)
        self.SetIndent(2)
        self.SetUseTabs(False)
        self.SetFont(basic.get_font())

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


#=============================================================================#


class MailFormatDialog(wx.Dialog):
    def __init__(self, parent, title, subject="", htmlmessage="",
                 style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER):
        super().__init__(parent, -1, title, style=style)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Some variables
        self.parent = parent

        # Build widgets now
        stbox1 = wx.StaticBox(self, -1, _("Subject"))
        self.subjectView = wx.TextCtrl(self, -1, subject, style=wx.TE_RICH)

        #
        stbox2 = wx.StaticBox(self, -1, _("Notification message"))
        self.textview = StcHtmlTextCtrl(self, style=wx.BORDER_NONE)
        self.textview.SetText(htmlmessage)

        # Buttons
        self.previewHtml = wx.Button(self, -1, _("Preview"),
                                     style=wx.BU_EXACTFIT)
        self.previewHtml.SetToolTip(_("Preview html code in browser"))


        self.defaultButton = wx.Button(self, -1, _("Set defaults"),
                                       style=wx.BU_EXACTFIT)
        self.defaultButton.SetToolTip(_("Set default text/code"))

        self.okbut = wx.Button(self, wx.ID_OK, _("Ok"))
        self.cancelbut = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.PreviewHtml, self.previewHtml)
        self.Bind(wx.EVT_BUTTON, self.SetDefaults, self.defaultButton)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.okbut)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.cancelbut)

        # Sizer
        boxsizer1 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        boxsizer1.Add(self.subjectView, 0, wx.EXPAND | wx.ALL, 2)

        boxsizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        boxsizer2.Add(self.textview, 1, wx.EXPAND | wx.ALL, 2)

        btnsizer = wx.BoxSizer(wx.HORIZONTAL)
        btnsizer.Add(self.previewHtml, 0, wx.EXPAND | wx.RIGHT, 0)
        btnsizer.Add(wx.Size(100, -1), 1, wx.EXPAND | wx.ALL, 0)
        btnsizer.Add(self.defaultButton, 0, wx.EXPAND | wx.RIGHT | wx.RIGHT, 10)
        btnsizer.Add(wx.StaticLine(self, style=wx.VERTICAL), 0,
                     wx.EXPAND | wx.ALL, 1)
        btnsizer.Add(self.okbut, 0, wx.EXPAND | wx.LEFT, 10)
        btnsizer.Add(self.cancelbut, 0, wx.EXPAND | wx.LEFT, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(boxsizer1, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 5)
        sizer.Add(boxsizer2, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 5)
        sizer.Add(btnsizer, 0, wx.EXPAND | wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)


    def PreviewHtml(self, event):
        buf = self.textview.GetTextRaw()

        name = None
        with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as f:
            f.write(buf)
            name = f.name

        if name:
            url = 'file:{}'.format(urllib.request.pathname2url(name))
            webbrowser.open(url)

    def SetDefaults(self, event):
        self.subjectView.ChangeValue(i18n.get_notify_subject())
        self.textview.SetText(conf.NOTIFY_MSG_HTML)
        self.textview.SetFocus()

    #==========#

    def GetSubject(self):
        return self.subjectView.GetValue()

    def GetHtmlMessage(self):
        return self.textview.GetText()

    def OnOk(self, event):
        self.OnClose(event)

    def OnClose(self, event):
        # Save last pos, size and col widhts
        conf.opt["dimensions"].save_dim(self)

        if self.parent and self.IsModal():
            self.EndModal(event.GetId())
        else:
            self.SetReturnCode(event.GetId())
            self.Destroy()
