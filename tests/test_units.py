"""Tests for students, nodes and meetings."""

import datetime

import pytest
import wx
from hypothesis import given
from hypothesis import strategies as st

from tests import factory
from tmorganizer import conf
from tmorganizer.core import agents, project, sets, units

# ============================================================================ #
# Module functions


def test_student2node_needs_project() -> None:
    with pytest.raises(RuntimeError, match="No project"):
        units.get_student2node(("a", "b"))


def test_student2node_known_and_unknown(proj: project.Project) -> None:
    node = units.JNode(name=("Alder", "Anton"))
    assert units.get_student2node(node) is proj.students.get(("Alder", "Anton"))
    unknown = units.get_student2node(("No", "Body"))
    assert unknown.name == ("No", "Body")
    assert not proj.students.has(unknown)


def test_study_id_str() -> None:
    assert units.get_study_id_str("th", 5) == "th-5"
    assert units.get_study_id_str("lmd", 1, 2) == "lmd-1 §2"
    assert units.get_study_id_str("", 5) == ""


def test_study_str_needs_project() -> None:
    with pytest.raises(RuntimeError, match="No project"):
        units.get_study_str("th", 1)


@pytest.mark.parametrize(
    ("mode", "point", "expected"),
    [
        (0, 0, "Lesson 5"),
        (1, 2, "th-5 §2"),
        (2, 0, "th-5 Lesson 5"),
        (2, 2, "th-5 Lesson 5, §2"),
        (3, 2, "th-5 Lesson 5"),
    ],
)
def test_study_str_modes(
    proj: project.Project, mode: int, point: int, expected: str
) -> None:
    assert units.get_study_str("th", 5, point, mode) == expected


def test_study_str_without_name(proj: project.Project) -> None:
    assert units.get_study_str("be", 99, 1, mode=2) == "be-99 §1"
    assert units.get_study_str("be", 99, mode=3) == "be-99"
    assert units.get_study_str("be", None) == ""


@pytest.mark.parametrize("study", [0, -1])
def test_study_str_ignores_invalid_numbers(
    proj: project.Project, study: int
) -> None:
    assert units.get_study_str("th", study) == ""


def test_study_str_of_mixed_studies(proj: project.Project) -> None:
    joker = conf.JOKER
    assert units.get_study_str("th", joker, joker) == ""
    assert units.get_study_str("th", joker, joker, mode=2) == f"th-{joker} §…"


def test_blocker_needs_project() -> None:
    with pytest.raises(RuntimeError, match="No project"):
        units.get_blocker(units.MNode())


@given(st.dates(datetime.date(2000, 1, 1), datetime.date(2099, 12, 31)))
def test_week_of_month_range(date: datetime.date) -> None:
    dt = datetime.datetime.combine(date, datetime.time())
    assert 1 <= units.week_of_month(dt) <= 6
    assert 1 <= units.week_of_month(dt, full=False) <= 6


def test_week_of_month_counts_partial_week_to_last_month() -> None:
    # 2026-12-01 is a Tuesday: the days before Monday 7th belong to November
    assert units.week_of_month(datetime.datetime(2026, 12, 1)) == 5
    assert units.week_of_month(datetime.datetime(2026, 12, 7)) == 1
    assert units.week_of_month(datetime.datetime(2026, 12, 1), False) == 1


# ============================================================================ #
# Student


def test_student_defaults() -> None:
    s = units.Student()
    assert s.is_empty()
    assert s.is_active()
    assert s.is_undefined()
    assert s.get_gender_str() == "undefined"
    assert s.get_aprio_str() == "Standard"
    assert s.get_absences_str() == ""
    assert s.get_absence(datetime.datetime(2026, 1, 1)) is None


def test_student_attributes(proj: project.Project) -> None:
    s = factory.present(proj.students.get(("Dogwood", "Dora")))
    attrs = s.get_unique_attr(as_dict=True)
    assert attrs["s_name"] == "Dogwood Dora"
    assert attrs["s_female"] == "1"
    assert attrs["s_aprio"] == "-50%"
    assert "Readers" in attrs["s_groups_str"]
    assert s.get_groups_str_list(only_user_defined=True) == ["Readers"]
    assert s.get_unique_attr()[0] == ("s_name", "Dogwood Dora")


