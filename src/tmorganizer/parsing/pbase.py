"""Base of the parsing modules: patterns and their helpers."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, overload

if TYPE_CHECKING:
    from tmorganizer.core.units import Node

type RePattern = str | re.Pattern[str]
type PatternSpec = RePattern | list[str]

# Enumeration marker for assignment nodes in html sub-pages of epub files.
NODE_MARK = "🢝"  # U+1F89D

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
    """Return ``pattern`` compiled and cached; other values unchanged."""
    if isinstance(pattern, str):
        attr = (pattern, flags)
        if attr not in _compiled_pattern:
            _compiled_pattern[attr] = re.compile(pattern, flags)
        return _compiled_pattern[attr]
    return pattern


def re_search(
    pattern: PatternSpec, string: str, flags: re.RegexFlag = re.I
) -> re.Match[str] | None:
    """Like re.search, but case-insensitive and ``pattern`` may be a list.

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


class TpmPattern:
    """A tree parser model (TPM) pattern: how a text part becomes a node."""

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
        """Set the pattern data.

        :param level: Level of the node within the target tree.
        :param typ: The node class to create.
        :param copies: Number of consecutive matching nodes, or a tuple
            (minimum, maximum), where nodes above the minimum are optional.
        :param pattern: Regular expression that a matching node satisfies.
        :param greedy: Use the pattern as much as possible.
        :param splitter: Regular expression that splits the detected node into
            multiple nodes.
        :param cleaner: Regular expression for unwanted chars in the node title.
        """
        self.level = level
        self.typ = typ
        self.copies = copies
        self.pattern = pattern
        self.greedy = greedy
        self.splitter = splitter
        self.cleaner = cleaner

    # ========== #

    def get_data(
        self,
    ) -> tuple[
        int,
        type[Node],
        int | tuple[int, int],
        PatternSpec,
        bool,
        str | None,
        str | None,
    ]:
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
