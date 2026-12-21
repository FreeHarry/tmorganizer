"""A replace engine for variables."""

import re

import ablib.etc

from tmorganizer.utils import ubase

DEFAULT_REPLACE_LEVELS = [
    re.compile("< *body[^>]*>.+?< */ *body *>", re.S),
    re.compile(">[^<]+<", re.S),
    re.compile(r"(?P<esc>\$?)" r"(?P<id>\$)" "(?P<var>[a-zA-Z0-9_]+)"),
]


# ============================================================================ #
# Replacer


class Replacer:
    """Replace ``$variables`` recursively in text or html."""

    def __init__(
        self,
        initial_level: int = -1,
        replace_levels: list[re.Pattern[str]] = DEFAULT_REPLACE_LEVELS,
        escape_var_chars: bool = False,
        additional_esc_seq: dict | None = None,
    ) -> None:
        r"""Set the replace levels and escaping.

        :param initial_level: The initial (start) level.
        :param replace_levels: The compiled patterns of the increasing replace
            levels.
        :param escape_var_chars: If True, escape the chars inside variable
            values.
        :param additional_esc_seq: Additional escape sequences in text, like
            {char code point: replacement, ..}; '&', '<' and '>' are always
            replaced. Default is {ord("\n"): "<br>"}.
        """
        if additional_esc_seq is None:
            additional_esc_seq = {ord("\n"): "<br>"}
        if initial_level < 0:
            initial_level = len(replace_levels) + initial_level
        self.level = initial_level
        self.replace_levels = replace_levels
        self.escape_var_chars = escape_var_chars
        self.additional_esc_seq = additional_esc_seq

        self.mapping: dict = {}

        self.__max_level = len(replace_levels) - 1
        self.__used_vars: dict = {}

    # ========== #

    def __replacer(self, matchobj: re.Match, level: int) -> str:
        """Replace function for re.sub; recurses into the replace levels.

        :param matchobj: The current regex match object.
        :param level: The current replace level.
        """
        if level >= self.__max_level:
            var = matchobj.group("var")
            if var not in self.mapping:
                value = matchobj.group()
            elif matchobj.group("esc"):
                value = matchobj.group("id") + var
            else:
                value = self.__used_vars[var] = self.mapping.get(var, "")

            if self.escape_var_chars:
                value = ubase.escape_html(value, self.additional_esc_seq)
        else:
            value = matchobj.group()
            if value:
                level += 1
                value = self.replace_levels[level].sub(
                    ablib.etc.rfunc(self.__replacer, level), value
                )

        return value

    # ========== #

    def set_mapping(self, mapping: dict) -> None:
        """Set the mapping {variable: value, ..} used for replacing."""
        self.mapping = mapping

    def replace(self, text: str) -> tuple:
        """Replace the variables in ``text``.

        Returns the new text and the used variables as {variable: value, ..}.
        """
        self.__used_vars = {}  # clear before new replacing
        newtext = self.replace_levels[self.level].sub(
            ablib.etc.rfunc(self.__replacer, self.level), text
        )
        return newtext, self.__used_vars
