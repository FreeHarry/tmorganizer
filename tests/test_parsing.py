#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2004-2019
# License:    MIT License
#=============================================================================#

"""
Contains tests to the designated module.
"""

import os
import unittest
import glob

from tmorganizer.parsing import epubparser, epubsimplifier


class BaseTests(unittest.TestCase):

    def test_epub_parsing(self):
        # epubparser.DEBUG = True
        # epubparser.debug("", truncate=True)

        path = os.path.join(os.path.dirname(__file__), "epub")
        for name in sorted(os.listdir(path)):
            subpath = os.path.join(path, name)
            if os.path.isdir(subpath):
                pattern = os.path.join(subpath, "*.epub")
                for fname in sorted(glob.glob(pattern)):
                    # 1: Remove all images from epub file, if necessary, to
                    # store the epub file only with a minimized size.
                    epub_simplifier = epubsimplifier.EpubSimplifier(fname)
                    epub_simplifier.squeeze(["OEBPS/images/*"])

                    # 2: Check the parsing of the epub file and output it
                    print(epubparser.EpubImporter(fname))
                    print("="*79)


#=============================================================================#

if __name__ == '__main__':
    unittest.main()
