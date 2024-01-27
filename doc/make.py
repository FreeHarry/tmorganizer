# ============================================================================ #
# Author and Copyright © 2019-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Configuration file for builddoc.py.
All relative paths here reference to the path of this configuration file.
"""

import os
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
IS_WINNT = os.name == "nt"

# ============================================================================ #
# Define here the builddoc options ...

sourcedir = "source"
builddir = "build"
sphinxopts = []
translations = ["de"]

# Only for automatic mode.
builders = ["html"]


def postprocess(lang, builder, builddir):
    """
    Copy the html directory build to the right folder in the applications
    docpath.
    """
    if builder == "html":
        html_doc = Path(builddir, builder)
        if html_doc.exists():
            subdir = "{}-{}".format(lang or "en", builder)
            app_docpath = Path("..") / "src/tmorganizer/doc" / subdir
            os.makedirs(app_docpath, exist_ok=True)
            print("copying '{}' to '{}'".format(html_doc, app_docpath))
            if app_docpath.exists():
                shutil.rmtree(app_docpath)
            shutil.copytree(html_doc, app_docpath)
