# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        allocationlist.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Builds the allocation list that shows and filter the current students in the
main view.

"""

import wx

import tmoglob
import tmoimg
import tmodata
import baselist

_columns = (
    # label, width, alignment, getter, sorter
    baselist.Column(_("Name"), 110, 0,
        lambda a:a.s.get_name_str(),
        lambda a:a.s.get_name_str()),
    baselist.Column(_("Distance to last allocation"), 80, wx.LIST_FORMAT_CENTRE,
        lambda a:a.get_dist2last_alloc_str(),
        lambda a:a.get_estimated_next_alloc()),
    baselist.Column(_("Allocation note"), 30, wx.LIST_FORMAT_CENTRE,
        lambda a:a.s.amsg,
        lambda a:a.s.amsg,
        image="alloc-hint"),
    baselist.Column(_("Comment"), 30, wx.LIST_FORMAT_CENTRE,
        lambda a:a.s.comment,
        lambda a:a.s.comment,
        image="comment"),
    )

#=============================================================================#

class AllocationList(baselist.BaseListSorted):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            style=wx.LC_REPORT|wx.LC_VIRTUAL)#|wx.LC_SINGLE_SEL)

        self.setResizeColumn(1)  # the real number; starts from one
        self.SetSortState(1, 1)

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        return data.s.get_gui_img()


if __name__ == '__main__' :
    pass











