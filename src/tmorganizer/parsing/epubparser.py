# ============================================================================ #
# Author and Copyright © 2016-2023 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Contains the epub parser for parsing and importing meeting workbooks from
epub-files on jw.org.
"""

import calendar
import html.entities
import html.parser
import logging
import os
import posixpath
import re
import time
import urllib.parse
import xml.etree.ElementTree
import zipfile

from tmorganizer import conf
from tmorganizer.core import units
from tmorganizer.parsing import models, treeparser

logger = logging.getLogger(__name__)

# Debug switcher for this module; it should be off before distributing
DEBUG = False

# Registered tree models (use correct language codes!)
REGISTERED_TP_MODELS = {
    "en": models.en.TPM_LMM,
    "de": models.de.TPM_LMM,
    "pt": models.pt.TPM_LMM,
    "tr": models.tr.TPM_LMM,
}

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

# ============================================================================ #
# Debug logging; should be off in default application mode!


def debug(msg, truncate=False):
    """
    Do logging the given message to the debugfile, if DEBUG is True.
    truncate = if True, truncate the debug file before writing
    """
    if not DEBUG or (not msg and not truncate):
        return
    debugfile = os.path.join(conf.CONFIGDIR_USER, "epubparser.log")
    exist = os.path.exists(debugfile)
    mode = (exist and not truncate) and "a+" or "w"
    with open(debugfile, mode, encoding="utf-8") as f:
        if not msg:
            return
        f.write(msg)
        f.write("\n{}\n".format("=" * 120))


# ============================================================================ #
# Further help functions


def correct_whitespaces(text, strip=False):
    """
    Correct whitespaces in text.
     - Sequences of whitespace will collapse into a single whitespace
     - Replace non-breaking spaces (\u00A0) with normal spaces
     - Remove soft hyphens (\u00AD)
    strip = if True, remove leading and trailing whitespaces
    """
    text = re.sub(r"\s+", " ", text, flags=re.I).replace("­", "")
    if strip:
        return text.strip()
    return text


def get_weeks2month(year, month):
    """Get a list with complete weeks to the given year and month"""
    weeks = calendar.monthcalendar(year, month)
    if weeks[0][0] == 0:
        weeks.pop(0)  # remove an uncomplete first week of month
    return weeks


# ============================================================================ #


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

    def is_stopp(self):
        """Returns True if the parser shall stop"""
        return self._tagstop == self._taglevel

    def is_mark(self):
        """Returns True if a marker is currently active"""
        return bool(self._tagmark)

    def is_hide(self):
        """Returns True if the current level is hide"""
        return not self._tagbody or (
            self._taghide is not None and self._taglevel >= self._taghide
        )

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
            raise (EpubPageParserStop)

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
        return re.sub(r"\s*\n+\s*", "\n", "".join(self._buf), flags=re.I)


# ============================================================================ #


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
        snapshot = [
            "[{}]\n{}".format(obj.dt.date(), obj.get_snapshot(True))
            for obj in self.get_meetings()
        ]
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
        find_xml_encoding = models.mbase.get_compiled_pattern(
            b'\<\? *xml +version.+?encoding *= *"(?P<enc>.+?)".*?\?\>',
            re.I | re.S,
        )

        match = find_xml_encoding.search(page[:256])  # search fist 256 bytes

        encoding = "utf-8"
        if match:
            encoding = match.group("enc").decode()
        return page.decode(encoding)

    def __get_text2page(self, xhtml):
        """Returns the extracted text to the given xhtml code"""
        # Stop at id='section4' and ignore extra stuff below
        stopper = lambda p, t, a: dict(a).get("id") == "section4"

        # Mark first-order <li> elements with a bullet
        marker = (
            lambda p, t, a: models.mbase.BULLET
            if t == "li" and p._tagpath.count("li") == 1
            else None
        )

        parser = EpubPageParser(stopper, marker)
        try:
            parser.feed(xhtml)
            parser.close()
        except EpubPageParserStop:
            pass
        return parser.get_text()

    def __read_pages(self, zarchive):
        """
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
        # Read in container.xml and get container file (opf)
        metainf = self.__read_zarchive("META-INF/container.xml", zarchive)
        tree = xml.etree.ElementTree.fromstring(metainf)

        containerfile = None
        for elem in tree.iter():
            tag = self.__strip_ns(elem.tag)
            if (
                tag == "rootfile"
                and elem.get("media-type") == "application/oebps-package+xml"
            ):
                containerfile = elem.get("full-path")
                containerdir = posixpath.dirname(containerfile)
                break
        debug("[CONTAINER FILE]\n{}".format(containerfile))

        # Read in container file (opf) and get metadata and navigation file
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
                    if (
                        ctag == "item"
                        and celem.get("media-type") == "application/xhtml+xml"
                        and celem.get("properties") == "nav"
                    ):
                        navfile = posixpath.join(
                            containerdir,
                            urllib.parse.unquote(celem.get("href")),
                        )
                        break
                break
        debug("[NAVIGATION FILE]\n{}".format(navfile))
        debug("[METADATA]\n{!s}".format(metadata))

        # Read in navigation file and get pages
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
                            posixpath.join(containerdir, pagefile), zarchive
                        )
                        pages.append(
                            (value, self.__get_page_str(page), pagefile)
                        )
                break

        return metadata, pages

    def __load(self):
        """Load the given epub file and fill metadata and pages"""
        debug("[EPUB FILE - Read at {}]\n{}".format(time.asctime(), self.fname))
        self.pages = []  # holds the founded relevant pages
        self.metadata = {}  # a dict like {tag:[values], ..}

        with zipfile.ZipFile(self.fname, "r") as zarchive:
            self.metadata, self.pages = self.__read_pages(zarchive)

    def get_metadata(self):
        """Returns the metadata of the epubfile"""
        return self.metadata

    def get_lang(self, lang=""):
        """Returns the correct language id. If missing try to detect it."""
        if lang:
            return LANGUAGE_SYNONYMS.get(lang, lang)

        # Auto detect it from the epub file and optimize it
        lang = self.metadata.get("language", ["en"])[0]  # default is en
        lang = LANGUAGE_SYNONYMS.get(lang, lang)

        # If language synonym exist within the filename and is different to
        # metadata language, prefer it.
        fbase = os.path.basename(self.fname).lower()
        for s, l in LANGUAGE_SYNONYMS_FILENAME.items():
            if s in fbase and l != lang:
                logger.warning(
                    "Language '{}' in epub file is different to language '{}' "
                    "in file name. File name language is used.".format(lang, l)
                )
                lang = l
                break

        return lang

    def get_meetings(self, lang="", study_src=""):
        """
        Gets the meetings from epub file in dependence to the detected
        treemodel according the epub language. If no registered treemodel is
        found an error is raised. Returns the imported meetings.
        lang = the language; if not given, it will be auto detected
        """
        fbase = os.path.basename(self.fname)

        # Choose the right tree model according the detected language
        lang = self.get_lang(lang)
        treemodel_cls = REGISTERED_TP_MODELS.get(lang)
        debug("[CHOOSEN PARSER LANG]\n{}".format(lang))
        if treemodel_cls is None:
            raise treeparser.TreeParserError(
                "No tree model found for language <{}> in file '{}'".format(
                    lang, fbase
                )
            )
        treemodel = treemodel_cls()

        # Define a second treemodel in English. It will be used for
        # year and page detecting, because of partially missing title and
        # name translations from English to the destination language in
        # epub file.
        treemodel2 = None
        if lang != "en":
            treemodel2 = REGISTERED_TP_MODELS.get("en")()

        def page_checker(tm_attr, name):
            """Check given name to given treemodel(s) regex attribute"""
            for tm in (treemodel, treemodel2):
                if tm:
                    regex = getattr(tm, tm_attr)
                    match = models.mbase.re_search(regex, name)
                    if match:
                        return match

        # Prepare year finding
        year_metadata = None
        year_publication = None
        match = page_checker("year", self.metadata.get("title", "")[0])
        if match:
            year_metadata = int(match.group("year"))  # year from title tag

        # Parse relevant pages dependent to the treemodel conditions
        meetings = []
        months = []
        parser = treeparser.TreeParser(treemodel)
        for name, page, pagefile in self.pages:
            debug("[PAGE FILE]\n{} [{}]".format(pagefile, name))

            # Parse title page (have to exist before week pages); try to detect
            # the year from the publication itself
            if not year_publication and not meetings:
                match = page_checker("year", name)
                if match:
                    year_publication = int(match.group("year"))
                    continue

            # Parse week pages; try to detect the weekly agenda
            if page_checker("name", name):
                if not year_metadata and not year_publication:
                    raise EpubImporterError(
                        "Could not find a year specification in "
                        "file '{}'!".format(fbase)
                    )

                # Extract and parse; prefer the year of the publication
                year = year_publication or year_metadata
                text = self.__get_text2page(page)
                lines = text.splitlines()
                debug("[PAGE TEXT]\n{}".format(text.strip()))

                # Do parsing
                for meeting in parser.parse(lines, year, study_src):
                    if not isinstance(meeting, units.MNode):
                        raise EpubImporterError(
                            "Root object must be an instance of MNode"
                        )
                    meetings.append(meeting)
                    month = (meeting.dt.year, meeting.dt.month)
                    if month not in months:
                        months.append(month)

        # Additional checks
        if not meetings:
            raise EpubImporterError(
                "File '{}' could not be verified!".format(fbase)
            )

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
                "Incorrect number of weeks in file '{}': "
                "Only {} of {} weeks could be verified!".format(
                    fbase, len(meetings), len(real_weeks)
                )
            )

        return meetings
