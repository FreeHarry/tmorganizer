"""User interface: main window, panels, lists, trees and dialogs."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import wx

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame


# ============================================================================ #
# Main window access


def get_main_frame() -> BaseFrame:
    """Return the application's main window.

    :raises RuntimeError: If there is no main window.
    """
    app = wx.GetApp()
    frame = app.GetTopWindow() if isinstance(app, wx.App) else None
    if frame is None:
        raise RuntimeError("No main window.")
    # The top window is always the BaseFrame created at startup.
    return cast("BaseFrame", frame)
