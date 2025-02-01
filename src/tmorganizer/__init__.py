# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Initialize this package/project.

The package represents an organizer for theocratic meetings of Jehovah's
Witnesses.

Pay attention to have this metadata not in contradiction to the information
within ``pyproject.toml``.
"""

import sys
from pathlib import Path

VERSION = "2.7.4"
PKGNAME = "tmorganizer"

if hasattr(sys, "frozen"):
    INITFILE = Path(sys.executable).resolve()
    INITDIR = INITFILE.parent
    PKGDIR = INITDIR
    PROJDIR = INITDIR
else:
    INITFILE = Path(__file__).resolve()
    INITDIR = INITFILE.parent
    PKGDIR = INITDIR.parent
    PROJDIR = PKGDIR.parent

try:
    BUILD = str(int(INITFILE.stat().st_mtime))
except (OSError, ValueError):
    BUILD = ""

# Combine metadata in one single map and provide it project wide.
PKG_INFO = dict(
    name=PKGNAME,
    title="TMOrganizer",
    version=VERSION,
    brand="HCodeXX",
    build=BUILD,
    initfile=INITFILE,
    initdir=INITDIR,
    pkgdir=PKGDIR,
    projdir=PROJDIR,
)
