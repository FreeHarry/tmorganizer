# ============================================================================ #
# Author and Copyright © 2016-2023 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Implement a search control field.
"""

import wx


class SearchCtrl(wx.SearchCtrl):
    def __init__(self, parent, **kwargs):
        kwargs.update({"style": wx.TE_PROCESS_ENTER})
        super().__init__(parent, **kwargs)

        self.ShowCancelButton(False)
        self.SetDescriptiveText(_("Filter"))

        self.Bind(wx.EVT_TEXT, self.search_text)
        self.Bind(wx.EVT_CHILD_FOCUS, self.search_text)

    def ChangeValue(self, value):
        """Overwrites original wx-method"""
        super().ChangeValue(value)
        self.search_text()

    def search_text(self, evt=None):
        state = bool(self.GetValue())
        if state != self.IsCancelButtonVisible():
            wx.CallAfter(self.ShowCancelButton, state)
        evt and evt.Skip()

    # ==========#

    def init_search_menu(self, func):
        """Init the search menu and allow to update it at every call. The `func`
        takes the menu as a single argument and should be use to fill the menu
        with its items.
        """
        search_menu = wx.Menu()
        self.SetMenu(search_menu)

        def menu_upd(evt):
            menu = evt.GetMenu()
            for item in menu.GetMenuItems():
                menu.Delete(item)
            func(menu)

        search_menu.Bind(wx.EVT_MENU_OPEN, menu_upd)
