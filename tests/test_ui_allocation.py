"""Tests for allocating by drag and drop and the allocation dialog."""

from collections.abc import Callable
from types import SimpleNamespace
from typing import override

import pytest
import wx
import wx.dataview

from tests import factory
from tests.conftest import Modals, StandInFrame, fake, flush_events
from tmorganizer import conf
from tmorganizer.core import agents, project, units
from tmorganizer.ui import dragging, mainwin, scheduletree
from tmorganizer.ui.dialogs import (
    allocdlg,
    allocfilterdlg,
    checkdlg,
    conflictdlg,
    nameeditdlg,
)

# ============================================================================ #
# Helpers


def week(n: int) -> list[units.Node]:
    """Return the meeting and nodes of week ``n`` of the open project."""
    meetings = [
        m
        for m in conf.get_active_project().meetings.sorted()
        if m.get_mtyp() == factory.LMM
    ]
    return [meetings[n], *meetings[n]]


def button(idn: int) -> wx.CommandEvent:
    """Return a fresh button event; commit may change its id."""
    return wx.CommandEvent(wx.wxEVT_BUTTON, idn)


def allocator(data: units.Node | units.Student) -> agents.Allocator:
    """Return the allocation agent of ``data``."""
    return agents.get_allocator(data)


def student(name: tuple[str, str]) -> units.Student:
    """Return the student ``name`` of the open project."""
    return factory.present(conf.get_active_project().students.get(name))


