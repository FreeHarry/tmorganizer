# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Stores the base objects/units for usage in this package."""

from __future__ import annotations

import contextlib
import copy
import datetime
import fnmatch
from typing import TYPE_CHECKING, Literal, Self, overload

import ablib.etc
import ablib.ospath

from tmorganizer import conf, imglib
from tmorganizer.core import agents
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    import wx

    from tmorganizer.core import sets
    from tmorganizer.core.project import Studies

# ============================================================================ #


def get_student2node(
    node_or_name: Node | tuple, students: sets.Students | None = None
) -> Student:
    """Returns the referenced student to the given node or name.

    :param node_or_name: instance of class Node or a name tuple.
    :param students: if None use it from current active project.
    """
    if not conf.p and students is None:
        raise NoProjectError("no project is opened")
    elif students is None:
        students = conf.get_active_project().students

    if isinstance(node_or_name, tuple):
        name = node_or_name
    else:
        name = node_or_name.name

    student = students.get(name)
    if student is None:
        student = Student(name)
    return student


def get_study_id_str(study_src: str, study: int | None, point: int = 0) -> str:
    """Get the study source, number and point as combined id string."""
    if not (study_src and study):
        return ""
    result = "-".join([study_src, str(study)])
    if point:
        result = " §".join([result, str(point)])
    return result


def get_study_str(
    study_src: str,
    study: int | None,
    point: int = 0,
    mode: int = 0,
    studies: Studies | None = None,
) -> str:
    """Returns the study string to the given study source and number.

    :param mode: 0: only the study name; 1: source, number and point (the
        id); 2: source, number, point and name; 3: source, number and name.
    :param studies: if None use it from current active project.
    """
    if not conf.p and studies is None:
        raise NoProjectError("no project is opened")
    elif studies is None:
        studies = conf.get_active_project().properties["studies"]

    study_names = studies.get(study_src, [])
    study_name = ""
    if study is not None:
        with contextlib.suppress(IndexError):
            study_name = study_names[study - 1]

    if mode == 0:
        return study_name
    elif mode == 1:
        return get_study_id_str(study_src, study, point)
    elif mode == 2:
        if not study_name:
            return get_study_id_str(study_src, study, point)
        study_id_str = get_study_id_str(study_src, study)
        if not point:
            return " ".join([study_id_str, study_name])
        return f"{study_id_str} {study_name}, §{point}"
    else:
        study_id_str = get_study_id_str(study_src, study)
        if not study_name:
            return study_id_str
        return " ".join([study_id_str, study_name])


def get_blocker(
    node: Node, mblocker: sets.MeetingBlocker | None = None
) -> str | None:
    """Return the blocker comment if the given node is blocked. Otherwise None.

    :param mblocker: if None use it from current active project.
    """
    if not conf.p and mblocker is None:
        raise NoProjectError("no project is opened")
    elif mblocker is None:
        mblocker = conf.get_active_project().mblocker

    mtyp = node.get_mtyp()
    date = node.get_dt().date()
    return mblocker.get_blocker(mtyp, date)


