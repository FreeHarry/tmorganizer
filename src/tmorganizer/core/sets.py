"""Data sets: meetings, students, models and blockers."""

from __future__ import annotations

import datetime
import itertools
import re
from typing import TYPE_CHECKING, Literal, overload

from tmorganizer import conf
from tmorganizer.core import units

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

# ============================================================================ #
# Helpers


def get_min_max_dt2year(
    year: int, scope_extension: int = 0
) -> tuple[datetime.datetime, datetime.datetime]:
    """Return the first and the last datetime of ``year``.

    ``scope_extension`` is a number of days that extends both ends.
    """
    min_date = datetime.datetime(year, 1, 1)
    max_date = datetime.datetime(year, 12, 31, 23, 59, 59)
    if scope_extension:
        min_date -= datetime.timedelta(scope_extension)
        max_date += datetime.timedelta(scope_extension)
    return min_date, max_date


def msorter(mnode: units.MNode) -> tuple[object, ...]:
    """Return the sort key of a meeting: dt, then meeting type name."""
    dt, mtyp = mnode.get_id()
    if isinstance(mtyp, int):
        mtyp = conf.MEETING_TYPES.get(mtyp, "")
    return (dt, mtyp)


# ============================================================================ #
# Students


class Students:
    """Collection of students by id; iterating yields the students."""

    def __init__(
        self, students: dict[units.Name, units.Student] | None = None
    ) -> None:
        """Hold the given ``students``, a dict like {id: student, ..}."""
        if students is None:
            students = {}
        self.students: dict[units.Name, units.Student] = students

    def __iter__(self) -> Iterator[units.Student]:
        return iter(self.students.values())

    def __len__(self) -> int:
        return len(self.students)

    # ========== #

    def has(self, student_or_name: units.Name | units.Student) -> bool:
        """Check the existence of student or student name."""
        if isinstance(student_or_name, units.Student):
            return student_or_name.get_id() in self.students
        else:
            return student_or_name in self.students

    def set(self, student: units.Student) -> None:
        """Set a student."""
        self.students[student.get_id()] = student

    def delete(self, student: units.Student) -> None:
        """Delete a student."""
        del self.students[student.get_id()]

    def update_core_buffers(self) -> None:
        """Rebuild the student dict from the students' ids.

        Needed after changing student ids (names).
        """
        self.students = {s.get_id(): s for s in self}

    def get(
        self, idn: units.Name, default: units.Student | None = None
    ) -> units.Student | None:
        """Return the student named ``idn``, or ``default``.

        ``idn`` is a tuple of family name and first name.
        """
        return self.students.get(idn, default)

    def get2node(
        self, node: units.Node, default: units.Student | None = None
    ) -> units.Student | None:
        """Return the student named in ``node``, or ``default``."""
        return self.students.get(node.name, default)

    def update(self, students: Iterable[units.Student] | Students) -> None:
        """Add or overwrite the given students."""
        if isinstance(students, Students):
            self.students.update(students.students)
        else:
            for student in students:
                self.set(student)

    def find(
        self, filter_func: Callable[[units.Student], bool] = lambda x: True
    ) -> Students:
        """Return new :class:`Students` with those ``filter_func`` accepts."""
        filter_students = Students()
        for student in self:
            if filter_func(student):
                filter_students.set(student)
        return filter_students

    # ========== #

    def get_all(self) -> list[units.Student]:
        """Return all students."""
        return sorted(self)

    def get_all_names(self) -> list[str]:
        """Return all student name strings."""
        return [s.get_name_str() for s in sorted(self)]

    def get_males(self) -> list[units.Student]:
        """Return all male students."""
        return [s for s in sorted(self) if s.is_male()]

    def get_male_names(self) -> list[str]:
        """Return all male student name strings."""
        return [s.get_name_str() for s in sorted(self) if s.is_male()]

    def get_females(self) -> list[units.Student]:
        """Return all female students."""
        return [s for s in sorted(self) if s.is_female()]

    def get_female_names(self) -> list[str]:
        """Return all female student name strings."""
        return [s.get_name_str() for s in sorted(self) if s.is_female()]

    def get_undefined(self) -> list[units.Student]:
        """Return all undefined students."""
        return [s for s in sorted(self) if s.is_undefined()]

    def get_undefined_names(self) -> list[str]:
        """Return all undefined student name strings."""
        return [s.get_name_str() for s in sorted(self) if s.is_undefined()]

    # ========== #

    def get_abbreviations(
        self,
        student: units.Student,
        familyname: str | None = None,
        incl_student: bool = False,
    ) -> list[str]:
        """Return the non-empty first name abbreviations used in a family.

        ``familyname`` defaults to that of ``student``, whose own abbreviation
        is left out unless ``incl_student`` is set.
        """
        if familyname is None:
            familyname = student.name[0]
        return [
            s.afname
            for s in self
            if s.afname
            and (incl_student or s != student)
            and s.name[0] == familyname
        ]


