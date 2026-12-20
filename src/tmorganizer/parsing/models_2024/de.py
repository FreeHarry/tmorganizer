# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Contains the language specific LMM-model for GERMAN of year 2024 upwards."""

from tmorganizer.core.units import FNode, JNode, MNode, Node
from tmorganizer.parsing.models_2024.mbase import TPM_LMM_Base
from tmorganizer.parsing.pbase import NODE_MARK, TPM_Pattern, re_search


class TPM_LMM(TPM_LMM_Base):
    """Tree model parser."""

    def __init__(self) -> None:
        # Define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = [
            "Januar",
            "Februar",
            "März",
            "April",
            "Mai",
            "Juni",
            "Juli",
            "August",
            "September",
            "Oktober",
            "November",
            "Dezember",
        ]
        monthstr = "|".join(self.months)

        # Common pattern for page name, datetime and main heading
        common = [
            s.format(MONTHS=monthstr)
            for s in [
                (
                    r"^(?P<firstweekday>[0-9]{{1,2}})\. *[–-] *[0-9]{{1,2}}\. "
                    r"*(?P<month>{MONTHS}).*"
                ),
                (
                    r"^(?P<firstweekday>[0-9]{{1,2}}).*?(?P<month>{MONTHS})"
                    r".*?[0-9]{{1,2}}.*?({MONTHS}).*"
                ),
            ]
        ]

        # Epub-page initial-regex searchers
        self.name = common.copy()

        # Treenode-data-regex extractors
        self.dt = common.copy()
        self.title = r"(?P<title>.+)( *\(.*?[0-9]+ +Min.*?\))?"
        self.scheme = r"(?s).+?\n( *\(.*?[0-9]+ +Min.*?\))?\s*(?P<scheme>.+)"
        # @: (5 Min.)
        self.length = r"\((?P<length>[^\)]*?[0-9]+ +Min[^\)]*)\)"
        # @: (th Lektion 1)
        # @: (lmd Lektion 1, Punkt 1)
        self.study = [
            r"\( *(?P<src>th) *Lektion *(?P<num>\d{1,2}) *\)",
            (
                r"\( *(?P<src>lmd) *Lektion *(?P<num>\d{1,2})([, ]*Punkt "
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
                "^(SCHÄTZE AUS GOTTES WORT|"
                "UNS IM DIENST VERBESSERN|"
                "UNSER LEBEN ALS CHRIST)$",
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
                    "Besprechung", node.scheme
                ):
                    node.typ = 4
                elif re_search("Gespräche beginnen", node.title) or re_search(
                    "Interesse fördern", node.title
                ):
                    node.typ = 16
                elif re_search("Menschen zu Jüngern machen", node.title):
                    node.typ = 12
                elif re_search("Unsere Glaubensansichten erklären", node.title):
                    if re_search("Gespielte Szene", node.scheme):
                        node.typ = 16
                    else:
                        node.typ = 6
                elif re_search("Vortrag", node.title):
                    node.typ = 6
            # Christian living
            elif nindex[0] == 4:
                if re_search("Versammlungsbibelstudium", node.title):
                    node.typ = 5
                elif re_search("Besprechung|^Besprich", node.scheme):
                    node.typ = 4
                elif re_search("Fragen und Antworten", node.scheme):
                    node.typ = 5
                elif re_search("Vortrag", node.scheme) or re_search(
                    "^Aktuelles", node.title
                ):
                    node.typ = 6
                elif re_search("Video", node.scheme):
                    node.typ = 4
