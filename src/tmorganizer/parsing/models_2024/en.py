# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Contains the language specific LMM-model for ENGLISH of year 2024 upwards."""

from tmorganizer.core.units import FNode, JNode, MNode, Node
from tmorganizer.parsing.models_2024.mbase import TPM_LMM_Base
from tmorganizer.parsing.pbase import NODE_MARK, TPM_Pattern, re_search


class TPM_LMM(TPM_LMM_Base):
    """Tree model parser."""

    def __init__(self) -> None:
        # Define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ]
        monthstr = "|".join(self.months)

        # Common pattern for page name, datetime and main heading
        common = [
            s.format(MONTHS=monthstr)
            for s in [
                (
                    r"^(?P<month>{MONTHS}) *(?P<firstweekday>[0-9]{{1,2}}) "
                    r"*[–-] *[0-9]{{1,2}}.*"
                ),
                (
                    r"^(?P<month>{MONTHS}).*?(?P<firstweekday>[0-9]{{1,2}})"
                    r".*?({MONTHS}).*?[0-9]{{1,2}}.*"
                ),
            ]
        ]

        # Epub-page initial-regex searchers
        self.name = common.copy()

        # Treenode-data-regex extractors
        self.dt = common.copy()
        self.title = r"(?P<title>.+)( *\(.*?[0-9]+ +min.*?\))?"
        self.scheme = r"(?s).+?\n( *\(.*?[0-9]+ +min.*?\))?\s*(?P<scheme>.+)"
        # @: (5 min.)
        self.length = r"\((?P<length>[^\)]*?[0-9]+ +min[^\)]*)\)"
        # @: (th study 1)
        # @: (lmd lesson 1 point 1)
        self.study = [
            r"\( *(?P<src>th) *study *(?P<num>\d{1,2}) *\)",
            (
                r"\( *(?P<src>lmd) *lesson *(?P<num>\d{1,2})([, ]*point "
                r"*(?P<point>\d{1,2}))? *\)"
            ),
        ]

        # Map of {source: source_repl, ..} for study source correction.
        self.study_src_repl = {}

        # Proper tree model representation with treenode-title-regex searchers
        self.tree = [
            TPM_Pattern(0, MNode, 1, common.copy()),
            TPM_Pattern(1, JNode, 1, "^" + NODE_MARK, splitter=r" *\| *"),
            TPM_Pattern(
                1,
                FNode,
                3,
                "^(TREASURES FROM GOD’S WORD|"
                "APPLY YOURSELF TO THE FIELD MINISTRY|"
                "LIVING AS CHRISTIANS)$",
            ),
            TPM_Pattern(2, JNode, (1, 5), "^" + NODE_MARK, greedy=True),
            TPM_Pattern(1, JNode, 1, "^" + NODE_MARK, splitter=r" *\| *"),
        ]

    def determine_atype(self, topnode: Node) -> None:
        """Language specific determination of the assignment type."""
        remaining = self._determine_fixed_atype(topnode)
        for nindex, node in remaining:
            # Field ministry
            if nindex[0] == 3:
                if re_search("Video", node.title) or re_search(
                    "Discussion", node.scheme
                ):
                    node.typ = 4
                elif re_search(
                    "Starting a Conversation", node.title
                ) or re_search("Following Up", node.title):
                    node.typ = 16
                elif re_search("Making Disciples", node.title):
                    node.typ = 12
                elif re_search("Explaining Your Beliefs", node.title):
                    if re_search("Demonstration", node.scheme):
                        node.typ = 16
                    else:
                        node.typ = 6
                elif re_search("Talk", node.title):
                    node.typ = 6
            # Christian living
            elif nindex[0] == 4:
                if re_search("Congregation Bible Study", node.title):
                    node.typ = 5
                elif re_search("Discussion", node.scheme):
                    node.typ = 4
                elif re_search("Questions and Answers", node.scheme):
                    node.typ = 5
                elif re_search("Talk", node.scheme) or re_search(
                    "^Local Needs", node.title
                ):
                    node.typ = 6
                elif re_search("Video", node.scheme):
                    node.typ = 4
