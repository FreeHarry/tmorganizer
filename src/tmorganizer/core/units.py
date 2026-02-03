# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Stores the base objects/units for usage in this package.
"""

import copy
import datetime
import fnmatch

import ablib.etc
import ablib.ospath

from tmorganizer import conf, imglib
from tmorganizer.core import agents
from tmorganizer.utils import ubase

# ============================================================================ #


def get_student2node(node_or_name, students=None):
    """
    Returns the referenced student to the given node or name.
    node_or_name = instance of class Node or a name tuple
    students = if None use it from current active project
    """
    if not conf.p and students is None:
        raise NoProjectError("no project is opened")
    elif students is None:
        students = conf.p.students

    name = node_or_name
    if not isinstance(node_or_name, tuple):
        name = node_or_name.name

    student = students.get(name)
    if student is None:
        student = Student(name)
    return student


def get_study_id_str(study_src, study, point=0):
    """Get the study source, number and point as combined id string"""
    if not (study_src and study):
        return ""
    result = "-".join([study_src, str(study)])
    if point:
        result = " §".join([result, str(point)])
    return result


def get_study_str(study_src, study, point=0, mode=0, studies=None):
    """
    Returns the study string to the given study source and number.
    mode = specified the returned string
        0 => Return only the study name
        1 => Return the study source, number and point (this is the id)
        2 => Return the study source, number, point and name
        3 => Return the study source, number and name (without point spec)
    studies = if None use it from current active project
    """
    if not conf.p and studies is None:
        raise NoProjectError("no project is opened")
    elif studies is None:
        studies = conf.p.properties["studies"]

    study_names = studies.get(study_src, [])
    try:
        study_name = study_names[study - 1]
    except (IndexError, TypeError):
        study_name = ""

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
        return "{} {}, §{}".format(study_id_str, study_name, point)
    else:
        study_id_str = get_study_id_str(study_src, study)
        if not study_name:
            return study_id_str
        return " ".join([study_id_str, study_name])


def get_blocker(node, mblocker=None):
    """
    Return the blocker comment if the given node is blocked. Otherwise None.
    mblocker = if None use it from current active project
    """
    if not conf.p and mblocker is None:
        raise NoProjectError("no project is opened")
    elif mblocker is None:
        mblocker = conf.p.mblocker

    mtyp = node.get_mtyp()
    date = node.get_dt().date()
    return mblocker.get_blocker(mtyp, date)


def week_of_month(dt, full=True):
    """
    Returns the week of the month to the given date.
    full = if True, the first week have to be a full week and the days before
           are counted to the last week of the previous month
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
    """Represents an no project error"""

    pass


# ============================================================================ #


class Base(ablib.etc.Comparable):
    """
    This class holds basic methods for higher level data classes in
    this module. It is not intended to use it directly.
    """

    def __str__(self):
        return str(self.get_id())

    def __repr__(self):
        return repr(self.get_id())

    def __hash__(self):
        return hash(self.get_id())

    def __setstate__(self, state):
        self.__dict__.update(state)

    def __getstate__(self):
        return self.__dict__

    # ========== #

    def _cmpkey(self):
        """Comparable key; used in ablib.etc.Comparable"""
        return self.get_id()

    # ========== #

    def get_id(self):
        """Return the id for this object; it is overwriteable"""
        return id(self)

    def get_deepcopy(self):
        """Returns a deep copy of the object"""
        return copy.deepcopy(self)

    def get_cmp_buffer(
        self, attr_names=[], exclude=False, respect_dict_order=False
    ):
        """
        Returns a compare buffer (list) object of attribute values
        attr_names = ifnot empty, only the given names will be considered
        exclude = if True, the given attributes are exluded; else they are
                  included.
        respect_dict_order = if True the order of dict is also respected
        """
        buf = []
        for attr in sorted(self.get_deepcopy().__dict__):
            if attr_names:
                if exclude and attr in attr_names:
                    continue
                elif not exclude and attr not in attr_names:
                    continue

            value = getattr(self, attr)
            if respect_dict_order and isinstance(value, dict):
                buf.append(list(value.items()))
            else:
                buf.append(value)
        return buf

    # ========== #

    def get_name_str(self):
        """
        Returns the full name; familyname and firstname separated with one
        space.
        """
        return ubase.dispname(self.name)

    def get_name_lower(self):
        """
        Returns the full name as tuple like (familyname, firstname), but in
        lower case (for exact comparsion).
        """
        return (self.name[0].lower(), self.name[1].lower())

    # ========== #

    def is_empty(self):
        """Checks whether object is empty; it is overwriteable"""
        return False

    def is_same_name(self, name):
        """
        Checks whether name tuple like (familyname, firstname) is same as stored
        inside object. The check is case-insensitive!
        """
        return self.get_name_lower() == (name[0].lower(), name[1].lower())

    def has_name(self):
        """Return True if object has a name and False if not"""
        return self.name[0] or self.name[1]

    # ========== #

    def match_name(self, pattern):
        """
        Match the given pattern to the fullname (with fnmatch). Family name will
        be considered as standing first.
        """
        return fnmatch.fnmatch(self.get_name_str(), pattern)


