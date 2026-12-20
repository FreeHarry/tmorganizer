# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Parses and imports meeting workbooks from the epub files on jw.org."""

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

from tmorganizer import conf
from tmorganizer.core import units
from tmorganizer.parsing import models_2016, models_2024, pbase, treeparser

if TYPE_CHECKING:
    from collections.abc import Callable

    type TagHook[T] = Callable[[EpubPageParser, str, list], T]

logger = logging.getLogger(__name__)

# Debug switcher for this module; it should be off before distributing. If debug
# is 'True', a logfile is written into 'conf.CONFIGDIR_USER'.
DEBUG = False

# Registered tree models for year 2016 to 2023 (use correct language codes!)
REGISTERED_TP_MODELS_2016 = {
    "en": models_2016.en.TPM_LMM,
    "de": models_2016.de.TPM_LMM,
    "pt": models_2016.pt.TPM_LMM,
    "tr": models_2016.tr.TPM_LMM,
}

# Registered tree models for year 2024 and upwards (use correct language codes!)
REGISTERED_TP_MODELS_2024 = {
    "en": models_2024.en.TPM_LMM,
    "de": models_2024.de.TPM_LMM,
    "pt": models_2024.pt.TPM_LMM,
    "tr": models_2024.tr.TPM_LMM,
}

# Supported languages over all years.
SUPPORTED_LANGUAGES = set(REGISTERED_TP_MODELS_2016)
SUPPORTED_LANGUAGES.update(REGISTERED_TP_MODELS_2024)

LANGUAGE_SYNONYMS = {
    "jw-tpo": "pt",
}

