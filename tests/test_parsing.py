# ============================================================================ #
# Author and Copyright © 2004-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Contains tests to the designated module.
"""

import unittest
from pathlib import Path

from src.tmorganizer.parsing import epubparser, epubsimplifier


class BaseTests(unittest.TestCase):
    def test_epub_parsing(self):
        epubparser.DEBUG = True
        epubparser.debug("", truncate=True)

        path = Path(__file__).parent / "epub"
        subpaths = list(path.iterdir())
        for subpath in sorted(subpaths):
            if not subpath.is_dir():
                continue
            for fname in sorted(subpath.glob("*.epub")):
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
