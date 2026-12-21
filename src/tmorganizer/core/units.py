"""The base units: nodes and students."""

from __future__ import annotations

import contextlib
import copy
import datetime
import fnmatch
from typing import TYPE_CHECKING, Literal, Self, overload

import ablib.etc
import ablib.ospath

from tmorganizer import conf
from tmorganizer.core import agents
from tmorganizer.ui import imglib
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    import wx

    from tmorganizer.core import sets
    from tmorganizer.core.project import Studies

# ============================================================================ #
# Types

type Name = tuple[str, str]  # family name, first name
type NodeIndex = tuple[int, ...]  # child positions from the top down
type MeetingType = int | str  # built-in or user-defined
type MeetingId = tuple[datetime.datetime, MeetingType]
type StudyId = tuple[str, int]  # source, number


# ============================================================================ #
# Helpers


def get_student2node(
    node_or_name: Node | Name, students: sets.Students | None = None
) -> Student:
    """Return the student of the given node or name.

    An unknown name gets a new student. Without ``students``, those of the
    active project are used.
    """
    if students is None:
        students = conf.get_active_project().students

    if isinstance(node_or_name, tuple):
        name = node_or_name
    else:
        name = node_or_name.name

    student = students.get(name)
    if student is None:
        student = Student(name)
    return student


def get_study_id_str(
    study_src: str, study: int | None, point: int | str = 0
) -> str:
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
    point: int | str = 0,
    mode: int = 0,
    studies: Studies | None = None,
) -> str:
    """Return the text for a study.

    ``study`` starts at 1; ``point`` is 0 if there is none. ``mode`` is one of:

    - 0: only the study name
    - 1: source, number and point (the id)
    - 2: source, number, point and name
    - 3: source, number and name

    An unknown study has no name. Without ``studies``, those of the active
    project are used.
    """
    if studies is None:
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
    """Return the blocker comment of ``node``, or `None` if not blocked.

    Without ``mblocker``, that of the active project is used.
    """
    if mblocker is None:
        mblocker = conf.get_active_project().mblocker

    mtyp = node.get_mtyp()
    date = node.get_dt().date()
    return mblocker.get_blocker(mtyp, date)


