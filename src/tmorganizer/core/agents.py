# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Stores the agent objects for usage in this package."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Literal, overload

from tmorganizer import conf
from tmorganizer.core import units
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.core.sets import Meetings

# ============================================================================ #
# Misc helper functions


def get_allocator(data: Allocator | units.Student | units.Node) -> Allocator:
    """Return *data* as an Allocator."""
    if isinstance(data, Allocator):
        return data
    elif isinstance(data, units.Student):
        return Allocator(data, None)
    else:
        student = units.get_student2node(data)
        return Allocator(student, data)


# ============================================================================ #


class Allocator:
    def __init__(
        self,
        student: units.Student,
        node: units.Node | None,
    ) -> None:
        """Represent an allocation agent between a student and a node.

        :param student: instance of class Student.
        :param node: instance or inheritance of class Node. If it is None, an
            empty Node will be created and set automatically.
        """
        self.s = student
        self.n = node or units.Node()

        self.common_alloc: list[datetime.datetime] = []
        self.last_alloc = self.n.get_dt()
        self.estimated_next_alloc = conf.MIN_DATE
        self.last_common_alloc = conf.MIN_OUT_DATE

    # ========== #

    def detect_estimated_next_alloc(self, student_num: int) -> None:
        """Detect and set the estimate next allocation.

        :param student_num: number of students for calculation the next
            allocation.
        """
        prio = self.s.get_prio_abs()
        # calc one assignm. per week
        add_a = datetime.timedelta(7 * student_num)
        if prio != 100:
            # Simple algorithm for priority calculation
            add_a = add_a * ((100 + 7 * student_num) / (prio + 7 * student_num))
        self.estimated_next_alloc = self.last_alloc + add_a

    def detect_common_alloc(self, name: tuple, meetings: Meetings) -> None:
        """Detect and set all common allocations and the last one.

        Allocations count in both directions, name to assistant and back.

        :param name: the name of the other student.
        :param meetings: instance of class Meetings.
        """
        nodes = meetings.get_nodes2common_allocations(name, self.s.name, True)
        self.common_alloc = sorted([n.get_dt() for n in nodes], reverse=True)
        if self.common_alloc:
            self.last_common_alloc = self.common_alloc[0]
        else:
            self.last_common_alloc = conf.MIN_OUT_DATE

    # ========== #

    def get_dist2next_alloc(self) -> datetime.timedelta:
        """Returns the time from the last allocation until today."""
        return datetime.datetime.today() - self.last_alloc

    def get_dist2next_alloc_str(self) -> str:
        """Same as get_dist2next_alloc(), but returns it as string."""
        if self.last_alloc >= conf.MIN_DATE:
            days = -self.get_dist2next_alloc().days
            msg = ngettext("{num:+d} day", "{num:+d} days", abs(days))
            return msg.format(num=days)
        return _("Overdue")

    def get_estimated_next_alloc(self) -> datetime.datetime:
        """Returns the estimated datetime of the next allocation."""
        return self.estimated_next_alloc

    def get_estimated_next_alloc_str(self) -> str:
        """Returns the estimated datetime of the next allocation as string."""
        if self.estimated_next_alloc >= conf.MIN_DATE:
            if self.estimated_next_alloc < datetime.datetime.today():
                return _("Overdue")
            return ubase.uts(self.estimated_next_alloc, conf.DATE_FORM_STD)
        return ""

    def get_last_common_alloc_str(self) -> str:
        """Returns the last common allocation as datetime string."""
        if self.last_common_alloc >= conf.MIN_DATE:
            return ubase.uts(self.last_common_alloc, conf.DATE_FORM_STD)
        return ""

    def get_common_alloc_str(self) -> str:
        """Returns the common allocations as datetime strings."""
        if self.common_alloc:
            dates = ", ".join(
                ubase.uts(n, conf.DATE_FORM_STD) for n in self.common_alloc
            )
            return dates
        return ""


# ============================================================================ #


class Combi:
    def __init__(
        self,
        student: units.Student,
        node: units.Node,
        deepcopy: bool = False,
    ) -> None:
        """Combines a node and a student object in one single object.

        You can access specific attributes directly with self.n and self.s
        respectively Node and Student.

        :param student: instance of class Student.
        :param node: instance or inheritance of class Node.
        :param deepcopy: if True, make a deepcopy from node and student object
            while building the combi object. If False, it offers access to the
            original node and student object. In this case modifications become
            apply.
        """
        if deepcopy:
            self.s = student.get_deepcopy()
            self.n = node.get_deepcopy()
        else:
            self.s = student
            self.n = node

    @overload
    def get_unique_attr(self, as_dict: Literal[True]) -> dict[str, str]: ...

    @overload
    def get_unique_attr(
        self, as_dict: Literal[False] = False
    ) -> list[tuple[str, str]]: ...

    def get_unique_attr(
        self, as_dict: bool = False
    ) -> dict[str, str] | list[tuple[str, str]]:
        """Return the unique attributes of node and student as pairs.

        :param as_dict: if True, returns it as a ordered dict.
        """
        unique_attr: list[tuple[str, str]] = []

        # Add node unique attributes
        unique_attr.extend(self.n.get_unique_attr())

        # Add student unique attributes
        unique_attr.extend(self.s.get_unique_attr())

        if as_dict:
            return dict(unique_attr)
        return unique_attr
