"""Import of meeting workbooks from the epub files on jw.org."""

from __future__ import annotations

import calendar
import html.entities
import html.parser
import logging
import posixpath
import re
import time
import urllib.parse
import xml.etree.ElementTree
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

from tmorganizer import conf, i18n
from tmorganizer.core import units
from tmorganizer.parsing import pbase, tpmodels_2016, tpmodels_2024, treeparser

if TYPE_CHECKING:
    from collections.abc import Callable

    type TagHook[T] = Callable[
        [EpubPageParser, str, list[tuple[str, str | None]]], T
    ]

logger = logging.getLogger(__name__)

# Debug switcher for this module; it should be off before distributing. If debug
# is 'True', a logfile is written into 'conf.CONFIGDIR_USER'.
DEBUG = False

# Registered tree parser models for year 2016 to 2023 (use correct language
# codes!)
REGISTERED_TPMODELS_2016 = {
    "en": tpmodels_2016.en.TpmLmm,
    "de": tpmodels_2016.de.TpmLmm,
    "pt": tpmodels_2016.pt.TpmLmm,
    "tr": tpmodels_2016.tr.TpmLmm,
}

# Registered tree parser models for year 2024 and upwards (use correct language
# codes!)
REGISTERED_TPMODELS_2024 = {
    "en": tpmodels_2024.en.TpmLmm,
    "de": tpmodels_2024.de.TpmLmm,
    "pt": tpmodels_2024.pt.TpmLmm,
    "tr": tpmodels_2024.tr.TpmLmm,
}

# Supported languages over all years.
SUPPORTED_LANGUAGES = set(REGISTERED_TPMODELS_2016)
SUPPORTED_LANGUAGES.update(REGISTERED_TPMODELS_2024)

LANGUAGE_SYNONYMS = {
    "jw-tpo": "pt",
}

LANGUAGE_SYNONYMS_FILENAME = {
    "_e_": "en",
    "_x_": "de",
    "_t_": "pt",
    "_tpo_": "pt",
    "_tk_": "tr",
}

# Stop modes for EpubPageParser
STOP_MODE_NONE = 0  # Do NOT stop at the current element
STOP_MODE_BEFORE = 1  # Stop before the current element
STOP_MODE_AFTER = 2  # Stop after the current element

XML_ENCODING = re.compile(
    rb'\<\? *xml +version.+?encoding *= *"(?P<enc>.+?)".*?\?\>', re.I | re.S
)

# ============================================================================ #
# Debug logging; should be off in default application mode!


def debug(msg: str, truncate: bool = False) -> None:
    """Log ``msg`` to the debug file, if DEBUG is `True`.

    With ``truncate``, the file is emptied first.
    """
    if not DEBUG or (not msg and not truncate):
        return
    debugfile = conf.CONFIGDIR_USER / "epubparser.log"
    exist = debugfile.exists()
    mode = ((exist and not truncate) and "a+") or "w"
    with debugfile.open(mode, encoding="utf-8") as f:
        if not msg:
            return
        f.write(msg)
        f.write("\n{}\n".format("=" * 120))


# ============================================================================ #
# Further help functions


def correct_whitespaces(text: str, strip: bool = False) -> str:
    """Collapse whitespace runs to one space; drop soft hyphens and ZWSP.

    Whitespace includes no-break spaces. With ``strip``, it is also removed at
    both ends.
    """
    text = re.sub(r"\s+", " ", text, flags=re.I)
    text = re.sub(r"[\u00AD\u200B]+", "", text, flags=re.I)
    if strip:
        return text.strip()
    return text


def get_weeks2month(year: int, month: int) -> list[list[int]]:
    """Get a list with complete weeks to the given year and month."""
    weeks = calendar.monthcalendar(year, month)
    if weeks[0][0] == 0:
        weeks.pop(0)  # remove an incomplete first week of month
    return weeks


# ============================================================================ #
# Page parser


