"""Agents that link students and nodes, like the allocator."""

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
    """Return ``data`` as an Allocator."""
    if isinstance(data, Allocator):
        return data
    elif isinstance(data, units.Student):
        return Allocator(data, None)
    else:
        student = units.get_student2node(data)
        return Allocator(student, data)


# ============================================================================ #
# Allocator


class Allocator:
    """Allocation agent between a student and a node."""

    def __init__(
        self,
        student: units.Student,
        node: units.Node | None,
    ) -> None:
        """Link ``student`` to ``node``; allocation data starts empty.

        :param student: Instance of class Student.
        :param node: Instance or inheritance of class Node. If it is None, an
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
        """Detect and set the estimated next allocation.

        :param student_num: Number of students for calculating the next
            allocation.
        """
        prio = self.s.get_prio_abs()
        add_a = datetime.timedelta(7 * student_num)
        if prio != 100:
            # Simple algorithm for priority calculation
            add_a = add_a * ((100 + 7 * student_num) / (prio + 7 * student_num))
        self.estimated_next_alloc = self.last_alloc + add_a

    def detect_common_alloc(self, name: tuple, meetings: Meetings) -> None:
        """Detect and set all common allocations and the last one.

        Allocations count in both directions, name to assistant and back.

        :param name: The name of the other student.
        :param meetings: Instance of class Meetings.
        """
        nodes = meetings.get_nodes2common_allocations(name, self.s.name, True)
        self.common_alloc = sorted([n.get_dt() for n in nodes], reverse=True)
        if self.common_alloc:
            self.last_common_alloc = self.common_alloc[0]
        else:
            self.last_common_alloc = conf.MIN_OUT_DATE

    # ========== #

    def get_dist2next_alloc(self) -> datetime.timedelta:
        """Return the time from the last allocation until today."""
        return datetime.datetime.today() - self.last_alloc

    def get_dist2next_alloc_str(self) -> str:
        """Return the distance to the next allocation as text."""
        if self.last_alloc >= conf.MIN_DATE:
            days = -self.get_dist2next_alloc().days
            msg = ngettext("{num:+d} day", "{num:+d} days", abs(days))
            return msg.format(num=days)
        return _("Overdue")

    def get_estimated_next_alloc(self) -> datetime.datetime:
        """Return the estimated datetime of the next allocation."""
        return self.estimated_next_alloc

    def get_estimated_next_alloc_str(self) -> str:
        """Return the estimated datetime of the next allocation as string."""
        if self.estimated_next_alloc >= conf.MIN_DATE:
            if self.estimated_next_alloc < datetime.datetime.today():
                return _("Overdue")
            return ubase.uts(self.estimated_next_alloc, conf.DATE_FORM_STD)
        return ""

    def get_last_common_alloc_str(self) -> str:
        """Return the last common allocation as datetime string."""
        if self.last_common_alloc >= conf.MIN_DATE:
            return ubase.uts(self.last_common_alloc, conf.DATE_FORM_STD)
        return ""

    def get_common_alloc_str(self) -> str:
        """Return the common allocations as datetime strings."""
        if self.common_alloc:
            dates = ", ".join(
                ubase.uts(n, conf.DATE_FORM_STD) for n in self.common_alloc
            )
            return dates
        return ""


# ============================================================================ #
# Node and student combination


class Combi:
    """A node and its student in one object, as ``n`` and ``s``."""

    def __init__(
        self,
        student: units.Student,
        node: units.Node,
        deepcopy: bool = False,
    ) -> None:
        """Combine ``student`` and ``node``, optionally as deep copies.

        :param student: Instance of class Student.
        :param node: Instance or inheritance of class Node.
        :param deepcopy: If True, make a deepcopy from node and student object
            while building the combi object. If False, it offers access to the
            original node and student object, so modifications apply to them.
        """
        if deepcopy:
            self.s = student.get_deepcopy()
            self.n = node.get_deepcopy()
        else:
            self.s = student
            self.n = node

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
        """Return the unique attributes of node and student as pairs.

        :param as_dict: If True, return it as a dict.
        """
        unique_attr: list[tuple[str, str]] = []

        unique_attr.extend(self.n.get_unique_attr())

        unique_attr.extend(self.s.get_unique_attr())

        if as_dict:
            return dict(unique_attr)
        return unique_attr
