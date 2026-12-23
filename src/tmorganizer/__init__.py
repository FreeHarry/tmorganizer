"""Initialize this package/project.

A desktop application for planning and managing congregation meetings and
student assignments.

Keep this metadata consistent with the information
within 'pyproject.toml'.
"""

from __future__ import annotations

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
    # During development 'pyproject.toml' exists, so obtain the version
    # directly from it.
    # A broken file falls back to the metadata below.
    with (
        contextlib.suppress(OSError, KeyError, tomllib.TOMLDecodeError),
        PYPROJECT_TOML.open("rb") as f,
    ):
        VERSION = tomllib.load(f)["project"]["version"]
if not VERSION:
    # Otherwise, obtain version from metadata.
    with contextlib.suppress(importlib.metadata.PackageNotFoundError):
        # It can return 'None' for ill-defined metadata!
        VERSION = importlib.metadata.version(PKGNAME)
    if not VERSION:
        raise AttributeError("Version info is inaccessible!")


# The metadata in a single map, provided project-wide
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

# ============================================================================ #
# Types


class PkgInfo(TypedDict):
    """The package metadata, see :data:`PKG_INFO`."""

    name: str
    title: str
    version: str
    brand: str
    build: str
    initfile: Path
    initdir: Path
    pkgdir: Path
    projdir: Path
