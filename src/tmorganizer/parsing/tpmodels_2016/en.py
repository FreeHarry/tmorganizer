"""The language-specific LMM tree parser model for ENGLISH, 2016 to 2023."""

from tmorganizer.core.units import FNode, JNode, MNode, Node
from tmorganizer.parsing.pbase import NODE_MARK, TpmPattern, re_search
from tmorganizer.parsing.tpmodels_2016.mbase import TpmLmmBase

# ============================================================================ #
# English tree parser model


class TpmLmm(TpmLmmBase):
    """Tree parser model of the English workbook."""

    def __init__(self) -> None:
        # Define language-specific months; the list must be exactly 12 items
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
        self.title = [
            (
                r"(?P<title>.+?)((: *|\n)\(.*?[0-9]+ +min.*?\)|\([^\(]*?[0-9]+ "
                r"+min.*?\)(: *|\n)|:\n)"
            ),
            r"(?P<title>.+?)(: *|\n)",
        ]
        self.scheme = [
            (
                r"(?s)((: *|\n)\(.*?[0-9]+ +min.*?\)|\([^\(]*?[0-9]+ +min.*?\)"
                r"(: *|\n))(?P<scheme>.+)"
            ),
            r"(?s)(: *|\n)(?P<scheme>.+)",
        ]
        self.length = r"\((?P<length>[0-9]+ +min[^\)]*)\)"
        self.study = r"\( *(?P<src>th) *study *(?P<num>\d{1,2})[^\)]*\)"

        # Map of {source: source_repl, ..} for study source correction.
        self.study_src_repl = {}

        # Proper tree parser model representation with treenode-title-regex
        # searchers
        self.tree = [
            TpmPattern(0, MNode, 1, common.copy()),
            TpmPattern(1, JNode, 2, "^" + NODE_MARK),
            TpmPattern(
                1,
                FNode,
                3,
                "^(TREASURES FROM GOD’S WORD|"
                "APPLY YOURSELF TO THE FIELD MINISTRY|"
                "LIVING AS CHRISTIANS)$",
            ),
            TpmPattern(2, JNode, (1, 5), "^" + NODE_MARK, greedy=True),
            TpmPattern(1, JNode, 2, "^" + NODE_MARK),
        ]

    # ========== #

    def determine_atype(self, topnode: Node) -> None:
        """Language-specific determination of the assignment type."""
        remaining = self._determine_fixed_atype(topnode)
        for nindex, node in remaining:
            # Field ministry
            if nindex[0] == 3:
                if re_search("Video", node.title) or re_search(
                    "Discussion", node.scheme
                ):
                    node.typ = 4
                elif re_search("Initial Call", node.title):
                    node.typ = 10
                elif re_search("Return Visit", node.title):
                    node.typ = 11
                elif re_search("Bible Study", node.title):
                    node.typ = 12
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
