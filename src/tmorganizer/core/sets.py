# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Stores the data sets objects for usage in this package.
"""

import datetime

from tmorganizer import conf
from tmorganizer.core import units

# ============================================================================ #


def get_min_max_dt2year(year, scope_extension=0):
    """
    Return the first datetime and the last datetime to the given year.
    scope_extension = number of days that extend the both scope directions
    """
    min_date = datetime.datetime(year, 1, 1)
    max_date = datetime.datetime(year, 12, 31, 23, 59, 59)
    if scope_extension:
        min_date -= datetime.timedelta(scope_extension)
        max_date += datetime.timedelta(scope_extension)
    return min_date, max_date


def msorter(mnode):
    """Meeting sort function."""
    dt, mtyp = mnode.get_id()
    if isinstance(mtyp, int):
        mtyp = conf.MEETING_TYPES.get(mtyp, "")
    return (dt, mtyp)


# ============================================================================ #


class Students:
    def __init__(self, students=None):
        """
        Represents an object that managed Student objects. You can iterate
        about a the instance.
        students = a dictionary like {student id: Student object, ...}
        """
        if students is None:
            students = {}
        self.students = students

    def __iter__(self):
        return iter(self.students.values())

    def __len__(self):
        return len(self.students)

    # ========== #

    def has(self, student_or_name):
        """Checks the existence of student or student name"""
        if isinstance(student_or_name, units.Student):
            return student_or_name.get_id() in self.students
        else:
            return student_or_name in self.students

    def set(self, student):
        """Set a student"""
        self.students[student.get_id()] = student

    def delete(self, student):
        """Delete a student"""
        del self.students[student.get_id()]

    def update_core_buffers(self):
        """
        Reset and update (synchronize) the student dictionary object
        according all contained students.
        That is an important operation after changing student ids (name)!
        """
        self.students = dict((s.get_id(), s) for s in self)

    def get(self, idn, default=None):
        """
        Returns a Student object from id
        idn = Student object id (tuple of students familyname and firstname)
        default = if doesn't exist id return the value of default
        """
        return self.students.get(idn, default)

    def get2node(self, node, default=None):
        """
        Returns a Student object from node; it looks inside node and takes name
        node = instance or inheritance of class Node
        default = if doesn't exist id return the value of default
        """
        return self.students.get(node.name, default)

    def update(self, students):
        """
        Update students with other students (instance of class Students
        or any iterable with students); existing ones will be overwritten
        """
        if isinstance(students, Students):
            self.students.update(students)
        else:
            for student in students:
                self.set(student)

    def find(self, filter_func=lambda x: True):
        """
        Return a new instance of Students that hold filterd students.
        filter_func = filter function that takes a student as argument
        """
        filter_students = Students()
        for student in self:
            if filter_func(student):
                filter_students.set(student)
        return filter_students

    # ========== #

    def get_all(self):
        """Returns all students"""
        return [s for s in sorted(self)]

    def get_all_names(self):
        """Returns all student name strings"""
        return [s.get_name_str() for s in sorted(self)]

    def get_males(self):
        """Returns all male students"""
        return [s for s in sorted(self) if s.is_male()]

    def get_male_names(self):
        """Returns all male student name strings"""
        return [s.get_name_str() for s in sorted(self) if s.is_male()]

    def get_females(self):
        """Returns all female students"""
        return [s for s in sorted(self) if s.is_female()]

    def get_female_names(self):
        """Returns all female student name strings"""
        return [s.get_name_str() for s in sorted(self) if s.is_female()]

    def get_undefined(self):
        """Returns all undefined students"""
        return [s for s in sorted(self) if s.is_undefined()]

    def get_undefined_names(self):
        """Returns all undefined student name strings"""
        return [s.get_name_str() for s in sorted(self) if s.is_undefined()]

    # ========== #

    def get_abbreviations(self, student, familyname=None, incl_student=False):
        """
        Returns a list of current abbreviations in reference to the familyname
        (empty abbreviations are excluded).
        student = instance of class Student
        familyname = defines the familyname; default is from given student
        incl_student = if True the abbreviation of the given student is also
                       included. Default is False.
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
    def __init__(self, meetings=None):
        """
        Meetings presents a list of meetings (MNode objects). Meetings are
        managed inside a dictionary object.
        meetings = a dict of meetings like {meeting id: MNode object, ..}
        """

        if meetings is None:
            meetings = {}
        self.meetings = meetings

        # Set and initialize core buffers. They also used for fast access to
        # some meeting attributes. The queue contains the buffer ids that
        # must be updated before accessing.
        self.__core_buf_upd_queue = set()
        self.update_core_buffers()

    def __iter__(self):
        return iter(self.meetings.values())

    def __len__(self):
        return len(self.meetings)

    # ========== #

    def has(self, meeting):
        """
        Return True if meeting is in meetings.
        meeting = instance of class MNode()
        """
        if isinstance(meeting, units.MNode):
            return meeting.get_id() in self.meetings
        else:
            raise ValueError("Wrong type")

    def set(self, meeting):
        """
        Set meeting to meetings. Overwrite existing one.
        meeting = instance of class MNode()
        """
        self.meetings[meeting.get_id()] = meeting
        self.__core_buf_upd_queue.update((0, 1, 2))

    def delete(self, meeting):
        """
        Delete meeting from meetings. MNode must exist, else an error
        will raised.
        meeting = instance of class MNode()
        """
        del self.meetings[meeting.get_id()]
        self.__core_buf_upd_queue.update((1, 2))

    def update(self, newmeeting, check_equality=False):
        """
        Update a meeting with the given new meeting. If the meeting doesn't
        exist set it new. The updating process affects the following attributes
        of each node: typ, title, title_id, scheme, length, study, study_src,
        study_point and gap.
        newmeeting = instance of class MNode()
        check_equality = if True, checks the equality of existing and new
                         structure. Update and return True if they are equal.
                         Otherwise updating is cancelled and return False.
        """
        existmeeting = self.meetings.get(newmeeting.get_id())
        if existmeeting is None:
            self.set(newmeeting)  # if there is no existing, set it directly
            return True

        # Check equality of existing and new structure
        if check_equality:
            if existmeeting.mtyp != newmeeting.mtyp:
                return False
            elif not existmeeting.is_equal_structure(newmeeting, True):
                return False

        # Update meeting type
        if newmeeting.mtyp:
            existmeeting.mtyp = newmeeting.mtyp

        # Do updating:
        # Node positions of the existing and new node must be identical. New
        # child nodes are added as well.
        def do_update(edata, ndata):
            for i, nnode in enumerate(ndata.children):
                try:
                    enode = edata.children[i]
                    if not isinstance(nnode, type(enode)):
                        # Todo: handle different structure better!
                        continue
                    is_jnode = isinstance(nnode, units.JNode)

                    if nnode.typ:
                        enode.typ = nnode.typ
                    enode.title = nnode.title
                    enode.title_id = nnode.title_id
                    enode.scheme = nnode.scheme
                    enode.length = nnode.length
                    enode.gap = nnode.gap
                    if is_jnode:
                        enode.study = nnode.study
                        enode.study_src = nnode.study_src
                        enode.study_point = nnode.study_point

                    # Update duplicate nodes, too!
                    if isinstance(enode, units.JNode) and enode.children:
                        for dnode in enode.children:
                            if nnode.typ:
                                dnode.typ = nnode.typ
                            dnode.title = nnode.title
                            dnode.title_id = nnode.title_id
                            dnode.scheme = nnode.scheme
                            dnode.length = nnode.length
                            dnode.gap = nnode.gap
                            if is_jnode:
                                dnode.study = nnode.study
                                dnode.study_src = nnode.study_src
                                dnode.study_point = nnode.study_point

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

    def sorted(self, subnodes=False, reverse=False):
        """
        Returns a sorted list of all meetings.
        subnodes = if True, returns all subnodes of meetings, too
        """
        nodes = sorted(self.meetings.values(), key=msorter)
        if subnodes:
            allnodes = []
            for meeting in nodes:
                allnodes.append(meeting)
                for node in meeting:
                    allnodes.append(node)
            nodes = allnodes
        if reverse:
            nodes.reverse()
        return nodes

    def reproduce_for_testing(self, years=10, minutes=10):
        """
        Reproduce it for testing huge data.
        years = the year multiplier
        minutes = the minute multiplier; max 59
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
        self.meetings = dict((m.get_id(), m) for m in testmeetings)

    def update_core_buffers(self, *reset_quick_access):
        """
        Update meeting and quick access buffers. It is always important if
        meeting id's or certain child attributes are changed!
        reset_quick_access = buffer ids, that should be reset
        """

        # Adder
        def add(buf, key, value):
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
            self.meetings = dict((m.get_id(), m) for m in self)

        # Sort it for next buffer building
        sorted_meetings = self.sorted()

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

    def get(self, idn, default=None):
        """
        Returns the meeting from id.
        idn = meeting id
        default = default return object, if meeting id is not in meetings
        """
        return self.meetings.get(idn, default)

    def get_node(self, idn, index, default=None):
        """
        Returns the node if it exist anywhere inside the meetings.
        idn = meeting id
        index = the node index
        """
        meeting = self.get(idn)
        if meeting is not None:
            if index == ():
                return meeting
            for nindex, node in meeting.iter_all2():
                if nindex == index:
                    return node
        return default

    def get2year(self, year, scope_extension=0, meeting_types=[]):
        """
        Returns  a list of all meetings from the given year. They are
        sorted to dt.
        year = the year (string or int)
        scope_extension = number of days that extend the both scope directions
        meeting_types = list of meeting types which should be considered. If
                        empty, all meetings are take into account.
        """

        def mfilter(m):
            return not meeting_types or m.mtyp in meeting_types

        mind, maxd = get_min_max_dt2year(int(year), scope_extension)
        meetings_per_year = [
            m
            for m in self.meetings.values()
            if mfilter(m) and mind <= m.dt <= maxd
        ]
        return sorted(meetings_per_year, key=msorter)

    def get2years(self):
        """Returns a dict like {year:meetings, ..}"""
        years = {}
        for meeting in self:
            meetings = years.setdefault(meeting.dt.year, [])
            meetings.append(meeting)
        return years

    def get_nodes2name(self, name):
        """
        Return a list of all nodes to the given name assigned as master.
        name = student name
        """
        if self.__core_buf_upd_queue or not self.__nodes2names:
            self.update_core_buffers(1)
        return self.__nodes2names.get(name, [])

    def get_nodes2names(self):
        """Returns a dict like {name:nodes, ..}"""
        if self.__core_buf_upd_queue or not self.__nodes2names:
            self.update_core_buffers(1)
        return self.__nodes2names

    def get_nodes2assistant(self, name):
        """
        Return a list of all nodes to the given name assigned as assistant.
        name = student name
        """
        if self.__core_buf_upd_queue or not self.__nodes2assistants:
            self.update_core_buffers(2)
        return self.__nodes2assistants.get(name, [])

    def get_nodes2assistants(self):
        """Returns a dict like {name:nodes, ..}"""
        if self.__core_buf_upd_queue or not self.__nodes2assistants:
            self.update_core_buffers(2)
        return self.__nodes2assistants

    def get_nodes2period(self, min_dt, max_dt, only_meetings=False):
        """
        Return a list of all nodes to a time period.
        min_dt = minimal datetime as instance of datetime.datetime object
        max_dt = maximal datetime as instance of datetime.datetime object
        only_meetings = if True, return only meeting nodes
        """
        nodes = []
        for meeting in self.sorted():
            if (not max_dt or meeting.dt <= max_dt) and (
                not min_dt or meeting.dt >= min_dt
            ):
                nodes.append(meeting)
                if not only_meetings:
                    for node in meeting:
                        nodes.append(node)
        return nodes

    def get_nodes2common_allocations(self, name1, name2, both_directions=False):
        """
        Return a list of all nodes to a common allocation of given student
        with given assistant.
        name1 = student name
        name2 = the name of the student's assistant
        both_directions = if True, return common allocations in both directions,
                          means 'name1=>name2' and 'name2=>name1'. By default
                          only the first direction is considered.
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

    def get_nodes2studies(self, name, at_same_dt=False, ign_nodes=None):
        """
        Return a dict like {(study_src, study_num):[nodes], ...}.
        name = student name (name and firstname)
        at_same_dt = if True, collect also nodes at same date with same
                     study. Else take only the first node of these.
        ign_nodes = a set of nodes, that should be ignored at dictionary
                    building. Default is None.
        """
        if ign_nodes and not isinstance(ign_nodes, set):
            ign_nodes = set(ign_nodes)  # ensure a faster check!

        # Collect nodes from one student
        nodes2name = self.get_nodes2name(name)
        checker = set()  # checks studies at same datetime
        nodes2studies = {}

        # Get used studies and save them in a dict {study:[nodes]}
        for node in nodes2name:
            if isinstance(node, units.JNode):
                if not ign_nodes or node not in ign_nodes:
                    study_id = node.get_study_id(with_point=False)
                    same_date_check = (node.get_dt(), study_id)
                    if at_same_dt or same_date_check not in checker:
                        checker.add(same_date_check)
                        nodes = nodes2studies.setdefault(study_id, [])
                        nodes.append(node)
        del checker
        return nodes2studies

    def find_nodes(self, filter_func=lambda x: True):
        """
        Return a list of filtered nodes.
        filter_func = filter function that takes a node as argument
        """
        return [node for node in self.sorted(True) if filter_func(node)]

    def swap(self, node1, node2, attributes=["name"]):
        """
        Swaps the given attributes of node 1 with node 2, if possible.
        node1 = instance or inheritance of class Node
        node2 = instance or inheritance of class Node
        attributes = a list of attributes that should be swaped
        """
        for attr in attributes:
            if hasattr(node1, attr) and hasattr(node2, attr):
                node1value = getattr(node1, attr)
                node2value = getattr(node2, attr)
                setattr(node1, attr, node2value)
                setattr(node2, attr, node1value)
        self.__core_buf_upd_queue.update((0, 1, 2))

    def change_name(self, oldname, newname):
        """
        Change the name (student and assistants) in all nodes.
        oldname = tuple of old familyname and firstname
        newname = tuple of new familyname and firstname
        """
        for node in self.sorted(True):
            if node.name == oldname:
                node.name = newname
            for i, assistant in enumerate(list(node.assistants)):
                if assistant == oldname and oldname != newname:
                    node.assistants[newname] = node.assistants.pop(oldname)
        self.__core_buf_upd_queue.update((1, 2))


