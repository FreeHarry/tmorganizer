"""A dialog to choose the study of an assignment."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu
from wx.adv import BitmapComboBox

from tmorganizer import conf, ui
from tmorganizer.core import units
from tmorganizer.ui import baselist, imglib
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.dialogs.allocdlg import AllocDialog
    from tmorganizer.ui.dialogs.nodeeditdlg import Description

COLUMNS = (
    baselist.Column(
        _("Study"),
        -1,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d.node.get_study_str(mode=3),
        sorter=lambda d: d.get_sort_key(),
        image=imglib.pos(r"study"),
    ),
    baselist.Column(
        _("Counter"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(d.number or ""),
        sorter=lambda d: d.number,
    ),
    baselist.Column(
        _("Last date"),
        45,
        wx.LIST_FORMAT_RIGHT,
        getter=lambda d: ubase.uts(d.dt, conf.DATE_FORM_STD),
        sorter=lambda d: d.dt or conf.EPOCHE_DATE,
    ),
)

# ============================================================================ #
# Study list and dialog


class StudyData:
    """One study with the student's count and last node of it."""

    def __init__(
        self,
        node: units.JNode,
        number: int = 0,
        student: units.Student | None = None,
    ) -> None:
        self.node = node
        self.number = number
        self.student = student

        self.dt = self.node.get_dt(default=None)

    # ========== #

    def get_sort_key(self) -> float:
        """Return the study number; others sort last."""
        study = self.node.study
        return study if isinstance(study, int) else float("inf")


