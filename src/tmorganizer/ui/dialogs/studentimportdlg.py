"""A grid-like dialog to edit and import student information."""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx
import wx.grid
from ablib.ui import theme
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui

if TYPE_CHECKING:
    from collections.abc import Sequence

    from tmorganizer.ui.manager.studentmanager import StudentManager

# Cell states, which are defining the import mode
STATE_ALLOCATE = "ALLOCATE"
STATE_REPLACE = "REPLACE"
STATE_COMBINE = "COMBINE"
STATE_IGNORE = "IGNORE"

# ============================================================================ #
# Import data


class StudentImpData(list[tuple[str, str]]):
    """Imported student data as a 2-dimensional array, four cells per row.

    - The cells are: [0] Family name, [1] First name, [2] Phone, [3] Email
    - Each cell of a row is a tuple: (Value, State)
    """


# ============================================================================ #
# Grid and dialog


class DataGrid(wx.grid.Grid):
    """Grid of imported names, phones and e-mails with import states."""

    def __init__(
        self,
        parent: ImportDialog,
        studentdata: Sequence[Sequence[tuple[str, str]]],
    ) -> None:
        super().__init__(parent, -1, style=wx.BORDER_THEME)
        self.studentdata = studentdata

        # Buffers the states and the text color names like {(row, col): value}
        self.states = {}
        self.fgcolors = {}
        self.last_width = 0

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

        self.set_studentdata()
        wx.CallAfter(self.fit_cols2window)

    # ========== #

    def __update_cell_colors(self, row: int, col: int) -> None:
        """Colour the cell by its state and text colour."""
        state = self.states.get((row, col), STATE_IGNORE)
        fgcolor = self.fgcolors.get((row, col), "FG_COLOR_CELL")
        self.SetCellBackgroundColour(
            row, col, theme.get_color("BG_COLOR_CELL_" + state)
        )
        self.SetCellTextColour(row, col, theme.get_color(fgcolor))

    def __set_cell_fgcolor(self, row: int, col: int, name: str) -> None:
        self.fgcolors[(row, col)] = name
        self.__update_cell_colors(row, col)

    def __set_state(self, state: str) -> None:
        """Set ``state`` for the selected cells and the cursor cell."""
        sel = self.get_all_selected_cells(True)
        for row, col in sel:
            self.states[(row, col)] = state
            value = self.GetCellValue(row, col)
            color = "FG_COLOR_CELL"
            try:
                if value != self.studentdata[row][col][0]:
                    color = "FG_COLOR_CELL_CHANGED"
                elif state == STATE_IGNORE:
                    color = "FG_COLOR_CELL_IGNORE"
            except IndexError:
                pass
            self.__set_cell_fgcolor(row, col, color)
        self.Refresh()

    def __get_virtual_width(self) -> int:
        vsize = sum([self.GetColSize(c) for c in range(self.GetNumberCols())])
        vsize += self.GetRowLabelSize()
        return vsize

    # ========== #

    def key_down(self, evt: wx.KeyEvent) -> None:
        """Clear cells with Del; select all with Ctrl+A."""
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_selected_cell_values()
            return
        elif evt.ControlDown() and key == ord("A"):
            self.SelectAll()
        evt.Skip()

    def size_change(self, evt: wx.SizeEvent) -> None:
        """Refit the columns after the width changed."""
        width = self.GetSize().width
        if width != self.last_width:
            self.last_width = width
            wx.CallAfter(self.fit_cols2window)
        evt.Skip()

    def cell_left_click(self, evt: wx.grid.GridEvent) -> None:
        """Drop a single selected cell that the click leaves."""

        def select_cursor_cell(row: int, col: int) -> None:
            if self.GetSelectedCells():
                crow, ccol = self.get_cursor_cell()
                if (row, col) != (crow, ccol):
                    self.SelectBlock(crow, ccol, crow, ccol, True)

        wx.CallAfter(select_cursor_cell, evt.GetRow(), evt.GetCol())
        evt.Skip()

    def cell_changing(self, evt: wx.grid.GridEvent) -> None:
        """Mark an edited value that differs from the imported one."""
        row, col = evt.GetRow(), evt.GetCol()
        newvalue = evt.GetString()
        color = "FG_COLOR_CELL_CHANGED"
        try:
            if newvalue == self.studentdata[row][col][0]:
                color = "FG_COLOR_CELL"
        except IndexError:
            pass
        wx.CallAfter(self.__set_cell_fgcolor, row, col, color)
        evt.Skip()

    def label_left_click(self, evt: wx.grid.GridEvent) -> None:
        """Unselect a row or column with Ctrl+click on its label."""
        row, col = evt.GetRow(), evt.GetCol()

        def move_cursor_cell(row: int, col: int) -> None:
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

    def label_right_click(self, evt: wx.grid.GridEvent) -> None:
        """Fit the columns to the window or their content."""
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

    def set_alloc_state(self, evt: wx.CommandEvent | None) -> None:
        """Allocate the selected values where the student has none."""
        self.__set_state(STATE_ALLOCATE)
        self.ClearSelection()

    def set_replace_state(self, evt: wx.CommandEvent | None) -> None:
        """Replace the student's values with the selected ones."""
        self.__set_state(STATE_REPLACE)
        self.ClearSelection()

    def set_combine_state(self, evt: wx.CommandEvent | None) -> None:
        """Add the selected values to the student's ones."""
        self.__set_state(STATE_COMBINE)
        self.ClearSelection()

    def set_ignore_state(self, evt: wx.CommandEvent | None) -> None:
        """Ignore the selected values."""
        self.__set_state(STATE_IGNORE)
        self.ClearSelection()

    # ========== #

    def set_colors(self) -> None:
        """Set the selection and cell colors."""
        self.SetSelectionBackground(theme.get_color("BG_COLOR_CELL_SELECTION"))
        self.SetSelectionForeground(theme.get_color("FG_COLOR_CELL"))
        for row in range(self.GetNumberRows()):
            for col in range(self.GetNumberCols()):
                self.__update_cell_colors(row, col)

    def fit_cols2window(self) -> None:
        """Share the window width among the columns."""
        colwidth = self.GetClientSize().width - self.GetRowLabelSize()
        for col, width in enumerate([20, 15, 25, 40]):
            self.SetColSize(col, int(width * colwidth * 0.01))

    def get_cursor_cell(self) -> tuple[int, int]:
        return self.GetGridCursorRow(), self.GetGridCursorCol()

    def get_all_selected_cells(
        self, add_cursor_cell: bool = False
    ) -> list[tuple[int, int]]:
        """Return the selected cells, optionally with the cursor cell."""
        selcells = []
        for row in range(self.GetNumberRows()):
            for col in range(self.GetNumberCols()):
                if self.IsInSelection(row, col):
                    selcells.append((row, col))
        if add_cursor_cell:
            cursor_cell = self.get_cursor_cell()
            if cursor_cell not in selcells:
                selcells.append(cursor_cell)
                self.SelectBlock(*cursor_cell, *cursor_cell, True)
        return selcells

    # ========== #

    def set_studentdata(self) -> None:
        """Fill the grid with the imported data and states."""
        for row in range(self.GetNumberRows()):
            for col in range(self.GetNumberCols()):
                try:
                    value, state = self.studentdata[row][col]
                except IndexError:
                    value, state = "", STATE_IGNORE
                color = "FG_COLOR_CELL"
                if state == STATE_IGNORE:
                    color = "FG_COLOR_CELL_IGNORE"
                self.SetCellValue(row, col, value.strip())
                self.states[(row, col)] = state
                self.fgcolors[(row, col)] = color
        self.set_colors()
        self.ClearSelection()
        self.Refresh()
        self.AutoSizeColumns()
        self.SetFocus()

    def get_studentdata(self) -> list[list[tuple[str, str]]]:
        """Return the rows with a family name as (value, state) cells."""
        studentdata = []
        for row in range(self.GetNumberRows()):
            rowdata = []
            for col in range(self.GetNumberCols()):
                value = self.GetCellValue(row, col).strip()
                rowdata.append((value, self.states[(row, col)]))
            if rowdata[0][0]:
                studentdata.append(rowdata)
        return studentdata

    def delete_selected_cell_values(self) -> None:
        """Clear the selected cells."""
        for row, col in self.get_all_selected_cells(True):
            self.SetCellValue(row, col, "")


