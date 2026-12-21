"""Drag and drop support."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf
from tmorganizer.ui import imglib

if TYPE_CHECKING:
    import wx.dataview

    from tmorganizer.core.agents import Allocator

EVT_TYPE_DRAG_OVER = wx.NewEventType()
EVT_DRAG_OVER = wx.PyEventBinder(EVT_TYPE_DRAG_OVER, 1)
EVT_TYPE_DROP = wx.NewEventType()
EVT_DROP = wx.PyEventBinder(EVT_TYPE_DROP, 1)

# The data object is not in use for the implemented dnd-support in this module,
# but it is necessary to define it for a correct functionality.
DATA_FORMAT = wx.DataFormat("NotInUse")

# The opacity of the drag window (0-255)
DRAG_WINDOW_ALPHA = 220


# ============================================================================ #
# Helpers


def create_data_object() -> wx.CustomDataObject:
    """Return a placeholder data object; wx needs one for dnd."""
    dataobj = wx.CustomDataObject(DATA_FORMAT)
    dataobj.SetData(b"-")
    return dataobj


# ============================================================================ #
# Events, drop source and targets


class DragAndDropEvent(wx.PyCommandEvent):
    """Drag-over or drop event that the handler may veto."""

    def __init__(
        self,
        evttyp: int,
        evtid: int,
        item: int | wx.dataview.DataViewItem,
        point: wx.Point,
        from_outside: bool = False,
        is_ctrl_down: bool = False,
    ) -> None:
        super().__init__(evttyp, evtid)
        self.notify = wx.NotifyEvent(evttyp, evtid)

        self.item = item
        self.point = point
        self.from_outside = from_outside
        self.is_ctrl_down = is_ctrl_down

    # ========== #

    def is_allowed(self) -> bool:
        """Return False if a handler vetoed the event."""
        return self.notify.IsAllowed()

    def allow(self) -> None:
        self.notify.Allow()

    def veto(self) -> None:
        self.notify.Veto()

    def get_notify_event(self) -> wx.NotifyEvent:
        return self.notify

    def get_item(self) -> int | wx.dataview.DataViewItem:
        return self.item

    def get_point(self) -> wx.Point:
        return self.point


class TreeDropSource(wx.DropSource):
    """Drop source of the lists and the tree."""

    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent)
        if "wxMSW" in wx.PlatformInfo:
            # The drag window shows, if the drop is allowed; so keep the arrow
            arrow = wx.CursorBundle(wx.Cursor(wx.CURSOR_ARROW))
            for result in (wx.DragCopy, wx.DragMove, wx.DragNone):
                self.SetCursor(result, arrow)
        self.parent = parent

        # The data object is not in use for the implemented dnd-support in this
        # module, but it is necessary to define for a correct functionality
        self.dataobj = create_data_object()
        self.SetData(self.dataobj)


class TreeDropTarget(wx.DropTarget):
    """Drop target that turns dragging into drag-over and drop events.

    Drops onto a list are refused; lists only show the drag-over state.
    """

    def __init__(self, parent: wx.ListCtrl | wx.dataview.DataViewCtrl) -> None:
        super().__init__()
        self.parent = parent
        self.is_outside = isinstance(self.parent, wx.ListCtrl)
        self.is_ctrl_down = False

        # The data object is not in use for the implemented dnd-support in this
        # module, but it is necessary to define for a correct functionality
        self.dataobj = create_data_object()
        self.SetDataObject(self.dataobj)

    # ========== #

    @override
    def OnDragOver(
        self, x: int, y: int, defResult: wx.DragResult | int
    ) -> wx.DragResult:
        """Overwrite the original wx method."""
        self.is_ctrl_down = defResult != wx.DragMove

        point = wx.Point(x, y)
        if self.is_outside:
            item, _flags = self.parent.HitTest(point)  # from list
        else:
            hitpoint = wx.Point(x, y)
            item, _col = self.parent.HitTest(hitpoint)  # from tree

        # Make the drag-over operation catchable with an event
        evt = DragAndDropEvent(
            EVT_TYPE_DRAG_OVER,
            self.parent.GetId(),
            item,
            point,
            self.is_outside,
            self.is_ctrl_down,
        )
        evt.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(evt)
        if event_handler and evt.is_allowed():
            return wx.DragResult(defResult)
        return wx.DragNone

    @override
    def OnDrop(self, x: int, y: int) -> bool:
        """Overwrite the original wx method."""
        if self.is_outside:
            return False
        point = wx.Point(x, y)
        hitpoint = wx.Point(x, y)
        item, _col = self.parent.HitTest(hitpoint)

        # Make the drop operation catchable with an event
        evt = DragAndDropEvent(
            EVT_TYPE_DROP,
            self.parent.GetId(),
            item,
            point,
            False,
            self.is_ctrl_down,
        )
        evt.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(evt)

        return bool(event_handler and evt.is_allowed())

    @override
    def OnData(
        self, x: int, y: int, defResult: wx.DragResult | int
    ) -> wx.DragResult:
        """Overwrite the original wx method."""
        # This method is not in use for the implemented dnd-support in this
        # module, but it is necessary to define for a correct functionality.
        return wx.DragResult(defResult)


class DragWindowDropTarget(wx.DropTarget):
    """Pass the dragging over the drag window on to the drop target.

    This happens e.g. if the mouse pointer moves fast into the window.
    """

    def __init__(self, droptarget: TreeDropTarget) -> None:
        super().__init__()
        self.droptarget = droptarget
        self.dataobj = create_data_object()
        self.SetDataObject(self.dataobj)

    # ========== #

    @override
    def OnDragOver(
        self, x: int, y: int, defResult: wx.DragResult | int
    ) -> wx.DragResult:
        """Overwrite the original wx method."""
        point = self.get_target_point()
        return self.droptarget.OnDragOver(point.x, point.y, defResult)

    @override
    def OnDrop(self, x: int, y: int) -> bool:
        """Overwrite the original wx method."""
        point = self.get_target_point()
        return self.droptarget.OnDrop(point.x, point.y)

    @override
    def OnData(
        self, x: int, y: int, defResult: wx.DragResult | int
    ) -> wx.DragResult:
        """Overwrite the original wx method."""
        return wx.DragResult(defResult)

    # ========== #

    def get_target_point(self) -> wx.Point:
        """Return the pointer position in the target window."""
        return self.droptarget.parent.ScreenToClient(wx.GetMousePosition())


# ============================================================================ #
# Drag window


class DragWindow(wx.Frame):
    """Show the dragged data next to the mouse pointer.

    :param srcwin: The source window of the dragging.
    :param data: The dragged allocator object.
    :param item: The dragged item of the ListCtrl or DataViewCtrl.
    :param droptarget: The drop target, which gets the dragging over this
        window.
    """

    def __init__(
        self,
        srcwin: wx.Window,
        data: Allocator,
        item: int | wx.dataview.DataViewItem | None,
        droptarget: TreeDropTarget,
    ) -> None:
        super().__init__(
            wx.GetTopLevelParent(srcwin),
            style=wx.FRAME_TOOL_WINDOW
            | wx.FRAME_NO_TASKBAR
            | wx.FRAME_FLOAT_ON_PARENT
            | wx.STAY_ON_TOP
            | wx.BORDER_NONE,
        )
        self.srcwin = srcwin
        self.data = data
        self.item = item

        self.from_outside = isinstance(self.srcwin, wx.ListCtrl)
        self.fgcolor = conf.FG_COLOR_DRAG
        self.fgcolor_msg = conf.FG_COLOR_IMPORTANT
        self.bordercolor = conf.FG_COLOR_TITLE
        self.bgcolor = conf.BG_COLOR_DRAG

        self.font = self.srcwin.GetFont().Bold()
        self.pen = wx.Pen(self.bordercolor)

        self.alpha = 255
        self.allowed = True
        self.bitmaps = {
            allowed: self.create_bmp(allowed) for allowed in (True, False)
        }
        self.bitmapsize = self.bitmaps[True].GetSize()

        self.SetClientSize(self.bitmapsize)
        if self.CanSetTransparent():
            self.SetTransparent(DRAG_WINDOW_ALPHA)
        self.SetDropTarget(DragWindowDropTarget(droptarget))

        # Events
        self.Bind(wx.EVT_PAINT, self.paint)

    # ========== #

    def paint(self, evt: wx.PaintEvent) -> None:
        """Draw the bitmap of the current drop state."""
        dc = wx.PaintDC(self)
        dc.DrawBitmap(self.bitmaps[self.allowed], 0, 0)

    # ========== #

    def move_to_pointer(self, point: wx.Point) -> None:
        """Move the window above right of the pointer; show it at first move.

        So it doesn't hide the drop target.

        :param point: The pointer position in client coordinates of the source
            window.
        """
        offset = self.srcwin.FromDIP(wx.Point(4, 4))
        pos = self.srcwin.ClientToScreen(point)
        self.SetPosition(
            wx.Point(
                pos.x + offset.x,
                pos.y - offset.y - self.bitmapsize.height,
            )
        )
        if not self.IsShown():
            self.ShowWithoutActivating()

    def set_allowed(self, allowed: bool) -> None:
        """Show if the drop is allowed at the current position."""
        if self.allowed != allowed:
            self.allowed = allowed
            self.Refresh()

    def create_bmp(self, allowed: bool) -> wx.Bitmap:
        """Return the bitmap with name, group and details of the dragged data.

        :param allowed: Show the drop-allowed or the drop-blocked symbol.
        """
        student = self.data.s
        node = self.data.n
        name = student.get_name_str() or node.get_name_str() or "?"
        # A Student is always truthy; unknown names get a fresh one.
        known = conf.get_active_project().students.has(student)

        # Extract text from student
        availability = _("Not in student list!")
        details = ""
        allocmsg = ""
        if known:
            groups = student.get_groups_str()
            availability = "{}: {}".format(_("Group"), groups)

            if conf.opt["display/detailsAtDnd"]:
                prio = student.get_aprio_str()
                absences = student.get_absences_str()
                details += "\n"
                details += _("Allocation:")
                details += " {} '{}'".format(_("Priority"), prio)
                if absences:
                    details += "\n{}: {}".format(_("Absences"), absences)

                if student.amsg:
                    allocmsg = "{}: {}".format(_("Message"), student.amsg)

        # Extract text from node
        assistants = (node and node.get_assistants_str_full()) or ""
        if not self.from_outside and assistants:
            name += f" + {assistants}"

        text = f"{name}\n{availability}{details}"

        if not self.from_outside and assistants:
            path = "group-male_female"
        elif known and student.is_female():
            path = r"student-female"
        elif known and student.is_male():
            path = r"student-male"
        else:
            path = r"student"
        bmp = imglib.bundle(path, not known).GetBitmapFor(self.srcwin)
        path = "drop-allow" if allowed else "drop-block"
        statusbmp = imglib.bundle(path).GetBitmapFor(self.srcwin)

        # Combine all to a bitmap
        memdc = wx.MemoryDC()
        memdc.SetFont(self.font)

        text = self.build_multiline(memdc, text, maxlines=-1)

        space = 5
        textw, texth = memdc.GetFullMultiLineTextExtent(text)[:2]
        text2w, text2h = (0, 0)
        if details and allocmsg:
            allocmsg_multi = self.build_multiline(memdc, allocmsg, textw)
            text2w, text2h = memdc.GetFullMultiLineTextExtent(allocmsg_multi)[
                :2
            ]

        bmpw, bmph = bmp.GetSize()
        statusw = statusbmp.GetWidth() + space
        w, h = wx.Size(
            max(textw, text2w) + statusw + bmpw + 3 * space,
            max(texth + text2h, bmph) + 2 * space,
        )

        dragbitmap = wx.Bitmap(w, h)
        memdc.SelectObject(dragbitmap)

        memdc.SetBackground(wx.Brush(self.bgcolor))
        memdc.SetBackgroundMode(wx.TRANSPARENT)
        memdc.SetTextForeground(self.fgcolor)
        memdc.SetTextBackground(self.bgcolor)
        memdc.SetPen(self.pen)
        memdc.Clear()

        memdc.DrawBitmap(statusbmp, space, space, True)
        memdc.DrawBitmap(bmp, statusw + space, space, True)
        textx = statusw + bmpw + 2 * space
        memdc.DrawLabel(text, wx.Rect(textx, space, textw, texth))
        memdc.DrawLines(
            [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1), (0, 0)]
        )
        if details and allocmsg:
            memdc.SetTextForeground(self.fgcolor_msg)
            memdc.DrawLabel(
                allocmsg_multi,
                wx.Rect(textx, space + texth, text2w, text2h),
            )
        memdc.SelectObject(wx.NullBitmap)

        img = dragbitmap.ConvertToImage()
        if not img.HasAlpha():
            img.InitAlpha()
        for y in range(img.GetHeight()):
            for x in range(img.GetWidth()):
                img.SetAlpha(x, y, self.alpha)

        return img.ConvertToBitmap()

    def build_multiline(
        self,
        memdc: wx.MemoryDC,
        text: str,
        width: int | None = None,
        maxlines: int = 5,
        word_seps: str = " -;.-~:",
    ) -> str:
        """Wrap ``text`` at word separators to fit ``width``.

        :param width: The maximum width; 200 dialog units if None.
        :param maxlines: The line limit; the last line ends with "...". -1 means
            no limit.
        """
        if width is None:
            width = dlu(self.srcwin, 200)
        th, descent = memdc.GetFullTextExtent("W")[1:3]  # font height
        y = -(descent // 2)  # text start drawing pos
        height = th * (maxlines or 1)  # maximal string height (-1 means all)
        p = wp = 0  # current point; wrap point
        seps = tuple(word_seps)

        lines = []
        while True:
            part, remain = text[:p], text[p:]
            if y + th > height > 0:
                if remain and lines:
                    lines[-1] = lines[-1][:-5] + " ..."
                break
            elif remain.startswith("\n"):
                lines.append(part)
                text = remain[1:]
                wp = p = 0
                y += th
            elif memdc.GetTextExtent(part)[0] > width:
                subpart, subremain = text[:wp], text[wp:]
                if subpart and subremain:
                    lines.append(subpart)
                    text = subremain
                else:
                    lines.append(part)
                    text = remain
                wp = p = 0
                y += th
            elif not remain:
                lines.append(part)
                y += th
                break
            elif remain.startswith(seps):
                p += 1
                wp = p
            else:
                p += 1

        return "\n".join(lines)

    def get_size(self) -> wx.Size:
        return self.bitmapsize