# ============================================================================ #
# Meetings


class Meetings:
    """Collection of meetings (MNode objects) by their ids."""

    def __init__(
        self, meetings: dict[units.MeetingId, units.MNode] | None = None
    ) -> None:
        """Hold the given meetings and build the quick access buffers.

        ``meetings`` is a dict like {id: meeting, ..}.
        """
        if meetings is None:
            meetings = {}
        self.meetings: dict[units.MeetingId, units.MNode] = meetings

        # Set and initialize core buffers. They are also used for fast access to
        # some meeting attributes. The queue contains the buffer ids that
        # must be updated before accessing.
        self.__core_buf_upd_queue: set[int] = set()
        self.__nodes2names: dict[units.Name, list[units.Node]] = {}
        self.__nodes2assistants: dict[units.Name, list[units.Node]] = {}
        self.update_core_buffers()

    def __iter__(self) -> Iterator[units.MNode]:
        return iter(self.meetings.values())

    def __len__(self) -> int:
        return len(self.meetings)

    # ========== #

    def has(self, meeting: units.Node) -> bool:
        """Check if ``meeting`` exists.

        Raise :exc:`ValueError` if it is no :class:`units.MNode`.
        """
        if isinstance(meeting, units.MNode):
            return meeting.get_id() in self.meetings
        else:
            raise ValueError("Wrong type")

    def set(self, meeting: units.MNode) -> None:
        """Set ``meeting``, overwriting an existing one."""
        self.meetings[meeting.get_id()] = meeting
        self.__core_buf_upd_queue.update((0, 1, 2))

    def delete(self, meeting: units.MNode) -> None:
        """Delete ``meeting``; raise :exc:`KeyError` if it doesn't exist."""
        del self.meetings[meeting.get_id()]
        self.__core_buf_upd_queue.update((1, 2))

    def update(
        self, newmeeting: units.MNode, check_equality: bool = False
    ) -> bool:
        """Update the meeting with ``newmeeting``, or add it if it is new.

        Each node's typ, title, title_id, scheme, length, study, study_src,
        study_point and gap are updated.

        With ``check_equality``, a meeting of another type or structure is not
        updated. Return `False` in this case, else `True`.
        """
        existmeeting = self.meetings.get(newmeeting.get_id())
        if existmeeting is None:
            self.set(newmeeting)  # if there is no existing, set it directly
            return True

        if check_equality and (
            existmeeting.mtyp != newmeeting.mtyp
            or not existmeeting.is_equal_structure(newmeeting, True)
        ):
            return False

        if newmeeting.mtyp:
            existmeeting.mtyp = newmeeting.mtyp

        # Do updating:
        # Node positions of the existing and new node must be identical. New
        # child nodes are added as well.
        def copy_attrs(target: units.Node, source: units.Node) -> None:
            if source.typ:
                target.typ = source.typ
            target.title = source.title
            target.title_id = source.title_id
            target.scheme = source.scheme
            target.length = source.length
            target.gap = source.gap
            if isinstance(source, units.JNode) and isinstance(
                target, units.JNode
            ):
                target.study = source.study
                target.study_src = source.study_src
                target.study_point = source.study_point

        def do_update(edata: units.Node, ndata: units.Node) -> None:
            for i, nnode in enumerate(ndata.children):
                try:
                    enode = edata.children[i]
                    if not isinstance(nnode, type(enode)):
                        # Todo: handle different structure better!
                        continue
                    copy_attrs(enode, nnode)

                    # Update duplicate nodes, too!
                    if isinstance(enode, units.JNode) and enode.children:
                        for dnode in enode.children:
                            copy_attrs(dnode, nnode)

                    do_update(enode, nnode)  # go one level deeper
                except IndexError:
                    edata.add_child(nnode)  # add new nodes

        if newmeeting.typ:
            existmeeting.typ = newmeeting.typ
        existmeeting.title = newmeeting.title
        existmeeting.title_id = newmeeting.title_id
        existmeeting.scheme = newmeeting.scheme
        existmeeting.length = newmeeting.length
        existmeeting.gap = newmeeting.gap
        do_update(existmeeting, newmeeting)
        self.__core_buf_upd_queue.update((0, 1, 2))
        return True

    @overload
    def sorted(
        self, subnodes: Literal[False] = False, reverse: bool = False
    ) -> list[units.MNode]: ...

    @overload
    def sorted(
        self, subnodes: bool, reverse: bool = False
    ) -> list[units.Node]: ...

    def sorted(
        self, subnodes: bool = False, reverse: bool = False
    ) -> list[units.MNode] | list[units.Node]:
        """Return all meetings, sorted.

        With ``subnodes``, each meeting is followed by its subnodes. ``reverse``
        reverses the whole list.
        """
        nodes: list[units.Node] = [*sorted(self.meetings.values(), key=msorter)]
        if subnodes:
            allnodes = []
            for meeting in nodes:
                allnodes.append(meeting)
                allnodes.extend(meeting)
            nodes = allnodes
        if reverse:
            nodes.reverse()
        return nodes

    def reproduce_for_testing(self, years: int = 10, minutes: int = 10) -> None:
        """Multiply the meetings to get huge data for testing.

        ``years`` and ``minutes`` are the multipliers; at most 59 minutes.
        """
        testmeetings = []
        for m in self:
            for year in range(years):
                for minute in range(min(minutes, 59)):
                    newm = m.get_deepcopy()
                    newm.dt = newm.dt + datetime.timedelta(
                        days=year * 365, minutes=minute
                    )
                    testmeetings.append(newm)
        self.meetings = {m.get_id(): m for m in testmeetings}

    def update_core_buffers(self, *reset_quick_access: int) -> None:
        """Update meeting and quick access buffers.

        Needed after changing meeting ids or certain child attributes.
        ``reset_quick_access`` takes the ids of the buffers to reset.
        """

        # Adder
        def add(
            buf: dict[units.Name, list[units.Node]],
            key: units.Name,
            value: units.Node,
        ) -> None:
            if key not in buf:
                buf[key] = []
            buf[key].append(value)

        if not reset_quick_access:
            reset_quick_access = (0, 1, 2)  # reset all

        self.__core_buf_upd_queue.update(reset_quick_access)

        # Reset meetings to ids; actuality-id = 0
        if 0 in self.__core_buf_upd_queue:
            self.meetings = {m.get_id(): m for m in self}

        sorted_meetings = sorted(self.meetings.values(), key=msorter)

        # Reset nodes to names; actuality-id = 1
        if 1 in self.__core_buf_upd_queue:
            self.__nodes2names = {}
            for meeting in sorted_meetings:
                add(self.__nodes2names, meeting.name, meeting)
                for node in meeting:
                    add(self.__nodes2names, node.name, node)

        # Reset nodes to assistants; actuality-id = 2
        if 2 in self.__core_buf_upd_queue:
            self.__nodes2assistants = {}
            for meeting in sorted_meetings:
                for assistant in meeting.assistants:
                    add(self.__nodes2assistants, assistant, meeting)
                for node in meeting:
                    for assistant in node.assistants:
                        add(self.__nodes2assistants, assistant, node)

        self.__core_buf_upd_queue = set()

    def get(
        self, idn: units.MeetingId, default: units.MNode | None = None
    ) -> units.MNode | None:
        """Return the meeting with the id ``idn``, or ``default``."""
        return self.meetings.get(idn, default)

    @overload
    def get_node(
        self, idn: units.MeetingId, index: units.NodeIndex
    ) -> units.Node | None: ...

    @overload
    def get_node[D](
        self, idn: units.MeetingId, index: units.NodeIndex, default: D
    ) -> units.Node | D: ...

    def get_node(
        self,
        idn: units.MeetingId,
        index: units.NodeIndex,
        default: object = None,
    ) -> object:
        """Return the node at ``index`` of meeting ``idn``, or ``default``.

        The empty index stands for the meeting itself.
        """
        meeting = self.get(idn)
        if meeting is not None:
            if index == ():
                return meeting
            for nindex, node in meeting.iter_all2():
                if nindex == index:
                    return node
        return default

    def get2year(
        self,
        year: int | str,
        scope_extension: int = 0,
        meeting_types: list[units.MeetingType] | None = None,
    ) -> list[units.MNode]:
        """Return the meetings of the given year, sorted by dt.

        ``scope_extension`` is a number of days that extends both ends of the
        year. Without ``meeting_types``, all types are taken into account.
        """
        if meeting_types is None:
            meeting_types = []

        def mfilter(m: units.MNode) -> bool:
            return not meeting_types or m.mtyp in meeting_types

        mind, maxd = get_min_max_dt2year(int(year), scope_extension)
        meetings_per_year = [
            m
            for m in self.meetings.values()
            if mfilter(m) and mind <= m.dt <= maxd
        ]
        return sorted(meetings_per_year, key=msorter)

    def get2years(self) -> dict[int, list[units.MNode]]:
        """Return a dict like {year:meetings, ..}."""
        years: dict[int, list[units.MNode]] = {}
        for meeting in self:
            meetings = years.setdefault(meeting.dt.year, [])
            meetings.append(meeting)
        return years

    def get_nodes2name(self, name: units.Name) -> list[units.Node]:
        """Return all nodes that ``name`` is assigned to as master."""
        if self.__core_buf_upd_queue or not self.__nodes2names:
            self.update_core_buffers(1)
        return self.__nodes2names.get(name, [])

    def get_nodes2names(self) -> dict[units.Name, list[units.Node]]:
        """Return a dict like {name:nodes, ..}."""
        if self.__core_buf_upd_queue or not self.__nodes2names:
            self.update_core_buffers(1)
        return self.__nodes2names

    def get_nodes2assistant(self, name: units.Name) -> list[units.Node]:
        """Return all nodes that ``name`` is assigned to as assistant."""
        if self.__core_buf_upd_queue or not self.__nodes2assistants:
            self.update_core_buffers(2)
        return self.__nodes2assistants.get(name, [])

    def get_nodes2assistants(self) -> dict[units.Name, list[units.Node]]:
        """Return a dict like {name:nodes, ..}."""
        if self.__core_buf_upd_queue or not self.__nodes2assistants:
            self.update_core_buffers(2)
        return self.__nodes2assistants

    def get_nodes2period(
        self,
        min_dt: datetime.datetime | None,
        max_dt: datetime.datetime | None,
        only_meetings: bool = False,
    ) -> list[units.Node]:
        """Return all nodes of a time period, sorted by meeting.

        The period is open at an end that is `None`. With ``only_meetings``,
        subnodes are left out.
        """
        nodes: list[units.Node] = []
        for meeting in sorted(self.meetings.values(), key=msorter):
            if (not max_dt or meeting.dt <= max_dt) and (
                not min_dt or meeting.dt >= min_dt
            ):
                nodes.append(meeting)
                if not only_meetings:
                    nodes.extend(meeting)
        return nodes

    def get_nodes2common_allocations(
        self,
        name1: units.Name,
        name2: units.Name,
        both_directions: bool = False,
    ) -> list[units.Node]:
        """Return the nodes where ``name2`` assists ``name1``.

        With ``both_directions``, nodes where ``name1`` assists ``name2`` are
        included and all are sorted by dt.
        """
        nodes = [n for n in self.get_nodes2name(name1) if name2 in n.assistants]
        if both_directions:
            nodes.extend(
                n
                for n in self.get_nodes2assistant(name1)
                if name2 == n.name and n not in nodes
            )
            return sorted(nodes, key=lambda n: n.get_dt())  # sort new!
        return nodes

    def get_nodes2studies(
        self,
        name: units.Name,
        at_same_dt: bool = False,
        ign_nodes: Iterable[units.Node] | None = None,
    ) -> dict[units.StudyId, list[units.JNode]]:
        """Group the nodes of a student by study.

        Return a dict like {(study_src, study_num): [nodes], ..}. With
        ``at_same_dt``, all nodes with the same study at the same date are
        collected, else only the first of them. ``ign_nodes`` are left out.
        """
        ignored = set(ign_nodes or ())  # a set is faster to check

        nodes2name = self.get_nodes2name(name)
        checker = set()  # checks studies at same datetime
        nodes2studies: dict[units.StudyId, list[units.JNode]] = {}

        # Get used studies and save them in a dict {study:[nodes]}
        for node in nodes2name:
            if isinstance(node, units.JNode) and (
                not ignored or node not in ignored
            ):
                study_id = node.get_study_id(with_point=False)
                same_date_check = (node.get_dt(), study_id)
                if at_same_dt or same_date_check not in checker:
                    checker.add(same_date_check)
                    nodes = nodes2studies.setdefault(study_id, [])
                    nodes.append(node)
        del checker
        return nodes2studies

    def find_nodes(
        self, filter_func: Callable[[units.Node], bool] = lambda x: True
    ) -> list[units.Node]:
        """Return the sorted nodes that ``filter_func`` accepts."""
        return [node for node in self.sorted(True) if filter_func(node)]

    def swap(
        self,
        node1: units.Node,
        node2: units.Node,
        attributes: list[str] | None = None,
    ) -> None:
        """Swap the ``attributes`` of two nodes, by default the name."""
        if attributes is None:
            attributes = ["name"]
        for attr in attributes:
            if hasattr(node1, attr) and hasattr(node2, attr):
                node1value = getattr(node1, attr)
                node2value = getattr(node2, attr)
                setattr(node1, attr, node2value)
                setattr(node2, attr, node1value)
        self.__core_buf_upd_queue.update((0, 1, 2))

    def change_name(self, oldname: units.Name, newname: units.Name) -> None:
        """Change the name (student and assistants) in all nodes.

        Both names are tuples of family name and first name.
        """
        for node in self.sorted(True):
            if node.name == oldname:
                node.name = newname
            if oldname in node.assistants:
                node.replace_assistant(oldname, newname)
        self.__core_buf_upd_queue.update((1, 2))

    def change_type(
        self, oldtype: units.MeetingType, newtype: units.MeetingType
    ) -> None:
        """Change the type of all meetings with ``oldtype``.

        A meeting keeps it if one with ``newtype`` exists at the same time.
        """
        idns = {meeting.get_id() for meeting in self}
        for meeting in self:
            # Date and type identify a meeting; a second one would be lost
            if meeting.mtyp == oldtype and (meeting.dt, newtype) not in idns:
                meeting.mtyp = newtype
                idns.add(meeting.get_id())
        self.update_core_buffers()


