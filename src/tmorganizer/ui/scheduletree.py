# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Constructs the specific schedule treectrl for displaying a project tree.
"""

import datetime
import logging

import ablib.etc
import wx

from tmorganizer import conf
from tmorganizer.core import agents, units
from tmorganizer.ui import basetree, dragging
from tmorganizer.ui.dialogs import allocdlg, checkdlg, conflictdlg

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
            isinstance(d, units.JNode) and d.get_study_str(mode=1) or ""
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


logger = logging.getLogger(__name__)

# The interval to watch the mouse at dragging inside the tree (ms)
MOUSE_DRAG_INTERVAL = 30

# ============================================================================ #


class TreeModel(basetree.BaseTreeModel):
    def __init__(self, data, columns, mainwin):
        super().__init__(data, columns)
        self.mainwin = mainwin  # mainwin; must be instance of mainwin.BaseFrame

    def IsEnabled(self, item, col):
        """Overwrites original wx-method"""
        level = self.item_to_level(item)
        coldata = self.columns[col]
        if coldata.typ == "bool":
            return not level.is_container()
        return True

    def GetAttr(self, item, col, attr):
        """Overwrites original wx-method"""
        level = self.item_to_level(item)
        color = level.data.get_fgcolor()
        attr.SetColour(color)
        if isinstance(level.data, units.MNode):
            attr.SetBackgroundColour(conf.BG_COLOR_MEETING)
            attr.SetBold(True)
        return True

    def SetValue(self, value, item, col):
        """Overwrites original wx-method"""
        level = self.item_to_level(item)
        if not level.is_container():
            coldata = self.columns[col]
            if coldata.typ == "bool":
                func = self.columns[col].setter
                func(level.data, bool(value))
                self.mainwin.update_main_view(tree=False, alist=False)
                self.mainwin.set_modify(True)
                return True
        return False


# ============================================================================ #


class ScheduleTree(basetree.BaseTree):
    def __init__(self, parent, mainwin):
        super().__init__(parent)

        self.parent = parent
        self.mainwin = mainwin
        self.dragwin = None
        self.drag_model = None

        # Set columns and an empty default model
        self.create_columns(COLUMNS)
        self.update_model(TreeModel(basetree.Level(), COLUMNS, self.mainwin))

        # Set drop target
        self.droptarget = dragging.TreeDropTarget(self)
        self.SetDropTarget(self.droptarget)

        self.Bind(wx.dataview.EVT_DATAVIEW_ITEM_BEGIN_DRAG, self.begin_drag)
        if "gtk3" in wx.PlatformInfo:
            # GTK reports the beginning of a drag only for a drag source
            self.EnableDragSource(dragging.DATA_FORMAT)
        self.Bind(dragging.EVT_DRAG_OVER, self.drag_over)
        self.Bind(dragging.EVT_DROP, self.drop)

    # ========== #

    # @ablib.etc.timeit_decorator
    def update_tree(self, meetings):
        # Fill function
        def fill_levels(level, datalist):
            for node in datalist:
                # Build attributes
                name = ""  # always emtpy on schedule tree!
                if isinstance(node, units.MNode):
                    container = True
                elif isinstance(node, units.FNode):
                    container = True
                elif isinstance(node, units.JNode):
                    container = False
                    if node.children:
                        container = True
                else:
                    raise Exception("Wrong type of data!")

                # Build level object
                sublevel = basetree.Level(
                    level.pos + 1, name, node, level, container
                )
                level.add_child(sublevel)

                # Go one level deeper
                fill_levels(sublevel, node.children)

        # Create the intermediate tree model structure
        lev0 = basetree.Level(0, container=True)
        fill_levels(lev0, meetings)

        # Recharge tree
        # self.pymodel.recharge(lev0)
        self.update_model(TreeModel(lev0, COLUMNS, self.mainwin))

        # Smart tree expanding (dependent to folding options)
        self.smart_expand()

    def smart_expand(self):
        collaps_dt = datetime.datetime.today() - datetime.timedelta(
            conf.opt["display/foldExpiredMtg"][1]
        )
        for item, level in self.iter_children():
            self.expand_all(item)  # first expand all!
            meeting = level.data
            if (
                conf.opt["display/foldExpiredMtg"][0]
                and meeting.get_dt() < collaps_dt
            ):
                self.Collapse(item)  # collapse again
            elif conf.opt["display/foldBlckMtg"] and meeting.is_blocked():
                self.Collapse(item)  # collapse again

    # ========== #

    def is_dragging(self):
        return bool(self.dragwin)

    def begin_drag(self, evt):
        if self.is_dragging():
            return
        srcwin = evt.GetEventObject()
        item = evt.GetItem() if srcwin == self else evt.GetIndex()
        if "gtk3" in wx.PlatformInfo:
            # GTK drags tree rows with its own image and shows own drag
            # cursors. So the mouse is watched instead.
            self.start_mouse_drag(srcwin, item)
        else:
            self.start_drag(srcwin, item)

    def prepare_drag(self, srcwin, item):
        """Create the drag window. Returns False if there is nothing to drag."""
        if not wx.GetMouseState().LeftIsDown():
            return False  # already released
        if srcwin == self:
            level = self.item_to_level(item)
            allocator = agents.get_allocator(level.data)
            if allocator.n.is_empty():
                return False
        else:
            if not 0 <= item < len(srcwin.data_agents):
                return False  # the list was updated meanwhile
            allocator = srcwin.get_data_from_index(item)

        self.SetFocus()
        self.UnselectAll()
        self.dragwin = dragging.DragWindow(
            srcwin, allocator, item, self.droptarget
        )
        return True

    def start_drag(self, srcwin, item):
        """Start a drag and drop operation of the item of the source window"""
        if self.prepare_drag(srcwin, item):
            dragsrc = dragging.TreeDropSource(srcwin)
            dragsrc.DoDragDrop(flags=wx.Drag_AllowMove)
            self.end_drag()

    def start_mouse_drag(self, srcwin, item):
        """Start dragging the item of the source window by watching the mouse"""
        if self.prepare_drag(srcwin, item):
            self.drag_model = self.pymodel
            # Last point, result and tick
            self.mouse_drag_state = [None, wx.DragMove, 0]
            wx.CallLater(MOUSE_DRAG_INTERVAL, self.watch_mouse_drag)

    def watch_mouse_drag(self):
        """Pass the mouse state to the drop target, like a drag and drop"""
        if not self or not self.dragwin:
            return
        if wx.GetKeyState(wx.WXK_ESCAPE) or self.pymodel is not self.drag_model:
            # Cancelled, or the tree was updated and its items are invalid
            self.end_drag()
            return
        state = wx.GetMouseState()
        pos = state.GetPosition()
        target = self.get_drop_target_window(pos)
        point = target and target.ScreenToClient(pos)
        lastpos, result, tick = self.mouse_drag_state
        if state.LeftIsDown():
            # Update if moved, else from time to time (e.g. for scrolling)
            if pos != lastpos or not tick % 5:
                result = wx.DragNone
                if target:
                    flag = wx.DragCopy if state.ControlDown() else wx.DragMove
                    droptarget = target.GetDropTarget()
                    result = droptarget.OnDragOver(point.x, point.y, flag)
                self.dragwin.set_allowed(result != wx.DragNone)
            self.mouse_drag_state = [pos, result, tick + 1]
            wx.CallLater(MOUSE_DRAG_INTERVAL, self.watch_mouse_drag)
        else:
            if target and result != wx.DragNone:
                target.GetDropTarget().OnDrop(point.x, point.y)
            self.end_drag()

    def get_drop_target_window(self, pos):
        """Returns this tree or the drag source under the screen position"""
        for win in (self, self.dragwin.srcwin):
            if win.IsShownOnScreen() and win.GetScreenRect().Contains(pos):
                return win
        return None

    def end_drag(self):
        """Remove the drag window"""
        self.dragwin.Destroy()
        self.dragwin = None
        self.Refresh()

    def drag_over(self, evt):
        self.validate_drag_over(evt)
        self.dragwin.set_allowed(evt.is_allowed())

    def validate_drag_over(self, evt):
        """Update the views while dragging and veto, if dropping is invalid"""
        item = evt.get_item()
        point = evt.get_point()
        from_outside = evt.from_outside
        srcwin = evt.GetEventObject()

        # Calc the pointer position relative to the source window of the drag
        cpoint = point + (
            srcwin.GetScreenPosition() - self.dragwin.srcwin.GetScreenPosition()
        )

        self.dragwin.move_to_pointer(cpoint)
        if from_outside or not item.IsOk():
            if from_outside:
                # Refresh the info panels dependent to name in allocation list
                sel = self.mainwin.allocationlist.get_selections()
                if self.mainwin.globsel.get("alist") != sel:
                    self.mainwin.globsel = {"alist": sel}
                    self.mainwin.update_main_view(tree=False, alist=False)
            evt.veto()
            return

        # Highlight item and ensure it is expanded
        if self.is_container(item) and not self.IsExpanded(item):
            level = self.item_to_level(item)
            if not level.data.is_blocked():
                self.expand_all(item)
        if not self.IsSelected(item):
            self.select_single(item, raise_event=False)

        # Refresh the info panels dependent to name in schedule tree
        sel = self.get_selected_levels_data()
        if self.mainwin.globsel.get("tree") != sel:
            self.mainwin.globsel = {"tree": sel}
            self.mainwin.update_main_view(tree=False, alist=False)

        # Scroll up or down, if it's necessary
        w, h = self.GetSize()
        if point.y < 30:
            self.ScrollLines(-1)
        elif point.y > h - 30:
            self.ScrollLines(1)

        # Validate drag data and allow moving
        level = self.item_to_level(item)
        allocator = agents.get_allocator(level.data)
        if not self.is_valid_drop_data(allocator):
            evt.veto()

    def drop(self, evt):
        self.dragwin.Hide()

        item = evt.get_item()
        point = evt.get_point()
        level = self.item_to_level(item)

        allocator = agents.get_allocator(level.data)
        if self.dragwin.from_outside:
            self.apply_drop_data(allocator, item)
        else:
            self.drop_popup_menu(point, allocator, item)

    def drop_popup_menu(self, point, allocator, item):
        dragdata = self.dragwin.data
        args = (allocator, item)

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Swap"))
        popupmenu.Append(item)
        self.Bind(
            wx.EVT_MENU, ablib.etc.ffunc(self.apply_drop_data, *args), item
        )

        # Collect allocation agents and build other menu items
        allocators = [
            agents.get_allocator(s)
            for s in (
                [dragdata.n.get_student()] + dragdata.n.get_assistant_students()
            )
            if s
        ]
        if allocators:
            popupmenu.AppendSeparator()
            for a in allocators:
                item = wx.MenuItem(
                    popupmenu,
                    -1,
                    _("Allocate '{name}' new").format(name=a.s.get_name_str()),
                )
                popupmenu.Append(item)
                self.Bind(
                    wx.EVT_MENU,
                    ablib.etc.ffunc(self.apply_drop_data, *(args + (a, True))),
                    item,
                )

        self.PopupMenu(popupmenu, point)
        popupmenu.Destroy()

    # ========== #

    def update_node(self, srcnode, dstnode, title=False):
        dstnode.typ = srcnode.typ
        dstnode.name = srcnode.name
        dstnode.assistants = srcnode.assistants
        if isinstance(dstnode, units.JNode):
            dstnode.set_study_id(srcnode.get_study_id(with_point=True))

        # Update title too, if enabled by given arg.
        if title:
            dstnode.title = srcnode.title
            dstnode.title_id = srcnode.title_id

        # Reset notify state too, if a future-date is changed
        if dstnode.is_dt_in_future():
            dstnode.notified = []

        return True

    def swap_nodes(self, srcnode, dstnode):
        # Build temp nodes for checking
        node1 = srcnode.get_deepcopy()
        node2 = dstnode.get_deepcopy()

        # Set up and show swapping dialog
        choices = [d[0] for d in conf.SWAP_NODE_ATTRIBUTES]
        dlg = checkdlg.CheckDialog(self.parent, _("Swap assignments"), choices)
        dlg.set_selection(conf.opt["tree/swapNodeAttr"])
        if dlg.ShowModal() != wx.ID_OK:
            return

        sel = conf.opt["tree/swapNodeAttr"] = dlg.get_selection()
        dlg.Destroy()
        if not sel:
            return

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

        # Do swap with according swap mode
        conf.p.meetings.swap(srcnode, dstnode, swapmode)

        # Reset notify states too if future-dates are changed
        for node in (srcnode, dstnode):
            if node.is_dt_in_future():
                node.notified = []

        return True

    def apply_drop_data(
        self, dropdata, dropitem, dragdata=None, force_allocate=False
    ):
        if dragdata is None:
            dragdata = self.dragwin.data

        # Set from allocation list or copy inside the schedule tree
        if self.dragwin.from_outside or force_allocate:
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
            self.refresh_item(self.dragwin.item)

        # Reset quick access buffers
        conf.p.meetings.update_core_buffers()

        # Set modify state, update allocationlist and refresh tree items
        self.refresh_item(dropitem)
        self.mainwin.update_main_view(tree=False)
        self.mainwin.set_modify(True)

    def is_valid_drop_data(self, dropdata):
        dragdata = self.dragwin.data
        dragstudent = dragdata.s
        if not self.dragwin.from_outside and dragdata.n == dropdata.n:
            return False
        elif self.dragwin.from_outside and dragstudent.get_absence(
            dropdata.n.get_dt()
        ):
            return False

        return True