def week_of_month(dt: datetime.datetime, full: bool = True) -> int:
    """Return the week of a date within its month, starting at 1.

    With ``full``, the first week has to be a full week; the days before count
    to the last week of the previous month.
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
# Base class


class Base(ablib.etc.Comparable):
    """Base of the data classes in this module; not for direct use."""

    name: Name

    def __str__(self) -> str:
        return str(self.get_id())

    def __repr__(self) -> str:
        return repr(self.get_id())

    def __hash__(self) -> int:
        return hash(self.get_id())

    def __setstate__(self, state: dict[str, object]) -> None:
        self.__dict__.update(state)

    def __getstate__(self) -> dict[str, object]:
        return self.__dict__

    # ========== #

    def _cmpkey(self) -> int | tuple[object, ...]:
        """Return the key that :class:`ablib.etc.Comparable` compares."""
        return self.get_id()

    # ========== #

    def get_id(self) -> int | tuple[object, ...]:
        """Return the id for this object; it is overwriteable."""
        return id(self)

    def get_deepcopy(self) -> Self:
        """Return a deep copy of the object."""
        return copy.deepcopy(self)

    def get_cmp_buffer(
        self,
        attr_names: list[str] | None = None,
        exclude: bool = False,
        respect_dict_order: bool = False,
    ) -> list[object]:
        """Return the attribute values for comparing, sorted by attribute name.

        With ``attr_names``, only these attributes are included, or left out
        with ``exclude``. ``respect_dict_order`` also compares the order of
        dicts.
        """
        if attr_names is None:
            attr_names = []
        buf = []
        for attr in sorted(self.__dict__):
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
        """Return the full name; family name and first name space-separated."""
        return ubase.dispname(self.name)

    def get_name_lower(self) -> Name:
        """Return the name tuple (familyname, firstname) in lower case."""
        return (self.name[0].lower(), self.name[1].lower())

    # ========== #

    def is_empty(self) -> bool:
        """Check whether object is empty; it is overwriteable."""
        return False

    def is_same_name(self, name: Name) -> bool:
        """Check case-insensitively whether ``name`` equals the own name."""
        return self.get_name_lower() == (name[0].lower(), name[1].lower())

    def has_name(self) -> bool:
        """Return `True` if object has a name and `False` if not."""
        return bool(self.name[0] or self.name[1])

    # ========== #

    def match_name(self, pattern: str) -> bool:
        """Match ``pattern`` (fnmatch) to the full name, family name first."""
        return fnmatch.fnmatch(self.get_name_str(), pattern)


# ============================================================================ #
# Students


class Student(Base):
    """A student, identified by the name tuple (familyname, firstname)."""

    def __init__(
        self,
        name: Name = ("", ""),
        phone_no: str = "",
        mailto: str = "",
        groups: set[int | str] | None = None,
    ) -> None:
        """Set the given attributes; all others start empty.

        ``name`` is a tuple of family name and first name. ``mailto`` can hold
        several addresses, separated with ','. A number in ``groups`` stands for
        one of the :data:`conf.STUDENT_GROUPS`, a string for a user-defined
        group.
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
        self.absences: dict[tuple[datetime.date, datetime.date], str] = {}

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
        """Return the student's unique attributes, named 's_*'.

        Return (name, value) pairs, or a dict of them with ``as_dict``.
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

    def get_id(self) -> Name:
        """Return the id for this object: the name."""
        return self.name

    def get_name_str_trimmed(self) -> str:
        """Return the family name with the abbreviated first name, if any."""
        if self.afname:
            return ubase.dispname((self.name[0], self.afname))
        return self.get_name_str()

    def get_gender_str(self) -> str:
        """Return the gender string of a student."""
        if self.is_male():
            return _("male")
        elif self.is_female():
            return _("female")
        else:
            return _("undefined")

    def get_groups_str(self) -> str:
        """Return the group names; separated with semicolons."""
        return "; ".join(self.get_groups_str_list())

    @overload
    def get_groups_str_list(
        self, only_user_defined: Literal[False] = False
    ) -> list[str]: ...

    @overload
    def get_groups_str_list(
        self, only_user_defined: Literal[True]
    ) -> list[int | str]: ...

    def get_groups_str_list(
        self, only_user_defined: bool = False
    ) -> list[str] | list[int | str]:
        """Return the group names, optionally only the user-defined ones."""
        slist = []
        for g in self.groups:
            if not only_user_defined and isinstance(g, int):
                slist.append(conf.STUDENT_GROUPS[g])
            else:
                slist.append(g)
        return slist

    def get_mode_str(self) -> str:
        """Return the student mode name string."""
        return conf.STUDENT_MODES[self.mode]

    def get_extern_str(self) -> str:
        """Return whether the student is from another congregation."""
        return _("Yes") if self.extern else _("No")

    def get_prio_abs(self) -> int:
        """Return the allocation weight in percent; 100 is normal."""
        if self.aprio >= 0:
            return self.aprio + 100
        else:
            return 100 * 100 // (abs(self.aprio) + 100)

    def get_aprio_str(self) -> str:
        """Return the allocation priority string."""
        if not self.aprio:
            return _("Standard")
        else:
            return f"{self.aprio:+d}%"

    def get_gui_img(
        self, getter: Callable[[str, bool], int] = imglib.pos
    ) -> int:
        """Return the student's image for a gui control.

        ``getter`` is a function of :mod:`imglib` and controls the type of the
        image.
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
        """Return the text colour for GUI lists, depending on the student."""
        if not self.is_active():
            return conf.FG_COLOR_PASSIVE
        return conf.FG_COLOR_DEFAULT

    def get_absence(
        self, dt: datetime.datetime
    ) -> tuple[datetime.date, datetime.date, str] | None:
        """Return (start, end, comment) if the student is absent at ``dt``."""
        if not self.absences:
            return None
        date = dt.date()
        for dt_range, comment in self.absences.items():
            start, end = dt_range
            if start <= date <= end:
                return (start, end, comment)
        return None

    def get_absences_str(self, with_expired: bool = False) -> str:
        """Return all absence dates as text.

        Expired absences are only included with ``with_expired``.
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
        """Check whether object is empty; `True` if student has no name."""
        return not (self.name[0] or self.name[1])

    def is_active(self) -> bool:
        """Return `True` if the student is in active mode."""
        return self.mode == 1

    def is_passive(self) -> bool:
        """Return `True` if the student is in passive mode."""
        return self.mode == 2

    def is_archived(self) -> bool:
        """Return `True` if the student is in archived mode."""
        return self.mode == 3

    def is_male(self) -> bool:
        """Return `True` if student is male."""
        return self.male and not self.female

    def is_female(self) -> bool:
        """Return `True` if student is female."""
        return self.female and not self.male

    def is_undefined(self) -> bool:
        """Return `True` if student is undefined."""
        return not self.female and not self.male


# ============================================================================ #
# Nodes


class Node(Base):
    """Base of the node classes; mostly used through its subclasses."""

    def __init__(
        self,
        title: str = "",
        name: Name = ("", ""),
        scheme: str = "",
        comment: str = "",
        length: int | str = "",
    ) -> None:
        """Set the given attributes; the node starts without relatives.

        ``name`` is a tuple of family name and first name. See
        :meth:`reset_length` for ``length``.
        """
        self.title = title
        # The id of the title if set from topic catalog; or a joker
        self.title_id: int | str = 0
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
        self.assistants: dict[Name, int | str] = {}

    def __iter__(self) -> Iterator[Node]:
        """Iterate through all descendants, without the node itself."""
        return self.iter_all()

    # ========== #

    def __get_top_or_self(self, attr: str) -> Node:
        """Return the node that holds ``attr``: itself or its top node."""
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
        """Iterate through all descendants, optionally after this node."""
        if include_self:
            yield self
        for child in self.children:
            yield child
            yield from child.iter_all()

    def iter_all2(
        self, index: NodeIndex = (), include_self: bool = False
    ) -> Iterator[tuple[NodeIndex, Node]]:
        """Iterate through all descendants as (index, node) tuples.

        ``index`` is the start index, normally an empty tuple. With
        ``include_self``, this node comes first.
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
        """Add a child to this node and become the child's parent.

        Without ``pos``, it is appended. Negative positions are forbidden.
        """
        child.parent = self
        if pos is not None:
            self.children.insert(pos, child)
            self.reset_children_pos(pos)
        else:
            child.pos = len(self.children)
            self.children.append(child)

    def delete_child(self, child: Node) -> None:
        """Delete the given child from the children."""
        self.children.remove(child)
        self.reset_children_pos(child.pos)

    def reset_children_pos(self, start: int = 0) -> None:
        """Reset the child position attribute for all children."""
        for pos, child in enumerate(self.children[start:]):
            child.pos = start + pos

    def remove_assistant(self, assistant: Name) -> int | str | None:
        """Remove the given assistant from the assistants and return it."""
        return self.assistants.pop(assistant, None)

    def replace_assistant(self, oldname: Name, newname: Name) -> None:
        """Replace the given assistant with the other."""
        assistant_tuples = []
        for name, typ in self.assistants.items():
            if name == oldname:
                name = newname
            assistant_tuples.append((name, typ))
        self.assistants.clear()
        self.assistants.update(assistant_tuples)

    def swap_assistants(self, name1: Name, name2: Name) -> None:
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
        """Set the assignment length as a tuple like (minutes, lstring).

        If ``str_or_int`` is a pure number of minutes, lstring is set as empty!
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
        """Return the node's unique attributes, named 'n_*'.

        Return (name, value) pairs, or a dict of them with ``as_dict``.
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
        """Return a multi-line summary of the node for tooltips."""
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

    def get_id(
        self,
    ) -> tuple[datetime.datetime | None, NodeIndex | MeetingType]:
        """Return the id for this object; a tuple like (dt, index)."""
        return (self.get_dt(), self.get_index())

    def get_index(self) -> NodeIndex:
        """Get the index of the node: its child positions from the top down."""
        if not self.parent:
            return ()
        return (*self.parent.get_index(), self.pos)

    def get_index_str(self) -> str:
        """Get the index of the current node as string."""
        return "-".join(str(i) for i in self.get_index())

    def get_relation_id(self) -> tuple[MeetingType | None, *tuple[str, ...]]:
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
        """Return the parts of the relation id, joined with ``sep``."""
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
        """Return the top level node.

        Raise :exc:`AttributeError` if this node has no parent.
        """
        if not self.parent:
            raise AttributeError("Node has no top node.")
        root = self
        while root.parent:
            root = root.parent
        return root

    def get_mtyp(self) -> int | str | None:
        """Return the meeting type of the top level node."""
        return getattr(self.__get_top_or_self("mtyp"), "mtyp", None)

    def get_mtyp_str(self) -> str:
        """Return the meeting type name of the top level node."""
        mtyp = self.get_mtyp()
        return str(conf.MEETING_TYPES.get(mtyp, mtyp or ""))

    def get_blocker_comment(self) -> str:
        """Return the blocking comment of the top level node."""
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
        """Return the datetime of the top level node, or ``default``.

        With ``to_fwd``, it is reduced to the first day of the week.
        """
        dt = getattr(self.__get_top_or_self("dt"), "dt", None)
        if dt is None:
            return default
        if to_fwd:
            return dt - datetime.timedelta(dt.weekday())
        return dt

    def get_exact_dt(self) -> datetime.datetime:
        """Return the top node's datetime plus this node's time offset."""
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
        """Return dt as :class:`wx.DateTime`.

        See :meth:`get_dt` for ``to_fwd``.
        """
        return ubase.conv_pydt2wxdt(self.get_dt(to_fwd))

    def get_exact_wx_dt(self) -> wx.DateTime:
        """Return exact dt as wx.DateTime object."""
        return ubase.conv_pydt2wxdt(self.get_exact_dt())

    def get_dt_str(self, form: str, to_fwd: bool = False) -> str:
        """Return dt formatted with ``form``.

        See :meth:`get_dt` for ``to_fwd``.
        """
        return ubase.uts(self.get_dt(to_fwd), form)

    def get_exact_dt_str(self, form: str) -> str:
        """Return the exact dt as string formed with given format."""
        return ubase.uts(self.get_exact_dt(), form)

    def get_dt_weekday(self) -> int:
        """Return the weekday as a number starting from zero."""
        return self.get_dt().weekday()

    def get_exact_dt_weekday(self) -> int:
        """Return the exact weekday as a number starting from zero."""
        return self.get_exact_dt().weekday()

    def get_dt_weekday_str(self) -> str:
        """Return the weekday as complete dayname."""
        return conf.DAYNAMES[self.get_dt().weekday()]

    def get_exact_dt_weekday_str(self) -> str:
        """Return the exact weekday as complete dayname."""
        return conf.DAYNAMES[self.get_exact_dt().weekday()]

    def get_dt_weekday_str_short(self) -> str:
        """Return the weekday as shorten dayname."""
        return conf.DAYABBR[self.get_dt().weekday()]

    def get_exact_dt_weekday_str_short(self) -> str:
        """Return the exact weekday as shorten dayname."""
        return conf.DAYABBR[self.get_exact_dt().weekday()]

    def get_minutes_str(self) -> str:
        """Return the length minute value as string (+ gap, if exist)."""
        minute_str = ""
        if self.length[0]:
            minute_str += str(self.length[0])
        if self.gap:
            minute_str += "+" + str(self.gap)
        if minute_str:
            minute_str += " min"
        return minute_str

    def get_objtype_str(self) -> str:
        """Return object type as string."""
        return str(type(self).__name__)

    def get_type_str(self) -> str:
        """Return the assignment type as string."""
        if not self.typ:
            return ""
        return str(conf.ASSIGNMENT_TYPES.get(self.typ, self.typ))

    def get_name_str_trimmed(self) -> str:
        """Return the family name with the abbreviated first name, if any."""
        return self.get_student().get_name_str_trimmed()

    def get_name_str_full(self) -> str:
        """Return the complete name of all allocated names."""
        name = self.get_name_str()
        assistants = self.get_assistants_str_full()

        fullname = name
        if assistants:
            if fullname:
                fullname += " "
            fullname += "& " + assistants

        return fullname

    def get_trimmed_title(self, dt_mode: int = 0, t_mode: int = 0) -> str:
        """Join meeting type, title and length, optionally with the time.

        With 1 as ``dt_mode``, meeting nodes start with their datetime.
        ``t_mode`` is one of:

        - 0: with time only if it is set globally
        - 1: with time for all nodes
        - 2: without time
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
        """Return the assistant names separated with semicolons."""
        if not self.assistants:
            return ""
        return "; ".join(ubase.dispname(a) for a in self.assistants)

    def get_assistants_str_full(self) -> str:
        """Return the full assistant names separated with semicolons."""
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
        """Return the assistant trimmed names separated with semicolons."""
        if not self.assistants:
            return ""
        return "; ".join(
            a.get_name_str_trimmed() for a in self.get_assistant_students()
        )

    def get_assistants_str_list(self) -> list[str]:
        """Return a list of assistant names."""
        if not self.assistants:
            return []
        return [ubase.dispname(a) for a in self.assistants]

    def get_snapshot(
        self, extended: bool = False, trim_longtext: bool = False
    ) -> str:
        """Return a pretty printed snapshot of the object itself."""

        def trim(s: str, maxlen: int = 40) -> str:
            if not trim_longtext:
                return s.replace("\n", conf.SYM_LINESEP)
            return ablib.ospath.trimname(s, maxlen, side="C").replace(
                "\n", conf.SYM_LINESEP
            )

        def iter_object(obj: Node, level: int = 1) -> list[str]:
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
        """Return the image position for a gui control."""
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
        """Return the GUI foreground colour, depending on the node state."""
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
        """Combine this node with its student.

        ``deepcopy`` makes copies of both. See :func:`get_student2node` for
        ``students``.
        """
        student = get_student2node(self, students)
        return agents.Combi(student, self, deepcopy)

    def get_student(self, students: sets.Students | None = None) -> Student:
        """Return the student of this node.

        See :func:`get_student2node` for ``students``.
        """
        return get_student2node(self, students)

    def get_assistant_students(
        self, students: sets.Students | None = None
    ) -> list[Student]:
        """Return the students of the assistants.

        See :func:`get_student2node` for ``students``.
        """
        if not self.assistants:
            return []
        return [get_student2node(a, students) for a in self.assistants]

    # ========== #

    def is_empty(self) -> bool:
        """Check whether object is empty: no name and no assistants."""
        return not ((self.name[0] or self.name[1]) or self.assistants)

    def is_blocked(self) -> bool:
        """Return `True` if the object is blocked."""
        return get_blocker(self) is not None

    def is_equal_structure(
        self, node: Node, ign_duplicates: bool = False
    ) -> bool:
        """Check whether types and indexes equal those below ``node``.

        Only the common part is compared: a structure with extra nodes at the
        end still counts as equal, since an update adds them. ``ign_duplicates``
        leaves duplicates out.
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
        """Check whether dt plus ``tolerance`` days is in the future."""
        dt = self.get_dt()
        if tolerance:
            dt += datetime.timedelta(tolerance)
        return dt > datetime.datetime.today()

    def is_dt_in_past(self, tolerance: int | None = None) -> bool:
        """Check whether dt minus ``tolerance`` days is in the past."""
        dt = self.get_dt()
        if tolerance:
            dt -= datetime.timedelta(tolerance)
        return dt < datetime.datetime.today()

    def is_notified(self) -> bool:
        """Return `True` if node's notifications are mailed."""
        return bool(self.notified)

    def is_notified_in_period(self, days_before_node: int) -> bool:
        """Check for a notification in the given days before the node."""
        if self.notified:
            period_start = self.get_dt() - datetime.timedelta(days_before_node)
            for d in self.notified:
                if d >= period_start:
                    return True
        return False

    def is_notified_str(self, form: str = conf.DATE_FORM_STD) -> str:
        """Return the notify dates in the given format, or ''."""
        if self.notified:
            return "; ".join(ubase.uts(dt, form) for dt in self.notified)
        return ""

    def is_notified_isostr(self) -> str:
        """Return the notify dates in ISO 8601 format, or ''."""
        if self.notified:
            return "; ".join(str(dt.isoformat()) for dt in self.notified)
        return ""


