# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Construct the base dataviewctrl for most of the higher level dataviewctrl
implementations in this package.
"""

import wx
import wx.dataview
from ablib.ui.scaling import dlu

from tmorganizer import conf, imglib

# ============================================================================ #


class Column:
    def __init__(
        self,
        label,
        width,
        align,
        getter,
        setter=None,
        typ="string",
        bmp_name=None,
    ):
        self.label = label
        self.width = width
        self.align = align
        self.getter = getter
        self.setter = setter
        self.typ = typ  # currently 'string' and 'bool' are supported
        self.bmp_name = bmp_name  # the name of the bitmap inside the imagelib


class Level:
    def __init__(
        self,
        pos=0,
        name="",
        data=None,
        parent=None,
        container=False,
        image=None,
    ):
        self.pos = pos  # the position of the level indentation (root is 0)
        self.name = name
        self.data = data  # the data object linked to this level
        self.parent = parent  # the parent level object
        self.container = container  # is it a container; True or False
        self.image = image

        self.children = []
        self.child_pos = 0  # the position of the level in parents children

    def is_container(self):
        return self.container

    def add_child(self, child):
        if not self.is_container():
            raise TypeError("Object isn't a container")
        self.children.append(child)
        child.child_pos = len(self.children) - 1

    def get_lowest_child(self):
        if self.children:
            return self.children[-1].get_lowest_child()
        return self

    def iter_all(self):
        for child in self.children:
            yield child
            if child.children:
                for subchild in child.iter_all():
                    yield subchild

    def iter_children(self):
        for child in self.children:
            yield child

    def right(self):
        try:
            return self.children[0]
        except IndexError:
            return

    def left(self):
        if self.parent:
            try:
                return self.parent.children[self.child_pos + 1]
            except IndexError:
                return self.parent.left()

    def before(self):
        pos = self.child_pos - 1
        if pos < 0:
            return self.parent
        level = self.parent.children[pos]
        while level.children:  # go up to the deepest level in branch
            level = level.children[-1]
        return level

    def after(self):
        level = self.right()
        if level:
            return level
        return self.left()


class BaseTreeModel(wx.dataview.PyDataViewModel):
    def __init__(self, data, columns):
        super().__init__()
        self.data = data  # instance of Level()
        self.columns = columns  # list of instances of Column()

        self.images = imglib.bundles()
        self.UseWeakRefs(True)

        self.item_to_level = self.ItemToObject
        self.level_to_item = self.ObjectToItem

    def GetColumnCount(self):
        """Overwrites original wx-method"""
        return len(self.columns)

    def GetColumnType(self, col):
        """Overwrites original wx-method"""
        return self.columns[col].typ

    def GetChildren(self, item, children):
        """Overwrites original wx-method"""
        level = self.data
        if item:
            level = self.item_to_level(item)
        if level.children:
            for child in level.children:
                children.append(self.level_to_item(child))
            return len(level.children)
        return 0

    def IsContainer(self, item):
        """Overwrites original wx-method"""
        if not item:
            return True

        level = self.item_to_level(item)
        return bool(level.is_container())

    def HasContainerColumns(self, item):
        """Overwrites original wx-method"""
        return True

    def GetParent(self, item):
        """Overwrites original wx-method"""
        if not item:
            return wx.dataview.NullDataViewItem

        level = self.item_to_level(item)
        if level.pos <= 1:
            return wx.dataview.NullDataViewItem
        else:
            return self.level_to_item(level.parent)

    def GetValue(self, item, col, only_text=False):
        """Overwrites original wx-method"""
        level = self.item_to_level(item)
        if not col:
            value = level.name  # level.name have the priority
            if not value:
                func = self.columns[col].getter
                value = func(level.data)
            if only_text:
                return value

            # Try to get the image from underlying data and if there is no
            # corresponding caller use the image from the level itself.
            if hasattr(level.data, "get_gui_img"):
                image = level.data.get_gui_img()
            else:
                image = level.image
            return wx.dataview.DataViewIconText(value, self.images[image])
        else:
            value = level.name  # level.name have the priority
            if not value:
                func = self.columns[col].getter
                value = func(level.data)
            if self.GetColumnType(col) == "bool":
                return bool(value)
            return value.replace("\n", conf.SYM_LINESEP)  # replace line seps

    # ========== #

    def get_str_value(self, item, col):
        if self.GetColumnType(col) == "string":
            return self.GetValue(item, col, only_text=True)
        return ""

    def recharge(self, data):
        self.data = data
        self.Cleared()  # this currently doesn't work under linux!


class BaseTree(wx.dataview.DataViewCtrl):
    def __init__(self, parent, style=wx.dataview.DV_MULTIPLE):
        super().__init__(parent, style=style)

        self.enable_grid_style(conf.opt["view/showGrid"])
        self.enable_zebra_style(conf.opt["view/showZebra"])

        self.pymodel = None  # instance of BaseTreeModel()
        self._sel = []

        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)
        self.Bind(wx.EVT_SCROLLWIN, self.win_scroll)

    # ========== #

    def SelectAll(self, raise_event=True):
        """Overwrites original wx-method"""
        super().SelectAll()
        if raise_event:
            self.post_selection_changed_event()

    def UnselectAll(self, raise_event=True):
        """Overwrites original wx-method"""
        super().UnselectAll()
        if raise_event:
            self.post_selection_changed_event()

    def GetSelections(self):
        """Overwrites original wx-method"""
        # Before call it, bind it to a class variable. It seems that currently
        # implicit calls inside other methods/functions will fail, especially
        # inside event callback functions.
        # e.g. => some_callback_func(self.GetSelections())
        self._sel = super().GetSelections()
        return self._sel

    def SetCurrentItem(self, item):
        """Overwrites original wx-method"""
        if "gtk3" not in wx.PlatformInfo:
            super().SetCurrentItem(item)
            return
        # wxGTK may assert "selection function has changed unexpectedly";
        # it is only a debug check, so suppress it.
        app = wx.GetApp()
        mode = app.GetAssertMode()
        app.SetAssertMode(wx.APP_ASSERT_SUPPRESS)
        try:
            super().SetCurrentItem(item)
        finally:
            app.SetAssertMode(mode)

    # ========== #

    def key_stroke(self, evt):
        key = evt.GetKeyCode()
        if evt.ControlDown():
            if key == ord("Q"):
                self.set_best_column_width()
            elif key == ord("A"):
                if not self.HasFlag(wx.dataview.DV_SINGLE):
                    if evt.ShiftDown():
                        self.UnselectAll()
                    else:
                        self.SelectAll()
        evt.Skip()

    def win_scroll(self, evt):
        if wx.GetMouseState().ControlDown():
            evt.SetOrientation(wx.HORIZONTAL)
        evt.Skip()

    # ========== #

    def update_model(self, model):
        if self.pymodel:
            # Clear all selections before update the model. Otherwise 'old'
            # selections can cause inpredictable errors!
            self.UnselectAll()

            # Remove old model
            del self.pymodel

        # Associate new model
        self.pymodel = model
        self.AssociateModel(self.pymodel)
        self.pymodel.DecRef()

    def create_columns(self, columns):
        for col, data in enumerate(columns):
            if not col:
                acol = self.AppendIconTextColumn(
                    data.label,
                    col,
                    width=dlu(self, data.width),
                    align=data.align,
                )
            elif data.typ == "bool":
                acol = self.AppendToggleColumn(
                    data.label,
                    col,
                    width=dlu(self, data.width),
                    mode=wx.dataview.DATAVIEW_CELL_ACTIVATABLE,
                    align=data.align,
                )
            else:
                acol = self.AppendTextColumn(
                    data.label,
                    col,
                    width=dlu(self, data.width),
                    align=data.align,
                )

            if data.bmp_name is not None:
                acol.SetBitmap(imglib.bundle(data.bmp_name))

    def is_container(self, item):
        return self.pymodel.IsContainer(item)

    def item_to_level(self, item):
        return self.pymodel.item_to_level(item)

    def items_to_levels(self, items):
        return dict(
            [(self.pymodel.item_to_level(item), item) for item in items]
        )

    def level_to_item(self, level):
        return self.pymodel.level_to_item(level)

    def levels_to_items(self, levels):
        return dict(
            [(self.pymodel.level_to_item(level), level) for level in levels]
        )

    def iter_tree(self, item=None):
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        for level in data.iter_all():
            yield self.pymodel.level_to_item(level), level

    def iter_children(self, item=None):
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        for level in data.iter_children():
            yield self.pymodel.level_to_item(level), level

    def iter_selection(self):
        for item in self.GetSelections():
            level = self.pymodel.item_to_level(item)
            yield item, level

    def iter_selection_tops(self):
        sel = self.GetSelections()
        for item in sel:
            parent = self.pymodel.GetParent(item)
            while parent != wx.dataview.NullDataViewItem:
                if parent not in sel:
                    parent = self.pymodel.GetParent(parent)
                else:
                    break
            if parent == wx.dataview.NullDataViewItem:
                level = self.pymodel.item_to_level(item)
                yield item, level

    def iter_selection_tree(self):
        items2levels = self.items_to_levels(self.GetSelections())
        for level, item in items2levels.items():
            yield item, level
            if level.children:
                for sublevel in level.iter_all():
                    if sublevel not in items2levels:
                        yield self.pymodel.level_to_item(sublevel), sublevel

    def post_selection_changed_event(self, item=None):
        if not item:
            item = wx.dataview.DataViewItem()
        evt = wx.dataview.DataViewEvent(
            wx.dataview.EVT_DATAVIEW_SELECTION_CHANGED.typeId,
            self,
            item,
        )
        evt.SetId(self.GetId())
        wx.PostEvent(self.GetEventHandler(), evt)

    def get_selected_item_rect(self, to_screen=False):
        item = self.get_selected_item()
        if not item:
            return wx.Rect()

        rect = self.GetItemRect(item)
        if to_screen:
            rect = self.GetItemRect(item)
            pos = self.ClientToScreen((rect.x, rect.y))
            rect.SetPosition(pos)

        return rect

    # ========== #

    def select_single(self, item, raise_event=True):
        self.UnselectAll(False)
        self.Select(item)
        self.SetCurrentItem(item)
        self.EnsureVisible(item)
        if raise_event:
            self.post_selection_changed_event(item)

    def select_to_data(self, data, unselect_others=False, raise_event=True):
        if unselect_others:
            self.UnselectAll(False)
        data = set(data)  # make a set, because it is more faster!
        for item, level in self.iter_tree():
            if level.data in data:
                self.Select(item)
        selitems = self.get_selected_items()
        if selitems:
            self.EnsureVisible(selitems[0])
        if raise_event:
            self.post_selection_changed_event()

    def unselect_single(self, item, raise_event=True):
        self.Unselect(item)
        if raise_event:
            self.post_selection_changed_event(item)

    def get_selected_item(self):
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return item

    def get_selected_items(self):
        return [item for item, level in self.iter_selection()]

    def get_selected_top_items(self):
        return [item for item, level in self.iter_selection_tops()]

    def get_selected_level(self):
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return self.pymodel.item_to_level(item)

    def get_selected_levels(self):
        return [level for item, level in self.iter_selection()]

    def get_selected_top_levels(self):
        return [level for item, level in self.iter_selection_tops()]

    def get_selected_level_data(self):
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return self.pymodel.item_to_level(item).data

    def get_selected_levels_data(self):
        return [level.data for item, level in self.iter_selection()]

    def get_selected_top_levels_data(self):
        return [level.data for item, level in self.iter_selection_tops()]

    # ========== #

    def expand_all(self, item=None):
        item and self.Expand(item)
        for subitem, level in self.iter_tree(item):
            if level.children:
                self.Expand(subitem)

    def expand_selection(self):
        for subitem, level in self.iter_selection_tops():
            if level.children:
                self.expand_all(subitem)

    def collapse_all(self, item=None):
        item and self.Collapse(item)
        for subitem, level in self.iter_tree(item):
            if level.children:
                self.Collapse(subitem)

    def collapse_selection(self):
        for subitem, level in self.iter_selection_tops():
            if level.children:
                self.Collapse(subitem)

    def refresh_tree(self, item=None):
        item and self.pymodel.ItemChanged(item)
        for subitem, level in self.iter_tree(item):
            self.pymodel.ItemChanged(subitem)

    def refresh_tree_selection(self):
        items2levels = self.items_to_levels(self.GetSelections())
        for level, item in items2levels.items():
            self.pymodel.ItemChanged(item)
            for subitem, level in self.iter_tree(item):
                if level not in items2levels:
                    self.pymodel.ItemChanged(subitem)

    def refresh_item(self, item):
        self.pymodel.ItemChanged(item)

    def ensure_visible_at_display_line(self, item, lineno=3):
        self.EnsureVisible(self.get_last_top_expanded_item())
        self.EnsureVisible(item)
        self.ScrollLines(-lineno)

    def get_first_item(self, item=None):
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        if data.children:
            return self.pymodel.level_to_item(data.children[0])
        return self.pymodel.level_to_item(data)

    def get_first_visible_item(self):
        item, col = self.HitTest(wx.Point(0, 0))
        return item

    def get_last_visible_item(self):
        size = self.GetClientSize()
        item, col = self.HitTest(wx.Point(0, size.height))
        if not item:
            return self.get_last_item()
        return item

    def get_last_item(self, item=None):
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        return self.pymodel.level_to_item(data.get_lowest_child())

    def get_last_top_item(self):
        data = self.pymodel.data
        children = data.children
        if children:
            data = children[-1]
        return self.pymodel.level_to_item(data)

    def get_last_top_expanded_item(self):
        item = self.get_last_top_item()
        while self.IsExpanded(item):
            data = self.pymodel.item_to_level(item)
            if not data.children:
                break
            item = self.pymodel.level_to_item(data.children[-1])
        return item

    # ========== #

    def theme_changed(self):
        """Adapt the images to the current theme"""
        if self.pymodel:
            self.pymodel.images = imglib.bundles()
            self.refresh_tree()

    def enable_grid_style(self, state=True):
        style = self.GetWindowStyleFlag()
        extrastyle = wx.dataview.DV_HORIZ_RULES | wx.dataview.DV_VERT_RULES
        if state:
            style = style | extrastyle
            self.SetWindowStyleFlag(style)
        elif self.HasFlag(extrastyle):
            self.ToggleWindowStyle(extrastyle)

    def enable_zebra_style(self, state=True):
        style = self.GetWindowStyleFlag()
        extrastyle = wx.dataview.DV_ROW_LINES
        if state:
            style = style | extrastyle
            self.SetWindowStyleFlag(style)
        elif self.HasFlag(extrastyle):
            self.ToggleWindowStyle(extrastyle)

    def set_best_column_width(self):
        for col in self.GetColumns():
            col.SetWidth(wx.COL_WIDTH_AUTOSIZE)
            # Ensure maxsize isn't exceeded and
            # set real (else EnsureVisible is very slow)
            col.SetWidth(min(col.GetWidth(), dlu(self, conf.MAX_COL_WIDTH)))
