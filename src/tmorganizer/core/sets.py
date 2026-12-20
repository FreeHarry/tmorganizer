# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Stores the data sets objects for usage in this package."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, overload

from tmorganizer import conf
from tmorganizer.core import units

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

# ============================================================================ #


def get_min_max_dt2year(year: int, scope_extension: int = 0) -> tuple:
    """Return the first datetime and the last datetime to the given year.

    :param scope_extension: number of days that extend the both scope
        directions.
    """
    min_date = datetime.datetime(year, 1, 1)
    max_date = datetime.datetime(year, 12, 31, 23, 59, 59)
    if scope_extension:
        min_date -= datetime.timedelta(scope_extension)
        max_date += datetime.timedelta(scope_extension)
    return min_date, max_date


def msorter(mnode: units.MNode) -> tuple:
    """Meeting sort function."""
    dt, mtyp = mnode.get_id()
    if isinstance(mtyp, int):
        mtyp = conf.MEETING_TYPES.get(mtyp, "")
    return (dt, mtyp)


# ============================================================================ #


class Students:
    def __init__(self, students: dict | None = None) -> None:
        """Manage Student objects; iterating yields the students.

        :param students: a dictionary like {student id: Student object, ...}.
        """
        if students is None:
            students = {}
        self.students: dict[tuple, units.Student] = students

    def __iter__(self) -> Iterator[units.Student]:
        return iter(self.students.values())

    def __len__(self) -> int:
        return len(self.students)

    # ========== #

    def has(self, student_or_name: tuple | units.Student) -> bool:
        """Checks the existence of student or student name."""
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
        self, idn: tuple, default: units.Student | None = None
    ) -> units.Student | None:
        """Returns a Student object from id.

        :param idn: Student object id (tuple of students familyname and
            firstname).
        :param default: if doesn't exist id return the value of default.
        """
        return self.students.get(idn, default)

    def get2node(
        self, node: units.Node, default: units.Student | None = None
    ) -> units.Student | None:
        """Returns the Student object named in the node.

        :param node: instance or inheritance of class Node.
        :param default: if doesn't exist id return the value of default.
        """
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
        """Return a new instance of Students that hold filtered students.

        :param filter_func: filter function that takes a student as argument.
        """
        filter_students = Students()
        for student in self:
            if filter_func(student):
                filter_students.set(student)
        return filter_students

    # ========== #

    def get_all(self) -> list:
        """Returns all students."""
        return sorted(self)

    def get_all_names(self) -> list:
        """Returns all student name strings."""
        return [s.get_name_str() for s in sorted(self)]

    def get_males(self) -> list:
        """Returns all male students."""
        return [s for s in sorted(self) if s.is_male()]

    def get_male_names(self) -> list:
        """Returns all male student name strings."""
        return [s.get_name_str() for s in sorted(self) if s.is_male()]

    def get_females(self) -> list:
        """Returns all female students."""
        return [s for s in sorted(self) if s.is_female()]

    def get_female_names(self) -> list:
        """Returns all female student name strings."""
        return [s.get_name_str() for s in sorted(self) if s.is_female()]

    def get_undefined(self) -> list:
        """Returns all undefined students."""
        return [s for s in sorted(self) if s.is_undefined()]

    def get_undefined_names(self) -> list:
        """Returns all undefined student name strings."""
        return [s.get_name_str() for s in sorted(self) if s.is_undefined()]

    # ========== #

    def get_abbreviations(
        self,
        student: units.Student,
        familyname: str | None = None,
        incl_student: bool = False,
    ) -> list:
        """Returns the non-empty first name abbreviations of a family name.

        :param student: instance of class Student.
        :param familyname: defines the familyname; default is from given
            student.
        :param incl_student: if True the abbreviation of the given student is
            also included. Default is False.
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


class Meetings:
    def __init__(self, meetings: dict | None = None) -> None:
        """Manage meetings (MNode objects) in a dict by their ids.

        :param meetings: a dict of meetings like {meeting id: MNode object, ..}.
        """

        if meetings is None:
            meetings = {}
        self.meetings: dict[tuple, units.MNode] = meetings

        # Set and initialize core buffers. They also used for fast access to
        # some meeting attributes. The queue contains the buffer ids that
        # must be updated before accessing.
        self.__core_buf_upd_queue: set[int] = set()
        self.__nodes2names: dict[tuple, list[units.Node]] = {}
        self.__nodes2assistants: dict[tuple, list[units.Node]] = {}
        self.update_core_buffers()

    def __iter__(self) -> Iterator[units.MNode]:
        return iter(self.meetings.values())

    def __len__(self) -> int:
        return len(self.meetings)

    # ========== #

    def has(self, meeting: units.Node) -> bool:
        """Return True if meeting is in meetings.

        :param meeting: instance of class MNode().
        """
        if isinstance(meeting, units.MNode):
            return meeting.get_id() in self.meetings
        else:
            raise ValueError("Wrong type")

    def set(self, meeting: units.MNode) -> None:
        """Set meeting to meetings. Overwrite existing one.

        :param meeting: instance of class MNode().
        """
        self.meetings[meeting.get_id()] = meeting
        self.__core_buf_upd_queue.update((0, 1, 2))

    def delete(self, meeting: units.MNode) -> None:
        """Delete an existing meeting.

        :raises KeyError: If the meeting doesn't exist.

        :param meeting: instance of class MNode().
        """
        del self.meetings[meeting.get_id()]
        self.__core_buf_upd_queue.update((1, 2))

    def update(
        self, newmeeting: units.MNode, check_equality: bool = False
    ) -> bool:
        """Update the meeting with *newmeeting*, or add it if it is new.

        Each node's typ, title, title_id, scheme, length, study, study_src,
        study_point and gap are updated.

        :param newmeeting: instance of class MNode().
        :param check_equality: if True, checks the equality of existing and new
            structure. Update and return True if they are equal. Otherwise
            updating is cancelled and return False.
        """
        existmeeting = self.meetings.get(newmeeting.get_id())
        if existmeeting is None:
            self.set(newmeeting)  # if there is no existing, set it directly
            return True

        # Check equality of existing and new structure
        if check_equality and (
            existmeeting.mtyp != newmeeting.mtyp
            or not existmeeting.is_equal_structure(newmeeting, True)
        ):
            return False

        # Update meeting type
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

    def sorted(
        self, subnodes: bool = False, reverse: bool = False
    ) -> list[units.Node]:
        """Returns a sorted list of all meetings.

        :param subnodes: if True, returns all subnodes of meetings, too.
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
        """Reproduce it for testing huge data.

        :param years: the year multiplier.
        :param minutes: the minute multiplier; max 59.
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

        :param reset_quick_access: buffer ids, that should be reset.
        """

        # Adder
        def add(
            buf: dict,
            key: tuple,
            value: units.Node,
        ) -> None:
            if key not in buf:
                buf[key] = []
            buf[key].append(value)

        # Check given attributes
        if not reset_quick_access:
            reset_quick_access = (0, 1, 2)  # reset all

        # Update reset buffer
        self.__core_buf_upd_queue.update(reset_quick_access)

        # Reset meetings to ids; actuality-id = 0
        if 0 in self.__core_buf_upd_queue:
            self.meetings = {m.get_id(): m for m in self}

        # Sort it for next buffer building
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
        self, idn: tuple, default: units.MNode | None = None
    ) -> units.MNode | None:
        """Returns the meeting from id.

        :param idn: meeting id.
        :param default: default return object, if meeting id is not in meetings.
        """
        return self.meetings.get(idn, default)

    @overload
    def get_node(self, idn: tuple, index: tuple) -> units.Node | None: ...

    @overload
    def get_node[D](
        self, idn: tuple, index: tuple, default: D
    ) -> units.Node | D: ...

    def get_node(
        self, idn: tuple, index: tuple, default: object = None
    ) -> object:
        """Returns the node if it exist anywhere inside the meetings.

        :param idn: meeting id.
        :param index: the node index.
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
        meeting_types: list | None = None,
    ) -> list[units.MNode]:
        """Returns the meetings of the given year, sorted by dt.

        :param year: the year (string or int).
        :param scope_extension: number of days that extend the both scope
            directions.
        :param meeting_types: list of meeting types which should be considered.
            If empty, all meetings are take into account.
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
        """Returns a dict like {year:meetings, ..}."""
        years: dict[int, list[units.MNode]] = {}
        for meeting in self:
            meetings = years.setdefault(meeting.dt.year, [])
            meetings.append(meeting)
        return years

    def get_nodes2name(self, name: tuple) -> list[units.Node]:
        """Return a list of all nodes to the given name assigned as master.

        :param name: student name.
        """
        if self.__core_buf_upd_queue or not self.__nodes2names:
            self.update_core_buffers(1)
        return self.__nodes2names.get(name, [])

    def get_nodes2names(self) -> dict[tuple, list[units.Node]]:
        """Returns a dict like {name:nodes, ..}."""
        if self.__core_buf_upd_queue or not self.__nodes2names:
            self.update_core_buffers(1)
        return self.__nodes2names

    def get_nodes2assistant(self, name: tuple) -> list[units.Node]:
        """Return a list of all nodes to the given name assigned as assistant.

        :param name: student name.
        """
        if self.__core_buf_upd_queue or not self.__nodes2assistants:
            self.update_core_buffers(2)
        return self.__nodes2assistants.get(name, [])

    def get_nodes2assistants(self) -> dict[tuple, list[units.Node]]:
        """Returns a dict like {name:nodes, ..}."""
        if self.__core_buf_upd_queue or not self.__nodes2assistants:
            self.update_core_buffers(2)
        return self.__nodes2assistants

    def get_nodes2period(
        self,
        min_dt: datetime.datetime | None,
        max_dt: datetime.datetime | None,
        only_meetings: bool = False,
    ) -> list[units.Node]:
        """Return a list of all nodes to a time period.

        :param min_dt: minimal datetime as instance of datetime.datetime object.
        :param max_dt: maximal datetime as instance of datetime.datetime object.
        :param only_meetings: if True, return only meeting nodes.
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
        self, name1: tuple, name2: tuple, both_directions: bool = False
    ) -> list[units.Node]:
        """Return the nodes where *name2* assists *name1*.

        :param name1: student name.
        :param name2: the name of the student's assistant.
        :param both_directions: if True, return common allocations in both
            directions, means 'name1=>name2' and 'name2=>name1'. By default only
            the first direction is considered.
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
        name: tuple,
        at_same_dt: bool = False,
        ign_nodes: Iterable[units.Node] | None = None,
    ) -> dict[tuple, list[units.JNode]]:
        """Return a dict like {(study_src, study_num):[nodes], ...}.

        :param name: student name (name and firstname).
        :param at_same_dt: if True, collect also nodes at same date with same
            study. Else take only the first node of these.
        :param ign_nodes: a set of nodes, that should be ignored at dictionary
            building. Default is None.
        """
        ignored = set(ign_nodes or ())  # a set is faster to check

        # Collect nodes from one student
        nodes2name = self.get_nodes2name(name)
        checker = set()  # checks studies at same datetime
        nodes2studies: dict[tuple, list[units.JNode]] = {}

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
        """Return a list of filtered nodes.

        :param filter_func: filter function that takes a node as argument.
        """
        return [node for node in self.sorted(True) if filter_func(node)]

    def swap(
        self,
        node1: units.Node,
        node2: units.Node,
        attributes: list | None = None,
    ) -> None:
        """Swaps the given attributes of node 1 with node 2, if possible.

        :param node1: instance or inheritance of class Node.
        :param node2: instance or inheritance of class Node.
        :param attributes: a list of attributes that should be swapped.
        """
        if attributes is None:
            attributes = ["name"]
        for attr in attributes:
            if hasattr(node1, attr) and hasattr(node2, attr):
                node1value = getattr(node1, attr)
                node2value = getattr(node2, attr)
                setattr(node1, attr, node2value)
                setattr(node2, attr, node1value)
        self.__core_buf_upd_queue.update((0, 1, 2))

    def change_name(self, oldname: tuple, newname: tuple) -> None:
        """Change the name (student and assistants) in all nodes.

        :param oldname: tuple of old familyname and firstname.
        :param newname: tuple of new familyname and firstname.
        """
        for node in self.sorted(True):
            if node.name == oldname:
                node.name = newname
            for _i, assistant in enumerate(list(node.assistants)):
                if assistant == oldname and oldname != newname:
                    node.assistants[newname] = node.assistants.pop(oldname)
        self.__core_buf_upd_queue.update((1, 2))


