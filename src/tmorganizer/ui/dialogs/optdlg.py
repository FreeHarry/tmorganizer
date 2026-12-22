"""The options dialog."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import ablib.ui.pwddialog
import ablib.ui.scrollmsgdialog
import wx
from ablib.ui import theme
from ablib.ui.scaling import dlu, fit_notebook_pages
from wx.lib import intctrl as intctrl

from tmorganizer import conf, i18n, mailing, ui
from tmorganizer.ui.dialogs import mailformatdlg
from tmorganizer.utils import admin, ubase

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame

_lastpage = [0]

# ============================================================================ #
# Dialog


class OptionDlg(wx.Dialog):
    """Dialog with the user options, one page per topic."""

    def __init__(
        self,
        parent: BaseFrame | wx.Frame,
        title: str,
        style: int = wx.DEFAULT_DIALOG_STYLE,
    ) -> None:
        super().__init__(parent, -1, title, style=style)
        self.SetIcon(ui.get_main_frame().GetIcon())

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
        self.Bind(wx.EVT_BUTTON, self.commit, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.close_window, self.b2)

        self.Bind(wx.EVT_CLOSE, self.close_window)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.b1, 0, wx.EXPAND | wx.ALL, 5)
        sizer.Add(self.b2, 0, wx.EXPAND | wx.ALL, 5)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.nb, 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(sizer, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.nb.SetSelection(_lastpage[0])
        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        fit_notebook_pages(self, self.nb)
        self.Layout()

        self.CenterOnParent()

    # ========== #

    def commit(self, evt: wx.CommandEvent) -> None:
        """Store the options of all pages and close."""
        self.win1.reset_vars()
        self.win2.reset_vars()
        self.win3.reset_vars()
        self.win4.reset_vars()
        self.win5.reset_vars()
        self.win6.reset_vars()
        self.close_window(evt)

    def close_window(self, evt: wx.Event) -> None:
        """Remember the page, then close."""
        _lastpage[0] = self.nb.GetSelection()
        if self.parent:
            self.EndModal(evt.GetId())
        else:
            self.Destroy()


# ============================================================================ #
# Pages


class General(wx.Panel):
    """Page for language, updates, theme and cloud folders."""

    def __init__(self, parent: wx.Notebook) -> None:
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.cb1 = wx.CheckBox(stbox1, -1, _("Check automatically for updates"))
        self.cb1.SetValue(conf.opt["general/autoUpdCheck"])

        self.cb2 = wx.CheckBox(
            stbox1, -1, _("Open last project at application start")
        )
        self.cb2.SetValue(conf.opt["general/openLastFile"])

        self.cb3 = wx.CheckBox(
            stbox1, -1, _("Go to current week at opening a project")
        )
        self.cb3.SetValue(conf.opt["general/go2curWeekAtOpen"])

        self.cb4 = wx.CheckBox(stbox1, -1, _("Enable advanced scrolling"))
        self.cb4.SetValue(conf.opt["general/advScroll"])

        stbox2 = wx.StaticBox(
            stbox1, -1, _("Check write permissions in cloud folders")
        )

        self.cb10 = wx.CheckBox(stbox2, -1, _("Filter"))
        self.cb10.SetValue(conf.opt["general/cloudCheck"])
        self.Bind(wx.EVT_CHECKBOX, self.check_box10, self.cb10)
        self.tc1 = wx.TextCtrl(
            stbox2,
            -1,
            "\n".join(conf.opt["general/cloudDirs"]),
            size=dlu(self, (-1, 25)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )
        self.tc1.SetToolTip(
            _(
                "One definition per line (path filter and optional cloud "
                "application filter, separated by '|')"
            )
        )
        self.check_box10()  # initialize!

        stbox3 = wx.StaticBox(stbox1, -1, _("Localization/Language"))

        self.st1 = wx.StaticText(stbox3, -1, _("User interface:"))
        self.cmb1 = wx.ComboBox(
            stbox3,
            -1,
            "",
            size=(-1, -1),
            choices=i18n.get_installed_lang_names(),
            style=wx.CB_READONLY | wx.CB_SORT,
        )
        self.cmb1.SetStringSelection(i18n.get_lang_name(conf.transl.language))

        self.st2 = wx.StaticText(stbox3, -1, _("Print templates:"))
        self.cmb2 = wx.ComboBox(
            stbox3,
            -1,
            "",
            size=(-1, -1),
            choices=i18n.get_install_printlang_names(),
            style=wx.CB_READONLY | wx.CB_SORT,
        )
        self.cmb2.SetStringSelection(
            i18n.get_lang_name(conf.opt["print/language"])
        )

        self.st4 = wx.StaticText(stbox1, -1, _("Theme:"))
        labels = {"system": _("System"), "light": _("Light"), "dark": _("Dark")}
        self.ch1 = wx.Choice(
            stbox1, -1, choices=[labels[n] for n in theme.THEMES]
        )
        names = list(theme.THEMES)
        name = conf.opt["display/theme"]
        self.ch1.SetSelection(names.index(name) if name in names else 0)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.cb10, 0, wx.ALIGN_TOP | wx.ALL, 0)
        sizer.Add(self.tc1, 1, wx.EXPAND | wx.TOP, 2)

        sizer2 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.TOP, 2)

        sizer3 = wx.GridBagSizer(2, 2)
        sizer3.Add(
            self.st1, (0, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3
        )
        sizer3.Add(self.cmb1, (0, 1), flag=wx.EXPAND)
        sizer3.Add(
            self.st2, (1, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3
        )
        sizer3.Add(self.cmb2, (1, 1), flag=wx.EXPAND)

        sizer3.AddGrowableCol(1, 0)

        sizer4 = wx.StaticBoxSizer(stbox3, wx.HORIZONTAL)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.BOTTOM, 5)

        sizer7 = wx.BoxSizer(wx.HORIZONTAL)
        sizer7.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 3)
        sizer7.Add(self.ch1, 0, wx.EXPAND | wx.RIGHT, 3)

        sizer5 = wx.BoxSizer(wx.VERTICAL)
        sizer5.Add(self.cb1, 0, wx.ALL, 2)
        sizer5.Add(self.cb2, 0, wx.ALL, 2)
        sizer5.Add(self.cb3, 0, wx.ALL, 2)
        sizer5.Add(self.cb4, 0, wx.ALL, 2)
        sizer5.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        sizer5.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        sizer5.Add(sizer4, 0, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        sizer5.Add(sizer7, 0, wx.ALL, 2)

        sizer6 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer6.Add(sizer5, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer6)

    # ========== #

    def check_box10(self, evt: wx.CommandEvent | None = None) -> None:
        """Enable the cloud folders; explain the check when turned on."""
        state = self.cb10.GetValue()
        self.tc1.Enable(state)
        if evt and state:
            msg = _(
                "This function will minimize file modification conflicts if "
                "working in\n"
                "cloud-synchronized folders. It prevents multiple users from "
                "editing\n"
                "the same file at the same time.\n\n"
                "Ensure the following conditions in order to work properly "
                "with it:\n"
                "- Internet connection is available.\n"
                "- Cloud application is running.\n"
                "- Cloud synchronization is active.\n"
                "- The folder is registered in this input box.\n\n"
                "For more infos see in the help manual."
            )
            msgdlg = wx.MessageDialog(
                self, msg, _("Information"), wx.OK | wx.ICON_INFORMATION
            )
            msgdlg.ShowModal()
            msgdlg.Destroy()

        if evt:
            evt.Skip()

    # ========== #

    def reset_language(self) -> None:
        """Store the user and printing language."""
        lang = i18n.LANGS[self.cmb1.GetSelection()]
        if conf.transl.language != lang:
            conf.transl.set_language(lang, write_to_file=True)

        printlang = i18n.LANGS_PRINTING[self.cmb2.GetSelection()]
        conf.opt["print/language"] = printlang

    def reset_vars(self) -> None:
        """Store the options of the page."""
        self.reset_language()
        conf.opt["general/autoUpdCheck"] = self.cb1.GetValue()
        conf.opt["general/openLastFile"] = self.cb2.GetValue()
        conf.opt["general/go2curWeekAtOpen"] = self.cb3.GetValue()
        conf.opt["general/advScroll"] = self.cb4.GetValue()
        conf.opt["display/theme"] = list(theme.THEMES)[self.ch1.GetSelection()]
        conf.opt["general/cloudCheck"] = self.cb10.GetValue()
        cloud_dirs = []
        for line in self.tc1.GetValue().splitlines():
            cline = line.strip("\t |")
            if cline:
                cloud_dirs.append(cline)
        conf.opt["general/cloudDirs"] = cloud_dirs


class Display(wx.Panel):
    """Page for the display options."""

    def __init__(self, parent: wx.Notebook) -> None:
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.cb1 = wx.CheckBox(stbox1, -1, _("Hide the title of meeting nodes"))
        self.cb1.SetValue(conf.opt["display/hideMtgTitle"])

        self.cb2 = wx.CheckBox(
            stbox1,
            -1,
            _("Time indication in the title of all assignment nodes"),
        )
        self.cb2.SetValue(conf.opt["display/indicate_exact_time"])

        self.cb3 = wx.CheckBox(
            stbox1, -1, _("Show the title-id in all nodes if available")
        )
        self.cb3.SetValue(conf.opt["display/show_title_id"])

        self.cb4 = wx.CheckBox(
            stbox1, -1, _("Details at student or assignment drag and drop")
        )
        self.cb4.SetValue(conf.opt["display/detailsAtDnd"])

        self.cb5 = wx.CheckBox(
            stbox1, -1, _("Family name first (before the first name)")
        )
        self.cb5.SetValue(conf.opt["display/familyNameFirst"])

        self.cb10 = wx.CheckBox(stbox1, -1, _("Fold blocked meetings"))
        self.cb10.SetValue(conf.opt["display/foldBlckMtg"])

        self.cb11 = wx.CheckBox(stbox1, -1, _("Fold expired meetings, after"))
        self.cb11.SetValue(conf.opt["display/foldExpiredMtg"][0])
        self.Bind(wx.EVT_CHECKBOX, self.check_box5, self.cb11)

        self.sc1 = wx.SpinCtrl(
            stbox1, -1, str(conf.opt["display/foldExpiredMtg"][1])
        )
        self.sc1.SetRange(0, 999)
        self.sc1.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc1.GetSizeFromTextSize(
                    self.sc1.GetTextExtent("0" * 3).width
                ).width,
                -1,
            )
        )
        self.sc1.Enable(conf.opt["display/foldExpiredMtg"][0])
        self.st1 = wx.StaticText(stbox1, -1, _("days"))

        self.st2 = wx.StaticText(stbox1, -1, _("Scope extension:"))
        self.sc2 = wx.SpinCtrl(stbox1, -1, str(conf.opt["display/scopeExtn"]))
        self.sc2.SetRange(0, 99999)
        self.sc2.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc2.GetSizeFromTextSize(
                    self.sc2.GetTextExtent("0" * 5).width
                ).width,
                -1,
            )
        )
        self.st3 = wx.StaticText(
            stbox1, -1, _("days, before and after the activated year")
        )

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.cb11, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)
        sizer.Add(self.sc1, 0, wx.EXPAND | wx.RIGHT, 3)
        sizer.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 3)
        sizer2.Add(self.sc2, 0, wx.EXPAND | wx.RIGHT, 3)
        sizer2.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(self.cb1, 0, wx.ALL, 2)
        sizer3.Add(self.cb2, 0, wx.ALL, 2)
        sizer3.Add(self.cb3, 0, wx.ALL, 2)
        sizer3.Add(self.cb4, 0, wx.ALL, 2)
        sizer3.Add(self.cb5, 0, wx.ALL, 2)
        sizer3.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        sizer3.Add(self.cb10, 0, wx.ALL, 2)
        sizer3.Add(sizer, 0, wx.ALL, 2)
        sizer3.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        sizer4 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer4)

    # ========== #

    def check_box5(self, evt: wx.CommandEvent) -> None:
        """Enable the age of meetings to fold."""
        state = self.cb11.GetValue()
        self.sc1.Enable(state)
        evt.Skip()

    # ========== #

    def reset_vars(self) -> None:
        """Store the options of the page."""
        conf.opt["display/hideMtgTitle"] = self.cb1.GetValue()
        conf.opt["display/indicate_exact_time"] = self.cb2.GetValue()
        conf.opt["display/show_title_id"] = self.cb3.GetValue()
        conf.opt["display/detailsAtDnd"] = self.cb4.GetValue()
        conf.opt["display/familyNameFirst"] = self.cb5.GetValue()
        conf.opt["display/foldBlckMtg"] = self.cb10.GetValue()
        conf.opt["display/foldExpiredMtg"][0] = self.cb11.GetValue()
        conf.opt["display/foldExpiredMtg"][1] = int(self.sc1.GetValue())
        conf.opt["display/scopeExtn"] = int(self.sc2.GetValue())


class Printing(wx.Panel):
    """Page for the printing options."""

    def __init__(self, parent: wx.Notebook) -> None:
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.st0 = wx.StaticText(stbox1, -1, _("User templates:"))
        self.tc1 = wx.TextCtrl(
            stbox1, -1, conf.opt["print/userTempDir"], style=wx.TE_RICH2
        )

        self.st1 = wx.StaticText(stbox1, -1, _("Converter:"))
        self.tc2 = wx.TextCtrl(
            stbox1, -1, conf.opt["print/convCmd"], style=wx.TE_RICH2
        )

        self.cb1 = wx.CheckBox(
            stbox1, -1, _("Ignore foreground and background colours")
        )
        self.cb1.SetValue(conf.opt["print/ignColors"])

        self.cb2 = wx.CheckBox(
            stbox1, -1, _("Open 'Save as' dialog before printing")
        )
        self.cb2.SetValue(conf.opt["print/openSaveDlg"])

        self.cb3 = wx.CheckBox(stbox1, -1, _("Show status while printing"))
        self.cb3.SetValue(conf.opt["print/showStatus"])
        self.Bind(wx.EVT_CHECKBOX, self.check_box3, self.cb3)

        self.cb4 = wx.CheckBox(
            stbox1,
            -1,
            _("Close status automatically if the window loose the focus"),
        )
        self.cb4.SetValue(conf.opt["print/autoCloseStatus"])
        self.cb4.Enable(conf.opt["print/showStatus"])

        # Sizing
        sizer = wx.GridBagSizer(2, 2)
        sizer.Add(
            self.st0, (0, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=2
        )
        sizer.Add(self.tc1, (0, 1), flag=wx.EXPAND)
        sizer.Add(
            self.st1, (1, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=2
        )
        sizer.Add(self.tc2, (1, 1), flag=wx.EXPAND)

        sizer.AddGrowableCol(1, 0)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        sizer2.Add(self.cb1, 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(self.cb2, 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(self.cb3, 0, wx.EXPAND | wx.ALL, 2)
        sizer2.Add(self.cb4, 0, wx.EXPAND | wx.ALL, 2)

        sizer3 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer3.Add(sizer2, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer3)

    # ========== #

    def check_box3(self, evt: wx.CommandEvent) -> None:
        """Enable auto-closing only with a status window."""
        state = self.cb3.GetValue()
        self.cb4.Enable(state)
        evt.Skip()

    # ========== #

    def reset_vars(self) -> None:
        """Store the options of the page."""
        conf.opt["print/userTempDir"] = self.tc1.GetValue()
        conf.opt["print/convCmd"] = self.tc2.GetValue()
        conf.opt["print/ignColors"] = self.cb1.GetValue()
        conf.opt["print/openSaveDlg"] = self.cb2.GetValue()
        conf.opt["print/showStatus"] = self.cb3.GetValue()
        conf.opt["print/autoCloseStatus"] = self.cb4.GetValue()


class Warnings(wx.Panel):
    """Page for the conflict warnings."""

    def __init__(self, parent: wx.Notebook) -> None:
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        self.st0 = wx.StaticText(stbox1, -1, _("Warnings when allocating:"))

        self.cb1 = wx.CheckBox(
            stbox1, -1, _("Name exist as student within the warning period")
        )
        self.cb1.SetValue(conf.opt["warning/stdntInPeriod"])

        self.cb2 = wx.CheckBox(
            stbox1, -1, _(r"Name exist as assistant within the warning period")
        )
        self.cb2.SetValue(conf.opt["warning/assistInPeriod"])

        self.cb3 = wx.CheckBox(
            stbox1, -1, _("Family name exist as student at same day")
        )
        self.cb3.SetValue(conf.opt["warning/familyNameToStdnt"])

        self.cb4 = wx.CheckBox(
            stbox1, -1, _("Family name exist as assistant at same day")
        )
        self.cb4.SetValue(conf.opt["warning/familyNameToAssist"])

        self.cb5 = wx.CheckBox(stbox1, -1, _(r"Allocation note for student"))
        self.cb5.SetValue(conf.opt["warning/stdntAllocMsg"])

        self.cb6 = wx.CheckBox(stbox1, -1, _(r"Allocation note for assistant"))
        self.cb6.SetValue(conf.opt["warning/assistAllocMsg"])

        self.cb10 = wx.CheckBox(stbox1, -1, _(r"When swapping assignments"))
        self.cb10.SetValue(conf.opt["warning/atSwapping"])

        self.cb11 = wx.CheckBox(stbox1, -1, _(r"For already allocated names"))
        self.cb11.SetValue(conf.opt["warning/forAssigned"])

        self.cb12 = wx.CheckBox(stbox1, -1, _(r"In the Assignment-Edit-Dialog"))
        self.cb12.SetValue(conf.opt["warning/atNodeDlg"])

        self.cb20 = wx.CheckBox(
            stbox1, -1, _(r"Ignore allocation notes at new-allocating")
        )
        self.cb20.SetValue(conf.opt["warning/ignAllocMsgForNew"])

        self.st1 = wx.StaticText(stbox1, -1, _("Warning period:"))
        self.sc1 = wx.SpinCtrl(stbox1, -1, str(conf.opt["warning/period"]))
        self.sc1.SetRange(0, 1000)
        self.sc1.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc1.GetSizeFromTextSize(
                    self.sc1.GetTextExtent("0" * 4).width
                ).width,
                -1,
            )
        )
        self.st2 = wx.StaticText(
            stbox1, -1, _("days, before and after allocation")
        )

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.st0, 0, wx.LEFT | wx.LEFT | wx.TOP, 2)
        sizer.Add(
            wx.StaticLine(stbox1, size=(self.st0.GetSize().width, -1)),
            0,
            wx.LEFT | wx.TOP | wx.BOTTOM,
            2,
        )

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        sizer2.Add(self.sc1, 0, wx.EXPAND | wx.LEFT, 5)
        sizer2.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 5)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.BOTTOM, 5)
        sizer3.Add(self.cb1, 0, wx.ALL, 2)
        sizer3.Add(self.cb2, 0, wx.ALL, 2)
        sizer3.Add(self.cb3, 0, wx.ALL, 2)
        sizer3.Add(self.cb4, 0, wx.ALL, 2)
        sizer3.Add(self.cb5, 0, wx.ALL, 2)
        sizer3.Add(self.cb6, 0, wx.ALL, 2)
        sizer3.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        sizer3.Add(self.cb10, 0, wx.ALL, 2)
        sizer3.Add(self.cb11, 0, wx.ALL, 2)
        sizer3.Add(self.cb12, 0, wx.ALL, 2)
        sizer3.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        sizer3.Add(self.cb20, 0, wx.ALL, 2)
        sizer3.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 5)
        sizer3.Add(sizer2, 0, wx.ALL, 2)

        sizer4 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer4)

    # ========== #

    def reset_vars(self) -> None:
        """Store the options of the page."""
        conf.opt["warning/stdntInPeriod"] = self.cb1.GetValue()
        conf.opt["warning/assistInPeriod"] = self.cb2.GetValue()
        conf.opt["warning/familyNameToStdnt"] = self.cb3.GetValue()
        conf.opt["warning/familyNameToAssist"] = self.cb4.GetValue()
        conf.opt["warning/stdntAllocMsg"] = self.cb5.GetValue()
        conf.opt["warning/assistAllocMsg"] = self.cb6.GetValue()
        conf.opt["warning/atSwapping"] = self.cb10.GetValue()
        conf.opt["warning/forAssigned"] = self.cb11.GetValue()
        conf.opt["warning/atNodeDlg"] = self.cb12.GetValue()
        conf.opt["warning/ignAllocMsgForNew"] = self.cb20.GetValue()
        conf.opt["warning/period"] = int(self.sc1.GetValue())


class Email(wx.Panel):
    """Page for the e-mail account and notifications."""

    def __init__(self, parent: wx.Notebook) -> None:
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        stbox2 = wx.StaticBox(stbox1, -1, _("My e-mail account"))

        self.st1 = wx.StaticText(stbox2, -1, _("Your name:"))
        self.tc1 = wx.TextCtrl(
            stbox2,
            -1,
            conf.opt["email/userName"],
            size=dlu(self, (150, -1)),
            style=wx.TE_RICH2,
        )

        self.st2 = wx.StaticText(stbox2, -1, _("E-Mail address:"))
        self.tc2 = wx.TextCtrl(
            stbox2,
            -1,
            conf.opt["email/address"],
            size=(-1, -1),
            style=wx.TE_RICH2,
        )

        self.st3 = wx.StaticText(stbox2, -1, _("SMTP-server:"))
        self.tc3 = wx.TextCtrl(
            stbox2,
            -1,
            conf.opt["email/smtpHost"],
            size=(-1, -1),
            style=wx.TE_RICH2,
        )
        self.tc3.SetToolTip(_("The Outgoing SMTP-server"))

        self.st4 = wx.StaticText(stbox2, -1, _("Port:"))
        self.tc4 = intctrl.IntCtrl(
            stbox2,
            -1,
            conf.opt["email/smtpPort"],
            size=dlu(self, (25, -1)),
            style=wx.TE_RICH2 | wx.TE_CENTRE,
        )
        self.tc4.SetMin(0)
        self.tc4.SetMax(999)
        self.tc4.SetLimited(True)

        pwdstore = admin.PwdStore(
            conf.opt["email/address"], conf.opt["email/pwdFile"]
        )
        self.st5 = wx.StaticText(stbox2, -1, _("Password:"))
        self.pwd_field = ablib.ui.pwddialog.PwdField(stbox2, pwdstore.get_pwd())
        self.pwd_field.pwd_view1.SetToolTip(
            _("The password (stored encrypted in the local user directory)")
        )

        self.st6 = wx.StaticText(
            stbox1, -1, _("Check period for pending notifications:")
        )
        self.st7 = wx.StaticText(stbox1, -1, _("Maximal"))
        self.sc1 = wx.SpinCtrl(stbox1, -1, str(conf.opt["email/period"]))
        self.sc1.SetRange(1, 365)
        self.sc1.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc1.GetSizeFromTextSize(
                    self.sc1.GetTextExtent("0" * 3).width
                ).width,
                -1,
            )
        )
        self.st8 = wx.StaticText(stbox1, -1, _("days, before assignment"))

        self.cb1 = wx.CheckBox(
            stbox1, -1, _("Signalize pending notifications in the toolbar")
        )
        self.cb1.SetValue(conf.opt["email/signalize"])

        self.cb2 = wx.CheckBox(
            stbox1, -1, _("Attach an iCalendar (.ics) information")
        )
        self.cb2.SetValue(conf.opt["email/attachIcs"])

        self.b1 = wx.Button(stbox1, -1, _("Edit message"))
        self.Bind(wx.EVT_BUTTON, self.edit_email_format, self.b1)

        self.b2 = wx.Button(stbox1, -1, _("Show report"))
        self.Bind(wx.EVT_BUTTON, self.open_logfile, self.b2)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.tc3, 1, wx.EXPAND | wx.RIGHT, 7)
        sizer.Add(self.st4, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer.Add(self.tc4, 0, wx.EXPAND | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st7, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 20)
        sizer2.Add(self.sc1, 0, wx.EXPAND | wx.LEFT, 5)
        sizer2.Add(self.st8, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 5)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.pwd_field, 1, wx.EXPAND | wx.LEFT, 0)

        sizer4 = wx.BoxSizer(wx.HORIZONTAL)
        sizer4.Add(self.b1, 0, wx.EXPAND | wx.ALL, 0)
        sizer4.Add(self.b2, 0, wx.EXPAND | wx.LEFT, 10)

        sizer5 = wx.GridBagSizer(2, 2)
        sizer5.Add(
            self.st1, (0, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3
        )
        sizer5.Add(self.tc1, (0, 1), flag=wx.EXPAND)
        sizer5.Add(
            self.st2, (1, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3
        )
        sizer5.Add(self.tc2, (1, 1), flag=wx.EXPAND)
        sizer5.Add(
            self.st3, (2, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3
        )
        sizer5.Add(sizer, (2, 1), flag=wx.EXPAND)
        sizer5.Add(
            self.st5, (3, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=3
        )
        sizer5.Add(sizer3, (3, 1), flag=wx.EXPAND)

        sizer5.AddGrowableCol(1, 0)

        sizer6 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer6.Add(sizer5, 0, wx.EXPAND | wx.ALL, 0)

        sizer7 = wx.BoxSizer(wx.VERTICAL)
        sizer7.Add(sizer6, 0, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        sizer7.Add(self.st6, 0, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(self.cb1, 0, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(self.cb2, 0, wx.EXPAND | wx.ALL, 2)
        sizer7.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        sizer7.Add(sizer4, 0, wx.ALIGN_LEFT | wx.ALL, 2)

        sizer8 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer8.Add(sizer7, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer8)

    # ========== #

    def edit_email_format(self, evt: wx.CommandEvent) -> None:
        """Let the user edit the notification format."""
        dlg = mailformatdlg.MailFormatDialog(
            self,
            _("Edit e-mail notification format"),
            mailing.get_notify_subject(),
            mailing.get_notify_msg(),
        )
        if dlg.ShowModal() == wx.ID_OK:
            mailing.set_notify_subject(dlg.get_subject())
            mailing.set_notify_msg(dlg.get_html_message())
        dlg.Destroy()

    def open_logfile(self, evt: wx.CommandEvent) -> None:
        """Show the e-mail log."""
        logmsg = ""
        if conf.EMAIL_LOGFILE.exists():
            with contextlib.suppress(OSError):
                logmsg = conf.EMAIL_LOGFILE.read_text(encoding="utf-8")

        dlg = ablib.ui.scrollmsgdialog.ScrolledMessageDialog(
            self,
            _("E-mail notification report"),
            logmsg,
            size=dlu(self, (425, 210)),
        )
        dlg.set_font(ubase.get_mono_font())
        dlg.ShowModal()
        dlg.Destroy()

    # ========== #

    def reset_vars(self) -> None:
        """Store the options; a changed password goes to the keyring."""
        conf.opt["email/userName"] = self.tc1.GetValue()
        conf.opt["email/address"] = self.tc2.GetValue().strip()
        conf.opt["email/smtpHost"] = self.tc3.GetValue().strip()
        conf.opt["email/smtpPort"] = self.tc4.GetValue()
        conf.opt["email/signalize"] = self.cb1.GetValue()
        conf.opt["email/attachIcs"] = self.cb2.GetValue()
        conf.opt["email/period"] = int(self.sc1.GetValue())

        pwdstore = admin.PwdStore(
            conf.opt["email/address"], conf.opt["email/pwdFile"]
        )
        pwd_old = pwdstore.get_pwd()
        pwd_new = self.pwd_field.get_password()
        if pwd_old != pwd_new:
            pwdstore.set_pwd(pwd_new)
            mailing._password[0] = pwd_new


class Backup(wx.Panel):
    """Page for backup folders and count."""

    def __init__(self, parent: wx.Notebook) -> None:
        super().__init__(parent, -1)

        # Widgets
        stbox1 = wx.StaticBox(self)

        stbox2 = wx.StaticBox(stbox1, -1, _("Backup directories"))
        self.tc1 = wx.TextCtrl(
            stbox2,
            -1,
            "\n".join(conf.opt["backup/dirs"]),
            size=dlu(self, (-1, 25)),
            style=wx.TE_MULTILINE | wx.TE_RICH2,
        )

        self.st1 = wx.StaticText(
            stbox2,
            -1,
            _(
                "Info: Each line represents "
                "a new backup directory. If you set no directories, no backup "
                "will be created. Relative paths are possible; they refer to "
                "the user folder."
            ),
        )
        self.st1_text = self.st1.GetLabel()
        self.st1_width = dlu(self, 200)
        self.wrap_info(self.st1_width)
        self.Bind(wx.EVT_SIZE, self.size_change)

        self.st2 = wx.StaticText(stbox1, -1, _("Maximum backups per file:"))
        self.sc1 = wx.SpinCtrl(stbox1, -1, str(conf.opt["backup/maxnum"]))
        self.sc1.SetRange(0, 100)
        self.sc1.SetMinSize(
            # Only the width; the height is given by the theme
            wx.Size(
                self.sc1.GetSizeFromTextSize(
                    self.sc1.GetTextExtent("0" * 3).width
                ).width,
                -1,
            )
        )

        self.cb1 = wx.CheckBox(stbox1, -1, _("Create backup also at closing"))
        self.cb1.SetValue(conf.opt["backup/atClosing"])

        # Sizing
        sizer = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer.Add(self.tc1, 0, wx.EXPAND | wx.BOTTOM, 5)
        sizer.Add(self.st1, 0, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.GridBagSizer(2, 2)
        sizer2.Add(self.st2, (0, 0), flag=wx.ALIGN_CENTER_VERTICAL)
        sizer2.Add(self.sc1, (0, 1), flag=wx.LEFT, border=3)
        sizer2.Add(self.cb1, (1, 0), (1, 2), flag=wx.TOP, border=5)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(wx.StaticLine(stbox1), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        sizer4 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        sizer4.Add(sizer3, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(sizer4)

    # ========== #

    def size_change(self, event: wx.SizeEvent) -> None:
        """Rewrap the info text after a resize."""
        event.Skip()
        wx.CallAfter(self.rewrap_info)

    # ========== #

    def wrap_info(self, width: int) -> None:
        """Wrap the info text to width, keeping a small min width."""
        self.st1.SetLabel(self.st1_text)
        self.st1.Wrap(width)
        self.st1.SetMinSize((dlu(self, 200), self.st1.GetBestSize().height))

    def rewrap_info(self) -> None:
        """Rewrap the info text to the width of the text field above."""
        if not self:
            return
        width = self.tc1.GetSize().width
        if width > 0 and width != self.st1_width:
            self.st1_width = width
            self.wrap_info(width)
            self.Layout()

    def reset_vars(self) -> None:
        """Store the options of the page."""
        conf.opt["backup/dirs"] = [
            s.strip() for s in self.tc1.GetValue().strip().split("\n")
        ]
        conf.opt["backup/maxnum"] = int(self.sc1.GetValue())
