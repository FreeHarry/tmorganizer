# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        tmodata.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    22.07.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Stores the base objects for usage in this package, like students, meetings,
projects, etc.

"""

import wx
import sys
import os
import re
import glob
import copy
import zipfile
import pickle
import time
import datetime
import io
import random
import fnmatch
import pprint
import win32file
import atexit
from collections import OrderedDict, namedtuple

import hhComparable
import hhPath

import tmoglob
import tmoimg


#=============================================================================#
## Some helper functions
#=============================================================================#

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

def get_student2node(node_or_name, students=None):
    """
    Returns the referenced student to the given node or name.
    node_or_name = instance of class tmodata.BaseNode or a name tuple
    students = if None, return the student to the students of current active
               project, else to the given students
    """
    if not tmoglob.p and students is None:
        raise NoProjectError(_("no project is opening"))
    name = node_or_name
    if not isinstance(node_or_name, tuple):
        name = node_or_name.name
    if students is None:
        student = tmoglob.p.students.get(name)
    else:
        student = students.get(name)
    if student is None:
        student = Student(name)
    return student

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


#=============================================================================#
## Errors
#=============================================================================#

class NoProjectError(Exception):
    """Represents an no project error"""
    pass


class ProjectDatabaseError(Exception):
    """Represents an project database error"""
    pass


#=============================================================================#
## Data classes
#=============================================================================#

class BaseData(hhComparable.Comparable):
    """
    This class holds basic methods for higher level data classes in
    this modul. Its only usable with higher classes and not alone!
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

    #=========================================================================#

    def _cmpkey(self):
        """Comparable key; used in hhComparable.Comparable"""
        return self.get_id()

    #=========================================================================#

    def get_id(self):
        """Return the id for this object; it is overwriteable"""
        return id(self)

    def get_deepcopy(self):
        """Returns a deep copy of the object"""
        return copy.deepcopy(self)

    def get_cmp_buffer(self, attr_names=[], exclude=False):
        """
        Returns a compare buffer (list) object of attribute values
        attr_names = if is not empty, only the given names will be considered
        exclude = if True, the given attributes are exluded; else they are
                  included.
        """
        buf = []
        for attr in sorted(self.get_deepcopy().__dict__):
            if attr_names:
                if exclude and attr in attr_names:
                    continue
                elif not exclude and attr not in attr_names:
                    continue
            buf.append(getattr(self, attr))
        return buf

    #=========================================================================#

    def get_name_str(self):
        """
        Returns the full name; familyname and firstname separated with
        one space
        """
        return tmoglob.joinname(self.name)

    def get_name_lower(self):
        """
        Returns the full name as tuple like (familyname, firstname), but in
        lower case (for exact comparsion).
        """
        return (self.name[0].lower(), self.name[1].lower())

    #=========================================================================#

    def is_empty(self):
        """Checks whether object is empty; it is overwriteable"""
        return False

    def is_same_name(self, name):
        """
        Checks whether name tuple like (familyname, firstname) is same as
        stored inside object. The check is case-insensitive!
        """
        return self.get_name_lower() == (name[0].lower(), name[1].lower())

    def has_name(self):
        """Return True if object has a name and False if not"""
        return self.name[0] or self.name[1]

    #=========================================================================#

    def match_name(self, pattern):
        """Match the given pattern to the fullname (with fnmatch)"""
        return fnmatch.fnmatch(self.get_name_str(), pattern)


#=============================================================================#
#=============================================================================#