# ============================================================================ #
# Folder nodes


class FNode(Node):
    """Represent a Folder Node."""


# ============================================================================ #
# Part nodes


class JNode(Node):
    """A part node (job); its children are duplicates for other rooms."""

    def __init__(
        self,
        title: str = "",
        name: Name = ("", ""),
        scheme: str = "",
        comment: str = "",
        length: int | str = "",
    ) -> None:
        """Set the given attributes and no study; see Node for parameters."""
        super().__init__(title, name, scheme, comment, length)

        self.study_src = ""  # study source; string
        self.study = 0  # study number; int
        self.study_point: int | str = 0  # study point number; or a joker

    # ========== #

    def build_duplicate(self) -> JNode | None:
        """Add a duplicate of this node as its child.

        Return the duplicate, or `None` if not possible.
        """
        if not isinstance(self.parent, JNode) and len(self.children) < 2:
            dnode = self.get_deepcopy()
            dnode.children = []
            dnode.parent = self
            self.add_child(dnode)
            return dnode
        return None

    @overload
    def get_study_id(
        self, with_point: Literal[True]
    ) -> tuple[str, int, int | str]: ...

    @overload
    def get_study_id(self, with_point: Literal[False] = False) -> StudyId: ...

    def get_study_id(
        self, with_point: bool = False
    ) -> StudyId | tuple[str, int, int | str]:
        """Get (source, number), optionally with the point, as study id."""
        if with_point:
            return (self.study_src, self.study, self.study_point)
        else:
            return (self.study_src, self.study)

    def get_study_id_str(self) -> str:
        """Get the study source, number and point as combined id string."""
        return get_study_id_str(self.study_src, self.study, self.study_point)

    def get_study_str(self, mode: int = 0) -> str:
        """Return the study as text; see the module function."""
        return get_study_str(self.study_src, self.study, self.study_point, mode)

    def set_study_id(self, study_id: tuple[str, int, int | str]) -> None:
        """Set the study source, number and point via the given id-tuple."""
        self.study_src, self.study, self.study_point = study_id


# ============================================================================ #
# Meeting nodes


class MNode(Node):
    """A meeting node; the top node of a meeting tree."""

    def __init__(
        self,
        dt: datetime.datetime | None = None,
        title: str = "",
        name: Name = ("", ""),
        scheme: str = "",
        comment: str = "",
        length: int | str = "",
    ) -> None:
        """Set the given attributes; see :class:`Node` for the others.

        Without ``dt``, it is :data:`conf.MIN_OUT_DATE`.
        """
        super().__init__(title, name, scheme, comment, length)

        self.dt = dt or conf.MIN_OUT_DATE
        self.mtyp: int | str = 0  # 0 means unspecific; see MEETING_TYPES

    # ========== #

    def get_id(self) -> MeetingId:
        """Return the id for this object; a tuple like (dt, mtyp)."""
        return (self.dt, self.mtyp)
