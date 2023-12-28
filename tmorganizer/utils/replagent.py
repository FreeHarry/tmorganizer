#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
A replace engine for variables.
"""

import re

import aclib.etc

from tmorganizer.utils import basic


DEFAULT_REPLACE_LEVELS = [
    re.compile(
        "< *body[^>]*>.+?< */ *body *>", re.S
    ),
    re.compile(
        ">[^<]+<", re.S
    ),
    re.compile(
        "(?P<esc>\$?)"
        "(?P<id>\$)"
        "(?P<var>[a-zA-Z0-9_]+)"
    )
]


class Replacer:
    def __init__(self, initial_level=-1, replace_levels=DEFAULT_REPLACE_LEVELS,
                 escape_var_chars=False, additional_esc_seq={ord("\n"): "<br>"}):
        """
        Represent a recursive variable replacer. It is used for replacing
        variables in text or html format.

        initial_level = the initial (start) level
        replace_levels = a list of regex strings defining the increasing
                         number of replace levels
        escape_var_chars =  a dict like {char code point:replace char, ..} for
                            escaping chars inside variable values
        additional_esc_seq = additional escape sequences considered in text
                             (the chars &, <, and > will be replaces in any
                             case). Default is {ord("\n"): "<br>"}.
        """

        if initial_level < 0:
            initial_level = len(replace_levels) + initial_level
        self.level = initial_level
        self.replace_levels = replace_levels
        self.escape_var_chars = escape_var_chars
        self.additional_esc_seq = additional_esc_seq

        self.mapping = {}

        self.__max_level = len(replace_levels)-1
        self.__used_vars = {}

    def __replacer(self, matchobj, level):
        """
        Regular expression replace function. It replace recursive according
        the set replace levels.
        matchobj = the current regex match object
        level = the current replace level
        """
        if level >= self.__max_level:
            # Do replacing in current level
            var = matchobj.group("var")
            if var not in self.mapping:
                value = matchobj.group()
            elif matchobj.group("esc"):
                value = matchobj.group("id") + var
            else:
                value = self.__used_vars[var] = self.mapping.get(var, "")

            if self.escape_var_chars:
                value = basic.escape_html(value, self.additional_esc_seq)
        else:
            # Open new level
            value = matchobj.group()
            if value:
                level += 1
                value = self.replace_levels[level].sub(
                    aclib.etc.rfunc(self.__replacer, level), value)

        return value

    def set_mapping(self, mapping):
        """
        Set the current mapping using for replacing variables.
        Mapping is a dict like {variable:value, ..}.
        """
        self.mapping = mapping

    def replace(self, text):
        """
        Replace variables in given text.
        It returns the replaced text and the used variables at replacing. The
        used variables are a dict like {variable:value, ..}.
        """
        self.__used_vars = {}  # clear before new replacing
        newtext = self.replace_levels[self.level].sub(
            aclib.etc.rfunc(self.__replacer, self.level), text)
        return newtext, self.__used_vars