class Student(BaseData):
    def __init__(self, name=("", ""), phone_no="", mailto="", groups=None):
        """
        Represent a student.
        name = tuple of students familyname and firstname
        phone_no = phone number as string
        mailto = mail address (various can be separated with ',')
        groups = a list of strings that define the groups to that belongs the
                 student. If the group name is a number, it represents one of
                 the standard groups; see tmoglob.student_groups.
        """

        self.name = name
        self.phone_no = phone_no
        self.mailto = mailto
        self.groups = groups or set()
        self.male = False
        self.female = False

        # represents the abbreviation of students firstname
        self.afname = ""

        # student mode; 1 => active, 2 => passive, 3 => archived
        self.mode = 1

        # study allocation mode; 1 => Not any, 2 => ascending and 3 => random
        self.smode = 1

        # allocation priority; value in percent -300% <= 0 => +300%
        # 0 is normal
        self.aprio = 0

        self.amsg = ""  # allocation message/note
        self.comment = ""

        self.lstudies = set()  # set of locked study numbers
        self.nstudy = None  # prioritized next study

        # all studies to datetimes from extern (not linked to a node)
        # like {study:{dt:(sdone,edone),..}}
        self.estudies = {}

        # student absences like {(dt_start, dt_end):comment,..}
        self.absences = {}

    #=========================================================================#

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
            (r"s_phone_no", self.phone_no),
            (r"s_mailto", self.mailto),
            (r"s_mode", str(int(self.mode))),
            (r"s_mode_str", self.get_mode_str()),
            (r"s_groups", "; ".join(str(g) for g in self.groups)),
            (r"s_groups_str", self.get_groups_str()),
            (r"s_smode", str(self.smode)),
            (r"s_smode_str", self.get_smode_str()),
            (r"s_aprio", self.get_aprio_str()),
            (r"s_amsg", self.amsg),
            (r"s_comment", self.comment),
            (r"s_absences", self.get_absences_str()),
            (r"s_lstudies", self.get_lstudies_str()),
            (r"s_male", str(int(self.is_male()))),
            (r"s_female", str(int(self.is_female()))),
            ]

        if as_dict:
            return OrderedDict(unique_attr)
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
            return tmoglob.joinname((self.name[0], self.afname))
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
        for g in tmoglob.tol_sorted(self.groups):
            if not only_user_defined and isinstance(g, int):
                slist.append(tmoglob.student_groups[g])
            else:
                slist.append(g)
        return slist

    def get_mode_str(self):
        """Returns the student mode name string"""
        return tmoglob.student_modes[self.mode]

    def get_smode_str(self):
        """Returns the study allocation mode name string"""
        return tmoglob.study_modes[self.smode]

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
            return "%+i%%" % (self.aprio)

    def get_lstudies_str(self):
        """Returns a set of locked studies as sorted string"""
        return ",".join(map(str, (sorted(self.lstudies))))

    def get_gui_img(self, getter=tmoimg.num):
        """
        Returns the correct image for a gui control.
        getter = the getter of the modul 'tmoimg' to control the type of the
                 returned image. Default is 'tmoimg.num'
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

    def get_textcolor(self):
        """Returns the text color for gui lists, depended on the student"""
        if not self.is_active():
            return tmoglob.color_passive
        return tmoglob.color_default

    def get_dts2studies(self, meetings, at_same_dt=False, ign_nodes=None):
        """
        Returns all datetimes to studies from this student as a dict like
        {study:[[dt, sdone, edone, linked_node], ..], ..}. This method combines
        linked and unlinked dates.
        meetings = instance of class Meetings()
        at_same_dt = if True, collect also datetimes at same meeting with
                       same study. Else take only the first datetime of these.
        ign_nodes = a set of nodes, that should be ignored at dictionary
                    building. Default is None.
        """
        if ign_nodes and not isinstance(ign_nodes, set):
            ign_nodes = set(ign_nodes)  # ensure it's set; offers faster check!
        dts2studies = {}

        # first collect node-connected studies
        nodes2studies = meetings.get_nodes2studies(self.name, at_same_dt)
        for study, nodes in nodes2studies.items():
            for node in nodes:
                if not ign_nodes or node not in ign_nodes:
                    dtlist = dts2studies.setdefault(study, [])
                    dtlist.append([node.get_dt(), node.sdone, node.edone, node])

        # second collect student-connected studies (unlinked to any node)
        for study, dts in self.estudies.items():
            for dt, data in dts.items():
                dtlist = dts2studies.setdefault(study, [])
                dtlist.append([dt, data[0], data[1], None])

        return dts2studies

    def get_split_studies(self, meetings, ign_nodes=None):
        """
        Returns a tuple of studies split in future studies, done studies and
        open studies. The buffer filling priority is 1:future, 2:done, 3:open.
        The tuple values are dict's like {study:[dt,..], ..}
        meetings = instance of class Meetings()
        ign_nodes = see method self.get_dts2studies()
        """
        # collect all dts to studies from this student
        dts2studies = self.get_dts2studies(meetings, True, ign_nodes)

        # search and collect in nodes
        today = datetime.datetime.today()
        future_studies = {}
        done_studies = {}
        open_studies = {}
        for study, dts in dts2studies.items():
            for dt, sdone, edone, linked_node in dts:
                if dt > today:
                    dts = future_studies.setdefault(study, [])
                elif sdone:
                    dts = done_studies.setdefault(study, [])
                else:
                    dts = open_studies.setdefault(study, [])
                dts.append(dt)

        # correct open studies (undone ones, but closed later)
        for ostudy, odts in list(open_studies.items()):
            ddts = done_studies.get(ostudy, [])
            if ddts:
                mddt = max(ddts)
                correct_odts = []
                for odt in odts:
                    if odt > mddt:
                        correct_odts.append(odt)
                    else:
                        ddts.append(odt)

                if not correct_odts:
                    open_studies.pop(ostudy)
                else:
                    open_studies[ostudy] = correct_odts

        return future_studies, done_studies, open_studies

    def get_next_study(self, studycat, meetings, smode=None, ign_nodes=None):
        """
        Returns the next free or unfinished study. The result is depended from
        study category and study allocation mode. If an unfinished study exist,
        this method always return this (except it is in future).
        studycat = the study category int; see tmoglob.study_categories
        meetings = instance of class Meetings()
        smode = the study allocation mode. If None, it is taken from student.
        ign_nodes = see method self.get_dts2studies()
        """
        smode = smode if smode is not None else self.smode
        if smode == 1:
            return 0  # it means "no study"!

        # use the prioritized study if possible
        astudies = tmoglob.study_ranges[studycat] - self.lstudies
        if self.nstudy is not None and self.nstudy in astudies:
            return self.nstudy

        # collect and set classified studies
        fstudies, dstudies, ostudies = self.get_split_studies(meetings,
            ign_nodes) # return 3 dicts!

        # check open studies and returns the oldest open study, that is
        # allowed, not locked, and not set alredeay in future.
        if ostudies:
            for ostudy, odts in sorted(ostudies.items(),
                 key=lambda i:max(i[1])):
                if ostudy in astudies and ostudy not in fstudies:
                    return ostudy

        # transform all student studies to a dict that holds studies
        # per level (level = number of dates per study)
        studies2levels = {}
        for study in tmoglob.studies:
            number = len(dstudies.get(study, []))
            number += len(ostudies.get(study, []))
            number += len(fstudies.get(study, []))
            for i in range(number):
                studies = studies2levels.setdefault(i, set())
                studies.add(study)

        # find next studies (from the next free level)
        for level in sorted(studies2levels):
            nstudies = astudies - studies2levels[level]
            if nstudies:
                break
        else:
            nstudies = astudies

        # return the next study
        if nstudies:
            if smode == 2:
                return sorted(nstudies)[0]
            elif smode == 3:
                return random.choice(tuple(nstudies))

        return 0  # it means "no study"!

    def get_absence(self, dt):
        """
        Returns a list like [dt_start, dt_end, comment] if student is absent
        at the given datetime.datetime() object. Otherwise None is returned.
        """
        if not self.absences:
            return
        for dtrange, comment in self.absences.items():
            start, end = dtrange
            if start <= dt <= end:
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
            if today and end.date() < today:
                continue
            date1 = tmoglob.uts(start, tmoglob.date_form_std)
            date2 = tmoglob.uts(end, tmoglob.date_form_std)
            if date1 == date2:
                dates.append(date1)
            else:
                dates.append("{} {} {}".format(date1, tmoglob.sym_arrow_right,
                    date2))
        return ", ".join(dates)

    #=========================================================================#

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

    #=========================================================================#

    def lock_study(self, study, state=True):
        """
        Locking a study for assigning
        study = the study number
        state = if True, lock the study otherwise do unlock
        """
        if state:
            self.lstudies.add(study)
            if study == self.nstudy:
                self.nstudy = None  # clear prioritized study, too!
        else:
            self.lstudies.discard(study)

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

    #=========================================================================#

    def has(self, student_or_name):
        """Checks the existence of student or student name"""
        if isinstance(student_or_name, Student):
            return student_or_name.get_id() in self.students
        else:
            return student_or_name in self.students

    def set(self, student):
        """Set a student"""
        self.students[student.get_id()] = student

    def delete(self, student):
        """Delete a student"""
        del self.students[student.get_id()]

    def reset_all(self):
        """
        Reset and update (synchronize) the student dictionary object
        from all contained students.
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
        node = instance or inheritance of class tmodata.BaseNode
        default = if doesn't exist id return the value of default
        """
        return self.students.get(node.name, default)

    def update(self, students):
        """
        Update students with other students (instance of class tmodata.Students
        or any iterable with students); existing ones will be overwritten
        """
        if isinstance(students, Students):
            self.students.update(students)
        else:
            for student in students:
                self.set(student)

    def filter(self, filter=lambda x:True):
        """
        Return a new instance of Students that hold filterd students.
        filter = filter function that takes a student as argument
        """
        filter_students = Students()
        for student in self:
            if filter(student):
                filter_students.set(student)
        return filter_students

    #=========================================================================#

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

    #=========================================================================#

    def get_abbreviations(self, student, familyname=None, incl_student=False):
        """
        Returns a list of current abbreviations in reference to the familyname
        (empty abbreviations are excluded).
        student = instance of class tmodata.Student
        familyname = defines the familyname; default is from given student
        incl_student = if True the abbreviation of the given student is also
                       included. Default is False.
        """
        if familyname is None:
            familyname = student.name[0]
        return [s.afname for s in self if s.afname and (incl_student or
            s != student) and s.name[0] == familyname]

#=============================================================================#
#=============================================================================#

class BaseNode(BaseData):
    def __init__(self, title="", name=("", ""), scheme="", comment="",
         length=""):
        """
        This class holds basic methods for higher level node classes in
        this modul. It inherits from class BaseData and is only usable with
        higher classes and not alone!

        title = the title of the node
        name = tuple of students familyname and firstname
        scheme = the node scheme
        comment = the node comment
        length = see method BaseNode.reset_length() for details
        """
        self.title = title
        self.name = name
        self.scheme = scheme
        self.comment = comment
        self.reset_length(length)

        self.gap = 0  # the gap to the next assignment (in minutes)
        self.typ = 0  # 0 means unspecific; see tmoglob.alloc_types
        self.pos = 0  # the position of itself in children
        self.parent = None  # the parent object
        self.children = []  # a list of child objects
        self.notified = []  # buffer, that holds notify 'datetimes'
        self.assistants = set()  # set of (familyname, firstname) tuples

    def __iter__(self):
        """Initialize iteration on the object itself"""
        return self.iter_all()

    #=========================================================================#

    def iter_all(self):
        """Iterate through all children and sub children from this object"""
        for child in self.children:
            yield child
            for subchild in child.iter_all():
                yield subchild

    def iter_all2(self, index=tuple()):
        """
        Iterate through all children and sub children from this object,
        yielding a tuple like (level, pos, node).
        index = the start index; is normally an empty tuple
        """
        for child in self.children:
            updindex = index+(child.pos,)
            yield updindex, child
            for subindex, subchild in child.iter_all2(updindex):
                yield subindex, subchild

    def iter_children(self):
        """Iterate through all children from this object"""
        for child in self.children:
            yield child

    #=========================================================================#

    def clear(self):
        """Clear all student dependent attributes"""
        self.name = ("", "")
        self.notified = []
        self.assistants = set()

    def add_child(self, child, pos=None):
        """
        Add a child to this object. It sets simultaneously itself as the
        childs parent.
        child = any object that inherited from BaseNode()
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
        child = any object that inherited from BaseNode()
        """
        self.children.remove(child)
        self.reset_children_pos(child.pos)

    def reset_children_pos(self, start=0):
        """Reset the child position attribute for all children"""
        for pos, child in enumerate(self.children[start:]):
            child.pos = start+pos

    def remove_assistant(self, assistant):
        """Removes the given assistant from the assistants"""
        self.assistants.discard(assistant)

    def reset_length(self, str_or_int=0):
        """
        Set/reset the assignment length as a tuple like (minutes, lstring).
        str_or_int = can be a length string or a number of minutes as integer.
                     Is the value a pure number the lstring is set as empty!
        """
        try:
            self.length = (int(str_or_int or 0), "")
        except ValueError:
            minutes = tmoglob.get_minutes2str(str_or_int)
            self.length = (minutes, str_or_int)

    #=========================================================================#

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
            # special MNode attributes =>
            (r"n_mdt_iso", str(dt.isoformat())),
            (r"n_mdt_str", tmoglob.uts(dt, tmoglob.dt_form_meeting)),
            (r"n_mdate_str", tmoglob.uts(dt, tmoglob.date_form_std)),
            (r"n_mtime_str", tmoglob.uts(dt, tmoglob.time_form_std)),
            (r"n_mweekday", self.get_dt_weekday_str()),
            (r"n_mshortweekday", self.get_dt_weekday_str_short()),
            (r"n_mweekdaynum", str(dt.weekday())),
            (r"n_mweek_of_month", str(week_of_month(dt))),
            (r"n_mtyp", str(self.get_mtyp())),
            (r"n_mtyp_str", self.get_mtyp_str()),
            (r"n_mblock", self.get_block_str()),
            # general Node attributes =>
            (r"n_dt_iso", str(exact_dt.isoformat())),
            (r"n_dt_str", tmoglob.uts(exact_dt, tmoglob.dt_form_meeting)),
            (r"n_date_str", tmoglob.uts(exact_dt, tmoglob.date_form_std)),
            (r"n_time_str", tmoglob.uts(exact_dt, tmoglob.time_form_std)),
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
            (r"n_name", self.get_name_str()),
            (r"n_name_trimmed", self.get_name_str_trimmed()),
            (r"n_familyname", self.name[0]),
            (r"n_firstname", self.name[1]),
            (r"n_firstname_abbr", self.get_student().afname),
            (r"n_assistants", self.get_assistants_str()),
            (r"n_assistants_trimmed", self.get_assistants_str_trimmed()),
            (r"n_scheme", self.scheme),
            (r"n_comment", self.comment),
            (r"n_notified", self.is_notified_str()),
            (r"n_notified_iso", self.is_notified_isostr()),
            # special JNode attributes =>
            (r"n_study", str(isjnode and self.study or 0)),
            (r"n_study_str", isjnode and self.get_study_str() or ""),
            (r"n_sdone", str(isjnode and int(self.sdone) or 0)),
            (r"n_edone", str(isjnode and int(self.edone) or 0)),
            ]

        if as_dict:
            return OrderedDict(unique_attr)
        return unique_attr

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
        maxpos = len(self.parent.children)-1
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
            return self.pos+2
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
        top = self
        if self.parent:
            top = self.get_top()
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
        return tmoglob.meeting_types.get(mtyp, mtyp or _("No type"))

    def get_block(self):
        """Grabs the blocking reason from the top level node and returns it"""
        top = self
        if self.parent:
            top = self.get_top()
        try:
            return top.block
        except AttributeError:
            return

    def get_block_str(self):
        """
        Grabs the blocking reason as string from the top level node and
        returns it.
        """
        return self.get_block() or ""

    def get_dt(self, to_fwd=False):
        """
        Grabs dt object from the top level node and returns it
        to_fwd = if True, returns dt reduced to the first weekday
        """
        top = self
        if self.parent:
            top = self.get_top()
        try:
            if to_fwd:
                return top.dt - datetime.timedelta(top.dt.weekday())
            return top.dt
        except AttributeError:
            return tmoglob.min_out_date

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
                    # the check above is done with pure python id, because
                    # it is sufficient for this case and much faster!
                    break
                elif node.parent and isinstance(node.parent, JNode):
                    continue  # ignore 'classroom nodes'
                minutes += (node.length[0] + node.gap)
        return top.get_dt() + datetime.timedelta(minutes=minutes)

    def get_wx_dt(self, to_fwd=False):
        """
        Returns dt as wx.DateTime object.
        to_fwd = see self.get_dt()
        """
        return tmoglob.conv_pydt2wxdt(self.get_dt(to_fwd))

    def get_exact_wx_dt(self):
        """Returns exact dt as wx.DateTime object"""
        return tmoglob.conv_pydt2wxdt(self.get_exact_dt())

    def get_dt_str(self, form, to_fwd=False):
        """
        Returns dt as string formed with given format.
        to_fwd = see self.get_dt()"""
        return tmoglob.uts(self.get_dt(to_fwd), form)

    def get_exact_dt_str(self, form):
        """Returns the exact dt as string formed with given format"""
        return tmoglob.uts(self.get_exact_dt(), form)

    def get_dt_weekday(self):
        """Returns the weekday as a number starting from zero"""
        return self.get_dt().weekday()

    def get_exact_dt_weekday(self):
        """Returns the exact weekday as a number starting from zero"""
        return self.get_exact_dt().weekday()

    def get_dt_weekday_str(self):
        """Returns the weekday as complete dayname"""
        return tmoglob.daynames[self.get_dt().weekday()]

    def get_exact_dt_weekday_str(self):
        """Returns the exact weekday as complete dayname"""
        return tmoglob.daynames[self.get_exact_dt().weekday()]

    def get_dt_weekday_str_short(self):
        """Returns the weekday as shorten dayname"""
        return tmoglob.dayabbr[self.get_dt().weekday()]

    def get_exact_dt_weekday_str_short(self):
        """Returns the exact weekday as shorten dayname"""
        return tmoglob.dayabbr[self.get_exact_dt().weekday()]

    def get_minutes_str(self):
        """Returns the length minute value as string (+ gap, if exist)"""
        minute_str = ""
        if self.length[0]:
            minute_str += str(self.length[0])
        if self.gap:
            minute_str += ("+" + str(self.gap))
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
        elif isinstance(self.typ, int):
            return tmoglob.alloc_types[self.typ]
        else:
            return self.typ

    def get_name_str_trimmed(self):
        """
        Returns the familyname with a trimmed firstname (when exist); single
        parts are separated with one space
        """
        return self.get_student().get_name_str_trimmed()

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
        hide_title = is_mnode and tmoglob.opt["display/hideMtgTitle"]
        t_mode = t_mode or int(tmoglob.opt["display/show_exact_time"])

        title = []
        if is_mnode:
            if dt_mode == 1:
                title.append(self.get_dt_str(tmoglob.dt_form_meeting))
            elif t_mode == 1:
                title.append(tmoglob.uts(self.get_exact_dt(),
                    tmoglob.time_form_hm))
            title.append(self.get_mtyp_str())

        elif t_mode == 1:
            title.append(tmoglob.uts(self.get_exact_dt(),
                tmoglob.time_form_hm))

        if self.title and not hide_title:
            if is_mnode and title:
                title.append("-")
            title.append(self.title)
            lstring = self.length[1]
            if lstring:
                title.append("({})".format(lstring))
        return " ".join(title)

    def get_assistants_str(self):
        """Returns the assistant names separated with semicolons"""
        if not self.assistants:
            return ""
        return "; ".join(tmoglob.joinname(a) for a in sorted(self.assistants))

    def get_assistants_str_trimmed(self):
        """Returns the assistant trimmed names separated with semicolons"""
        if not self.assistants:
            return ""
        return "; ".join(a.get_name_str_trimmed()
            for a in self.get_assistant_students())

    def get_assistants_str_list(self):
        """Returns a list of assistant names"""
        if not self.assistants:
            return []
        return [tmoglob.joinname(a) for a in sorted(self.assistants)]

    def get_snapshot(self, extended=False):
        """Returns a pretty printed snapshot of the object itself"""
        def shorten(s, maxlen=40):
            return hhPath.trimname(s, maxlen, side="C").replace("\n", " ")

        def iter_object(parent, level=1):
            indent = (level*2) * " "
            lines = ["{}{} {}".format(indent, tmoglob.sym_bullet,
                shorten(parent.title, 70))]
            if extended:
                lines.append("{}  SCHEME: '{}'   LENGTH: '{}'".format(indent,
                    shorten(parent.scheme), parent.length[1]))
            if parent.children:
                for child in parent.children:
                    lines.extend(iter_object(child, level=level+1))
            return lines

        return "\n".join(iter_object(self))

    def get_gui_img(self, getter=tmoimg.num, is_assistent=False):
        """
        Returns the correct image for a gui control.
        getter = the getter of the modul 'tmoimg' to control the type of the
                 returned image. Default is 'tmoimg.num'
        """
        mnemonic = ""
        if self.get_block():
            mnemonic += "-block"
        if is_assistent:
            mnemonic += "-link"

        if isinstance(self, MNode):
            return tmoimg.num(r"mnode"+mnemonic)
        elif isinstance(self, FNode):
            return tmoimg.num(r"node"+mnemonic)
        elif self.children:
            return tmoimg.num(r"jnode-std"+mnemonic)
        elif isinstance(self.parent, JNode):
            if self.pos == 0:
                return tmoimg.num(r"jnode-room2"+mnemonic)
            return tmoimg.num(r"jnode-room3"+mnemonic)
        return tmoimg.num(r"jnode-std"+mnemonic)

    def get_textcolor(self):
        """Returns the text color for gui lists, depended on the node state"""
        if self.get_block():
            return tmoglob.color_blocked
        elif self.is_dt_in_future():
            return tmoglob.color_future
        elif not max(self.name):
            return tmoglob.color_nodata
        elif isinstance(self, JNode) and self.study and not self.sdone:
            return tmoglob.color_study_undone

        return tmoglob.color_default

    #=========================================================================#

    def get_as_combi(self, deepcopy=False, students=None):
        """
        Get this node as a combi node-student object.
        deepcopy = if True build a deepcopy of it inside the Combi object
        students = see function tmodata.get_student2node()
        """
        student = get_student2node(self, students)
        return Combi(student, self, deepcopy)

    def get_student(self, students=None):
        """
        Get the referenced student to this node.
        students = see function tmodata.get_student2node()
        """
        return get_student2node(self, students)

    def get_assistant_students(self, students=None):
        """
        Get the referenced students to the node assistants.
        students = see function tmodata.get_student2node()
        """
        if not self.assistants:
            return []
        return [get_student2node(a, students) for a in sorted(self.assistants)]

    #=========================================================================#

    def is_empty(self):
        """
        Checks whether object is empty; returns True if node has no name and
        assistants.
        """
        return (not (self.name[0] or self.name[1]) and not self.assistants)

    def is_equal_structure(self, node, ign_duplicates=False):
        """
        Checks whether object structure is equal to the structure of the
        given node.
        ign_duplicates = if True, ignore duplicates for checking
        """
        checker = lambda n:n.get_room() == 1 if ign_duplicates else True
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
        return (dt > datetime.datetime.today())

    def is_dt_in_past(self, tolerance=None):
        """
        Checks whether dt is in past
        tolerance = tolerance in days (positiv or negativ)
        """
        dt = self.get_dt()
        if tolerance:
            dt -= datetime.timedelta(tolerance)
        return (dt < datetime.datetime.today())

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

    def is_notified_str(self, form=tmoglob.date_form_std):
        """
        Returns a notify dates string with given format, if node's notification
        is mailed, else an empty string.
        """
        if self.notified:
            return "; ".join(tmoglob.uts(dt, form) for dt in self.notified)
        return ""

    def is_notified_isostr(self):
        """
        Returns a notify dates string in ISO 8601 format, if node's
        notification is mailed, else an empty string.
        """
        if self.notified:
            return "; ".join(str(dt.isoformat()) for dt in self.notified)
        return ""

class FNode(BaseNode):
    def __init__(self, *args, **kwargs):
        """
        Represent a Folder Node.
        *args = see class BaseNode
        **kwargs = see class BaseNode
        """
        super().__init__(*args, **kwargs)

class JNode(BaseNode):
    def __init__(self, *args, **kwargs):
        """
        Represent a Job node.
        *args = see class BaseNode
        **kwargs = see class BaseNode
        """
        super().__init__(*args, **kwargs)

        self.study = 0  # the study number; int
        self.sdone = False
        self.edone = False

    #=========================================================================#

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

    def clear(self):
        """Clear all student dependent attributes"""
        super().clear()  # call BaseNode.clear, too!
        self.study = 0
        self.sdone = False
        self.edone = False

    def get_study_str(self, with_num=False):
        """Returns the study name"""
        return tmoglob.get_study_str(self.study, with_num)

    #=========================================================================#

    def is_sdone_str(self):
        """Returns 'Yes' if node's study is done, else an empty string"""
        return _("Yes") if self.sdone else ""

    def is_sdone_checkmark(self):
        """Returns are checked box if node's study is done, else an empty box"""
        return tmoglob.sym_box_checked if self.sdone else tmoglob.sym_box

    def is_edone_str(self):
        """Returns 'Yes' if node's exercise is done, else an empty string"""
        return _("Yes") if self.edone else ""

    def is_edone_checkmark(self):
        """
        Returns are checked box if node's exercise is done, else an
        empty box
        """
        return tmoglob.sym_box_checked if self.edone else tmoglob.sym_box

    def is_study_open(self, meetings):
        """
        Returns True if job node's study is open, means at last assignment it
        were not finished.
        nodes = instance of class Meetings()
        """
        if not self.name or not self.study:
            return False

        dt, last_node = self.get_dt(), None
        nodes2name = meetings.get_nodes2name(self.name)
        for node in nodes2name:
            if node.study == self.study:
                node_dt = node.get_dt()
                if node_dt < dt:
                    if not last_node or node_dt > last_node[1]:
                        last_node = (node, node_dt)

        return (last_node and not last_node[0].sdone)

    def is_study_open_str(self, nodes):
        """
        Returns 'Yes' if node's study is open, else an empty string.
        nodes = instance of class Meetings()
        """
        return _("Yes") if self.is_study_open(nodes) else ""

