# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        notifydlg.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for sending student notifications.

"""

import wx

import tmoimg
import tmodata
import tmoglob
import baselist

_columns = (
    # label, width, alignment, getter, sorter
    baselist.Column(_("Date"), 150, 0,
        lambda a:a.n.get_exact_dt_str(tmoglob.dt_form_node),
        lambda a:a.n.get_exact_dt(),
        sorter2=lambda a:a.n.get_index()),  # secondary sorter
    baselist.Column(_("Title"), 50, 0,
        lambda a:a.n.get_trimmed_title(t_mode=2),
        lambda a:a.n.title),
    baselist.Column(_("Type"), 50, wx.LIST_FORMAT_CENTRE,
        lambda a:a.n.get_type_str(),
        lambda a:a.n.get_type_str()),
    baselist.Column(_("Student"), 120, wx.LIST_FORMAT_RIGHT,
        lambda a:getStudentsNameAndEmail(a),
        lambda a:a.n.get_name_str()),
    baselist.Column(_("Assistants"), 120, 0,
        lambda a:getAssistantNamesAndEmails(a),
        lambda a:a.n.get_assistants_str()),
    baselist.Column(_("Notified at"), 90, wx.LIST_FORMAT_CENTRE,
        lambda a:a.n.is_notified_str(),
        lambda a:a.n.is_notified())
    )

def getStudentsNameAndEmail(data):
    name = data.n.get_name_str()
    if not name:
        return ""
    return "{} [{}]".format(name, data.s.mailto)

def getAssistantNamesAndEmails(data):
    assistants = ["{} [{}]".format(a.get_name_str(), a.mailto)
        for a in data.n.get_assistant_students()]
    return "; ".join(assistants)

#=============================================================================#

class NotifyList(baselist.BaseListSorted):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            size=(340, 270))

        self.setResizeColumn(2)
        self.SetSortState(0, 1)

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        return data.n.get_gui_img()


class NotifyDialog(wx.Dialog):
    def __init__(self, parent, title, combis, password="", globalcomment="",
         auto_select=False):
        super().__init__(parent, -1, title, (-1, -1), (470, 400),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.combis = combis
        self.auto_select = auto_select

        # create widgets
        self.notifylist = NotifyList(self)

        # the first control hide the pwd, second shows it
        self.st2 = wx.StaticText(self, -1, _("Password:"))
        self.pwdView1 = wx.TextCtrl(self, -1, password, size=(200, -1),
            style=wx.TE_PASSWORD)
        self.pwdView1.SetToolTip(_("Password for e-mail notification"))
        self.pwdView2 = wx.TextCtrl(self, -1, password, size=(200, -1),
            style=wx.TE_RICH2)
        self.pwdView2.SetToolTip(self.pwdView1.GetToolTipText())
        self.pwdView2.Show(False)

        self.showPwdButton = wx.ToggleButton(self, -1, "***",
            style=wx.BU_EXACTFIT)
        self.showPwdButton.SetValue(True)
        self.showPwdButton.SetToolTip(_("Show password"))
        self.Bind(wx.EVT_TOGGLEBUTTON, self.OnShowPwd, self.showPwdButton)

        self.cb1 = wx.CheckBox(self, -1, _("Mail 'Cc' to assistants, too"))
        self.cb1.SetValue(tmoglob.opt["email/mailToCc"])

        self.tc1 = wx.TextCtrl(self, -1, globalcomment, size=(-1, 60),
            style=wx.TE_MULTILINE|wx.TE_RICH2)
        self.tc1.Show(False)

        self.buttonCom = wx.ToggleButton(self, -1, "▲ "+_("Global comment"),
            style=wx.BU_EXACTFIT)
        self.buttonCom.SetValue(False)
        self.buttonCom.SetToolTip(_("Open/close"))
        self.Bind(wx.EVT_TOGGLEBUTTON, self.OnShowCommentField, self.buttonCom)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Send"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.notifylist, 1, wx.EXPAND|wx.ALL, 0)

        self.Box150 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box150.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)
        self.Box150.Add(wx.Size(20, -1), 1, wx.EXPAND|wx.RIGHT, 0)
        self.Box150.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 2)
        self.Box150.Add(self.pwdView1, 0, wx.EXPAND|wx.ALL, 0)
        self.Box150.Add(self.pwdView2, 0, wx.EXPAND|wx.ALL, 0)
        self.Box150.Add(self.showPwdButton, 0,
             wx.ALIGN_CENTER_VERTICAL|wx.ALL, 0)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonCom, 0, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(wx.Size(20, -1), 1, wx.EXPAND|wx.RIGHT, 0)
        self.Box200.Add(self.buttonOk, 0, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 0, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box150, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.tc1, 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # update list ans set objects
        wx.CallAfter(self.pwdView1.SetInsertionPointEnd)
        wx.CallAfter(self.notifylist.UpdateList, combis)
        if globalcomment:
            wx.CallAfter(self.OnShowCommentField)
        if self.auto_select:
            wx.CallAfter(self.notifylist.SetSelectAll)

    #=========================================================================#

    def OnShowCommentField(self, event=None):
        state = self.tc1.IsShown()^1
        label = self.buttonCom.GetLabel()[1:]
        self.buttonCom.SetLabel(state and "▼" + label or "▲" + label)
        self.tc1.Show(state)
        if state:
            self.tc1.SetFocus()
        self.Layout()
        self.Refresh()
        event and event.Skip()

    def OnShowPwd(self, event):
        state = event.IsChecked()
        if state:
            insertp = self.pwdView2.GetInsertionPoint()
            self.pwdView1.SetValue(self.pwdView2.GetValue())
            self.pwdView2.Show(False)
            self.pwdView1.Show(True)
            self.pwdView1.SetInsertionPoint(insertp)
            self.showPwdButton.SetToolTip(_("Show password"))
            wx.CallAfter(self.pwdView1.SetFocus)
        else:
            insertp = self.pwdView1.GetInsertionPoint()
            self.pwdView2.SetValue(self.pwdView1.GetValue())
            self.pwdView1.Show(False)
            self.pwdView2.Show(True)
            self.pwdView2.SetInsertionPoint(insertp)
            self.showPwdButton.SetToolTip(_("Hide password"))
            wx.CallAfter(self.pwdView2.SetFocus)
        self.Layout()
        self.Refresh()
        event.Skip()

    def GetPassword(self):
        if self.pwdView1.IsShown():
            return self.pwdView1.GetValue()
        return self.pwdView2.GetValue()

    def GetGlobalComment(self):
        return self.tc1.GetValue()

    def GetSelectionData(self):
        return self.notifylist.GetSelectionsData()

    def IsMailCc(self):
        return self.cb1.GetValue()

    def OnOk(self, event):
        if self.notifylist.GetSelectedItemCount():
            self.OnClose(event, wx.ID_OK)
        else:
            dlg = wx.MessageDialog(self,
                _("You must select at least one student!"),
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()

    def OnClose(self, event, returnid=None):
        # save last pos, size and col widhts and states
        tmoglob.opt["dimensions"].save_dim(self)
        tmoglob.opt["email/mailToCc"] = self.IsMailCc()

        # close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

if __name__ == '__main__' :
    pass