def week_of_month(dt: datetime.datetime, full: bool = True) -> int:
    """Returns the week of the month to the given date.

    :param full: if True, the first week have to be a full week and the days
        before are counted to the last week of the previous month.
    """
    firstdaydate = dt.replace(day=1)
    weekday = firstdaydate.weekday()
    dom = dt.day
    adjusted_dom = dom + weekday
    if full and weekday > 0:
        adjusted_dom -= 7
    week = int(-(-adjusted_dom // 7))
    if not week:
        week = week_of_month(firstdaydate - datetime.timedelta(1))
    return week


# ============================================================================ #


class NoProjectError(Exception):
    """Represents an no project error."""

    pass


# ============================================================================ #


class Base(ablib.etc.Comparable):
    """Base of the data classes in this module; not for direct use."""

    name: tuple

    def __str__(self) -> str:
        return str(self.get_id())

    def __repr__(self) -> str:
        return repr(self.get_id())

    def __hash__(self) -> int:
        return hash(self.get_id())

    def __setstate__(self, state: dict) -> None:
        self.__dict__.update(state)

    def __getstate__(self) -> dict:
        return self.__dict__

    # ========== #

    def _cmpkey(self) -> int | tuple:
        """Comparable key; used in ablib.etc.Comparable."""
        return self.get_id()

    # ========== #

    def get_id(self) -> int | tuple:
        """Return the id for this object; it is overwriteable."""
        return id(self)

    def get_deepcopy(self) -> Self:
        """Returns a deep copy of the object."""
        return copy.deepcopy(self)

    def get_cmp_buffer(
        self,
        attr_names: list | None = None,
        exclude: bool = False,
        respect_dict_order: bool = False,
    ) -> list:
        """Returns a compare buffer (list) object of attribute values.

        :param attr_names: ifnot empty, only the given names will be considered.
        :param exclude: if True, the given attributes are excluded; else they
            are included.
        :param respect_dict_order: if True the order of dict is also respected.
        """
        if attr_names is None:
            attr_names = []
        buf = []
        for attr in sorted(self.get_deepcopy().__dict__):
            if attr_names and (
                (exclude and attr in attr_names)
                or (not exclude and attr not in attr_names)
            ):
                continue

            value = getattr(self, attr)
            if respect_dict_order and isinstance(value, dict):
                buf.append(list(value.items()))
            else:
                buf.append(value)
        return buf

    # ========== #

    def get_name_str(self) -> str:
        """Returns the full name; family name and first name space-separated."""
        return ubase.dispname(self.name)

    def get_name_lower(self) -> tuple:
        """Returns the name tuple (familyname, firstname) in lower case."""
        return (self.name[0].lower(), self.name[1].lower())

    # ========== #

    def is_empty(self) -> bool:
        """Checks whether object is empty; it is overwriteable."""
        return False

    def is_same_name(self, name: tuple) -> bool:
        """Checks case-insensitively whether *name* equals the own name."""
        return self.get_name_lower() == (name[0].lower(), name[1].lower())

    def has_name(self) -> bool:
        """Return True if object has a name and False if not."""
        return bool(self.name[0] or self.name[1])

    # ========== #

    def match_name(self, pattern: str) -> bool:
        """Match *pattern* (fnmatch) to the full name, family name first."""
        return fnmatch.fnmatch(self.get_name_str(), pattern)


# ============================================================================ #


class Student(Base):
    def __init__(
        self,
        name: tuple = ("", ""),
        phone_no: str = "",
        mailto: str = "",
        groups: set | None = None,
    ) -> None:
        """Represent a student.

        :param name: tuple of students familyname and firstname.
        :param phone_no: phone number as string.
        :param mailto: mail address (various can be separated with ',').
        :param groups: a set of strings that define the groups to that belongs
            the student. If the group name is a number, it represents one of the
            standard groups; see conf.STUDENT_GROUPS.
        """

        self.name = name
        self.phone_no = phone_no
        self.mailto = mailto
        self.groups = groups or set()
        self.male = False
        self.female = False

        # Represents the abbreviation of students firstname
        self.afname = ""

        # Student mode; 1 => active, 2 => passive, 3 => archived
        self.mode = 1

        # Allocation priority; value in percent -300% <= 0 => +300%
        # 0 is normal
        self.aprio = 0

        # Allocation message/note and student comment
        self.amsg = ""
        self.comment = ""

        # Student absences like {(start_date, end_date): comment,..}
        self.absences: dict[tuple, str] = {}

        # Congregation info
        self.congregation = ""

        # Congregation membership/scope. Differ between intern and extern
        # students.
        self.extern = False

    # ========== #

    @overload
    def get_unique_attr(self, as_dict: Literal[True]) -> dict[str, str]: ...

    @overload
    def get_unique_attr(
        self, as_dict: Literal[False] = False
    ) -> list[tuple[str, str]]: ...

    def get_unique_attr(
        self, as_dict: bool = False
    ) -> dict[str, str] | list[tuple[str, str]]:
        """Return the student's unique attributes as (name, value) pairs.

        Each unique attribute name starts with 's_'.

        :param as_dict: if True, returns it as a ordered dict.
        """
        unique_attr = [
            (r"s_name", self.get_name_str()),
            (r"s_name_trimmed", self.get_name_str_trimmed()),
            (r"s_familyname", self.name[0]),
            (r"s_firstname", self.name[1]),
            (r"s_firstname_abbr", self.afname),
            (r"s_congregation", self.congregation),
            (r"s_extern", str(int(self.extern))),
            (r"s_extern_str", self.get_extern_str()),
            (r"s_phone_no", self.phone_no),
            (r"s_mailto", self.mailto),
            (r"s_mode", str(int(self.mode))),
            (r"s_mode_str", self.get_mode_str()),
            (r"s_groups", "; ".join(str(g) for g in self.groups)),
            (r"s_groups_str", self.get_groups_str()),
            (r"s_aprio", self.get_aprio_str()),
            (r"s_amsg", self.amsg),
            (r"s_comment", self.comment),
            (r"s_absences", self.get_absences_str(True)),
            (r"s_male", str(int(self.is_male()))),
            (r"s_female", str(int(self.is_female()))),
        ]

        if as_dict:
            return dict(unique_attr)
        return unique_attr

    def get_id(self) -> tuple:
        """Return the id for this object; a tuple like (name, firstname)."""
        return self.name

    def get_name_str_trimmed(self) -> str:
        """Returns the family name with the abbreviated first name, if any."""
        if self.afname:
            return ubase.dispname((self.name[0], self.afname))
        return self.get_name_str()

    def get_gender_str(self) -> str:
        """Returns the gender string of a student."""
        if self.is_male():
            return _("male")
        elif self.is_female():
            return _("female")
        else:
            return _("undefined")

    def get_groups_str(self) -> str:
        """Returns the group names; separated with semicolons."""
        return "; ".join(self.get_groups_str_list())

    def get_groups_str_list(self, only_user_defined: bool = False) -> list:
        """Returns the group names as list.

        :param only_user_defined: if True, returns only user defined groups.
        """
        slist = []
        for g in self.groups:
            if not only_user_defined and isinstance(g, int):
                slist.append(conf.STUDENT_GROUPS[g])
            else:
                slist.append(g)
        return slist

    def get_mode_str(self) -> str:
        """Returns the student mode name string."""
        return conf.STUDENT_MODES[self.mode]

    def get_extern_str(self) -> str:
        """Returns whether the student is from another congregation."""
        return _("Yes") if self.extern else _("No")

    def get_prio_abs(self) -> int:
        """Returns the allocation priority; -400 to -100 or +100 to +400."""
        if self.aprio >= 0:
            return self.aprio + 100
        else:
            return 100 * 100 // (abs(self.aprio) + 100)

    def get_aprio_str(self) -> str:
        """Returns the allocation priority string."""
        if not self.aprio:
            return _("Standard")
        else:
            return f"{self.aprio:+d}%"

    def get_gui_img(
        self, getter: Callable[[str, bool], int] = imglib.pos
    ) -> int:
        """Returns the correct image for a gui control.

        :param getter: the getter of the module 'imglib' to control the type of
            the returned image. Default is 'imglib.pos'.
        """
        if self.is_female():
            name = "student-female"
        elif self.is_male():
            name = "student-male"
        else:
            name = "student"
        if self.is_archived():
            name += "-archive"
        return getter(name, not self.is_active())

    def get_fgcolor(self) -> wx.Colour:
        """Returns the text color for gui lists, depended on the student."""
        if not self.is_active():
            return conf.FG_COLOR_PASSIVE
        return conf.FG_COLOR_DEFAULT

    def get_absence(self, dt: datetime.datetime) -> list | None:
        """Returns [start, end, comment] if the student is absent at *dt*."""
        if not self.absences:
            return None
        date = dt.date()
        for dt_range, comment in self.absences.items():
            start, end = dt_range
            if start <= date <= end:
                return [start, end, comment]
        return None

    def get_absences_str(self, with_expired: bool = False) -> str:
        """Returns an string representing all absence dates.

        :param with_expired: if True expired absences are included.
        """
        if not self.absences:
            return ""
        dates = []
        today = None if with_expired else datetime.date.today()
        for start, end in self.absences:
            if today and end < today:
                continue
            date1 = ubase.uts(start, conf.DATE_FORM_STD)
            date2 = ubase.uts(end, conf.DATE_FORM_STD)
            if date1 == date2:
                dates.append(date1)
            else:
                dates.append(f"{date1} {conf.SYM_ARROW_RIGHT} {date2}")
        return ", ".join(dates)

    # ========== #

    def is_empty(self) -> bool:
        """Checks whether object is empty; True if student has no name."""
        return not (self.name[0] or self.name[1])

    def is_active(self) -> bool:
        """Returns True if the student is in active mode."""
        return self.mode == 1

    def is_passive(self) -> bool:
        """Returns True if the student is in passive mode."""
        return self.mode == 2

    def is_archived(self) -> bool:
        """Returns True if the student is in archived mode."""
        return self.mode == 3

    def is_male(self) -> bool:
        """Returns True if student is male."""
        return self.male and not self.female

    def is_female(self) -> bool:
        """Returns True if student is female."""
        return self.female and not self.male

    def is_undefined(self) -> bool:
        """Returns True if student is undefined."""
        return not self.female and not self.male


# ============================================================================ #


class Node(Base):
    def __init__(
        self,
        title: str = "",
        name: tuple = ("", ""),
        scheme: str = "",
        comment: str = "",
        length: int | str = "",
    ) -> None:
        """Base of the node classes; mostly used through its subclasses.

        :param title: the title of the node.
        :param name: tuple of students familyname and firstname.
        :param scheme: the node scheme.
        :param comment: the node comment.
        :param length: see method Node.reset_length() for details.
        """
        self.title = title
        self.title_id = 0  # The id of the title if set from topic catalog
        self.name = name
        self.scheme = scheme
        self.comment = comment
        self.reset_length(length)

        self.gap = 0  # the gap to the next assignment (in minutes)
        self.typ: int | str = 0  # 0 means unspecific; see ASSIGNMENT_TYPES
        self.pos = 0  # the position of itself in children
        self.parent: Node | None = None
        self.children: list[Node] = []
        self.notified: list[datetime.datetime] = []

        # Dict of {(familyname, firstname): Assistant type}.
        # Assistant type 0 means unspecific; see conf.ASSISTANT_TYPES
        self.assistants: dict[tuple, int | str] = {}

    def __iter__(self) -> Iterator[Node]:
        """Initialize iteration on the object itself."""
        return self.iter_all()

    # ========== #

    def __get_top_or_self(self, attr: str) -> Node:
        """Return the node that holds *attr*: itself or its top node."""
        if not hasattr(self, attr) and self.parent:
            return self.get_top()
        return self

    def __get_study_attr(self) -> list[tuple[str, str]]:
        """Return the study attributes for get_unique_attr()."""
        jn = self if isinstance(self, JNode) else None
        return [
            (r"n_study", str(jn.study or 0) if jn else "0"),
            (r"n_study_src", jn.study_src or "" if jn else ""),
            (r"n_study_point", str(jn.study_point or 0) if jn else "0"),
            (r"n_study_name", jn.get_study_str() if jn else ""),
            (r"n_study_id", jn.get_study_str(mode=1) if jn else ""),
            (r"n_study_str", jn.get_study_str(mode=2) if jn else ""),
        ]

    # ========== #

    def iter_all(self, include_self: bool = False) -> Iterator[Node]:
        """Iterate through all children and sub children from this object.

        :param include_self: include the current node.
        """
        if include_self:
            yield self
        for child in self.children:
            yield child
            yield from child.iter_all()

    def iter_all2(
        self, index: tuple = (), include_self: bool = False
    ) -> Iterator[tuple[tuple, Node]]:
        """Iterate through all descendants, yielding (index, node) tuples.

        :param index: the start index; is normally an empty tuple.
        :param include_self: include the current node.
        """
        if include_self:
            yield self.get_index(), self
        for child in self.children:
            updindex = (*index, child.pos)
            yield updindex, child
            yield from child.iter_all2(updindex)

    def iter_children(self) -> Iterator[Node]:
        """Iterate through all children from this object."""
        yield from self.children

    # ========== #

    def clear(self) -> None:
        """Clear all student dependent attributes."""
        self.name = ("", "")
        self.notified = []
        self.assistants = {}

    def add_child(self, child: Node, pos: int | None = None) -> None:
        """Add a child to this object and become the child's parent.

        :param child: any object that inherited from Node().
        :param pos: the inserting position; if None child will be append.
            Negative indices are forbidden.
        """
        child.parent = self
        if pos is not None:
            self.children.insert(pos, child)
            self.reset_children_pos(pos)
        else:
            child.pos = len(self.children)
            self.children.append(child)

    def delete_child(self, child: Node) -> None:
        """Deletes the given child from children.

        :param child: any object that inherited from Node().
        """
        self.children.remove(child)
        self.reset_children_pos(child.pos)

    def reset_children_pos(self, start: int = 0) -> None:
        """Reset the child position attribute for all children."""
        for pos, child in enumerate(self.children[start:]):
            child.pos = start + pos

    def remove_assistant(self, assistant: tuple) -> int | str | None:
        """Removes the given assistant from the assistants and return it."""
        return self.assistants.pop(assistant, None)

    def replace_assistant(self, oldname: tuple, newname: tuple) -> None:
        """Replace the given assistant with the other."""
        assistant_tuples = []
        for name, typ in self.assistants.items():
            if name == oldname:
                name = newname
            assistant_tuples.append((name, typ))
        self.assistants.clear()
        self.assistants.update(assistant_tuples)

    def swap_assistants(self, name1: tuple, name2: tuple) -> None:
        """Swap the given assistants if both exist."""
        typ1 = self.assistants.get(name1)
        typ2 = self.assistants.get(name2)
        if typ1 is None or typ2 is None:
            return

        assistant_tuples = []
        for name, typ in self.assistants.items():
            if name == name1:
                name, typ = name2, typ2
            elif name == name2:
                name, typ = name1, typ1
            assistant_tuples.append((name, typ))
        self.assistants.clear()
        self.assistants.update(assistant_tuples)

    def reset_length(self, str_or_int: int | str = 0) -> None:
        """Set/reset the assignment length as a tuple like (minutes, lstring).

        :param str_or_int: can be a length string or a number of minutes as
            integer. Is the value a pure number the lstring is set as empty!
        """
        try:
            self.length = (int(str_or_int or 0), "")
        except ValueError:
            lstring = str(str_or_int)
            self.length = (ubase.get_minutes2str(lstring), lstring)

    # ========== #

    @overload
    def get_unique_attr(self, as_dict: Literal[True]) -> dict[str, str]: ...

    @overload
    def get_unique_attr(
        self, as_dict: Literal[False] = False
    ) -> list[tuple[str, str]]: ...

    def get_unique_attr(
        self, as_dict: bool = False
    ) -> dict[str, str] | list[tuple[str, str]]:
        """Return the node's unique attributes as (name, value) pairs.

        Each unique attribute name starts with 'n_'.

        :param as_dict: if True, returns it as a ordered dict.
        """
        dt = self.get_dt()
        exact_dt = self.get_exact_dt()
        unique_attr = [
            # Special mnode attributes =>
            (r"n_mdt_iso", str(dt.isoformat())),
            (r"n_mdt_str", ubase.uts(dt, conf.DT_FORM_MEETING)),
            (r"n_mdate_str", ubase.uts(dt, conf.DATE_FORM_STD)),
            (r"n_mtime_str", ubase.uts(dt, conf.TIME_FORM_STD)),
            (r"n_mweekday", self.get_dt_weekday_str()),
            (r"n_mshortweekday", self.get_dt_weekday_str_short()),
            (r"n_mweekdaynum", str(dt.weekday())),
            (r"n_mweek_of_month", str(week_of_month(dt))),
            (r"n_mtyp", str(self.get_mtyp())),
            (r"n_mtyp_str", self.get_mtyp_str()),
            (r"n_mblocker", str((self.is_blocked() and 1) or 0)),
            (r"n_mblocker_comment", self.get_blocker_comment()),
            # General node attributes =>
            (r"n_dt_iso", str(exact_dt.isoformat())),
            (r"n_dt_str", ubase.uts(exact_dt, conf.DT_FORM_MEETING)),
            (r"n_date_str", ubase.uts(exact_dt, conf.DATE_FORM_STD)),
            (r"n_time_str", ubase.uts(exact_dt, conf.TIME_FORM_STD)),
            (r"n_weekday", self.get_exact_dt_weekday_str()),
            (r"n_shortweekday", self.get_exact_dt_weekday_str_short()),
            (r"n_weekdaynum", str(exact_dt.weekday())),
            (r"n_week_of_month", str(week_of_month(exact_dt))),
            (r"n_length", str(self.length[0])),
            (r"n_length_str", self.length[1]),
            (r"n_gap", str(self.gap)),
            (r"n_index", self.get_index_str()),
            (r"n_pos", str(self.pos)),
            (r"n_room", str(self.get_room())),
            (r"n_room_str", self.get_room_str()),
            (r"n_typ", str(self.typ)),
            (r"n_typ_str", self.get_type_str()),
            (r"n_title", self.title),
            (r"n_title_trimmed", self.get_trimmed_title(1)),
            (r"n_title_id", str(self.title_id or "")),
            (r"n_name", self.get_name_str()),
            (r"n_name_trimmed", self.get_name_str_trimmed()),
            (r"n_familyname", self.name[0]),
            (r"n_firstname", self.name[1]),
            (r"n_firstname_abbr", self.get_student().afname),
            (r"n_assistants", self.get_assistants_str()),
            (r"n_assistants_full", self.get_assistants_str_full()),
            (r"n_assistants_trimmed", self.get_assistants_str_trimmed()),
            (r"n_scheme", self.scheme),
            (r"n_comment", self.comment),
            (r"n_notified", self.is_notified_str()),
            (r"n_notified_iso", self.is_notified_isostr()),
            *self.__get_study_attr(),
        ]

        if as_dict:
            return dict(unique_attr)
        return unique_attr

    def get_info_str(self) -> str:
        msg = _(
            "Meeting: {n_mtyp_str}\n"
            "Date: {n_mdt_str}\n"
            "Name: {n_name}\n"
            "Assistants: {n_assistants_full}\n"
            "Room: {n_room}\n"
            "Assignment: {n_title_trimmed}\n"
            "Scheme: {n_scheme}\n"
            "Type: {n_typ_str}\n"
            "Study: {n_study_str}\n"
            "Comment: {n_comment}\n"
        )
        attrs = self.get_unique_attr(as_dict=True)
        return msg.format(**attrs)

    def get_id(self) -> tuple:
        """Return the id for this object; a tuple like (name, firstname)."""
        return (self.get_dt(), self.get_index())

    def get_index(self) -> tuple:
        """Get the index of the node: its child positions from the top down."""
        if not self.parent:
            return ()
        return (*self.parent.get_index(), self.pos)

    def get_index_str(self) -> str:
        """Get the index of the current node as string."""
        return "-".join(str(i) for i in self.get_index())

    def get_relation_id(self) -> tuple:
        """Get the relation id of this node inside its structure.

        It returns a tuple like (mtyp, *"pos:maxpos", .. ). The position
        within the tuple represents the level.
        """
        if not self.parent:
            return (self.get_mtyp(),)

        pos = self.pos
        maxpos = len(self.parent.children) - 1
        idstr = f"{pos}:{maxpos}"

        return (*self.parent.get_relation_id(), idstr)

    def get_relation_id_str(self, sep: str = "/") -> str:
        """Get the relation id of this node as string.

        :param sep: separator between the relation id parts.
        """
        return sep.join(str(i) for i in self.get_relation_id())

    def get_room(self) -> int:
        """Get the room (duplicate) as a number."""
        if isinstance(self.parent, JNode):
            return self.pos + 2
        return 1

    def get_room_str(self) -> str:
        """Get the room (duplicate) as a string."""
        room = self.get_room()
        if room == 1:
            return _("Main hall")
        elif room == 2:
            return _("Auxiliary classroom 1")
        elif room == 3:
            return _("Auxiliary classroom 2")
        return ""

    def get_top(self) -> Node:
        """Return the top level node for this object.

        :raises AttributeError: If the node has no parent.
        """
        if not self.parent:
            raise AttributeError("Node has no top node.")
        root = self
        while root.parent:
            root = root.parent
        return root

    def get_mtyp(self) -> int | str | None:
        """Grabs the meeting type from the top level node and returns it."""
        return getattr(self.__get_top_or_self("mtyp"), "mtyp", None)

    def get_mtyp_str(self) -> str:
        """Grabs the meeting type name from the top level node."""
        mtyp = self.get_mtyp()
        return str(conf.MEETING_TYPES.get(mtyp, mtyp or ""))

    def get_blocker_comment(self) -> str:
        """Grabs the blocking comment from the top level node."""
        return get_blocker(self) or ""

    @overload
    def get_dt(
        self, to_fwd: bool = False, default: datetime.datetime = ...
    ) -> datetime.datetime: ...

    @overload
    def get_dt(
        self, to_fwd: bool = False, *, default: None
    ) -> datetime.datetime | None: ...

    def get_dt(
        self,
        to_fwd: bool = False,
        default: datetime.datetime | None = conf.MIN_OUT_DATE,
    ) -> datetime.datetime | None:
        """Grabs dt object from the top level node and returns it.

        :param to_fwd: if True, returns dt reduced to the first weekday.
        :param default: the default returned if no datetime was found.
        """
        dt = getattr(self.__get_top_or_self("dt"), "dt", None)
        if dt is None:
            return default
        if to_fwd:
            return dt - datetime.timedelta(dt.weekday())
        return dt

    def get_exact_dt(self) -> datetime.datetime:
        """Grabs the top node's dt plus the time offset of this node."""
        curnode = self
        if not curnode.parent:
            top = curnode
            minutes = 0
        else:
            if isinstance(curnode.parent, JNode):
                curnode = curnode.parent  # stop before 'classroom nodes'
            top = curnode.get_top()
            minutes = top.length[0] + top.gap
            for node in top.iter_all():
                if id(node) == id(curnode):
                    # The check above is done with pure python id, because
                    # it is sufficient for this case and much faster!
                    break
                elif node.parent and isinstance(node.parent, JNode):
                    continue  # ignore 'classroom nodes'
                minutes += node.length[0] + node.gap
        return top.get_dt() + datetime.timedelta(minutes=minutes)

    def get_wx_dt(self, to_fwd: bool = False) -> wx.DateTime:
        """Returns dt as wx.DateTime object.

        :param to_fwd: see self.get_dt().
        """
        return ubase.conv_pydt2wxdt(self.get_dt(to_fwd))

    def get_exact_wx_dt(self) -> wx.DateTime:
        """Returns exact dt as wx.DateTime object."""
        return ubase.conv_pydt2wxdt(self.get_exact_dt())

    def get_dt_str(self, form: str, to_fwd: bool = False) -> str:
        """Returns dt as string formed with given format.

        :param to_fwd: see self.get_dt().
        """
        return ubase.uts(self.get_dt(to_fwd), form)

    def get_exact_dt_str(self, form: str) -> str:
        """Returns the exact dt as string formed with given format."""
        return ubase.uts(self.get_exact_dt(), form)

    def get_dt_weekday(self) -> int:
        """Returns the weekday as a number starting from zero."""
        return self.get_dt().weekday()

    def get_exact_dt_weekday(self) -> int:
        """Returns the exact weekday as a number starting from zero."""
        return self.get_exact_dt().weekday()

    def get_dt_weekday_str(self) -> str:
        """Returns the weekday as complete dayname."""
        return conf.DAYNAMES[self.get_dt().weekday()]

    def get_exact_dt_weekday_str(self) -> str:
        """Returns the exact weekday as complete dayname."""
        return conf.DAYNAMES[self.get_exact_dt().weekday()]

    def get_dt_weekday_str_short(self) -> str:
        """Returns the weekday as shorten dayname."""
        return conf.DAYABBR[self.get_dt().weekday()]

    def get_exact_dt_weekday_str_short(self) -> str:
        """Returns the exact weekday as shorten dayname."""
        return conf.DAYABBR[self.get_exact_dt().weekday()]

    def get_minutes_str(self) -> str:
        """Returns the length minute value as string (+ gap, if exist)."""
        minute_str = ""
        if self.length[0]:
            minute_str += str(self.length[0])
        if self.gap:
            minute_str += "+" + str(self.gap)
        if minute_str:
            minute_str += " min"
        return minute_str

    def get_objtype_str(self) -> str:
        """Returns object type as string."""
        return str(type(self).__name__)

    def get_type_str(self) -> str:
        """Returns the assignment type as string."""
        if not self.typ:
            return ""
        return str(conf.ASSIGNMENT_TYPES.get(self.typ, self.typ))

    def get_name_str_trimmed(self) -> str:
        """Returns the family name with the abbreviated first name, if any."""
        return self.get_student().get_name_str_trimmed()

    def get_name_str_full(self) -> str:
        """Returns the complete name of all allocated names."""
        name = self.get_name_str()
        assistants = self.get_assistants_str_full()

        fullname = name
        if assistants:
            if fullname:
                fullname += " "
            fullname += "& " + assistants

        return fullname

    def get_trimmed_title(self, dt_mode: int = 0, t_mode: int = 0) -> str:
        """Returns the trimmed title with meeting type, length and time.

        :param dt_mode: 0> without dt string 1> with dt string for meeting
            nodes.
        :param t_mode: 0> without time string, except it is set globally 1> with
            time string for all nodes 2> no time string at all.
        """
        is_mnode = isinstance(self, MNode)
        hide_title = is_mnode and conf.opt["display/hideMtgTitle"]
        t_mode = t_mode or int(conf.opt["display/indicate_exact_time"])

        title = []
        if is_mnode:
            if dt_mode == 1:
                title.append(self.get_dt_str(conf.DT_FORM_MEETING))
            elif t_mode == 1:
                title.append(ubase.uts(self.get_exact_dt(), conf.TIME_FORM_HM))
            title.append(self.get_mtyp_str())

        elif t_mode == 1:
            title.append(ubase.uts(self.get_exact_dt(), conf.TIME_FORM_HM))

        if self.title and not hide_title:
            if is_mnode and title:
                title.append("-")
            title.append(self.title)
            if self.title_id and conf.opt["display/show_title_id"]:
                title.append(_("[No.{}]").format(self.title_id))
            lstring = self.length[1]
            if lstring:
                title.append(f"({lstring})")
        return " ".join(title)

    def get_assistants_str(self) -> str:
        """Returns the assistant names separated with semicolons."""
        if not self.assistants:
            return ""
        return "; ".join(ubase.dispname(a) for a in self.assistants)

    def get_assistants_str_full(self) -> str:
        """Returns the full assistant names separated with semicolons."""
        if not self.assistants:
            return ""
        items = []
        for name, typ in self.assistants.items():
            s = ubase.dispname(name)
            if typ and typ != 1:
                typ = conf.ASSISTANT_TYPES.get(typ, typ)
                items.append(f"{typ}: {s}")
            else:
                items.append(s)
        return "; ".join(items)

    def get_assistants_str_trimmed(self) -> str:
        """Returns the assistant trimmed names separated with semicolons."""
        if not self.assistants:
            return ""
        return "; ".join(
            a.get_name_str_trimmed() for a in self.get_assistant_students()
        )

    def get_assistants_str_list(self) -> list:
        """Returns a list of assistant names."""
        if not self.assistants:
            return []
        return [ubase.dispname(a) for a in self.assistants]

    def get_snapshot(
        self, extended: bool = False, trim_longtext: bool = False
    ) -> str:
        """Returns a pretty printed snapshot of the object itself."""

        def trim(s: str, maxlen: int = 40) -> str:
            if not trim_longtext:
                return s.replace("\n", conf.SYM_LINESEP)
            return ablib.ospath.trimname(s, maxlen, side="C").replace(
                "\n", conf.SYM_LINESEP
            )

        def iter_object(obj: Node, level: int = 1) -> list:
            indent = (level * 2) * " "
            lines = [f"{indent}{conf.SYM_BULLET} {trim(obj.title, 70)}"]
            if extended:
                lines.append(f"{indent}  SCHEME: '{trim(obj.scheme)}'")
                study = obj.get_study_id_str() if isinstance(obj, JNode) else ""
                lines.append(
                    f"{indent}  LENGTH: '{obj.length[1]}' STUDY: '{study}'"
                )
            if obj.children:
                for child in obj.children:
                    lines.extend(iter_object(child, level=level + 1))
            return lines

        return "\n".join(iter_object(self))

    def get_gui_img(self, is_assistant: bool | None = False) -> int:
        """Returns the image position for a gui control."""
        mnemonic = ""
        if self.is_blocked():
            mnemonic += "-block"
        if is_assistant:
            mnemonic += "-link"

        if isinstance(self, MNode):
            return imglib.pos(r"mnode" + mnemonic)
        elif isinstance(self, FNode):
            return imglib.pos(r"node" + mnemonic)
        elif self.children:
            return imglib.pos(r"jnode-std" + mnemonic)
        elif isinstance(self.parent, JNode):
            if self.pos == 0:
                return imglib.pos(r"jnode-room2" + mnemonic)
            return imglib.pos(r"jnode-room3" + mnemonic)
        return imglib.pos(r"jnode-std" + mnemonic)

    def get_fgcolor(self) -> wx.Colour:
        """Returns the gui foreground color, depended on the node state."""
        if self.is_blocked():
            return conf.FG_COLOR_BLOCKED
        elif isinstance(self, FNode):
            return conf.FG_COLOR_FNODE
        elif self.is_dt_in_future():
            return conf.FG_COLOR_FUTURE
        # elif self.is_empty():
        #     return conf.FG_COLOR_NODATA
        return conf.FG_COLOR_DEFAULT

    # ========== #

    def get_as_combi(
        self, deepcopy: bool = False, students: sets.Students | None = None
    ) -> agents.Combi:
        """Get this node as a combi node-student object.

        :param deepcopy: if True build a deepcopy of it inside the Combi object.
        :param students: see function get_student2node().
        """
        student = get_student2node(self, students)
        return agents.Combi(student, self, deepcopy)

    def get_student(self, students: sets.Students | None = None) -> Student:
        """Get the referenced student to this node.

        :param students: see function get_student2node().
        """
        return get_student2node(self, students)

    def get_assistant_students(
        self, students: sets.Students | None = None
    ) -> list[Student]:
        """Get the referenced students to the node assistants.

        :param students: see function get_student2node().
        """
        if not self.assistants:
            return []
        return [get_student2node(a, students) for a in self.assistants]

    # ========== #

    def is_empty(self) -> bool:
        """Checks whether object is empty: no name and no assistants."""
        return not ((self.name[0] or self.name[1]) or self.assistants)

    def is_blocked(self) -> bool:
        """Return True if the object is blocked."""
        return get_blocker(self) is not None

    def is_equal_structure(
        self, node: Node, ign_duplicates: bool = False
    ) -> bool:
        """Checks whether the own structure equals that of *node*.

        :param ign_duplicates: if True, ignore duplicates for checking.
        """

        def checker(n: Node) -> bool:
            return n.get_room() == 1 if ign_duplicates else True

        nodes1 = [n for n in self.iter_all() if checker(n)]
        nodes2 = [n for n in node.iter_all() if checker(n)]
        for n1, n2 in zip(nodes1, nodes2, strict=False):
            if not isinstance(n1, type(n2)) or n1.get_index() != n2.get_index():
                return False
        return True

    def is_dt_in_future(self, tolerance: int | None = None) -> bool:
        """Checks whether dt is in future.

        :param tolerance: tolerance in days (positive or negative).
        """
        dt = self.get_dt()
        if tolerance:
            dt += datetime.timedelta(tolerance)
        return dt > datetime.datetime.today()

    def is_dt_in_past(self, tolerance: int | None = None) -> bool:
        """Checks whether dt is in past.

        :param tolerance: tolerance in days (positive or negative).
        """
        dt = self.get_dt()
        if tolerance:
            dt -= datetime.timedelta(tolerance)
        return dt < datetime.datetime.today()

    def is_notified(self) -> bool:
        """Returns True if node's notifications are mailed."""
        return bool(self.notified)

    def is_notified_in_period(self, days_before_node: int) -> bool:
        """Returns True if notified within the given days before the node.

        :param days_before_node: number of days.
        """
        if self.notified:
            period_start = self.get_dt() - datetime.timedelta(days_before_node)
            for d in self.notified:
                if d >= period_start:
                    return True
        return False

    def is_notified_str(self, form: str = conf.DATE_FORM_STD) -> str:
        """Returns the notify dates in the given format, or ''."""
        if self.notified:
            return "; ".join(ubase.uts(dt, form) for dt in self.notified)
        return ""

    def is_notified_isostr(self) -> str:
        """Returns the notify dates in ISO 8601 format, or ''."""
        if self.notified:
            return "; ".join(str(dt.isoformat()) for dt in self.notified)
        return ""


# ============================================================================ #


class FNode(Node):
    """Represent a Folder Node."""


# ============================================================================ #


class JNode(Node):
    def __init__(
        self,
        title: str = "",
        name: tuple = ("", ""),
        scheme: str = "",
        comment: str = "",
        length: int | str = "",
    ) -> None:
        """Represent a Job node; see class Node for the parameters."""
        super().__init__(title, name, scheme, comment, length)

        self.study_src = ""  # study source; string
        self.study = 0  # study number; int
        self.study_point = 0  # study point number; int

    # ========== #

    def build_duplicate(self) -> JNode | None:
        """Builds and returns a duplicate of itself, or None if not possible."""
        if not isinstance(self.parent, JNode) and len(self.children) < 2:
            dnode = self.get_deepcopy()
            dnode.children = []
            dnode.parent = self
            self.add_child(dnode)
            return dnode
        return None

    def get_study_id(self, with_point: bool = False) -> tuple:
        """Get (source, number), optionally with the point, as study id."""
        if with_point:
            return (self.study_src, self.study, self.study_point)
        else:
            return (self.study_src, self.study)

    def get_study_id_str(self) -> str:
        """Get the study source, number and point as combined id string."""
        return get_study_id_str(self.study_src, self.study, self.study_point)

    def get_study_str(self, mode: int = 0) -> str:
        """Returns the study name string. See function get_study_str()."""
        return get_study_str(self.study_src, self.study, self.study_point, mode)

    def set_study_id(self, study_id: tuple) -> None:
        """Set the study source, number and point via the given id-tuple."""
        self.study_src, self.study, self.study_point = study_id


# ============================================================================ #


class MNode(Node):
    def __init__(
        self,
        dt: datetime.datetime | None = None,
        title: str = "",
        name: tuple = ("", ""),
        scheme: str = "",
        comment: str = "",
        length: int | str = "",
    ) -> None:
        """Represent a Meeting node; see class Node for the other parameters.

        :param dt: a datetime.datetime object.
        """
        super().__init__(title, name, scheme, comment, length)

        self.dt = dt or conf.MIN_OUT_DATE
        self.mtyp: int | str = 0  # 0 means unspecific; see MEETING_TYPES

    # ========== #

    def get_id(self) -> tuple:
        """Return the id for this object; a datetime.datetime object."""
        return (self.dt, self.mtyp)