class MNode(BaseNode):
    def __init__(self, dt=None, *args, **kwargs):
        """
        Represent a Meeting node
        dt = a datetime.datetime object
        *args = see class BaseNode
        **kwargs = see class BaseNode
        """
        super().__init__(*args, **kwargs)

        self.dt = dt or tmoglob.min_out_date
        self.mtyp = 0  # 0 means unspecific; see tmoglob.meeting_types
        self.block = None  # None or a string defining the blocking reason

    #=========================================================================#

    def get_id(self):
        """
        Return the id for this object; a datetime.datetime object
        """
        return self.dt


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

        # set and initialize special quick access buffers
        self.__reset_quick_access = set()  # collect buffer changes for reset
        self.reset_all()

    def __iter__(self):
        return iter(self.meetings.values())

    def __len__(self):
        return len(self.meetings)

    #=========================================================================#

    def has(self, meeting_or_dt):
        """
        Returns True if meeting is in meetings.
        meeting = instance of class MNode() or datetime.datetime
        """
        if isinstance(meeting_or_dt, MNode):
            return meeting_or_dt.get_id() in self.meetings
        else:
            return meeting_or_dt in self.meetings

    def set(self, meeting):
        """
        Set meeting to meetings. Overwrite existing one.
        meeting = instance of class MNode()
        """
        self.meetings[meeting.get_id()] = meeting
        self.__reset_quick_access.update((0, 1, 2))

    def delete(self, meeting):
        """
        Delete meeting from meetings. MNode must exist, else an error
        will raised.
        meeting = instance of class MNode()
        """
        del self.meetings[meeting.get_id()]
        self.__reset_quick_access.update((1, 2))

    def update(self, newmeeting, check_equality=False):
        """
        Update a meeting with the given new meeting. If the meeting doesn't
        exist set it new. The updating process affects only title, scheme,
        length and gap values and adds new child nodes.
        newmeeting = instance of class MNode()
        check_equality = if True, checks the equality of existing and new
                         structure. Update and return True if they are equal.
                         Otherwise updating is cancelled and return False.
        """
        existmeeting = self.meetings.get(newmeeting.dt)
        if existmeeting is None:
            self.set(newmeeting)  # if there is no existing, set it directly
            return True

        # check equality of existing and new structure
        if check_equality:
            if existmeeting.mtyp != newmeeting.mtyp:
                return False
            elif not existmeeting.is_equal_structure(newmeeting, True):
                return False

        # update meeting type
        if newmeeting.mtyp:
            existmeeting.mtyp = newmeeting.mtyp

        # do updating; only title, scheme, length and gap values, that
        # exist in both meetings at same position. New child nodes are added
        # as well.
        def do_update(edata, ndata):
            for i, nnode in enumerate(ndata.children):
                try:
                    enode = edata.children[i]
                    if not isinstance(nnode, type(enode)):
                        # todo: handle different structure better!
                        continue
                    enode.title = nnode.title
                    enode.scheme = nnode.scheme
                    enode.length = nnode.length
                    enode.gap = nnode.gap
                    # update duplicate nodes, too!
                    if isinstance(enode, JNode) and enode.children:
                        for dnode in enode.children:
                            dnode.title = nnode.title
                            dnode.scheme = nnode.scheme
                            dnode.length = nnode.length
                            dnode.gap = nnode.gap
                    do_update(enode, nnode)  # go one level deeper
                except IndexError:
                    edata.add_child(nnode)  # add new nodes

        existmeeting.title = newmeeting.title
        existmeeting.scheme = newmeeting.scheme
        existmeeting.length = newmeeting.length
        existmeeting.gap = newmeeting.gap
        do_update(existmeeting, newmeeting)
        self.__reset_quick_access.update((0, 1, 2))
        return True

    def sorted(self, subnodes=False):
        """
        Returns a sorted list of all meetings.
        subnodes = if True, returns all subnodes of meetings, too
        """
        nodes = sorted(self.meetings.values())
        if subnodes:
            allnodes = []
            for meeting in nodes:
                allnodes.append(meeting)
                for node in meeting:
                    allnodes.append(node)
            return allnodes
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
                        days=year*365, minutes=minute)
                    testmeetings.append(newm)
        self.meetings = dict((m.get_id(), m) for m in testmeetings)

    def reset_all(self, *reset_quick_access):
        """
        Reset itself together with the quick access buffers. It is always
        important if meeting id's or certain child attributes became changed.
        reset_quick_access = buffer ids, that should be reset
        """
        # adder
        def add(buf, key, value):
            if key not in buf:
                buf[key] = []
            buf[key].append(value)

        # check given attributes
        if not reset_quick_access:
            reset_quick_access = (0, 1, 2)  # reset all

        # update reset buffer
        self.__reset_quick_access.update(reset_quick_access)

        # reset meetings to ids; actuality-id = 0
        if 0 in self.__reset_quick_access:
            self.meetings = dict((m.get_id(), m) for m in self)

        # sort it for next buffer building
        sorted_meetings = self.sorted()

        # reset quick access buffers nodes to names; actuality-id = 1
        if 1 in self.__reset_quick_access:
            self.__nodes2names = {}
            for meeting in sorted_meetings:
                add(self.__nodes2names, meeting.name, meeting)
                for node in meeting:
                    add(self.__nodes2names, node.name, node)

        # reset quick access buffers nodes to assistants; actuality-id = 2
        if 2 in self.__reset_quick_access:
            self.__nodes2assistants = {}
            for meeting in sorted_meetings:
                for assistant in meeting.assistants:
                    add(self.__nodes2assistants, assistant, meeting)
                for node in meeting:
                    for assistant in node.assistants:
                        add(self.__nodes2assistants, assistant, node)

        self.__reset_quick_access = set()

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
        meeting = tmoglob.p.meetings.get(idn)
        for nindex, node in meeting.iter_all2():
            if nindex == index:
                return node
        return default

    def get2year(self, year, scope_extension=0):
        """
        Returns  a list of all meetings from the given year. They are
        sorted to dt.
        year = the year (string or int)
        scope_extension = number of days that extend the both scope directions
        """
        mind, maxd = get_min_max_dt2year(int(year), scope_extension)
        return sorted([m for m in self.meetings.values()
            if mind <= m.dt <= maxd])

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
        if self.__reset_quick_access or not self.__nodes2names:
            self.reset_all(1)
        return self.__nodes2names.get(name, [])

    def get_nodes2names(self):
        """Returns a dict like {name:nodes, ..}"""
        if self.__reset_quick_access or not self.__nodes2names:
            self.reset_all(1)
        return self.__nodes2names

    def get_nodes2assistant(self, name):
        """
        Return a list of all nodes to the given name assigned as assistant.
        name = student name
        """
        if self.__reset_quick_access or not self.__nodes2assistants:
            self.reset_all(2)
        return self.__nodes2assistants.get(name, [])

    def get_nodes2assistants(self):
        """Returns a dict like {name:nodes, ..}"""
        if self.__reset_quick_access or not self.__nodes2assistants:
            self.reset_all(2)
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
            if (not max_dt or meeting.dt <= max_dt) and \
                 (not min_dt or meeting.dt >= min_dt):
                nodes.append(meeting)
                if not only_meetings:
                    for node in meeting:
                        nodes.append(node)
        return nodes

    def get_nodes2common_allocations(self, name1, name2, and_reverse=False):
        """
        Return a list of all nodes to a common allocation of given student
        with given assistant.
        name1 = student name
        name2 = the name of the student's assistant
        and_reverse = if True, returns also common allocations, if name1 and
                      name2 would be reversed
        """
        nodes = [n for n in self.get_nodes2name(name1)
            if name2 in n.assistants]
        if and_reverse:
            nodes.extend(n for n in self.get_nodes2assistant(name1)
                if name2 == n.name and n not in nodes)
            return sorted(nodes, key=lambda n:n.get_dt()) # sort new!
        return nodes

    def get_nodes2studies(self, name, at_same_dt=False):
        """
        Return a dict like {study:[nodes], ...}.
        name = student name (name and firstname)
        at_same_dt = if True, collect also nodes at same meeting with same
                       study. Else take only the first node of these.
        """
        # collect nodes from one student
        nodes2name = self.get_nodes2name(name)
        checker = set()  # checks studies at same datetime
        studies = {}

        # get used studies and save they in a dict {study:[nodes]}
        for node in nodes2name:
            if isinstance(node, JNode):
                same_date_check = (node.get_dt(), node.study)
                if at_same_dt or same_date_check not in checker:
                    checker.add(same_date_check)
                    nodes = studies.setdefault(node.study, [])
                    nodes.append(node)
        del checker
        return studies

    def search_nodes(self, dic, cmp_func=(lambda val, pat:val==pat)):
        """
        Search nodes to specified search pattern dictionary, and returns the
        founded nodes.
        dic = search pattern dict like {attr_name:pattern, ...}
        cmp_func = the compare function; it takes the value and the pattern
        """
        nodes = []
        for node in self.sorted(True):
            for attr_name in dic:
                value = getattr(node, attr_name, None)
                if not cmp_func(value, dic[attr_name]):
                    break
            else:
                nodes.append(node)
        return nodes

    def filter_nodes(self, filter=lambda x:True):
        """
        Return a list of filtered nodes.
        filter = filter function that takes a node as argument
        """
        return [node for node in self.sorted(True) if filter(node)]

    def swap(self, node1, node2, attributes=["name"]):
        """
        Swaps the given attributes of node 1 with node 2, if possible.
        node1 = instance or inheritance of class tmodata.BaseNode
        node2 = instance or inheritance of class tmodata.BaseNode
        attributes = a list of attributes that should be swaped
        """
        for attr in attributes:
            if hasattr(node1, attr) and hasattr(node2, attr):
                node1value = getattr(node1, attr)
                node2value = getattr(node2, attr)
                setattr(node1, attr, node2value)
                setattr(node2, attr, node1value)
        self.__reset_quick_access.update((0, 1, 2))

    def change_name(self, oldname, newname):
        """
        Change the name (student and assistants) in all nodes.
        oldname = tuple of old familyname and firstname
        newname = tuple of new familyname and firstname
        """
        for node in self.sorted(True):
            if node.name == oldname:
                node.name = newname
            for i, assistant in enumerate(node.assistants):
                if assistant == oldname:
                    node.assistants.remove(oldname)
                    node.assistants.add(newname)
        self.__reset_quick_access.update((1, 2))

