# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Builds the details panel that is shown on the mainview.
"""

import wx
import wx.html
from wx import html2 as webview

from tmorganizer.ui import theme
from tmorganizer.utils import ubase

# ============================================================================ #


class DetailsPanel(wx.Panel):
    def __init__(self, parent, use_native_os_view=False):
        super().__init__(parent, -1, style=wx.BORDER_THEME)

        # Variables
        self.use_native_os_view = use_native_os_view
        self.html = ""  # the current page without any theme adaptions

        if self.use_native_os_view:
            self.webview = webview.WebView.New(self)
            self.webview.EnableContextMenu(False)
        else:
            self.webview = wx.html.HtmlWindow(self)
            font = ubase.get_font()
            self.webview.SetStandardFonts(
                font.GetPointSize(), font.GetFaceName()
            )
            self.webview.SetBorders(5)
            self.webview.Bind(wx.EVT_KEY_DOWN, self.key_stroke)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.webview, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(sizer)

    # ========== #

    def key_stroke(self, evt):
        key = evt.GetKeyCode()
        if evt.ControlDown():
            if key == ord("C"):
                text = self.webview.SelectionToText()
                ubase.set_clipbrd_text(text)
        evt.Skip()

    # ========== #

    def theme_changed(self):
        """Adapt the page to the current theme"""
        self.set_page(self.html)

    def set_page(self, html):
        self.html = html
        html = theme.adapt_html(html)
        if self.use_native_os_view:
            self.webview.SetPage(html, "")
        else:
            self.webview.SetPage(html)
