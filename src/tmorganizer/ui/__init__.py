"""User interface: main window, panels, lists, trees and dialogs."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import wx
from ablib.ui.imglib import ImageLibrary

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame

imglib = ImageLibrary("tmorganizer")

# ============================================================================ #
# Main window access


def get_main_frame() -> BaseFrame:
    """Return the main window; raise :exc:`RuntimeError` if there is none."""
    app = wx.GetApp()
    frame = app.GetTopWindow() if isinstance(app, wx.App) else None
    if frame is None:
        raise RuntimeError("No main window.")
    # The top window is always the BaseFrame created at startup.
    return cast("BaseFrame", frame)
