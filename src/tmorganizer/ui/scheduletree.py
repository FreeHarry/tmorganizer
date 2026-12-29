"""The schedule tree of the meetings."""

from __future__ import annotations

import datetime
import logging
from typing import TYPE_CHECKING, cast, override

import ablib.etc
import wx
import wx.dataview

from tmorganizer import conf
from tmorganizer.core import agents, units
from tmorganizer.ui import basetree, dragging
from tmorganizer.ui.dialogs import allocdlg, checkdlg, conflictdlg

if TYPE_CHECKING:
    from collections.abc import Iterable

    from tmorganizer.ui.allocationlist import AllocationList
    from tmorganizer.ui.mainwin import BaseFrame
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel

logger = logging.getLogger(__name__)

COLUMNS = (
    basetree.Column(
        _("Title"),
        210,
        wx.ALIGN_LEFT,
        getter=lambda d: d.get_trimmed_title(1),
    ),
    basetree.Column(
        _("Scheme"),
        50,
        wx.ALIGN_LEFT,
        getter=lambda d: d.scheme,
    ),
    basetree.Column(
        _("Length"),
        40,
        wx.ALIGN_CENTER,
        getter=lambda d: d.get_minutes_str(),
    ),
    basetree.Column(
        _("Type"),
        40,
        wx.ALIGN_CENTER,
        getter=lambda d: d.get_type_str(),
    ),
    basetree.Column(
        _("Student"),
        60,
        wx.ALIGN_CENTER,
        getter=lambda d: d.get_name_str(),
    ),
    basetree.Column(
        _("Assistants"),
        60,
        wx.ALIGN_CENTER,
        getter=lambda d: d.get_assistants_str_full(),
    ),
    basetree.Column(
        _("Study no."),
        40,
        wx.ALIGN_CENTER,
        getter=lambda d: (
            (isinstance(d, units.JNode) and d.get_study_str(mode=1)) or ""
        ),
        bmp_name="study",
    ),
    basetree.Column(
        _("Notified at"),
        50,
        wx.ALIGN_CENTER,
        getter=lambda d: d.is_notified_str(),
    ),
    basetree.Column(
        _("Comment"),
        50,
        wx.ALIGN_LEFT,
        getter=lambda d: d.comment,
        bmp_name="comment",
    ),
)

# The interval to watch the mouse at dragging inside the tree (ms)
MOUSE_DRAG_INTERVAL = 30

# ============================================================================ #
# Data model


def build_levels(nodes: Iterable[units.Node]) -> basetree.Level:
    """Return the root level of a tree of ``nodes`` and their descendants."""

    def fill_levels(
        level: basetree.Level, datalist: Iterable[units.Node]
    ) -> None:
        for node in datalist:
            name = ""  # always empty on schedule tree!
            if isinstance(node, (units.MNode, units.FNode)):
                container = True
            elif isinstance(node, units.JNode):
                container = False
                if node.children:
                    container = True
            else:
                raise TypeError("Wrong type of data!")

            sublevel = basetree.Level(
                level.pos + 1, name, node, level, container
            )
            level.add_child(sublevel)

            fill_levels(sublevel, node.children)

    root = basetree.Level(0, container=True)
    fill_levels(root, nodes)
    return root


class NodeDVModel(basetree.BaseDVModel):
    """Data model of nodes, coloured by their state."""

    @override
    def GetAttr(
        self,
        item: wx.dataview.DataViewItem,
        col: int,
        attr: wx.dataview.DataViewItemAttr,
    ) -> bool:
        """Override the original wx method."""
        level = self.item_to_level(item)
        color = level.get_data().get_fgcolor()
        attr.SetColour(color)
        if isinstance(level.data, units.MNode):
            attr.SetBackgroundColour(conf.BG_COLOR_MEETING)
            attr.SetBold(True)
        return True


