# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""The LMM model for PORTUGUESE (Portugal and Brazil) from 2024."""

from tmorganizer.core.units import FNode, JNode, MNode, Node
from tmorganizer.parsing.models_2024.mbase import TPM_LMM_Base
from tmorganizer.parsing.pbase import NODE_MARK, TPM_Pattern, re_search


class TPM_LMM(TPM_LMM_Base):
    """Tree model parser."""

    def __init__(self) -> None:
        # Define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = [
            "Janeiro",
            "Fevereiro",
            "Março",
            "Abril",
            "Maio",
            "Junho",
            "Julho",
            "Agosto",
            "Setembro",
            "Outubro",
            "Novembro",
            "Dezembro",
        ]
        monthstr = "|".join(self.months)

        # Common pattern for page name, datetime and main heading
        common = [
            s.format(MONTHS=monthstr)
            for s in [
                (
                    r"^(?P<firstweekday>[0-9]{{1,2}}) *[-a] *[0-9]{{1,2}} *de "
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
        self.title = r"(?P<title>.+)( *\(.*?[0-9]+ +min.*?\))?"
        self.scheme = r"(?s).+?\n( *\(.*?[0-9]+ +min.*?\))?\s*(?P<scheme>.+)"
        # @: (5 min.)
        self.length = r"\((?P<length>[^\)]*?[0-9]+ +min[^\)]*)\)"
        # @: (th lição 1)
        # @: (lmd lição 1 ponto 1)
        self.study = [
            r"\( *(?P<src>th) *lição *(?P<num>\d{1,2}) *\)",
            (
                r"\( *(?P<src>lmd) *lição *(?P<num>\d{1,2})([, ]ponto "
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
                "^(TESOUROS DA PALAVRA DE DEUS|"
                "EMPENHE-SE NO MINISTÉRIO|FAÇA SEU MELHOR NO MINISTÉRIO|"
                "VIVER COMO CRISTÃOS|NOSSA VIDA CRISTÃ)$",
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
                if re_search("Vídeo", node.title) or re_search(
                    "com.+da? assistência", node.scheme
                ):
                    node.typ = 4
                elif re_search("Iniciar conversas", node.title) or re_search(
                    "Cultivar o interesse", node.title
                ):
                    node.typ = 16
                elif re_search("Fazer discípulos", node.title):
                    node.typ = 12
                elif re_search("Explicar as suas crenças", node.title):
                    if re_search("Demonstração", node.scheme):
                        node.typ = 16
                    else:
                        node.typ = 6
                elif re_search("Discurso", node.title):
                    node.typ = 6
            # Christian living
            elif nindex[0] == 4:
                if re_search("Estudo bíblico de congregação", node.title):
                    node.typ = 5
                elif re_search("com.+d?a assistência", node.scheme):
                    node.typ = 4
                elif re_search("Perguntas e respostas", node.scheme):
                    node.typ = 5
                elif re_search("Discurso", node.scheme) or re_search(
                    "^Necessidades Locais", node.title
                ):
                    node.typ = 6
                elif re_search("Vídeo", node.scheme):
                    node.typ = 4