class StudyList(baselist.BaseList[StudyData]):
    """List of studies; studies planned in the future are marked."""

    def __init__(self, parent: wx.StaticBox) -> None:
        super().__init__(
            parent, COLUMNS, size=dlu(parent, (215, 85)), style=wx.LC_SINGLE_SEL
        )

        self.set_auto_resize_columns(0)
        self.set_sort_state(0, reverse=False)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Overwrite the original wx method."""
        return imglib.pos(r"study")

    @override
    def OnGetItemAttr(self, item: int) -> wx.ItemAttr | None:
        """Overwrite the original wx method."""
        data = self.get_data_from_index(item)
        if data.dt and data.dt > datetime.datetime.today():
            color = conf.FG_COLOR_FUTURE
        else:
            color = conf.FG_COLOR_DEFAULT
        return self.get_item_attr(item, fgcolor=color)


class StudyEditDialog(wx.Dialog):
    """Dialog to choose study source, study and point for a student."""

    def __init__(
        self,
        parent: AllocDialog | Description,
        student: units.Student,
        node: units.JNode,
    ) -> None:
        super().__init__(
            parent,
            -1,
            "",
            (-1, -1),
            (450, 400),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.SetTitle(
            _("Edit study for {name}").format(name=student.get_name_str())
        )

        self.parent = parent
        self.student = student
        self.node = node

        stbox1 = wx.StaticBox(self, -1, _("Study source"))
        self.cmb1 = BitmapComboBox(stbox1, -1, "", style=wx.CB_READONLY)
        self.cmb1.Bind(wx.EVT_COMBOBOX, self.combo_box1)
        self.fill_combo_box1()

        stbox2 = wx.StaticBox(self, -1, _("Studies"))
        self.studylist = StudyList(stbox2)
        self.studylist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.commit)

        self.st1 = wx.StaticText(stbox2, -1, _("Point:"))
        self.tc1 = wx.TextCtrl(
            stbox2,
            -1,
            str(self.node.study_point or ""),
            size=dlu(self, (25, -1)),
            style=wx.TE_RICH2,
        )

        bmp = imglib.bundle(r"unselect")
        self.btn_del1 = wx.Button(stbox2, -1, style=wx.BU_EXACTFIT)
        self.btn_del1.SetToolTip(_("Remove selection"))
        self.btn_del1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.clear_study, self.btn_del1)

        # Ok and cancel buttons
        self.btn_ok = wx.Button(self, wx.ID_OK, _("Ok"))
        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # Another events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.commit, self.btn_ok)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)

        # Sizing
        sizer = wx.StaticBoxSizer(stbox1, wx.HORIZONTAL)
        sizer.Add(self.cmb1, 1, wx.EXPAND | wx.RIGHT, 2)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 2)
        sizer2.Add(self.tc1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)
        sizer2.Add(wx.Size(20, -1), 1, wx.EXPAND, 0)
        sizer2.Add(self.btn_del1, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 0)

        sizer3 = wx.StaticBoxSizer(stbox2, wx.VERTICAL)
        sizer3.Add(self.studylist, 1, wx.EXPAND | wx.ALL, 0)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.TOP, 2)

        sizer4 = wx.BoxSizer(wx.HORIZONTAL)
        sizer4.Add(self.btn_ok, 1, wx.EXPAND | wx.ALL, 5)
        sizer4.Add(self.btn_close, 1, wx.EXPAND | wx.ALL, 5)

        sizer5 = wx.BoxSizer(wx.VERTICAL)
        sizer5.Add(sizer, 0, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(sizer3, 1, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.ALL, 2)
        sizer5.Add(sizer4, 0, wx.ALIGN_RIGHT | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer5)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        self.update_list([self.node.get_study_str(mode=3)])

    # ========== #

    def combo_box1(self, evt: wx.CommandEvent) -> None:
        """Show the studies of the chosen source."""
        self.update_list()
        evt.Skip()

    def clear_study(self, evt: wx.CommandEvent) -> None:
        """Unselect the study."""
        self.studylist.select_all(False)

    def commit(self, evt: wx.CommandEvent) -> None:
        self.close_window(evt, wx.ID_OK)

    def close_window(self, evt: wx.Event, returnid: int | None = None) -> None:
        conf.opt["dimensions"].save_dim(self)

        if self.parent:
            self.EndModal(returnid or evt.GetId())
        else:
            self.Destroy()

    # ========== #

    def fill_combo_box1(self) -> None:
        """Fill the source box and select the node's or the active source."""
        bmp = imglib.bundle(r"study-src")
        self.cmb1.Freeze()
        self.cmb1.Clear()

        study_sources = conf.STUDY_SOURCES_LIST
        for study_src in study_sources:
            self.cmb1.Append(conf.STUDY_SOURCES[study_src][1], bmp)
        if self.node.study_src == conf.JOKER:
            study_sources = [*study_sources, conf.JOKER]
            self.cmb1.Append(conf.JOKER, bmp)

        if self.node.study_src in study_sources:
            selindex = study_sources.index(self.node.study_src)
        else:
            try:
                selindex = study_sources.index(conf.opt["props/activeStudySrc"])
            except ValueError:
                selindex = 0

        self.cmb1.SetSelection(selindex)
        self.cmb1.Thaw()

    def update_list(self, selnames: list[str] | None = None) -> None:
        """Fill the list with the studies and the student's history.

        Without ``selnames``, the current selection is kept.
        """
        if selnames is None:
            selnames = []
        study_src = self.get_selected_study_source()
        studies = []
        if study_src in conf.STUDY_SOURCES:
            studies = conf.STUDY_SOURCES[study_src][0]
        if self.node.study == conf.JOKER:
            studies = [*studies, conf.JOKER]

        # Get all dts to studies from student; exclude current node!
        meetings = conf.get_active_project().meetings
        nodes2studies = meetings.get_nodes2studies(
            self.student.name, True, [self.node]
        )

        datalist = []  # a list of instances StudyData
        for study in studies:
            study_id = (study_src, study, 0)
            # When collecting last dates, we ignore the study point.
            nodes = nodes2studies.get(study_id[:2], [])
            if nodes:
                lastnode = max(nodes)
                data = StudyData(lastnode, len(nodes), self.student)
            else:
                temp_node = units.JNode()
                temp_node.set_study_id(study_id)
                data = StudyData(temp_node, 0, self.student)
            datalist.append(data)

        selnames = selnames or self.studylist.get_selections_names()
        self.studylist.update_list(datalist)
        self.studylist.select_names(*selnames)
        self.studylist.ensure_selection_visible()
        self.studylist.SetFocus()

    # ========== #

    def get_selected_study_id(self) -> tuple[str, int | str, int | str]:
        """Return (source, study, point); all empty without a study."""
        study_src = self.get_selected_study_source()
        study = self.get_selected_study()
        study_point = self.get_selected_study_point()
        if not (study_src and study):
            study_src, study, study_point = "", 0, 0
        return (study_src, study, study_point)

    def get_selected_study_source(self) -> str:
        """Return the chosen source, or :data:`conf.JOKER` for mixed ones."""
        study_sources = conf.STUDY_SOURCES_LIST
        try:
            study_src = study_sources[self.cmb1.GetSelection()]
        except IndexError:
            study_src = conf.JOKER
        return study_src

    def get_selected_study(self) -> int | str:
        """Return the chosen study number, the joker, or 0."""
        if not self.studylist.GetItemCount():
            return self.node.study
        data = self.studylist.get_selection_data()
        return data.node.study if data else 0

    def get_selected_study_point(self) -> int | str:
        """Return the entered point; 0 if invalid."""
        try:
            study_point = self.tc1.GetValue().strip()
            if study_point == conf.JOKER:
                return study_point
            study_point = int(study_point or 0)
        except ValueError:
            study_point = 0
        return study_point
