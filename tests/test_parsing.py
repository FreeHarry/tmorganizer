"""Tests for the epub parser, the epub simplifier and the tree parser."""

import datetime
import zipfile
from pathlib import Path

import pytest
import requests

from tests import factory
from tmorganizer import conf
from tmorganizer.core import units
from tmorganizer.parsing import (
    epubparser,
    epubsimplifier,
    pbase,
    tpmodels_2024,
)

# Epub test files are downloaded from jw.org and cached here
CACHE_DIR = Path(__file__).parent / "cache" / "epub"
API_URL = "https://b.jw-cdn.org/apis/pub-media/GETPUBMEDIALINKS"
TIMEOUT = 60

# Download pattern: these months of every year from START_YEAR until today
START_YEAR = 2016
MONTHS = (1, 3, 4, 12)
# The publication is bi-monthly (odd months) since BIMONTHLY_YEAR
BIMONTHLY_YEAR = 2021
BIMONTHLY_MONTHS = (1, 3, 11)

# Cache subdir => jw.org language code
LANGUAGES = {"de": "X", "en": "E", "pt": "TPO", "pt_br": "T", "tk": "TK"}

CONTAINER = """<?xml version="1.0"?>
<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/c.opf"
 media-type="application/oebps-package+xml"/></rootfiles></container>"""
OPF = """<?xml version="1.0"?>
<package xmlns="http://www.idpf.org/2007/opf">
<metadata><title>{title}</title><language>{lang}</language></metadata>
<manifest><item href="nav.xhtml" media-type="application/xhtml+xml"
 properties="nav"/></manifest></package>"""
NAV = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"
 xmlns:epub="http://www.idpf.org/2007/ops"><body>
<nav epub:type="landmarks"><a href="x.xhtml">skip</a></nav>
<nav epub:type="toc"><a href="p1.xhtml">Cover</a></nav></body></html>"""
PAGE = """<?xml version="1.0" encoding="utf-8"?>
<html><body><p>Nothing&amp;more&#65;</p></body></html>"""

# ============================================================================ #
# Helpers


def epub_issues() -> list[str]:
    """Return all issues ('YYYYMM') of the download pattern until today."""
    today = datetime.date.today()
    return [
        f"{year}{month:02d}"
        for year in range(START_YEAR, today.year + 1)
        for month in (BIMONTHLY_MONTHS if year >= BIMONTHLY_YEAR else MONTHS)
        if (year, month) <= (today.year, today.month)
    ]


def fetch_epub(lang_dir: str, code: str, issue: str) -> Path | None:
    """Return the cached epub file; download it first, if missing."""
    path = CACHE_DIR / lang_dir / f"mwb_{code}_{issue}.epub"
    missing = path.with_suffix(".missing")
    if path.exists():
        return path
    if missing.exists():
        return None

    params = {
        "pub": "mwb",
        "issue": issue,
        "fileformat": "EPUB",
        "langwritten": code,
        "output": "json",
    }
    try:
        response = requests.get(API_URL, params=params, timeout=TIMEOUT)
        if response.status_code == 404:
            # Issue not published (e.g. bimonthly since 2021): remember it
            path.parent.mkdir(parents=True, exist_ok=True)
            missing.touch()
            return None
        response.raise_for_status()
        url = response.json()["files"][code]["EPUB"][0]["file"]["url"]

        print(f"Download {url} ...")
        part = path.with_name(path.name + ".part")
        path.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(url, stream=True, timeout=TIMEOUT) as response:
            response.raise_for_status()
            with part.open("wb") as fobj:
                for chunk in response.iter_content(chunk_size=1 << 16):
                    fobj.write(chunk)
        part.replace(path)
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        print(f"Skip {path.name}: {e}")
        return None
    finally:
        path.with_name(path.name + ".part").unlink(missing_ok=True)
    return path


def prune_cache(issues: list[str]) -> None:
    """Remove cached files, which are not part of the download pattern."""
    keep = {
        f"mwb_{code}_{issue}{suffix}"
        for code in LANGUAGES.values()
        for issue in issues
        for suffix in (".epub", ".missing")
    }
    for path in CACHE_DIR.glob("*/*"):
        if path.is_file() and path.name not in keep:
            print(f"Remove old {path.relative_to(CACHE_DIR)}")
            path.unlink()


