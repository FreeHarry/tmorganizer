# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""A tree parser: matches text to a tree model and builds the node tree."""

from __future__ import annotations

import datetime
import logging
import re
from typing import TYPE_CHECKING

from tmorganizer.core import units
from tmorganizer.parsing import pbase

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tmorganizer.parsing.models_2016 import mbase as mbase16
    from tmorganizer.parsing.models_2024 import mbase as mbase24

    type TreeModel = mbase16.TPM_LMM_Base | mbase24.TPM_LMM_Base

logger = logging.getLogger(__name__)

# The available node match states when comparing the tree model against the
# given data lines.
NODE_FIRSTLINE_MATCH = 0
NODE_SUBLINE_MATCH = 1
NODE_MISS_MATCH = 2


class TreeParserError(Exception):
    """Represents an tree parser error."""

    pass


def _regex_key(regex: re.Pattern[str] | list | None) -> object:
    """Return a comparable key for a compiled pattern."""
    if isinstance(regex, re.Pattern):
        return (regex.pattern, regex.flags)
    return regex


class TreeParserNode:
    def __init__(
        self,
        typ: type[units.Node] | None = None,
        regex: re.Pattern[str] | list[str] | None = None,
        optional: bool = False,
        greedy: bool = False,
        splitter: re.Pattern[str] | None = None,
        cleaner: re.Pattern[str] | None = None,
    ) -> None:
        """Represents a tree parser node.

        :param typ: have to be an instance of units.*Node.
        :param regex: a compiled regular expression, used to proof the node is
            machting.
        :param optional: True or False, whether it is optional or obligate.
        :param greedy: if True, the node is greedy. It has only an affect when
            also 'optional' is True.
        :param splitter: a compiled regular expression, used to split the
            founded node into multiple nodes.
        :param cleaner: an optional compiled regular expression, used to clean
            unwanted chars within the node title.
        """
        self.typ = typ
        self.regex = regex
        self.optional = optional
        self.greedy = optional and greedy
        self.splitter = splitter
        self.cleaner = cleaner

        # Additional attributes
        self.linked_objs: list[units.Node] = []  # filled later, by typ
        self.parent: TreeParserNode | None = None
        self.children: list[TreeParserNode] = []
        self.pos = 0  # position in parents children

    def __iter__(self) -> Iterator[TreeParserNode]:
        """Iter through all nodes."""
        return self.iter_nextnodes()

    def __repr__(self) -> str:
        typ = self.typ.__name__ if self.typ is not None else None
        s = f"TreeParserNode(typ={typ}, pos={self.pos}, pattern={self.regex!r})"
        return s

    def iter_childnodes(self) -> Iterator[TreeParserNode]:
        """Iter through all child nodes."""
        yield from self.children

    def iter_rightnodes(self) -> Iterator[TreeParserNode]:
        """Iter through all right nodes."""
        node = self.rightnode()
        while node:
            yield node
            node = node.rightnode()

    def iter_leftnodes(self) -> Iterator[TreeParserNode]:
        """Iter through all left nodes."""
        node = self.leftnode()
        while node:
            yield node
            node = node.leftnode()

    def iter_nextnodes(self) -> Iterator[TreeParserNode]:
        """Iter through all next nodes."""
        node = self.nextnode()
        while node:
            yield node
            node = node.nextnode()

    def rightnode(self, optionals: bool = True) -> TreeParserNode | None:
        """Return the next right node or None if there is none.

        :param optionals: If True, consider optional nodes, too.
        """
        try:
            node = self.children[0]
            if optionals or not node.optional:
                return node
        except IndexError:
            pass
        return None

    def leftnode(self, optionals: bool = True) -> TreeParserNode | None:
        """Return the next left node or None if there is none.

        :param optionals: If True, consider optional nodes, too.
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
        return None

    def nextnode(self, optionals: bool = True) -> TreeParserNode | None:
        """Return the next node or None if there is none.

        :param optionals: If True, consider optional nodes, too.
        """
        node = self.rightnode(optionals)
        if node:
            return node
        return self.leftnode(optionals)

    def get_index(self) -> tuple[int, ...]:
        """Get the index of the current node."""
        index: tuple[int, ...] = ()
        node: TreeParserNode | None = self
        while node:
            index = (node.pos, *index)
            node = node.parent
        return index

    def add_linked_obj(self, obj: units.Node) -> None:
        """Link a Node object to this node."""
        self.linked_objs.append(obj)

    def add_child(self, node: TreeParserNode) -> None:
        """Add a child node to this node."""
        node.parent = self
        node.pos = len(self.children)
        self.children.append(node)

    def is_same_regex(self, node: TreeParserNode) -> bool:
        """Returns True if the given node have the same pattern."""
        return _regex_key(self.regex) == _regex_key(node.regex)

    def is_match(self, text: str) -> re.Match[str] | None:
        """Returns the match if the given text matches this node."""
        if self.regex is None:
            return None
        return pbase.re_search(self.regex, text)


class TreeParser:
    def __init__(self, treemodel: TreeModel) -> None:
        """Represents a tree parser that matches lines to a tree model.

        The matching lines become linked node objects.

        :param treemodel: one of its registered tree models in this module.
        """
        self.treemodel = treemodel

        self.__tree = TreeParserNode()

    def __reset(self) -> None:
        """Reset the tree parser to its initial state."""
        self.__tree = TreeParserNode()
        self.__gen_tree(self.__tree, self.treemodel.tree)

    def __gen_tree(
        self,
        parent: TreeParserNode,
        tree: list[pbase.TPM_Pattern],
        curlevel: int = 0,
    ) -> None:
        """Generate the initial tree dependent on the tree model."""
        for index, data in enumerate(tree):
            (
                level,
                typ,
                copies,
                pattern,
                greedy,
                splitter,
                cleaner,
            ) = data.get_data()
            if typ != units.JNode and splitter is not None:
                raise TreeParserError(
                    f"Node splitting not allowed for nodes of type '{typ}'!"
                )

            # Set copies scope; can be (max) or (min, max)
            if isinstance(copies, int):
                copies = (copies, copies)

            # Error, if object level is negative
            if level < 0:
                raise TreeParserError(f"Illegal level: {level}!")

            # Error, if index is 0 and object level > curlevel
            elif not index and level > curlevel:
                raise TreeParserError(f"Illegal initial level: {level}!")

            # Build tree recursive
            elif level == curlevel:
                for copy in range(copies[1]):
                    node = TreeParserNode(
                        typ,
                        pbase.get_compiled_pattern(pattern),
                        copy >= copies[0],
                        greedy,
                        pbase.get_compiled_pattern(splitter),
                        pbase.get_compiled_pattern(cleaner),
                    )
                    parent.add_child(node)

                    # Jump to deeper level
                    rest = tree[index + 1 :]
                    if rest:
                        nextlevel = rest[0].level
                        if nextlevel > curlevel + 1:
                            raise TreeParserError(
                                "Illegal level jump from "
                                f"{curlevel} to {nextlevel}!"
                            )
                        elif nextlevel > curlevel:
                            self.__gen_tree(node, rest, curlevel + 1)

            # Break and return, if object level lower than current level
            elif level < curlevel:
                return

            # Continue in any other case
            else:
                pass

    def __walk_node(
        self,
        node: TreeParserNode | None,
        lines: list[str],
        greedy_mode: bool = True,
    ) -> Iterator[tuple[TreeParserNode, str, int]]:
        """Walk from *node* matching *lines*; yield (node, line, match_state).

        :param greedy_mode: True or False; set the greedy mode for a walk. If
            'greedy' is allowed and a node is greedy, the optional nodes are
            used (if matching) as long as the remaining nodes of tree model are
            matching the remaining lines. If this mode is False, the optional
            nodes are only used, before the next non-optional left node is
            matching the same line. Caution: The greedy mode can intensely
            increase the runtime!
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
                    for *_pre_items, node_state in self.__walk_node(
                        postnode, lines[lineno + 1 :], False
                    ):
                        if node_state == NODE_MISS_MATCH:
                            precedingnode = None  # set to None!
                            node = postnode
                    break

                # Match optional; consider until the next non-optional left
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

            # Node wasn't match in remain lines or there are no lines at all.
            else:
                if not node.optional:
                    # Stop walking. The tree model doesn't match/fit completely.
                    # We will reject also all trailing/subsequent lines because
                    # it is not possible to find the proper end of this object.
                    line = ""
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
                # Yield trailing/subsequent lines of the preceding node. Note
                # that the preceding node can also be the root node of the tree,
                # which means there can be lines before all other child nodes.
                for trailingline in lines[:lineno]:
                    yield precedingnode, trailingline, NODE_SUBLINE_MATCH

                # Yield current line of the new matching node
                yield node, line, NODE_FIRSTLINE_MATCH

                # Prepare for the next iteration
                precedingnode = node
                lines = lines[lineno + 1 :]
                node = node.nextnode()
            else:
                precedingnode = node

        # Yield trailing/subsequent lines of the preceding node.
        if precedingnode and lines:
            for trailingline in lines:
                yield precedingnode, trailingline, NODE_SUBLINE_MATCH

    def __extract_dt(self, text: str, year: int) -> datetime.datetime:
        """Extract and return the datetime from the given text and year."""
        match = pbase.re_search(self.treemodel.dt, text)
        if not match:
            return datetime.datetime.today()

        # Detect the month number between 1 and 12
        month = None
        monthname = match.group("month")
        if monthname:
            for i, m in enumerate(self.treemodel.months):
                if pbase.re_search(m, monthname):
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

    def __extract_title(self, text: str) -> str:
        """Extract and return the title from the given text."""
        match = pbase.re_search(self.treemodel.title, text)
        title = match.group("title") if match else text

        # Remove and reject marker, length and study definition
        title = title.lstrip(pbase.NODE_MARK)  # remove possible marker
        length = self.__extract_length(text)
        title = title.replace(length, "").strip()
        study = self.__extract_study(text)
        title = title.replace(study, "").strip()
        return title

    def __extract_scheme(self, text: str) -> str:
        """Extract and return the scheme from the given text."""
        match = pbase.re_search(self.treemodel.scheme, text)
        if not match:
            return ""
        scheme = match.group("scheme")

        # Remove and reject length and study definition
        length = self.__extract_length(text)
        if scheme.endswith(length):
            scheme = scheme.replace(length, "").strip()
        study = self.__extract_study(text)
        scheme = scheme.replace(study, "").strip()
        return scheme

    def __extract_length(self, text: str, group: int | str = 0) -> str:
        """Extract and return the length from the given text.

        :param group: the group of the match whose result is returned.
        """
        return self.__extract_text(self.treemodel.length, text, group)

    def __extract_study(self, text: str) -> str:
        """Extract and return the study definition from the given text."""
        return self.__extract_text(self.treemodel.study, text)

    def __extract_text(
        self, pattern: pbase.PatternSpec, text: str, group: int | str = 0
    ) -> str:
        """Extract and return the *group* of *pattern*'s match in *text*."""
        match = pbase.re_search(pattern, text)
        if not match:
            return ""
        return (match.group(group) or "").strip()

    def __extract_groups(
        self, pattern: pbase.PatternSpec, text: str, groups: list[str]
    ) -> list[str]:
        """Extract the *groups* of *pattern*'s match; '' for missing ones."""
        match = pbase.re_search(pattern, text)
        if not match:
            return [""] * len(groups)
        result = []
        for g in groups:
            try:
                s = (match.group(g) or "").strip()
            except IndexError:
                s = ""
            result.append(s)
        return result

    # ========== #

    def parse(
        self, lines: list[str], year: int, allow_uncomplete: bool = False
    ) -> list[units.Node]:
        """Parse *lines* with the tree model and return the top nodes.

        Dates are set relative to *year*. The top nodes are usually MNodes.
        """
        self.__reset()
        top_linked_objs = []

        # Reorganize to a list of nodes with all its associated lines.
        nodes_with_lines: list[tuple[TreeParserNode, list[str]]] = []
        start = self.__tree.nextnode()
        for node, line, node_state in self.__walk_node(start, lines):
            if node_state == NODE_MISS_MATCH:
                # Node parsing stopped; the tree model doesn't match completely
                logger.warning(
                    "Tree model doesn't match completely! It stops at %s", node
                )
                if allow_uncomplete:
                    break
                return top_linked_objs

            # Add all associated lines to the corresponding node.
            elif node_state == NODE_FIRSTLINE_MATCH:
                nodes_with_lines.append((node, [line]))
            elif not nodes_with_lines:
                # These lines belong to the root node of tree, which can be
                # skipped, because they are not relevant here.
                continue
            elif node_state == NODE_SUBLINE_MATCH:
                nodes_with_lines[-1][1].append(line)

        # Do parsing
        for node, node_lines in nodes_with_lines:
            text = "\n".join(node_lines)

            # Do node splitting if configured.
            text_parts = [text]
            if node.splitter:
                text_parts = node.splitter.split(text)

            for tpart in text_parts:
                # Extract specific data by definitions.
                title = self.__extract_title(tpart)
                if node.cleaner:
                    title = node.cleaner.sub("", title)
                scheme = self.__extract_scheme(tpart)
                length = self.__extract_length(tpart, "length")

                # Create new object and fill it with extracted data.
                if node.typ is None:
                    continue
                if node.typ is units.MNode:
                    dt = self.__extract_dt(tpart, year)
                    linked_obj = units.MNode(
                        dt=dt, title=title, scheme=scheme, length=length
                    )
                else:
                    linked_obj = node.typ(
                        title=title, scheme=scheme, length=length
                    )
                    if isinstance(linked_obj, units.JNode):
                        src, num, point = self.__extract_groups(
                            self.treemodel.study, tpart, ["src", "num", "point"]
                        )
                        src = self.treemodel.study_src_repl.get(src, src)
                        study_id = (src, int(num or 0), int(point or 0))
                        linked_obj.set_study_id(study_id)

                # Link new object properly to the node
                node.add_linked_obj(linked_obj)
                if node.parent:
                    for parentobj in node.parent.linked_objs:
                        parentobj.add_child(linked_obj)

        # Return the topmost object (`units.*Node`) from the linked objects
        for node in self.__tree.iter_childnodes():
            # Determine and fix the assignment type to the top node
            # and all its children.
            for linked_obj in node.linked_objs:
                self.treemodel.determine_atype(linked_obj)
                top_linked_objs.append(linked_obj)

        return top_linked_objs

    def test(self) -> None:
        """Just for testing."""
        c = 0
        node = self.__tree.nextnode()
        while node:
            index = node.get_index()
            print(index, node.typ, node.optional, node.greedy)
            node = node.nextnode()
            c += 1
        print(f"Finish {c} objects!")
