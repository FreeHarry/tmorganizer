# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Builds the details panel that is shown on the mainview."""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx
import wx.html
from ablib.ui import theme
from wx import html2 as webview

from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame

# ============================================================================ #


class DetailsPanel(wx.Panel):
    def __init__(
        self,
        parent: BaseFrame | wx.SplitterWindow,
        use_native_os_view: bool = False,
    ) -> None:
        super().__init__(parent, -1, style=wx.BORDER_THEME)

        # Variables
        self.use_native_os_view = use_native_os_view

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

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        key = evt.GetKeyCode()
        # Only the HtmlWindow binds this handler.
        if (
            evt.ControlDown()
            and key == ord("C")
            and isinstance(self.webview, wx.html.HtmlWindow)
        ):
            text = self.webview.SelectionToText()
            ubase.set_clipbrd_text(text)
        evt.Skip()

    # ========== #

    def set_page(self, html: str) -> None:
        html = theme.adapt_html(html)
        if isinstance(self.webview, wx.html.HtmlWindow):
            self.webview.SetPage(html)
        else:
            self.webview.SetPage(html, "")