class EpubPageParser(html.parser.HTMLParser):
    """An XHTML to text parser for the pages of a workbook.

    The text gets whitespace (see :func:`correct_whitespaces`), stripped lines
    and no empty lines.
    """

    def __init__(
        self,
        stopper: TagHook[int] | None = None,
        marker: TagHook[str | None] | None = None,
    ) -> None:
        """Set the optional stop and mark hooks.

        Both hooks take the args (parser, tag, attrs) of the current element and
        return `False` if there is nothing to do. Else ``stopper`` returns a
        STOP_MODE_* that controls how the parsing stops, and ``marker`` a text
        that is put ahead of the element's text.
        """
        super().__init__()
        self._stopper = stopper
        self._marker = marker

        self._buf: list[str] = []
        self._taglevel = 0  # the current tag level
        self._tagpath: list[str] = []  # the current tag path
        self._tagstop: int | None = None  # the level where the parser stops
        self._tagmark: str | None = None  # current active marker or None
        self._taghide: int | None = None  # level where output is hidden
        self._tagbody: bool | None = None  # True if inside body tag
        self._stopped = False  # ignore all input after the stop

        self._hidetags = ["head", "script", "style", "title"]
        self._blockleveltags = [
            "p",
            "br",
            "div",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "ul",
            "ol",
            "li",
            "table",
            "hr",
            "blockquote",
        ]

    # ========== #

    def is_stopp(self) -> bool:
        """Return `True` if the parser shall stop."""
        return self._tagstop == self._taglevel

    def is_mark(self) -> bool:
        """Return `True` if a marker is currently active."""
        return bool(self._tagmark)

    def is_hide(self) -> bool:
        """Return `True` if the output at the current level is hidden."""
        return not self._tagbody or (
            self._taghide is not None and self._taglevel >= self._taghide
        )

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Overridden method. See Python base class for more details."""
        if self._stopped:
            return
        self._taglevel += 1
        self._tagpath.append(tag)

        if self._stopper:
            stop_mode = self._stopper(self, tag, attrs)
            if stop_mode == STOP_MODE_BEFORE:
                self._tagstop = self._taglevel
                self._stopped = True
                return
            elif stop_mode == STOP_MODE_AFTER:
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

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Overridden method. See Python base class for more details."""
        if self._stopped:
            return
        if not self.is_hide() and tag == "br":
            self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        """Overridden method. See Python base class for more details."""
        if self._stopped:
            return
        if self.is_hide() and tag in self._hidetags:
            self._taghide = None
        elif tag in self._blockleveltags:
            self._buf.append("\n")

        if tag == "body":
            self._tagbody = None

        if self.is_stopp():
            self._stopped = True
            return

        self._taglevel -= 1
        if self._tagpath:
            self._tagpath.pop()

    def handle_data(self, data: str) -> None:
        """Overridden method. See Python base class for more details."""
        if self._stopped:
            return
        if not self.is_hide() and data:
            text = correct_whitespaces(data)
            if self._tagmark:
                text = self._tagmark + text.lstrip()
                self._tagmark = None
            self._buf.append(text)

    def handle_entityref(self, name: str) -> None:
        """Overridden method. See Python base class for more details."""
        if self._stopped:
            return
        if not self.is_hide() and name in html.entities.name2codepoint:
            value = html.entities.name2codepoint[name]
            self._buf.append(chr(value))

    def handle_charref(self, name: str) -> None:
        """Overridden method. See Python base class for more details."""
        if self._stopped:
            return
        if not self.is_hide():
            value = int(name[1:], 16) if name.startswith("x") else int(name)
            self._buf.append(chr(value))

    def get_text(self) -> str:
        """Return the extracted text from the processed xhtml code."""
        return re.sub(r"\s*\n+\s*", "\n", "".join(self._buf), flags=re.I)


# ============================================================================ #
# Importer