# ============================================================================ #


class Student(Base):
    def __init__(self, name=("", ""), phone_no="", mailto="", groups=None):
        """
        Represent a student.
        name = tuple of students familyname and firstname
        phone_no = phone number as string
        mailto = mail address (various can be separated with ',')
        groups = a set of strings that define the groups to that belongs the
                 student. If the group name is a number, it represents one of
                 the standard groups; see conf.STUDENT_GROUPS.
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
        self.absences = {}

        # Congregation info
        self.congregation = ""

        # Congregation membership/scope. Differ between intern and extern
        # students.
        self.extern = False

    # ========== #

    def get_unique_attr(self, as_dict=False):
        """
        Return a list of tuples like [(unique attr name, value), ..] in
        dependence to this student.
        Each unique attr name starts with 's_'!
        as_dict = if True, returns it as a ordered dict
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

    def get_id(self):
        """
        Return the id for this object; a tuple like (name, firstname)
        """
        return self.name

    def get_name_str_trimmed(self):
        """
        Returns the familyname with a trimmed firstname (when exist); single
        parts are separated with one space
        """
        if self.afname:
            return ubase.dispname((self.name[0], self.afname))
        return self.get_name_str()

    def get_gender_str(self):
        """Returns the gender string of a student"""
        if self.is_male():
            return _("male")
        elif self.is_female():
            return _("female")
        else:
            return _("undefined")

    def get_groups_str(self):
        """Returns the group names; separated with semicolons"""
        return "; ".join(self.get_groups_str_list())

    def get_groups_str_list(self, only_user_defined=False):
        """
        Returns the group names as list
        only_user_defined = if True, returns only user defined groups
        """
        slist = []
        for g in self.groups:
            if not only_user_defined and isinstance(g, int):
                slist.append(conf.STUDENT_GROUPS[g])
            else:
                slist.append(g)
        return slist

    def get_mode_str(self):
        """Returns the student mode name string"""
        return conf.STUDENT_MODES[self.mode]

    def get_extern_str(self):
        """Returns the extern status of the student, means if it is from intern
        or extern congregation.
        """
        return _("Yes") if self.extern else _("No")

    def get_prio_abs(self):
        """
        Returns the allocation priority;
        int in range of -400 to -100 and +100 to +400
        """
        if self.aprio >= 0:
            return self.aprio + 100
        else:
            return 100 * 100 // (abs(self.aprio) + 100)

    def get_aprio_str(self):
        """Returns the allocation priority string"""
        if not self.aprio:
            return _("Standard")
        else:
            return "{:+d}%".format(self.aprio)

    def get_gui_img(self, getter=imglib.pos):
        """
        Returns the correct image for a gui control.
        getter = the getter of the modul 'imglib' to control the type of the
                 returned image. Default is 'imglib.pos'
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

    def get_fgcolor(self):
        """Returns the text color for gui lists, depended on the student"""
        if not self.is_active():
            return conf.FG_COLOR_PASSIVE
        return conf.FG_COLOR_DEFAULT

    def get_absence(self, dt):
        """
        Returns a list like [dt_start, dt_end, comment] if student is absent
        at the given datetime object. Otherwise None is returned.
        """
        if not self.absences:
            return
        date = dt.date()
        for dt_range, comment in self.absences.items():
            start, end = dt_range
            if start <= date <= end:
                return [start, end, comment]

    def get_absences_str(self, with_expired=False):
        """
        Returns an string representing all absence dates.
        with_expired = if True expired absences are included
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
                dates.append(
                    "{} {} {}".format(date1, conf.SYM_ARROW_RIGHT, date2)
                )
        return ", ".join(dates)

    # ========== #

    def is_empty(self):
        """
        Checks whether object is empty; returns True if student has no name
        """
        return not (self.name[0] or self.name[1])

    def is_active(self):
        """Returns True if the student is in active mode"""
        return self.mode == 1

    def is_passive(self):
        """Returns True if the student is in passive mode"""
        return self.mode == 2

    def is_archived(self):
        """Returns True if the student is in archived mode"""
        return self.mode == 3

    def is_male(self):
        """Returns True if student is male"""
        return self.male and not self.female

    def is_female(self):
        """Returns True if student is female"""
        return self.female and not self.male

    def is_undefined(self):
        """Returns True if student is undefined"""
        return not self.female and not self.male