@pytest.fixture(autouse=True)
def quiet_conflicts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allocate without conflict warnings unless a test turns them on."""
    conf.opt["warning/ignAllocMsgForNew"] = True
    conf.opt["warning/atSwapping"] = False
    monkeypatch.setattr(
        conflictdlg, "find_conflicts", lambda *args, **kwargs: False
    )


# ============================================================================ #
# Allocation dialog


def test_alloc_dialog_modes(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = allocdlg.AllocDialog(frame)
    dlg.init_work_mode()
    assert not dlg.cmb1.IsEnabled()
    conversation = week(0)[7]
    dlg.init_work_mode(
        allocator(student(("Elm", "Emil"))), allocator(conversation)
    )
    assert dlg.GetTitle().startswith("Allocate - ")
    modes = [m[0] for m in dlg.amodes]
    assert modes[0] == "Student"
    assert modes[-1] == "Reader"
    for sel in range(len(modes)):
        dlg.cmb2.SetSelection(sel)
        dlg.combo_box2(fake(wx.CommandEvent))
    dlg.cmb2.SetSelection(0)
    dlg.combo_box2(fake(wx.CommandEvent))
    assert dlg.get_node().name == ("Elm", "Emil")
    dlg.cmb1.SetSelection(0)
    dlg.combo_box1(fake(wx.CommandEvent))
    assert not dlg.is_unchanged()
    dlg.commit(button(wx.ID_OK))
    assert modals.ended[-1] == wx.ID_OK


def test_alloc_dialog_assistant_and_reader(
    frame: wx.Frame, proj: project.Project
) -> None:
    dlg = allocdlg.AllocDialog(frame)
    dora = student(("Dogwood", "Dora"))
    dlg.init_work_mode(allocator(dora), allocator(week(0)[7]))
    assert dlg.cmb2.GetSelection() == 1
    reading = week(0)[5]
    dlg.init_work_mode(
        allocator(student(("Gum", "Gustav"))), allocator(reading)
    )
    assert dlg.student.name == ("Gum", "Gustav")
    dlg.init_work_mode(allocator(dora), allocator(week(1)[6]))
    assert dlg.cmb2.GetSelection() == 0
    meeting = week(0)[0]
    dlg.init_work_mode(allocator(dora), allocator(meeting))
    assert not dlg.tc1.IsEnabled()


def test_alloc_dialog_keeps_reader_mode(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    berta = student(("Birch", "Berta"))
    read = next(n for n in week(0) if n.assistants.get(berta.name) == 2)
    dlg = allocdlg.AllocDialog(frame)
    dlg.init_work_mode(allocator(berta), allocator(read))
    assert dlg.amodes[dlg.cmb2.GetSelection()][0] == "Reader"
    assert dlg.is_unchanged()


def test_alloc_note_alone_marks_the_project_modified(
    frame: StandInFrame, proj: project.Project
) -> None:
    carl = student(("Cedar", "Carl"))
    dlg = allocdlg.AllocDialog(frame)
    dlg.init_work_mode(allocator(carl), allocator(week(0)[4]))
    dlg.commit(button(wx.ID_OK))
    assert frame.modified == []
    dlg.tc2.SetValue("Only mornings")
    dlg.commit(button(wx.ID_OK))
    assert carl.amsg == "Only mornings"
    assert frame.modified == [True]


def test_alloc_dialog_unchanged_and_edits(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = allocdlg.AllocDialog(frame)
    assert not dlg.is_unchanged()
    carl = student(("Cedar", "Carl"))
    talk = week(0)[4]
    dlg.init_work_mode(allocator(carl), allocator(talk))
    dlg.commit(button(wx.ID_OK))
    assert modals.ended[-1] == wx.ID_CANCEL

    def rename(edit: wx.Dialog) -> int:
        assert isinstance(edit, nameeditdlg.NameEditDialog)
        edit.node.name = ("Alder", "Anton")
        edit.node.assistants = {("Birch", "Berta"): 1}
        return wx.ID_OK

    modals.push(rename)
    dlg.edit_names(None)
    assert dlg.student.name == ("Alder", "Anton")
    assert ("Birch", "Berta") in dlg.node.assistants

    def assistants_only(edit: wx.Dialog) -> int:
        assert isinstance(edit, nameeditdlg.NameEditDialog)
        edit.node.name = ("Alder", "Anton")
        edit.node.assistants = {("Elm", "Emil"): 1}
        return wx.ID_OK

    modals.push(assistants_only)
    dlg.edit_names(None)
    modals.push(wx.ID_OK)
    dlg.edit_names(None)
    for handler in (dlg.edit_study, dlg.edit_title):
        modals.push(wx.ID_OK)
        handler(None)
    dlg.update_gui()
    assert dlg.st1.GetLabel()


def test_alloc_dialog_multimode(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = allocdlg.AllocDialog(frame, multimode=True)
    assert dlg.GetTitle() == "Multi-Allocate"
    modals.pick("Respect warnings")
    dlg.control_menu(None)
    assert conf.opt["adlg/warnMode"] == 1
    dlg.show_multi_allocate_info(None)
    carl = student(("Cedar", "Carl"))
    dlg.init_work_mode(allocator(carl), allocator(week(0)[4]))
    assert dlg.GetTitle().startswith("Multi-Allocate - ")
    dlg.commit(button(allocdlg.ID_OK_NEXT))
    dlg.commit(button(allocdlg.ID_OK_PREVIOUS))
    assert modals.ended[-2:] == [allocdlg.ID_NEXT, allocdlg.ID_PREVIOUS]
    conf.opt["adlg/warnMode"] = 2
    dlg.init_work_mode(allocator(student(("Elm", "Emil"))))
    dlg.commit(button(allocdlg.ID_OK_NEXT))
    assert modals.ended[-1] == allocdlg.ID_OK_NEXT


# ============================================================================ #
# Drag window


def test_drag_window_bitmaps(frame: wx.Frame, proj: project.Project) -> None:
    conf.opt["display/detailsAtDnd"] = True
    anton = student(("Alder", "Anton"))
    anton.amsg = "Prefers " + "long " * 40 + "parts"
    target = dragging.TreeDropTarget(wx.ListCtrl(frame, style=wx.LC_REPORT))
    for data in (
        allocator(anton),
        allocator(week(0)[7]),
        allocator(student(("Birch", "Berta"))),
        allocator(units.JNode("Loose")),
    ):
        win = dragging.DragWindow(frame, data, None, target)
        win.move_to_pointer(wx.Point(3, 3))
        win.set_allowed(False)
        win.Refresh()
        flush_events()
        assert win.get_size().width > 0
        win.Destroy()


@pytest.mark.parametrize(
    ("name", "unknown"), [(("Alder", "Anton"), False), (("Nobody", "No"), True)]
)
def test_drag_window_greys_unknown_student(
    frame: wx.Frame,
    proj: project.Project,
    monkeypatch: pytest.MonkeyPatch,
    name: tuple[str, str],
    unknown: bool,
) -> None:
    calls: list[tuple[str, bool]] = []
    bundle = dragging.imglib.bundle

    def spy(path: str, disabled: bool = False) -> wx.BitmapBundle:
        calls.append((path, disabled))
        return bundle(path, disabled)

    monkeypatch.setattr(dragging.imglib, "bundle", spy)
    data = agents.get_allocator(units.Student(name))
    target = dragging.TreeDropTarget(wx.ListCtrl(frame, style=wx.LC_REPORT))
    dragging.DragWindow(frame, data, None, target).Destroy()
    assert calls[0][1] is unknown


def test_drag_events_and_targets(frame: wx.Frame) -> None:
    point = wx.Point(1, 2)
    evt = dragging.DragAndDropEvent(dragging.EVT_TYPE_DROP, -1, 7, point)
    assert evt.get_item() == 7
    assert evt.get_point() == point
    evt.veto()
    assert not evt.is_allowed()
    evt.allow()
    assert evt.get_notify_event().IsAllowed()
    assert dragging.TreeDropSource(frame).dataobj
    lst = wx.ListCtrl(frame, style=wx.LC_REPORT)
    outside = dragging.TreeDropTarget(lst)
    assert outside.OnDragOver(1, 1, wx.DragMove) == wx.DragNone
    assert outside.OnDrop(1, 1) is False
    assert outside.OnData(1, 1, wx.DragCopy) == wx.DragCopy
    relay = dragging.DragWindowDropTarget(outside)
    assert relay.OnDragOver(1, 1, wx.DragMove) == wx.DragNone
    assert relay.OnDrop(1, 1) is False
    assert relay.OnData(1, 1, wx.DragMove) == wx.DragMove


# ============================================================================ #
# Schedule tree drag and drop


def tree_of(win: mainwin.BaseFrame) -> scheduletree.ScheduleTree:
    """Return the expanded schedule tree of ``win``."""
    tree = win.schedulepanel.scheduletree
    tree.expand_all()
    return tree


def item_of(
    tree: scheduletree.ScheduleTree, node: units.Node
) -> wx.dataview.DataViewItem:
    """Return the tree item of ``node``."""
    tree.select_to_data([node], unselect_others=True)
    return factory.present(tree.get_selected_item())


def start(
    tree: scheduletree.ScheduleTree,
    srcwin: wx.Window,
    data: units.Node | units.Student,
) -> None:
    """Begin dragging ``data`` from ``srcwin`` without the mouse."""
    tree.dragwin = dragging.DragWindow(
        srcwin, allocator(data), None, tree.droptarget
    )


def drop_event(
    tree: scheduletree.ScheduleTree,
    item: wx.dataview.DataViewItem,
    outside: bool,
) -> dragging.DragAndDropEvent:
    """Return a drag event over ``item`` of the tree."""
    evt = dragging.DragAndDropEvent(
        dragging.EVT_TYPE_DRAG_OVER, tree.GetId(), item, wx.Point(5, 5), outside
    )
    evt.SetEventObject(tree)
    return evt


def answer_with(
    func: Callable[[wx.Dialog], object], code: int = wx.ID_OK
) -> Callable[[wx.Dialog], int]:
    """Return a dialog answer that runs ``func`` first."""

    def run(dlg: wx.Dialog) -> int:
        func(dlg)
        return code

    return run


def test_drop_from_allocation_list(
    mainframe: mainwin.BaseFrame, modals: Modals
) -> None:
    tree = tree_of(mainframe)
    alist = mainframe.allocationlist
    emil = student(("Elm", "Emil"))
    start(tree, alist, emil)
    assert tree.is_dragging()
    talk = week(1)[4]
    item = item_of(tree, talk)
    tree.drag_over(drop_event(tree, item, outside=True))
    evt = drop_event(tree, item, outside=False)
    tree.drag_over(evt)
    assert evt.is_allowed()
    modals.push(answer_with(lambda dlg: None))
    tree.drop(evt)
    assert talk.name == ("Elm", "Emil")
    assert mainframe.is_modify
    modals.push(wx.ID_CANCEL)
    tree.apply_drop_data(allocator(week(1)[5]), item_of(tree, week(1)[5]))
    emil.absences[talk.get_dt().date(), talk.get_dt().date()] = "Away"
    assert not tree.is_valid_drop_data(allocator(talk))
    tree.end_drag()
    assert not tree.is_dragging()


def test_drop_inside_tree_swaps(
    mainframe: mainwin.BaseFrame,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tree = tree_of(mainframe)
    conversation, empty = week(0)[7], week(1)[7]
    start(tree, tree, conversation)
    factory.present(tree.dragwin).item = item_of(tree, conversation)
    assert not tree.is_valid_drop_data(allocator(conversation))
    item = item_of(tree, empty)
    modals.pick("Swap")
    modals.push(wx.ID_OK)
    tree.drop(drop_event(tree, item, outside=False))
    assert empty.name == ("Birch", "Berta")
    assert "Allocate 'Dogwood Dora' new" in modals.menus[-1]

    # A dragged node without a student offers only its assistants
    conversation.name = ("", "")
    conversation.assistants = {("Dogwood", "Dora"): 1}
    start(tree, tree, conversation)
    modals.pick("Swap")
    modals.push(wx.ID_CANCEL)
    tree.drop(drop_event(tree, item, outside=False))
    assert modals.menus[-1] == ["Swap", "", "Allocate 'Dogwood Dora' new"]

    conf.opt["warning/atSwapping"] = True
    monkeypatch.setattr(
        conflictdlg, "find_conflicts", lambda *args, **kwargs: True
    )
    conf.opt["tree/swapNodeAttr"] = [0]

    def attrs(*sel: int) -> Callable[[wx.Dialog], None]:
        def run(dlg: wx.Dialog) -> None:
            assert isinstance(dlg, checkdlg.CheckDialog)
            dlg.set_selection(list(sel))

        return run

    modals.push(answer_with(attrs(0, 3, 4)))
    assert tree.swap_nodes(empty, conversation) is False
    modals.push(answer_with(attrs()))
    assert tree.swap_nodes(empty, conversation) is None
    assert tree.swap_nodes(empty, conversation) is None
    tree.end_drag()


def test_mouse_drag_states(
    mainframe: mainwin.BaseFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = tree_of(mainframe)
    talk = week(0)[4]
    item = item_of(tree, talk)
    monkeypatch.setattr(scheduletree, "MOUSE_DRAG_INTERVAL", 1)
    assert tree.prepare_drag(tree, item) is False

    class Pressed(wx.MouseState):
        """A mouse state with the left button held down."""

        @override
        def LeftIsDown(self) -> bool:
            return True

    monkeypatch.setattr(wx, "GetMouseState", Pressed)
    tree.start_mouse_drag(tree, item)
    assert tree.is_dragging()
    assert tree.get_drop_target_window(wx.Point(-50, -50)) is None
    tree.watch_mouse_drag()
    tree.drag_model = None
    tree.watch_mouse_drag()
    assert not tree.is_dragging()
    alist = mainframe.allocationlist
    assert tree.prepare_drag(alist, 10_000) is False
    assert tree.prepare_drag(alist, 0) is True
    tree.end_drag()
    tree.begin_drag(
        fake(wx.dataview.DataViewEvent, GetEventObject=alist, GetIndex=0)
    )
    tree.begin_drag(
        fake(wx.dataview.DataViewEvent, GetEventObject=alist, GetIndex=0)
    )
    monkeypatch.setattr(wx, "GetMouseState", wx.MouseState)
    tree.watch_mouse_drag()
    flush_events()
    assert not tree.is_dragging()


# ============================================================================ #
# Advanced allocation filter


def test_alloc_filter_states(frame: wx.Frame, proj: project.Project) -> None:
    calls = []
    dlg = allocfilterdlg.AllocFilterDialog(frame, lambda: calls.append(1))
    lst = dlg.categorylist
    rows = list(lst.iter_data())
    every = next(i for i, d in rows if d.category == 0 and d.value == -1)
    group = next(i for i, d in rows if d.category == 0 and d.value == 1)
    title = next(i for i, d in rows if d.typ == 0)

    lst.set_item_image_state(group, 1)
    dlg.item_state_img_changed(SimpleNamespace(item_id=group, state=1))
    assert 1 in conf.opt["alist/sgroupsSel"].values()
    dlg.item_state_img_changed(SimpleNamespace(item_id=every, state=2))
    assert set(conf.opt["alist/sgroupsSel"].values()) == {2}
    dlg.item_state_img_changed(SimpleNamespace(item_id=title, state=0))
    for toggle in (
        dlg.toggle_op_mode,
        dlg.toggle_student_scope,
        dlg.toggle_gender_mode,
        dlg.toggle_student_mode,
    ):
        for _ in range(3):
            toggle(None)
    dlg.reset_all(None)
    assert set(conf.opt["alist/sgroupsSel"].values()) == {0}
    assert conf.opt["alist/gender"] == 0
    assert len(calls) == 15
    dlg.keystroke_all(fake(wx.KeyEvent, GetKeyCode=wx.WXK_ESCAPE))


def test_alloc_filter_dialog_single_and_closable(
    mainframe: mainwin.BaseFrame,
) -> None:
    mainframe.show_alloc_filter_dialog()
    first = mainframe.alloc_filter_dlg
    mainframe.show_alloc_filter_dialog()
    assert first
    assert mainframe.alloc_filter_dlg is first

    mainframe.show_alloc_filter_dialog(close=True)
    flush_events()
    assert mainframe.alloc_filter_dlg is None
    assert not first


# ============================================================================ #
# Allocation panel


def listed(win: mainwin.BaseFrame, **options: object) -> set[str]:
    """Apply allocation list ``options`` and return the listed names."""
    panel = win.allocationpanel
    # Outside its scheduler thread the update must not be interrupted
    panel.lrt_scheduler.interrupt = lambda always=False, wx_yield=False: None
    for key, value in options.items():
        conf.opt[f"alist/{key}"] = value
    panel.update_list()
    return {a.s.get_name_str() for a in panel.allocationlist.get_all_data()}


def states(kind: str, **picked: int) -> dict[int | str, int]:
    """Return a filter buffer of the active ``kind`` with ``picked`` states."""
    categories = conf.get_active_project().properties["categories"]
    active = getattr(categories, f"get_active_{kind}")()
    return {k: picked.get(str(k), 0) for k in [0, *active]}


def test_allocation_panel_filters(mainframe: mainwin.BaseFrame) -> None:
    everyone = listed(mainframe)
    assert len(everyone) == 6
    mainframe.allocationpanel.searchc1.ChangeValue("Alder*")
    assert len(listed(mainframe)) == 2
    mainframe.allocationpanel.searchc1.ChangeValue("")
    assert len(listed(mainframe, gender=1)) < len(everyone)
    assert len(listed(mainframe, gender=2)) < len(everyone)
    assert len(listed(mainframe, gender=0, studentMode=1)) > len(everyone)
    assert listed(mainframe, studentMode=0, studentScope=2) == {"Gum Gustav"}
    assert "Gum Gustav" not in listed(mainframe, studentScope=1)
    conf.opt["alist/studentScope"] = 0

    groups = states("sgroups")
    first, second = (str(g) for g in list(groups)[1:3])
    sizes = []
    for op, picked in (
        (0, {first: 1}),
        (0, {first: 2}),
        (0, {first: 1, second: 2}),
        (1, {first: 1, second: 1}),
        (0, {str(g): 2 for g in groups}),
    ):
        buf = states("sgroups", **picked)
        sizes.append(len(listed(mainframe, sgroupsLogicOp=op, sgroupsSel=buf)))
    assert sizes[0] < len(everyone)
    assert sizes[-1] == 0


def test_allocation_panel_type_filters(mainframe: mainwin.BaseFrame) -> None:
    everyone = listed(mainframe)
    for kind in ("atypes", "asstypes"):
        key = f"{kind}Sel"
        assert listed(mainframe, **{key: states(kind, **{"1": 1})}) <= everyone
        listed(mainframe, **{key: states(kind, **{"1": 2})})
        none = dict.fromkeys(states(kind), 2)
        assert listed(mainframe, **{key: none}) == everyone
        listed(mainframe, **{key: states(kind)})


def test_allocation_panel_menus(
    mainframe: mainwin.BaseFrame,
    modals: Modals,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    panel = mainframe.allocationpanel
    lst = panel.allocationlist
    listed(mainframe)
    monkeypatch.setattr(
        lst, "HitTest", lambda point: (wx.NOT_FOUND, wx.LIST_HITTEST_NOWHERE)
    )
    modals.pick("Show passive students")
    panel.popup_list(fake(wx.MouseEvent, GetPosition=wx.Point(5, 5)))
    assert conf.opt["alist/studentMode"] == 1
    lst.select_all(False)
    lst.select_by_function(lambda a: a.s.name == ("Alder", "Anton"))
    modals.pick("Family name as meeting filter")
    panel.popup_list_item(fake(wx.ListEvent))
    assert mainframe.searchc1.GetValue() == "Alder*"
    panel.select_all_allocations_to_name(None)
    assert "Alder" in mainframe.searchc1.GetValue()
    panel.show_student_manager(None)
    assert modals.titles()
    panel.search(fake(wx.CommandEvent))
    panel.select_group_and_typ(None)
    lst.select_all(False)
    panel.select_all_allocations_to_name(None)
    panel.select_all_allocations_to_famname(None)
    lst.DeleteAllItems()
    panel.popup_list(fake(wx.MouseEvent, GetPosition=wx.Point(5, 5)))
