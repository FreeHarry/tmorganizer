# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Initialize this package/project.

The package represents an organizer for theocratic meetings of Jehovah's
Witnesses.

Pay attention to have this metadata not in contradiction to the information
within ``pyproject.toml``.
"""

import contextlib
import importlib.metadata
import sys
import tomllib
from pathlib import Path
from typing import TypedDict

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

VERSION: str | None = None
PYPROJECT_TOML = Path(PROJDIR, "pyproject.toml")
if PYPROJECT_TOML.is_file(follow_symlinks=False):
    # If we do develop on the package, means the 'pyproject.toml' does exists,
    # obtain version directly from it.
    # A broken file falls back to the metadata below.
    with (
        contextlib.suppress(OSError, KeyError, tomllib.TOMLDecodeError),
        PYPROJECT_TOML.open("rb") as f,
    ):
        VERSION = tomllib.load(f)["project"]["version"]
if not VERSION:
    # As fallback for all other situations, obtain version from metadata.
    with contextlib.suppress(importlib.metadata.PackageNotFoundError):
        # It can return 'None' for ill-defined metadata!
        VERSION = importlib.metadata.version(PKGNAME)
    if not VERSION:
        raise AttributeError("Version info is inaccessible!")


class PkgInfo(TypedDict):
    name: str
    title: str
    version: str
    brand: str
    build: str
    initfile: Path
    initdir: Path
    pkgdir: Path
    projdir: Path


# Combine metadata in one single map and provide it project wide.
PKG_INFO: PkgInfo = {
    "name": PKGNAME,
    "title": "TMOrganizer",
    "version": VERSION,
    "brand": "HCodeXX",
    "build": BUILD,
    "initfile": INITFILE,
    "initdir": INITDIR,
    "pkgdir": PKGDIR,
    "projdir": PROJDIR,
}
