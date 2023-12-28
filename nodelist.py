# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        nodelist.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Builds a specific listctrl for showing tmodata node objects.

"""

import wx
import sys

import tmoimg
import tmoglob
import tmodata
import baselist

_columns = (
   # label, width, alignment, getter, sorter, ...
   baselist.Column(_("Date"), 150, 0,
        lambda a:a.get_exact_dt_str(tmoglob.dt_form_node),
        lambda a:a.get_exact_dt(),
        sorter2=lambda a:a.get_index()),
    baselist.Column(_("Room"), 25, wx.LIST_FORMAT_CENTRE,
        lambda a:str(a.get_room()),
        lambda a:a.get_room(),
        image="door"),
    baselist.Column(_("Title"), 300, 0,
        lambda a:a.get_trimmed_title(),
        lambda a:a.title),
    baselist.Column(_("Scheme"), 100, 0,
        lambda a:a.scheme,
        lambda a:a.scheme),
    baselist.Column(_("Length"), 80, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_minutes_str(),
        lambda a:(a.length[0], a.gap)),
    baselist.Column(_("Type"), 80, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_type_str(),
        lambda a:a.get_type_str()),
    baselist.Column(_("Student"), 120, wx.LIST_FORMAT_RIGHT,
        lambda a:a.get_name_str(),
        lambda a:a.get_name_str()),
    baselist.Column(_("Assistants"), 120, 0,
        lambda a:a.get_assistants_str(),
        lambda a:a.get_assistants_str()),
    baselist.Column(_("Study no."), 80, wx.LIST_FORMAT_RIGHT,
        lambda a:isinstance(a, tmodata.JNode) and str(a.study or "") or "",
        lambda a:isinstance(a, tmodata.JNode) or 0,
        image=r"study"),
    baselist.Column(_("Study closed"), 35, wx.LIST_FORMAT_CENTRE,
        lambda a:isinstance(a, tmodata.JNode) and a.is_sdone_checkmark() or "",
        lambda a:isinstance(a, tmodata.JNode) and a.sdone or False,
        image="sdone"),
    baselist.Column(_("Exercise done"), 35, wx.LIST_FORMAT_CENTRE,
        lambda a:isinstance(a, tmodata.JNode) and a.is_edone_checkmark() or "",
        lambda a:isinstance(a, tmodata.JNode) and a.edone or False,
        image="edone"),
    baselist.Column(_("Notified at"), 100, wx.LIST_FORMAT_CENTRE,
        lambda a:a.is_notified_str(),
        lambda a:a.is_notified()),
    baselist.Column(_("Comment"), 100, 0,
        lambda a:a.comment,
        lambda a:a.comment,
        image="comment"),
    )

#=============================================================================#

class NodeList(baselist.BaseListSorted):
    def __init__(self, parent, columns=_columns):
        super().__init__(parent, columns, True)

        self.setResizeColumn(len(columns))
        self.SetSortState(0, 0)
        self.SetAssistantChecker()

    #=========================================================================#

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

    #=========================================================================#

    def GetItemText2Data(self, data, col):
        func = self.columns[col].getter
        text = func(data)
        if text and self.assistant_checker:
            if col == 6 and not self.IsAssistant(data):
                text = tmoglob.sym_arrow_right + " " + text
            elif col == 7 and self.IsAssistant(data):
                text = tmoglob.sym_arrow_right + " " + text
        return text

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        return data.get_gui_img(is_assistent=self.IsAssistant(data))

    def OnGetItemAttr(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        color = data.get_textcolor()
        return self.GetItemAttr(item_id, color)


if __name__ == "__main__":
    pass