def test_student_trimmed_name() -> None:
    s = units.Student(("Birch", "Berta"))
    assert s.get_name_str_trimmed() == "Birch Berta"
    s.afname = "B."
    assert s.get_name_str_trimmed() == "Birch B."


@pytest.mark.parametrize(("aprio", "prio"), [(0, 100), (50, 150), (-100, 50)])
def test_student_prio_abs(aprio: int, prio: int) -> None:
    s = units.Student()
    s.aprio = aprio
    assert s.get_prio_abs() == prio


def test_student_modes_and_colours() -> None:
    s = units.Student(("a", "b"))
    assert s.get_fgcolor() == conf.FG_COLOR_DEFAULT
    s.mode = 2
    assert s.is_passive()
    assert s.get_mode_str() == "Passive"
    assert s.get_fgcolor() == conf.FG_COLOR_PASSIVE
    s.mode = 3
    assert s.is_archived()


@pytest.mark.parametrize(
    ("male", "female", "gender"),
    [(True, False, "male"), (False, True, "female"), (True, True, "undefined")],
)
def test_student_gender(male: bool, female: bool, gender: str) -> None:
    s = units.Student()
    s.male, s.female = male, female
    assert s.get_gender_str() == gender


def test_student_images() -> None:
    names = []

    def getter(name: str, disabled: bool) -> int:
        names.append((name, disabled))
        return len(names)

    s = units.Student()
    s.get_gui_img(getter)
    s.male, s.mode = True, 3
    s.get_gui_img(getter)
    s.male, s.female = False, True
    s.get_gui_img(getter)
    assert names == [
        ("student", False),
        ("student-male-archive", True),
        ("student-female-archive", True),
    ]


def test_student_absences() -> None:
    s = factory.make_students()[0]
    absence = factory.present(s.get_absence(datetime.datetime(2026, 11, 17)))
    assert absence[2] == "Trip"
    assert s.get_absence(datetime.datetime(2026, 12, 17)) is None
    text = s.get_absences_str(with_expired=True)
    assert conf.SYM_RANGE in text
    assert text.count(",") == 1


def test_student_extern_str() -> None:
    s = units.Student()
    assert s.get_extern_str() == "No"
    s.extern = True
    assert s.get_extern_str() == "Yes"


# ============================================================================ #
# Base


def test_base_identity_and_order() -> None:
    a, b = units.Student(("a", "x")), units.Student(("b", "x"))
    assert a < b
    assert str(a) == "('a', 'x')"
    assert repr(a) == "('a', 'x')"
    assert hash(a) == hash(("a", "x"))
    assert units.Node().get_id()[1] == ()
    assert isinstance(units.Base().get_id(), int)
    assert not units.Base().is_empty()


def test_base_names() -> None:
    s = units.Student(("Alder", "Anna"))
    assert s.get_name_lower() == ("alder", "anna")
    assert s.is_same_name(("ALDER", "anna"))
    assert s.has_name()
    assert s.match_name("Alder*")
    assert not s.match_name("Birch*")


def test_cmp_buffer_filters_attributes() -> None:
    s = units.Student(("a", "b"))
    day = datetime.date(2026, 1, 1)
    s.absences = {(day, day): "1"}
    assert s.get_cmp_buffer(["name"]) == [("a", "b")]
    assert ("a", "b") not in s.get_cmp_buffer(["name"], exclude=True)
    buf = s.get_cmp_buffer(["absences"], respect_dict_order=True)
    assert [((day, day), "1")] in buf


# ============================================================================ #
# Nodes


@pytest.fixture
def meeting(proj: project.Project) -> units.MNode:
    """Return the first, allocated meeting of the sample project."""
    return factory.present(
        proj.meetings.get((factory.FIRST_MEETING, factory.LMM))
    )


