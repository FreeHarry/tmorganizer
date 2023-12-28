#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Shows a dialog that allows filtering the student objects inside the
allocation panel.
"""

import wx

from tmorganizer import conf, imglib
from tmorganizer.ui import categorylist


class AllocFilterDialog(wx.Dialog):
    def __init__(self, parent, updatefunc=None):
        super().__init__(
            parent, -1, _("Advanced filter"), (-1, -1), (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        # Variables
        self.parent = parent

        # A given funtion, taking no args. It will be called on each change
        # inside this popup window. It is used to apply changes at once.
        self.updatefunc = updatefunc

        # Merge and tidy up the data buffers before using it.
        # Ensure the user settings machting the project settings.
        self.MergeDataBuffers()

        #
        self.categorylist = categorylist.CategoryList(self, (200, 150))
        self.categorylist.SetItemStateImages(
            [imglib.pos("box-empty"), imglib.pos("box-include"),
            imglib.pos("box-exclude")])
        self.categorylist.Bind(categorylist.EVT_LIST_ITEM_STATE_IMG_CHANGED,
                               self.OnItemStateImgChanged)

        bmp = self.GetLogicalOpBmp(conf.opt["alist/sgroupsLogicOp"])
        self.but_logic_op = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_logic_op.SetToolTip(
            _("Toggle combination logic of student groups (Or|And)"))
        self.but_logic_op.SetBitmap(bmp)
        self.but_logic_op.Bind(wx.EVT_BUTTON, self.OnToggleOpMode)

        bmp = self.GetGenderBmp(conf.opt["alist/gender"])
        self.but_gender = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_gender.SetToolTip(
            _("Toggle student gender filter (All|Male|Female)"))
        self.but_gender.SetBitmap(bmp)
        self.but_gender.Bind(wx.EVT_BUTTON, self.OnToggleGenderMode)

        bmp = self.GetStudentModeBmp(conf.opt["alist/studentMode"])
        self.but_student_mode = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_student_mode.SetToolTip(
            _("Show/hide passive students"))
        self.but_student_mode.SetBitmap(bmp)
        self.but_student_mode.Bind(wx.EVT_BUTTON, self.OnToggleStudentMode)

        bmp = imglib.bmp(r"clear")
        self.but_reset = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but_reset.SetToolTip(_("Reset all"))
        self.but_reset.SetBitmap(bmp)
        self.but_reset.Bind(wx.EVT_BUTTON, self.ResetAll)

        # Other events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyAll)

        # Sizer
        self.Box10 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box10.Add(self.but_logic_op, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box10.Add(self.but_gender, 0,
                       wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        self.Box10.Add(self.but_student_mode, 0,
                       wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 20)
        self.Box10.Add(wx.Size(-1, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        self.Box10.Add(self.but_reset, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 0)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.categorylist, 1, wx.EXPAND | wx.RIGHT | wx.LEFT | wx.TOP, 5)
        self.BoxAll.Add(self.Box10, 0, wx.EXPAND | wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # Set last dimension
        conf.opt["dimensions"].load_dim(self)

        self.UpdateList()

    #==========#

    def OnKeyAll(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            event.SetId(wx.ID_CANCEL)
            self.OnClose(event)
        event.Skip()

    def OnItemStateImgChanged(self, event):
        active_item_id, active_state = event.item_id, event.state
        active_data = self.categorylist.GetDataFromIndex(active_item_id)

        if active_data.value == -1:
            self.SetItemStateImg(active_data.category, state=active_state)
        elif active_data.typ in (0, 2):
            return

        cur_all_item_id = None
        for item_id, data in self.categorylist.IterData():
            if data.typ != 1:
                continue
            elif data.value == -1:
                if active_data.category == data.category:
                    cur_all_item_id = item_id
                continue

            # Update the buffers to the current values
            buf = self.GetCategoryBuffer(data.category)
            state = self.categorylist.GetItemImageState(item_id)
            buf[data.value] = state

        # Ensure the 'All' item state matches to the others
        if active_data.value != -1:
            buf = self.GetCategoryBuffer(active_data.category)
            state = self.GetCombinedState(buf)
            self.categorylist.SetItemImageState(cur_all_item_id, state)
            self.categorylist.Refresh()

        self.UpdateAllocationList()

    #==========#

    def MergeDataBuffers(self):
        categories = conf.p.properties["categories"]
        for last, active in [
            [conf.opt["alist/sgroupsSel"], categories.get_active_sgroups()],
            [conf.opt["alist/atypesSel"], categories.get_active_atypes()],
            [conf.opt["alist/asstypesSel"], categories.get_active_asstypes()],
            ]:
            last_copy = last.copy()
            active_list = [0] + list(active)  # add zero value!
            if list(last) != active_list:
                last.clear()
                last.update((g, last_copy.get(g, 0)) for g in active_list)

    def UpdateList(self):
        datalist = []  # a list of instances CategoryData
        item_id_states = []

        connector = " {} ".format(conf.SYM_FILTER)
        sections = [
            # Category, title
            [0, _("Name") + connector + _("Student group")],
            [1, _("Next allocation") + connector + _("Assignment type")],
            [2, _("Next allocation") + connector + _("Assistant type")],
        ]

        # Build data lines
        for category, title in sections:
            buf = self.GetCategoryBuffer(category)

            # Add title line
            data = categorylist.CategoryData(category, 0, title)
            datalist.append(data)

            # Add 'All' line
            data = categorylist.CategoryData(category, 1, -1)
            state = self.GetCombinedState(buf)
            datalist.append(data)
            item_id_states.append((len(datalist)-1, state))

            # Add value lines
            for value, state in buf.items():
                data = categorylist.CategoryData(category, 1, value)
                datalist.append(data)
                item_id_states.append((len(datalist)-1, state))

            # Add empty line
            data = categorylist.CategoryData(category, 2, "")
            datalist.append(data)

        # Build the list
        self.categorylist.UpdateList(datalist)
        for item_id, state in item_id_states:
            self.categorylist.SetItemImageState(item_id, state)
        self.categorylist.SetFocus()

    def SetItemStateImg(self, *categories, state=0):
        for item_id, data in self.categorylist.IterData():
            if data.category in categories:
                if data.typ == 1:
                    self.categorylist.SetItemImageState(item_id, state)
        self.categorylist.Refresh()

    #==========#

    def GetCategoryBuffer(self, category):
        if category == 0:
            return conf.opt["alist/sgroupsSel"]
        elif category == 1:
            return conf.opt["alist/atypesSel"]
        else:
            return conf.opt["alist/asstypesSel"]

    def GetCombinedState(self, buf):
        state = set(v for v in buf.values())
        if len(state) == 1:
            return state.pop()
        return 0

    def GetLogicalOpBmp(self, state):
        if state == 1:
            return imglib.bmp(r"logical-and")
        else:
            return imglib.bmp(r"logical-or")

    def GetGenderBmp(self, state):
        if state == 1:
            return imglib.bmp(r"student-male")
        elif state == 2:
            return imglib.bmp(r"student-female")
        else:
            return imglib.bmp(r"group-male_female")

    def GetStudentModeBmp(self, state):
        if state == 1:
            return imglib.bmp(r"show-hidden")
        else:
            return imglib.bmp(r"show-hidden", True)

     #==========#

    def OnToggleOpMode(self, event):
        state = conf.opt["alist/sgroupsLogicOp"] + 1
        if state == 2:
            state = 0
        conf.opt["alist/sgroupsLogicOp"] = state
        bmp = self.GetLogicalOpBmp(state)
        self.but_logic_op.SetBitmap(bmp)
        self.UpdateAllocationList()
        event.Skip()

    def OnToggleGenderMode(self, event):
        state = conf.opt["alist/gender"] + 1
        if state == 3:
            state = 0
        conf.opt["alist/gender"] = state
        bmp = self.GetGenderBmp(state)
        self.but_gender.SetBitmap(bmp)
        self.UpdateAllocationList()
        event.Skip()

    def OnToggleStudentMode(self, event):
        state = conf.opt["alist/studentMode"] + 1
        if state == 2:
            state = 0
        conf.opt["alist/studentMode"] = state
        bmp = self.GetStudentModeBmp(state)
        self.but_student_mode.SetBitmap(bmp)
        self.UpdateAllocationList()
        event.Skip()

    def ResetAll(self, event):
        state = conf.opt["alist/sgroupsLogicOp"] = 0
        bmp = self.GetLogicalOpBmp(state)
        self.but_logic_op.SetBitmap(bmp)

        state = conf.opt["alist/gender"] = 0
        bmp = self.GetGenderBmp(state)
        self.but_gender.SetBitmap(bmp)

        state = conf.opt["alist/studentMode"] = 0
        bmp = self.GetStudentModeBmp(state)
        self.but_student_mode.SetBitmap(bmp)

        state = 0
        self.SetItemStateImg(0, 1, 2, state=state)
        for category in range(3):
            buf = self.GetCategoryBuffer(category)
            for value in buf:
                buf[value] = state

        self.UpdateAllocationList()
        event.Skip()

    def UpdateAllocationList(self):
        if self.updatefunc:
            self.updatefunc()

    #==========#

    def OnClose(self, event):
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent and self.IsModal():
            self.EndModal(event.GetId())
        else:
            self.Destroy()