#=============================================================================#

class AllocationAgent:
    def __init__(self, student, node):
        """
        Represent an allocation agent, that interact between Student to Node
        allocations.
        student = instance of class tmodata.Student
        node = instance or inheritance of class tmodata.BaseNode. If it is
                None, an empty tmodata.BaseNode will be created and set
                automatically.
        """
        self.s = student
        self.n = node or BaseNode()

        self.common_alloc = 0
        self.last_alloc = self.n.get_dt()
        self.estimated_next_alloc = tmoglob.min_date
        self.last_common_alloc = tmoglob.min_out_date

    #=========================================================================#

    def detect_estimated_next_alloc(self, student_num):
        """
        Detect and set the estimate next allocation.
        student_num = number of students for calculation the next allocation
        """
        prio = self.s.get_prio_abs()
        add_a = datetime.timedelta(7*student_num) # calc one assignm. per week
        if prio != 100:
            # simple algorithm for priority calculation
            add_a = add_a * ((100+7*student_num) / (prio+7*student_num))
        self.estimated_next_alloc = self.last_alloc + add_a

    def detect_common_alloc(self, name, meetings):
        """
        Detect and set the number of common allocations and the last common
        allocation (name to assistant and reversed).
        name = the name of the other student
        meetings = instance of class Meetings
        """
        self.last_common_alloc = tmoglob.min_out_date
        nodes = meetings.get_nodes2common_allocations(name, self.s.name, True)
        self.common_alloc = len(nodes)
        if nodes:
            self.last_common_alloc = nodes[-1].get_dt()  # the last one

    #=========================================================================#

    def get_dist2last_alloc(self):
        """
        Returns distance from today to the last allocation; positive, if
        last allocation is in past, else negative.
        """
        if self.last_alloc:
            return datetime.datetime.today() - self.last_alloc

    def get_dist2last_alloc_str(self):
        """Same as get_dist2last_alloc(), but returns it as string"""
        if self.last_alloc >= tmoglob.min_date:
            return ("%i " % -self.get_dist2last_alloc().days) + _("days")
        return _("Overdue")

    def get_estimated_next_alloc(self):
        """Returns the estimated datetime of the next allocation"""
        return self.estimated_next_alloc

    def get_estimated_next_alloc_str(self):
        """Returns the estimated datetime of the next allocation as string"""
        if self.estimated_next_alloc >= tmoglob.min_date:
            if self.estimated_next_alloc < datetime.datetime.today():
                return _("Overdue")
            return tmoglob.uts(self.estimated_next_alloc, tmoglob.date_form_std)
        return ""

    def get_last_common_alloc_str(self):
        """Returns the last common allocation as datetime as string"""
        if self.last_common_alloc >= tmoglob.min_date:
            return tmoglob.uts(self.last_common_alloc, tmoglob.date_form_std)
        return ""


