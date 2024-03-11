# ============================================================================ #
# Author and Copyright © 2019-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Configuration file for ablib.tools.builddoc.
All relative paths here reference to the path of this configuration file.
"""

import os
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
