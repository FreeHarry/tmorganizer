# ============================================================================ #
# Author and Copyright © 2016-2023 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Contains a tree parser that will analyzing a given text according to a given
tree model and building a corresponding tree.
"""

import datetime
import logging

from tmorganizer.core import units
from tmorganizer.parsing import models

logger = logging.getLogger(__name__)

# The available node match states when comparing the tree model against the
# given data lines.
NODE_FIRSTLINE_MATCH = 0
NODE_SUBLINE_MATCH = 1
NODE_MISS_MATCH = 2


class TreeParserError(Exception):
    """Represents an tree parser error"""

    pass


class TreeParserNode:
    def __init__(self, typ=None, regex=None, optional=False, greedy=False):
        """
        Represents a tree parser node.
        typ = have to be an instance of Node or one of its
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

        # Additional attributes
        self.linked_obj = None  # will be filled later depend to typ
        self.parent = None
        self.children = []
        self.pos = 0  # position in parents children

    def __iter__(self):
        """Iter through all nodes"""
        return self.iter_nextnodes()

    def __repr__(self):
        typ = self.typ.__name__ if self.typ is not None else None
        regex = self.regex.pattern if self.regex is not None else None
        s = "TreeParserNode(typ={}, pos={}, pattern={!r})".format(
            typ, self.pos, regex
        )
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
                    node = self.parent.children[node.pos + 1]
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
        Node or one of its inherited classes.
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
        return attr1 == attr2

    def is_match(self, text):
        """Returns True if the given text match this node"""
        return models.mbase.re_search(self.regex, text)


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
        """Generate the initial tree dependent on the tree model"""
        for index, data in enumerate(tree):
            if len(data) == 4:
                level, typ, copies, pattern = data
                greedy = False
            else:
                level, typ, copies, pattern, greedy = data

            # Set copies scope; can be (max) or (min, max)
            if isinstance(copies, int):
                copies = (copies, copies)

            # Error, if object level is negative
            if level < 0:
                raise TreeParserError("Illegal level: {}!".format(level))

            # Error, if index is 0 and object level > curlevel
            elif not index and level > curlevel:
                raise TreeParserError(
                    "Illegal initial level: {}!".format(level)
                )

            # Build tree recursive
            elif level == curlevel:
                for copy in range(copies[1]):
                    node = TreeParserNode(
                        typ,
                        models.mbase.get_compiled_pattern(pattern),
                        copy >= copies[0],
                        greedy,
                    )
                    parent.add_child(node)

                    # Jump to deeper level
                    rest = tree[index + 1 :]
                    if rest:
                        nextlevel = rest[0][0]
                        if nextlevel > curlevel + 1:
                            raise TreeParserError(
                                "Illegal level jump from {} to {}!".format(
                                    curlevel, nextlevel
                                )
                            )
                        elif nextlevel > curlevel:
                            self.__gen_tree(node, rest, curlevel + 1)

            # Break and return, if object level lower than current level
            elif level < curlevel:
                return

            # Continue in any other case
            else:
                pass

    def __walk_node(self, node, lines, greedy_mode=True):
        """
        Walk to the given TreeParserNode and try matching the given lines. This
        method is a generator function yielding a tuple like (node, line,
        match_state).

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
            # Walk throughout the given lines and try matching
            for lineno, line in enumerate(lines):
                # Match greedy; consider the entire remaining tree
                if greedy_mode and node.greedy:
                    if not node.is_match(line):
                        continue

                    postnode = node.leftnode(optionals=False)
                    if not postnode:
                        break

                    # Check greediness to remaining tree
                    for *pre_items, node_state in self.__walk_node(
                        postnode, lines[lineno + 1 :], False
                    ):
                        if node_state == NODE_MISS_MATCH:
                            precedingnode = None  # set to None!
                            node = postnode
                    break

                # Match optional; consider until the next none-optional left
                # node
                elif node.optional:
                    postnode = node.leftnode(optionals=False)
                    if postnode and postnode.is_match(line):
                        node = postnode
                        break
                    elif node.is_match(line):
                        break

                # Match normal; consider only the current node
                elif node.is_match(line):
                    break

            # Node wasn't match in remain lines
            else:
                if not node.optional:
                    # Stop walking. The tree model doesn't match/fit completely.
                    # We will reject also all trailing/subsequent lines because
                    # it is not possible to find the proper end of this object.
                    yield node, line, NODE_MISS_MATCH
                    break

                # Choose next unequal (regarding the pattern) left node
                leftnode = node.leftnode()
                while leftnode and leftnode.is_same_regex(node):
                    leftnode = leftnode.leftnode()
                node = leftnode
                continue

            # Do final steps for this node position
            if precedingnode:
                # Yield trailing/subsequent lines to the preceding node.
                for trailingline in lines[:lineno]:
                    yield precedingnode, trailingline, NODE_SUBLINE_MATCH

                # Yield current line to the new matching node
                yield node, line, NODE_FIRSTLINE_MATCH

                # Prepare for the next iteration
                precedingnode = node
                lines = lines[lineno + 1 :]
                node = node.nextnode()
            else:
                precedingnode = node

        # Yield trailing/subsequent lines to the preceding node.
        if precedingnode and lines:
            for trailingline in lines:
                yield precedingnode, trailingline, NODE_SUBLINE_MATCH

    def __extract_dt(self, text, year):
        """
        Extract and returns the datetime from the given text and
        year definition.
        """
        match = models.mbase.re_search(self.treemodel.dt, text)
        if not match:
            return datetime.datetime.today()

        # Detect the month number between 1 and 12
        month = None
        monthname = match.group("month")
        if monthname:
            for i, m in enumerate(self.treemodel.months):
                if models.mbase.re_search(m, monthname):
                    month = i + 1
                    break
        if month is None:
            raise TreeParserError("Couldn't detect month!")

        # Detect day
        firstweekday = int(match.group("firstweekday"))

        # Build datetime object
        # Weekday and time adaptions have to make later.
        dt = datetime.datetime(year, month, firstweekday)
        return dt

    def __extract_title(self, text):
        """Extract and returns the title from the given text"""
        match = models.mbase.re_search(self.treemodel.title, text)
        if match:
            title = match.group("title")
        else:
            title = text

        # Remove and reject bullet, length and study definition
        title = title.lstrip(models.mbase.BULLET)  # remove possible bullet
        length = self.__extract_length(text)
        title = title.replace(length, "").strip()
        study = self.__extract_study(text)
        title = title.replace(study, "").strip()
        return title

    def __extract_scheme(self, text):
        """Extract and returns the scheme from the given text"""
        match = models.mbase.re_search(self.treemodel.scheme, text)
        if not match:
            return ""
        scheme = match.group("scheme")

        # Remove and reject length and study definition
        length = self.__extract_length(text)
        scheme = scheme.replace(length, "").strip()
        study = self.__extract_study(text)
        scheme = scheme.replace(study, "").strip()
        return scheme

    def __extract_length(self, text, group=0):
        """
        Extract and returns the length from the given text. The return value
        depends on the type of the ``group`` argument corresponds to it.
        group = the group of the match whose results should returned. It
                can be int, string or list.
        """
        as_list = isinstance(group, list)
        match = models.mbase.re_search(self.treemodel.length, text)
        if not match:
            if as_list:
                return [""] * len(group)
            return ""

        if as_list:
            return [match.group(g).strip() for g in group]
        return match.group(group).strip()

    def __extract_study(self, text, group=0):
        """
        Extract and returns the length from the given text. The return value
        depends on the type of the ``group`` argument corresponds to it.
        group = the group of the match whose results should returned. It
                can be int, string or list.
        """
        as_list = isinstance(group, list)
        match = models.mbase.re_search(self.treemodel.study, text)
        if not match:
            if as_list:
                return [""] * len(group)
            return ""

        if as_list:
            return [match.group(g).strip() for g in group]
        return match.group(group).strip()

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

    # ========== #

    def parse(self, lines, year, study_src, allow_uncomplete=False):
        """
        Parse the given lines with the initial tree model. Date definitions
        inside will be set relative to the given year. Returns a list of the
        parsed root objects.
        """
        self.__reset()
        topnodes = []

        # Do parsing
        node = self.__tree.nextnode()
        for node, line, node_state in self.__walk_node(node, lines):
            if node_state == NODE_MISS_MATCH:
                # Node parsing stopped; the tree model doesn't match completely
                logger.warning(
                    "Tree model doesn't match completely! It "
                    "stops at {}".format(node)
                )
                if allow_uncomplete:
                    break
                return topnodes
            elif node_state == NODE_FIRSTLINE_MATCH:
                # Create new object according to the current tree model
                # position and fill it with data
                if node.typ == units.MNode:
                    linked_obj = node.typ(
                        dt=self.__extract_dt(line, year),
                        title=self.__extract_title(line),
                        scheme=self.__extract_scheme(line),
                        length=self.__extract_length(line, "length"),
                    )
                else:
                    linked_obj = node.typ(
                        title=self.__extract_title(line),
                        scheme=self.__extract_scheme(line),
                        length=self.__extract_length(line, "length"),
                    )
                    if node.typ == units.JNode:
                        study = int(self.__extract_study(line, "num") or 0)
                        if study and study_src:
                            # Current default publication is 'th'
                            linked_obj.set_study_id((study_src, study))

                # Link new object properly to the node
                node.set_linked_obj(linked_obj)
                if node.parent:
                    parentobj = node.parent.linked_obj
                    if parentobj:
                        parentobj.add_child(linked_obj)

            # If node has already a linked object, we will add the
            # trailing/subsequent lines to scheme.
            elif node.linked_obj is not None:
                self.__extend_scheme(node.linked_obj, line)

        # Return the topmost object (`units.Node`) from the linked objects
        for node in self.__tree.iter_childnodes():
            if node.linked_obj is not None:
                # Determine and fix the assignment type to the top node
                # and all its children.
                self.treemodel.determine_atype(node.linked_obj)
                topnodes.append(node.linked_obj)

        return topnodes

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
