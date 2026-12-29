"""Render the Jinja templates of windows, mails and print jobs."""

from __future__ import annotations

import datetime
import functools
import gettext
import logging
import re
from typing import TYPE_CHECKING, Any, NamedTuple

from jinja2 import (
    DebugUndefined,
    FileSystemLoader,
    TemplateSyntaxError,
    nodes,
    pass_eval_context,
    select_autoescape,
)
from jinja2.ext import InternationalizationExtension
from jinja2.sandbox import SandboxedEnvironment
from markupsafe import Markup, escape

from tmorganizer import conf, i18n
from tmorganizer.core import mmodelfile

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from jinja2.nodes import EvalContext

logger = logging.getLogger(__name__)

SCHEMES_DIR = "schemes"  # related to conf.TEMPLDIR

# ============================================================================ #
# Translation


def _get_translation(language: str) -> gettext.NullTranslations:
    """Return the template texts of ``language``, by default the English."""
    return gettext.translation(
        i18n.TEMPLATES_DOMAIN, conf.LOCALEDIR, [language], fallback=True
    )


def local_date(value: str | datetime.date, language: str) -> str:
    """Return a date with its short weekday, as usual in ``language``.

    A string has to be in ISO format; a time is ignored.
    """
    if isinstance(value, str):
        value = datetime.datetime.fromisoformat(value)
    t = _get_translation(language)
    weekdays = [
        t.gettext("Mon"),
        t.gettext("Tue"),
        t.gettext("Wed"),
        t.gettext("Thu"),
        t.gettext("Fri"),
        t.gettext("Sat"),
        t.gettext("Sun"),
    ]
    months = [
        t.gettext("January"),
        t.gettext("February"),
        t.gettext("March"),
        t.gettext("April"),
        t.gettext("May"),
        t.gettext("June"),
        t.gettext("July"),
        t.gettext("August"),
        t.gettext("September"),
        t.gettext("October"),
        t.gettext("November"),
        t.gettext("December"),
    ]
    return t.gettext("{weekday}, {day} {month} {year}").format(
        weekday=weekdays[value.weekday()],
        day=value.day,
        month=months[value.month - 1],
        year=value.year,
    )


def ics_text(value: object) -> str:
    """Return ``value`` escaped as text of an iCalendar property."""
    text = re.sub(r"([\\;,])", r"\\\1", str(value))
    return "\\n".join(text.splitlines())


# ============================================================================ #
# Environment


@pass_eval_context
def _break_lines(eval_ctx: EvalContext, value: object) -> object:
    """Turn the newlines of a plain text value into html line breaks."""
    if (
        eval_ctx.autoescape
        and isinstance(value, str)
        and not isinstance(value, Markup)
    ):
        return escape(value).replace("\n", Markup("<br>"))
    return value


@functools.cache
def get_environment(language: str, *searchpath: Path) -> SandboxedEnvironment:
    """Return the shared environment for templates in ``language``.

    Templates are searched in ``searchpath``, then in the app's own directory.
    In ``*.html.jinja`` files values are escaped and their newlines become
    '<br>', except for variables inside of trans blocks. Unknown variables stay
    visible as '{{ name }}'. The filter 'localdate' is :func:`local_date`, the
    variable 'language' the given one, the filter 'ics_text' is
    :func:`ics_text`.
    """
    # Sandboxed, because users edit templates and mail texts
    env = SandboxedEnvironment(
        loader=FileSystemLoader([*searchpath, conf.TEMPLDIR]),
        extensions=[InternationalizationExtension],
        autoescape=select_autoescape(["html.jinja"], default_for_string=False),
        finalize=_break_lines,
        undefined=DebugUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.policies["ext.i18n.trimmed"] = True
    env.filters["localdate"] = functools.partial(local_date, language=language)
    env.filters["ics_text"] = ics_text
    untyped: Any = env  # its types miss the extension and new globals
    untyped.globals["language"] = language
    untyped.install_gettext_translations(
        _get_translation(language), newstyle=True
    )
    return env


# ============================================================================ #
# Rendering


def render_scheme(name: str, /, **values: object) -> str:
    """Return the scheme file ``name`` with ``values``, in the GUI language."""
    env = get_environment(conf.GUI_LANGUAGE)
    return env.get_template(f"{SCHEMES_DIR}/{name}").render(values)


def render_print(path: Path, values: Mapping[str, object]) -> str:
    """Return the print template ``path`` as html, in the print language.

    It may use the files beside it, then those of the app's own templates.
    """
    env = get_environment(
        conf.opt["print/language"], path.parent, conf.TEMPLDIR_PRINT
    )
    return env.get_template(path.name).render(values)


class PrintInfo(NamedTuple):
    """What a print template is made for; by default for everything."""

    target: str = ""  # 'meetings', 'students' or empty for both
    meeting_types: frozenset[int | str] = frozenset()  # empty for all


def get_print_info(path: Path) -> PrintInfo:
    """Return what the print template ``path`` is made for.

    The file says it with ``{% set template_for = "meetings" %}`` and
    ``{% set meeting_types = [1, "Memorial"] %}`` at its top level. Invalid
    files and values are logged and count as made for everything. The name of a
    supplied meeting model stands for all its translations.
    """
    markers: dict[str, object] = {}
    try:
        source = path.read_text(encoding="utf-8")
        tree = get_environment(conf.GUI_LANGUAGE).parse(source)
        for node in tree.body:
            if (
                isinstance(node, nodes.Assign)
                and isinstance(node.target, nodes.Name)
                and isinstance(node.node, nodes.Expr)
            ):
                name = node.target.name
                if name in ("template_for", "meeting_types"):
                    markers[name] = node.node.as_const()
    except (
        OSError,
        ValueError,
        TypeError,  # e.g. a list as key of a dict
        TemplateSyntaxError,
        nodes.Impossible,
    ) as err:
        logger.warning("Print template '%s': %s", path, err)
        return PrintInfo()

    target = markers.get("template_for", "")
    mtyps = markers.get("meeting_types", [])
    if target not in ("", "meetings", "students") or not (
        isinstance(mtyps, list) and all(isinstance(t, int | str) for t in mtyps)
    ):
        logger.warning("Print template '%s': invalid %s", path, markers)
        return PrintInfo()
    names = frozenset[int | str]().union(*map(mmodelfile.get_type_names, mtyps))
    return PrintInfo(str(target), names)


def render_text(
    source: str, values: Mapping[str, object], html: bool = False
) -> str:
    """Return the template text ``source`` with ``values``, in the GUI language.

    With ``html``, values are treated as in html files, see
    :func:`get_environment`.
    """
    env = get_environment(conf.GUI_LANGUAGE)
    if html:
        env = env.overlay(autoescape=True)
    return env.from_string(source).render(values)


def check_syntax(source: str) -> None:
    """Check a template text without rendering it.

    Raise :exc:`jinja2.TemplateSyntaxError` if it is invalid.
    """
    get_environment(conf.GUI_LANGUAGE).from_string(source)
