#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog for sending student notifications.
"""

import wx

from tmorganizer import conf
from tmorganizer.ui import baselist

import aclib.ui.pwddialog

COLUMNS = (
    baselist.Column(_("Date"), 150, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.n.get_exact_dt_str(conf.DT_FORM_NODE),
                    sorter=[lambda d:d.n.get_exact_dt(),
                            lambda d:d.n.get_index()],
                    ),
    baselist.Column(_("Title"), 50, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: d.n.get_trimmed_title(t_mode=2),
                    sorter=lambda d: d.n.get_trimmed_title(t_mode=2),
                    ),
    baselist.Column(_("Type"), 50, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.n.get_type_str(),
                    sorter=lambda d: d.n.get_type_str(),
                    ),
    baselist.Column(_("Student"), 120, wx.LIST_FORMAT_RIGHT,
                    getter=lambda d: getStudentsNameAndEmail(d),
                    sorter=lambda d: d.n.get_name_str()),
    baselist.Column(_("Assistants"), 120, wx.LIST_FORMAT_LEFT,
                    getter=lambda d: getAssistantNamesAndEmails(d),
                    sorter=lambda d: d.n.get_assistants_str(),
                    ),
    baselist.Column(_("Notified at"), 90, wx.LIST_FORMAT_CENTRE,
                    getter=lambda d: d.n.is_notified_str(),
                    sorter=lambda d: d.n.is_notified(),
                    )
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


class NotifyList(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, COLUMNS, size=(340, 270))

        self.SetAutoResizeColumns(1)
        self.SetSortState(0, reverse=False)

    #==========#

    def OnGetItemImage(self, item_id):
        data = self.GetDataFromIndex(item_id)
        return data.n.get_gui_img()


class MailDialog(wx.Dialog):
    def __init__(self, parent, title, combis, password="", globalcomment="",
                 auto_select=False):
        super().__init__(parent, -1, title, (-1, -1), (470, 400),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.combis = combis
        self.auto_select = auto_select

        # Create widgets
        self.notifylist = NotifyList(self)

        # The first control hide the pwd, second shows it
        self.st2 = wx.StaticText(self, -1, _("Password:"))
        self.pwdField = aclib.ui.pwddialog.PwdField(
            self, password, size=(250, -1))

        self.cb1 = wx.CheckBox(self, -1, _("Mail 'Cc' to assistants, too"))
        self.cb1.SetValue(conf.opt["email/mailToCc"])

        self.tc1 = wx.TextCtrl(self, -1, globalcomment, size=(-1, 60),
                               style=wx.TE_MULTILINE | wx.TE_RICH2)
        self.tc1.Show(False)

        self.buttonCom = wx.ToggleButton(self, -1, "▲ "+_("Global comment"),
                                         style=wx.BU_EXACTFIT)
        self.buttonCom.SetValue(False)
        self.buttonCom.SetToolTip(_("Open/close"))
        self.Bind(wx.EVT_TOGGLEBUTTON, self.OnShowCommentField, self.buttonCom)

        # Ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Send"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # Sizer
        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.notifylist, 1, wx.EXPAND | wx.ALL, 0)

        self.Box150 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box150.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        self.Box150.Add(wx.Size(20, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box150.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box150.Add(self.pwdField, 0, wx.EXPAND | wx.ALL, 0)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonCom, 0, wx.EXPAND | wx.ALL, 5)
        self.Box200.Add(wx.Size(20, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box200.Add(self.buttonOk, 0, wx.EXPAND | wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 0, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box150, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.tc1, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        # Update list ans set objects
        wx.CallAfter(self.notifylist.UpdateList, combis)
        if globalcomment:
            wx.CallAfter(self.OnShowCommentField)
        if self.auto_select:
            wx.CallAfter(self.notifylist.SelectAll)

    #==========#

    def OnShowCommentField(self, event=None):
        state = self.tc1.IsShown() ^ 1
        label = self.buttonCom.GetLabel()[1:]
        self.buttonCom.SetLabel(state and "▼" + label or "▲" + label)
        self.tc1.Show(state)
        if state:
            self.tc1.SetFocus()
        self.Layout()
        self.Refresh()
        event and event.Skip()

    def GetPassword(self):
        return self.pwdField.GetPassword()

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
            dlg = wx.MessageDialog(
                self,
                _("You must select at least one student!"),
                _("Information"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()

    def OnClose(self, event, returnid=None):
        # Save last pos, size and col widhts and states
        conf.opt["dimensions"].save_dim(self)
        conf.opt["email/mailToCc"] = self.IsMailCc()

        # Close
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()
