# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        studentlist.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Builds a specific listctrl for showing tmodata student objects.

"""

import wx

import tmoimg
import tmoglob
import baselist


_columns = (
    # label, width, alignment, getter, sorter
    baselist.Column(_("Name"), 150, 0,
        lambda a:a.get_name_str()),
    baselist.Column(_("Abbr. firstname"), 50, wx.LIST_FORMAT_CENTRE,
        lambda a:a.afname),
    baselist.Column(_("Group"), 150, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_groups_str()),
    baselist.Column(_("Priority"), 100, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_aprio_str(),
        lambda a:a.aprio),
    baselist.Column(_("Study mode"), 100, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_smode_str(),
        lambda a:a.smode),
    baselist.Column(_("Locked studies"), 60, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_lstudies_str()),
    baselist.Column(_("Phone no."), 100, wx.LIST_FORMAT_CENTRE,
        lambda a:a.phone_no),
    baselist.Column(_("E-Mail"), 100, wx.LIST_FORMAT_CENTRE,
        lambda a:a.mailto),
    baselist.Column(_("Active"), 60, wx.LIST_FORMAT_CENTRE,
        lambda a:a.is_active_str()),
    baselist.Column(_("Gender"), 80, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_gender_str()),
    baselist.Column(_("Allocation note"), 150, 0,
        lambda a:a.amsg,
        image="alloc-hint"),
    baselist.Column(_("Comment"), 100, 0,
        lambda a:a.comment,
        image="comment"),
    )

#=============================================================================#

class StudentList(baselist.BaseListSorted):
    def __init__(self, parent, columns=_columns):
        super().__init__(parent, columns, True)

        self.SetSortState(0, 1)

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        return data.get_gui_img()

    def OnGetItemAttr(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        color = data.get_textcolor()
        return self.GetItemAttr(item_id, color)

if __name__ == "__main__":
    pass






