# ============================================================================ #
# Author and Copyright © 2016-2023 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Shows a dialog that allows the formatting of mail/notification templates.
"""

import tempfile
import urllib.request

import ablib.ospath
import wx
from wx import stc as stc

from tmorganizer import conf, i18n
from tmorganizer.utils import ubase

# ============================================================================ #


class StcHtmlTextCtrl(stc.StyledTextCtrl):
    def __init__(self, parent, size=wx.DefaultSize, style=0):
        super().__init__(parent, size=size, style=style)
        self.SetMarginWidth(1, 0)  # switch off margin typ 1

        self.set_lex_html()
        self.SetUseHorizontalScrollBar(False)
        self.SetIndent(2)
        self.SetUseTabs(False)
        self.SetFont(ubase.get_font())

    def set_lex_html(self):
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


# ============================================================================ #


class MailFormatDialog(wx.Dialog):
    def __init__(
        self,
        parent,
        title,
        subject="",
        htmlmessage="",
        style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
    ):
        super().__init__(parent, -1, title, style=style)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Some variables
        self.parent = parent

        # Build widgets now
        stbox1 = wx.StaticBox(self, -1, _("Subject"))
        self.subject_view = wx.TextCtrl(self, -1, subject, style=wx.TE_RICH)

        #
        stbox2 = wx.StaticBox(self, -1, _("Notification message"))
        self.textview = StcHtmlTextCtrl(self, style=wx.BORDER_NONE)
        self.textview.SetText(htmlmessage)

        # Buttons
        self.preview_html_btn = wx.Button(
            self, -1, _("Preview"), style=wx.BU_EXACTFIT
        )
        self.preview_html_btn.SetToolTip(_("Preview html code in browser"))

        self.default_btn = wx.Button(
            self, -1, _("Set defaults"), style=wx.BU_EXACTFIT
        )
        self.default_btn.SetToolTip(_("Set default text/code"))

        self.okbut = wx.Button(self, wx.ID_OK, _("Ok"))
        self.cancelbut = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.preview_html, self.preview_html_btn)
        self.Bind(wx.EVT_BUTTON, self.set_defaults, self.default_btn)
        self.Bind(wx.EVT_BUTTON, self.commit, self.okbut)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.cancelbut)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer.Add(self.subject_view, 0, wx.EXPAND | wx.ALL, 2)

        sizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer2.Add(self.textview, 1, wx.EXPAND | wx.ALL, 2)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.preview_html_btn, 0, wx.EXPAND | wx.RIGHT, 0)
        sizer3.Add(wx.Size(100, -1), 1, wx.EXPAND | wx.ALL, 0)
        sizer3.Add(self.default_btn, 0, wx.EXPAND | wx.RIGHT | wx.RIGHT, 10)
        sizer3.Add(
            wx.StaticLine(self, style=wx.VERTICAL), 0, wx.EXPAND | wx.ALL, 1
        )
        sizer3.Add(self.okbut, 0, wx.EXPAND | wx.LEFT, 10)
        sizer3.Add(self.cancelbut, 0, wx.EXPAND | wx.LEFT, 5)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 5)
        sizer4.Add(sizer2, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 5)
        sizer4.Add(sizer3, 0, wx.EXPAND | wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer4)
        self.Layout()

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

    def preview_html(self, evt):
        buf = self.textview.GetTextRaw()

        name = None
        with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as f:
            f.write(buf)
            name = f.name

        if name:
            url = "file:{}".format(urllib.request.pathname2url(name))
            ablib.ospath.open_default_webbrowser(url)

    def set_defaults(self, evt):
        self.subject_view.ChangeValue(i18n.get_notify_subject())
        self.textview.SetText(conf.NOTIFY_MSG_HTML)
        self.textview.SetFocus()

    # ========== #

    def get_subject(self):
        return self.subject_view.GetValue()

    def get_html_message(self):
        return self.textview.GetText()

    def commit(self, evt):
        self.close_window(evt)

    def close_window(self, evt):
        # Save last pos, size and col widhts
        conf.opt["dimensions"].save_dim(self)

        if self.parent and self.IsModal():
            self.EndModal(evt.GetId())
        else:
            self.SetReturnCode(evt.GetId())
            self.Destroy()