class Combi:
    def __init__(self, student, node, deepcopy=False):
        """
        Combines a node and a student object in one single object.
        student = instance of class tmodata.Student
        node = instance or inheritance of class tmodata.BaseNode
        deepcopy = if True, make a deepcopy from node and student object while
                   building the combi object. If False, it offers access to the
                   original node and student object. In this case modifications
                   become apply.

        You can access specific attributes directly with self.n and self.s
        respectively Node and Student.
        """
        if deepcopy:
            self.s = student.get_deepcopy()
            self.n = node.get_deepcopy()
        else:
            self.s = student
            self.n = node

    def get_unique_attr(self, as_dict=False):
        """
        Return a list of tuples like [(unique attr name, value), ..] in
        dependence to this Combi-object.
        as_dict = if True, returns it as a ordered dict
        """
        unique_attr = []

        # add node unique attributes
        unique_attr.extend(self.n.get_unique_attr())

        # add student unique attributes
        unique_attr.extend(self.s.get_unique_attr())

        if as_dict:
            return OrderedDict(unique_attr)
        return unique_attr


class Categories:
    def __init__(self):
        """
        Categories stores student groups, assignment types and relations id's
        """

        self.sgroups = {}  # {student group:state, ..}   (key is int or string)
        self.atypes = {}  # {assignment typ:state, ..}   (key is int or string)

        # relations between the node relation id and the assignment type
        # {node relation id: assignment typ,..}                  (key is tuple)
        self.atype_rel = {}

        # relations between the assignment typ and the study category
        # {assignment typ: study category,..}            (key is int or string)
        self.studycat_rel = {}

        self.__setstate__(self.__dict__)  # initialize defaults

    #=========================================================================#

    def __setstate__(self, state):
        """Update groups and types with defaults upon unpickling"""
        for attr, default in (("sgroups", tmoglob.student_groups),
             ("atypes", tmoglob.alloc_types)):
            for i in default:
                if i not in state[attr]:
                    state[attr][i] = True
        self.__dict__ = state

    #=========================================================================#

    def get_active_sgroups(self):
        """Return a set of current active student groups"""
        return set(g for g,v in self.sgroups.items() if v)

    def get_active_atypes(self):
        """Return a set of current active assignment types"""
        return set(t for t,v in self.atypes.items() if v)

    def get_studycat2atypes(self, atypes=None):
        """
        Return a dictionary that holds the correlation between study categories
        linked to assignment types.
        atypes = if None, self.atypes is used
        """
        if atypes is None:
            atypes = self.atypes
        return dict((t, self.studycat_rel.get(t, 0)) for t in atypes)

    def set_studycat2atypes(self, studycat2atypes):
        """
        Set the given dictionary of {assignment type:study category} into
        the relation buffer.
        """
        for atype, studycat in studycat2atypes.items():
            if atype in self.atypes:
                if not studycat:
                    self.studycat_rel.pop(atype, None)  # holds the buffer clean!
                else:
                    self.studycat_rel[atype] = studycat


