#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Builds the details panel that is shown on the mainview.
"""

import wx
import wx.html
import wx.html2 as webview

from tmorganizer.utils import basic


#=============================================================================#


class DetailsPanel(wx.Panel):
    def __init__(self, parent, use_native_os_view=False):
        super().__init__(parent, -1, style=wx.BORDER_THEME)

        # Variables
        self.use_native_os_view = use_native_os_view

        if self.use_native_os_view:
            self.webview = webview.WebView.New(self)
            self.webview.EnableContextMenu(False)
        else:
            self.webview = wx.html.HtmlWindow(self)
            font = basic.get_font()
            self.webview.SetStandardFonts(font.GetPointSize(),
                                          font.GetFaceName())
            self.webview.SetBorders(5)
            self.webview.Bind(wx.EVT_KEY_DOWN, self.OnKey)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.webview, 1, wx.EXPAND | wx.ALL, 0)

        self.SetSizer(self.BoxAll)

    #==========#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("C"):
                text = self.webview.SelectionToText()
                basic.set_clipbrd_text(text)
        event.Skip()

    def SetPage(self, html):
        if self.use_native_os_view:
            self.webview.SetPage(html, "")
        else:
            self.webview.SetPage(html)