def test_tree_iteration(meeting: units.MNode) -> None:
    nodes = list(meeting)
    assert len(nodes) == 12
    assert next(meeting.iter_all(include_self=True)) is meeting
    index, node = list(meeting.iter_all2())[3]
    assert index == (2, 0)
    assert node.title == "Keep on the watch"
    assert next(meeting.iter_all2(include_self=True))[1] is meeting
    assert len(list(meeting.iter_children())) == 6


def test_add_and_delete_child() -> None:
    parent = units.FNode()
    a, b, c = units.JNode("a"), units.JNode("b"), units.JNode("c")
    parent.add_child(a)
    parent.add_child(c)
    parent.add_child(b, pos=1)
    assert [n.pos for n in parent.children] == [0, 1, 2]
    parent.delete_child(a)
    assert [(n.title, n.pos) for n in parent.children] == [("b", 0), ("c", 1)]
    assert b.parent is parent


def test_assistants_replace_swap_remove() -> None:
    n = units.JNode()
    n.assistants = {("a", ""): 1, ("b", ""): 2}
    n.swap_assistants(("a", ""), ("b", ""))
    assert n.assistants == {("b", ""): 2, ("a", ""): 1}
    assert list(n.assistants) == [("b", ""), ("a", "")]
    n.swap_assistants(("a", ""), ("x", ""))
    n.replace_assistant(("a", ""), ("c", ""))
    assert list(n.assistants) == [("b", ""), ("c", "")]
    assert n.remove_assistant(("b", "")) == 2
    assert n.get_assistants_str_list() == ["c"]
    n.clear()
    assert n.is_empty()
    assert n.get_assistants_str_list() == []


@pytest.mark.parametrize(
    ("value", "length"),
    [("", (0, "")), (7, (7, "")), ("12", (12, "")), ("3 min.", (3, "3 min."))],
)
def test_reset_length(value: int | str, length: tuple[int, str]) -> None:
    n = units.Node(length=value)
    assert n.length == length


def test_node_attributes(proj: project.Project, meeting: units.MNode) -> None:
    conversation = list(meeting)[6]
    attrs = dict(conversation.get_unique_attr())
    assert attrs["n_name"] == "Birch Berta"
    assert attrs["n_name_trimmed"] == "Birch B."
    assert attrs["n_assistants"] == "Dogwood Dora"
    assert attrs["n_study_id"] == "lmd-1 §2"
    assert attrs["n_index"] == "3-0"
    assert attrs["n_room_str"] == "Main hall"
    assert attrs["n_mtyp_str"] == "Life and Ministry Meeting"
    assert attrs["n_notified"]
    assert "Birch Berta" in conversation.get_info_str()
    assert conversation.get_unique_attr(as_dict=True)["n_typ"] == "16"


def test_room_of_duplicates(meeting: units.MNode) -> None:
    conversation = factory.kind(list(meeting)[6], units.JNode)
    dup = factory.kind(conversation.children[0], units.JNode)
    assert dup.get_room() == 2
    assert dup.get_room_str() == "Auxiliary classroom 1"
    assert factory.present(conversation.build_duplicate()).get_room_str() == (
        "Auxiliary classroom 2"
    )
    assert conversation.build_duplicate() is None
    assert dup.build_duplicate() is None


def test_relation_ids(meeting: units.MNode) -> None:
    reading = list(meeting)[4]
    assert meeting.get_relation_id() == (factory.LMM,)
    assert reading.get_relation_id_str() == "1/2:5/1:1"


def test_top_and_types(meeting: units.MNode) -> None:
    reading = list(meeting)[4]
    assert reading.get_top() is meeting
    assert reading.get_mtyp() == factory.LMM
    with pytest.raises(AttributeError):
        units.JNode().get_top()
    assert units.JNode().get_mtyp() is None
    assert reading.get_type_str() == "Bible Reading"
    assert units.JNode().get_type_str() == ""
    assert reading.get_objtype_str() == "JNode"


