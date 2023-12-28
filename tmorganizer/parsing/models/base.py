#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
This is the BASE for LMM (live-and-ministry-meeting) tree-parser-models.
"""

import re

from tmorganizer import conf
from tmorganizer.core import units

# Defining the bullet to recognize and mark the first-order <li> elements
# inside epub-file pages.
BULLET = conf.SYM_BULLET

# This buffer caches the already compiled regular expression.
_compiled_pattern = {}

#=============================================================================#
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


#=============================================================================#


class TPM_LMM_Base:
    def determine_atype(self, topnode):
        """
        Determine the assignment typ of the given node and all its subnodes.

        Here, in the base model, only the fix types will be set globally for
        all languages. It returns all untouched/remaining nodes as a list of
        tuples like [(node index, node), ..]. The other types can be determined
        in the language specific models.
        """
        if isinstance(topnode, units.MNode):
            topnode.typ = 2
        remaining = []
        for nindex, node in topnode.iter_all2():
            # Prolog
            if nindex == (0,):
                node.typ = 1
            elif nindex == (1,):
                node.typ = 13
            # Treasures
            elif nindex == (2, 0):
                node.typ = 6
            elif nindex == (2, 1):
                node.typ = 5
            elif nindex == (2, 2):
                node.typ = 9
            # Christian living
            elif nindex == (4, 0):
                node.typ = 15
            elif nindex[0] == 4 and len(nindex) > 1 and not node.scheme:
                node.typ = 6
            # Epilog
            elif nindex == (5,):
                maxpos = len(node.parent.children)-1
                if maxpos == 5:
                    # Only temporary when switching from project database
                    # version 1.7 to 1.8. It handles moved assignments at
                    # special ministry week.
                    node.typ = 1
                else:
                    node.typ = 14
            elif nindex == (6,):
                node.typ = 1
            else:
                remaining.append([nindex, node])
        return remaining