# ============================================================================ #


class MeetingModels:
    def __init__(self) -> None:
        """This class stores meeting models."""
        # like {meeting typ: meeting, ..}
        self.models: dict[int | str, units.MNode] = {}

    def __iter__(self) -> Iterator[units.Node]:
        """Initialize iteration on the object itself."""
        return self.iter_all()

    # ========== #

    def iter_all(self) -> Iterator[units.Node]:
        """Iter through all meetings and its subnode."""
        for meeting in self.models.values():
            yield meeting
            yield from meeting

    def iter_meetings(self) -> Iterator[units.MNode]:
        """Iter through all meetings."""
        yield from self.models.values()

    def change_name(self, oldname: tuple, newname: tuple) -> None:
        """Change the student and assistant name in all models and subnodes.

        :param oldname: tuple of old familyname and firstname.
        :param newname: tuple of new familyname and firstname.
        """
        for node in self.iter_all():
            if node.name == oldname:
                node.name = newname
            for _i, assistant in enumerate(list(node.assistants)):
                if assistant == oldname and oldname != newname:
                    node.assistants[newname] = node.assistants.pop(oldname)


class MeetingBlocker:
    def __init__(self) -> None:
        """This class stores meeting blocker."""
        # Like {(meeting typ, start_date, end_date): comment}
        self.blockers: dict[tuple, str] = {}

        # This is a temporary and dynamically buffer storing a flat map of all
        # blocker date ranges. It allows much faster access when checking
        # blocked dates.
        self._flat_blockers: dict[tuple, str] = {}

    # ========== #

    def __setstate__(self, state: dict) -> None:
        """Update the core buffers after unpickling."""
        self.__dict__.update(state)
        self.update_core_buffers()

    def __getstate__(self) -> dict:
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
