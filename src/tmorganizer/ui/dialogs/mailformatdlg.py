"""A dialog to edit the subject and HTML message of notifications."""

import tempfile
import urllib.request

import ablib.ospath
import wx
from ablib.ui import theme
from jinja2 import TemplateSyntaxError
from wx import stc as stc

from tmorganizer import conf, mailing, templating, ui
from tmorganizer.utils import ubase

# ============================================================================ #
# HTML editor


class StcHtmlTextCtrl(stc.StyledTextCtrl):
    """Text editor with HTML syntax colouring."""

    def __init__(
        self,
        parent: wx.StaticBox,
        size: wx.Size = wx.DefaultSize,
        style: int = 0,
    ) -> None:
        super().__init__(parent, size=size, style=style)
        self.SetMarginWidth(1, 0)  # switch off margin type 1

        self.SetFont(ubase.get_font())
        self.set_lex_html()
        self.SetUseHorizontalScrollBar(False)
        self.SetIndent(2)
        self.SetUseTabs(False)

    # ========== #

    def set_lex_html(self) -> None:
        """Colour the text as HTML, adapted to the theme."""
        self.SetLexer(stc.STC_LEX_HTML)
        self.styles = {
            stc.STC_H_DEFAULT: "fore:#000000",
            stc.STC_H_COMMENT: "fore:#008000",
            stc.STC_H_NUMBER: "fore:#FF0000",
            stc.STC_H_DOUBLESTRING: "fore:#8000FF",
            stc.STC_H_SINGLESTRING: "fore:#8000FF",
            stc.STC_H_TAG: "fore:#0000FF",
            stc.STC_H_TAGEND: "fore:#0000FF",
            stc.STC_H_TAGUNKNOWN: "fore:#000000",
            stc.STC_H_ATTRIBUTE: "fore:#FF0000",
            stc.STC_H_ATTRIBUTEUNKNOWN: "fore:#000000",
            stc.STC_H_SGML_DEFAULT: "fore:#0000FF",
            stc.STC_H_CDATA: "fore:#FF8000",
            stc.STC_H_VALUE: "fore:#FF8000,back:#FEFDE0",
            stc.STC_H_ENTITY: "italic,fore:#000000,back:#FEFDE0",
        }
        theme.set_stc_colors(self, self.styles)


# ============================================================================ #
# Dialog


class MailFormatDialog(wx.Dialog):
    """Dialog to edit the notification subject and HTML message."""

    def __init__(
        self,
        parent: wx.Window,
        title: str,
        subject: str = "",
        htmlmessage: str = "",
        style: int = wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
    ) -> None:
        super().__init__(parent, -1, title, style=style)
        self.SetIcon(ui.get_main_frame().GetIcon())

        # Some variables
        self.parent = parent

        stbox1 = wx.StaticBox(self, -1, _("Subject"))
        self.subject_view = wx.TextCtrl(stbox1, -1, subject, style=wx.TE_RICH)

        #
        stbox2 = wx.StaticBox(self, -1, _("Notification message"))
        self.textview = StcHtmlTextCtrl(stbox2, style=wx.BORDER_NONE)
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

        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def preview_html(self, evt: wx.CommandEvent | None) -> None:
        """Show the message in the web browser via a temporary file."""
        buf = self.textview.GetTextRaw()

        name = None
        with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as f:
            f.write(buf)
            name = f.name

        if name:
            url = f"file:{urllib.request.pathname2url(name)}"
            ablib.ospath.open_default_webbrowser(url)

    def set_defaults(self, evt: wx.CommandEvent | None) -> None:
        """Reset subject and message to the defaults."""
        self.subject_view.ChangeValue(mailing.get_default_subject())
        self.textview.SetText(mailing.get_default_msg())
        self.textview.SetFocus()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close the dialog, unless a text has a syntax error."""
        for ctrl, text in (
            (self.subject_view, self.get_subject()),
            (self.textview, self.get_html_message()),
        ):
            try:
                templating.check_syntax(text)
            except TemplateSyntaxError as err:
                msgdlg = wx.MessageDialog(
                    self,
                    _("Error in line {num}:\n{error}").format(
                        num=err.lineno, error=err.message
                    ),
                    _("Error"),
                    wx.OK | wx.ICON_ERROR,
                )
                msgdlg.ShowModal()
                if ctrl is self.textview:
                    self.textview.GotoLine(err.lineno - 1)
                ctrl.SetFocus()
                return
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        conf.opt["dimensions"].save_dim(self)

        if self.parent and self.IsModal():
            self.EndModal(evt.GetId())
        else:
            self.SetReturnCode(evt.GetId())
            self.Destroy()

    # ========== #

    def get_subject(self) -> str:
        return self.subject_view.GetValue()

    def get_html_message(self) -> str:
        return self.textview.GetText()