# ============================================================================ #


class Node(Base):
    def __init__(
        self, title="", name=("", ""), scheme="", comment="", length=""
    ):
        """
        This class holds basic methods for higher level node classes in
        this modul. It inherits from class Base and is only usable with
        higher classes and not alone!

        title = the title of the node
        name = tuple of students familyname and firstname
        scheme = the node scheme
        comment = the node comment
        length = see method Node.reset_length() for details
        """
        self.title = title
        self.title_id = 0  # The id of the title if set from topic catalog
        self.name = name
        self.scheme = scheme
        self.comment = comment
        self.reset_length(length)

        self.gap = 0  # the gap to the next assignment (in minutes)
        self.typ = 0  # 0 means unspecific; see conf.ASSIGNMENT_TYPES
        self.pos = 0  # the position of itself in children
        self.parent = None  # the parent object
        self.children = []  # list of child objects
        self.notified = []  # buffer, that holds notify 'datetimes'

        # Dict of {(familyname, firstname): Assistant type}.
        # Assistant type 0 means unspecific; see conf.ASSISTANT_TYPES
        self.assistants = {}

    def __iter__(self):
        """Initialize iteration on the object itself"""
        return self.iter_all()

    # ========== #

    def iter_all(self, include_self=False):
        """Iterate through all children and sub children from this object.
        include_self = include the current node
        """
        if include_self:
            yield self
        for child in self.children:
            yield child
            for subchild in child.iter_all():
                yield subchild

    def iter_all2(self, index=tuple(), include_self=False):
        """
        Iterate through all children and sub children from this object,
        yielding a tuple like ((level, pos), node).
        index = the start index; is normally an empty tuple
        include_self = include the current node
        """
        if include_self:
            yield self.get_index(), self
        for child in self.children:
            updindex = index + (child.pos,)
            yield updindex, child
            for subindex, subchild in child.iter_all2(updindex):
                yield subindex, subchild

    def iter_children(self):
        """Iterate through all children from this object"""
        for child in self.children:
            yield child

    # ========== #

    def clear(self):
        """Clear all student dependent attributes"""
        self.name = ("", "")
        self.notified = []
        self.assistants = {}

    def add_child(self, child, pos=None):
        """
        Add a child to this object. It sets simultaneously itself as the
        childs parent.
        child = any object that inherited from Node()
        pos = the inserting position; if None child will be append. Negative
              indicies are forbidden.
        """
        child.parent = self
        if pos is not None:
            self.children.insert(pos, child)
            self.reset_children_pos(pos)
        else:
            child.pos = len(self.children)
            self.children.append(child)

    def delete_child(self, child):
        """
        Deletes the given child from children.
        child = any object that inherited from Node()
        """
        self.children.remove(child)
        self.reset_children_pos(child.pos)

    def reset_children_pos(self, start=0):
        """Reset the child position attribute for all children"""
        for pos, child in enumerate(self.children[start:]):
            child.pos = start + pos

    def remove_assistant(self, assistant):
        """Removes the given assistant from the assistants and return it"""
        return self.assistants.pop(assistant, None)

    def replace_assistant(self, oldname, newname):
        """Replace the given assistant with the other"""
        assistant_tuples = []
        for name, typ in self.assistants.items():
            if name == oldname:
                name = newname
            assistant_tuples.append((name, typ))
        self.assistants.clear()
        self.assistants.update(assistant_tuples)

    def swap_assistants(self, name1, name2):
        """Swap the given assistants if both exist"""
        types = [self.assistants.get(name1), self.assistants.get(name2)]
        if None in types:
            return

        assistant_tuples = []
        for name, typ in self.assistants.items():
            if name == name1:
                name, typ = name2, types[1]
            elif name == name2:
                name, typ = name1, types[0]
            assistant_tuples.append((name, typ))
        self.assistants.clear()
        self.assistants.update(assistant_tuples)

    def reset_length(self, str_or_int=0):
        """
        Set/reset the assignment length as a tuple like (minutes, lstring).
        str_or_int = can be a length string or a number of minutes as integer.
                     Is the value a pure number the lstring is set as empty!
        """
        try:
            self.length = (int(str_or_int or 0), "")
        except ValueError:
            minutes = ubase.get_minutes2str(str_or_int)
            self.length = (minutes, str_or_int)

    # ========== #

    def get_unique_attr(self, as_dict=False):
        """
        Return a list of tuples like [(unique attr name, value), ..] in
        dependence to this node.
        Each unique attr name starts with 'n_'!
        as_dict = if True, returns it as a ordered dict
        """
        isjnode = isinstance(self, JNode)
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
            (r"n_mblocker", str(self.is_blocked() and 1 or 0)),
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
            # Special jnode attributes =>
            (r"n_study", str(isjnode and self.study or 0)),
            (r"n_study_src", isjnode and self.study_src or ""),
            (r"n_study_point", str(isjnode and self.study_point or 0)),
            (r"n_study_name", isjnode and self.get_study_str() or ""),
            (r"n_study_id", isjnode and self.get_study_str(mode=1) or ""),
            (r"n_study_str", isjnode and self.get_study_str(mode=2) or ""),
        ]

        if as_dict:
            return dict(unique_attr)
        return unique_attr

    def get_info_str(self):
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

    def get_id(self):
        """
        Return the id for this object; a tuple like (name, firstname)
        """
        return (self.get_dt(), self.get_index())

    def get_index(self):
        """
        Get the index of the current node. It is a linearized representation
        of nested positions as children in parent nodes, starting from top.
        Returns it as a tuple.
        """
        if not self.parent:
            return tuple()
        return self.parent.get_index() + (self.pos,)

    def get_index_str(self):
        """Get the index of the current node as string"""
        return "-".join(str(i) for i in self.get_index())

    def get_relation_id(self):
        """
        Get the relation id of this node inside its structure.
        It returns a tuple like (mtyp, *"pos:maxpos", .. ). The position
        within the tuple represents the level.
        """
        if not self.parent:
            return (self.get_mtyp(),)

        pos = self.pos
        maxpos = len(self.parent.children) - 1
        idstr = "{}:{}".format(pos, maxpos)

        return self.parent.get_relation_id() + (idstr,)

    def get_relation_id_str(self, sep="/"):
        """
        Get the relation id of this node as string.
        sep = separator between the relation id parts
        """
        return sep.join(str(i) for i in self.get_relation_id())

    def get_room(self):
        """Get the room (duplicate) as a number"""
        if isinstance(self.parent, JNode):
            return self.pos + 2
        return 1

    def get_room_str(self):
        """Get the room (duplicate) as a string"""
        room = self.get_room()
        if room == 1:
            return _("Main hall")
        elif room == 2:
            return _("Auxiliary classroom 1")
        elif room == 3:
            return _("Auxiliary classroom 2")

    def get_top(self):
        """
        Return the top level node for this object. If there is no top root
        an AttributeError will be raised.
        """
        if not self.parent:
            raise AttributeError("Node has no top node.")
        root = self
        while root.parent:
            root = root.parent
        return root

    def get_mtyp(self):
        """Grabs the meeting type from the top level node and returns it"""
        if not hasattr(self, "mtyp") and self.parent:
            top = self.get_top()
        else:
            top = self
        try:
            return top.mtyp
        except AttributeError:
            return

    def get_mtyp_str(self):
        """
        Grabs the meeting type as string from the top level node and
        returns it.
        """
        mtyp = self.get_mtyp()
        return conf.MEETING_TYPES.get(mtyp, mtyp or "")

    def get_blocker_comment(self):
        """
        Grabs the blocking comment as string from the top level node and
        returns it.
        """
        return get_blocker(self) or ""

    def get_dt(self, to_fwd=False, default=conf.MIN_OUT_DATE):
        """
        Grabs dt object from the top level node and returns it
        to_fwd = if True, returns dt reduced to the first weekday
        default = the default returned if no datetime was found
        """
        if not hasattr(self, "dt") and self.parent:
            top = self.get_top()
        else:
            top = self
        try:
            if to_fwd:
                return top.dt - datetime.timedelta(top.dt.weekday())
            return top.dt
        except AttributeError:
            return default

    def get_exact_dt(self):
        """
        Grabs dt object from the top level node and returns it combined with
        the exact time of the current node.
        """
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

    def get_wx_dt(self, to_fwd=False):
        """
        Returns dt as wx.DateTime object.
        to_fwd = see self.get_dt()
        """
        return ubase.conv_pydt2wxdt(self.get_dt(to_fwd))

    def get_exact_wx_dt(self):
        """Returns exact dt as wx.DateTime object"""
        return ubase.conv_pydt2wxdt(self.get_exact_dt())

    def get_dt_str(self, form, to_fwd=False):
        """
        Returns dt as string formed with given format.
        to_fwd = see self.get_dt()"""
        return ubase.uts(self.get_dt(to_fwd), form)

    def get_exact_dt_str(self, form):
        """Returns the exact dt as string formed with given format"""
        return ubase.uts(self.get_exact_dt(), form)

    def get_dt_weekday(self):
        """Returns the weekday as a number starting from zero"""
        return self.get_dt().weekday()

    def get_exact_dt_weekday(self):
        """Returns the exact weekday as a number starting from zero"""
        return self.get_exact_dt().weekday()

    def get_dt_weekday_str(self):
        """Returns the weekday as complete dayname"""
        return conf.DAYNAMES[self.get_dt().weekday()]

    def get_exact_dt_weekday_str(self):
        """Returns the exact weekday as complete dayname"""
        return conf.DAYNAMES[self.get_exact_dt().weekday()]

    def get_dt_weekday_str_short(self):
        """Returns the weekday as shorten dayname"""
        return conf.DAYABBR[self.get_dt().weekday()]

    def get_exact_dt_weekday_str_short(self):
        """Returns the exact weekday as shorten dayname"""
        return conf.DAYABBR[self.get_exact_dt().weekday()]

    def get_minutes_str(self):
        """Returns the length minute value as string (+ gap, if exist)"""
        minute_str = ""
        if self.length[0]:
            minute_str += str(self.length[0])
        if self.gap:
            minute_str += "+" + str(self.gap)
        if minute_str:
            minute_str += " min"
        return minute_str

    def get_objtype_str(self):
        """Returns object type as string"""
        return str(type(self).__name__)

    def get_type_str(self):
        """Returns the assignment type as string"""
        if not self.typ:
            return ""
        return conf.ASSIGNMENT_TYPES.get(self.typ, self.typ)

    def get_name_str_trimmed(self):
        """
        Returns the familyname with a trimmed firstname (when exist); single
        parts are separated with one space
        """
        return self.get_student().get_name_str_trimmed()

    def get_name_str_full(self):
        """Returns the complete name of all allocated names"""
        name = self.get_name_str()
        assistants = self.get_assistants_str_full()

        fullname = name
        if assistants:
            if fullname:
                fullname += " "
            fullname += "& " + assistants

        return fullname

    def get_trimmed_title(self, dt_mode=0, t_mode=0):
        """
        Returns a trimed title extended with meeting type, assignment length
        and optionally dt/time string.
        dt_mode = 0> without dt string
                  1> with dt string for meeting nodes
        t_mode = 0> without time string, except it is set globally
                 1> with time string for all nodes
                 2> no time string at all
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
                title.append("({})".format(lstring))
        return " ".join(title)

    def get_assistants_str(self):
        """Returns the assistant names separated with semicolons"""
        if not self.assistants:
            return ""
        return "; ".join(ubase.dispname(a) for a in self.assistants)

    def get_assistants_str_full(self):
        """Returns the full assistant names separated with semicolons"""
        if not self.assistants:
            return ""
        items = []
        for name, typ in self.assistants.items():
            s = ubase.dispname(name)
            if typ and typ != 1:
                typ = conf.ASSISTANT_TYPES.get(typ, typ)
                items.append("{}: {}".format(typ, s))
            else:
                items.append(s)
        return "; ".join(items)

    def get_assistants_str_trimmed(self):
        """Returns the assistant trimmed names separated with semicolons"""
        if not self.assistants:
            return ""
        return "; ".join(
            a.get_name_str_trimmed() for a in self.get_assistant_students()
        )

    def get_assistants_str_list(self):
        """Returns a list of assistant names"""
        if not self.assistants:
            return []
        return [ubase.dispname(a) for a in self.assistants]

    def get_snapshot(self, extended=False, trim_longtext=False):
        """Returns a pretty printed snapshot of the object itself"""

        def trim(s, maxlen=40):
            if not trim_longtext:
                return s.replace("\n", conf.SYM_LINESEP)
            return ablib.ospath.trimname(s, maxlen, side="C").replace(
                "\n", conf.SYM_LINESEP
            )

        def iter_object(obj, level=1):
            indent = (level * 2) * " "
            lines = [
                "{}{} {}".format(indent, conf.SYM_BULLET, trim(obj.title, 70))
            ]
            if extended:
                lines.append(
                    "{}  SCHEME: '{}'".format(indent, trim(obj.scheme))
                )
                study = obj.get_study_id_str() if isinstance(obj, JNode) else ""
                lines.append(
                    "{}  LENGTH: '{}' STUDY: '{}'".format(
                        indent,
                        obj.length[1],
                        study,
                    )
                )
            if obj.children:
                for child in obj.children:
                    lines.extend(iter_object(child, level=level + 1))
            return lines

        return "\n".join(iter_object(self))

    def get_gui_img(self, getter=imglib.pos, is_assistant=False):
        """
        Returns the correct image for a gui control.
        getter = the getter of the modul 'imglib' to control the type of the
                 returned image. Default is 'imglib.pos'
        """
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

    def get_fgcolor(self):
        """Returns the gui foreground color, depended on the node state"""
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

    def get_as_combi(self, deepcopy=False, students=None):
        """
        Get this node as a combi node-student object.
        deepcopy = if True build a deepcopy of it inside the Combi object
        students = see function get_student2node()
        """
        student = get_student2node(self, students)
        return agents.Combi(student, self, deepcopy)

    def get_student(self, students=None):
        """
        Get the referenced student to this node.
        students = see function get_student2node()
        """
        return get_student2node(self, students)

    def get_assistant_students(self, students=None):
        """
        Get the referenced students to the node assistants.
        students = see function get_student2node()
        """
        if not self.assistants:
            return []
        return [get_student2node(a, students) for a in self.assistants]

    # ========== #

    def is_empty(self):
        """
        Checks whether object is empty; returns True if node has no name and
        assistants.
        """
        return not ((self.name[0] or self.name[1]) or self.assistants)

    def is_blocked(self):
        """Return True if the object is blocked"""
        return get_blocker(self) is not None

    def is_equal_structure(self, node, ign_duplicates=False):
        """
        Checks whether object structure is equal to the structure of the
        given node.
        ign_duplicates = if True, ignore duplicates for checking
        """

        def checker(n):
            return n.get_room() == 1 if ign_duplicates else True

        nodes1 = [n for n in self.iter_all() if checker(n)]
        nodes2 = [n for n in node.iter_all() if checker(n)]
        for n1, n2 in zip(nodes1, nodes2):
            if not isinstance(n1, type(n2)) or n1.get_index() != n2.get_index():
                return False
        return True

    def is_dt_in_future(self, tolerance=None):
        """
        Checks whether dt is in future
        tolerance = tolerance in days (positiv or negativ)
        """
        dt = self.get_dt()
        if tolerance:
            dt += datetime.timedelta(tolerance)
        return dt > datetime.datetime.today()

    def is_dt_in_past(self, tolerance=None):
        """
        Checks whether dt is in past
        tolerance = tolerance in days (positiv or negativ)
        """
        dt = self.get_dt()
        if tolerance:
            dt -= datetime.timedelta(tolerance)
        return dt < datetime.datetime.today()

    def is_notified(self):
        """Returns True if node's notifications are mailed"""
        return bool(self.notified)

    def is_notified_in_period(self, days_before_node):
        """
        Returns True if node's notifications are mailed in a period of days
        before the node datetime.
        days_before_node = number of days
        """
        if self.notified:
            period_start = self.get_dt() - datetime.timedelta(days_before_node)
            for d in self.notified:
                if d >= period_start:
                    return True
        return False

    def is_notified_str(self, form=conf.DATE_FORM_STD):
        """
        Returns a notify dates string with given format, if node's notification
        is mailed, else an empty string.
        """
        if self.notified:
            return "; ".join(ubase.uts(dt, form) for dt in self.notified)
        return ""

    def is_notified_isostr(self):
        """
        Returns a notify dates string in ISO 8601 format, if node's
        notification is mailed, else an empty string.
        """
        if self.notified:
            return "; ".join(str(dt.isoformat()) for dt in self.notified)
        return ""


