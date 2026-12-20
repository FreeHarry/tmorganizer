# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Base of the LMM (life and ministry meeting) models, 2016 to 2024."""

from tmorganizer.core.units import MNode, Node
from tmorganizer.parsing.pbase import PatternSpec, TPM_Pattern

# ============================================================================ #


class TPM_LMM_Base:
    """Base of the language specific tree models."""

    # Set by the language models; the patterns are regular expressions.
    months: list[str]  # exactly 12 items
    name: list[str]
    dt: PatternSpec
    title: PatternSpec
    scheme: PatternSpec
    length: PatternSpec
    study: PatternSpec
    study_src_repl: dict[str, str]
    tree: list[TPM_Pattern]

    def _determine_fixed_atype(self, topnode: Node) -> list[list]:
        """Set the language independent assignment types of the nodes.

        Returns the remaining nodes as [[node index, node], ..]; the language
        specific models determine their types.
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
                parent = node.parent
                maxpos = len(parent.children) - 1 if parent else 0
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

    def determine_atype(self, topnode: Node) -> None:
        """Determine the assignment type of *topnode* and its subnodes."""
        self._determine_fixed_atype(topnode)