def test_exact_time_sums_lengths(meeting: units.MNode) -> None:
    nodes = list(meeting)
    # Meeting 5 + song 5 + comments 1 + folder 0 => talk starts at 19:11
    assert nodes[3].get_exact_dt() == factory.FIRST_MEETING.replace(minute=11)
    dup = nodes[6].children[0]
    assert dup.get_exact_dt() == nodes[6].get_exact_dt()
    assert meeting.get_exact_dt() == factory.FIRST_MEETING


def test_dates_as_strings(meeting: units.MNode) -> None:
    node = list(meeting)[3]
    assert node.get_dt(to_fwd=True) == factory.FIRST_MEETING
    assert node.get_dt_str("%Y-%m-%d") == "2026-11-02"
    assert node.get_exact_dt_str("%H:%M") == "19:11"
    assert node.get_dt_weekday() == 0
    assert node.get_exact_dt_weekday() == 0
    assert node.get_dt_weekday_str_short() == conf.DAYABBR[0]
    assert node.get_exact_dt_weekday_str() == conf.DAYNAMES[0]
    assert isinstance(node.get_wx_dt(), wx.DateTime)
    assert node.get_exact_wx_dt().GetMinute() == 11
    assert units.JNode().get_dt() == conf.MIN_OUT_DATE


def test_minutes_str() -> None:
    n = units.JNode(length="4 min.")
    n.gap = 1
    assert n.get_minutes_str() == "4+1 min"
    assert units.JNode().get_minutes_str() == ""


def test_trimmed_title(proj: project.Project, meeting: units.MNode) -> None:
    conf.opt["display/indicate_exact_time"] = False
    assert meeting.get_trimmed_title() == (
        "Life and Ministry Meeting - Isaiah 1-2 (5 min.)"
    )
    assert meeting.get_trimmed_title(dt_mode=1).startswith("Mon, 02-Nov-2026")
    talk = list(meeting)[3]
    assert (
        talk.get_trimmed_title(t_mode=1) == "19:11 Keep on the watch (10 min.)"
    )
    assert meeting.get_trimmed_title(t_mode=1).startswith("19:00 Life")
    conf.opt["display/hideMtgTitle"] = True
    assert meeting.get_trimmed_title() == "Life and Ministry Meeting"


def test_trimmed_title_with_id(proj: project.Project) -> None:
    conf.opt["display/indicate_exact_time"] = False
    weekend = factory.present(
        proj.meetings.get(
            (
                factory.FIRST_MEETING + datetime.timedelta(days=5),
                factory.WEEKEND,
            )
        )
    )
    talk = weekend.children[0]
    assert talk.get_trimmed_title() == "Public talk [No.2] (30 min.)"
    conf.opt["display/show_title_id"] = False
    assert talk.get_trimmed_title() == "Public talk (30 min.)"


def test_assistant_strings(proj: project.Project, meeting: units.MNode) -> None:
    dup = list(meeting)[6].children[0]
    assert dup.get_assistants_str_full() == "Reader: Birch Berta"
    assert dup.get_assistants_str_trimmed() == "Birch B."
    assert dup.get_name_str_full() == "Alder Anna & Reader: Birch Berta"
    only = units.JNode()
    only.assistants = {("x", ""): 1}
    assert only.get_name_str_full() == "& x"
    assert units.JNode().get_assistants_str_full() == ""
    assert units.JNode().get_assistants_str_trimmed() == ""
    assert units.JNode().get_assistant_students() == []


def test_snapshot(meeting: units.MNode) -> None:
    meeting.children[0].scheme = "line1\nline2"
    snap = meeting.get_snapshot(extended=True, trim_longtext=True)
    assert "STUDY: 'th-5'" in snap
    assert conf.SYM_LINESEP in snap
    assert meeting.get_snapshot().splitlines()[0].endswith("Isaiah 1-2")


