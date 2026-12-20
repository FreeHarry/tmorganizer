# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Implement a search control field."""

from collections.abc import Callable

import wx


class SearchCtrl(wx.SearchCtrl):
    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent, style=wx.TE_PROCESS_ENTER)

        self.ShowCancelButton(False)
        self.SetDescriptiveText(_("Filter"))

        self.Bind(wx.EVT_TEXT, self.search_text)
        self.Bind(wx.EVT_CHILD_FOCUS, self.search_text)

    def ChangeValue(self, value: str) -> None:
        """Overwrites original wx-method."""
        super().ChangeValue(value)
        self.search_text()

    def search_text(
        self, evt: wx.ChildFocusEvent | wx.CommandEvent | None = None
    ) -> None:
        state = bool(self.GetValue())
        if state != self.IsCancelButtonVisible():
            wx.CallAfter(self.ShowCancelButton, state)
        evt and evt.Skip()

    # ==========#

    def init_search_menu(self, func: Callable[[wx.Menu], None]) -> None:
        """Init the search menu; ``func`` fills it at every call.

        ``func`` takes the menu as its single argument.
        """
        search_menu = wx.Menu()
        self.SetMenu(search_menu)

        def menu_upd(evt: wx.MenuEvent) -> None:
            menu = evt.GetMenu()
            for item in menu.GetMenuItems():
                menu.Delete(item)
            func(menu)

        search_menu.Bind(wx.EVT_MENU_OPEN, menu_upd)
