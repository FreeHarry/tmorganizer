# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        tmoparse.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    29.06.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Contains the classes and functions for parsing and importing meeting workbooks
from epub-files on jw.org.

"""

import re
import os
import glob
import datetime
import time
import calendar
import pprint
import urllib.parse
import zipfile
import posixpath
import html.parser
import html.entities
import xml.etree.ElementTree

import tmoglob
import tmodata
import tmoimg


#=============================================================================#
# debug logging; should be off in default application mode!

DEBUG = False
def debug(msg, truncate=False):
    """
    Do logging the given message to the debugfile, if DEBUG is True.
    truncate = if True, truncate the debug file before writing
    """
    if not DEBUG or (not msg and not truncate):
        return
    debugfile = __file__ + ".debug"
    mode = (os.path.exists(debugfile) and not truncate) and "a+" or "w"
    with open(debugfile, mode, encoding="utf-8") as f:
        if not msg:
            return
        f.write(msg)
        f.write("\n{}\n".format("="*100))

#=============================================================================#
# further help functions

_std_flags = re.I
_compiled_pattern = {}
def get_compiled_pattern(pattern, flags=_std_flags):
    """Re pattern creator and buffer"""
    if isinstance(pattern, (str, bytes)):
        attr = (pattern, flags)
        if not attr in _compiled_pattern:
            _compiled_pattern[attr] = re.compile(*attr)
        return _compiled_pattern.get(attr)
    return pattern

def re_search(pattern, string, flags=_std_flags):
    """It is like re.search but pattern can also be a list of pattern"""
    if isinstance(pattern, list):
        for branch in pattern:
            match = get_compiled_pattern(branch, flags).search(string)
            if match:
                return match
    else:
        return get_compiled_pattern(pattern, flags).search(string)

def correct_whitespaces(text, strip=False):
    """
    Correct whitespaces in text.
     - Sequences of whitespace will collapse into a single whitespace
     - Replace non-breaking spaces (\u00A0) with normal spaces
    strip = if True, remove leading and trailing whitespaces
    """
    text = re.sub(r"\s+", " ", text, flags=_std_flags)
    if strip:
        return text.strip()
    return text

def get_weeks2month(year, month):
    """Get a list with complete weeks to the given year and month"""
    weeks = calendar.monthcalendar(year, month)
    if weeks[0][0] == 0:
        weeks.pop(0)  # remove an uncomplete first week of month
    return weeks


# defining the bullet to mark the first-order <li> elements inside
# epub-file pages
bullet = tmoglob.sym_bullet

#=============================================================================#
## TreeParserModel definitions
#=============================================================================#

# Some remarks:
#
# Used regular expressions within the models can also be list of regular
# expressions!
#
# Searching for 'title' and 'scheme' based on the following text assumptions
# regarding the assignment definition in the meeting program.
# It can have the format:
#  "Title(Minutes):Scheme" or
#  "Title:(Minutes)Scheme" or
#  "Title:Scheme(Minutes)" or
#  "Title:Scheme"

#=============================================================================#
# Life and Ministry Meeting - ENGLISH #

class TPM_LMM_en:
    def __init__(self):
        # define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = ["January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"]
        monthstr = "|".join(self.months)

        # epub-page initial-regex SEARCHERS
        self.name = "^(%s) +(?P<fday>[0-9]{1,2})(, *[0-9]{4})* *[–-].*" % monthstr

        # epub-page initial-regex EXTRACTORS
        self.year = "(?P<month>%s) +(?P<year>[0-9]{4})$" % monthstr

        # treenode-data-regex EXTRACTORS
        self.dt = "^(?P<month>%s) +(?P<fday>[0-9]{1,2})(, *[0-9]{4})* *[–-].*" % monthstr
        self.title = [
            "(?P<title>.+?)(: *\(.*?[0-9]+ +min.*?\)|\([^\(]*?[0-9]+ +min.*?\): *|:$)",
            "(?P<title>.+?): +"]
        self.scheme = [
            "(: *\(.*?[0-9]+ +min.*?\)|\([^\(]*?[0-9]+ +min.*?\): *)(?P<scheme>.+)",
            ": +(?P<scheme>.+)"]
        self.length = "(?P<length>\([0-9]+ +min[^\)]*\))"

        # proper tree model representation with treenode-title-regex SEARCHERS
        # format: [(level, typ, copies, parse regex, [greedy]), ..]
        self.tree = [
            (0, tmodata.MNode, 1,
                "^(%s) +(?P<fday>[0-9]{1,2})(, *[0-9]{4})* *[–-].*" % monthstr),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            (1, tmodata.FNode, 3,
                "^(TREASURES FROM GOD’S WORD|"
                "APPLY YOURSELF TO THE FIELD MINISTRY|"
                "LIVING AS CHRISTIANS)$"),
            (2, tmodata.JNode, (1, 5),
                "^"+bullet, True),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            ]

#=============================================================================#
# Life and Ministry Meeting - GERMAN #

class TPM_LMM_de:
    def __init__(self):
        # define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = ["Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember"]
        monthstr = "|".join(self.months)

        # epub-page initial-regex SEARCHERS
        self.name = "^([0-9]{1,2})\.( *[–-] *[0-9]{1,2}\.)? +?(%s).*" % monthstr

        # epub-page initial-regex EXTRACTORS
        self.year = "(?P<month>%s) +(?P<year>[0-9]{4})$" % monthstr

        # treenode-data-regex EXTRACTORS
        self.dt = "^(?P<fday>[0-9]{1,2})\.( *[–-] *[0-9]{1,2}\.)? +?(?P<month>%s).*" % monthstr
        self.title = [
            "(?P<title>.+?)(: *\(.*?[0-9]+ +Min.*?\)|\([^\(]*?[0-9]+ +Min.*?\): *|:$)",
            "(?P<title>.+?): +"]
        self.scheme = [
            "(: *\(.*?[0-9]+ +Min.*?\)|\([^\(]*?[0-9]+ +Min.*?\): *)(?P<scheme>.+)",
            ": +(?P<scheme>.+)"]
        self.length = "(?P<length>\([^\)]*?[0-9]+ +Min[^\)]*\))"

        # proper tree model representation with treenode-title-regex SEARCHERS
        # format: [(level, typ, copies, parse regex, [greedy]), ..]
        self.tree = [
            (0, tmodata.MNode, 1,
                "^([0-9]{1,2})\.( *[–-] *[0-9]{1,2}\.)? +?(%s).*" % monthstr),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            (1, tmodata.FNode, 3,
                "^(SCHÄTZE AUS GOTTES WORT|"
                "UNS IM DIENST VERBESSERN|"
                "UNSER LEBEN ALS CHRIST)$"),
            (2, tmodata.JNode, (1, 5),
                "^"+bullet, True),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            ]

#=============================================================================#
# Life and Ministry Meeting - PORTUGUESE (Portugal and Brazil) #

class TPM_LMM_pt:
    def __init__(self):
        # define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
            "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
        monthstr = "|".join(self.months)

        # epub-page initial-regex SEARCHERS
        self.name = "^([0-9]{1,2})( *(-|a|de) *[0-9]{1,2})? *?(de +)?(%s).*" % monthstr

        # epub-page initial-regex EXTRACTORS
        self.year = "(?P<month>%s) +de +(?P<year>[0-9]{4})$" % monthstr

        # treenode-data-regex EXTRACTORS
        self.dt = "^(?P<fday>[0-9]{1,2})( *(-|a|de) *[0-9]{1,2})? *?(de +)?(?P<month>%s).*" % monthstr
        self.title = [
            "(?P<title>.+?)(: *\(.*?[0-9]+ +min.*?\)|\([^\(]*?[0-9]+ +min.*?\): *|:$)",
            "(?P<title>.+?): +"]
        self.scheme = [
            "(: *\(.*?[0-9]+ +min.*?\)|\([^\(]*?[0-9]+ +min.*?\): *)(?P<scheme>.+)",
            ": +(?P<scheme>.+)"]
        self.length = "(?P<length>\([^\)]*?[0-9]+ +min[^\)]*\))"

        # proper tree model representation with treenode-title-regex SEARCHERS
        # format: [(level, typ, copies, parse regex, [greedy]), ..]
        self.tree = [
            (0, tmodata.MNode, 1,
                "^([0-9]{1,2})( *(-|a|de) *[0-9]{1,2})? *?(de +)?(%s).*" % monthstr),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            (1, tmodata.FNode, 3,
                "^(TESOUROS DA PALAVRA DE DEUS|"
                "EMPENHE-SE NO MINISTÉRIO|FAÇA SEU MELHOR NO MINISTÉRIO|"
                "VIVER COMO CRISTÃOS|NOSSA VIDA CRISTÃ)$"),
            (2, tmodata.JNode, (1, 5),
                "^"+bullet, True),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            ]

#=============================================================================#
# Life and Ministry Meeting - TURKISH #

class TPM_LMM_tr:
    def __init__(self):
        # define language specific months; the list must be exakt 12 items
        # long! These strings are also treated as regular expressions.
        self.months = ["Ocak", "Şubat", "Mart", "N[iİ]san", "Mayıs",
            "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        monthstr = "|".join(self.months)

        # epub-page initial-regex SEARCHERS
        self.name = "^([0-9]{1,2})( *[–-] *[0-9]{1,2})? +?(%s).*" % monthstr

        # epub-page initial-regex EXTRACTORS
        self.year = "(?P<month>%s) +(?P<year>[0-9]{4})$" % monthstr

        # treenode-data-regex EXTRACTORS
        self.dt = "^(?P<fday>[0-9]{1,2})( *[–-] *[0-9]{1,2})? +?(?P<month>%s).*" % monthstr
        self.title = [
            "(?P<title>.+?)(: *\(.*?[0-9]+[. ]+dk.*?\)|\([^\(]*?[0-9]+[. ]+dk.*?\): *|:$)",
            "(?P<title>.+?): +"]
        self.scheme = [
            "(: *\(.*?[0-9]+[. ]+dk.*?\)|\([^\(]*?[0-9]+[. ]+dk.*?\): *)(?P<scheme>.+)",
            ": +(?P<scheme>.+)"]
        self.length = "(?P<length>\([^\)]*?[0-9]+[. ]+dk[^\)]*\))"

        # proper tree model representation with treenode-title-regex SEARCHERS
        # format: [(level, typ, copies, parse regex, [greedy]), ..]
        self.tree = [
            (0, tmodata.MNode, 1,
                "^([0-9]{1,2})( *[–-] *[0-9]{1,2})? +?(%s).*" % monthstr),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            (1, tmodata.FNode, 3,
                "^(TANRI’NIN SÖZÜNDEKİ HAZİNELER|"
                "TARLA HİZMETİNDE KENDİNİZİ GELİŞTİRİN|"
                "HIRİSTİYANLAR OLARAK YAŞAM TARZIMIZ)$"),
            (2, tmodata.JNode, (1, 5),
                "^"+bullet, True),
            (1, tmodata.JNode, 2,
                "^"+bullet),
            ]

#=============================================================================#
# Registered tree models (use correct language codes!)

tp_models = {
    "en": TPM_LMM_en,
    "de": TPM_LMM_de,
    "pt": TPM_LMM_pt,
    "tr": TPM_LMM_tr,
    }

lang_synonyms = {
    "jw-tpo": "pt",
    }

#=============================================================================#

class TreeParserError(Exception):
    """Represents an tree parser error"""
    pass


class TreeParserNode:
    def __init__(self, typ=None, regex=None, optional=False, greedy=False):
        """
        Represents a tree parser node.
        typ = have to be an instance of tmodata.BaseNode or one of its
              inherited classes
        regex = a compiled regular expression. With it the node will be proofed
                for machting
        optional = True or False, whether it is optional or obligate
        greedy = if True, the node is greedy. It has only an affect when also
                 'optional' is True.
        """
        self.typ = typ
        self.regex = regex
        self.optional = optional
        self.greedy = optional and greedy

        # additional attributes
        self.linked_obj = None  # will be filled later depend to typ
        self.parent = None
        self.children = []
        self.pos = 0  # position in parents children

    def __iter__(self):
        """Iter through all nodes"""
        return self.iter_nextnodes()

    def __repr__(self):
        s = "TreeParserNode(typ={}, pos={}, pattern={!r})".format(
            self.typ.__name__, self.pos, self.regex.pattern)
        return s

    def iter_childnodes(self):
        """Iter through all child nodes"""
        for node in self.children:
            yield node

    def iter_rightnodes(self):
        """Iter through all right nodes"""
        node = self.rightnode()
        while node:
            yield node
            node = node.rightnode()

    def iter_leftnodes(self):
        """Iter through all left nodes"""
        node = self.leftnode()
        while node:
            yield node
            node = node.leftnode()

    def iter_nextnodes(self):
        """Iter through all next nodes"""
        node = self.nextnode()
        while node:
            yield node
            node = node.nextnode()

    def rightnode(self, optionals=True):
        """
        Return the next right node or None if there is none.
        optionals = If True, consider optional nodes, too
        """
        try:
            node = self.children[0]
            if optionals or not node.optional:
                return node
        except IndexError:
            return

    def leftnode(self, optionals=True):
        """
        Return the next left node or None if there is none.
        optionals = If True, consider optional nodes, too
        """
        if self.parent:
            try:
                node = self
                while True:
                    node = self.parent.children[node.pos+1]
                    if optionals or not node.optional:
                        return node
            except IndexError:
                return self.parent.leftnode(optionals)

    def nextnode(self, optionals=True):
        """
        Return the next node or None if there is none.
        optionals = If True, consider optional nodes, too
        """
        node = self.rightnode(optionals)
        if node:
            return node
        return self.leftnode(optionals)

    def get_index(self):
        """Get the index of the current node"""
        index = ()
        node = self
        while node:
            index = (node.pos,) + index
            node = node.parent
        return index

    def set_linked_obj(self, obj):
        """
        Link a object to this node. The object have to be an instance of
        tmodata.BaseNode or one of its inherited classes.
        """
        self.linked_obj = obj

    def add_child(self, node):
        """Add a child node to this node"""
        node.parent = self
        node.pos = len(self.children)
        self.children.append(node)

    def is_same_regex(self, node):
        """Returns True if the given node have the same pattern"""
        attr1 = (self.regex.pattern, self.regex.flags)
        attr2 = (node.regex.pattern, node.regex.flags)
        return (attr1 == attr2)

    def is_match(self, text):
        """Returns True if the given text match this node"""
        return re_search(self.regex, text)


class TreeParser:
    def __init__(self, treemodel):
        """
        Represents a tree parser. It match the given lines with a given
        tree model and links the objects in a proper way together.
        treemodel = one of its registered tree models in this modul
        """
        self.treemodel = treemodel

        self.__tree = None

    def __reset(self):
        """Reset the tree parser to its initial state"""
        self.__tree = TreeParserNode()
        self.__gen_tree(self.__tree, self.treemodel.tree)

    def __gen_tree(self, parent, tree, curlevel=0):
        """Generate the initial tree dependent on the treemodel"""
        for index, data in enumerate(tree):
            if len(data) == 4:
                level, typ, copies, pattern = data
                greedy = False
            else:
                level, typ, copies, pattern, greedy = data

            # set copies scope; can be (max) or (min, max)
            if isinstance(copies, int):
                copies = (copies, copies)

            # error, if object level is negative
            if level < 0:
                raise TreeParserError("Illegal level: {}!".format(level))

            # error, if index is 0 and object level > curlevel
            elif not index and level > curlevel:
                raise TreeParserError(
                    "Illegal initial level: {}!".format(level))

            # build tree recursive
            elif level == curlevel:
                for copy in range(copies[1]):
                    node = TreeParserNode(typ,
                        get_compiled_pattern(pattern),
                        copy >= copies[0], greedy)
                    parent.add_child(node)

                    # jump to deeper level
                    rest = tree[index+1:]
                    if rest:
                        nextlevel = rest[0][0]
                        if nextlevel > curlevel+1:
                            raise TreeParserError(
                                "Illegal level jump from {} to {}!".format(
                                curlevel, nextlevel))
                        elif nextlevel > curlevel:
                            self.__gen_tree(node, rest, curlevel+1)

            # break and return, if object level lower than current level
            elif level < curlevel:
                return

            # continue in any other case
            else:
                pass

    def __walk_node(self, node, lines, greedy_mode=True):
        """
        Walk to the given TreeParserNode and try matching the given lines.
        This method is a generator function yielding a tuple
        like (node, line, ismatch).
        greedy_mode = True or False; set the greedy mode for a walk.
                      If 'greedy' is allowed and a node is greedy, the optional
                      nodes are used (if matching) as long as the remaining
                      lines match the entire remaining tree.
                      If this mode is False, the optional nodes are only used,
                      before the next none-optional left node is matching the
                      same line.
                      Caution: The greedy mode can intensely increase the
                      runtime!
        """
        precedingnode = None
        while node:
            # walk throughout the given lines and try matching
            for lineno, line in enumerate(lines):

                # match greedy; consider the entire remaining tree
                if greedy_mode and node.greedy:
                    if node.is_match(line):
                        postnode = node.leftnode(optionals=False)
                        if postnode:
                            try:
                                # check greediness to remaining tree
                                for data in self.__walk_node(
                                     postnode, lines[lineno+1:], False):
                                    pass
                            except TreeParserError:
                                precedingnode = None  # set to None!
                                node = postnode
                                break
                        break

                # match optional; consider until the next none-optional left node
                elif node.optional:
                    postnode = node.leftnode(optionals=False)
                    if postnode and postnode.is_match(line):
                        node = postnode
                        break
                    elif node.is_match(line):
                        break

                # match normal; consider only the current node
                elif node.is_match(line):
                    break

            # node wasn't match in remain lines
            else:
                if not node.optional:
                    raise TreeParserError("Tree model doesn't match! It "
                    "stops at node: {}".format(node))

                # choose next unequal (regarding the pattern) left node
                leftnode = node.leftnode()
                while leftnode and leftnode.is_same_regex(node):
                    leftnode = leftnode.leftnode()
                node = leftnode
                continue

            # do final steps for this node position
            if precedingnode:
                # yield trailing lines to the preceding node
                for trailingline in lines[:lineno]:
                    yield precedingnode, trailingline, False

                # yield current line to the new matching node
                yield node, line, True

                # prepare for the next iteration
                precedingnode = node
                lines = lines[lineno+1:]
                node = node.nextnode()
            else:
                precedingnode = node

        # yield trailing lines to the preceding node
        if precedingnode and lines:
            for trailingline in lines:
                yield precedingnode, trailingline, False

    def __extract_dt(self, text):
        """
        Extract and returns the datetime from the given text. The year is
        determined to the nearest year.
        """
        match = re_search(self.treemodel.dt, text)
        if not match:
            return datetime.datetime.today()

        # detect month
        monthname = match.group("month")
        for i, m in enumerate(self.treemodel.months):
            if re_search(m, monthname):
                month = i+1
                break
        else:
            raise TreeParserError("Couldn't detect month!")

        # detect day
        fday = int(match.group("fday"))

        # By default the year is detected in dependence to current date. The
        # result is a date whose day and month combination is nearest to today.
        # It checks last, current and next year for detecting.
        today = datetime.datetime.today()
        dates = []  # list of tuple like [(diff to today, dt), ..]
        for diff in (-1, 0, 1):
            try:
                dt = datetime.datetime(today.year+diff, month, fday)
                dates.append((abs((dt-today).days), dt))
            except ValueError as err:
                if not (month == 2 and fday == 29):
                    raise err  # pass error if date isn't 29.February

        # right weekday, time and maybe year has to correct later
        return min(dates)[1]

    def __extract_title(self, text, with_length=False):
        """
        Extract and returns the title from the given text.
        with_length = if is True, add length to title, if there is one
        """
        match = re_search(self.treemodel.title, text)
        if match:
            title = match.group("title")
        else:
            title = text
        title = title.lstrip(bullet)  # remove possible bullet
        length = self.__extract_length(text)
        title = title.replace(length, "").strip()
        if with_length:
            title += " " + length
        return title

    def __extract_length(self, text, remove_brackets=False):
        """
        Extract and returns the length from the given text.
        remove_brackets = if True, remove leading/trailing brackets '([{}])'
                          and spaces from the string
        """
        match = re_search(self.treemodel.length, text)
        if not match:
            return ""

        length = match.group("length").strip()
        if remove_brackets:
            length = length.strip("([{}]) ")
        return length

    def __extract_scheme(self, text, with_length=False):
        """
        Extract and returns the scheme from the given text.
        with_length = if is True, add length to scheme, if there is one
        """
        match = re_search(self.treemodel.scheme, text)
        if not match:
            return ""

        length = self.__extract_length(text)
        scheme = match.group("scheme").replace(length, "").strip()
        if with_length:
            scheme += " " + length
        return scheme

    def __extend_scheme(self, obj, text, sep="\n"):
        """
        Extend the object scheme with the given text.
        sep = a string to separate the extending string from the existing one
        """
        text = text.rstrip()
        if text:
            if obj.scheme and sep:
                obj.scheme += sep
            obj.scheme += text

    #=========================================================================#

    def parse(self, lines):
        """
        Parse the given lines with the initial treemodel. Returns a list of
        the parsed root objects.
        """
        self.__reset()

        # do parsing
        node = self.__tree.nextnode()
        for node, line, ismatch in self.__walk_node(node, lines):
            if ismatch:
                # create new object according to the current tree model
                # position and fill it with data
                if node.typ == tmodata.MNode:
                    linked_obj = node.typ(
                        dt=self.__extract_dt(line),
                        title=self.__extract_title(line),
                        scheme=self.__extract_scheme(line),
                        length=self.__extract_length(line, True))
                else:
                    linked_obj = node.typ(
                        title=self.__extract_title(line),
                        scheme=self.__extract_scheme(line),
                        length=self.__extract_length(line, True))

                # link new object properly to the node
                node.set_linked_obj(linked_obj)
                if node.parent:
                    parentobj = node.parent.linked_obj
                    if parentobj:
                        parentobj.add_child(linked_obj)

            # if node has already a linked object, add preceding lines to scheme
            elif node.linked_obj is not None:
                self.__extend_scheme(node.linked_obj, line)

        # return the topmost linked objects
        topmost = [node.linked_obj for node in self.__tree.iter_childnodes()
            if node.linked_obj is not None]
        return topmost

    def test(self):
        """Just for testing"""
        c = 0
        node = self.__tree.nextnode()
        while node:
            index = node.get_index()
            print(node.get_index(), node.typ, node.optional, node.greedy)
            node = node.nextnode()
            c += 1
        print("Finish {} objects!".format(c))

#=============================================================================#

class EpubPageParserStop(Exception):
    """Represents an epub page parser stop"""
    pass


class EpubPageParser(html.parser.HTMLParser):
    def __init__(self, stopper=None, marker=None):
        """
        It represents a specified XHTML parser, doing following things:
         - Extract text inside body tag
         - Sequences of whitespace will collapse into a single whitespace
         - Replace non-breaking spaces (\u00A0) with normal spaces
         - Remove leading and trailing whitespaces
         - Remove empty lines

        stopper = a function, taking three args (parser, tag, attrs). If it
                  returns True, the parsing is stoped after the current level
                  is processed.
        marker = a function, taking three args (parser, tag, attrs). If it
                 returns a marker, that will be added ahead to the current data
        """
        super().__init__()
        self._stopper = stopper
        self._marker = marker

        self._buf = []
        self._taglevel = 0  # the current tag level
        self._tagpath = []  # the current tag path
        self._tagstop = None  # the level where the parser stops
        self._tagmark = None  # current active marker or None
        self._taghide = None  # the level where the parser hides output
        self._tagbody = None  # True if inside body tag, else False

        self._hidetags = ["head", "script", "style", "title"]
        self._blockleveltags = ["p", "br", "div", "h1", "h2", "h3", "h4", "h5",
            "h6", "ul", "ol", "li", "table", "hr", "blockquote"]

    def is_stopp(self):
        """Returns True if the parser shall stop"""
        return self._tagstop == self._taglevel

    def is_mark(self):
        """Returns True if a marker is currently active"""
        return bool(self._tagmark)

    def is_hide(self):
        """Returns True if the current level is hide"""
        return not self._tagbody or \
            (self._taghide is not None and self._taglevel >= self._taghide)

    def handle_starttag(self, tag, attrs):
        """Overridden method. See python base class for more details"""
        self._taglevel += 1
        self._tagpath.append(tag)

        if self._stopper:
            if self._stopper(self, tag, attrs):
                self._tagstop = self._taglevel

        if tag == "body":
            self._tagbody = True

        if not self.is_hide():
            if tag in self._hidetags:
                self._taghide = self._taglevel
            elif tag in self._blockleveltags:
                self._buf.append("\n")

            if self._marker and not self.is_mark():
                self._tagmark = self._marker(self, tag, attrs)

    def handle_startendtag(self, tag, attrs):
        """Overridden method. See python base class for more details"""
        if not self.is_hide() and tag == "br":
            self._buf.append("\n")

    def handle_endtag(self, tag):
        """Overridden method. See python base class for more details"""
        if self.is_hide() and tag in self._hidetags:
            self._taghide = None
        elif tag in self._blockleveltags:
            self._buf.append("\n")

        if tag == "body":
            self._tagbody = None

        if self.is_stopp():
            raise(EpubPageParserStop)

        self._taglevel -= 1
        if self._tagpath:
            self._tagpath.pop()

    def handle_data(self, text):
        """Overridden method. See python base class for more details"""
        if not self.is_hide() and text:
            text = correct_whitespaces(text)
            if self.is_mark():
                text = self._tagmark + text.lstrip()
                self._tagmark = None
            self._buf.append(text)

    def handle_entityref(self, name):
        """Overridden method. See python base class for more details"""
        if not self.is_hide() and name in html.entities.name2codepoint:
            value = html.entities.name2codepoint[name]
            self._buf.append(chr(value))

    def handle_charref(self, name):
        """Overridden method. See python base class for more details"""
        if not self.is_hide():
            value = int(name[1:], 16) if name.startswith("x") else int(name)
            self._buf.append(chr(value))

    def get_text(self):
        """Returns the extracted text from the processed xhtml code"""
        return re.sub(r"\s*\n+\s*", "\n", "".join(self._buf), flags=_std_flags)


class EpubImporterError(Exception):
    """Represents an epub importer error"""
    pass


class EpubImporter:
    def __init__(self, fname):
        """
        It represents an specified Epub importer, doing following things:
            - detect a registered treemodel dependent to the epub file lang
            - search, extract and parse the relevant pages dependent to the
              treemodel conditions

        fname =  the filename of the epub file
        """
        self.fname = fname
        self.__load()  # load metadata and pages

    def __repr__(self):
        """Returns a snapshot of the imported epub file"""
        snapshot = ["[{}]\n{}".format(obj.dt.date(), obj.get_snapshot(True))
            for obj in self.get_meetings()]
        return "\n".join(snapshot)

    def __read_zarchive(self, name, zarchive):
        """Read the name from the given open zip archive"""
        try:
            return zarchive.read(name)
        except KeyError:
            raise EpubImporterError("Can not find file {!r}".format(name))

    def __strip_ns(self, name):
        """Strip the name space from the given tag name"""
        return name.split("}")[-1]

    def __get_page_str(self, page):
        """Returns the given page as text string depend to its encoding"""
        find_xml_encoding = get_compiled_pattern(
            b'\<\? *xml +version.+?encoding *= *"(?P<enc>.+?)".*?\?\>',
            re.I|re.S)

        match = find_xml_encoding.search(page[:256])  # search fist 256 bytes

        encoding = "utf-8"
        if match:
            encoding = match.group("enc").decode()
        return page.decode(encoding)

    def __get_text2page(self, xhtml):
        """Returns the extracted text to the given xhtml code"""
        # stop at id='section4' and ignore extra stuff below
        stopper = (lambda p, t, a: dict(a).get("id") == "section4")

        # mark first-order <li> elements with a bullet
        marker = (lambda p, t, a: bullet
            if t == "li" and p._tagpath.count("li") == 1 else None)

        parser = EpubPageParser(stopper, marker)
        try:
            parser.feed(xhtml)
            parser.close()
        except EpubPageParserStop:
            pass
        return parser.get_text()

    def __read_pages(self, zarchive):
        """"
        The XML reading processes; returns a tuple like (metadata, pages).
        It is restricted to ignore all xml namespaces. All tags are treated
        as namesspace independent. It should be enough for the subsequent
        operations.
        Following things doing for Page names and Metadata values:
         - Sequences of whitespace will collapse into a single whitespace
         - Replace non-breaking spaces (\u00A0) with normal spaces
         - Remove leading and trailing whitespaces
        zarchive = the opened zip archive object for reading
        """
        # read in CONTAINER.XML and get container file (opf)
        metainf = self.__read_zarchive("META-INF/container.xml", zarchive)
        tree = xml.etree.ElementTree.fromstring(metainf)

        containerfile = None
        for elem in tree.iter():
            tag = self.__strip_ns(elem.tag)
            if tag == "rootfile" and elem.get("media-type") == \
                 "application/oebps-package+xml":
                containerfile = elem.get("full-path")
                containerdir = posixpath.dirname(containerfile)
                break
        debug("[CONTAINER FILE]\n{}".format(containerfile))

        # read in CONTAINER FILE (OPF) and get metadata and navigation file
        container = self.__read_zarchive(containerfile, zarchive)
        tree = xml.etree.ElementTree.fromstring(container)

        navfile = None
        metadata = {}  # values are lists of values!
        for elem in tree.iter():
            tag = self.__strip_ns(elem.tag)
            if tag == "metadata":
                for celem in elem.iter():
                    value = correct_whitespaces(str(celem.text), True)
                    ctag = self.__strip_ns(celem.tag)
                    values = metadata.setdefault(ctag, [])
                    values.append(value)
            elif tag == "manifest":
                for celem in elem.iter():
                    ctag = self.__strip_ns(celem.tag)
                    if ctag == "item" and celem.get("media-type") == \
                         "application/xhtml+xml" and \
                         celem.get("properties") == "nav":
                            navfile = posixpath.join(containerdir,
                                urllib.parse.unquote(celem.get("href")))
                            break
                break
        debug("[NAVIGATION FILE]\n{}".format(navfile))
        debug("[METADATA]\n{!s}".format(metadata))

        # read in NAVIGATION FILE and get pages
        nav = self.__read_zarchive(navfile, zarchive)
        tree = xml.etree.ElementTree.fromstring(nav)

        pages = []
        for elem in tree.iter():
            tag = elem.tag.split("}")[-1]
            if tag == "nav":
                for a, v in elem.attrib.items():
                    if self.__strip_ns(a) == "type" and v == "toc":
                        break  # tag contain pages
                else:
                    continue  # wrong tag

                for celem in elem.iter():
                    ctag = self.__strip_ns(celem.tag)
                    if ctag == "a":
                        subtext = "".join(celem.itertext())
                        value = correct_whitespaces(str(subtext), True)
                        pagefile = urllib.parse.unquote(celem.get("href"))
                        page = self.__read_zarchive(
                            posixpath.join(containerdir, pagefile),
                            zarchive)
                        pages.append((value, self.__get_page_str(page),
                            pagefile))
                break

        return metadata, pages

    def __load(self):
        """Load the given epub file and fill metadata and pages"""
        debug("[EPUB FILE]\n{}".format(self.fname))
        self.pages = []  # holds the founded relevant pages
        self.metadata = {}  # a dict like {tag:[values], ..}

        with zipfile.ZipFile(self.fname, "r") as zarchive:
            self.metadata, self.pages = self.__read_pages(zarchive)

    def get_metadata(self):
        """Returns the metadata of the epubfile"""
        return self.metadata

    def get_meetings(self, lang=""):
        """
        Gets the meetings from epub file in dependence to the detected
        treemodel according the epub language. If no registered treemodel is
        found an error is raised. Returns the imported meetings.
        lang = the language; if not given, it will be auto detected
        """
        # if no language given, auto detect it from the epub file
        if not lang:
            lang = self.metadata.get("language", ["en"])[0]  # default is en

        # choose/detect tree model to language
        lang = lang_synonyms.get(lang, lang)
        treemodel_cls = tp_models.get(lang)
        debug("[CHOOSEN PARSER LANG]\n{}".format(lang))
        if treemodel_cls is None:
            raise TreeParserError("No tree model found for language <{}> in "
                "file '{}'".format(lang, os.path.basename(self.fname)))
        treemodel = treemodel_cls()

        # Define a second treemodel (is always english). It will be used for
        # year and page detecting, because of partially lacking title-/name-
        # translations from English to the destination language in epub file.
        treemodel2 = None
        if lang != "en":
            treemodel2 = tp_models.get("en")()  # for second check

        def page_checker(tm_attr, name):
            """Check given name to given treemodel(s) regex attribute"""
            for tm in (treemodel, treemodel2):
                if tm:
                    regex = getattr(tm, tm_attr)
                    match = re_search(regex, name)
                    if match:
                        return match

        # parse relevant pages dependent to the treemodel conditions
        year = None
        meetings = []
        treeparser = TreeParser(treemodel)
        for name, page, pagefile in self.pages:
            debug("[PAGE FILE]\n{} [{}]".format(pagefile, name))

            # parse title page (have to exist before week pages); try to detect
            # the publication year
            if not year and not meetings:
                match = page_checker("year", name)
                if match:
                    year = int(match.group("year"))
                    continue

            # parse week pages; try to detect the weekly agenda
            if page_checker("name", name):
                text = self.__get_text2page(page)
                debug("[PAGE TEXT]\n{}".format(text))
                for meeting in treeparser.parse(text.splitlines()):
                    if not isinstance(meeting, tmodata.MNode):
                        raise EpubImporterError("Root object must be an "
                            "instance of tmodata.MNode")
                    meetings.append(meeting)

        # if no year was found in pages, try to detect year from title tag
        if not year:
            match = page_checker("year", self.metadata.get("title", "")[0])
            if match:
                year = int(match.group("year"))

        # reset year from detected epub file year
        if year:
            for meeting in meetings:
                meeting.dt = meeting.dt.replace(year=year)

        # check problems and raise an error if necessary
        if not year:
            raise EpubImporterError("Could not find a year specification in "
                "file '{}'!".format(os.path.basename(self.fname)))
        if not meetings:
            raise EpubImporterError("File '{}' could not be verified!".format(
                os.path.basename(self.fname)))

        weeks = get_weeks2month(meetings[0].dt.year, meetings[0].dt.month)
        if len(meetings) != len(weeks):
            raise EpubImporterError("Incorrect number of weeks in file '{}': "
                "Only {} of {} weeks could be verified!".format(
                os.path.basename(self.fname), len(meetings), len(weeks)))

        return meetings


#=============================================================================#

if __name__ == "__main__":
    debug("", truncate=True)
    # TEST
    path = os.path.expanduser(r"test\meeting workbooks")
    # path = os.path.expanduser(r"~\Downloads\meeting workbooks")

    epubfiles = []
    # epubfiles += glob.glob(path + r"\en\*2018*.epub")
    # epubfiles += glob.glob(path + r"\de\*2018*.epub")
    #epubfiles += glob.glob(path + r"\tk\*.epub")
    #epubfiles += glob.glob(path + r"\pt_BR\*.epub")
    #epubfiles += glob.glob(path + r"\pt\*.epub")

    for epubfile in epubfiles:
        print(EpubImporter(epubfile))
        print("="*79)


