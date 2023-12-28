#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows an options dialog.
"""

import os

import wx
import wx.lib.intctrl as intctrl

import aclib.ui.scrollmsgdialog
import aclib.ui.pwddialog

from tmorganizer import conf, i18n, mailing
from tmorganizer.utils import admin, basic
from tmorganizer.ui.dialogs import mailformatdlg

_lastpage = [0]

#=============================================================================#


class OptionDlg(wx.Dialog):
    def __init__(self, parent, title, style=wx.DEFAULT_DIALOG_STYLE):
        super().__init__(parent, -1, title, style=style)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent

        # Widgets
        self.nb = wx.Notebook(self, -1)

        self.win1 = General(self.nb)
        self.nb.AddPage(self.win1, _("General"))

        self.win2 = Display(self.nb)
        self.nb.AddPage(self.win2, _("Display"))

        self.win3 = Printing(self.nb)
        self.nb.AddPage(self.win3, _("Printing"))

        self.win4 = Warnings(self.nb)
        self.nb.AddPage(self.win4, _("Warnings"))

        self.win5 = Email(self.nb)
        self.nb.AddPage(self.win5, _("Email"))

        self.win6 = Backup(self.nb)
        self.nb.AddPage(self.win6, _("Backup"))

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        self.Bind(wx.EVT_CLOSE, self.OnClose)

        # Sizer
        self.Box2000 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box2000.Add(self.b1, 0, wx.EXPAND | wx.ALL, 5)
        self.Box2000.Add(self.b2, 0, wx.EXPAND | wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.nb, 0, wx.EXPAND | wx.ALL, 2)
        self.BoxAll.Add(self.Box2000, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.nb.SetSelection(_lastpage[0])
        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()

    def OnOk(self, event):
        self.win1.ResetVars()
        self.win2.ResetVars()
        self.win3.ResetVars()
        self.win4.ResetVars()
        self.win5.ResetVars()
        self.win6.ResetVars()
        self.OnClose(event)

    def OnClose(self, event):
        _lastpage[0] = self.nb.GetSelection()
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

#=============================================================================#


class General(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.cb1 = wx.CheckBox(self, -1,
                               _("Check automatically for updates"))
        self.cb1.SetValue(conf.opt["general/autoUpdCheck"])

        self.cb2 = wx.CheckBox(self, -1,
                               _("Open last project at application start"))
        self.cb2.SetValue(conf.opt["general/openLastFile"])

        self.cb3 = wx.CheckBox(self, -1,
                               _("Go to current week at opening a project"))
        self.cb3.SetValue(conf.opt["general/go2curWeekAtOpen"])

        self.cb4 = wx.CheckBox(self, -1,
                               _("Enable advanced scrolling"))
        self.cb4.SetValue(conf.opt["general/advScroll"])

        stbox2 = wx.StaticBox(self, -1,
                              _("Check write permissions in cloud folders"))

        self.cb10 = wx.CheckBox(self, -1, "")
        self.cb10.SetValue(conf.opt["general/cloudCheck"])
        self.Bind(wx.EVT_CHECKBOX, self.OnCheckBox10, self.cb10)
        self.st0 = wx.StaticText(self, -1, _("Filter:"))
        self.tc1 = wx.TextCtrl(self, -1, conf.opt["general/cloudDirs"],
                               style=wx.TE_RICH2)
        self.OnCheckBox10()  # initialize!

        stbox3 = wx.StaticBox(self, -1, _("Localization/Language"))

        self.st1 = wx.StaticText(self, -1, _("User interface:"))
        self.cbox1 = wx.ComboBox(self, -1, "", size=(-1, -1),
                                 choices=i18n.get_installed_lang_names(),
                                 style=wx.CB_READONLY | wx.CB_SORT)
        self.cbox1.SetStringSelection(i18n.get_lang_name(conf.transl.language))

        self.st2 = wx.StaticText(self, -1, _("Print templates:"))
        self.cbox2 = wx.ComboBox(self, -1, "", size=(-1, -1),
                                 choices=i18n.get_install_printlang_names(),
                                 style=wx.CB_READONLY | wx.CB_SORT)
        self.cbox2.SetStringSelection(
            i18n.get_lang_name(conf.opt["print/language"]))

        # Sizer
        self.Box5 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box5.Add(self.cb10, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        self.Box5.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
                      wx.EXPAND | wx.ALL, 5)
        self.Box5.Add(self.st0, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.Box5.Add(self.tc1, 1, wx.EXPAND | wx.ALL, 0)

        self.Box10 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box10.Add(self.Box5, 0, wx.EXPAND | wx.BOTTOM, 5)

        self.Box20 = wx.GridBagSizer(2, 2)
        self.Box20.Add(self.st1, (0, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
        self.Box20.Add(self.cbox1, (0, 1), flag=wx.EXPAND)
        self.Box20.Add(self.st2, (1, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
        self.Box20.Add(self.cbox2, (1, 1), flag=wx.EXPAND)

        self.Box20.AddGrowableCol(1, 0)

        self.Box30 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        self.Box30.Add(self.Box20, 1, wx.EXPAND | wx.BOTTOM, 5)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb3, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb4, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.Box10, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        self.Box50.Add(self.Box30, 0, wx.EXPAND | wx.ALL, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def OnCheckBox10(self, event=None):
        state = self.cb10.GetValue()
        self.tc1.Enable(state)
        self.st0.Enable(state)
        if event and state:
            msg = _(
                "This function will minimize file modification conflicts if working in\n"
                "cloud-synchronized folders. It prevents multiple users from editing\n"
                "the same file at the same time.\n\n"
                "Ensure the following conditions in order to work properly with it:\n"
                "- Internet connection is available.\n"
                "- Cloud synchronization is active.\n"
                "- The folder is registered in this input box.")
            msgdlg = wx.MessageDialog(self, msg, _("Information"),
                                      wx.OK | wx.ICON_INFORMATION)
            msgdlg.ShowModal()
            msgdlg.Destroy()

        event and event.Skip()

    def ResetLanguage(self):
        # Set gui language
        lang = i18n.LANGS[self.cbox1.GetSelection()]
        if conf.transl.language != lang:
            conf.transl.set_language(lang, write_to_file=True)

        # Set print language
        printlang = i18n.LANGS_PRINTING[self.cbox2.GetSelection()]
        conf.opt["print/language"] = printlang

    def ResetVars(self):
        self.ResetLanguage()
        conf.opt["general/autoUpdCheck"] = self.cb1.GetValue()
        conf.opt["general/openLastFile"] = self.cb2.GetValue()
        conf.opt["general/go2curWeekAtOpen"] = self.cb3.GetValue()
        conf.opt["general/advScroll"] = self.cb4.GetValue()
        conf.opt["general/cloudCheck"] = self.cb10.GetValue()
        conf.opt["general/cloudDirs"] = self.tc1.GetValue().strip("\t |")


class Display(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.cb1 = wx.CheckBox(self, -1,
                               _("Hide the title of meeting nodes"))
        self.cb1.SetValue(conf.opt["display/hideMtgTitle"])

        self.cb2 = wx.CheckBox(
            self, -1,
            _("Show the exact time of assignments in the title of all nodes"))
        self.cb2.SetValue(conf.opt["display/show_exact_time"])

        self.cb3 = wx.CheckBox(
            self, -1,
            _("Show details at student or assignment drag and drop"))
        self.cb3.SetValue(conf.opt["display/detailsAtDnd"])

        self.cb4 = wx.CheckBox(
            self, -1,
            _("Show always a selection menu after drag and drop swapping"))
        self.cb4.SetValue(conf.opt["display/popupAtDnd"])

        self.cb5 = wx.CheckBox(self, -1,
                               _("Ask while swapping assignments"))
        self.cb5.SetValue(conf.opt["display/askAtSwap"])

        self.cb6 = wx.CheckBox(self, -1,
                               _("Fold blocked meetings"))
        self.cb6.SetValue(conf.opt["display/foldBlckMtg"])

        self.cb7 = wx.CheckBox(self, -1,
                               _("Fold expired meetings, after"))
        self.cb7.SetValue(conf.opt["display/foldExpiredMtg"][0])
        self.Bind(wx.EVT_CHECKBOX, self.OnCheckBox5, self.cb7)

        self.sc1 = wx.SpinCtrl(
            self, -1,
            str(conf.opt["display/foldExpiredMtg"][1]), size=(50, -1))
        self.sc1.SetRange(0, 999)
        self.sc1.Enable(conf.opt["display/foldExpiredMtg"][0])
        self.st1 = wx.StaticText(self, -1, _("days"))

        self.st2 = wx.StaticText(self, -1, _("Scope extension:"))
        self.sc2 = wx.SpinCtrl(
            self, -1,
            str(conf.opt["display/scopeExtn"]), size=(70, -1))
        self.sc2.SetRange(0, 99999)
        self.st3 = wx.StaticText(
            self, -1,
            _("days, before and after the activated year"))

        # Sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.cb7, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        self.Box10.Add(self.sc1, 0, wx.EXPAND | wx.RIGHT, 3)
        self.Box10.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        self.Box20 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box20.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 3)
        self.Box20.Add(self.sc2, 0, wx.EXPAND | wx.RIGHT, 3)
        self.Box20.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb3, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb4, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb5, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        self.Box50.Add(self.cb6, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.Box10, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        self.Box50.Add(self.Box20, 0, wx.EXPAND | wx.ALL, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def OnCheckBox5(self, event):
        state = self.cb7.GetValue()
        self.sc1.Enable(state)
        event.Skip()

    def ResetVars(self):
        conf.opt["display/hideMtgTitle"] = self.cb1.GetValue()
        conf.opt["display/show_exact_time"] = self.cb2.GetValue()
        conf.opt["display/detailsAtDnd"] = self.cb3.GetValue()
        conf.opt["display/popupAtDnd"] = self.cb4.GetValue()
        conf.opt["display/askAtSwap"] = self.cb5.GetValue()
        conf.opt["display/foldBlckMtg"] = self.cb6.GetValue()
        conf.opt["display/foldExpiredMtg"][0] = self.cb7.GetValue()
        conf.opt["display/foldExpiredMtg"][1] = int(self.sc1.GetValue())
        conf.opt["display/scopeExtn"] = int(self.sc2.GetValue())


class Printing(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.st0 = wx.StaticText(self, -1, _("User templates:"))
        self.tc1 = wx.TextCtrl(self, -1, conf.opt["print/userTempDir"],
                               style=wx.TE_RICH2)

        self.st1 = wx.StaticText(self, -1, _("Converter:"))
        self.tc2 = wx.TextCtrl(self, -1, conf.opt["print/convCmd"],
                               style=wx.TE_RICH2)

        self.cb1 = wx.CheckBox(self, -1,
                               _("Ignore foreground and background colors"))
        self.cb1.SetValue(conf.opt["print/ignColors"])

        self.cb2 = wx.CheckBox(self, -1,
                               _("Open 'Save as' dialog before printing"))
        self.cb2.SetValue(conf.opt["print/openSaveDlg"])

        self.cb3 = wx.CheckBox(self, -1, _("Show status while printing"))
        self.cb3.SetValue(conf.opt["print/showStatus"])
        self.Bind(wx.EVT_CHECKBOX, self.OnCheckBox3, self.cb3)

        self.cb4 = wx.CheckBox(
            self, -1,  _("Close automatically, if the window loose the focus"))
        self.cb4.SetValue(conf.opt["print/autoCloseStatus"])
        self.cb4.Enable(conf.opt["print/showStatus"])

        # Sizer
        self.Box20 = wx.GridBagSizer(2, 2)
        self.Box20.Add(self.st0, (0, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=2)
        self.Box20.Add(self.tc1, (0, 1), flag=wx.EXPAND)
        self.Box20.Add(self.st1, (1, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=2)
        self.Box20.Add(self.tc2, (1, 1), flag=wx.EXPAND)

        self.Box20.AddGrowableCol(1, 0)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.Box20, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        self.Box50.Add(self.cb1, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.cb2, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.cb3, 0, wx.EXPAND | wx.ALL, 2)
        b = wx.BoxSizer(wx.VERTICAL)
        b.Add(self.cb4, 0, wx.EXPAND | wx.LEFT, 18)
        self.Box50.Add(b, 0, wx.EXPAND | wx.ALL, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def OnCheckBox3(self, event):
        state = self.cb3.GetValue()
        self.cb4.Enable(state)
        event.Skip()

    def ResetVars(self):
        conf.opt["print/userTempDir"] = self.tc1.GetValue()
        conf.opt["print/convCmd"] = self.tc2.GetValue()
        conf.opt["print/ignColors"] = self.cb1.GetValue()
        conf.opt["print/openSaveDlg"] = self.cb2.GetValue()
        conf.opt["print/showStatus"] = self.cb3.GetValue()
        conf.opt["print/autoCloseStatus"] = self.cb4.GetValue()


class Warnings(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.st0 = wx.StaticText(self, -1,
                                 _("Warnings when allocating:"))

        self.cb1 = wx.CheckBox(
            self, -1, _("Name exist as student within the warning period"))
        self.cb1.SetValue(conf.opt["warning/stdntInPeriod"])

        self.cb2 = wx.CheckBox(
            self, -1, _(r"Name exist as assistant within the warning period"))
        self.cb2.SetValue(conf.opt["warning/assistInPeriod"])

        self.cb3 = wx.CheckBox(self, -1,
                               _("Family name exist as student at same day"))
        self.cb3.SetValue(conf.opt["warning/familyNameToStdnt"])

        self.cb4 = wx.CheckBox(self, -1,
                               _("Family name exist as assistant at same day"))
        self.cb4.SetValue(conf.opt["warning/familyNameToAssist"])

        self.cb5 = wx.CheckBox(self, -1,
                               _(r"Allocation note for student"))
        self.cb5.SetValue(conf.opt["warning/stdntAllocMsg"])

        self.cb6 = wx.CheckBox(self, -1,
                               _(r"Allocation note for assistant"))
        self.cb6.SetValue(conf.opt["warning/assistAllocMsg"])

        self.cb7 = wx.CheckBox(self, -1,
                               _(r"Student absences"))
        self.cb7.SetValue(conf.opt["warning/absences"])

        self.cb8 = wx.CheckBox(
            self, -1, _(r"Ignore warnings for already allocated names"))
        self.cb8.SetValue(conf.opt["warning/ignAssigned"])

        self.cb9 = wx.CheckBox(
            self, -1, _(r"Ignore allocation notes at new-allocating"))
        self.cb9.SetValue(conf.opt["warning/ignAllocMsgForNew"])

        self.cb10 = wx.CheckBox(
            self, -1, _(r"Show warnings also at Assignment-Edit-Dialog"))
        self.cb10.SetValue(conf.opt["warning/atNodeDlg"])

        self.st1 = wx.StaticText(self, -1, _("Warning period:"))
        self.sc1 = wx.SpinCtrl(self, -1,
                               str(conf.opt["warning/period"]), size=(60, -1))
        self.sc1.SetRange(0, 1000)
        self.st2 = wx.StaticText(self, -1,
                                 _("days, before and after allocation"))

        # Sizer
        self.Box5 = wx.BoxSizer(wx.VERTICAL)
        self.Box5.Add(self.st0, 0, wx.LEFT | wx.LEFT | wx.TOP, 2)
        self.Box5.Add(wx.StaticLine(
            stbox1, size=(self.st0.GetSize().width, -1)), 0,
            wx.LEFT | wx.TOP | wx.BOTTOM, 2)

        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        self.Box10.Add(self.sc1, 0, wx.EXPAND | wx.LEFT, 5)
        self.Box10.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 5)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.Box5, 0, wx.EXPAND | wx.BOTTOM, 5)
        self.Box50.Add(self.cb1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb2, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb3, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb4, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb5, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb6, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb7, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        self.Box50.Add(self.cb8, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb9, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(self.cb10, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
        self.Box50.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        self.Box50.Add(self.Box10, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def ResetVars(self):
        conf.opt["warning/stdntInPeriod"] = self.cb1.GetValue()
        conf.opt["warning/assistInPeriod"] = self.cb2.GetValue()
        conf.opt["warning/familyNameToStdnt"] = self.cb3.GetValue()
        conf.opt["warning/familyNameToAssist"] = self.cb4.GetValue()
        conf.opt["warning/stdntAllocMsg"] = self.cb5.GetValue()
        conf.opt["warning/assistAllocMsg"] = self.cb6.GetValue()
        conf.opt["warning/absences"] = self.cb7.GetValue()
        conf.opt["warning/ignAssigned"] = self.cb8.GetValue()
        conf.opt["warning/ignAllocMsgForNew"] = self.cb9.GetValue()
        conf.opt["warning/atNodeDlg"] = self.cb10.GetValue()
        conf.opt["warning/period"] = int(self.sc1.GetValue())


class Email(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        stbox2 = wx.StaticBox(self, -1, _("My e-mail account"))

        self.st1 = wx.StaticText(self, -1, _("Your name:"))
        self.tc1 = wx.TextCtrl(self, -1, conf.opt["email/userName"],
                               size=(300, -1), style=wx.TE_RICH2)

        self.st2 = wx.StaticText(self, -1, _("E-Mail address:"))
        self.tc2 = wx.TextCtrl(self, -1, conf.opt["email/address"],
                               size=(-1, -1), style=wx.TE_RICH2)

        self.st3 = wx.StaticText(self, -1, _("SMTP-server:"))
        self.tc3 = wx.TextCtrl(self, -1, conf.opt["email/smtpHost"],
                               size=(-1, -1), style=wx.TE_RICH2)
        self.tc3.SetToolTip(_("The Outgoing SMTP-server"))

        self.st4 = wx.StaticText(self, -1, _("Port:"))
        self.tc4 = intctrl.IntCtrl(
            self, -1, conf.opt["email/smtpPort"], size=(30, -1),
            style=wx.TE_RICH2 | wx.TE_CENTRE)
        self.tc4.SetMin(0)
        self.tc4.SetMax(999)
        self.tc4.SetLimited(True)

        pwdfile = admin.PwdFile(conf.opt["email/pwdFile"])
        self.st5 = wx.StaticText(self, -1, _("Password:"))
        self.pwdField = aclib.ui.pwddialog.PwdField(self, pwdfile.get_pwd())
        self.pwdField.pwdView1.SetToolTip(_("The password (stored encrypted "
                                            "in the local user directory)"))

        self.st6 = wx.StaticText(self, -1,
                                 _("Check period for pending notifications:"))
        self.st7 = wx.StaticText(self, -1, _("Maximal"))
        self.sc1 = wx.SpinCtrl(self, -1,
                               str(conf.opt["email/period"]), size=(50, -1))
        self.sc1.SetRange(1, 365)
        self.st8 = wx.StaticText(self, -1, _("days, before assignment"))

        self.cb1 = wx.CheckBox(
            self, -1, _("Signalize pending notifications in the toolbar"))
        self.cb1.SetValue(conf.opt["email/signalize"])

        self.cb2 = wx.CheckBox(self, -1,
                               _("Attach an iCalendar (*.ics) information"))
        self.cb2.SetValue(conf.opt["email/attachIcs"])

        self.b1 = wx.Button(self, -1, _("Edit message"))
        self.Bind(wx.EVT_BUTTON, self.EditEmailFormat, self.b1)

        self.b2 = wx.Button(self, -1, _("Show report"))
        self.Bind(wx.EVT_BUTTON, self.OpenLogfile, self.b2)

        # Sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.tc3, 1, wx.EXPAND | wx.RIGHT, 7)
        self.Box10.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box10.Add(self.tc4, 0, wx.EXPAND | wx.RIGHT, 0)

        self.Box15 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box15.Add(self.st7, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 20)
        self.Box15.Add(self.sc1, 0, wx.EXPAND | wx.LEFT, 5)
        self.Box15.Add(self.st8, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 5)

        self.Box16 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box16.Add(self.pwdField, 1, wx.EXPAND | wx.LEFT, 0)

        self.Box17 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box17.Add(self.b1, 0, wx.EXPAND | wx.ALL, 0)
        self.Box17.Add(self.b2, 0, wx.EXPAND | wx.LEFT, 10)

        self.Box20 = wx.GridBagSizer(2, 2)
        self.Box20.Add(self.st1, (0, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
        self.Box20.Add(self.tc1, (0, 1), flag=wx.EXPAND)
        self.Box20.Add(self.st2, (1, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
        self.Box20.Add(self.tc2, (1, 1), flag=wx.EXPAND)
        self.Box20.Add(self.st3, (2, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
        self.Box20.Add(self.Box10, (2, 1), flag=wx.EXPAND)
        self.Box20.Add(self.st5, (3, 0),
                       flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3)
        self.Box20.Add(self.Box16, (3, 1), flag=wx.EXPAND)

        self.Box20.AddGrowableCol(1, 0)

        self.Box30 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box30.Add(self.Box20, 0, wx.EXPAND | wx.ALL, 0)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.Box30, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        self.Box50.Add(self.st6, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.Box15, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.cb1, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(self.cb2, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        self.Box50.Add(self.Box17, 0, wx.ALIGN_LEFT | wx.ALL, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def EditEmailFormat(self, event):
        dlg = mailformatdlg.MailFormatDialog(
            self, _("Edit e-mail notification format"),
            i18n.get_notify_subject(), i18n.get_notify_msg())
        if dlg.ShowModal() != wx.ID_OK:
            return

        i18n.set_notify_subject(dlg.GetSubject())
        i18n.set_notify_msg(dlg.GetHtmlMessage())

    def OpenLogfile(self, event):
        logmsg = ""
        if os.path.exists(conf.EMAIL_LOGFILE):
            try:
                with open(conf.EMAIL_LOGFILE, "r", encoding="utf-8") as f:
                    logmsg = f.read()
            except OSError:
                pass

        dlg = aclib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self, _("E-mail notification report"), logmsg, size=(850, 500))
        dlg.SetFont(basic.get_mono_font())
        dlg.ShowModal()

    def ResetVars(self):
        conf.opt["email/userName"] = self.tc1.GetValue()
        conf.opt["email/address"] = self.tc2.GetValue().strip()
        conf.opt["email/smtpHost"] = self.tc3.GetValue().strip()
        conf.opt["email/smtpPort"] = self.tc4.GetValue()
        conf.opt["email/signalize"] = self.cb1.GetValue()
        conf.opt["email/attachIcs"] = self.cb2.GetValue()
        conf.opt["email/period"] = int(self.sc1.GetValue())

        # Change password if necessary
        pwdfile = admin.PwdFile(conf.opt["email/pwdFile"])
        pwd_old = pwdfile.get_pwd()
        pwd_new = self.pwdField.GetPassword()
        if pwd_old != pwd_new:
            conf.opt["email/pwdFile"] = pwdfile.set_pwd(pwd_new)
            mailing._password[0] = pwd_new


class Backup(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        stbox2 = wx.StaticBox(self, -1, _("Backup directories"))
        self.tc1 = wx.TextCtrl(
            self, -1, "\n".join(conf.opt["backup/dirs"]),
            size=(-1, 60), style=wx.TE_MULTILINE | wx.TE_RICH2)

        self.st1 = wx.StaticText(
            self, -1,
            _("Info: Each line represents "
              "a new backup directory. If you set no directories, no backup "
              "will be created. Relative paths are possible; they refer to "
              "the user folder."))
        self.st1.Wrap(400)

        self.st2 = wx.StaticText(self, -1, _("Maximum backups per file:"))
        self.sc1 = wx.SpinCtrl(self, -1, str(conf.opt["backup/maxnum"]),
                               size=(50, -1))
        self.sc1.SetRange(0, 100)

        self.cb1 = wx.CheckBox(self, -1, _("Create backup also at closing"))
        self.cb1.SetValue(conf.opt["backup/atClosing"])

        # Sizer
        self.Box10 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box10.Add(self.tc1, 0, wx.EXPAND | wx.BOTTOM, 5)
        self.Box10.Add(self.st1, 0, wx.EXPAND | wx.ALL, 0)

        self.Box20 = wx.GridBagSizer(2, 2)
        self.Box20.Add(self.st2, (0, 0), flag=wx.ALIGN_CENTER_VERTICAL)
        self.Box20.Add(self.sc1, (0, 1), flag=wx.LEFT, border=3)
        self.Box20.Add(self.cb1, (1, 0), (1, 2), flag=wx.TOP, border=5)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.Box10, 0, wx.EXPAND | wx.ALL, 2)
        self.Box50.Add(wx.StaticLine(stbox1), 0,
                       wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        self.Box50.Add(self.Box20, 0, wx.EXPAND | wx.ALL, 2)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def ResetVars(self):
        conf.opt["backup/dirs"] = [s.strip() for s in
                                   self.tc1.GetValue().strip().split("\n")]
        conf.opt["backup/maxnum"] = int(self.sc1.GetValue())