def write_epub(
    path: Path,
    title: str = "Workbook 2026",
    lang: str = "en",
    nav: str = NAV,
    extra: dict[str, str] | None = None,
) -> Path:
    """Write a minimal epub with one page and return its path."""
    files = {
        "META-INF/container.xml": CONTAINER,
        "OEBPS/c.opf": OPF.format(title=title, lang=lang),
        "OEBPS/nav.xhtml": nav,
        "OEBPS/p1.xhtml": PAGE,
        **(extra or {}),
    }
    with zipfile.ZipFile(path, "w") as zf:
        for name, text in files.items():
            zf.writestr(name, text)
    return path


# ============================================================================ #
# Fixtures


@pytest.fixture(scope="session")
def epub_files() -> list[Path]:
    """Return the cached workbooks; download missing ones first.

    Session scope runs it before the per-test network block.
    """
    issues = epub_issues()
    prune_cache(issues)
    return [
        fname
        for lang_dir, code in sorted(LANGUAGES.items())
        for issue in issues
        if (fname := fetch_epub(lang_dir, code, issue))
    ]


# ============================================================================ #
# Tests: real workbooks


def test_workbooks_parse_to_meetings(
    epub_files: list[Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    if not epub_files:
        pytest.skip("No epub files available (offline?)")
    monkeypatch.setattr(epubparser, "DEBUG", True)
    epubparser.debug("", truncate=True)
    for fname in epub_files:
        # Images are not needed; dropping them keeps the cache small
        epubsimplifier.EpubSimplifier(fname).squeeze(["OEBPS/images/*"])

        importer = epubparser.EpubImporter(fname)
        meetings = importer.get_meetings()
        assert meetings, fname
        for meeting in meetings:
            assert isinstance(meeting, units.MNode), fname
            assert meeting.children, fname
            assert meeting.dt.year == importer.get_year(), fname
        assert repr(importer).startswith(f"[{meetings[0].dt.date()}]")
    assert (conf.CONFIGDIR_USER / "epubparser.log").stat().st_size


# ============================================================================ #
# Tests: helpers


def test_correct_whitespaces_collapses_and_removes() -> None:
    text = " a\u00a0\u00a0b\u00adc\u200bd \n e "
    assert epubparser.correct_whitespaces(text) == " a bcd e "
    assert epubparser.correct_whitespaces(text, strip=True) == "a bcd e"


def test_portuguese_study_with_comma() -> None:
    pattern = tpmodels_2024.pt.TpmLmm().study
    for text in ("(lmd lição 1 ponto 2)", "(lmd lição 1, ponto 2)"):
        match = factory.present(pbase.re_search(pattern, text))
        assert "2" in match.groupdict().values()


def test_weeks_of_month_skip_incomplete_first_week() -> None:
    # December 2026 starts on a Tuesday
    weeks = epubparser.get_weeks2month(2026, 12)
    assert weeks[0][0] == 7
    # June 2026 starts on a Monday
    assert epubparser.get_weeks2month(2026, 6)[0][0] == 1


def test_debug_is_silent_when_off(monkeypatch: pytest.MonkeyPatch) -> None:
    logfile = conf.CONFIGDIR_USER / "epubparser.log"
    logfile.unlink(missing_ok=True)
    monkeypatch.setattr(epubparser, "DEBUG", False)
    epubparser.debug("text")
    assert not logfile.exists()


def test_debug_appends_and_truncates(monkeypatch: pytest.MonkeyPatch) -> None:
    logfile = conf.CONFIGDIR_USER / "epubparser.log"
    monkeypatch.setattr(epubparser, "DEBUG", True)
    epubparser.debug("first", truncate=True)
    epubparser.debug("second")
    text = logfile.read_text(encoding="utf-8")
    assert "first" in text
    assert "second" in text
    epubparser.debug("", truncate=True)
    assert not logfile.read_text(encoding="utf-8")


# ============================================================================ #
# Tests: importer on synthetic epubs


def test_importer_reads_metadata_and_pages(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(write_epub(tmp_path / "a.epub"))
    assert importer.get_metadata()["language"] == ["en"]
    assert [p[0] for p in importer.pages] == ["Cover"]


def test_importer_language_synonyms(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(
        write_epub(tmp_path / "a.epub", lang="jw-tpo")
    )
    assert importer.get_lang() == "pt"
    assert importer.get_lang("jw-tpo") == "pt"
    assert importer.get_lang("de") == "de"


def test_importer_prefers_language_of_filename(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(write_epub(tmp_path / "mwb_x_1.epub"))
    assert importer.get_lang() == "de"


def test_importer_year_from_metadata(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(write_epub(tmp_path / "a.epub"))
    assert importer.get_year() == 2026


PAGE_NAV = NAV.replace("p1.xhtml", "202025003.xhtml")


def test_importer_year_from_page_name(tmp_path: Path) -> None:
    path = write_epub(
        tmp_path / "a.epub",
        title="Workbook",
        nav=PAGE_NAV,
        extra={"OEBPS/202025003.xhtml": PAGE},
    )
    assert epubparser.EpubImporter(path).get_year() == 2025


def test_importer_conflicting_years_fail(tmp_path: Path) -> None:
    path = write_epub(
        tmp_path / "a.epub",
        nav=PAGE_NAV,
        extra={"OEBPS/202025003.xhtml": PAGE},
    )
    with pytest.raises(ValueError, match="unique year"):
        epubparser.EpubImporter(path).get_year()


def test_importer_without_year_fails(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(
        write_epub(tmp_path / "a.epub", title="Workbook")
    )
    with pytest.raises(ValueError, match="unique year"):
        importer.get_year()


def test_importer_without_title_fails(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(write_epub(tmp_path / "a.epub"))
    del importer.metadata["title"]
    with pytest.raises(ValueError, match="unique year"):
        importer.get_year()


def test_importer_unknown_language_fails(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(
        write_epub(tmp_path / "a.epub", lang="xx")
    )
    with pytest.raises(ValueError, match="<xx>"):
        importer.get_meetings()


def test_importer_without_meetings_fails(tmp_path: Path) -> None:
    importer = epubparser.EpubImporter(
        write_epub(tmp_path / "a.epub", lang="de")
    )
    with pytest.raises(ValueError, match="not be verified"):
        importer.get_meetings()


def test_importer_missing_file_in_archive_fails(tmp_path: Path) -> None:
    path = tmp_path / "a.epub"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
    with pytest.raises(ValueError, match=r"container\.xml"):
        epubparser.EpubImporter(path)


def test_page_parser_keeps_body_text_only() -> None:
    parser = epubparser.EpubPageParser()
    parser.feed(
        "<html><head><title>T</title></head><body>"
        "<p>a&amp;b&#65;</p><script>x</script><br/>c<div>d  e</div>"
        "</body></html>"
    )
    parser.close()
    assert parser.get_text().strip() == "a&bA\nc\nd e"


def test_page_parser_marks_and_stops() -> None:
    def marker(
        p: epubparser.EpubPageParser,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> str:
        return ">" if tag == "li" else ""

    def stopper(
        p: epubparser.EpubPageParser,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> int:
        if dict(attrs).get("id") == "end":
            return epubparser.STOP_MODE_BEFORE
        return epubparser.STOP_MODE_NONE

    parser = epubparser.EpubPageParser(stopper, marker)
    parser.feed(
        "<body><ul><li> one</li><li>two</li></ul><p id='end'>x</p></body>"
    )
    assert parser.get_text().strip() == ">one\n>two"


def test_page_parser_stops_after_element() -> None:
    def stopper(
        p: epubparser.EpubPageParser,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> int:
        if tag == "div":
            return epubparser.STOP_MODE_AFTER
        return epubparser.STOP_MODE_NONE

    parser = epubparser.EpubPageParser(stopper)
    parser.feed("<body><div>in</div><p>out</p></body>")
    assert parser.get_text().strip() == "in"


# ============================================================================ #
# Tests: simplifier


def test_squeeze_removes_matching_files(tmp_path: Path) -> None:
    path = write_epub(tmp_path / "a.epub", extra={"OEBPS/images/x.jpg": "data"})
    epubsimplifier.EpubSimplifier(path).squeeze(["OEBPS/images/*"])
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
    assert "OEBPS/images/x.jpg" not in names
    assert "OEBPS/p1.xhtml" in names


def test_squeeze_keeps_file_without_matches(tmp_path: Path) -> None:
    path = write_epub(tmp_path / "a.epub")
    mtime = path.stat().st_mtime_ns
    epubsimplifier.EpubSimplifier(path).squeeze(["OEBPS/images/*"])
    assert path.stat().st_mtime_ns == mtime
