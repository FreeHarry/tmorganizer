# ============================================================================ #
# Author and Copyright © 2016-2023 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
This is the parsing base module.
"""

import re

# Enumeration marker for assignment nodes in html sub-pages of epub files.
NODE_MARK = "🢝"  # \u1F89D

# This buffer caches the already compiled regular expression.
_compiled_pattern = {}

# ============================================================================ #
# Regular expression functions


def get_compiled_pattern(pattern, flags=re.I):
    """Re pattern creator and buffer"""
    if isinstance(pattern, (str, bytes)):
        attr = (pattern, flags)
        if attr not in _compiled_pattern:
            _compiled_pattern[attr] = re.compile(*attr)
        return _compiled_pattern.get(attr)
    return pattern


def re_search(pattern, string, flags=re.I):
    """
    It is like re.search but pattern can also be a list of pattern and search
    is case-insensitive by default. The first macht is returned.
    """
    if isinstance(pattern, list):
        for branch in pattern:
            match = get_compiled_pattern(branch, flags).search(string)
            if match:
                return match
    else:
        return get_compiled_pattern(pattern, flags).search(string)


# ============================================================================ #
# Classes


class TPM_Pattern:
    def __init__(
        self,
        level,
        typ,
        copies,
        pattern,
        greedy=False,
        splitter=None,
        cleaner=None,
    ):
        """
        Represents a tree parser model pattern for building nodes based on an
        input text.

        level = the level of the node within the target tree
        typ = the typ of the node. Have to be one of units.*Node classes
        copies = the number of consecutive matching nodes. It can also be a
                 tuple like (min_num, max_num), where nodes greater than the
                 minimum become optional.
        pattern = a regular expression pattern, used to proof the node is
                  matching
        greedy = if True the pattern is greedy and is used as much as possible
        splitter = an optional regular expression pattern, used to split the
                   detected node into multiple nodes
        cleaner = an optional regular expression pattern, used to clean unwanted
                  chars within the node title.
        """
        self.level = level
        self.typ = typ
        self.copies = copies
        self.pattern = pattern
        self.greedy = greedy
        self.splitter = splitter
        self.cleaner = cleaner

    def get_data(self):
        """Return all data attributes as tuple in arguments order"""
        return (
            self.level,
            self.typ,
            self.copies,
            self.pattern,
            self.greedy,
            self.splitter,
            self.cleaner,
        )
