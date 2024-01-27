# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
This is the models base for LMM (live-and-ministry-meeting) tree-parser-models
from 2024 upwards.
"""

from tmorganizer.core.units import MNode

# ============================================================================ #


class TPM_LMM_Base:
    def determine_atype(self, topnode):
        """
        Determine the assignment typ of the given node and all its subnodes.

        Here, in the base model, only the fix types will be set globally for
        all languages. It returns all untouched/remaining nodes as a list of
        tuples like [(node index, node), ..]. The other types can be determined
        in the language specific models.
        """
        if isinstance(topnode, MNode):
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
                maxpos = len(node.parent.children) - 1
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