class MModels:
    def __init__(self):
        """This class stores meeting models"""

        self.models = {} # like {model typ: meeting, ..}

    #=========================================================================#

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
            for i, assistant in enumerate(node.assistants):
                if assistant == oldname:
                    node.assistants.remove(oldname)
                    node.assistants.add(newname)


#=============================================================================#
#=============================================================================#
# Defining a very restricted pickle.Unpickler. It avoids the security risk in
# the case of potential maleficent code that can exist at default unpickling.

# A set of allowed objects as tuples like (module, class/function name)
# Be very careful with what you allow to be unpickled, because of security!!!
allowed = set([
    '__main__',
    'tmodata',
    ('__builtin__', 'object'),
    ('__builtin__', 'set'),
    ('collections', 'OrderedDict'),
    ('copy_reg', '_reconstructor'),
    ('datetime', 'datetime'),
    ])

class RestrictedUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        """Overrides the default for controlling what specifically are loaded"""
        if module in allowed or (module, name) in allowed:
            return super().find_class(module, name)
        raise pickle.UnpicklingError(  # forbid all other
            "global '%s.%s' is forbidden" % (module, name))


def restricted_load(stream):
    """Like pickle.load, but restricted to specific objects"""
    return RestrictedUnpickler(stream).load()

def restricted_loads(s):
    """Like pickle.loads, but restricted to specific objects"""
    return RestrictedUnpickler(io.BytesIO(s)).load()


#=============================================================================#
# 1.0.0  Start version
# 1.1.0  Add Student().male and Student().female attributes
# 1.2.0  Add BaseNode().length, BaseNode().gap and Student().afname
#        attributes and extend the dict values of option 'cur_mimp_tvalues'
#        to 4 values
# 1.3.0  Use py3 and newest pickle protocol. Version info now avaiblable as
#        string info in a separate zfile object.
#        Add Student().absences attribute
# 1.4.0  Remove support of database version < 1.3.0 because of compatibility
#        and security reasons. Separate the attribute 'relations' into the two
#        attributes 'atype_rel' and 'studycat_rel' for a better distinction.
# 1.5.0  Add revision info and rename student attribute 'active' to 'mode'
# 1.6.0  Add Student().nstudy attribute

_data_version = (1, 6, 0)
_revision_tuple = namedtuple("Revision", ["date", "appid", "user"])