def test_node_images(proj: project.Project, meeting: units.MNode) -> None:
    nodes = list(meeting)
    images = [
        meeting.get_gui_img(),
        nodes[2].get_gui_img(),
        nodes[6].get_gui_img(is_assistant=True),
        nodes[6].children[0].get_gui_img(),
        nodes[3].get_gui_img(),
    ]
    assert all(isinstance(i, wx.Bitmap | wx.BitmapBundle | int) for i in images)
    second = factory.kind(nodes[6], units.JNode).build_duplicate()
    assert factory.present(second).get_gui_img() is not None


def test_node_colours(proj: project.Project, meeting: units.MNode) -> None:
    nodes = list(meeting)
    assert nodes[2].get_fgcolor() == conf.FG_COLOR_FNODE
    future = factory.make_meeting(datetime.datetime(2090, 1, 2))
    assert future.get_fgcolor() == conf.FG_COLOR_FUTURE
    past = factory.make_meeting(datetime.datetime(2020, 1, 6))
    assert past.get_fgcolor() == conf.FG_COLOR_DEFAULT
    blocked = factory.present(
        proj.meetings.get(
            (
                factory.FIRST_MEETING
                + datetime.timedelta(weeks=factory.BLOCKED_WEEK),
                factory.LMM,
            )
        )
    )
    assert blocked.is_blocked()
    assert blocked.get_blocker_comment() == "Circuit assembly"
    assert blocked.get_fgcolor() == conf.FG_COLOR_BLOCKED
    assert blocked.get_gui_img() is not None


def test_combi_and_students(
    proj: project.Project, meeting: units.MNode
) -> None:
    node = list(meeting)[6]
    combi = node.get_as_combi(deepcopy=True)
    assert combi.s.name == node.name
    assert combi.n is not node
    assert node.get_student().name == ("Birch", "Berta")
    assert [s.name for s in node.get_assistant_students()] == [
        ("Dogwood", "Dora")
    ]


def test_equal_structure(meeting: units.MNode) -> None:
    other = factory.make_meeting(factory.FIRST_MEETING)
    assert meeting.is_equal_structure(other, ign_duplicates=True)
    assert not meeting.is_equal_structure(other)
    other.children[2] = units.JNode()
    assert not meeting.is_equal_structure(other, ign_duplicates=True)


def test_equal_structure_allows_extra_trailing_nodes(
    meeting: units.MNode,
) -> None:
    longer = factory.make_meeting(factory.FIRST_MEETING)
    longer.add_child(units.FNode("Added"))
    assert meeting.is_equal_structure(longer, ign_duplicates=True)
    assert longer.is_equal_structure(meeting, ign_duplicates=True)


def test_future_and_past_tolerance() -> None:
    soon = units.MNode(datetime.datetime.today() + datetime.timedelta(days=2))
    assert soon.is_dt_in_future()
    assert not soon.is_dt_in_future(tolerance=-3)
    assert not soon.is_dt_in_past()
    assert soon.is_dt_in_past(tolerance=3)


def test_notified(meeting: units.MNode) -> None:
    node = list(meeting)[6]
    assert node.is_notified()
    assert node.is_notified_in_period(7)
    assert not node.is_notified_in_period(1)
    assert node.is_notified_str("%Y") == "2026"
    assert node.is_notified_isostr().startswith("2026-10-30")
    empty = units.JNode()
    assert not empty.is_notified_in_period(7)
    assert empty.is_notified_str() == ""
    assert empty.is_notified_isostr() == ""


def test_jnode_study_ids(proj: project.Project) -> None:
    n = units.JNode()
    n.set_study_id(("th", 5, 1))
    assert n.get_study_id() == ("th", 5)
    assert n.get_study_id(with_point=True) == ("th", 5, 1)
    assert n.get_study_id_str() == "th-5 §1"
    assert n.get_study_str() == "Lesson 5"


def test_mnode_id() -> None:
    m = units.MNode(datetime.datetime(2026, 1, 5))
    assert m.get_id() == (datetime.datetime(2026, 1, 5), 0)
    assert units.MNode().dt == conf.MIN_OUT_DATE


# ============================================================================ #
# Agents


