#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Builds a specific listctrl for showing node objects.
"""

import wx

from tmorganizer import conf, imglib
from tmorganizer.core import units
from tmorganizer.ui import baselist

COLUMNS = (
    baselist.Column(_("Date"), 150, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.get_exact_dt_str(conf.DT_FORM_NODE),
                    sorter=[lambda d:d.get_exact_dt(), lambda d:d.get_index()],
                    ),
    baselist.Column(_("Room"), 25, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: str(d.get_room()),
                    sorter=lambda d: d.get_room(),
                    image=imglib.pos("door"),
                    ),
    baselist.Column(_("Title"), 300, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.get_trimmed_title(),
                    sorter=lambda d: d.title,
                    ),
    baselist.Column(_("Scheme"), 100, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.scheme,
                    sorter=lambda d: d.scheme,
                    ),
    baselist.Column(_("Length"), 80, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.get_minutes_str(),
                    sorter=lambda d: (d.length[0], d.gap),
                    ),
    baselist.Column(_("Type"), 80, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.get_type_str(),
                    sorter=lambda d: d.get_type_str(),
                    ),
    baselist.Column(_("Student"), 120, wx.LIST_FORMAT_RIGHT,
                    getter=lambda d: d.get_name_str(),
                    sorter=lambda d: d.get_name_str(),
                    ),
    baselist.Column(_("Assistants"), 120, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.get_assistants_str_full(),
                    sorter=lambda d: d.get_assistants_str_full(),
                    ),
    baselist.Column(_("Study no."), 80, wx.LIST_FORMAT_RIGHT,
                    getter=lambda d: isinstance(
                        d, units.JNode) and d.get_study_str(mode=1) or "",
                    sorter=lambda d: isinstance(
                        d, units.JNode) and d.get_study_id() or ("", 0),
                    image=imglib.pos("study"),
                    ),
    baselist.Column(_("Notified at"), 100, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.is_notified_str(),
                    sorter=lambda d: d.is_notified(),
                    ),
    baselist.Column(_("Comment"), 100, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.comment,
                    sorter=lambda d: d.comment,
                    image=imglib.pos("comment"),
                    ),
)

#=============================================================================#


class NodeList(baselist.BaseList):
    def __init__(self, parent, columns=COLUMNS):
        super().__init__(parent, columns)

        self.SetAutoResizeColumns(-1)
        self.SetSortState(0, reverse=True)
        self.SetAssistantChecker()

    #==========#

    def SetAssistantChecker(self, name=None):
        if name is None:
            self.assistant_checker = None
        else:
            self.assistant_checker = name

    def IsAssistant(self, data):
        if self.assistant_checker:
            if self.assistant_checker in data.assistants:
                if self.assistant_checker != data.name:
                    return True

    #==========#

    def OnGetItemImage(self, item_id):
        data = self.GetDataFromIndex(item_id)
        return data.get_gui_img(is_assistant=self.IsAssistant(data))

    def OnGetItemAttr(self, item_id):
        data = self.GetDataFromIndex(item_id)
        color = data.get_textcolor()
        return self.GetItemAttr(item_id, fgcolor=color)