# ============================================================================ #


class MeetingModels:
    def __init__(self):
        """This class stores meeting models"""
        self.models = {}  # like {meeting typ: meeting, ..}

    def __iter__(self):
        """Initialize iteration on the object itself"""
        return self.iter_all()

    # ========== #

    def iter_all(self):
        """Iter through all meetings and its subnode"""
        for meeting in self.models.values():
            yield meeting
            for node in meeting:
                yield node

    def iter_meetings(self):
        """Iter through all meetings"""
        for meeting in self.models.values():
            yield meeting

    def change_name(self, oldname, newname):
        """
        Change the name (student and assistants) in all meeting models
        and all of its subnodes.
        oldname = tuple of old familyname and firstname
        newname = tuple of new familyname and firstname
        """
        for node in self.iter_all():
            if node.name == oldname:
                node.name = newname
            for i, assistant in enumerate(list(node.assistants)):
                if assistant == oldname and oldname != newname:
                    node.assistants[newname] = node.assistants.pop(oldname)


class MeetingBlocker:
    def __init__(self):
        """This class stores meeting blocker"""
        # Like {(meeting typ, start_date, end_date): comment}
        self.blockers = {}

        # This is a temporary and dynamically buffer storing a flat map of all
        # blocker date ranges. It allows much faster access when checking
        # blocked dates.
        self._flat_blockers = {}

    # ========== #

    def __setstate__(self, state):
        """Update the core buffers after unpickling"""
        self.__dict__.update(state)
        self.update_core_buffers()

    def __getstate__(self):
        """Exclude temporary flat blockers buffer from pickling"""
        state = self.__dict__.copy()
        del state["_flat_blockers"]
        return state

    # ========== #

    def update_core_buffers(self):
        """
        Update the flat blockers dict.
        That is an important operation after changing blockers!
        """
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

    def get_blocker(self, mtyp, date):
        """Return the blocker comment to the given mtyp and date"""
        if not self._flat_blockers and self.blockers:
            self.update_core_buffers()

        blocker = self._flat_blockers.get((mtyp, date))
        if blocker is None:
            # Check for a general blocker, where the meeting type is
            # unspecified.
            blocker = self._flat_blockers.get((0, date))
        return blocker