def test_allocator_of_student_node_and_allocator(proj: project.Project) -> None:
    s = factory.present(proj.students.get(("Alder", "Anton")))
    alloc = agents.get_allocator(s)
    assert alloc.s is s
    assert agents.get_allocator(alloc) is alloc
    node = units.JNode(name=("Alder", "Anton"))
    assert agents.get_allocator(node).n is node


def test_allocator_estimates_next_allocation() -> None:
    s = units.Student(("a", ""))
    node = units.MNode(datetime.datetime(2026, 1, 5))
    alloc = agents.Allocator(s, node)
    alloc.detect_estimated_next_alloc(2)
    assert alloc.get_estimated_next_alloc() == datetime.datetime(2026, 1, 19)
    s.aprio = 100
    alloc.detect_estimated_next_alloc(2)
    assert alloc.get_estimated_next_alloc() < datetime.datetime(2026, 1, 19)


def test_allocator_strings() -> None:
    s = units.Student(("a", ""))
    future = datetime.datetime.today() + datetime.timedelta(days=10)
    alloc = agents.Allocator(s, units.MNode(future))
    assert alloc.get_dist2next_alloc_str() in ("+9 days", "+10 days")
    alloc.estimated_next_alloc = future
    assert alloc.get_estimated_next_alloc_str()
    alloc.estimated_next_alloc = datetime.datetime(2020, 1, 1)
    assert alloc.get_estimated_next_alloc_str() == "Overdue"
    alloc.estimated_next_alloc = conf.MIN_OUT_DATE
    assert alloc.get_estimated_next_alloc_str() == ""
    empty = agents.Allocator(s, None)
    assert empty.get_dist2next_alloc_str() == "Overdue"
    assert empty.get_last_common_alloc_str() == ""
    assert empty.get_common_alloc_str() == ""


def test_allocator_common_allocations(proj: project.Project) -> None:
    berta = factory.present(proj.students.get(("Birch", "Berta")))
    alloc = agents.Allocator(berta, None)
    alloc.detect_common_alloc(("Dogwood", "Dora"), proj.meetings)
    assert len(alloc.common_alloc) == 6
    assert alloc.get_last_common_alloc_str()
    assert alloc.get_common_alloc_str().count(",") == 5
    alloc.detect_common_alloc(("Elm", "Emil"), proj.meetings)
    assert alloc.last_common_alloc == conf.MIN_OUT_DATE


def test_combi_attributes() -> None:
    s = units.Student(("a", "b"))
    n = units.MNode(datetime.datetime(2026, 1, 5))
    n.name = s.name
    conf.set_activ_project(project.Project())
    combi = agents.Combi(s, n)
    attrs = combi.get_unique_attr(as_dict=True)
    assert attrs["s_name"] == attrs["n_name"] == "a b"
    assert ("s_name", "a b") in combi.get_unique_attr()


# ============================================================================ #
# Sets


def test_min_max_dt2year() -> None:
    assert sets.get_min_max_dt2year(2026)[0] == datetime.datetime(2026, 1, 1)
    low, high = sets.get_min_max_dt2year(2026, 1)
    assert low == datetime.datetime(2025, 12, 31)
    assert high.year == 2027


def test_students_set(proj: project.Project) -> None:
    students = proj.students
    assert students.has(("Alder", "Anna"))
    assert students.has(factory.present(students.get(("Alder", "Anna"))))
    assert students.get2node(units.JNode(name=("Gum", "Gustav"))) is not None
    assert len(students.get_all()) == len(factory.STUDENTS)
    assert students.get_all_names()[0] == "Alder Anna"
    assert len(students.get_males()) == len(students.get_male_names()) == 4
    assert len(students.get_females()) == len(students.get_female_names()) == 4
    assert students.get_undefined() == students.get_undefined_names() == []
    found = students.find(lambda s: s.extern)
    assert [s.name for s in found] == [("Gum", "Gustav")]


def test_students_update_and_delete() -> None:
    students = sets.Students()
    s = units.Student(("a", "b"))
    students.update([s])
    other = sets.Students()
    other.update(students)
    assert other.has(s)
    other.delete(s)
    assert not len(other)
    s.name = ("c", "d")
    students.update_core_buffers()
    assert students.has(("c", "d"))