class EpubImporter:
    """Importer for the meetings of an epub workbook.

    It detects the tree parser model by the file's language, then extracts and
    parses the relevant pages.
    """

    def __init__(self, fname: Path) -> None:
        """Load the metadata and pages of the epub file ``fname``."""
        self.fname = fname
        self.__load()  # load metadata and pages

    def __repr__(self) -> str:
        """Return a snapshot of the imported epub file."""
        return self.get_snapshot(trim_longtext=True)

    # ========== #

    def __read_zip_archive(
        self, name: str, zip_archive: zipfile.ZipFile
    ) -> bytes:
        """Read ``name`` from the open archive.

        Raise :exc:`ValueError` if it is missing.
        """
        try:
            return zip_archive.read(name)
        except KeyError as err:
            raise ValueError(f"Can not find file {name!r}") from err

    def __strip_ns(self, name: str) -> str:
        """Strip the name space from the given tag name."""
        return name.split("}")[-1]

    def __get_page_str(self, page: bytes) -> str:
        """Return the given page as text string according to its encoding."""
        match = XML_ENCODING.search(
            page[:256]
        )  # the declaration is at the start

        encoding = "utf-8"
        if match:
            encoding = match.group("enc").decode()
        return page.decode(encoding)

    def __get_text2page(self, xhtml: str, year: int) -> str:
        """Return the text of ``xhtml``, parsed by the publication year."""
        # The stopper and marker functions are taking 3 arguments:
        # => parser, tag, attrs

        def stopper(
            p: EpubPageParser, t: str, a: list[tuple[str, str | None]]
        ) -> int:
            if year < 2024:
                # Stop after <div> element with id='section4'
                result = (
                    STOP_MODE_AFTER
                    if t == "div" and dict(a).get("id") == "section4"
                    else STOP_MODE_NONE
                )
            else:
                # Stop before <div> element with class='groupExt'
                result = (
                    STOP_MODE_BEFORE
                    if t == "div" and dict(a).get("class") == "groupExt"
                    else STOP_MODE_NONE
                )
            return result

        def marker(
            p: EpubPageParser, t: str, a: list[tuple[str, str | None]]
        ) -> str | None:
            if year < 2024:
                # Mark first-order <li> elements with a marker symbol
                result = (
                    pbase.NODE_MARK
                    if t == "li" and p._tagpath.count("li") == 1
                    else None
                )
            else:
                # Mark first-order <h3> elements with a marker symbol. Tag level
                # must be lower or equal to '5'.
                result = (
                    pbase.NODE_MARK
                    if t == "h3"
                    and p._tagpath.count("h3") == 1
                    and p._taglevel <= 5
                    else None
                )
            return result

        parser = EpubPageParser(stopper, marker)
        parser.feed(xhtml)
        parser.close()
        return parser.get_text()

    def __read_pages(
        self, zip_archive: zipfile.ZipFile
    ) -> tuple[dict[str, list[str]], list[tuple[str, str, str]]]:
        """Return the metadata and pages of the epub's XML files.

        The metadata is {tag: [values], ..}, the pages are (name, text, file)
        tuples. XML namespaces are ignored; that is enough for the later steps.

        Page names and metadata values get their whitespace corrected (see
        :func:`correct_whitespaces`) and stripped.

        Raise :exc:`ValueError` if the container or navigation file is missing.
        """
        # Read in container.xml and get container file (opf)
        metainf = self.__read_zip_archive("META-INF/container.xml", zip_archive)
        tree = xml.etree.ElementTree.fromstring(metainf)  # noqa: S314 - expat >= 2.4.1 is safe

        containerfile = None
        for elem in tree.iter():
            tag = self.__strip_ns(elem.tag)
            if (
                tag == "rootfile"
                and elem.get("media-type") == "application/oebps-package+xml"
            ):
                containerfile = elem.get("full-path")
                break
        debug(f"[CONTAINER FILE]\n{containerfile}")
        if containerfile is None:
            raise ValueError("Can not find the container file")
        containerdir = posixpath.dirname(containerfile)

        # Read in container file (opf) and get metadata and navigation file
        container = self.__read_zip_archive(containerfile, zip_archive)
        tree = xml.etree.ElementTree.fromstring(container)  # noqa: S314 - expat >= 2.4.1 is safe

        navfile = None
        metadata: dict[str, list[str]] = {}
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
                    if (
                        ctag == "item"
                        and celem.get("media-type") == "application/xhtml+xml"
                        and celem.get("properties") == "nav"
                    ):
                        navfile = posixpath.join(
                            containerdir,
                            urllib.parse.unquote(celem.get("href", "")),
                        )
                        break
                break
        debug(f"[NAVIGATION FILE]\n{navfile}")
        debug(f"[METADATA]\n{metadata!s}")
        if navfile is None:
            raise ValueError("Can not find the navigation file")

        nav = self.__read_zip_archive(navfile, zip_archive)
        tree = xml.etree.ElementTree.fromstring(nav)  # noqa: S314 - expat >= 2.4.1 is safe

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
                        pagefile = urllib.parse.unquote(celem.get("href", ""))
                        page = self.__read_zip_archive(
                            posixpath.join(containerdir, pagefile), zip_archive
                        )
                        pages.append(
                            (value, self.__get_page_str(page), pagefile)
                        )
                break

        return metadata, pages

    def __load(self) -> None:
        """Load the given epub file and fill metadata and pages."""
        debug(f"[EPUB FILE - Read at {time.asctime()}]\n{self.fname}")
        # The relevant pages as (name, text, file) and {tag: [values], ..}
        self.pages: list[tuple[str, str, str]] = []
        self.metadata: dict[str, list[str]] = {}

        with zipfile.ZipFile(self.fname, "r") as zip_archive:
            self.metadata, self.pages = self.__read_pages(zip_archive)

    # ========== #

    def get_snapshot(
        self,
        meetings: list[units.MNode] | None = None,
        trim_longtext: bool = False,
    ) -> str:
        """Return a pretty-printed snapshot of the given or all meetings."""
        if meetings is None:
            meetings = self.get_meetings()
        snapshot = [
            f"[{obj.dt.date()}]\n"
            + obj.get_snapshot(extended=True, trim_longtext=trim_longtext)
            for obj in meetings
        ]
        return "\n".join(snapshot)

    def get_metadata(self) -> dict[str, list[str]]:
        """Return the metadata of the epubfile."""
        return self.metadata

    def get_lang(self, lang: str = "") -> str:
        """Return the correct language id. If missing, try to detect it."""
        if lang:
            return LANGUAGE_SYNONYMS.get(lang, lang)

        # Auto detect it from the epub file and optimize it
        lang = self.metadata.get("language", ["en"])[0]  # default is en
        lang = LANGUAGE_SYNONYMS.get(lang, lang)

        # If a language synonym in the file name differs from the metadata
        # language, prefer it.
        fbase = Path(self.fname).name.lower()
        for s, sl in LANGUAGE_SYNONYMS_FILENAME.items():
            if s in fbase and sl != lang:
                logger.warning(
                    "Language '%s' in epub file is different to language '%s' "
                    "in file name. File name language is used.",
                    lang,
                    sl,
                )
                lang = sl
                break

        return lang

    def get_year(self) -> int:
        """Return the publication year of the epub file.

        Raise :exc:`ValueError` if it is missing or not unique.
        """
        fbase = Path(self.fname).name

        # Find year in metadata.
        year_metadata = None
        match = pbase.re_search(r"\d{4}", self.metadata.get("title", [""])[0])
        if match:
            year_metadata = int(match.group())

        # Find year in page names like '202024003.xhtml'
        year_publication = None
        for _name, _page, pagefile in self.pages:
            match = pbase.re_search(r"20(?P<year>\d{4})\d{3}\.xhtml", pagefile)
            if match:
                year_publication = int(match.group("year"))
                break

        # Check if year is unique.
        year = year_metadata or year_publication
        if not year or (
            year_metadata
            and year_publication
            and year_metadata != year_publication
        ):
            raise ValueError(
                i18n.TrText(
                    "Could not detect a unique year in file '{file}'!",
                    file=fbase,
                )
            )

        return year

    def get_meetings(self, lang: str = "") -> list[units.MNode]:
        """Return the meetings, parsed with the language's tree parser model.

        Without ``lang``, the language is detected. Raise :exc:`ValueError` if
        no tree parser model is registered for it.
        """
        fbase = Path(self.fname).name

        # Detect the year of the meeting workbook and select the tree parser
        # models.
        year = self.get_year()
        if year < 2024:
            registered_tpmodels = REGISTERED_TPMODELS_2016
        else:
            registered_tpmodels = REGISTERED_TPMODELS_2024

        # Choose the tree parser model for the detected language
        lang = self.get_lang(lang)
        tpmodel_cls = registered_tpmodels.get(lang)
        debug(f"[CHOSEN PARSER LANG]\n{lang}")
        if tpmodel_cls is None:
            raise ValueError(
                i18n.TrText(
                    "The language <{lang}> of file '{file}' is not supported.",
                    lang=lang,
                    file=fbase,
                )
            )
        tpmodel = tpmodel_cls()

        # Define a second tpmodel in English. It will be used for page
        # detecting, because of partially missing title and name translations
        # from English to the destination language in epub file.
        tpmodel2 = None
        if lang != "en":
            tpmodel2 = registered_tpmodels["en"]()

        def page_checker(tm_attr: str, s: str) -> re.Match[str] | None:
            """Check given string to given tpmodel(s) regex attribute."""
            for tm in (tpmodel, tpmodel2):
                if tm:
                    regex = getattr(tm, tm_attr)
                    match = pbase.re_search(regex, s)
                    if match:
                        return match
            return None

        # Parse relevant pages depending on the tree parser model conditions
        meetings: list[units.MNode] = []
        months = []
        parser = treeparser.TreeParser(tpmodel)
        for name, page, pagefile in self.pages:
            debug(f"[PAGE FILE]\n{pagefile} [{name}]")

            # Parse week pages; try to detect the weekly agenda
            if page_checker("name", name):
                # Extract the relevant text of the page.
                text = self.__get_text2page(page, year)
                lines = text.splitlines()
                debug(f"[PAGE TEXT]\n{text.strip()}")

                for meeting in parser.parse(lines, year):
                    if not isinstance(meeting, units.MNode):
                        raise ValueError(
                            "Root object must be an instance of MNode"
                        )
                    debug(f"[SNAPSHOT]\n{self.get_snapshot([meeting])}")
                    meetings.append(meeting)
                    month = (meeting.dt.year, meeting.dt.month)
                    if month not in months:
                        months.append(month)

        # Additional checks
        if not meetings:
            raise ValueError(
                i18n.TrText("File '{file}' could not be verified!", file=fbase)
            )

        # The parser assumes that meetings in an epubfile are imported in blocks
        # of months, so check if all weeks within these month blocks were found.
        # A mismatch is no error, but only a warning for debugging: e.g. in
        # the month of the Memorial, the workbook may have fewer weeks than
        # the real month.
        real_weeks = []
        for year, month in months:
            real_weeks.extend(get_weeks2month(year, month))
        if len(meetings) != len(real_weeks):
            logger.warning(
                "Incorrect number of weeks in file '%s': "
                "Only %s of %s weeks could be verified!",
                fbase,
                len(meetings),
                len(real_weeks),
            )
        return meetings
