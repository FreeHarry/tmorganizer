#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for managing meeting templates.
"""

import wx

import aclib.ui.scrollmsgdialog

from tmorganizer import conf, imglib
from tmorganizer.core import units
from tmorganizer.utils import basic
from tmorganizer.ui import baselist
from tmorganizer.ui.dialogs import renamedlg

COLUMNS = (
    baselist.Column(_("Type"), 100, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d[0],
                    ),
    baselist.Column(_("Title"), 200, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d[1].title,
                    ),
    baselist.Column(_("Subnodes"), 50, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: str(len(list(d[1]))),
                    ),
    baselist.Column(_("Comment"), 100, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d[1].comment,
                    ),
)

#=============================================================================#


class MModelList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS, size=(500, 250))

        self.SetAutoResizeColumns(0)

    #==========#

    def OnGetItemImage(self, item_id):
        return imglib.pos(r"mnode")


#=============================================================================#

class MModelManager(wx.Dialog):
    def __init__(self, parent):
        super().__init__(parent, -1, _("Meeting model manager"),
                         (-1, -1), (-1, -1),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.is_modify = False

        # Create widgets
        self.modellist = MModelList(self)
        self.modellist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.RenameItem)

        # Buttons

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)
        self.tb1.SetToolBitmapSize((16, 16))

        bmp = imglib.bmp(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new meeting model"))
        self.Bind(wx.EVT_TOOL, self.AddItem, item)

        bmp = imglib.bmp(r"rename")
        item = self.tb1.AddTool(-1, "", bmp, _("Rename meeting model"))
        self.Bind(wx.EVT_TOOL, self.RenameItem, item)

        bmp = imglib.bmp(r"edit")
        item = self.tb1.AddTool(-1, "", bmp, _("Edit meeting model"))
        self.Bind(wx.EVT_TOOL, self.ShowInfo, item)

        self.tb1.AddSeparator()

        bmp = imglib.bmp(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete meeting models"))
        self.Bind(wx.EVT_TOOL, self.DeleteItems, item)

        self.tb1.Realize()

        # Close button
        self.butclose = wx.Button(self, wx.ID_CANCEL, _("Close"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.butclose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # Sizer
        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.modellist, 1, wx.EXPAND | wx.ALL, 0)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 20)
        self.Box200.Add(wx.Size(40, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box200.Add(self.butclose, 0, wx.LEFT | wx.RIGHT, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Update list
        wx.CallAfter(self.UpdateList)

    #==========#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.DeleteItems(None)
        elif key == wx.WXK_F2:
            self.RenameItem(None)
        elif key == wx.WXK_F5:
            self.UpdateList()
        event.Skip()

    def ShowInfo(self, event):
        title = _("Information")
        dlg = aclib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self, title, conf.MMANANGER_INFO_TEMPLATE,
            msgmode="WEBVIEW", size=(350, 300))
        dlg.SetFont(basic.get_font())
        dlg.CenterOnParent()
        dlg.ShowModal()

    def UpdateList(self):
        data = sorted(conf.p.mmodels.models.items())
        self.modellist.UpdateList(data)
        self.modellist.SetFocus()

    def IsNameExisting(self, typ):
        if typ not in conf.p.mmodels.models:
            return False
        msgdlg = wx.MessageDialog(
            self, _("The item exist already!"),
            _("Error"), wx.OK | wx.ICON_ERROR)
        msgdlg.ShowModal()
        return True

    #==========#

    def AddItem(self, event):
        title = _("Add model")

        # Show dialog
        dlg = renamedlg.NameDialog(self, title, _("New, empty model"))
        if dlg.ShowModal() == wx.ID_OK:
            newmtyp = dlg.GetValue()

            mmodels = conf.p.mmodels.models
            if not self.IsNameExisting(newmtyp):
                newmmodel = units.MNode()
                newmmodel.mtyp = newmtyp
                mmodels[newmtyp] = newmmodel

                self.modellist.AppendVirtualItem((newmtyp, newmmodel))
                self.is_modify = True  # mark modification

        dlg.Destroy()

    def RenameItem(self, event):
        sel = self.modellist.GetSelectionsDataTuple()
        if not sel:
            return

        item_id, data = sel[0]
        oldmtyp, mnode = data
        title = _("Rename model type")

        # Show dialog
        dlg = renamedlg.NameDialog(self, title, oldmtyp)
        if dlg.ShowModal() == wx.ID_OK:
            newmtyp = dlg.GetValue()

            mmodels = conf.p.mmodels.models
            if newmtyp != oldmtyp and not self.IsNameExisting(newmtyp):
                mmodels[newmtyp] = mmodels.pop(oldmtyp)
                mmodels[newmtyp].mtyp = newmtyp
                data = (newmtyp, mmodels[newmtyp])
                self.modellist.SetDataToIndex(item_id, data)
                self.modellist.RefreshItem(item_id)

                # Update types in all real meetings
                for mnode in conf.p.meetings:
                    if mnode.mtyp == oldmtyp:
                        mnode.mtyp = newmtyp

                # Update types in all blockers
                for block_id in list(conf.p.mblocker.blockers):
                    mtyp, start, end = block_id
                    if mtyp == oldmtyp:
                        newblock_id = (newmtyp, start, end)
                        if newblock_id in conf.p.mblocker.blockers:
                            continue
                        conf.p.mblocker.blockers[newblock_id] = \
                            conf.p.mblocker.blockers.pop(block_id)
                conf.p.mblocker.update_core_buffers()

                self.is_modify = True  # mark modification

    def DeleteItems(self, event):
        sel = self.modellist.GetSelectionsDataTuple()
        if not sel:
            return

        # Show info message
        msg = ngettext(
            "Delete the model?",
            "Delete {num} models?",
            len(sel)).format(num=len(sel))
        msgdlg = wx.MessageDialog(
            self, msg, _("Delete?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION)
        if msgdlg.ShowModal() == wx.ID_YES:
            # Do deleting
            self.modellist.Freeze()
            itemnames = set()
            while sel:
                item_id, data = sel.pop(-1)
                mtyp, mnode = data
                self.modellist.DeleteVirtualItem(item_id)
                itemnames.add(mtyp)
                conf.p.mmodels.models.pop(mtyp)
            self.modellist.Thaw()
            self.modellist.Refresh()

            # Update types in all real meetings
            for mnode in conf.p.meetings:
                if mnode.mtyp in itemnames:
                    mnode.mtyp = 0

            # Update types in all blockers
            for block_id in list(conf.p.mblocker.blockers):
                mtyp, start, end = block_id
                if mtyp in itemnames:
                    newblock_id = (0, start, end)
                    if newblock_id in conf.p.mblocker.blockers:
                        continue
                    conf.p.mblocker.blockers.pop(block_id)
            conf.p.mblocker.update_core_buffers()

            self.is_modify = True  # mark modification

    def OnClose(self, event, returnid=None):
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()