# ============================================================================ #
# Meeting models


class MeetingModels:
    """The user's meeting models by name; templates for new meetings.

    Several models can have the same meeting type. A user-defined type has the
    name of the model it was created with.
    """

    def __init__(self) -> None:
        # like {name: meeting, ..}
        self.models: dict[str, units.MNode] = {}

    def __iter__(self) -> Iterator[units.Node]:
        """Iterate through all models and their nodes."""
        return self.iter_all()

    # ========== #

    def iter_all(self) -> Iterator[units.Node]:
        """Iterate through all models and their nodes."""
        for meeting in self.models.values():
            yield meeting
            yield from meeting

    def iter_meetings(self) -> Iterator[units.MNode]:
        """Iterate through all models."""
        yield from self.models.values()

    def get_types(self) -> list[str]:
        """Return the user-defined meeting types, sorted."""
        mtyps = {m.mtyp for m in self.models.values()}
        return sorted(t for t in mtyps if isinstance(t, str))

    def get_copy_name(self, name: str) -> str:
        """Return ``name`` with the next free counter, e.g. 'Duty (2)'."""
        base = re.sub(r" \(\d+\)$", "", name)
        return next(
            new
            for i in itertools.count(2)
            if (new := f"{base} ({i})") not in self.models
        )

    def get_free_name(self, name: str) -> str:
        """Return ``name``, if necessary with a counter."""
        return self.get_copy_name(name) if name in self.models else name

    def change_name(self, oldname: units.Name, newname: units.Name) -> None:
        """Change the student and assistant name in all models and subnodes.

        Both names are tuples of family name and first name.
        """
        for node in self.iter_all():
            if node.name == oldname:
                node.name = newname
            if oldname in node.assistants:
                node.replace_assistant(oldname, newname)


