"""A dialog to filter the students in the allocation panel."""

from __future__ import annotations

from typing import TYPE_CHECKING

import wx

from tmorganizer import conf, ui
from tmorganizer.ui import categorylist, imglib

if TYPE_CHECKING:
    import types
    from collections.abc import Callable

    from tmorganizer.ui.mainwin import BaseFrame


# ============================================================================ #
# Dialog


class AllocFilterDialog(wx.Dialog):
    """Non-modal dialog to filter the students of the allocation list.

    ``updatefunc`` is called without arguments after each change, to apply it
    at once.
    """

    def __init__(
        self,
        parent: BaseFrame | wx.Frame,
        updatefunc: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            -1,
            _("Advanced filter"),
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        # Variables
        self.parent = parent

        self.updatefunc = updatefunc

        self.merge_data_buffers()

        #
        self.categorylist = categorylist.CategoryList(self, (200, 150))
        self.categorylist.set_item_state_images(
            [
                imglib.pos("box-empty"),
                imglib.pos("box-include"),
                imglib.pos("box-exclude"),
            ]
        )
        self.categorylist.Bind(
            categorylist.EVT_LIST_ITEM_STATE_IMG_CHANGED,
            self.item_state_img_changed,
        )

        bmp = self.get_logical_op_bmp(conf.opt["alist/sgroupsLogicOp"])
        self.btn_logic_op = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn_logic_op.SetToolTip(
            _("Toggle combination logic of student groups (Or|And)")
        )
        self.btn_logic_op.SetBitmap(bmp)
        self.btn_logic_op.Bind(wx.EVT_BUTTON, self.toggle_op_mode)

        bmp = self.get_student_scope_bmp(conf.opt["alist/studentScope"])
        self.btn_student_scope = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn_student_scope.SetToolTip(
            _("Toggle student scope (All|Intern|Extern)")
        )
        self.btn_student_scope.SetBitmap(bmp)
        self.btn_student_scope.Bind(wx.EVT_BUTTON, self.toggle_student_scope)

        bmp = self.get_gender_bmp(conf.opt["alist/gender"])
        self.btn_gender = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn_gender.SetToolTip(_("Toggle student gender (All|Male|Female)"))
        self.btn_gender.SetBitmap(bmp)
        self.btn_gender.Bind(wx.EVT_BUTTON, self.toggle_gender_mode)

        bmp = self.get_student_mode_bmp(conf.opt["alist/studentMode"])
        self.btn_student_mode = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn_student_mode.SetToolTip(_("Show passive students"))
        self.btn_student_mode.SetBitmap(bmp)
        self.btn_student_mode.Bind(wx.EVT_BUTTON, self.toggle_student_mode)

        bmp = imglib.bundle(r"clear")
        self.btn_reset = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.btn_reset.SetToolTip(_("Reset all"))
        self.btn_reset.SetBitmap(bmp)
        self.btn_reset.Bind(wx.EVT_BUTTON, self.reset_all)

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_CHAR_HOOK, self.keystroke_all)

        # Sizing
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(self.btn_logic_op, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer.Add(
            wx.StaticLine(self, style=wx.LI_VERTICAL), 0, wx.EXPAND | wx.ALL, 5
        )
        sizer.Add(
            self.btn_student_scope, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2
        )
        sizer.Add(self.btn_gender, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer.Add(
            self.btn_student_mode, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 20
        )
        sizer.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer.Add(self.btn_reset, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        sizer2 = wx.BoxSizer(wx.VERTICAL)
        sizer2.Add(
            self.categorylist, 1, wx.EXPAND | wx.RIGHT | wx.LEFT | wx.TOP, 5
        )
        sizer2.Add(sizer, 0, wx.EXPAND | wx.ALL, 5)

        self.SetEscapeId(wx.ID_NONE)
        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer2)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        self.update_list()

    # ========== #

    def keystroke_all(self, evt: wx.KeyEvent) -> None:
        """Close with Escape."""
        key = evt.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            evt.SetId(wx.ID_CANCEL)
            self.close_window(evt)
        evt.Skip()

    def item_state_img_changed(self, evt: types.SimpleNamespace) -> None:
        """Store a changed filter state; keep the "All" item in line."""
        active_item_id, active_state = evt.item_id, evt.state
        active_data = self.categorylist.get_data_from_index(active_item_id)

        if active_data.value == -1:
            self.set_item_state_img(active_data.category, state=active_state)
        elif active_data.typ in (0, 2):
            return

        cur_all_item_id = None
        for item_id, data in self.categorylist.iter_data():
            if data.typ != 1:
                continue
            elif data.value == -1:
                if active_data.category == data.category:
                    cur_all_item_id = item_id
                continue

            buf = self.get_category_buffer(data.category)
            state = self.categorylist.get_item_image_state(item_id)
            buf[data.value] = state

        # Ensure the 'All' item state matches to the others
        if active_data.value != -1 and cur_all_item_id is not None:
            buf = self.get_category_buffer(active_data.category)
            state = self.get_combined_state(buf)
            self.categorylist.set_item_image_state(cur_all_item_id, state)
            self.categorylist.Refresh()

        self.update_allocation_list()

    def toggle_op_mode(self, evt: wx.CommandEvent | None) -> None:
        """Switch the group logic: or, and."""
        state = conf.opt["alist/sgroupsLogicOp"] + 1
        if state == 2:
            state = 0
        conf.opt["alist/sgroupsLogicOp"] = state
        bmp = self.get_logical_op_bmp(state)
        self.btn_logic_op.SetBitmap(bmp)
        self.update_allocation_list()

    def toggle_student_scope(self, evt: wx.CommandEvent | None) -> None:
        """Switch the scope: all, intern, extern students."""
        state = conf.opt["alist/studentScope"] + 1
        if state == 3:
            state = 0
        conf.opt["alist/studentScope"] = state
        bmp = self.get_student_scope_bmp(state)
        self.btn_student_scope.SetBitmap(bmp)
        self.update_allocation_list()

    def toggle_gender_mode(self, evt: wx.CommandEvent | None) -> None:
        """Switch the gender: all, male, female."""
        state = conf.opt["alist/gender"] + 1
        if state == 3:
            state = 0
        conf.opt["alist/gender"] = state
        bmp = self.get_gender_bmp(state)
        self.btn_gender.SetBitmap(bmp)
        self.update_allocation_list()

    def toggle_student_mode(self, evt: wx.CommandEvent | None) -> None:
        """Toggle showing passive students."""
        state = conf.opt["alist/studentMode"] + 1
        if state == 2:
            state = 0
        conf.opt["alist/studentMode"] = state
        bmp = self.get_student_mode_bmp(state)
        self.btn_student_mode.SetBitmap(bmp)
        self.update_allocation_list()

    def reset_all(self, evt: wx.CommandEvent | None) -> None:
        """Reset all filters."""
        state = conf.opt["alist/sgroupsLogicOp"] = 0
        bmp = self.get_logical_op_bmp(state)
        self.btn_logic_op.SetBitmap(bmp)

        state = conf.opt["alist/studentScope"] = 0
        bmp = self.get_student_scope_bmp(state)
        self.btn_student_scope.SetBitmap(bmp)

        state = conf.opt["alist/gender"] = 0
        bmp = self.get_gender_bmp(state)
        self.btn_gender.SetBitmap(bmp)

        state = conf.opt["alist/studentMode"] = 0
        bmp = self.get_student_mode_bmp(state)
        self.btn_student_mode.SetBitmap(bmp)

        state = 0
        self.set_item_state_img(0, 1, 2, state=state)
        for category in range(3):
            buf = self.get_category_buffer(category)
            for value in buf:
                buf[value] = state

        self.update_allocation_list()

    def close_window(self, evt: wx.Event) -> None:
        """Save the size and close."""
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent and self.IsModal():
            self.EndModal(evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def merge_data_buffers(self) -> None:
        """Align the stored filter states with the project's categories."""
        categories = conf.get_active_project().properties["categories"]
        for last, active in [
            [conf.opt["alist/sgroupsSel"], categories.get_active_sgroups()],
            [conf.opt["alist/atypesSel"], categories.get_active_atypes()],
            [conf.opt["alist/asstypesSel"], categories.get_active_asstypes()],
        ]:
            last_copy = last.copy()
            active_list = [0, *active]  # add zero value!
            if list(last) != active_list:
                last.clear()
                last.update((g, last_copy.get(g, 0)) for g in active_list)

    def update_list(self) -> None:
        """Fill the list with the categories and their filter states."""
        datalist = []  # a list of instances CategoryData
        item_id_states = []

        connector = f" {conf.SYM_FILTER} "
        sections = [
            # Category, title
            (0, _("Name") + connector + _("Student group")),
            (1, _("Next allocation") + connector + _("Assignment type")),
            (2, _("Next allocation") + connector + _("Assistant type")),
        ]

        for category, title in sections:
            buf = self.get_category_buffer(category)

            data = categorylist.CategoryData(category, 0, title)
            datalist.append(data)

            data = categorylist.CategoryData(category, 1, -1)
            state = self.get_combined_state(buf)
            datalist.append(data)
            item_id_states.append((len(datalist) - 1, state))

            for value, state in buf.items():
                data = categorylist.CategoryData(category, 1, value)
                datalist.append(data)
                item_id_states.append((len(datalist) - 1, state))

            if category < 2:
                data = categorylist.CategoryData(category, 2, "")
                datalist.append(data)

        self.categorylist.update_list(datalist)
        for item_id, state in item_id_states:
            self.categorylist.set_item_image_state(item_id, state)
        self.categorylist.SetFocus()

    def set_item_state_img(self, *categories: int, state: int = 0) -> None:
        """Set the filter state of all values in ``categories``."""
        for item_id, data in self.categorylist.iter_data():
            if data.category in categories and data.typ == 1:
                self.categorylist.set_item_image_state(item_id, state)
        self.categorylist.Refresh()

    # ========== #

    def get_category_buffer(self, category: int) -> dict[int | str, int]:
        """Return the stored filter states of ``category``."""
        if category == 0:
            return conf.opt["alist/sgroupsSel"]
        elif category == 1:
            return conf.opt["alist/atypesSel"]
        else:
            return conf.opt["alist/asstypesSel"]

    def get_combined_state(self, buf: dict[int | str, int]) -> int:
        """Return the common state of ``buf``, or 0 if they differ."""
        state = set(buf.values())
        if len(state) == 1:
            return state.pop()
        return 0

    def get_logical_op_bmp(self, state: int) -> wx.BitmapBundle:
        if state == 1:
            return imglib.bundle(r"logical-and")
        else:
            return imglib.bundle(r"logical-or")

    def get_student_scope_bmp(self, state: int) -> wx.BitmapBundle:
        if state == 1:
            return imglib.bundle(r"intern")
        elif state == 2:
            return imglib.bundle(r"extern")
        else:
            return imglib.bundle(r"global")

    def get_gender_bmp(self, state: int) -> wx.BitmapBundle:
        if state == 1:
            return imglib.bundle(r"student-male")
        elif state == 2:
            return imglib.bundle(r"student-female")
        else:
            return imglib.bundle(r"group-male_female")

    def get_student_mode_bmp(self, state: int) -> wx.BitmapBundle:
        if state == 1:
            return imglib.bundle(r"show-hidden")
        else:
            return imglib.bundle(r"show-hidden", True)

    def update_allocation_list(self) -> None:
        """Apply the filters by calling the update function."""
        if self.updatefunc:
            self.updatefunc()
