# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        detailspanel.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Builds the details panel that is shown on the mainview.

"""

import wx
import wx.html
import wx.html2 as webview
import webbrowser

import tmoglob
import tmoimg
import tmodata


#=============================================================================#


class DetailsPanel(wx.Panel):
    def __init__(self, parent, use_native_os_view=False):
        super().__init__(parent, -1)

        # variables
        self.parent = parent  # mainwin; must be instance of tmogui.TMOWin
        self.use_native_os_view = use_native_os_view

        if self.use_native_os_view:
            self.webview = webview.WebView.New(self)
        else:
            self.webview = wx.html.HtmlWindow(self)
            font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
            self.webview.SetStandardFonts(font.GetPointSize(),
                font.GetFaceName())
            self.webview.SetBorders(5)
            self.webview.Bind(wx.EVT_KEY_DOWN, self.OnKey)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.webview, 1, wx.EXPAND|wx.ALL, 0)

        self.SetSizer(self.BoxAll)

    #=========================================================================#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("C"):
                text = self.webview.SelectionToText()
                tmoglob.set_clipbrd_text(text)
        event.Skip()

    def SetPage(self, html):
        if self.use_native_os_view:
            self.webview.SetPage(html, "")
        else:
            self.webview.SetPage(html)


if __name__ == '__main__' :
    pass