class ImportDialog(wx.Dialog):
    """Dialog to choose which imported contact data to apply."""

    def __init__(
        self,
        parent: StudentManager | wx.Frame,
        title: str,
        studentdata: Sequence[Sequence[tuple[str, str]]],
        pos: tuple[int, int] = (-1, -1),
        size: tuple[int, int] = (325, 190),
    ) -> None:
        super().__init__(
            parent,
            -1,
            title,
            pos,
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetSize(dlu(self, size))
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.studentdata = studentdata

        self.grid = DataGrid(self, studentdata)

        stbox1 = wx.StaticBox(self, -1, "")

        self.st1 = wx.StaticText(
            stbox1, -1, _("Import mode:"), style=wx.ST_NO_AUTORESIZE
        )
        self.st1.SetToolTip(
            _(
                "Select the desired values and define the "
                "import mode with the buttons"
            )
        )
        theme.set_fg(self.st1, "FG_COLOR_TITLE")

        self.btn_allocate = wx.Button(stbox1, -1, _("Allocate"))
        theme.set_bg(self.btn_allocate, "BG_COLOR_CELL_ALLOCATE")
        theme.set_fg(self.btn_allocate, "FG_COLOR_CELL")
        self.btn_allocate.SetToolTip(_("Allocate the value new if blank"))
        self.Bind(wx.EVT_BUTTON, self.grid.set_alloc_state, self.btn_allocate)

        self.btn_replace = wx.Button(stbox1, -1, _("Replace"))
        theme.set_bg(self.btn_replace, "BG_COLOR_CELL_REPLACE")
        theme.set_fg(self.btn_replace, "FG_COLOR_CELL")
        self.btn_replace.SetToolTip(
            _("Replace the old value with the new value")
        )
        self.Bind(wx.EVT_BUTTON, self.grid.set_replace_state, self.btn_replace)

        self.btn_combine = wx.Button(stbox1, -1, _("Combine"))
        theme.set_bg(self.btn_combine, "BG_COLOR_CELL_COMBINE")
        theme.set_fg(self.btn_combine, "FG_COLOR_CELL")
        self.btn_combine.SetToolTip(
            _("Combine the old value with the new value")
        )
        self.Bind(wx.EVT_BUTTON, self.grid.set_combine_state, self.btn_combine)

        self.btn_ignore = wx.Button(stbox1, -1, _("Ignore"))
        theme.set_bg(self.btn_ignore, "BG_COLOR_CELL_IGNORE")
        theme.set_fg(self.btn_ignore, "FG_COLOR_CELL")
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
        # The best size of grid is its whole content; so define the minimum
        self.grid.SetMinSize(dlu(self, (200, 85)))
        minsize = self.GetSize()
        minsize.IncTo(sizer4.ComputeFittingWindowSize(self))
        self.SetMinSize(minsize)
        conf.opt["dimensions"].load_dim(self)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Reload the imported data with F5."""
        key = evt.GetKeyCode()
        if key == wx.WXK_F5:
            self.reload_all()
        evt.Skip()

    def commit(self, evt: wx.CommandEvent) -> None:
        """Close with OK, if any name is to be imported."""
        if not self.is_student_data():
            msg = _(
                "No relevant data marked. There is currently nothing to import!"
            )
            msgdlg = wx.MessageDialog(
                self, msg, _("Nothing to import"), wx.OK | wx.ICON_INFORMATION
            )
            msgdlg.ShowModal()
            return
        self.close_window(evt, wx.ID_OK)

    def close_window(
        self,
        evt: wx.Event,
        return_id: int | None = None,
    ) -> None:
        conf.opt["dimensions"].save_dim(self)
        if self.parent and self.IsModal():
            if return_id is None:
                self.EndModal(evt.GetId())
            else:
                self.EndModal(return_id)
        else:
            self.Destroy()

    # ========== #

    def reload_all(self) -> None:
        """Reset the grid to the imported data after a query."""
        msg = _("Would you really reset and reload all data?")
        msgdlg = wx.MessageDialog(
            self, msg, _("Reload data?"), wx.YES_NO | wx.ICON_INFORMATION
        )
        if msgdlg.ShowModal() == wx.ID_YES:
            self.grid.ClearGrid()
            self.grid.set_studentdata()
            self.grid.fit_cols2window()

    def get_student_data(self) -> list[list[tuple[str, str]]]:
        return self.grid.get_studentdata()

    def is_student_data(self) -> bool | None:
        """Return `True` if a row has a name that is not ignored."""
        for student in self.grid.get_studentdata():
            _name, name_state = student[0]
            _firstname, firstname_state = student[1]
            if name_state != STATE_IGNORE or firstname_state != STATE_IGNORE:
                return True
