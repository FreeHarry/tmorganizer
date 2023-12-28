#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Contains operations for drag-n-drop support.
"""

import wx

from tmorganizer import conf, imglib


myEVT_DRAG_OVER = wx.NewEventType()
EVT_DRAG_OVER = wx.PyEventBinder(myEVT_DRAG_OVER, 1)
myEVT_DROP = wx.NewEventType()
EVT_DROP = wx.PyEventBinder(myEVT_DROP, 1)


class DragAndDropEvent(wx.PyCommandEvent):
    def __init__(self, evttyp, evtid, item=None, point=None,
                 from_outside=False, is_ctrl_down=False):
        super().__init__(evttyp, evtid)
        self.notify = wx.NotifyEvent(evttyp, evtid)

        self.item = item
        self.point = point
        self.from_outside = from_outside
        self.is_ctrl_down = is_ctrl_down

    def GetNotifyEvent(self):
        return self.notify

    def IsAllowed(self):
        return self.notify.IsAllowed()

    def Veto(self):
        self.notify.Veto()

    def Allow(self):
        self.notify.Allow()

    def GetItem(self):
        return self.item

    def GetPoint(self):
        return self.point

    def IsFromOutside(self):
        return self.from_outside

    def IsCtrlDown(self):
        return self.is_ctrl_down


class TreeDropSource(wx.DropSource):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent

        # The data object is not in use for the implemented dnd-support in this
        # modul, but it is necessary to define for a correct functionality
        self.dataobj = wx.CustomDataObject("NotInUse")
        self.SetData(self.dataobj)


class TreeDropTarget(wx.DropTarget):
    def __init__(self, parent):
        super().__init__()
        self.parent = parent
        self.is_outside = isinstance(self.parent, wx.ListCtrl)
        self.is_ctrl_down = False

        # The data object is not in use for the implemented dnd-support in this
        # modul, but it is necessary to define for a correct functionality
        self.dataobj = wx.CustomDataObject("NotInUse")
        self.SetDataObject(self.dataobj)

    def OnDragOver(self, x, y, defResult):
        self.is_ctrl_down = defResult != wx.DragMove

        point = wx.Point(x, y)
        if self.is_outside:
            item, flags = self.parent.HitTest(point)  # from list
        else:
            hitpoint = wx.Point(x, y-self.parent.GetHeaderHeight())
            item, col = self.parent.HitTest(hitpoint)  # from tree

        # Make the drag-over operation catchable with an event
        event = DragAndDropEvent(myEVT_DRAG_OVER, self.parent.GetId(),
                                 item, point, self.is_outside,
                                 self.is_ctrl_down)
        event.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(event)

        if event_handler and event.IsAllowed():
            return defResult
        return wx.DragNone

    def OnDrop(self, x, y):
        point = wx.Point(x, y)
        hitpoint = wx.Point(x, y-self.parent.GetHeaderHeight())
        item, col = self.parent.HitTest(hitpoint)

        # Make the drop operation catchable with an event
        event = DragAndDropEvent(myEVT_DROP, self.parent.GetId(),
                                 item, point, False, self.is_ctrl_down)
        event.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(event)

        if event_handler and event.IsAllowed():
            return True
        return False

    def OnData(self, x, y, defResult):
        # This method is not in use for the implemented dnd-support in this
        # modul, but it is necessary to define for a correct functionality
        return defResult

#=============================================================================#


class DragImage(wx.DragImage):
    def __init__(self, parent, data, item):
        self.parent = parent
        self.data = data  # Allocator object
        self.item = item  # from ListCtrl or DataViewCtrl

        self.from_outside = isinstance(self.parent, wx.ListCtrl)
        self.textcolor = wx.Colour("Black")
        self.textcolor_msg = wx.Colour(225, 0, 0)
        self.bordercolor = wx.Colour(conf.FG_COLOR_TITLE)
        self.backcolor = wx.Colour(255, 215, 0)

        self.font = self.parent.GetFont().Bold()
        self.pen = wx.Pen(self.bordercolor)

        self.alpha = 255
        self.bitmap = self.create_bmp()
        self.bitmapsize = self.bitmap.GetSize()

        self.move_calls = 0

        super().__init__(self.bitmap)  # , wx.Cursor(wx.CURSOR_HAND))

    #==========#
    # necessary, because of a flicker bug at top-left screen corner

    def Move(self, *args, **kwargs):
        self.move_calls += 1
        if self.move_calls > 5:
            self.Show()  # make an automatical, delayed SHOW
        super().Move(*args, **kwargs)

    def Hide(self):
        self.move_calls = 0
        super().Hide()

    #==========#

    def create_bmp(self):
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
        bmp = imglib.bmp(path, bool(not student))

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
                :2]

        bmpw, bmph = bmp.GetSize()
        w, h = wx.Size(max(textw, text2w)+bmpw+3*space,
                       max(texth+text2h, bmph)+2*space)

        dragbitmap = wx.Bitmap(w, h)
        memdc.SelectObject(dragbitmap)

        memdc.SetBackground(wx.Brush(self.backcolor))
        memdc.SetBackgroundMode(wx.TRANSPARENT)
        memdc.SetTextForeground(self.textcolor)
        memdc.SetTextBackground(self.backcolor)
        memdc.SetPen(self.pen)
        memdc.Clear()

        memdc.DrawBitmap(bmp, space, space, True)
        memdc.DrawLabel(text, wx.Rect(bmpw+2*space, space, textw, texth))
        memdc.DrawLines([(0, 0), (w-1, 0), (w-1, h-1), (0, h-1), (0, 0)])
        if details and allocmsg:
            memdc.SetTextForeground(self.textcolor_msg)
            memdc.DrawLabel(allocmsg_multi, wx.Rect(bmpw+2*space, space+texth,
                                                    text2w, text2h))
        memdc.SelectObject(wx.NullBitmap)

        # Set alpha
        img = dragbitmap.ConvertToImage()
        if not img.HasAlpha():
            img.InitAlpha()
        for y in range(img.GetHeight()):
            for x in range(img.GetWidth()):
                pix = wx.Colour(img.GetRed(x, y), img.GetGreen(x, y),
                                img.GetBlue(x, y))
                img.SetAlpha(x, y, self.alpha)

        return img.ConvertToBitmap()

    def build_multiline(self, memdc, text, width=350, maxlines=5,
                        word_seps=" -;.-~:"):
        th, descent = memdc.GetFullTextExtent("W")[1:3]  # font height
        y = -(descent // 2)  # text start drawing pos
        height = th * (maxlines or 1)  # maximal string height (-1 means all)
        curline = p = wp = 0  # current line number; current point; wrap point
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
