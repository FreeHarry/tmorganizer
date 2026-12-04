# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Contains operations for drag-n-drop support.
"""

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, imglib

myEVT_DRAG_OVER = wx.NewEventType()
EVT_DRAG_OVER = wx.PyEventBinder(myEVT_DRAG_OVER, 1)
myEVT_DROP = wx.NewEventType()
EVT_DROP = wx.PyEventBinder(myEVT_DROP, 1)

# The data object is not in use for the implemented dnd-support in this modul,
# but it is necessary to define it for a correct functionality.
DATA_FORMAT = wx.DataFormat("NotInUse")

# The opacity of the drag window (0-255)
DRAG_WINDOW_ALPHA = 220


def create_data_object():
    dataobj = wx.CustomDataObject(DATA_FORMAT)
    dataobj.SetData(b"-")
    return dataobj


# ============================================================================ #


class DragAndDropEvent(wx.PyCommandEvent):
    def __init__(
        self,
        evttyp,
        evtid,
        item=None,
        point=None,
        from_outside=False,
        is_ctrl_down=False,
    ):
        super().__init__(evttyp, evtid)
        self.notify = wx.NotifyEvent(evttyp, evtid)

        self.item = item
        self.point = point
        self.from_outside = from_outside
        self.is_ctrl_down = is_ctrl_down

    def is_allowed(self):
        return self.notify.IsAllowed()

    def allow(self):
        self.notify.Allow()

    def veto(self):
        self.notify.Veto()

    def get_notify_event(self):
        return self.notify

    def get_item(self):
        return self.item

    def get_point(self):
        return self.point


class TreeDropSource(wx.DropSource):
    def __init__(self, parent):
        super().__init__(parent)
        if "wxMSW" in wx.PlatformInfo:
            # The drag window shows, if the drop is allowed; so keep the arrow
            arrow = wx.CursorBundle(wx.Cursor(wx.CURSOR_ARROW))
            for result in (wx.DragCopy, wx.DragMove, wx.DragNone):
                self.SetCursor(result, arrow)
        self.parent = parent

        # The data object is not in use for the implemented dnd-support in this
        # modul, but it is necessary to define for a correct functionality
        self.dataobj = create_data_object()
        self.SetData(self.dataobj)


class TreeDropTarget(wx.DropTarget):
    def __init__(self, parent):
        super().__init__()
        self.parent = parent
        self.is_outside = isinstance(self.parent, wx.ListCtrl)
        self.is_ctrl_down = False

        # The data object is not in use for the implemented dnd-support in this
        # modul, but it is necessary to define for a correct functionality
        self.dataobj = create_data_object()
        self.SetDataObject(self.dataobj)

    def OnDragOver(self, x, y, defResult):
        """Overwrites original wx-method"""
        self.is_ctrl_down = defResult != wx.DragMove

        point = wx.Point(x, y)
        if self.is_outside:
            item, flags = self.parent.HitTest(point)  # from list
        else:
            hitpoint = wx.Point(x, y)
            item, col = self.parent.HitTest(hitpoint)  # from tree

        # Make the drag-over operation catchable with an event
        evt = DragAndDropEvent(
            myEVT_DRAG_OVER,
            self.parent.GetId(),
            item,
            point,
            self.is_outside,
            self.is_ctrl_down,
        )
        evt.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(evt)
        if event_handler and evt.is_allowed():
            return defResult
        return wx.DragNone

    def OnDrop(self, x, y):
        """Overwrites original wx-method"""
        if self.is_outside:
            return False
        point = wx.Point(x, y)
        hitpoint = wx.Point(x, y)
        item, col = self.parent.HitTest(hitpoint)

        # Make the drop operation catchable with an event
        evt = DragAndDropEvent(
            myEVT_DROP,
            self.parent.GetId(),
            item,
            point,
            False,
            self.is_ctrl_down,
        )
        evt.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(evt)

        if event_handler and evt.is_allowed():
            return True
        return False

    def OnData(self, x, y, defResult):
        """Overwrites original wx-method"""
        # This method is not in use for the implemented dnd-support in this
        # module, but it is necessary to define for a correct functionality.
        return defResult


class DragWindowDropTarget(wx.DropTarget):
    def __init__(self, droptarget):
        """
        Passes the dragging over the drag window on to the given drop target,
        e.g. if the mouse pointer is moved fast into the drag window.
        """
        super().__init__()
        self.droptarget = droptarget
        self.dataobj = create_data_object()
        self.SetDataObject(self.dataobj)

    def OnDragOver(self, x, y, defResult):
        """Overwrites original wx-method"""
        point = self.get_target_point()
        return self.droptarget.OnDragOver(point.x, point.y, defResult)

    def OnDrop(self, x, y):
        """Overwrites original wx-method"""
        point = self.get_target_point()
        return self.droptarget.OnDrop(point.x, point.y)

    def OnData(self, x, y, defResult):
        """Overwrites original wx-method"""
        return defResult

    # ========== #

    def get_target_point(self):
        return self.droptarget.parent.ScreenToClient(wx.GetMousePosition())


# ============================================================================ #


class DragWindow(wx.Frame):
    def __init__(self, srcwin, data, item, droptarget):
        """
        Shows the dragged data next to the mouse pointer.
        srcwin = the source window of the dragging
        data = the dragged allocator object
        item = the dragged item of the ListCtrl or DataViewCtrl
        droptarget = the drop target, which gets the dragging over this window
        """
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

    def paint(self, evt):
        dc = wx.PaintDC(self)
        dc.DrawBitmap(self.bitmaps[self.allowed], 0, 0)

    # ========== #

    def move_to_pointer(self, point):
        """
        Move the window above right of the mouse pointer, so it doesn't hide
        the drop target. It is shown at the first move.
        point = the pointer position in client coordinates of the source window
        """
        offset = self.srcwin.FromDIP(wx.Point(4, 4))
        pos = self.srcwin.ClientToScreen(wx.Point(point))
        self.SetPosition(
            pos + wx.Point(offset.x, -offset.y - self.bitmapsize.height)
        )
        if not self.IsShown():
            self.ShowWithoutActivating()

    def set_allowed(self, allowed):
        """Show if the drop is allowed at the current position"""
        if self.allowed != allowed:
            self.allowed = allowed
            self.Refresh()

    def create_bmp(self, allowed):
        student = self.data.s
        node = self.data.n
        name = student.get_name_str() or node.get_name_str() or "?"

        # Extract text from student
        availability = _("Not in student list!")
        details = ""
        allocmsg = ""
        if student:
            groups = student.get_groups_str()
            availability = "{}: {}".format(_("Group"), groups)

            # Build details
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
        assistants = node and node.get_assistants_str_full() or ""
        if not self.from_outside and assistants:
            name += " + {}".format(assistants)

        text = "{}\n{}{}".format(name, availability, details)

        # Get proper student bitmap
        if not self.from_outside and assistants:
            path = "group-male_female"
        elif student and student.is_female():
            path = r"student-female"
        elif student and student.is_male():
            path = r"student-male"
        else:
            path = r"student"
        bmp = imglib.bundle(path, bool(not student)).GetBitmapFor(self.srcwin)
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

        # Set alpha
        img = dragbitmap.ConvertToImage()
        if not img.HasAlpha():
            img.InitAlpha()
        for y in range(img.GetHeight()):
            for x in range(img.GetWidth()):
                img.SetAlpha(x, y, self.alpha)

        return img.ConvertToBitmap()

    def build_multiline(
        self, memdc, text, width=None, maxlines=5, word_seps=" -;.-~:"
    ):
        if width is None:
            width = dlu(self.srcwin, 200)
        th, descent = memdc.GetFullTextExtent("W")[1:3]  # font height
        y = -(descent // 2)  # text start drawing pos
        height = th * (maxlines or 1)  # maximal string height (-1 means all)
        p = wp = 0  # current point; wrap point
        word_seps = tuple(word_seps)  # reform words seps to tuple

        # Build the lines and calculate the text heigth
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
            elif remain.startswith(word_seps):
                p += 1
                wp = p
            else:
                p += 1

        return "\n".join(lines)

    def get_size(self):
        return self.bitmapsize
