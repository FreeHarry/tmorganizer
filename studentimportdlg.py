# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        studentimportdlg.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows, Linux
===============================================================================

Usage:
Shows a dialog for edit and import student information from outside into a
grid-like sheet.

"""

import wx
import wx.grid

import tmoimg
import tmodata
import tmoglob

# state colors
ALLOCATE = (205, 170, 125)
REPLACE = (255, 222, 124) #(188,238,104)
COMBINE = (127, 255, 212)
IGNORE = (255, 255, 255)

# further colors
_cell = "BLACK"
_cell_changed = "BLUE"
_cell_ignore = "GREY"

_sel_back = (230, 230, 250) #(192,255,62)
_sel_fore = "BLACK"

#=============================================================================#

class DataGrid(wx.grid.Grid):
    def __init__(self, parent, studentdata):
        super().__init__(parent, -1, style=wx.BORDER_THEME)
        self.studentdata = studentdata

        # create grid
        rownum = max(len(self.studentdata)+5, 25)
        self.CreateGrid(rownum, 4)
        self.SetColLabelValue(0, _("Name"))
        self.SetColLabelValue(1, _("Firstname"))
        self.SetColLabelValue(2, _("Phone no."))
        self.SetColLabelValue(3, _("E-Mail"))

        # options
        self.SetDefaultCellAlignment(wx.ALIGN_LEFT, wx.ALIGN_CENTER)
        self.SetRowLabelSize(-1)
        self.SetMargins(1, 1)
        self.SetSelectionBackground(_sel_back)
        self.SetSelectionForeground(_sel_fore)
        for r in range(rownum):
            self.DisableRowResize(r)
            #self.SetCellAlignment(r, 0, wx.ALIGN_LEFT, wx.ALIGN_CENTER)
            #self.SetCellAlignment(r, 1, wx.ALIGN_LEFT, wx.ALIGN_CENTER)

        # events
        self.Bind(wx.EVT_SIZE, self.OnSize)
        self.Bind(wx.EVT_KEY_DOWN, self.OnKeyDown)
        self.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self.OnCellLeftClick)
        self.Bind(wx.grid.EVT_GRID_CELL_CHANGING, self.OnCellChanging)
        self.Bind(wx.grid.EVT_GRID_LABEL_LEFT_CLICK, self.OnLabelLeftClick)
        self.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.OnLabelRightClick)

        # fill data
        self.set_studentdata()
        wx.CallAfter(self.fit_cols2window)

    #=========================================================================#

    def __set_state(self, state):
        sel = self.get_all_selected_cells(True)
        for row, col in sel:
            self.SetCellBackgroundColour(row, col, state)
            value = self.GetCellValue(row, col)
            color = _cell
            try:
                if value != self.studentdata[row][col][0]:
                    color = _cell_changed
                elif state == IGNORE:
                    color = _cell_ignore
            except IndexError:
                pass
            self.SetCellTextColour(row, col, color)
        self.Refresh()

    def __get_vritual_width(self):
        vsize = sum([self.GetColSize(c) for c in range(self.GetNumberCols())])
        vsize += self.GetRowLabelSize()
        return vsize

    #=========================================================================#

    def OnKeyDown(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_selected_cell_values()
            return
        elif event.ControlDown():
            if key == ord("A"):
                self.SelectAll()
        event.Skip()

    def OnSize(self, event, prev_width=[0]):
        # keep col sizes in correct relations
        width = self.GetSize().width
        if width != prev_width[0]:
            prev_width[0] = width
            wx.CallAfter(self.fit_cols2window)
        event.Skip()

    def OnCellLeftClick(self, event):
        def select_cursor_cell(row, col):
            if self.GetSelectedCells():
                crow, ccol = self.get_cursor_cell()
                if (row, col) != (crow, ccol):
                    self.SelectBlock(crow, ccol, crow, ccol, True)
        wx.CallAfter(select_cursor_cell, event.GetRow(), event.GetCol())
        event.Skip()

    def OnCellChanging(self, event):
        row, col = event.GetRow(), event.GetCol()
        newvalue = event.GetString()
        color = _cell_changed
        try:
            if newvalue == self.studentdata[row][col][0]:
                color = _cell
        except IndexError:
            pass
        wx.CallAfter(self.SetCellTextColour, row, col, color)
        event.Skip()

    def OnLabelLeftClick(self, event):
        row, col = event.GetRow(), event.GetCol()
        def move_cursor_cell(row, col):
            crow, ccol = self.get_cursor_cell()
            if not self.IsInSelection(crow, ccol):
                self.GoToCell(max(row, 0), max(col, 0))

        if event.ControlDown():
            if self.IsInSelection(row, 0):
                self.DeselectRow(row)
                return
            elif self.IsInSelection(0, col):
                self.DeselectCol(col)
                return

        wx.CallAfter(move_cursor_cell, row, col)
        event.Skip()

    def OnLabelRightClick(self, event):
        row, col = event.GetRow(), event.GetCol()
        if row == -1:
            if col == -1:
                if self.__get_vritual_width() > self.GetClientSize().width:
                    wx.CallAfter(self.fit_cols2window)
                else:
                    wx.CallAfter(self.AutoSizeColumns)
            else:
                wx.CallAfter(self.AutoSizeColumn, col)
        event.Skip()

    #=========================================================================#

    def fit_cols2window(self):
        colwidth = self.GetClientSize().width - self.GetRowLabelSize()
        for col, width in enumerate([20, 15, 25, 40]):
            self.SetColSize(col, width*colwidth*0.01)

    def get_cursor_cell(self):
        return self.GetGridCursorRow(), self.GetGridCursorCol()

    def get_all_selected_cells(self, add_cursor_cell=False):
        selcells = []
        for row in range(self.GetNumberRows()):
            for col in range(self.GetNumberCols()):
                if self.IsInSelection(row, col):
                    selcells.append((row, col))
        if add_cursor_cell:
            cursor_cell = self.get_cursor_cell()
            if cursor_cell not in selcells:
                selcells.append(cursor_cell)
                self.SelectBlock(*(2*cursor_cell+(True,)))
        return selcells

    #=========================================================================#

    def set_studentdata(self):
        for row in range(self.GetNumberRows()):
            for col in range(self.GetNumberCols()):
                try:
                    value, bgcolor = self.studentdata[row][col]
                except IndexError:
                    value, bgcolor = "", IGNORE
                color = _cell
                if bgcolor == IGNORE:
                    color = _cell_ignore
                self.SetCellValue(row, col, value.strip())
                self.SetCellBackgroundColour(row, col, bgcolor)
                self.SetCellTextColour(row, col, color)
        self.ClearSelection()
        self.Refresh()
        self.AutoSizeColumns()
        self.SetFocus()

    def get_studentdata(self):
        studentdata = []
        for row in range(self.GetNumberRows()):
            rowdata = []
            for col in range(self.GetNumberCols()):
                value = self.GetCellValue(row, col).strip()
                bgcolor = self.GetCellBackgroundColour(row, col)
                rowdata.append((value, bgcolor))
            if rowdata[0][0]:
                studentdata.append(rowdata)
        return studentdata

    def delete_selected_cell_values(self):
        for row, col in self.get_all_selected_cells(True):
            self.SetCellValue(row, col, "")

    def set_alloc_state(self, event):
        self.__set_state(ALLOCATE)
        self.ClearSelection()

    def set_replace_state(self, event):
        self.__set_state(REPLACE)
        self.ClearSelection()

    def set_combine_state(self, event):
        self.__set_state(COMBINE)
        self.ClearSelection()

    def set_ignore_state(self, event):
        self.__set_state(IGNORE)
        self.ClearSelection()


class ImportDialog(wx.Dialog):
    def __init__(self, parent, title, studentdata, pos=(-1, -1),
        size=(650, 450)):
        super().__init__(parent, -1, title, pos, size,
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.studentdata = studentdata

        # create widgets
        self.grid = DataGrid(self, studentdata)


        stbox1 = wx.StaticBox(self, -1, "")

        self.st1 = wx.StaticText(self, -1,
            _("Import mode:"),
            style=wx.ST_NO_AUTORESIZE)
        self.st1.SetToolTip(_("Select the desired values and define the "
            "import mode with the buttons"))
        self.st1.SetForegroundColour("BLUE")

        self.butAllocate = wx.Button(self, -1, _("Allocate"))
        self.butAllocate.SetBackgroundColour(ALLOCATE)
        self.butAllocate.SetToolTip(
            _("Allocate the value new if blank"))
        self.Bind(wx.EVT_BUTTON, self.grid.set_alloc_state, self.butAllocate)

        self.butReplace = wx.Button(self, -1, _("Replace"))
        self.butReplace.SetBackgroundColour(REPLACE)
        self.butReplace.SetToolTip(
            _("Replace the old value with the new value"))
        self.Bind(wx.EVT_BUTTON, self.grid.set_replace_state,
            self.butReplace)

        self.butCombine = wx.Button(self, -1, _("Combine"))
        self.butCombine.SetBackgroundColour(COMBINE)
        self.butCombine.SetToolTip(
            _("Combine the old value with the new value"))
        self.Bind(wx.EVT_BUTTON, self.grid.set_combine_state, self.butCombine)

        self.butIgnore = wx.Button(self, -1, _("Ignore"))
        self.butIgnore.SetBackgroundColour(IGNORE)
        self.butIgnore.SetToolTip(_("Ignore the value"))
        self.Bind(wx.EVT_BUTTON, self.grid.set_ignore_state, self.butIgnore)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Import"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKey)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        boxsizer1 = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        boxsizer1.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        boxsizer1.Add(self.butAllocate, 0, wx.EXPAND|wx.RIGHT, 5)
        boxsizer1.Add(self.butReplace, 0, wx.EXPAND|wx.RIGHT, 5)
        boxsizer1.Add(self.butCombine, 0, wx.EXPAND|wx.RIGHT, 5)
        boxsizer1.Add(self.butIgnore, 0, wx.EXPAND|wx.RIGHT, 5)

        boxsizer2 = wx.BoxSizer(wx.VERTICAL)
        boxsizer2.Add(self.grid, 1, wx.EXPAND|wx.RIGHT|wx.LEFT|wx.BOTTOM, 2)
        boxsizer2.Add(boxsizer1, 0, wx.CENTER|wx.RIGHT|wx.LEFT|wx.BOTTOM, 2)

        btnsizer = wx.BoxSizer(wx.HORIZONTAL)
        btnsizer.Add(self.buttonOk, 0, wx.EXPAND|wx.RIGHT, 5)
        btnsizer.Add(self.buttonClose, 0, wx.EXPAND|wx.RIGHT, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(boxsizer2, 1, wx.EXPAND|wx.ALL, 2)
        sizer.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        sizer.Add(btnsizer, 0, wx.ALIGN_RIGHT|wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(sizer)
        self.Layout()

        # set best width
        self.SetMinSize(self.GetSize())
        tmoglob.opt["dimensions"].load_dim(self)

    #=========================================================================#

    def OnKey(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_F5:
            self.ReloadAll()
        event.Skip()

    def ReloadAll(self):
        msg = _("Would you really reset and reload all data?")
        msgdlg = wx.MessageDialog(self, msg, _("Reload data?"),
            wx.YES_NO|wx.ICON_INFORMATION)
        if msgdlg.ShowModal() == wx.ID_YES:
            self.grid.ClearGrid()
            self.grid.set_studentdata()
            self.grid.fit_cols2window()

    def GetStudentData(self):
        return self.grid.get_studentdata()

    def IsStudentData(self):
        for student in self.grid.get_studentdata():
            name, name_state = student[0]
            firstname, firstname_state = student[1]
            if name_state != IGNORE or firstname_state != IGNORE:
                return True

    def OnOk(self, event):
        if not self.IsStudentData():
            msg = _("No relevant data marked. There is currently nothing "
                "to import!")
            msgdlg = wx.MessageDialog(self, msg, _("Nothing to import"),
                wx.OK|wx.ICON_INFORMATION)
            msgdlg.ShowModal()
            return
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, return_id=None):
        tmoglob.opt["dimensions"].save_dim(self)
        if self.parent and self.IsModal():
            if return_id is None:
                self.EndModal(event.GetId())
            else:
                self.EndModal(return_id)
        else:
            self.Destroy()

if __name__ == "__main__":
   pass


