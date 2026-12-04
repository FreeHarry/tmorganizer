# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Offers the gui colors according the current system theme (light or dark).

The colors are also available as attributes of the module 'conf', e.g.
`conf.FG_COLOR_TITLE`. Never store them permanently, because the user can
switch the system theme at any time.
"""

import re

import wx

from tmorganizer import imglib

# The color definitions like {name: (light theme, dark theme)}. Instead of a
# rgb value a system color id can be given.
COLORS = {
    "FG_COLOR_DEFAULT": (wx.SYS_COLOUR_LISTBOXTEXT, wx.SYS_COLOUR_LISTBOXTEXT),
    "FG_COLOR_BLOCKED": ((190, 190, 190), (110, 110, 110)),
    "FG_COLOR_PASSIVE": ((105, 105, 105), (160, 160, 160)),
    "FG_COLOR_NODATA": ((80, 80, 80), (185, 185, 185)),
    "FG_COLOR_FUTURE": ((50, 93, 129), (133, 186, 230)),
    "FG_COLOR_PAST": ((128, 128, 128), (145, 145, 145)),
    "FG_COLOR_INVALID": ((255, 0, 0), (255, 115, 115)),
    "FG_COLOR_STD": ((0, 89, 179), (110, 175, 245)),
    "FG_COLOR_IMPORTANT": ((255, 0, 0), (255, 115, 115)),
    "FG_COLOR_FNODE": ((112, 77, 67), (214, 170, 155)),
    "FG_COLOR_TITLE": ((0, 0, 205), (130, 170, 255)),
    "FG_COLOR_SPEC_VAL": ((32, 96, 59), (125, 205, 160)),
    "FG_COLOR_DISABLED": ((128, 128, 128), (145, 145, 145)),
    "BG_COLOR_MULTI_VALUES": ((255, 206, 157), (112, 72, 32)),
    "BG_COLOR_WINDOW": (wx.SYS_COLOUR_WINDOW, wx.SYS_COLOUR_WINDOW),
    "BG_COLOR_MEETING": ((224, 224, 224), (72, 72, 72)),
    # Drag window
    "FG_COLOR_DRAG": ((0, 0, 0), (240, 240, 240)),
    "BG_COLOR_DRAG": ((255, 255, 225), (48, 48, 48)),
    # Cells of the student import dialog
    "FG_COLOR_CELL": ((0, 0, 0), (255, 255, 255)),
    "FG_COLOR_CELL_CHANGED": ((0, 0, 255), (150, 190, 255)),
    "FG_COLOR_CELL_IGNORE": ((128, 128, 128), (150, 150, 150)),
    "BG_COLOR_CELL_ALLOCATE": ((205, 170, 125), (112, 80, 40)),
    "BG_COLOR_CELL_REPLACE": ((255, 222, 124), (110, 88, 0)),
    "BG_COLOR_CELL_COMBINE": ((127, 255, 212), (0, 92, 70)),
    "BG_COLOR_CELL_IGNORE": ((255, 255, 255), (45, 45, 45)),
    "BG_COLOR_CELL_SELECTION": ((230, 230, 250), (75, 75, 115)),
}

# The selectable themes like {option value: wx appearance}
THEMES = {
    "system": wx.App.Appearance.System,
    "light": wx.App.Appearance.Light,
    "dark": wx.App.Appearance.Dark,
}

# Text colors of the html schemes and their replacements on dark themes
HTML_COLORS_DARK = {
    'color="#005500': 'color="#7dcda0',
    'color="#0000ff': 'color="#82aaff',
    'color="#ff0000': 'color="#ff7373',
}


def is_dark():
    """Returns True if the system uses currently a dark theme"""
    return wx.SystemSettings.GetAppearance().IsDark()


def get_contrast_color(bgcolor):
    """Returns black or white, whichever is better readable on the color"""
    if wx.Colour(bgcolor).GetLuminance() > 0.5:
        return wx.Colour(0, 0, 0)
    return wx.Colour(255, 255, 255)


def get_color(name):
    """Returns the color to the given name according the current theme"""
    value = COLORS[name][is_dark()]
    if isinstance(value, tuple):
        return wx.Colour(*value)
    return wx.SystemSettings.GetColour(value)


def get_state():
    """Returns a comparable value that changes if the theme is switched"""
    return (
        is_dark(),
        wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW).GetRGBA(),
        wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT).GetRGBA(),
    )


# ============================================================================ #


def set_fg(win, name):
    """
    Set the foreground color of the window. The color is adapted if the theme
    is switched.
    name = a name in COLORS or None to reset it to the default color
    """
    win.theme_fg = name
    win.SetForegroundColour(get_color(name) if name else wx.NullColour)


def set_bg(win, name):
    """Same as 'set_fg' for the background color"""
    win.theme_bg = name
    win.SetBackgroundColour(get_color(name) if name else wx.NullColour)


def set_stc_colors(ctrl):
    """
    Set the colors of a plain StyledTextCtrl (without a lexer) according to
    the system theme. They are adapted if the theme is switched.
    """
    from wx import stc

    ctrl.theme_stc = True
    fg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
    bg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
    ctrl.StyleSetForeground(stc.STC_STYLE_DEFAULT, fg)
    ctrl.StyleSetBackground(stc.STC_STYLE_DEFAULT, bg)
    ctrl.StyleClearAll()
    ctrl.StyleSetForeground(
        stc.STC_STYLE_LINENUMBER,
        wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT),
    )
    ctrl.StyleSetBackground(
        stc.STC_STYLE_LINENUMBER,
        wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE),
    )
    ctrl.SetCaretForeground(fg)
    ctrl.SetSelForeground(
        True, wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHTTEXT)
    )
    ctrl.SetSelBackground(
        True, wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHT)
    )


def update_windows(windows=None):
    """
    Adapt all windows to the current theme. A window can implement the method
    'theme_changed' for doing specific things.
    """
    for win in wx.GetTopLevelWindows() if windows is None else windows:
        if getattr(win, "theme_fg", None):
            set_fg(win, win.theme_fg)
        if getattr(win, "theme_bg", None):
            set_bg(win, win.theme_bg)
        if getattr(win, "theme_stc", False):
            set_stc_colors(win)
        if hasattr(win, "theme_changed"):
            win.theme_changed()
        if isinstance(win, wx.ToolBar):
            for i in range(win.GetToolsCount()):
                tool = win.GetToolByPos(i)
                if tool.IsButton():
                    bundle = imglib.adapt(tool.GetNormalBitmapBundle())
                    win.SetToolNormalBitmap(tool.GetId(), bundle)
        update_windows(win.GetChildren())
        win.Refresh()


# ============================================================================ #


def adapt_html(html):
    """Returns the html code with colors suitable to the current theme"""
    if is_dark():
        for light, dark in HTML_COLORS_DARK.items():
            html = re.sub(re.escape(light), dark, html, flags=re.I)
    colors = [
        wx.SystemSettings.GetColour(idn).GetAsString(wx.C2S_HTML_SYNTAX)[:7]
        for idn in (
            wx.SYS_COLOUR_WINDOWTEXT,
            wx.SYS_COLOUR_WINDOW,
            wx.SYS_COLOUR_HOTLIGHT,
        )
    ]
    body = '<body text="{}" bgcolor="{}" link="{}">'.format(*colors)
    return html.replace("<body>", body, 1)
