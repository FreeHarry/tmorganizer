# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        searchctrl.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Implement a search control field.

"""

import wx

import tmoglob

#=============================================================================#

class SearchCtrl(wx.SearchCtrl):
    def __init__(self, parent, **kwargs):
        kwargs.update({"style":wx.TE_PROCESS_ENTER})
        super().__init__(parent, **kwargs)

        self.ShowCancelButton(False)
        self.SetDescriptiveText(_("Filter"))

        self.Bind(wx.EVT_TEXT, self.OnSearchText)
        self.Bind(wx.EVT_CHILD_FOCUS, self.OnSearchText)

    def OnSearchText(self, event=None):
        state = bool(self.GetValue())
        if state != self.IsCancelButtonVisible():
            wx.CallAfter(self.ShowCancelButton, state)
        event and event.Skip()

    def ChangeValue(self, value):
        super().ChangeValue(value)
        self.OnSearchText()


if __name__ == "__main__":
    pass