# ============================================================================ #


class FNode(Node):
    def __init__(self, *args, **kwargs):
        """
        Represent a Folder Node.
        *args = see class Node
        **kwargs = see class Node
        """
        super().__init__(*args, **kwargs)


# ============================================================================ #


class JNode(Node):
    def __init__(self, *args, **kwargs):
        """
        Represent a Job node.
        *args = see class Node
        **kwargs = see class Node
        """
        super().__init__(*args, **kwargs)

        self.study_src = ""  # study source; string
        self.study = 0  # study number; int
        self.study_point = 0  # study point number; int

    # ========== #

    def build_duplicate(self):
        """
        Builds a duplicate node of itself. Returns the duplicate node if the
        operation was successful and None if not.
        """
        if not isinstance(self.parent, JNode):
            if len(self.children) < 2:
                dnode = self.get_deepcopy()
                dnode.children = []
                dnode.parent = self
                self.add_child(dnode)
                return dnode

    def get_study_id(self, with_point=False):
        """
        Get the study source and number as id-tuple, optional with including the
        study point.
        """
        if with_point:
            return (self.study_src, self.study, self.study_point)
        else:
            return (self.study_src, self.study)

    def get_study_id_str(self):
        """Get the study source, number and point as combined id string"""
        return get_study_id_str(self.study_src, self.study, self.study_point)

    def get_study_str(self, mode=0):
        """Returns the study name string. See function get_study_str()"""
        return get_study_str(self.study_src, self.study, self.study_point, mode)

    def set_study_id(self, study_id):
        """Set the study source, number and point via the given id-tuple"""
        self.study_src, self.study, self.study_point = study_id


# ============================================================================ #


class MNode(Node):
    def __init__(self, dt=None, *args, **kwargs):
        """
        Represent a Meeting node
        dt = a datetime.datetime object
        *args = see class Node
        **kwargs = see class Node
        """
        super().__init__(*args, **kwargs)

        self.dt = dt or conf.MIN_OUT_DATE
        self.mtyp = 0  # 0 means unspecific; see conf.MEETING_TYPES

    # ========== #

    def get_id(self):
        """
        Return the id for this object; a datetime.datetime object
        """
        return (self.dt, self.mtyp)
