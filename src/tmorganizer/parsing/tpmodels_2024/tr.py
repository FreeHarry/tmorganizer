"""The language-specific LMM tree parser model for TURKISH from 2024."""

from tmorganizer.core.units import FNode, JNode, MNode, Node
from tmorganizer.parsing.pbase import NODE_MARK, TpmPattern, re_search
from tmorganizer.parsing.tpmodels_2024.mbase import TpmLmmBase

# ============================================================================ #
# Turkish tree parser model


class TpmLmm(TpmLmmBase):
    """Tree parser model of the Turkish workbook."""

    def __init__(self) -> None:
        # Define language-specific months; the list must be exactly 12 items
        # long! These strings are also treated as regular expressions.
        self.months = [
            "Ocak",
            "Şubat",
            "Mart",
            "N[iİ]san",
            "Mayıs",
            "Haziran",
            "Temmuz",
            "Ağustos",
            "Eylül",
            "Ekim",
            "Kasım",
            "Aralık",
        ]
        monthstr = "|".join(self.months)

        # Common pattern for page name, datetime and main heading
        common = [
            s.format(MONTHS=monthstr)
            for s in [
                (
                    r"^(?P<firstweekday>[0-9]{{1,2}}) *[–-] *[0-9]{{1,2}} "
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
        self.title = r"(?P<title>.+)( *\(.*?[0-9]+ +dk.*?\))?"
        self.scheme = r"(?s).+?\n( *\(.*?[0-9]+ +dk.*?\))?\s*(?P<scheme>.+)"
        # @: (5 dk.)
        self.length = r"\((?P<length>[^\)]*?[0-9]+ +dk[^\)]*)\)"
        # @: (th çalışma konusu 1)
        # @: (lmd 1. bölüm 1. nokta)
        self.study = [
            r"\( *(?P<src>th) *çalışma konusu *(?P<num>\d{1,2}) *\)",
            (
                r"\( *(?P<src>lmd) *(?P<num>\d{1,2})[. ]*bölüm([, "
                r"]*(?P<point>\d{1,2})[. ]*nokta)? *\)"
            ),
        ]

        # Map of {source: source_repl, ..} for study source correction.
        self.study_src_repl = {}

        # Proper tree parser model representation with treenode-title-regex
        # searchers
        self.tree = [
            TpmPattern(0, MNode, 1, common.copy()),
            TpmPattern(1, JNode, 1, "^" + NODE_MARK, splitter=r" *\| *"),
            TpmPattern(
                1,
                FNode,
                3,
                "^(TANRI’NIN SÖZÜNDEKİ HAZİNELER|"
                "TARLA HİZMETİNDE KENDİNİZİ GELİŞTİRİN|"
                "HIRİSTİYANLAR OLARAK YAŞAM TARZIMIZ)$",
            ),
            TpmPattern(2, JNode, (1, 5), "^" + NODE_MARK, greedy=True),
            TpmPattern(1, JNode, 1, "^" + NODE_MARK, splitter=r" *\| *"),
        ]

    # ========== #

    def determine_atype(self, topnode: Node) -> None:
        """Language-specific determination of the assignment type."""
        remaining = self._determine_fixed_atype(topnode)
        for nindex, node in remaining:
            # Field ministry
            if nindex[0] == 3:
                if re_search("Videosu", node.title) or re_search(
                    "Müzakere", node.scheme
                ):
                    node.typ = 4
                elif re_search(
                    "Örnek Sohbet Videoları|Sohbet Başlatmak", node.title
                ) or re_search(
                    "İlk Görüşme|Tekrar Ziyaretler Yapmak", node.title
                ):
                    node.typ = 16
                elif re_search(
                    "Tekrar Ziyaret|Öğrenci Yetiştirmek", node.title
                ):
                    node.typ = 12
                elif re_search(
                    "Kutsal Kitap Tetkiki|İnançlarımızı Açıklamak", node.title
                ):
                    if re_search("Gösteri", node.scheme):
                        node.typ = 16
                    else:
                        node.typ = 6
                elif re_search("Konuşma", node.title):
                    node.typ = 6
            # Christian living
            elif nindex[0] == 4:
                if re_search("Cemaat Kutsal Kitap İncelemesi", node.title):
                    node.typ = 5
                elif re_search("Müzakere", node.scheme):
                    node.typ = 4
                elif re_search("Soru cevap", node.scheme):
                    node.typ = 5
                elif re_search("Konuşma", node.scheme) or re_search(
                    "^Yerel İhtiyaçlar", node.title
                ):
                    node.typ = 6
                elif re_search("Videosu", node.scheme):
                    node.typ = 4