class TMOData:
    def __init__(self, fname=None, show_err_msg=False):
        """
        Associate all data objects to one. Allows to save and load all data in
        and from a file.
        fname = the filename path
        show_err_msg = if True, shows an error message dialog when open, read
                       or write processes are failed
        """
        self.show_err_msg = show_err_msg
        self.progress_func = lambda value:None
        self.access_file_templ = ".{}.{}.access"

        self.set_fname(fname)  # initialize the file name
        self.flush()  # set all to defaults

        self.__is_open = False
        self.__is_read = False

    def __reset_initdata(self):
        """Reset initialization data to defaults"""
        self.version = _data_version
        self.revision = _revision_tuple("", "", "")
        self.attributes = {
            r"elem_number": 0,
            r"cur_mimp_tvalues": {},  # like {mtyp:(weekday, time, length)}
            }
        self.properties = {
            r"congregation": "",
            r"description": "",
            r"notes": "",
            r"categories": Categories(),
            }
        self.mmodels = MModels()
        self.nstudy_memory = {}  # temporary buffer; is not saved physical!

    def __reset_data(self):
        """Reset data to defaults"""
        self.students = Students()
        self.meetings = Meetings()

    def __show_err_msg(self, err, title):
        """
        Show's an error message.
        err = the error description
        title = the error caption
        """
        msgdlg = wx.MessageDialog(None, "%s" % err, title, wx.OK|wx.ICON_ERROR)
        msgdlg.ShowModal()

    def __get_project_info(self, mode="PInfo"):
        """Returns a project info message string"""
        meetings = len(self.meetings)
        students = len(self.students)
        sgroups = len(self.properties["categories"].sgroups)
        atypes = len(self.properties["categories"].atypes)
        atype_rel = len(self.properties["categories"].atype_rel)
        mmodels = len(self.mmodels.models)
        msg = ("{}: {} meetings, {} students, {} sgroups, {} atypes, "
            "{} relations, {} mmodels").format(mode, meetings, students,
            sgroups, atypes, atype_rel, mmodels)
        return msg

    def __verify_version_updates(self, data, typ=None):
        """
        Check version at data loading. Do necessary conversions to the newest
        version and return the actualized object.
        data = any object data
        typ = a string that can be used to designate a special type of data
        """
        if self.version < (1, 4, 0):
            if typ == "properties":
                # Separate the attribute 'relations' into the two attributes
                # 'atype_rel' and 'studycat_rel' for a better distinction
                atype_rel = data["categories"].atype_rel = {}
                studycat_rel = data["categories"].studycat_rel = {}
                for key, value in data["categories"].relations.items():
                    if isinstance(key, tuple):
                        atype_rel[key] = value
                    else:
                        studycat_rel[key] = value
                del data["categories"].relations
        if self.version < (1, 5, 0):
            if isinstance(data, Student):
                # Rename student attribute 'active' to 'mode'
                is_active = data.__dict__.pop("active", True)
                if is_active:
                    data.mode = 1  # means mode 'active'
                else:
                    data.mode = 2  # means mode 'passive'
        if self.version < (1, 6, 0):
            if isinstance(data, Student):
                # Add new attribute 'nstudy' for prioritizing the next study
                data.nstudy = None

        return data

    #=========================================================================#

    def open(self):
        """
        Open a tmodata project and read the initialization data if the project
        file already exist; return True if it was successful.
        """
        try:
            if self.fname and zipfile.is_zipfile(self.fname):
                # read initialization data from existing zipfile
                with zipfile.ZipFile(self.fname, "r") as zfile_obj:
                    self.read_initdata(zfile_obj)

            # version checking
            if self.version > _data_version:
                raise ProjectDatabaseError("Database version is newer than "
                    "TMOrganizer version!\nPlease update to the latest "
                    "TMOrganizer version.")

            self.__is_open = True
            return True

        except Exception as err:
            if self.show_err_msg:
                self.__show_err_msg(err, _("Project opening error"))
            else:
                raise err

        return False

    def read(self, funcs=None):
        """
        Load data from file; return True if it was successful. If the object
        is not already opened, open it first.
        funcs = load functions; if is None all become loading
                You can give one or more of the self.read_* functions.
        """
        # check if object is in open state
        if not self.__is_open:
            if not self.open():
                return

        try:
            tstart = time.perf_counter()
            if not self.fname or not zipfile.is_zipfile(self.fname):
                return

            self.__reset_data()

            if not funcs:
                funcs = (self.read_students, self.read_meetings)
            elif not isinstance(funcs, (list, tuple)):
                funcs = (funcs,)

            with zipfile.ZipFile(self.fname, "r") as zfile_obj:
                # read data
                for readfunc in funcs:
                    readfunc(zfile_obj)

            # simple status output
            duration = time.perf_counter() - tstart
            print(self.__get_project_info("Read [{:.3f}s]".format(duration)))

            self.__is_read = True
            return True

        except Exception as err:
            if self.show_err_msg:
                self.__show_err_msg(err, _("Project reading error"))

    def save(self, fname=None):
        """
        Save all data to file; return True if it was successful.
        fname = the filename path; if is None, already set fname will be taken
        """
        try:
            tstart = time.perf_counter()
            if fname is None:
                if self.fname:
                    fname = self.fname
                else:
                    raise FileNotFoundError("No file given")

            # write data
            elem_num = 0
            with zipfile.ZipFile(fname, "w", zipfile.ZIP_DEFLATED) as zfile_obj:
                for writefunc in (self.write_students, self.write_meetings):
                    elem_num += writefunc(zfile_obj)

                # reset version info and element number
                self.version = _data_version
                self.attributes[r"elem_number"] = elem_num

                # write additionally data
                self.write_version(zfile_obj)
                self.write_revision(zfile_obj)
                self.write_attributes(zfile_obj)
                self.write_properties(zfile_obj)
                self.write_mmodels(zfile_obj)

            # simple status output
            duration = time.perf_counter() - tstart
            print(self.__get_project_info("Save [{:.3f}s]".format(duration)))

            return True

        except Exception as err:
            if self.show_err_msg:
                self.__show_err_msg(err, _("Project writing error"))

    def flush(self):
        """Flush all internal buffers to default"""
        self.__reset_initdata()
        self.__reset_data()

    #=========================================================================#

    def list_access_files(self):
        """
        Return a list of all current access files linked to the current tmodata
        project.
        """
        if not self.fname:
            return
        fdir, fbase = os.path.split(self.fname)
        pattern = fdir + os.sep + self.access_file_templ.format(fbase, "*")
        return sorted(glob.glob(pattern))  # sorting to appid; is randomly

    def get_access_info(self, exclude_self=False):
        """
        Return a dict which contains the access info, that having currently
        access to the tmodata project, related to its access file path.
        exclude_self = if True, the access info linked to this instance is
                       excluded
        """
        if not self.fname:
            return
        access = {}
        for path in self.list_access_files():
            if exclude_self and self.access_file.lower() == path.lower():
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    date = f.readline().strip()
                    appid = f.readline().strip()
                    user = f.readline().strip()
                    access[path] = _revision_tuple(date, appid, user)
            except Exception as err:
                print("AccessFileReadError: {}".format(err))  # only logging
        return access

    def lock(self, upd_mode=0, attempts=10, interval=0.1):
        """
        Lock the current tmodata project for the current appid and user. It
        creates the access file.
        upd_mode = 0: Create a new access file
                   1: Create a new access file only if it doesn't exist
                   2: Update id and user only for an existing access file
        """
        if not self.fname:
            return
        elif upd_mode == 1 and os.path.exists(self.access_file):
            return

        # purge existing, obsolete access files
        self.purge(appid_pattern=tmoglob.get_appid())

        # try to write the accessfile with the given number of attempts
        for i in range(attempts):
            try:
                mode = "w"
                if os.path.exists(self.access_file):
                    # on windows, mode 'w' doesn't works with existing
                    # hidden files!
                    mode = "r+"
                elif upd_mode == 2:
                    return

                with open(self.access_file, mode, encoding="utf-8") as f:
                    f.truncate(0)
                    f.write(self.get_new_revision(True))
                win32file.SetFileAttributesW(self.access_file, 2)
                return True
            except Exception as err:
                print("AccessFileWriteError: {}".format(err))  # only logging
                time.sleep(interval)

    def unlock(self):
        """Unlock the current tmodata project (it removes the access file)"""
        if not self.fname:
            return
        tmoglob.remove_path(self.access_file)

    def purge(self, appid_pattern=None, user_pattern=None, exclude_self=True):
        """
        Purge all access files dependent to the given conditions and releated
        to the current tmodata project.
        appid_pattern = glob style pattern for the appid you wish to purge
        user_pattern = glob style pattern for the user you wish to purge
        exclude_self = if True, the access info linked to this instance is
                       excluded
        """
        if not self.fname:
            return
        for path, info in self.get_access_info(exclude_self).items():
            if appid_pattern and fnmatch.fnmatch(info.appid, appid_pattern) or \
                 user_pattern and fnmatch.fnmatch(info.user, user_pattern):
                tmoglob.remove_path(path)

    #=========================================================================#

    def read_object(self, zfile_obj, typ):
        """
        Common zipfile reader.
        zfile_obj = the open zipfile.ZipFile instance
        typ = one of available types => "students" or "meetings"
        """
        pobj = zfile_obj.read(typ)
        pobj_stream = io.BytesIO(pobj)
        subdata = getattr(self, typ)  # for types see self.__reset_data
        while True:
            try:
                verified_pobj = self.__verify_version_updates(
                    restricted_load(pobj_stream), typ)
                subdata.set(verified_pobj)
                self.progress_func(1)
            except EOFError:
                break
        subdata.reset_all()  # set order and create quick access buffers
        pobj_stream.close()

    def read_students(self, zfile_obj):
        """
        Read students from zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        self.read_object(zfile_obj, "students")

    def read_meetings(self, zfile_obj):
        """
        Read meetings from zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        self.read_object(zfile_obj, "meetings")

    def read_initdata(self, zfile_obj):
        """
        Read initialization data from zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        # first read the database version
        try:
            zinfo = zfile_obj.getinfo("version")
            bytstr = zfile_obj.read(zinfo)
            self.version = tuple(map(int, bytstr.decode().split(".")))
        except KeyError:
            # this message appears if the version info can't be read as
            # zipfile object. Normally it indicates a db-version < 1.3
            raise ProjectDatabaseError("The database version seems to be "
                "outdated or corrupted.\nIn important cases, please contact "
                "the author of the TMOrganizer for support!")

        # second read the database revision info
        try:
            zinfo = zfile_obj.getinfo("revision")
            bytstr = zfile_obj.read(zinfo)
            self.revision = _revision_tuple(*bytstr.decode().split("\n"))
        except KeyError:
            pass  # revision is empty for db-version < 1.5

        # third read project initialization data
        for typ in ("attributes", "properties", "mmodels"):
            current_pobj = getattr(self, typ)
            try:
                pobj = zfile_obj.read(typ)
                verified_pobj = self.__verify_version_updates(
                    restricted_loads(pobj), typ)
                setattr(self, typ, verified_pobj)

                # do immediately updating new keys in dictionary parts of
                # initialization data
                if isinstance(verified_pobj, dict):
                    for key in current_pobj:
                        if key not in verified_pobj:
                            verified_pobj[key] = current_pobj[key]

            except KeyError:
                setattr(self, typ, current_pobj)

    def write(self, zfile_obj, typ):
        """
        Common zipfile writer. Return the number of written elements.
        zfile_obj = the open zipfile.ZipFile instance
        typ = one of available types => "students" or "meetings"
        """
        pobj_stream = io.BytesIO()
        subdata = getattr(self, typ)
        for obj in subdata:
            pickle.dump(obj, pobj_stream, -1)
            self.progress_func(1)

        zfile_obj.writestr(typ, pobj_stream.getvalue())
        pobj_stream.close()
        return len(subdata)

    def write_students(self, zfile_obj):
        """
        Write students to zipfile and return the number of written students.
        zfile_obj = the open zipfile.ZipFile instance
        """
        return self.write(zfile_obj, "students")

    def write_meetings(self, zfile_obj):
        """
        Write meetings to zipfile and return the number of written meetings.
        zfile_obj = the open zipfile.ZipFile instance
        """
        return self.write(zfile_obj, "meetings")

    def write_version(self, zfile_obj):
        """
        Write version info to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        bytstr = self.get_version(True).encode()
        zfile_obj.writestr("version", bytstr)

    def write_revision(self, zfile_obj):
        """
        Write revision info to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        self.revision = self.get_new_revision()  # update current state!
        bytstr = self.get_revision(True).encode()
        zfile_obj.writestr("revision", bytstr)

    def write_attributes(self, zfile_obj):
        """
        Write attributes to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        pobj = pickle.dumps(self.attributes, -1)
        zfile_obj.writestr("attributes", pobj)

    def write_properties(self, zfile_obj):
        """
        Write properties to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        pobj = pickle.dumps(self.properties, -1)
        zfile_obj.writestr("properties", pobj)

    def write_mmodels(self, zfile_obj):
        """
        Write mmodels to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        pobj = pickle.dumps(self.mmodels, -1)
        zfile_obj.writestr("mmodels", pobj)

    #=========================================================================#

    def set_progress_func(self, func):
        """
        Set progress function for reading and writing zipfile.
        func = function that takes one arg, the current progress value
        """
        self.progress_func = func

    def set_fname(self, fname):
        """Set filename path and update dependent attributes"""
        if not fname:
            self.fname = self.access_file = None
            return
        elif hasattr(self, "fname"):
            if self.fname and self.fname.lower() == fname.lower():
                return

        self.fname = os.path.abspath(fname)
        uuid = tmoglob.get_uuid().hex
        fdir, fbase = os.path.split(self.fname)
        self.access_file = os.path.join(fdir,
            self.access_file_templ.format(fbase, uuid))

    def set_students(self, students):
        """Set students"""
        self.students = students

    def set_meetings(self, meetings):
        """Set meetings"""
        self.meetings = meetings

    def set_properties(self, properties):
        """Set properties"""
        self.properties = properties

    def get_students(self):
        """Return students"""
        return self.students

    def get_meetings(self):
        """Return meetings"""
        return self.meetings

    def get_properties(self):
        """Return properties"""
        return self.properties

    def get_attributes(self):
        """Return attributes"""
        return self.attributes

    def get_version(self, as_string=False):
        """Return database version"""
        if as_string:
            return ".".join(map(str, self.version))
        return self.version

    def get_revision(self, as_string=False):
        """Return the database current (last written) revision info"""
        if as_string:
            return "\n".join(self.revision)
        return self.revision

    def get_new_revision(self, as_string=False):
        """Return a new revision info for the database"""
        date = datetime.datetime.today().isoformat()
        appid = tmoglob.get_appid()
        user = tmoglob.get_user()
        revision = _revision_tuple(date, appid, user)
        if as_string:
            return "\n".join(revision)
        return revision

    def get_elem_num(self):
        """Returns the current element number"""
        if not self.__is_read:
            return self.attributes.get("elem_number", 0)
        return sum(map(len, (self.students, self.meetings)))

    def get_unique_attr(self, as_dict=False):
        """
        Return a list of tuples like [(unique attr name, value), ..] in
        dependence to this project.
        Each unique attr name starts with 'p_'!
        as_dict = if True, returns it as a ordered dict
        """
        dt = datetime.datetime.today()
        unique_attr = [
            (r"p_version", tmoglob.opt["version"]),
            (r"p_db_version", self.get_version(True)),
            (r"p_lang", tmoglob.lang),
            (r"p_lang_templates", tmoglob.lang_pt),
            (r"p_cdt_iso", str(dt.isoformat())),
            (r"p_cdt_str", tmoglob.uts(dt, tmoglob.dt_form_meeting)),
            (r"p_cdate_str", tmoglob.uts(dt, tmoglob.date_form_std)),
            (r"p_ctime_str", tmoglob.uts(dt, tmoglob.time_form_std)),
            (r"p_congregation", self.properties.get(r"congregation", "")),
            (r"p_description", self.properties.get(r"description", "")),
            (r"p_notes", self.properties.get(r"notes", "")),
            (r"p_cuser", tmoglob.get_user()),
            (r"p_appid", tmoglob.get_appid()),
            ]

        if as_dict:
            return OrderedDict(unique_attr)
        return unique_attr

    #=========================================================================#

    def reset_nstudy_memory(self, old_node, upd_node):
        """
        Helps to reset the prioritized next study in a reasonable way. It tries
        to restore a cleared prioritized study setting, if the study of the
        same jnode and student is changed back and the prioritized study is
        rejected again. The memory exist only for the lifetime of the current
        project.
        """
        if not isinstance(upd_node, JNode):
            return
        elif old_node.name != upd_node.name:
            student = get_student2node(old_node.name)
            if not student.is_empty() and student.nstudy is None:
                study = self.nstudy_memory.get(old_node.name)
                if study is not None:
                    student.nstudy = study  # restore in replaced student

        student = get_student2node(upd_node.name)
        if student.nstudy is None:
            study = self.nstudy_memory.get(upd_node.name)
            if study is not None and study != upd_node.study:
                student.nstudy = study  # restore in new student
        elif student.nstudy == upd_node.study > 0:
            self.nstudy_memory[upd_node.name] = student.nstudy  # memorize
            student.nstudy = None  # clear in new student

    def clear_nstudy_memory(self, student):
        """Clear the prioritized next study memory for the given student"""
        self.nstudy_memory.pop(student.name, None)  # clear


if __name__ == "__main__":
    pass