def test_abbreviations(proj: project.Project) -> None:
    anna = factory.present(proj.students.get(("Alder", "Anna")))
    anna.afname = "A."
    anton = factory.present(proj.students.get(("Alder", "Anton")))
    assert proj.students.get_abbreviations(anton) == ["A."]
    assert proj.students.get_abbreviations(anna) == []
    assert proj.students.get_abbreviations(anna, incl_student=True) == ["A."]
    assert proj.students.get_abbreviations(anna, "Birch") == ["B."]


def test_meetings_has_requires_mnode(proj: project.Project) -> None:
    with pytest.raises(ValueError, match="Wrong type"):
        proj.meetings.has(units.JNode())


def test_meetings_sorted_and_years(proj: project.Project) -> None:
    meetings = proj.meetings
    ordered = meetings.sorted()
    assert ordered[0].get_dt() == factory.FIRST_MEETING
    assert ordered[1].get_mtyp() == factory.WEEKEND
    assert meetings.sorted(reverse=True)[0] == ordered[-1]
    assert len(meetings.sorted(subnodes=True)) == len(ordered) + 12 * 11 + 6 + 1
    assert sorted(meetings.get2years()) == [2026, 2027]
    assert len(meetings.get2year(2027)) == 3
    assert len(meetings.get2year("2026", meeting_types=[factory.WEEKEND])) == 1
    assert len(meetings.get2year(2027, scope_extension=40)) > 3


def test_meetings_node_lookup(proj: project.Project) -> None:
    mid = (factory.FIRST_MEETING, factory.LMM)
    meetings = proj.meetings
    assert meetings.get_node(mid, ()) is meetings.get(mid)
    node = factory.present(meetings.get_node(mid, (2, 0)))
    assert node.title == "Keep on the watch"
    assert meetings.get_node(mid, (9,), "none") == "none"
    assert meetings.get_node((datetime.datetime(1999, 1, 1), 1), ()) is None


def test_meetings_name_buffers(proj: project.Project) -> None:
    meetings = proj.meetings
    assert len(meetings.get_nodes2name(("Birch", "Berta"))) == 6
    assert ("Birch", "Berta") in meetings.get_nodes2names()
    assert len(meetings.get_nodes2assistant(("Birch", "Berta"))) == 6
    assert ("Dogwood", "Dora") in meetings.get_nodes2assistants()
    assert meetings.get_nodes2name(("No", "Body")) == []


def test_meetings_period(proj: project.Project) -> None:
    start = factory.FIRST_MEETING
    end = start + datetime.timedelta(days=6)
    assert len(proj.meetings.get_nodes2period(start, end, True)) == 2
    assert len(proj.meetings.get_nodes2period(start, end)) == 15
    assert len(proj.meetings.get_nodes2period(None, None, True)) == 13


def test_meetings_common_allocations(proj: project.Project) -> None:
    meetings = proj.meetings
    berta, dora = ("Birch", "Berta"), ("Dogwood", "Dora")
    assert len(meetings.get_nodes2common_allocations(berta, dora)) == 6
    assert len(meetings.get_nodes2common_allocations(dora, berta)) == 0
    both = meetings.get_nodes2common_allocations(dora, berta, True)
    assert len(both) == 6


def test_meetings_studies(proj: project.Project) -> None:
    meetings = proj.meetings
    studies = meetings.get_nodes2studies(("Birch", "Berta"))
    assert list(studies) == [("lmd", 1)]
    assert len(studies[("lmd", 1)]) == 6
    first = studies[("lmd", 1)][0]
    rest = meetings.get_nodes2studies(("Birch", "Berta"), ign_nodes=[first])
    assert len(rest[("lmd", 1)]) == 5
    anna = meetings.get_nodes2studies(("Alder", "Anna"), at_same_dt=True)
    assert len(anna[("lmd", 1)]) == 6


