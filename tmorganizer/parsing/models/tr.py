#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Contains the language specific LMM-model for TURKISH.
"""

from tmorganizer.core import units
from tmorganizer.parsing.models.base import TPM_LMM_Base, BULLET, re_search


class TPM_LMM(TPM_LMM_Base):
    """Tree model parser"""

    def __init__(self):
        # Define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = ["Ocak", "Şubat", "Mart", "N[iİ]san", "Mayıs",
                       "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
                       "Aralık"]
        monthstr = "|".join(self.months)

        # Epub-page initial-regex searchers
        self.name = "^([0-9]{1,2})( *[–-] *[0-9]{1,2})? +?(%s).*" % monthstr

        # Epub-page initial-regex extractors
        self.year = "(?P<month>%s) +(?P<year>[0-9]{4})$" % monthstr

        # Treenode-data-regex extractors
        self.dt = "^(?P<firstweekday>[0-9]{1,2})( *[–-] *[0-9]{1,2})? +?(?P<month>%s).*" % monthstr
        self.title = [
            "(?P<title>.+?)(: *\(.*?[0-9]+[. ]+dk.*?\)|\([^\(]*?[0-9]+[. ]+dk.*?\): *|:$)",
            "(?P<title>.+?): +"]
        self.scheme = [
            "(: *\(.*?[0-9]+[. ]+dk.*?\)|\([^\(]*?[0-9]+[. ]+dk.*?\): *)(?P<scheme>.+)",
            ": +(?P<scheme>.+)"]
        self.length = "\((?P<length>[^\)]*?[0-9]+[. ]+dk[^\)]*)\)"
        self.study = "\( *(th) *çalışma konusu *(?P<num>\d{1,2}) *\)"

        # Proper tree model representation with treenode-title-regex searchers
        # format: [(level, typ, copies, parse regex, [greedy]), ..]
        self.tree = [
            (0, units.MNode, 1,
                "^([0-9]{1,2})( *[–-] *[0-9]{1,2})? +?(%s).*" % monthstr),
            (1, units.JNode, 2,
                "^"+BULLET),
            (1, units.FNode, 3,
                "^(TANRI’NIN SÖZÜNDEKİ HAZİNELER|"
                "TARLA HİZMETİNDE KENDİNİZİ GELİŞTİRİN|"
                "HIRİSTİYANLAR OLARAK YAŞAM TARZIMIZ)$"),
            (2, units.JNode, (1, 5),
                "^"+BULLET, True),
            (1, units.JNode, 2,
                "^"+BULLET),
        ]

    def determine_atype(self, topnode):
        """Language specific determination of the assignment type"""
        remaining = super().determine_atype(topnode)
        for nindex, node in remaining:
            # Field ministry
            if nindex[0] == 3:
                if re_search("Videosu", node.title):
                    node.typ = 4
                elif re_search("Müzakere", node.scheme):
                    node.typ = 4
                elif re_search("İlk Görüşme", node.title):
                    node.typ = 10
                elif re_search("Tekrar Ziyaret", node.title):
                    node.typ = 11
                elif re_search("Kutsal Kitap Tetkiki", node.title):
                    node.typ = 12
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
                elif re_search("Konuşma", node.scheme):
                    node.typ = 6
                elif re_search("^Yerel İhtiyaçlar", node.title):
                    node.typ = 6
                elif re_search("Videosu", node.scheme):
                    node.typ = 4
