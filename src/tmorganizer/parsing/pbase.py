# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""This is the parsing base module."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, overload

if TYPE_CHECKING:
    from tmorganizer.core.units import Node

type RePattern = str | re.Pattern[str]
type PatternSpec = RePattern | list[str]

# Enumeration marker for assignment nodes in html sub-pages of epub files.
NODE_MARK = "🢝"  # \u1F89D

# This buffer caches the already compiled regular expression.
_compiled_pattern: dict[tuple[str, int], re.Pattern[str]] = {}

# ============================================================================ #
# Regular expression functions


@overload
def get_compiled_pattern(
    pattern: RePattern, flags: re.RegexFlag = re.I
) -> re.Pattern[str]: ...


@overload
def get_compiled_pattern(
    pattern: list[str], flags: re.RegexFlag = re.I
) -> list[str]: ...


@overload
def get_compiled_pattern(pattern: None, flags: re.RegexFlag = re.I) -> None: ...


def get_compiled_pattern(
    pattern: PatternSpec | None, flags: re.RegexFlag = re.I
) -> re.Pattern[str] | list[str] | None:
    """Return *pattern* compiled and cached; other values unchanged."""
    if isinstance(pattern, str):
        attr = (pattern, flags)
        if attr not in _compiled_pattern:
            _compiled_pattern[attr] = re.compile(pattern, flags)
        return _compiled_pattern[attr]
    return pattern


def re_search(
    pattern: PatternSpec, string: str, flags: re.RegexFlag = re.I
) -> re.Match[str] | None:
    """Like re.search, but case-insensitive and *pattern* may be a list.

    The first match is returned.
    """
    if isinstance(pattern, list):
        for branch in pattern:
            match = get_compiled_pattern(branch, flags).search(string)
            if match:
                return match
        return None
    return get_compiled_pattern(pattern, flags).search(string)


# ============================================================================ #
# Classes


class TPM_Pattern:
    def __init__(
        self,
        level: int,
        typ: type[Node],
        copies: int | tuple[int, int],
        pattern: PatternSpec,
        greedy: bool = False,
        splitter: str | None = None,
        cleaner: str | None = None,
    ) -> None:
        """Represents a tree model pattern that builds nodes from text.

        :param level: the level of the node within the target tree.
        :param typ: the typ of the node. Have to be one of units.*Node classes.
        :param copies: the number of consecutive matching nodes. It can also be
            a tuple like (min_num, max_num), where nodes greater than the
            minimum become optional.
        :param pattern: a regular expression pattern, used to proof the node is
            matching.
        :param greedy: if True the pattern is greedy and is used as much as
            possible.
        :param splitter: an optional regular expression pattern, used to split
            the detected node into multiple nodes.
        :param cleaner: an optional regular expression pattern, used to clean
            unwanted chars within the node title.
        """
        self.level = level
        self.typ = typ
        self.copies = copies
        self.pattern = pattern
        self.greedy = greedy
        self.splitter = splitter
        self.cleaner = cleaner

    def get_data(self) -> tuple:
        """Return all data attributes as tuple in arguments order."""
        return (
            self.level,
            self.typ,
            self.copies,
            self.pattern,
            self.greedy,
            self.splitter,
            self.cleaner,
        )