def test_meetings_find_swap_rename(proj: project.Project) -> None:
    meetings = proj.meetings
    named = meetings.find_nodes(lambda n: n.name == ("Cedar", "Carl"))
    assert len(named) == 6
    a, b = (
        named[0],
        meetings.find_nodes(lambda n: n.title == "Bible Reading")[0],
    )
    meetings.swap(a, b, ["name", "missing"])
    assert b.name == ("Cedar", "Carl")
    meetings.change_name(("Birch", "Berta"), ("Birch", "Bea"))
    assert meetings.get_nodes2name(("Birch", "Berta")) == []
    assert len(meetings.get_nodes2assistant(("Birch", "Bea"))) == 6


def test_meetings_update_existing(proj: project.Project) -> None:
    meetings = proj.meetings
    new = factory.make_meeting(factory.FIRST_MEETING)
    talk = list(new)[3]
    talk.title, talk.typ = "New title", 4
    conversation = factory.kind(list(new)[6], units.JNode)
    conversation.study = 9
    new.mtyp, new.typ = factory.LMM, 7
    new.children[2].add_child(units.JNode("Added"))
    assert meetings.update(new, check_equality=False)
    old = factory.present(meetings.get((factory.FIRST_MEETING, factory.LMM)))
    nodes = list(old)
    assert nodes[3].title == "New title"
    assert nodes[3].typ == 4
    assert factory.kind(nodes[6].children[0], units.JNode).study == 9
    assert nodes[3].name == ("Cedar", "Carl")
    assert old.children[2].children[-1].title == "Added"


def test_meetings_update_checks_equality(proj: project.Project) -> None:
    new = factory.make_meeting(factory.FIRST_MEETING)
    new.children.pop()
    new.add_child(units.FNode())
    assert not proj.meetings.update(new, check_equality=True)
    other = factory.make_meeting(datetime.datetime(2030, 1, 7))
    assert proj.meetings.update(other)
    assert proj.meetings.has(other)


def test_meetings_update_skips_other_node_types(proj: project.Project) -> None:
    new = factory.make_meeting(factory.FIRST_MEETING)
    new.children[0] = units.FNode("folder")
    new.children[0].parent = new
    proj.meetings.update(new)
    old = factory.present(
        proj.meetings.get((factory.FIRST_MEETING, factory.LMM))
    )
    assert old.children[0].title == "Song 1 and Prayer"


def test_meetings_delete_and_reproduce(proj: project.Project) -> None:
    meetings = proj.meetings
    first = factory.kind(meetings.sorted()[0], units.MNode)
    meetings.delete(first)
    assert not meetings.has(first)
    meetings.reproduce_for_testing(years=2, minutes=2)
    assert len(meetings) == 12 * 4


def test_meeting_models_iterate_and_rename(proj: project.Project) -> None:
    models = proj.mmodels
    model = models.models[factory.MODEL]
    list(model)[3].name = ("a", "b")
    list(model)[6].assistants = {("a", "b"): 1}
    assert len(list(models)) == 12
    assert list(models.iter_meetings()) == [model]
    models.change_name(("a", "b"), ("c", "d"))
    assert list(model)[3].name == ("c", "d")
    assert ("c", "d") in list(model)[6].assistants


def test_blocker_ranges() -> None:
    blocker = sets.MeetingBlocker()
    day = datetime.date(2026, 1, 5)
    blocker.blockers[(1, day, day + datetime.timedelta(2))] = "range"
    blocker.blockers[(0, day + datetime.timedelta(7), day)] = "general"
    assert blocker.get_blocker(1, day + datetime.timedelta(1)) == "range"
    assert blocker.get_blocker(5, day + datetime.timedelta(7)) == "general"
    assert blocker.get_blocker(1, day + datetime.timedelta(3)) is None
    state = blocker.__getstate__()
    assert "_flat_blockers" not in state
    copy = sets.MeetingBlocker.__new__(sets.MeetingBlocker)
    copy.__setstate__(state)
    assert copy.get_blocker(1, day) == "range"
