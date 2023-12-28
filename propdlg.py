# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        propdlg.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Shows a dialog for listing and editing tmodata project properties.

"""

import wx
import wx.lib.scrolledpanel as scrollPanel
from wx.adv import BitmapComboBox
import copy

import hhCurry
import tmoglob
import tmoimg
import renamedlg

_lastpage = [0]

#=============================================================================#

class PropertiesDialog(wx.Dialog):
    def __init__(self, parent, properties, page=None,
         title=_("Edit project properties"),
        style=wx.DEFAULT_DIALOG_STYLE):
        super().__init__(parent, -1, title,
            (-1, -1), (700, 550), style=style)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.properties = properties
        self.org_properties = copy.deepcopy(properties)
        self.is_modify = False

        # widgets
        self.nb = wx.Notebook(self, -1, style=wx.NB_MULTILINE)

        self.win1 = General(self.nb, properties)
        self.nb.AddPage(self.win1, _("General"))

        self.win2 = Categories(self.nb, properties)
        self.nb.AddPage(self.win2, _("Categories"))

        self.win3 = Notes(self.nb, properties)
        self.nb.AddPage(self.win3, _("Notes"))

        self.b1 = wx.Button(self, wx.ID_OK, _("Ok"))
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.b1)
        self.b2 = wx.Button(self, wx.ID_CANCEL, _("Cancel"))
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.b2)

        # sizer
        self.Box2000 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box2000.Add(self.b1, 1, wx.EXPAND|wx.ALL, 5)
        self.Box2000.Add(self.b2, 1, wx.EXPAND|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.nb, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box2000, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        if page is None:
            page = _lastpage[0]
        self.nb.SetSelection(page)
        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()

    def OnOk(self, event):
        self.win1.ResetGeneral()
        self.win2.ResetCategories()
        self.win3.ResetNotes()

        # set update state
        if not tmoglob.is_equal(self.properties, self.org_properties):
            self.is_modify = True

        self.OnClose(event)

    def OnClose(self, event):
        if self.is_modify:
            event.SetId(wx.ID_OK)  # enforce modify!

        _lastpage[0] = self.nb.GetSelection()
        if self.parent:
            self.EndModal(event.GetId())
        else:
            self.Destroy()

#=============================================================================#

class General(wx.Panel):
    def __init__(self, parent, properties):
        super().__init__(parent, -1)

        # variables
        self.parent = parent
        self.properties = properties

        stbox1 = wx.StaticBox(self)

        stbox2 = wx.StaticBox(self, -1, _("Congregation"))
        self.tc1 = wx.TextCtrl(self, -1,
            self.properties.get("congregation", ""),
            size=(300, -1), style=wx.TE_RICH2)

        stbox3 = wx.StaticBox(self, -1, _("Description"))
        self.tc2 = wx.TextCtrl(self, -1,
            self.properties.get("description", ""),
            size=(-1, -1), style=wx.TE_MULTILINE|wx.TE_RICH2)

        # sizer
        self.Box50 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        self.Box50.Add(self.tc1, 1, wx.EXPAND|wx.ALL, 0)

        self.Box60 = wx.StaticBoxSizer(stbox3, wx.VERTICAL)
        self.Box60.Add(self.tc2, 1, wx.EXPAND|wx.ALL, 0)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 0, wx.EXPAND|wx.ALL, 3)
        self.BoxAll.Add(self.Box60, 1, wx.EXPAND|wx.ALL, 3)

        self.SetSizer(self.BoxAll)

    def ResetGeneral(self):
        self.properties["congregation"] = self.tc1.GetValue().strip()
        self.properties["description"] = self.tc2.GetValue()


class Categories(wx.Panel):
    def __init__(self, parent, properties):
        super().__init__(parent, -1)

        # variables
        self.parent = parent
        self.properties = properties

        self.activ_lb = None
        self.studycat2atypes = None

        # widgets
        stbox1 = wx.StaticBox(self)

        bmp = tmoimg.bmp(r"group")
        self.sb1 = wx.StaticBitmap(self, -1, bmp)
        self.st1 = wx.StaticText(self, -1, _("Student groups"))
        self.st1.Bind(wx.EVT_LEFT_DOWN, self.OnSetFocus)

        self.lb1 = wx.CheckListBox(self, -1, size=(200, 200),
            style=wx.LB_EXTENDED)
        self.lb1.Bind(wx.EVT_SET_FOCUS, self.OnSetFocus)
        self.lb1.Bind(wx.EVT_LEFT_DCLICK, hhCurry.fix(self.RenameItem))
        self.SetItems(self.lb1, self.properties["categories"].sgroups)

        bmp = tmoimg.bmp(r"atype")
        self.sb2 = wx.StaticBitmap(self, -1, bmp)
        self.st2 = wx.StaticText(self, -1, _("Assignment types"))
        self.st2.Bind(wx.EVT_LEFT_DOWN, self.OnSetFocus)

        self.lb2 = wx.CheckListBox(self, -1, size=(200, -1),
            style=wx.LB_EXTENDED)
        self.lb2.Bind(wx.EVT_SET_FOCUS, self.OnSetFocus)
        self.lb2.Bind(wx.EVT_LEFT_DCLICK, hhCurry.fix(self.RenameItem))
        self.SetItems(self.lb2, self.properties["categories"].atypes)

        stbox2 = wx.StaticBox(self)
        self.st3 = wx.StaticText(self, -1, "{} = {}".format(
            "*", _("Marker, defining the standard values")))

        bmp = tmoimg.bmp(r"add")
        self.butadd = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butadd.SetToolTip(_("Add new item to active list"))
        self.butadd.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, hhCurry.fix(self.AddItem), self.butadd)

        bmp = tmoimg.bmp(r"rename")
        self.butren = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butren.SetToolTip(_("Rename item in active list"))
        self.butren.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, hhCurry.fix(self.RenameItem), self.butren)

        bmp = tmoimg.bmp(r"delete")
        self.butdel = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butdel.SetToolTip(_("Delete items from active list"))
        self.butdel.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, hhCurry.fix(self.DeleteItems), self.butdel)

        bmp = tmoimg.bmp(r"atype-study-category")
        self.butstudy = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butstudy.SetToolTip(_("Study allocation settings"))
        self.butstudy.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.EditStudyAllocSettings, self.butstudy)

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)

        # sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.sb1, 0, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.Box10.Add(self.st1, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box20 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box20.Add(self.sb2, 0, wx.EXPAND|wx.LEFT|wx.RIGHT, 2)
        self.Box20.Add(self.st2, 1, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 0)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(self.Box10, 0, wx.EXPAND)
        self.Box50.Add(self.lb1, 1, wx.EXPAND)

        self.Box60 = wx.BoxSizer(wx.VERTICAL)
        self.Box60.Add(self.Box20, 0, wx.EXPAND)
        self.Box60.Add(self.lb2, 1, wx.EXPAND)

        self.Box100 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box100.Add(self.Box50, 1, wx.EXPAND|wx.RIGHT, 2)
        self.Box100.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0,
            wx.EXPAND|wx.RIGHT|wx.LEFT, 2)
        self.Box100.Add(self.Box60, 1, wx.EXPAND)

        self.Box200 = wx.StaticBoxSizer(stbox2, wx.HORIZONTAL)
        self.Box200.Add(self.st3, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 10)
        self.Box200.Add(wx.Size(-1, -1), 1, wx.EXPAND|wx.RIGHT, 0)
        self.Box200.Add(self.butadd, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box200.Add(self.butren, 0, wx.EXPAND|wx.RIGHT, 2)
        self.Box200.Add(self.butdel, 0, wx.EXPAND|wx.RIGHT, 5)
        self.Box200.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0, wx.EXPAND)
        self.Box200.Add(self.butstudy, 0, wx.EXPAND|wx.LEFT, 5)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.TOP|wx.LEFT|wx.RIGHT, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.BOTTOM|wx.LEFT|wx.RIGHT, 2)

        self.SetSizer(self.BoxAll)
        self.lb1.SetFocus()

    def OnSetFocus(self, event):
        win = event.GetEventObject()
        if win in (self.st1, self.lb1):
            self.activ_lb = self.lb1
            self.lb1.SetSelection(0)
            self.lb2.SetSelection(wx.NOT_FOUND)
            self.st1.SetForegroundColour("FOREST GREEN")
            self.st2.SetForegroundColour("GREY")
        else:
            self.activ_lb = self.lb2
            self.lb1.SetSelection(wx.NOT_FOUND)
            self.lb2.SetSelection(0)
            self.st1.SetForegroundColour("GREY")
            self.st2.SetForegroundColour("FOREST GREEN")
        self.st1.Refresh()
        self.st2.Refresh()
        event.Skip()

    def OnKey(self, event):
        key = event.GetKeyCode()
        if event.ControlDown():
            if key == ord("I"):
                self.AddItem()
        if key == wx.WXK_DELETE:
            self.DeleteItems()
        elif key == wx.WXK_F2:
            self.RenameItem()
        event.Skip()

    def EditStudyAllocSettings(self, event):
        curatypes = self.GetItems(self.lb2)
        categories = self.properties["categories"]
        studycat2atypes = categories.get_studycat2atypes(curatypes)
        if self.studycat2atypes:
            for atype, studycat in self.studycat2atypes.items():
                if atype in studycat2atypes:
                    # avoid previous changes to be lost
                    studycat2atypes[atype] = studycat
        dlg = StudyAllocSettingDialog(self, studycat2atypes=studycat2atypes)
        if dlg.ShowModal() == wx.ID_OK:
            self.studycat2atypes = dlg.GetStudyCat2Atypes()

    def AddItem(self):
        lb = self.activ_lb
        is_group = (lb == self.lb1)
        title = (is_group and _("Add new group") or _("Add new type"))

        # show dialog
        dlg = renamedlg.NameDialog(self, title)
        if dlg.ShowModal() == wx.ID_OK:
            name = dlg.GetValue()
            # add new item
            if name not in lb.GetItems():
                index = lb.Append(name)
                lb.Check(index)  # check by default
                lb.SetSelection(wx.NOT_FOUND)  # deselect all other
                lb.SetSelection(index)  # select new item
        dlg.Destroy()

    def RenameItem(self):
        lb = self.activ_lb
        is_group = (lb == self.lb1)
        sel = lb.GetSelections()
        defaults = self.GetDefaults(lb)
        title = (is_group and _("Rename group") or _("Rename type"))
        if is_group:
            msg = _("(Affected students will be updated!)")
        else:
            msg = _("(Affected assignments will be updated!)")

        # check if renaming is allowed
        if len(sel) != 1 or sel[0]+1 in defaults:
            return

        # show dialog
        oldname = lb.GetString(sel[0])
        dlg = renamedlg.NameDialog(self, title, oldname, msg)
        if dlg.ShowModal() == wx.ID_OK:
            newname = dlg.GetValue()
            # do rename
            if newname != oldname and newname not in lb.GetItems():
                lb.SetString(sel[0], newname)

                # synchronize buffers
                if is_group:
                    # update student groups
                    for student in tmoglob.p.students:
                        if oldname in student.groups:
                            student.groups.remove(oldname)
                            student.groups.add(newname)
                else:
                    # update assignment types in real assignments
                    for node in tmoglob.p.meetings.sorted(True):
                        if node.typ == oldname:
                            node.typ = newname

                    # update assignment types in meeting models, too
                    for node in tmoglob.p.mmodels.iter_all():
                        if node.typ == oldname:
                            node.typ = newname

                    # update assignment type relation buffer in categories
                    atype_rel = tmoglob.p.properties["categories"].atype_rel
                    for k, v in list(atype_rel.items()):
                        if v == oldname:
                            atype_rel[k] = newname

                    # update study category relation buffer in categories
                    studycat_rel = tmoglob.p.properties["categories"].studycat_rel
                    for k, v in list(studycat_rel.items()):
                        if k == oldname:
                            studycat_rel[newname] = studycat_rel.pop(oldname)

                self.parent.GetParent().is_modify = True  # enforce modify!
        dlg.Destroy()

    def DeleteItems(self):
        lb = self.activ_lb
        is_group = (lb == self.lb1)
        sel = lb.GetSelections()
        defaults = self.GetDefaults(lb)

        # check if deleting is allowed
        del_items = [i for i in sorted(sel, reverse=True) if i+1 not in defaults]
        if not del_items:
            return

        # show dialog
        if is_group:
            msg = ngettext("Delete group?", "Delete {num} groups?", len(sel))
            msg += "\n" + _("(Affected students will be updated!)")
        else:
            msg = ngettext("Delete type?", "Delete {num} types?", len(sel))
            msg += "\n" + _("(Affected assignments will be updated!)")
        msgdlg = wx.MessageDialog(self, msg.format(num=len(del_items)),
            _("Delete items?"), wx.YES_NO|wx.NO_DEFAULT|wx.ICON_INFORMATION)
        if msgdlg.ShowModal() != wx.ID_YES:
            return

        # do delete
        lb.Freeze()
        itemnames = set()
        for index in del_items:
            name = lb.GetString(index)
            itemnames.add(name)
            lb.Delete(index)
        lb.Thaw()

        # synchronize buffers
        if is_group:
            # update student groups
            for student in tmoglob.p.students:
                student.groups.difference_update(itemnames)
        else:
            # update assignment types in real assignments
            for node in tmoglob.p.meetings.sorted(True):
                if node.typ in itemnames:
                    node.typ = 0

            # update assignment types in meeting models, too
            for node in tmoglob.p.mmodels.iter_all():
                if node.typ in itemnames:
                    node.typ = 0

            # update assignment type relation buffer in categories
            atype_rel = tmoglob.p.properties["categories"].atype_rel
            for k, v in list(atype_rel.items()):
                if v in itemnames:
                    atype_rel.pop(k)

            # update study category relation buffer in categories
            studycat_rel = tmoglob.p.properties["categories"].studycat_rel
            for k, v in list(studycat_rel.items()):
                if k in itemnames:
                    studycat_rel.pop(k)

        self.parent.GetParent().is_modify = True  # enforce modify!

        # select previous item
        previtem = sel[0]-1
        if previtem+1 not in defaults:
            lb.SetSelection(previtem)

    def SetItems(self, lb, items):
        defaults = self.GetDefaults(lb)
        for item, state in tmoglob.tol_sorted(items.items()):
            if item in defaults:
                item = "{}{}".format("*", defaults[item])
            index = lb.Append(item)
            if state:
                lb.Check(index)

    def GetItems(self, lb):
        items = {}
        defaults = self.GetDefaults(lb)
        for index, item in enumerate(lb.GetItems()):
            state = lb.IsChecked(index)
            if index+1 in defaults:
                item = index+1
            items[item] = state
        return items

    def GetDefaults(self, lb):
        if lb == self.lb1:
            return tmoglob.student_groups
        else:
            return tmoglob.alloc_types

    def ResetCategories(self):
        self.properties["categories"].sgroups = self.GetItems(self.lb1)
        self.properties["categories"].atypes = self.GetItems(self.lb2)
        if self.studycat2atypes:
            self.properties["categories"].set_studycat2atypes(
                self.studycat2atypes)


class Notes(wx.Panel):
    def __init__(self, parent, properties):
        super().__init__(parent, -1)

        # variables
        self.parent = parent
        self.properties = properties

        stbox1 = wx.StaticBox(self)

        self.tc1 = wx.TextCtrl(self, -1,
            self.properties.get("notes", ""),
            size=(-1, -1), style=wx.TE_MULTILINE|wx.HSCROLL|wx.TE_RICH2)

        self.cb1 = wx.CheckBox(self, -1,
            _("Show existing notes always when the project opens"))
        self.cb1.SetValue(tmoglob.opt["general/showNotesAtOpen"])

        # sizer
        self.Box50 = wx.GridBagSizer(2, 2)
        self.Box50.Add(self.tc1, (0, 0), flag=wx.EXPAND)
        self.Box50.Add(wx.StaticLine(stbox1), (1, 0), flag=wx.EXPAND)
        self.Box50.Add(self.cb1, (2, 0))

        self.Box50.AddGrowableCol(0, 0)
        self.Box50.AddGrowableRow(0, 0)

        self.BoxAll = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.BoxAll.Add(self.Box50, 1, wx.EXPAND|wx.ALL, 5)

        self.SetSizer(self.BoxAll)

    def ResetNotes(self):
        self.properties["notes"] = self.tc1.GetValue()
        tmoglob.opt["general/showNotesAtOpen"] = self.cb1.GetValue()


class StudyAllocSettingDialog(wx.Dialog):
    def __init__(self, parent, title=_("Study allocation settings"),
         studycat2atypes={}, size=(420, 350)):
        super().__init__(parent, -1, title, pos=(-1, -1), size=size,
            style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.studycat2atypes = studycat2atypes

        # create widgets
        self.st1 = wx.StaticText(self, -1, _("Assignment type"),
            style=wx.ALIGN_LEFT|wx.ST_NO_AUTORESIZE)
        self.st2 = wx.StaticText(self, -1, _("Study category"))

        self.spanel = scrollPanel.ScrolledPanel(self, -1,
            style=wx.BORDER_STATIC)
        self.st3 = wx.StaticText(self, -1, _("In the table above you can set,"
            " how studies will be allocated in correlation to the assignment"
            " type."))

        # box for controls
        self.gbs1 = wx.GridBagSizer(2, 2)
        self.ctrls = {}

        # add fields to scrolled panel
        self.spanel.SetSizer(self.gbs1)
        self.spanel.SetAutoLayout(True)
        self.spanel.SetupScrolling()

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK)
        self.buttonClose = wx.Button(self, wx.ID_CANCEL)

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        boxsizer1 = wx.BoxSizer(wx.HORIZONTAL)
        boxsizer1.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0, wx.EXPAND)
        boxsizer1.Add(self.st1, 0, wx.EXPAND|wx.LEFT, 2)
        boxsizer1.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0, wx.EXPAND)
        boxsizer1.Add(self.st2, 1, wx.EXPAND|wx.LEFT, 2)
        boxsizer1.Add(wx.StaticLine(self, style=wx.LI_VERTICAL), 0, wx.EXPAND)

        boxsizer2 = wx.BoxSizer(wx.VERTICAL)
        boxsizer2.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        boxsizer2.Add(boxsizer1, 0, wx.EXPAND|wx.ALL, 2)
        boxsizer2.Add(self.spanel, 1, wx.EXPAND|wx.ALL, 2)
        boxsizer2.Add(self.st3, 0, wx.EXPAND|wx.ALL, 5)
        boxsizer2.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)

        btnsizer = wx.BoxSizer(wx.HORIZONTAL)
        btnsizer.Add(self.buttonOk, 1, wx.ALIGN_RIGHT|wx.ALL, 5)
        btnsizer.Add(self.buttonClose, 1, wx.ALIGN_RIGHT|wx.ALL, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(boxsizer2, 1, wx.EXPAND, 0)
        sizer.Add(btnsizer, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetSizer(sizer)
        self.FillPanel(self.studycat2atypes)
        self.CenterOnParent()

    #=========================================================================#

    def FillPanel(self, studycat2atypes):
        # build table
        for lno, atype in enumerate(tmoglob.tol_sorted(studycat2atypes)):
            studycat = studycat2atypes[atype]
            atype_str = "{}:".format(tmoglob.alloc_types.get(atype, atype))

            st1 = wx.StaticText(self.spanel, -1, atype_str)
            cb1 = BitmapComboBox(self.spanel, -1, "", style=wx.CB_READONLY)
            self.ctrls[atype] = cb1

            bmp = tmoimg.bmp(r"study-category")
            cb1.Freeze()
            cb1.Append(_("None"), bmp)
            for i, label in sorted(tmoglob.study_categories.items()):
                cb1.Append(label, bmp)
            cb1.Select(studycat)
            cb1.Thaw()

            self.gbs1.Add(st1, (lno, 0),
                flag=wx.ALIGN_CENTER_VERTICAL|wx.LEFT|wx.RIGHT, border=2)
            self.gbs1.Add(cb1, (lno, 1),
                flag=wx.EXPAND|wx.RIGHT, border=2)

        self.gbs1.AddGrowableCol(1, 1)
        self.spanel.SetFocus()

        # recalc some widget sizes
        self.Layout()
        col_widths = self.gbs1.GetColWidths()
        self.st1.SetMinSize((col_widths[0], -1))
        self.st3.Wrap(sum(col_widths))

    def GetStudyCat2Atypes(self):
        studycat2atypes = {}
        for atype, cb in self.ctrls.items():
            studycat2atypes[atype] = cb.GetSelection()
        return studycat2atypes

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

if __name__ == "__main__":
    pass






