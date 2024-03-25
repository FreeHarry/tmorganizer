# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Shows a dialog for edit and import student information from outside into a
grid-like sheet.
"""

import wx
import wx.grid

from tmorganizer import conf

# Colors for cell background states
# This states represents also the import modes when adding new students to
# the student manager.
COLOR_ALLOCATE = (205, 170, 125)
COLOR_REPLACE = (255, 222, 124)  # (188,238,104)
COLOR_COMBINE = (127, 255, 212)
COLOR_IGNORE = (255, 255, 255)

# Colors for cell foreground states
COLOR_CELL = "BLACK"
COLOR_CELL_CHANGED = "BLUE"
COLOR_CELL_IGNORE = "GREY"

# Colors for cell selection
COLOR_SEL_BG = (230, 230, 250)  # (192,255,62)
COLOR_SEL_FG = "BLACK"


# ============================================================================ #


class StudentImpData(list):
    """This class represent imported student data as a 2-dimensional array with
    four cells per row.

    - The cells are: [0] Family name, [1] First name, [2] Phone, [3] Email
    - Each cell of a row is a tuple: (Value, BG-Color)
    """


# ============================================================================ #


class DataGrid(wx.grid.Grid):
    def __init__(self, parent, studentdata):
        super().__init__(parent, -1, style=wx.BORDER_THEME)
        self.studentdata = studentdata

        # Create grid
        rownum = max(len(self.studentdata) + 5, 25)
        self.CreateGrid(rownum, 4)
        self.SetColLabelValue(0, _("Name"))
        self.SetColLabelValue(1, _("Firstname"))
        self.SetColLabelValue(2, _("Phone no."))
        self.SetColLabelValue(3, _("E-Mail"))

        # Options
        self.SetDefaultCellAlignment(wx.ALIGN_LEFT, wx.ALIGN_CENTER)
        self.SetRowLabelSize(-1)
        self.SetMargins(1, 1)
        self.SetSelectionBackground(COLOR_SEL_BG)
        self.SetSelectionForeground(COLOR_SEL_FG)
        for r in range(rownum):
            self.DisableRowResize(r)
            # self.SetCellAlignment(r, 0, wx.ALIGN_LEFT, wx.ALIGN_CENTER)
            # self.SetCellAlignment(r, 1, wx.ALIGN_LEFT, wx.ALIGN_CENTER)

        # Events
        self.Bind(wx.EVT_SIZE, self.size_change)
        self.Bind(wx.EVT_KEY_DOWN, self.key_down)
        self.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self.cell_left_click)
        self.Bind(wx.grid.EVT_GRID_CELL_CHANGING, self.cell_changing)
        self.Bind(wx.grid.EVT_GRID_LABEL_LEFT_CLICK, self.label_left_click)
        self.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.label_right_click)

        # Fill data
        self.set_studentdata()
        wx.CallAfter(self.fit_cols2window)

    # ========== #

    def __set_state(self, state):
        sel = self.get_all_selected_cells(True)
        for row, col in sel:
            self.SetCellBackgroundColour(row, col, state)
            value = self.GetCellValue(row, col)
            color = COLOR_CELL
            try:
                if value != self.studentdata[row][col][0]:
                    color = COLOR_CELL_CHANGED
                elif state == COLOR_IGNORE:
                    color = COLOR_CELL_IGNORE
            except IndexError:
                pass
            self.SetCellTextColour(row, col, color)
        self.Refresh()

    def __get_virtual_width(self):
        vsize = sum([self.GetColSize(c) for c in range(self.GetNumberCols())])
        vsize += self.GetRowLabelSize()
        return vsize

    # ========== #

    def key_down(self, evt):
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_selected_cell_values()
            return
        elif evt.ControlDown():
            if key == ord("A"):
                self.SelectAll()
        evt.Skip()

    def size_change(self, evt, prev_width=[0]):
        # Keep col sizes in correct relations
        width = self.GetSize().width
        if width != prev_width[0]:
            prev_width[0] = width
            wx.CallAfter(self.fit_cols2window)
        evt.Skip()

    def cell_left_click(self, evt):
        def select_cursor_cell(row, col):
            if self.GetSelectedCells():
                crow, ccol = self.get_cursor_cell()
                if (row, col) != (crow, ccol):
                    self.SelectBlock(crow, ccol, crow, ccol, True)

        wx.CallAfter(select_cursor_cell, evt.GetRow(), evt.GetCol())
        evt.Skip()

    def cell_changing(self, evt):
        row, col = evt.GetRow(), evt.GetCol()
        newvalue = evt.GetString()
        color = COLOR_CELL_CHANGED
        try:
            if newvalue == self.studentdata[row][col][0]:
                color = COLOR_CELL
        except IndexError:
            pass
        wx.CallAfter(self.SetCellTextColour, row, col, color)
        evt.Skip()

    def label_left_click(self, evt):
        row, col = evt.GetRow(), evt.GetCol()

        def move_cursor_cell(row, col):
            crow, ccol = self.get_cursor_cell()
            if not self.IsInSelection(crow, ccol):
                self.GoToCell(max(row, 0), max(col, 0))

        if evt.ControlDown():
            if self.IsInSelection(row, 0):
                self.DeselectRow(row)
                return
            elif self.IsInSelection(0, col):
                self.DeselectCol(col)
                return

        wx.CallAfter(move_cursor_cell, row, col)
        evt.Skip()

    def label_right_click(self, evt):
        row, col = evt.GetRow(), evt.GetCol()
        if row == -1:
            if col == -1:
                if self.__get_virtual_width() > self.GetClientSize().width:
                    wx.CallAfter(self.fit_cols2window)
                else:
                    wx.CallAfter(self.AutoSizeColumns)
            else:
                wx.CallAfter(self.AutoSizeColumn, col)
        evt.Skip()

    # ========== #

    def fit_cols2window(self):
        colwidth = self.GetClientSize().width - self.GetRowLabelSize()
        for col, width in enumerate([20, 15, 25, 40]):
            self.SetColSize(col, int(width * colwidth * 0.01))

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
                self.SelectBlock(*(2 * cursor_cell + (True,)))
        return selcells

    # ========== #

    def set_studentdata(self):
        for row in range(self.GetNumberRows()):
            for col in range(self.GetNumberCols()):
                try:
                    value, bgcolor = self.studentdata[row][col]
                except IndexError:
                    value, bgcolor = "", COLOR_IGNORE
                color = COLOR_CELL
                if bgcolor == COLOR_IGNORE:
                    color = COLOR_CELL_IGNORE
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

    def set_alloc_state(self, evt):
        self.__set_state(COLOR_ALLOCATE)
        self.ClearSelection()

    def set_replace_state(self, evt):
        self.__set_state(COLOR_REPLACE)
        self.ClearSelection()

    def set_combine_state(self, evt):
        self.__set_state(COLOR_COMBINE)
        self.ClearSelection()

    def set_ignore_state(self, evt):
        self.__set_state(COLOR_IGNORE)
        self.ClearSelection()


class ImportDialog(wx.Dialog):
    def __init__(
        self, parent, title, studentdata, pos=(-1, -1), size=(650, 450)
    ):
        super().__init__(
            parent,
            -1,
            title,
            pos,
            size,
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.studentdata = studentdata

        # Create widgets
        self.grid = DataGrid(self, studentdata)

        stbox1 = wx.StaticBox(self, -1, "")

        self.st1 = wx.StaticText(
            self, -1, _("Import mode:"), style=wx.ST_NO_AUTORESIZE
        )
        self.st1.SetToolTip(
            _(
                "Select the desired values and define the "
                "import mode with the buttons"
            )
        )
        self.st1.SetForegroundColour(conf.FG_COLOR_TITLE)

        self.btn_allocate = wx.Button(self, -1, _("Allocate"))
        self.btn_allocate.SetBackgroundColour(COLOR_ALLOCATE)
        self.btn_allocate.SetToolTip(_("Allocate the value new if blank"))
        self.Bind(wx.EVT_BUTTON, self.grid.set_alloc_state, self.btn_allocate)

        self.btn_replace = wx.Button(self, -1, _("Replace"))
        self.btn_replace.SetBackgroundColour(COLOR_REPLACE)
        self.btn_replace.SetToolTip(
            _("Replace the old value with the new value")
        )
        self.Bind(wx.EVT_BUTTON, self.grid.set_replace_state, self.btn_replace)

        self.btn_combine = wx.Button(self, -1, _("Combine"))
        self.btn_combine.SetBackgroundColour(COLOR_COMBINE)
        self.btn_combine.SetToolTip(
            _("Combine the old value with the new value")
        )
        self.Bind(wx.EVT_BUTTON, self.grid.set_combine_state, self.btn_combine)

        self.btn_ignore = wx.Button(self, -1, _("Ignore"))
        self.btn_ignore.SetBackgroundColour(COLOR_IGNORE)
        self.btn_ignore.SetToolTip(_("Ignore the value"))
        self.Bind(wx.EVT_BUTTON, self.grid.set_ignore_state, self.btn_ignore)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Import"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        sizer.Add(self.btn_allocate, 0, wx.EXPAND | wx.RIGHT, 5)
        sizer.Add(self.btn_replace, 0, wx.EXPAND | wx.RIGHT, 5)
        sizer.Add(self.btn_combine, 0, wx.EXPAND | wx.RIGHT, 5)
        sizer.Add(self.btn_ignore, 0, wx.EXPAND | wx.RIGHT, 5)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(self.grid, 1, wx.EXPAND | wx.RIGHT | wx.LEFT | wx.BOTTOM, 2)
        sizer2.Add(sizer, 0, wx.CENTER | wx.RIGHT | wx.LEFT | wx.BOTTOM, 2)

        sizer3 = wx.BoxSizer(wx.HORIZONTAL)
        sizer3.Add(self.btn_ok, 0, wx.EXPAND | wx.RIGHT, 5)
        sizer3.Add(self.btn_close, 0, wx.EXPAND | wx.RIGHT, 5)

        sizer4 = wx.BoxSizer(wx.VERTICAL)
        sizer4.Add(sizer2, 1, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer4.Add(sizer3, 0, wx.ALIGN_RIGHT | wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(sizer4)
        self.Layout()

        # Set best width
        self.SetMinSize(self.GetSize())
        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def key_stroke(self, evt):
        key = evt.GetKeyCode()
        if key == wx.WXK_F5:
            self.reload_all()
        evt.Skip()

    def reload_all(self):
        msg = _("Would you really reset and reload all data?")
        msgdlg = wx.MessageDialog(
            self, msg, _("Reload data?"), wx.YES_NO | wx.ICON_INFORMATION
        )
        if msgdlg.ShowModal() == wx.ID_YES:
            self.grid.ClearGrid()
            self.grid.set_studentdata()
            self.grid.fit_cols2window()

    def get_student_data(self):
        return self.grid.get_studentdata()

    def is_student_data(self):
        for student in self.grid.get_studentdata():
            name, name_state = student[0]
            firstname, firstname_state = student[1]
            if name_state != COLOR_IGNORE or firstname_state != COLOR_IGNORE:
                return True

    def commit(self, evt):
        if not self.is_student_data():
            msg = _(
                "No relevant data marked. There is currently nothing "
                "to import!"
            )
            msgdlg = wx.MessageDialog(
                self, msg, _("Nothing to import"), wx.OK | wx.ICON_INFORMATION
            )
            msgdlg.ShowModal()
            return
        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt, return_id=None):
        conf.opt["dimensions"].save_dim(self)
        if self.parent and self.IsModal():
            if return_id is None:
                self.EndModal(evt.GetId())
            else:
                self.EndModal(return_id)
        else:
            self.Destroy()