class MeetingBlocker:
    """Date ranges per meeting type in which meetings are blocked."""

    def __init__(self) -> None:
        # Like {(meeting typ, start_date, end_date): comment}
        self.blockers: dict[
            tuple[units.MeetingType, datetime.date, datetime.date], str
        ] = {}

        # This is a temporary, dynamic buffer storing a flat map of all
        # blocker date ranges. It allows much faster access when checking
        # blocked dates.
        self._flat_blockers: dict[
            tuple[units.MeetingType | None, datetime.date], str
        ] = {}

    # ========== #

    def __setstate__(self, state: dict[str, object]) -> None:
        """Update the core buffers after unpickling."""
        self.__dict__.update(state)
        self.update_core_buffers()

    def __getstate__(self) -> dict[str, object]:
        """Exclude temporary flat blockers buffer from pickling."""
        state = self.__dict__.copy()
        del state["_flat_blockers"]
        return state

    # ========== #

    def update_core_buffers(self) -> None:
        """Update the flat blockers dict; needed after changing blockers."""
        self._flat_blockers = {}
        single_day_span = datetime.timedelta(days=1)
        for data, comment in self.blockers.items():
            mtyp, start, end = data
            if start >= end:
                self._flat_blockers[(mtyp, start)] = comment
            else:
                while start <= end:
                    self._flat_blockers[(mtyp, start)] = comment
                    start += single_day_span

    def change_type(
        self, oldtype: units.MeetingType, newtype: units.MeetingType
    ) -> None:
        """Move the blockers of ``oldtype``; an existing one wins."""
        for block_id in list(self.blockers):
            mtyp, start, end = block_id
            if mtyp == oldtype:
                comment = self.blockers.pop(block_id)
                self.blockers.setdefault((newtype, start, end), comment)
        self.update_core_buffers()

    def get_blocker(
        self, mtyp: int | str | None, date: datetime.date
    ) -> str | None:
        """Return the blocker comment to the given mtyp and date."""
        if not self._flat_blockers and self.blockers:
            self.update_core_buffers()

        blocker = self._flat_blockers.get((mtyp, date))
        if blocker is None:
            # Check for a general blocker, where the meeting type is
            # unspecified.
            blocker = self._flat_blockers.get((0, date))
        return blocker