LANGUAGE_SYNONYMS_FILENAME = {  # not implemented yet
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
    """Do logging the given message to the debugfile, if DEBUG is True.

    :param truncate: if True, truncate the debug file before writing.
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

    Whitespace includes no-break spaces.

    :param strip: if True, remove leading and trailing whitespaces.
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


class EpubPageParserStop(Exception):
    """Represents an epub page parser stop."""

    pass


class EpubPageParser(html.parser.HTMLParser):
    def __init__(
        self,
        stopper: TagHook[int] | None = None,
        marker: TagHook[str | None] | None = None,
    ) -> None:
        """An XHTML to text parser.

        It corrects whitespace (see :func:`correct_whitespaces`), strips
        lines and removes empty lines.

        :param stopper: a function, taking three args (parser, tag, attrs)
            representing the current element of processing. It must return a
            STOP_MODE_* for controlling how the parsing should be stopped or
            False if no stop is required at this element.
        :param marker: a function, taking three args (parser, tag, attrs)
            representing the current element of processing. It must return a
            marker, that will be added ahead to the current text of the element
            or False if no marker is needed at this element.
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

    def is_stopp(self) -> bool:
        """Returns True if the parser shall stop."""
        return self._tagstop == self._taglevel

    def is_mark(self) -> bool:
        """Returns True if a marker is currently active."""
        return bool(self._tagmark)

    def is_hide(self) -> bool:
        """Returns True if the current level is hide."""
        return not self._tagbody or (
            self._taghide is not None and self._taglevel >= self._taghide
        )

    def handle_starttag(self, tag: str, attrs: list) -> None:
        """Overridden method. See python base class for more details."""
        self._taglevel += 1
        self._tagpath.append(tag)

        if self._stopper:
            stop_mode = self._stopper(self, tag, attrs)
            if stop_mode == STOP_MODE_BEFORE:
                self._tagstop = self._taglevel
                raise EpubPageParserStop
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

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        """Overridden method. See python base class for more details."""
        if not self.is_hide() and tag == "br":
            self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        """Overridden method. See python base class for more details."""
        if self.is_hide() and tag in self._hidetags:
            self._taghide = None
        elif tag in self._blockleveltags:
            self._buf.append("\n")

        if tag == "body":
            self._tagbody = None

        if self.is_stopp():
            raise EpubPageParserStop

        self._taglevel -= 1
        if self._tagpath:
            self._tagpath.pop()

    def handle_data(self, data: str) -> None:
        """Overridden method. See python base class for more details."""
        if not self.is_hide() and data:
            text = correct_whitespaces(data)
            if self._tagmark:
                text = self._tagmark + text.lstrip()
                self._tagmark = None
            self._buf.append(text)

    def handle_entityref(self, name: str) -> None:
        """Overridden method. See python base class for more details."""
        if not self.is_hide() and name in html.entities.name2codepoint:
            value = html.entities.name2codepoint[name]
            self._buf.append(chr(value))

    def handle_charref(self, name: str) -> None:
        """Overridden method. See python base class for more details."""
        if not self.is_hide():
            value = int(name[1:], 16) if name.startswith("x") else int(name)
            self._buf.append(chr(value))

    def get_text(self) -> str:
        """Returns the extracted text from the processed xhtml code."""
        return re.sub(r"\s*\n+\s*", "\n", "".join(self._buf), flags=re.I)


# ============================================================================ #


class EpubImporterError(Exception):
    """Represents an epub importer error."""

    pass


class EpubImporter:
    def __init__(self, fname: Path) -> None:
        """Import the meetings of an epub file.

        It detects the tree model by the file's language, then extracts and
        parses the relevant pages.

        :param fname: the filename of the epub file.
        """
        self.fname = fname
        self.__load()  # load metadata and pages

    def __repr__(self) -> str:
        """Return a snapshot of the imported epub file."""
        return self.get_snapshot(trim_longtext=True)

    def __read_zip_archive(
        self, name: str, zip_archive: zipfile.ZipFile
    ) -> bytes:
        """Read the name from the given open zip archive."""
        try:
            return zip_archive.read(name)
        except KeyError as err:
            raise EpubImporterError(f"Can not find file {name!r}") from err

    def __strip_ns(self, name: str) -> str:
        """Strip the name space from the given tag name."""
        return name.split("}")[-1]

    def __get_page_str(self, page: bytes) -> str:
        """Returns the given page as text string depend to its encoding."""
        match = XML_ENCODING.search(page[:256])  # search fist 256 bytes

        encoding = "utf-8"
        if match:
            encoding = match.group("enc").decode()
        return page.decode(encoding)

    def __get_text2page(self, xhtml: str, year: int) -> str:
        """Returns the text of *xhtml*, parsed by the publication year."""
        # The stopper and marker functions are taking 3 arguments:
        # => parser, tag, attrs

        def stopper(p: EpubPageParser, t: str, a: list) -> int:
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

        def marker(p: EpubPageParser, t: str, a: list) -> str | None:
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
        try:
            parser.feed(xhtml)
            parser.close()
        except EpubPageParserStop:
            pass
        return parser.get_text()

    def __read_pages(
        self, zip_archive: zipfile.ZipFile
    ) -> tuple[dict[str, list[str]], list[tuple[str, str, str]]]:
        """Read the epub's XML files; return (metadata, pages).

        XML namespaces are ignored; that is enough for the later steps.

        Following things doing for Page names and Metadata values:
        - Whitespace corrections (see :func:`correct_whitespaces`)
        - Remove leading and trailing whitespaces

        :param zip_archive: the opened zip archive object for reading.
        """
        # Read in container.xml and get container file (opf)
        metainf = self.__read_zip_archive("META-INF/container.xml", zip_archive)
        # Expat >= 2.4.1 resists entity expansion; no external entities
        tree = xml.etree.ElementTree.fromstring(metainf)  # noqa: S314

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
            raise EpubImporterError("Can not find the container file")
        containerdir = posixpath.dirname(containerfile)

        # Read in container file (opf) and get metadata and navigation file
        container = self.__read_zip_archive(containerfile, zip_archive)
        # Expat >= 2.4.1 resists entity expansion; no external entities
        tree = xml.etree.ElementTree.fromstring(container)  # noqa: S314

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
            raise EpubImporterError("Can not find the navigation file")

        # Read in navigation file and get pages
        nav = self.__read_zip_archive(navfile, zip_archive)
        # Expat >= 2.4.1 resists entity expansion; no external entities
        tree = xml.etree.ElementTree.fromstring(nav)  # noqa: S314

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
        """Returns a pretty printed snapshot of the given or all meetings."""
        if meetings is None:
            meetings = self.get_meetings()
        snapshot = [
            f"[{obj.dt.date()}]\n"
            + obj.get_snapshot(extended=True, trim_longtext=trim_longtext)
            for obj in meetings
        ]
        return "\n".join(snapshot)

    def get_metadata(self) -> dict[str, list[str]]:
        """Returns the metadata of the epubfile."""
        return self.metadata

    def get_lang(self, lang: str = "") -> str:
        """Returns the correct language id. If missing try to detect it."""
        if lang:
            return LANGUAGE_SYNONYMS.get(lang, lang)

        # Auto detect it from the epub file and optimize it
        lang = self.metadata.get("language", ["en"])[0]  # default is en
        lang = LANGUAGE_SYNONYMS.get(lang, lang)

        # If language synonym exist within the filename and is different to
        # metadata language, prefer it.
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
        """Return the publication year of the epubfile."""
        fbase = Path(self.fname).name

        # Find year in metadata.
        year_metadata = None
        match = pbase.re_search(r"\d{4}", self.metadata.get("title", [""])[0])
        if match:
            year_metadata = int(match.group())

        # Find year in pages names.
        year_publication = None
        for _name, _page, pagefile in self.pages:
            match = pbase.re_search(r"20(?P<year>{\d}4){\d}3.xhtml", pagefile)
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
            raise EpubImporterError(
                "Could not detect a unique year specification in "
                f"file '{fbase}'!"
            )

        return year

    def get_meetings(self, lang: str = "") -> list[units.MNode]:
        """Parse and return the meetings with the tree model of the language.

        :param lang: the language; if not given, it will be auto detected.
        :raises TreeParserError: If no tree model is registered for it.
        """
        fbase = Path(self.fname).name

        # Detect the year of the meeting workbook and select the model buffer.
        year = self.get_year()
        if year < 2024:
            REGISTERED_TP_MODELS = REGISTERED_TP_MODELS_2016
        else:
            REGISTERED_TP_MODELS = REGISTERED_TP_MODELS_2024

        # Choose the right tree model according the detected language
        lang = self.get_lang(lang)
        treemodel_cls = REGISTERED_TP_MODELS.get(lang)
        debug(f"[CHOSEN PARSER LANG]\n{lang}")
        if treemodel_cls is None:
            raise treeparser.TreeParserError(
                f"No tree model found for language <{lang}> of file '{fbase}'"
            )
        treemodel = treemodel_cls()

        # Define a second treemodel in English. It will be used for page
        # detecting, because of partially missing title and name translations
        # from English to the destination language in epub file.
        treemodel2 = None
        if lang != "en":
            treemodel2 = REGISTERED_TP_MODELS["en"]()

        def page_checker(tm_attr: str, s: str) -> re.Match[str] | None:
            """Check given string to given treemodel(s) regex attribute."""
            for tm in (treemodel, treemodel2):
                if tm:
                    regex = getattr(tm, tm_attr)
                    match = pbase.re_search(regex, s)
                    if match:
                        return match
            return None

        # Parse relevant pages dependent to the treemodel conditions
        meetings: list[units.MNode] = []
        months = []
        parser = treeparser.TreeParser(treemodel)
        for name, page, pagefile in self.pages:
            debug(f"[PAGE FILE]\n{pagefile} [{name}]")

            # Parse week pages; try to detect the weekly agenda
            if page_checker("name", name):
                # Extract the relevant text of the page.
                text = self.__get_text2page(page, year)
                lines = text.splitlines()
                debug(f"[PAGE TEXT]\n{text.strip()}")

                # Do parsing
                for meeting in parser.parse(lines, year):
                    if not isinstance(meeting, units.MNode):
                        raise EpubImporterError(
                            "Root object must be an instance of MNode"
                        )
                    debug(f"[SNAPSHOT]\n{self.get_snapshot([meeting])}")
                    meetings.append(meeting)
                    month = (meeting.dt.year, meeting.dt.month)
                    if month not in months:
                        months.append(month)

        # Additional checks
        if not meetings:
            raise EpubImporterError(f"File '{fbase}' could not be verified!")

        # The parser assumes that meetings in an epubfile are imported in blocks
        # of months. So we will check if all weeks within these month blocks was
        # found there. If that fails it will not raise an error but just a
        # warning for debugging purpose. E.g in the month of the memorial the
        # founded weeks in the working book can be less than in the real month
        # and this is desired.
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
