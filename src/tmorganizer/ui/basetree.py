"""The base tree of the trees in this package."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast, override

import wx
import wx.dataview
from ablib.ui.scaling import dlu

from tmorganizer import conf
from tmorganizer.ui import imglib

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from tmorganizer.core.units import Node
    from tmorganizer.ui.panels.schedulepanel import SchedulePanel

# ============================================================================ #
# Tree base classes


class Column:
    """Column of a tree: label, width, alignment and value accessors."""

    def __init__(
        self,
        label: str,
        width: int,
        align: wx.Alignment,
        getter: Callable[[Node], object],
        setter: Callable[[Node, bool], object] | None = None,
        typ: str = "string",
        bmp_name: str | None = None,
    ) -> None:
        """Set the properties of the column.

        ``getter`` and ``setter`` read and change the value of a node. ``typ``
        is the value type, 'string' or 'bool'. ``bmp_name`` is the header image
        in :data:`tmorganizer.ui.imglib`.
        """
        self.label = label
        self.width = width
        self.align = align
        self.getter = getter
        self.setter = setter
        self.typ = typ  # currently 'string' and 'bool' are supported
        self.bmp_name = bmp_name  # the name of the bitmap inside the imagelib


class Level:
    """Tree item that links a data object to its position in the tree."""

    def __init__(
        self,
        pos: int = 0,
        name: str = "",
        data: Node | None = None,
        parent: Level | None = None,
        container: bool = False,
        image: int | None = None,
    ) -> None:
        """Set the position and content; the item starts without children.

        ``pos`` is the indentation level; the root is 0. Without ``name``, the
        column getters provide the text. Only a ``container`` may have children.
        ``image`` is used if ``data`` has none.
        """
        self.pos = pos  # the position of the level indentation (root is 0)
        self.name = name
        self.data = data  # the data object linked to this level
        self.parent = parent  # the parent level object
        self.container = container  # is it a container; True or False
        self.image = image

        self.children: list[Level] = []
        self.child_pos = 0  # the position of the level in parents children

    # ========== #

    def is_container(self) -> bool:
        return self.container

    def get_data(self) -> Node:
        """Return the data object; only the root level has none.

        Raise :exc:`ValueError` if there is none.
        """
        if self.data is None:
            raise ValueError("The level has no data.")
        return self.data

    def add_child(self, child: Level) -> None:
        """Append ``child``; raise :exc:`TypeError` if this is no container."""
        if not self.is_container():
            raise TypeError("Object isn't a container")
        self.children.append(child)
        child.child_pos = len(self.children) - 1

    def get_lowest_child(self) -> Level:
        """Return the last level in this branch, or this level."""
        if self.children:
            return self.children[-1].get_lowest_child()
        return self

    def iter_all(self) -> Iterator[Level]:
        """Yield all levels below this one, depth first."""
        for child in self.children:
            yield child
            if child.children:
                yield from child.iter_all()

    def iter_children(self) -> Iterator[Level]:
        yield from self.children

    def right(self) -> Level | None:
        """Return the first child, or `None`."""
        try:
            return self.children[0]
        except IndexError:
            return None

    def left(self) -> Level | None:
        """Return the next sibling, or the next sibling of an ancestor."""
        if self.parent:
            try:
                return self.parent.children[self.child_pos + 1]
            except IndexError:
                return self.parent.left()
        return None

    def before(self) -> Level | None:
        """Return the level shown above this one."""
        pos = self.child_pos - 1
        if pos < 0 or self.parent is None:
            return self.parent
        level = self.parent.children[pos]
        while level.children:  # go up to the deepest level in branch
            level = level.children[-1]
        return level

    def after(self) -> Level | None:
        """Return the level shown below this one."""
        level = self.right()
        if level:
            return level
        return self.left()


class BaseTreeModel(wx.dataview.PyDataViewModel):
    """Data model of a tree built from Level objects."""

    def __init__(self, data: Level, columns: tuple[Column, ...]) -> None:
        super().__init__()
        self.data = data  # instance of Level()
        self.columns = columns  # list of instances of Column()

        self.images = imglib.bundles()
        self.UseWeakRefs(True)

    # ========== #

    @override
    def GetChildren(
        self,
        item: wx.dataview.DataViewItem,
        children: wx.dataview.DataViewItemArray,
    ) -> int:
        """Override the original wx method."""
        level = self.data
        if item:
            level = self.item_to_level(item)
        if level.children:
            for child in level.children:
                children.append(self.level_to_item(child))
            return len(level.children)
        return 0

    @override
    def IsContainer(self, item: wx.dataview.DataViewItem) -> bool:
        """Override the original wx method."""
        if not item:
            return True

        level = self.item_to_level(item)
        return bool(level.is_container())

    @override
    def HasContainerColumns(self, item: wx.dataview.DataViewItem) -> bool:
        """Override the original wx method."""
        return True

    @override
    def GetParent(
        self, item: wx.dataview.DataViewItem
    ) -> wx.dataview.DataViewItem:
        """Override the original wx method."""
        if not item:
            return wx.dataview.NullDataViewItem

        level = self.item_to_level(item)
        if level.pos <= 1 or level.parent is None:
            return wx.dataview.NullDataViewItem
        else:
            return self.level_to_item(level.parent)

    @override
    def GetValue(
        self, item: wx.dataview.DataViewItem, col: int, only_text: bool = False
    ) -> str | bool | wx.dataview.DataViewIconText:
        """Override the original wx method."""
        level = self.item_to_level(item)
        if not col:
            value = level.name  # level.name has priority
            if not value:
                func = self.columns[col].getter
                value = str(func(level.get_data()))
            if only_text:
                return value

            # Prefer the image of the underlying data to the level's own.
            if level.data is not None:
                image = level.data.get_gui_img()
            else:
                image = level.image
            bmp = wx.BitmapBundle() if image is None else self.images[image]
            return wx.dataview.DataViewIconText(value, bmp)
        else:
            value = level.name  # level.name has priority
            if not value:
                func = self.columns[col].getter
                result = func(level.get_data())
                if self.get_column_type(col) == "bool":
                    return bool(result)
                value = str(result)
            elif self.get_column_type(col) == "bool":
                return bool(value)
            return value.replace("\n", conf.SYM_LINESEP)  # replace line seps

    # ========== #

    def get_column_count(self) -> int:
        """Return the number of columns."""
        return len(self.columns)

    def get_column_type(self, col: int) -> str:
        """Return the value type of column ``col``."""
        return self.columns[col].typ

    def item_to_level(self, item: wx.dataview.DataViewItem) -> Level:
        return cast("Level", self.ItemToObject(item))

    def level_to_item(self, level: Level) -> wx.dataview.DataViewItem:
        return self.ObjectToItem(level)

    def get_str_value(self, item: wx.dataview.DataViewItem, col: int) -> str:
        """Return the text of a string column, else an empty string."""
        if self.get_column_type(col) == "string":
            return str(self.GetValue(item, col, only_text=True))
        return ""

    def recharge(self, data: Level) -> None:
        """Replace the root level and reload the tree."""
        self.data = data
        self.Cleared()  # this currently doesn't work on Linux!


class BaseTree(wx.dataview.DataViewCtrl):
    """Multi-selection tree with helpers for levels, selection and styles."""

    # Set by update_model, which subclasses call at construction.
    pymodel: BaseTreeModel

    def __init__(
        self, parent: SchedulePanel, style: int = wx.dataview.DV_MULTIPLE
    ) -> None:
        super().__init__(parent, style=style)

        self.enable_grid_style(conf.opt["view/showGrid"])
        self.enable_zebra_style(conf.opt["view/showZebra"])

        self._sel = wx.dataview.DataViewItemArray()

        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)
        self.Bind(wx.EVT_SCROLLWIN, self.win_scroll)

    # ========== #

    @override
    def SelectAll(self, raise_event: bool = True) -> None:
        """Override the original wx method."""
        super().SelectAll()
        if raise_event:
            self.post_selection_changed_event()

    @override
    def UnselectAll(self, raise_event: bool = True) -> None:
        """Override the original wx method."""
        super().UnselectAll()
        if raise_event:
            self.post_selection_changed_event()

    @override
    def GetSelections(self) -> wx.dataview.DataViewItemArray:
        """Override the original wx method."""
        # Before calling it, bind it to a class variable. It seems that
        # implicit calls inside other methods/functions will fail, especially
        # inside event callback functions.
        # e.g. => some_callback_func(self.GetSelections())
        self._sel = super().GetSelections()
        return self._sel

    @override
    def SetCurrentItem(self, item: wx.dataview.DataViewItem) -> None:
        """Override the original wx method."""
        if "gtk3" not in wx.PlatformInfo:
            super().SetCurrentItem(item)
            return
        # wxGTK may assert "selection function has changed unexpectedly";
        # it is only a debug check, so suppress it.
        app = wx.GetApp()
        if not isinstance(app, wx.App):
            super().SetCurrentItem(item)
            return
        mode = app.GetAssertMode()
        app.SetAssertMode(wx.APP_ASSERT_SUPPRESS)
        try:
            super().SetCurrentItem(item)
        finally:
            app.SetAssertMode(mode)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Fit columns with Ctrl+Q; (un)select all with Ctrl(+Shift)+A."""
        key = evt.GetKeyCode()
        if evt.ControlDown():
            if key == ord("Q"):
                self.set_best_column_width()
            elif key == ord("A") and not self.HasFlag(wx.dataview.DV_SINGLE):
                if evt.ShiftDown():
                    self.UnselectAll()
                else:
                    self.SelectAll()
        evt.Skip()

    def win_scroll(self, evt: wx.ScrollWinEvent) -> None:
        """Scroll horizontally while Ctrl is down."""
        if wx.GetMouseState().ControlDown():
            evt.SetOrientation(wx.HORIZONTAL)
        evt.Skip()

    # ========== #

    def update_model(self, model: BaseTreeModel) -> None:
        """Replace the model; clears the selection first."""
        if getattr(self, "pymodel", None) is not None:
            # Clear all selections before updating the model. Otherwise 'old'
            # selections can cause unpredictable errors!
            self.UnselectAll()

            del self.pymodel

        # Associate new model
        self.pymodel = model
        self.AssociateModel(self.pymodel)
        self.pymodel.DecRef()

    def create_columns(self, columns: tuple[Column, ...]) -> None:
        """Append the columns; the first one shows an icon."""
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

    def is_container(self, item: wx.dataview.DataViewItem) -> bool:
        return self.pymodel.IsContainer(item)

    def item_to_level(self, item: wx.dataview.DataViewItem) -> Level:
        return self.pymodel.item_to_level(item)

    def items_to_levels(
        self, items: Iterable[wx.dataview.DataViewItem]
    ) -> dict[Level, wx.dataview.DataViewItem]:
        return {self.pymodel.item_to_level(item): item for item in items}

    def level_to_item(self, level: Level) -> wx.dataview.DataViewItem:
        return self.pymodel.level_to_item(level)

    def levels_to_items(
        self, levels: Iterable[Level]
    ) -> dict[wx.dataview.DataViewItem, Level]:
        return {self.pymodel.level_to_item(level): level for level in levels}

    def iter_tree(
        self, item: wx.dataview.DataViewItem | None = None
    ) -> Iterator[tuple[wx.dataview.DataViewItem, Level]]:
        """Yield (item, level) for all levels below ``item`` or the root."""
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        for level in data.iter_all():
            yield self.pymodel.level_to_item(level), level

    def iter_children(
        self, item: wx.dataview.DataViewItem | None = None
    ) -> Iterator[tuple[wx.dataview.DataViewItem, Level]]:
        """Yield (item, level) for the children of ``item`` or the root."""
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        for level in data.iter_children():
            yield self.pymodel.level_to_item(level), level

    def iter_selection(
        self,
    ) -> Iterator[tuple[wx.dataview.DataViewItem, Level]]:
        """Yield (item, level) for the selected items."""
        for item in self.GetSelections():
            level = self.pymodel.item_to_level(item)
            yield item, level

    def iter_selection_tops(
        self,
    ) -> Iterator[tuple[wx.dataview.DataViewItem, Level]]:
        """Yield (item, level) for selected items with no selected ancestor."""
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

    def iter_selection_tree(
        self,
    ) -> Iterator[tuple[wx.dataview.DataViewItem, Level]]:
        """Yield (item, level) for the selected items and their descendants."""
        items2levels = self.items_to_levels(self.GetSelections())
        for level, item in items2levels.items():
            yield item, level
            if level.children:
                for sublevel in level.iter_all():
                    if sublevel not in items2levels:
                        yield self.pymodel.level_to_item(sublevel), sublevel

    def post_selection_changed_event(
        self, item: wx.dataview.DataViewItem | None = None
    ) -> None:
        """Post a selection changed event for ``item``."""
        if not item:
            item = wx.dataview.DataViewItem()
        evt = wx.dataview.DataViewEvent(
            wx.dataview.EVT_DATAVIEW_SELECTION_CHANGED.typeId,
            self,
            item,
        )
        evt.SetId(self.GetId())
        wx.PostEvent(self.GetEventHandler(), evt)

    def get_selected_item_rect(self, to_screen: bool = False) -> wx.Rect:
        """Return the rectangle of the selected item, or an empty one."""
        item = self.get_selected_item()
        if not item:
            return wx.Rect()

        rect = self.GetItemRect(item)
        if to_screen:
            pos = self.ClientToScreen((rect.x, rect.y))
            rect.SetPosition(pos)

        return rect

    # ========== #

    def select_single(
        self, item: wx.dataview.DataViewItem, raise_event: bool = True
    ) -> None:
        """Select only ``item`` and make it current and visible."""
        self.UnselectAll(False)
        self.Select(item)
        self.SetCurrentItem(item)
        self.EnsureVisible(item)
        if raise_event:
            self.post_selection_changed_event(item)

    def select_to_data(
        self,
        data: Iterable[Node],
        unselect_others: bool = False,
        raise_event: bool = True,
    ) -> None:
        """Select the items whose data is in ``data``."""
        if unselect_others:
            self.UnselectAll(False)
        wanted = set(data)  # a set is faster
        for item, level in self.iter_tree():
            if level.data in wanted:
                self.Select(item)
        selitems = self.get_selected_items()
        if selitems:
            self.EnsureVisible(selitems[0])
        if raise_event:
            self.post_selection_changed_event()

    def unselect_single(
        self, item: wx.dataview.DataViewItem, raise_event: bool = True
    ) -> None:
        """Unselect ``item``."""
        self.Unselect(item)
        if raise_event:
            self.post_selection_changed_event(item)

    def get_selected_item(self) -> wx.dataview.DataViewItem | None:
        """Return the selected item, or `None`."""
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return item

    def get_selected_items(self) -> list[wx.dataview.DataViewItem]:
        return [item for item, level in self.iter_selection()]

    def get_selected_top_items(self) -> list[wx.dataview.DataViewItem]:
        return [item for item, level in self.iter_selection_tops()]

    def get_selected_level(self) -> Level | None:
        """Return the level of the selected item, or `None`."""
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return self.pymodel.item_to_level(item)

    def get_selected_levels(self) -> list[Level]:
        return [level for item, level in self.iter_selection()]

    def get_selected_top_levels(self) -> list[Level]:
        return [level for item, level in self.iter_selection_tops()]

    def get_selected_level_data(self) -> Node | None:
        """Return the data of the selected item, or `None`."""
        item = self.GetSelection()
        if not item.IsOk():
            return None
        return self.pymodel.item_to_level(item).data

    def get_selected_levels_data(self) -> list[Node]:
        return [level.get_data() for item, level in self.iter_selection()]

    def get_selected_top_levels_data(self) -> list[Node]:
        return [level.get_data() for item, level in self.iter_selection_tops()]

    # ========== #

    def expand_all(self, item: wx.dataview.DataViewItem | None = None) -> None:
        """Expand ``item``, or the root, with all descendants."""
        item and self.Expand(item)
        for subitem, level in self.iter_tree(item):
            if level.children:
                self.Expand(subitem)

    def expand_selection(self) -> None:
        """Expand the selected items with all descendants."""
        for subitem, level in self.iter_selection_tops():
            if level.children:
                self.expand_all(subitem)

    def collapse_all(
        self, item: wx.dataview.DataViewItem | None = None
    ) -> None:
        """Collapse ``item``, or the root, with all descendants."""
        item and self.Collapse(item)
        for subitem, level in self.iter_tree(item):
            if level.children:
                self.Collapse(subitem)

    def collapse_selection(self) -> None:
        """Collapse the selected items."""
        for subitem, level in self.iter_selection_tops():
            if level.children:
                self.Collapse(subitem)

    def refresh_tree(
        self, item: wx.dataview.DataViewItem | None = None
    ) -> None:
        """Redraw ``item``, or the root, with all descendants."""
        item and self.pymodel.ItemChanged(item)
        for subitem, _level in self.iter_tree(item):
            self.pymodel.ItemChanged(subitem)

    def refresh_tree_selection(self) -> None:
        """Redraw the selected items with all descendants."""
        items2levels = self.items_to_levels(self.GetSelections())
        for item in items2levels.values():
            self.pymodel.ItemChanged(item)
            for subitem, sublevel in self.iter_tree(item):
                if sublevel not in items2levels:
                    self.pymodel.ItemChanged(subitem)

    def refresh_item(self, item: wx.dataview.DataViewItem) -> None:
        self.pymodel.ItemChanged(item)

    def ensure_visible_at_display_line(
        self, item: wx.dataview.DataViewItem, lineno: int = 3
    ) -> None:
        """Scroll ``item`` to about line ``lineno`` from the top."""
        self.EnsureVisible(self.get_last_top_expanded_item())
        self.EnsureVisible(item)
        self.ScrollLines(-lineno)

    def get_first_item(
        self, item: wx.dataview.DataViewItem | None = None
    ) -> wx.dataview.DataViewItem:
        """Return the first child of ``item`` or of the root."""
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        if data.children:
            return self.pymodel.level_to_item(data.children[0])
        return self.pymodel.level_to_item(data)

    def get_first_visible_item(self) -> wx.dataview.DataViewItem:
        """Return the item at the top of the view."""
        item, _col = self.HitTest(wx.Point(0, 0))
        return item

    def get_last_visible_item(self) -> wx.dataview.DataViewItem:
        """Return the item at the bottom of the view, or the last one."""
        size = self.GetClientSize()
        item, _col = self.HitTest(wx.Point(0, size.height))
        if not item:
            return self.get_last_item()
        return item

    def get_last_item(
        self, item: wx.dataview.DataViewItem | None = None
    ) -> wx.dataview.DataViewItem:
        """Return the last item below ``item`` or the root."""
        data = self.pymodel.item_to_level(item) if item else self.pymodel.data
        return self.pymodel.level_to_item(data.get_lowest_child())

    def get_last_top_item(self) -> wx.dataview.DataViewItem:
        """Return the last top-level item."""
        data = self.pymodel.data
        children = data.children
        if children:
            data = children[-1]
        return self.pymodel.level_to_item(data)

    def get_last_top_expanded_item(self) -> wx.dataview.DataViewItem:
        """Return the last item shown, following expanded top items."""
        item = self.get_last_top_item()
        while self.IsExpanded(item):
            data = self.pymodel.item_to_level(item)
            if not data.children:
                break
            item = self.pymodel.level_to_item(data.children[-1])
        return item

    # ========== #

    def enable_grid_style(self, state: bool = True) -> None:
        """Show or hide the row and column rules."""
        style = self.GetWindowStyleFlag()
        extrastyle = wx.dataview.DV_HORIZ_RULES | wx.dataview.DV_VERT_RULES
        if state:
            style = style | extrastyle
            self.SetWindowStyleFlag(style)
        elif self.HasFlag(extrastyle):
            self.ToggleWindowStyle(extrastyle)

    def enable_zebra_style(self, state: bool = True) -> None:
        """Show or hide alternating row colours."""
        style = self.GetWindowStyleFlag()
        extrastyle = wx.dataview.DV_ROW_LINES
        if state:
            style = style | extrastyle
            self.SetWindowStyleFlag(style)
        elif self.HasFlag(extrastyle):
            self.ToggleWindowStyle(extrastyle)

    def set_best_column_width(self) -> None:
        """Fit all columns to their content, up to the maximum width."""
        for col in self.GetColumns():
            col.SetWidth(wx.COL_WIDTH_AUTOSIZE)
            # Ensure maxsize isn't exceeded and
            # set real (else EnsureVisible is very slow)
            col.SetWidth(min(col.GetWidth(), dlu(self, conf.MAX_COL_WIDTH)))
