# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        blockdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for modifying the blocking state and messsage.

"""

import wx

import tmoimg
import tmodata
import tmoglob

#=============================================================================#

class BlockMeetingDialog(wx.Dialog):
    def __init__(self, parent, nodes):
        super().__init__(parent, -1, "",
            (-1, -1), (-1, -1), style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # set title
        self.SetTitle(ngettext(
            "Block meeting", "Block {num} meetings",
            len(nodes)).format(num=len(nodes)))

        # variables
        self.parent = parent
        self.nodes = nodes

        # build a combined node; it is a deep copy of first node and reset with
        # defaults if necessary
        self.orgnode = nodes[0].get_deepcopy()
        for attr, default in (
             ("block", tmoglob.joker),):
            if hasattr(self.nodes[0], attr):
                cur_value = getattr(self.nodes[0], attr)
                setattr(self.orgnode, attr, cur_value)
                for orgnode in self.nodes[1:]:
                    if hasattr(orgnode, attr):
                        value = getattr(orgnode, attr)
                        if value != cur_value:
                            setattr(self.orgnode, attr, default)
                            break

        # build the modification node (a deep copy from orgnode)
        self.node = self.orgnode.get_deepcopy()

        # gui
        stbox1 = wx.StaticBox(self, -1, _("Blocking reason"))
        self.tc1 = wx.TextCtrl(self, -1, self.node.get_block_str(),
            size=(300, -1), style=wx.TE_RICH2)
        self.tc1.SetToolTip(
            _("An empty blocking reason means no blocking!"))
        self.Bind(wx.EVT_TEXT, self.OnText, self.tc1)
        if self.node.block == tmoglob.joker:
            self.tc1.SetBackgroundColour(tmoglob.color_multi_values)

        bmp = tmoimg.bmp(r"delete")
        self.butdel = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel.SetToolTip(_("Remove the blocking"))
        self.butdel.SetBitmap(bmp)
        self.butdel.Enable(not self.tc1.IsEmpty())
        self.Bind(wx.EVT_BUTTON, self.OnRemoveBlocking, self.butdel)

        # events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # sizer
        self.Box100 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        self.Box100.Add(self.tc1, 1, wx.EXPAND|wx.RIGHT, 2)
        self.Box100.Add(self.butdel, 0, wx.EXPAND|wx.ALL, 0)

        self.Box500 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box500.Add(self.b1, 1, wx.EXPAND|wx.ALL, 5)
        self.Box500.Add(self.b2, 1, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 5)
        self.BoxAll.Add(self.Box500, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()
        self.SetMinSize(self.GetBestSize())

    #=========================================================================#

    def OnText(self, event):
        self.butdel.Enable(not self.tc1.IsEmpty())
        event.Skip()

    def OnRemoveBlocking(self, event):
        self.tc1.SetValue("")

    def GetBlock(self):
        return self.tc1.GetValue().strip()

    def OnOk(self, event):
        block = self.GetBlock() or None  # empty string is None

        # do update nodes
        if self.orgnode.block == block:
            event.SetId(wx.ID_CANCEL)
        else:
            clear = False
            if block:
                # check if already assigned names should be cleared when
                # blocking is active
                occupied = set()
                for node in self.nodes:
                    if node.has_name() or node.assistants:
                        occupied.add(node)
                    for subnode in node.iter_all():
                        if subnode.has_name() or subnode.assistants:
                            occupied.add(node)
                            break
                if occupied:
                    # show info message
                    msg = ngettext(
                        "The meeting have already allocated names.",
                        "{num} meetings have already allocated names.",
                        len(occupied)).format(num=len(occupied))
                    msg += "\n" + _("Clear names at blocking?")
                    msgdlg = wx.MessageDialog(self, msg, _("Clear names?"),
                       wx.YES_NO|wx.CANCEL|wx.NO_DEFAULT|wx.ICON_INFORMATION)
                    returncode = msgdlg.ShowModal()
                    if returncode == wx.ID_YES:
                        clear = True
                    elif returncode == wx.ID_CANCEL:
                        return

            for node in self.nodes:
                node.block = block
                if clear:
                    node.clear()
                    for subnode in node.iter_all():
                        subnode.clear()

        self.OnClose(event)

    def OnClose(self, event):
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

if __name__ == '__main__' :
    pass