class ScheduleDVModel(NodeDVModel):
    """Data model of the meetings; toggle columns edit the nodes."""

    def __init__(
        self,
        data: basetree.Level,
        columns: tuple[basetree.Column, ...],
        mainwin: BaseFrame,
    ) -> None:
        super().__init__(data, columns)
        self.mainwin = mainwin  # mainwin; must be instance of mainwin.BaseFrame

    # ========== #

    @override
    def IsEnabled(self, item: wx.dataview.DataViewItem, col: int) -> bool:
        """Override the original wx method."""
        level = self.item_to_level(item)
        coldata = self.columns[col]
        if coldata.typ == "bool":
            return not level.is_container()
        return True

    @override
    def SetValue(
        self, variant: object, item: wx.dataview.DataViewItem, col: int
    ) -> bool:
        """Override the original wx method."""
        level = self.item_to_level(item)
        if not level.is_container():
            coldata = self.columns[col]
            if coldata.typ == "bool" and coldata.setter is not None:
                coldata.setter(level.get_data(), bool(variant))
                self.mainwin.update_main_view(tree=False, alist=False)
                self.mainwin.set_modify(True)
                return True
        return False


# ============================================================================ #
# Tree


class ScheduleTree(basetree.BaseTree):
    """Tree of the meetings with drag and drop of students and nodes."""

    def __init__(self, parent: SchedulePanel, mainwin: BaseFrame) -> None:
        super().__init__(parent)

        self.parent = parent
        self.mainwin = mainwin
        self.dragwin: dragging.DragWindow | None = None
        self.drag_dvmodel: basetree.BaseDVModel | None = None
        # Last point, result and tick of a mouse drag
        self.mouse_drag_state: tuple[wx.Point | None, int, int] = (
            None,
            wx.DragMove,
            0,
        )

        self.create_columns(COLUMNS)
        self.update_dvmodel(
            ScheduleDVModel(basetree.Level(), COLUMNS, self.mainwin)
        )

        self.droptarget = dragging.TreeDropTarget(self)
        self.SetDropTarget(self.droptarget)

        self.Bind(wx.dataview.EVT_DATAVIEW_ITEM_BEGIN_DRAG, self.begin_drag)
        if "gtk3" in wx.PlatformInfo:
            # GTK reports the beginning of a drag only for a drag source
            self.EnableDragSource(dragging.DATA_FORMAT)
        self.Bind(dragging.EVT_DRAG_OVER, self.drag_over)
        self.Bind(dragging.EVT_DROP, self.drop)

    # ========== #

    def __get_dragwin(self) -> dragging.DragWindow:
        """Return the drag window.

        Raise :exc:`RuntimeError` if there is no drag.
        """
        if self.dragwin is None:
            raise RuntimeError("No dragging in progress.")
        return self.dragwin

    # ========== #

    def begin_drag(self, evt: wx.dataview.DataViewEvent | wx.ListEvent) -> None:
        """Start dragging from the tree or the allocation list."""
        if self.is_dragging():
            return
        srcwin = cast("AllocationList | ScheduleTree", evt.GetEventObject())
        # The tree sends tree events, the allocation list list events.
        item: int | wx.dataview.DataViewItem
        if srcwin == self:
            item = cast("wx.dataview.DataViewEvent", evt).GetItem()
        else:
            item = cast("wx.ListEvent", evt).GetIndex()
        if "gtk3" in wx.PlatformInfo:
            # GTK drags tree rows with its own image and shows own drag
            # cursors. So the mouse is watched instead.
            self.start_mouse_drag(srcwin, item)
        else:
            self.start_drag(srcwin, item)

    def drag_over(self, evt: dragging.DragAndDropEvent) -> None:
        """Validate the position and show the drop state."""
        self.validate_drag_over(evt)
        self.__get_dragwin().set_allowed(evt.is_allowed())

    def validate_drag_over(self, evt: dragging.DragAndDropEvent) -> None:
        """Update the views while dragging and veto, if dropping is invalid."""
        dragwin = self.__get_dragwin()
        item = evt.get_item()
        point = evt.get_point()
        from_outside = evt.from_outside
        srcwin = cast("wx.Window", evt.GetEventObject())

        # Get the pointer position relative to the source window of the drag
        spos = srcwin.GetScreenPosition()
        dpos = dragwin.srcwin.GetScreenPosition()
        cpoint = wx.Point(point.x + spos.x - dpos.x, point.y + spos.y - dpos.y)

        dragwin.move_to_pointer(cpoint)
        if (
            from_outside
            or not isinstance(item, wx.dataview.DataViewItem)
            or not item.IsOk()
        ):
            if from_outside:
                # Refresh the info panels by the name in allocation list
                sel = self.mainwin.allocationlist.get_selections()
                if self.mainwin.globsel.get("alist") != sel:
                    self.mainwin.globsel = {"alist": sel}
                    self.mainwin.update_main_view(tree=False, alist=False)
            evt.veto()
            return

        # Highlight item and ensure it is expanded
        if self.is_container(item) and not self.IsExpanded(item):
            level = self.item_to_level(item)
            if not level.get_data().is_blocked():
                self.expand_all(item)
        if not self.IsSelected(item):
            self.select_single(item, raise_event=False)

        # Refresh the info panels by the name in schedule tree
        sel = self.get_selected_levels_data()
        if self.mainwin.globsel.get("tree") != sel:
            self.mainwin.globsel = {"tree": sel}
            self.mainwin.update_main_view(tree=False, alist=False)

        # Scroll up or down, if it's necessary
        _w, h = self.GetSize()
        if point.y < 30:
            self.ScrollLines(-1)
        elif point.y > h - 30:
            self.ScrollLines(1)

        # Validate drag data and allow moving
        level = self.item_to_level(item)
        allocator = agents.get_allocator(level.get_data())
        if not self.is_valid_drop_data(allocator):
            evt.veto()

    def drop(self, evt: dragging.DragAndDropEvent) -> None:
        """Allocate a dragged student, or offer swapping a dragged node."""
        dragwin = self.__get_dragwin()
        dragwin.Hide()

        item = evt.get_item()
        point = evt.get_point()
        if not isinstance(item, wx.dataview.DataViewItem):
            return  # only drops on the tree
        level = self.item_to_level(item)

        allocator = agents.get_allocator(level.get_data())
        if dragwin.from_outside:
            self.apply_drop_data(allocator, item)
        else:
            self.drop_popup_menu(point, allocator, item)

    # ========== #

    # @ablib.etc.timeit_decorator
    def update_tree(self, meetings: Iterable[units.MNode]) -> None:
        """Rebuild the tree from ``meetings`` and fold it by the options."""
        lev0 = build_levels(meetings)

        # Recharge tree
        # self.dvmodel.recharge(lev0)
        self.update_dvmodel(ScheduleDVModel(lev0, COLUMNS, self.mainwin))

        # Smart tree expanding (depending on the folding options)
        self.smart_expand()

    def smart_expand(self) -> None:
        """Expand all meetings, except expired or blocked ones if set."""
        collaps_dt = datetime.datetime.today() - datetime.timedelta(
            conf.opt["display/foldExpiredMtg"][1]
        )
        for item, level in self.iter_children():
            self.expand_all(item)  # first expand all!
            meeting = level.get_data()
            if (
                conf.opt["display/foldExpiredMtg"][0]
                and meeting.get_dt() < collaps_dt
            ) or (conf.opt["display/foldBlckMtg"] and meeting.is_blocked()):
                self.Collapse(item)  # collapse again

    # ========== #

    def is_dragging(self) -> bool:
        return bool(self.dragwin)

    def prepare_drag(
        self,
        srcwin: AllocationList | ScheduleTree,
        item: int | wx.dataview.DataViewItem,
    ) -> bool:
        """Create the drag window.

        Return `False` if there is nothing to drag.
        """
        if not wx.GetMouseState().LeftIsDown():
            return False  # already released
        # Tree items come from the tree, indices from the allocation list.
        if isinstance(item, wx.dataview.DataViewItem):
            level = self.item_to_level(item)
            allocator = agents.get_allocator(level.get_data())
            if allocator.n.is_empty():
                return False
        else:
            alist = cast("AllocationList", srcwin)
            if not 0 <= item < len(alist.data_agents):
                return False  # the list was updated meanwhile
            allocator = alist.get_data_from_index(item)

        self.SetFocus()
        self.UnselectAll()
        self.dragwin = dragging.DragWindow(
            srcwin, allocator, item, self.droptarget
        )
        return True

    def start_drag(
        self,
        srcwin: AllocationList | ScheduleTree,
        item: int | wx.dataview.DataViewItem,
    ) -> None:
        """Start a drag and drop operation of the item of the source window."""
        if self.prepare_drag(srcwin, item):
            dragsrc = dragging.TreeDropSource(srcwin)
            dragsrc.DoDragDrop(flags=wx.Drag_AllowMove)
            self.end_drag()

    def start_mouse_drag(
        self,
        srcwin: AllocationList | ScheduleTree,
        item: int | wx.dataview.DataViewItem,
    ) -> None:
        """Start dragging the item of the source window; watch the mouse."""
        if self.prepare_drag(srcwin, item):
            self.drag_dvmodel = self.dvmodel
            self.mouse_drag_state = (None, wx.DragMove, 0)
            wx.CallLater(MOUSE_DRAG_INTERVAL, self.watch_mouse_drag)

    def watch_mouse_drag(self) -> None:
        """Pass the mouse state to the drop target, like a drag and drop."""
        if not self or not self.dragwin:
            return
        if (
            wx.GetKeyState(wx.WXK_ESCAPE)
            or self.dvmodel is not self.drag_dvmodel
        ):
            # Cancelled, or the tree was updated and its items are invalid
            self.end_drag()
            return
        state = wx.GetMouseState()
        pos = state.GetPosition()
        target = self.get_drop_target_window(pos)
        lastpos, result, tick = self.mouse_drag_state
        if state.LeftIsDown():
            # Update if moved, else from time to time (e.g. for scrolling)
            if pos != lastpos or not tick % 5:
                result = wx.DragNone
                if target:
                    point = target.ScreenToClient(pos)
                    flag = wx.DragCopy if state.ControlDown() else wx.DragMove
                    droptarget = target.GetDropTarget()
                    result = droptarget.OnDragOver(point.x, point.y, flag)
                self.dragwin.set_allowed(result != wx.DragNone)
            self.mouse_drag_state = (pos, result, tick + 1)
            wx.CallLater(MOUSE_DRAG_INTERVAL, self.watch_mouse_drag)
        else:
            if target and result != wx.DragNone:
                point = target.ScreenToClient(pos)
                target.GetDropTarget().OnDrop(point.x, point.y)
            self.end_drag()

    def get_drop_target_window(self, pos: wx.Point) -> wx.Window | None:
        """Return this tree or the drag source under the screen position."""
        for win in (self, self.__get_dragwin().srcwin):
            if win.IsShownOnScreen() and win.GetScreenRect().Contains(pos):
                return win
        return None

    def end_drag(self) -> None:
        """Remove the drag window."""
        self.__get_dragwin().Destroy()
        self.dragwin = None
        self.Refresh()

    def drop_popup_menu(
        self,
        point: wx.Point,
        allocator: agents.Allocator,
        item: wx.dataview.DataViewItem,
    ) -> None:
        """Offer swapping, or allocating a student of the dragged node."""
        dragdata = self.__get_dragwin().data
        args = (allocator, item)

        popupmenu = wx.Menu()

        menuitem = wx.MenuItem(popupmenu, -1, _("Swap"))
        popupmenu.Append(menuitem)
        self.Bind(
            wx.EVT_MENU, ablib.etc.ffunc(self.apply_drop_data, *args), menuitem
        )

        allocators = [
            agents.get_allocator(s)
            for s in (
                [dragdata.n.get_student(), *dragdata.n.get_assistant_students()]
            )
            if any(s.name)  # a Student is always truthy
        ]
        if allocators:
            popupmenu.AppendSeparator()
            for a in allocators:
                menuitem = wx.MenuItem(
                    popupmenu,
                    -1,
                    _("Allocate '{name}' new").format(name=a.s.get_name_str()),
                )
                popupmenu.Append(menuitem)
                self.Bind(
                    wx.EVT_MENU,
                    ablib.etc.ffunc(self.apply_drop_data, *args, a, True),
                    menuitem,
                )

        self.PopupMenu(popupmenu, point)
        popupmenu.Destroy()

    # ========== #

    def update_node(
        self, srcnode: units.Node, dstnode: units.Node, title: bool = False
    ) -> bool:
        """Copy type, names and study of ``srcnode`` to ``dstnode``.

        A node in the future becomes unnotified. With ``title``, the title is
        copied too.
        """
        dstnode.typ = srcnode.typ
        dstnode.name = srcnode.name
        dstnode.assistants = srcnode.assistants
        if isinstance(dstnode, units.JNode) and isinstance(
            srcnode, units.JNode
        ):
            dstnode.set_study_id(srcnode.get_study_id(with_point=True))

        # Update title too, if enabled by given arg.
        if title:
            dstnode.title = srcnode.title
            dstnode.title_id = srcnode.title_id

        # Reset notify state too, if a future-date is changed
        if dstnode.is_dt_in_future():
            dstnode.notified = []

        return True

    def swap_nodes(
        self, srcnode: units.Node, dstnode: units.Node
    ) -> bool | None:
        """Swap the chosen attributes of two nodes.

        Return `True` if swapped, `False` if stopped by conflicts, `None` if
        cancelled.
        """
        node1 = srcnode.get_deepcopy()
        node2 = dstnode.get_deepcopy()

        choices = [d[0] for d in conf.SWAP_NODE_ATTRIBUTES]
        dlg = checkdlg.CheckDialog(self.parent, _("Swap assignments"), choices)
        dlg.set_selection(conf.opt["tree/swapNodeAttr"])
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return None

        sel = conf.opt["tree/swapNodeAttr"] = dlg.get_selection()
        dlg.Destroy()
        if not sel:
            return None

        swapmode = []
        for i in sel:
            swapmode.extend(conf.SWAP_NODE_ATTRIBUTES[i][1])

        # Swap also 'title_id' if 'title' is swapped.
        if "title" in swapmode:
            swapmode.append("title_id")

        # Prepare and preset temporary nodes for correct conflict checking and
        # do it, but only if names are involved in swapping.
        if conf.opt["warning/atSwapping"] and (
            "name" in swapmode or "assistants" in swapmode
        ):
            if "name" in swapmode:
                node1.name, node2.name = node2.name, node1.name
            if "assistants" in swapmode:
                node1.assistants, node2.assistants = (
                    node2.assistants,
                    node1.assistants,
                )
            if conflictdlg.find_conflicts(self.parent, node1, node2):
                return False

        conf.get_active_project().meetings.swap(srcnode, dstnode, swapmode)

        # Reset notify states too if future-dates are changed
        for node in (srcnode, dstnode):
            if node.is_dt_in_future():
                node.notified = []

        return True

    def apply_drop_data(
        self,
        dropdata: agents.Allocator,
        dropitem: wx.dataview.DataViewItem,
        dragdata: agents.Allocator | None = None,
        force_allocate: bool = False,
    ) -> None:
        """Allocate or swap the dragged data onto ``dropdata`` at ``dropitem``.

        Without ``dragdata``, that of the drag window is used.
        ``force_allocate`` allocates inside the tree instead of swapping.
        """
        dragwin = self.__get_dragwin()
        if dragdata is None:
            dragdata = dragwin.data

        # Set from allocation list or copy inside the schedule tree
        if dragwin.from_outside or force_allocate:
            dlg = allocdlg.AllocDialog(self.mainwin)
            dlg.init_work_mode(dragdata, dropdata)
            if dlg.ShowModal() != wx.ID_OK:
                return

            newnode = dlg.get_node()
            if not self.update_node(newnode, dropdata.n, title=True):
                return

        # Swap inside the schedule tree
        else:
            if not self.swap_nodes(dragdata.n, dropdata.n):
                return
            if isinstance(dragwin.item, wx.dataview.DataViewItem):
                self.refresh_item(dragwin.item)

        conf.get_active_project().meetings.update_core_buffers()

        # Set modify state, update allocationlist and refresh tree items
        self.refresh_item(dropitem)
        self.mainwin.update_main_view(tree=False)
        self.mainwin.set_modify(True)

    def is_valid_drop_data(self, dropdata: agents.Allocator) -> bool:
        """Return `False` for a drop on itself or on the student's absence."""
        dragwin = self.__get_dragwin()
        dragdata = dragwin.data
        dragstudent = dragdata.s
        return not (
            (not dragwin.from_outside and dragdata.n == dropdata.n)
            or (
                dragwin.from_outside
                and dragstudent.get_absence(dropdata.n.get_dt())
            )
        )
