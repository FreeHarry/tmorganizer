# ============================================================================ #
# Author and Copyright © 2019-2020 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Configuration file for builddoc.py.
All relative paths here reference to the path of this configuration file.
"""

import os
import shutil
from pathlib import Path

HERE = Path(os.path.abspath(__file__)).parent
IS_WINNT = os.name == "nt"

# ============================================================================ #
# Define here the builddoc options ...

sourcedir = "source"
builddir = "build"
sphinxopts = ""

builders = ["html", "htmlhelp"]
translations = ["de"]
hhc = Path(os.path.expandvars("%ProgramFiles(x86)%/HTML Help Workshop/hhc.exe"))


def postprocess(lang, builder, builddir):
    """Copy the chm-archiv to the right folder in the applications docpath"""
    if builder == "htmlhelp" and IS_WINNT:
        chm = list(Path(builddir, builder).glob("*.chm"))
        if chm:
            app_docpath = Path("..") / "tmorganizer/doc" / (lang or "en")
            print("copying '{}' to '{}'".format(chm[0], app_docpath))
            os.makedirs(app_docpath, exist_ok=True)
            try:
                shutil.copy2(chm[0], app_docpath)
            except shutil.SameFileError as err:
                pass
