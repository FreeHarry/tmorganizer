# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Contains tests to the designated module.
"""

import datetime
import unittest
from pathlib import Path

import requests

from src.tmorganizer.parsing import epubparser, epubsimplifier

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

# ============================================================================ #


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


# ============================================================================ #


class BaseTests(unittest.TestCase):
    def test_epub_parsing(self):
        epubparser.DEBUG = True
        epubparser.debug("", truncate=True)

        issues = epub_issues()
        prune_cache(issues)
        fnames = [
            fname
            for lang_dir, code in sorted(LANGUAGES.items())
            for issue in issues
            if (fname := fetch_epub(lang_dir, code, issue))
        ]
        if not fnames:
            self.skipTest("No epub files available (offline?)")

        for fname in fnames:
            # Remove all images from epub file, if necessary, to
            # store the epub file only with a minimized size.
            epub_simplifier = epubsimplifier.EpubSimplifier(fname)
            epub_simplifier.squeeze(["OEBPS/images/*"])

            # Check the parsing of the epub file and output it
            print(epubparser.EpubImporter(fname))
            print("=" * 79)


# ============================================================================ #

if __name__ == "__main__":
    unittest.main()
