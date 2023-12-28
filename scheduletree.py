# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        scheduletree.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Constructs the specific schedule treectrl for displaying the tmodata project
tree.

"""

import wx
import datetime

import hhCurry

import tmoglob
import tmoimg
import tmodata
import basetree
import allocdlg
import conflictdlg


_columns = [
    # label, width, alignment, getter
    basetree.Column(_("Title"), 420, 0,
        lambda a:a.get_trimmed_title(1)),
    basetree.Column(_("Scheme"), 100, 0,
        lambda a:a.scheme),
    basetree.Column(_("Length"), 80, wx.ALIGN_CENTER,
        lambda a:a.get_minutes_str()),
    basetree.Column(_("Type"), 80, wx.ALIGN_CENTER,
        lambda a:a.get_type_str()),
    basetree.Column(_("Student"), 120, wx.ALIGN_RIGHT,
        lambda a:a.get_name_str()),
    basetree.Column(_("Assistants"), 120, 0,
        lambda a:a.get_assistants_str()),
    basetree.Column(_("Study no."), 50, wx.ALIGN_RIGHT,
        lambda a:isinstance(a, tmodata.JNode) and str(a.study or "") or "",
        bmp=r"study"),
    basetree.Column(_("Study closed"), 35, wx.ALIGN_CENTER,
        lambda a:isinstance(a, tmodata.JNode) and a.sdone or False,
        setter=lambda a, v:setattr(a, 'sdone', v),
        typ="bool",
        bmp="sdone"),
    basetree.Column(_("Exercise done"), 35, wx.ALIGN_CENTER,
        lambda a:isinstance(a, tmodata.JNode) and a.edone or False,
        setter=lambda a, v:setattr(a, 'edone', v),
        typ="bool",
        bmp="edone"),
    basetree.Column(_("Notified at"), 100, wx.ALIGN_CENTER,
        lambda a:a.is_notified_str()),
    basetree.Column(_("Comment"), 100, 0,
        lambda a:a.comment,
        bmp="comment"),
    ]

#=============================================================================#
# misc helper functions

def get_aagent(data):
    if isinstance(data, tmodata.AllocationAgent):
        return data
    elif isinstance(data, tmodata.Student):
        return tmodata.AllocationAgent(data, None)
    else:
        student = tmodata.get_student2node(data)
        return tmodata.AllocationAgent(student, data)

#=============================================================================#

class TreeModel(basetree.BaseTreeModel):
    def __init__(self, data, columns, mainwin):
        super().__init__(data, columns)
        self.mainwin = mainwin  # mainwin; must be instance of tmogui.TMOWin

    def IsEnabled(self, item, col):
        level = self.ItemToLevel(item)
        coldata = self.columns[col]
        if coldata.typ == "bool":
            return not (level.is_container() or not level.data.study)
        return True

    def GetAttr(self, item, col, attr):
        level = self.ItemToLevel(item)
        color = level.data.get_textcolor()
        attr.SetColour(color)
        #attr.SetBackgroundColour("Yellow")
        if level.pos == 1:
            attr.SetBold(True)
        return True

    def SetValue(self, value, item, col):
        level = self.ItemToLevel(item)
        if not level.is_container():
            coldata = self.columns[col]
            if coldata.typ == "bool" and level.data.study:
                func = self.columns[col].setter
                func(level.data, bool(value))
                self.mainwin.UpdateMainView(tree=False, alist=False)
                self.mainwin.SetModify(True)
                return True
        return False

#=============================================================================#

class DragImage(wx.DragImage):
    def __init__(self, parent, data, item):
        self.parent = parent
        self.data = data  # tmodata.AllocationAgent object
        self.item = item  # from ListCtrl or DataViewCtrl

        self.from_outside = isinstance(self.parent, wx.ListCtrl)
        self.textcolor = wx.Colour("Black")
        self.textcolor_msg = wx.Colour(225, 0, 0)
        self.bordercolor = wx.Colour("Blue")
        self.backcolor = wx.Colour(255, 215, 0)

        self.font = self.parent.GetFont().Bold()
        self.pen = wx.Pen(self.bordercolor)

        self.alpha = 255
        self.bitmap = self.create_bmp()
        self.bitmapsize = self.bitmap.GetSize()

        self.move_calls = 0

        super().__init__(self.bitmap)#, wx.Cursor(wx.CURSOR_HAND))

    #=========================================================================#
    # necessary, because of a flicker bug at top-left screen corner

    def Move(self, *args, **kwargs):
        self.move_calls += 1
        if self.move_calls > 5:
            self.Show()  # make an automatical, delayed SHOW
        super().Move(*args, **kwargs)

    def Hide(self):
        self.move_calls = 0
        super().Hide()

    #=========================================================================#

    def create_bmp(self):
        student = self.data.s
        node = self.data.n
        name = student.get_name_str() or node.get_name_str() or "?"

        # extract text from student
        availability = _("Not in student list!")
        details = ""
        allocmsg = ""
        if student:
            groups = student.get_groups_str()
            availability = "{}: {}".format(_("Group"), groups)

            # build details
            if tmoglob.opt["display/detailsAtDnd"]:
                prio = student.get_aprio_str()
                smode = student.get_smode_str()
                absences = student.get_absences_str()
                details += "\n"
                details += _("Allocation:")
                details += " {} '{}',".format(_("Priority"), prio)
                details += " {} '{}'".format(_("S-Mode"), smode)
                if absences:
                    details += "\n{}: {}".format(_("Absences"), absences)

                if student.amsg:
                    allocmsg = "{}: {}".format(_("Message"), student.amsg)

        # extract text from node
        assistants = node and node.get_assistants_str() or ""
        if not self.from_outside and assistants:
            name += " + {}".format(assistants)

        text = "{}\n{}{}".format(name, availability, details)

        # get proper student bitmap
        if not self.from_outside and assistants:
            path = "group-male_female"
        elif student and student.is_female():
            path = r"student-female"
        elif student and student.is_male():
            path = r"student-male"
        else:
            path = r"student"
        bmp = tmoimg.bmp(path, bool(not student))

        # combine all to a bitmap
        memdc = wx.MemoryDC()
        memdc.SetFont(self.font)

        text = self.build_multiline(memdc, text, maxlines=-1)

        space = 5
        textw, texth = memdc.GetFullMultiLineTextExtent(text)[:2]
        text2w, text2h = (0, 0)
        if details and allocmsg:
            allocmsg_multi = self.build_multiline(memdc, allocmsg, textw)
            text2w, text2h = memdc.GetFullMultiLineTextExtent(allocmsg_multi)[:2]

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

        # set alpha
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

        # build the lines and calculate the text heigth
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

#=============================================================================#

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

        # the data object is not in use for the implemented dnd-support in this
        # modul, but it is necessary to define for a correct functionality
        self.dataobj = wx.CustomDataObject("NotInUse")
        self.SetData(self.dataobj)


class TreeDropTarget(wx.DropTarget):
    def __init__(self, parent):
        super().__init__()
        self.parent = parent
        self.is_outside = isinstance(self.parent, wx.ListCtrl)
        self.is_ctrl_down = False

        # the data object is not in use for the implemented dnd-support in this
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

        # make the drag-over operation catchable with an event
        event = DragAndDropEvent(myEVT_DRAG_OVER, self.parent.GetId(),
            item, point, self.is_outside, self.is_ctrl_down)
        event.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(event)

        if event_handler and event.IsAllowed():
            return defResult
        return wx.DragNone

    def OnDrop(self, x, y):
        point = wx.Point(x, y)
        hitpoint = wx.Point(x, y-self.parent.GetHeaderHeight())
        item, col = self.parent.HitTest(hitpoint)

        # make the drop operation catchable with an event
        event = DragAndDropEvent(myEVT_DROP, self.parent.GetId(),
            item, point, False, self.is_ctrl_down)
        event.SetEventObject(self.parent)
        event_handler = self.parent.GetEventHandler().ProcessEvent(event)

        if event_handler and event.IsAllowed():
            return True
        return False

    def OnData(self, x, y, defResult):
        # this method is not in use for the implemented dnd-support in this
        # modul, but it is necessary to define for a correct functionality
        return defResult


#=============================================================================#

class ScheduleTree(basetree.BaseTree):
    def __init__(self, parent, mainwin):
        super().__init__(parent)

        self.parent = parent
        self.mainwin = mainwin
        self.dragimage = None

        self.CreateColumns(_columns)
        self.AssociateModel(TreeModel(basetree.Level(), _columns, self.mainwin))

        # set drop target
        dtarget = TreeDropTarget(self)
        self.SetDropTarget(dtarget)

        self.Bind(wx.dataview.EVT_DATAVIEW_ITEM_BEGIN_DRAG, self.OnBeginDrag)
        self.Bind(EVT_DRAG_OVER, self.OnDragOver)
        self.Bind(EVT_DROP, self.OnDrop)

    #=========================================================================#

    def UpdateTree(self, meetings):
        # fill function
        def fill_levels(level, datalist):
            for node in datalist:
                # build attributes
                name = ""  # always emtpy on schedule tree!
                mnemonic = ""
                if node.get_block():
                    mnemonic += "-block"

                if isinstance(node, tmodata.MNode):
                    container = True
                    color = None
                    image = tmoimg.num(r"mnode"+mnemonic)
                elif isinstance(node, tmodata.FNode):
                    container = True
                    color = None
                    image = tmoimg.num(r"node"+mnemonic)
                elif isinstance(node, tmodata.JNode):
                    container = False
                    color = None
                    if node.children:
                        image = tmoimg.num(r"jnode-std"+mnemonic)
                        container = True
                    elif isinstance(node.parent, tmodata.JNode):
                        if node.pos == 0:
                            image = tmoimg.num(r"jnode-room2"+mnemonic)
                        else:
                            image = tmoimg.num(r"jnode-room3"+mnemonic)
                    else:
                        image = tmoimg.num(r"jnode-std"+mnemonic)
                else:
                    raise Exception("Wrong type of data!")

                # build level object
                sublevel = basetree.Level(level.pos+1, name, node,
                    level, container, color, image)
                level.add_child(sublevel)

                # go one level deeper
                fill_levels(sublevel, node.children)

        # create the intermediate tree model structure
        lev0 = basetree.Level(0, container=True)
        fill_levels(lev0, meetings)

        # recharge tree
        self.pymodel.Recharge(lev0)

        # smart tree expanding (dependent to folding options)
        self.SmartExpand()

    def SmartExpand(self):
        collaps_dt = datetime.datetime.today() - datetime.timedelta(
            tmoglob.opt["display/foldExpiredMtg"][1])
        for item, level in self.IterChildren():
            self.ExpandAll(item)  # first expand all!
            meeting = level.data
            if tmoglob.opt["display/foldExpiredMtg"][0] and \
                 meeting.get_dt() < collaps_dt:
                self.Collapse(item)  # collapse again
            elif tmoglob.opt["display/foldBlckMtg"] and \
                 meeting.get_block():
                self.Collapse(item)  # collapse again

    #=========================================================================#

    def IsDragging(self):
        return bool(self.dragimage)

    def OnBeginDrag(self, event):
        srcwin = event.GetEventObject()
        if srcwin == self:
            item = event.GetItem()
            level = self.ItemToLevel(item)
            aagent = get_aagent(level.data)
            if aagent.n.is_empty():
                return
        else:
            item = event.GetIndex()
            aagent = srcwin.GetDataFromIndex(item)

        self.SetFocus()
        self.UnselectAll()

        dragsrc = TreeDropSource(srcwin)

        self.dragimage = DragImage(srcwin, aagent, item)
        point = 0, self.dragimage.get_size().height
        self.dragimage.BeginDrag(point, srcwin, fullScreen=True)

        # Show is done automatical within DragImage. Move, because of a bug,
        # that flicker the window at top-left screen corner when start dragging
        #self.dragimage.Show()

        result = dragsrc.DoDragDrop(flags=wx.Drag_AllowMove)

        self.dragimage.Hide()
        self.dragimage.EndDrag()
        self.dragimage = None

        self.Refresh()

    def OnDragOver(self, event):
        item = event.GetItem()
        point = event.GetPoint()
        from_outside = event.IsFromOutside()
        srcwin = event.GetEventObject()

        # calc dragimage moving point, because the dragimage is connected
        # with the original source window
        cpoint = point + (srcwin.GetScreenPosition() -
            self.dragimage.parent.GetScreenPosition())

        self.dragimage.Move(cpoint)  # show and update dragimage
        if from_outside or not item.IsOk():
            if from_outside:
                # refresh the info panels dependent to name in allocation list
                sel = self.mainwin.allocationlist.GetSelections()
                if self.mainwin.globsel.get("alist") != sel:
                    self.mainwin.globsel = {"alist":sel}
                    self.mainwin.UpdateMainView(tree=False, alist=False)
            event.Veto()
            return

        # highlight item and ensure it is expanded
        if self.IsContainer(item) and not self.IsExpanded(item):
            self.ExpandAll(item)
        if not self.IsSelected(item):
            self.SelectSingle(item, raise_event=False)

        # refresh the info panels dependent to name in schedule tree
        sel = self.GetSelectedLevelsData()
        if self.mainwin.globsel.get("tree") != sel:
            self.mainwin.globsel = {"tree":sel}
            self.mainwin.UpdateMainView(tree=False, alist=False)

        # scroll up or down, if it's necessary
        w, h = self.GetSize()
        if point.y < 30:
            self.ScrollLines(-1)
        elif point.y > h-30:
            self.ScrollLines(1)

        # validate drag data and allow moving
        level = self.ItemToLevel(item)
        aagent = get_aagent(level.data)
        if not self.IsValidDropData(aagent):
            event.Veto()

    def OnDrop(self, event):
        self.dragimage.Hide()

        item = event.GetItem()
        point = event.GetPoint()
        is_ctrl_down = event.IsCtrlDown()
        level = self.ItemToLevel(item)

        aagent = get_aagent(level.data)
        if not self.dragimage.from_outside and \
             (tmoglob.opt["display/popupAtDnd"] or is_ctrl_down):
            self.OnDropPopupMenu(point, aagent, item)
        else:
            self.ApplyDropData(aagent, item)

    def OnDropPopupMenu(self, point, aagent, item):
        dragdata = self.dragimage.data
        args = (aagent, item)

        popupmenu = wx.Menu()

        item = wx.MenuItem(popupmenu, -1, _("Swap students and assistants"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, hhCurry.fix(
            self.ApplyDropData, *(args+(1,))), item)

        item = wx.MenuItem(popupmenu, -1, _("Swap students only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, hhCurry.fix(
            self.ApplyDropData, *(args+(2,))), item)

        item = wx.MenuItem(popupmenu, -1, _("Swap assistants only"))
        popupmenu.Append(item)
        self.Bind(wx.EVT_MENU, hhCurry.fix(
            self.ApplyDropData, *(args+(3,))), item)

        # collect allocation agents and further menu items
        aagents = [get_aagent(s) for s in ([dragdata.n.get_student()] +
            dragdata.n.get_assistant_students()) if s]
        if aagents:
            popupmenu.AppendSeparator()
            for a in aagents:
                item = wx.MenuItem(popupmenu, -1,
                    _("Allocate '{name}' new").format(name=a.s.get_name_str()))
                popupmenu.Append(item)
                self.Bind(wx.EVT_MENU, hhCurry.fix(
                    self.ApplyDropData, *(args+(a,))), item)

        self.PopupMenu(popupmenu, point)
        popupmenu.Destroy()

    #=========================================================================#

    def UpdateNode(self, srcnode, dstnode):
        dstnode.typ = srcnode.typ
        dstnode.name = srcnode.name
        dstnode.assistants = srcnode.assistants
        if isinstance(dstnode, tmodata.JNode):
            dstnode.study = srcnode.study

        # reset notify state too, if a future-date is changed
        if dstnode.is_dt_in_future():
            dstnode.notified = []

        # update relation buffer to choosen node typ
        atype_rel = tmoglob.p.properties["categories"].atype_rel
        rid = dstnode.get_relation_id()
        atype_rel[rid] = srcnode.typ
        return True

    def SwapNodes(self, srcnode, dstnode, dropmode=0):
        # build temp nodes for checking
        node1 = srcnode.get_deepcopy()
        node2 = dstnode.get_deepcopy()

        # preset temp node swaping and swap mode
        if dropmode in (0, 1):
            node1.name, node2.name = node2.name, node1.name
            node1.assistants, node2.assistants = \
                node2.assistants, node1.assistants
            swapmode = ["name", "assistants", "study", "sdone", "edone",
                "notified"]
        elif dropmode == 2:
            node1.name, node2.name = node2.name, node1.name
            swapmode = ["name", "study", "sdone", "edone", "notified"]
        elif dropmode == 3:
            node1.assistants, node2.assistants = \
                node2.assistants, node1.assistants
            swapmode = ["assistants"]
        else:
            raise Exception("Wrong drop mode")

        # check and show warnings in an dialog if there are one
        if not conflictdlg.DoFindConflicts(self.parent, node1, node2,
             ask_before_swap=tmoglob.opt["display/askAtSwap"]):
            return False

        # do swap with according swap mode
        tmoglob.p.meetings.swap(srcnode, dstnode, swapmode)

        # reset notify states too, if future-dates are changed
        for node in (srcnode, dstnode):
            if node.is_dt_in_future():
                node.notified = []

        # update node types from relation buffer
        atype_rel = tmoglob.p.properties["categories"].atype_rel
        for node in (srcnode, dstnode):
            rid = node.get_relation_id()
            if rid in atype_rel:
                node.typ = atype_rel[rid]
        return True

    def ApplyDropData(self, dropdata, dropitem, dropmode=0):
        dragdata = self.dragimage.data
        if isinstance(dropmode, tmodata.AllocationAgent):
            dragdata = dropmode

        # set from allocation list or copy inside the schedule tree
        if self.dragimage.from_outside or dragdata == dropmode:
            dlg = allocdlg.AllocDialog(self.mainwin, dragdata, dropdata)
            if dlg.ShowModal() != wx.ID_OK:
                return

            newnode = dlg.GetNode()
            if not self.UpdateNode(newnode, dropdata.n):
                return

        # swap inside the schedule tree
        else:
            if not self.SwapNodes(dragdata.n, dropdata.n, dropmode):
                return
            self.RefreshItem(self.dragimage.item)

        # reset quick access buffers
        tmoglob.p.meetings.reset_all()

        # set modify state, update allocationlist and refresh tree items
        self.RefreshItem(dropitem)
        self.mainwin.UpdateMainView(tree=False)
        self.mainwin.SetModify(True)

    def IsValidDropData(self, dropdata):
        dragdata = self.dragimage.data
        dragstudent = dragdata.s
        dropstudent = dropdata.s

        if not self.dragimage.from_outside and dragdata.n == dropdata.n:
            return False
        elif self.dragimage.from_outside and not tmoglob.opt["warning/absences"] \
             and dragstudent.get_absence(dropdata.n.get_dt()):
            return False

        return True

if __name__ == '__main__' :
    pass

