# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
The setup_nt module for this project. It uses cx_freeze for building the
package with the ms-windows executable in it.

See:
https://cx-freeze.readthedocs.io/en/latest/index.html
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from ablib import pkginfo
from ablib.tools import buildpkg
from cx_Freeze import Executable, setup

# Some constants
HERE = Path(__file__).resolve().parent
NAME = "tmorganizer"
BUILDDIR = HERE / "build"
SRCDIR = Path("src", NAME)
INNO_SETUP_EXE = "iscc.exe"
INNO_SETUP_SCRIPT = HERE / "setup.iss"
FOP_DIR = Path(os.path.expandvars("%ProgramFiles(x86)%"), "fop")
PKG_DATA_MAP = {
    "": [
        "include CHANGELOG.md LICENSE.txt",
    ],
    SRCDIR: [
        "recursive-include bin *",
        "recursive-include config *",
        "recursive-include locale *.mo",
        "recursive-include resources *",
        "recursive-include templates *",
    ],
    (FOP_DIR, "bin/fop"): [
        "global-include *",
        "prune examples",
    ],
}

# ============================================================================ #


def post_process() -> None:
    """Do some necessary post operations."""
    print("** Copy html documentation to installers build dir...")
    docdir_dst = BUILDDIR / "docs"
    buildpkg.copy_doc(HERE, docdir_dst)
    print("Done")
    print()

    print("** Build the Windows installer with 'Inno Setup'...")
    if shutil.which(INNO_SETUP_EXE):
        iss_duplicate = buildpkg.create_iss_duplicate(HERE, INNO_SETUP_SCRIPT)
        try:
            argv = [INNO_SETUP_EXE, iss_duplicate]
            subprocess.run(argv)
        finally:
            iss_duplicate.unlink(missing_ok=True)
    else:
        print("Warning: Inno Setup is not on $PATH!")


# ============================================================================ #

# Build setup and run it.
# Missing arguments are taken from 'pyproject.toml'.
setup_args = {
    "options": {
        "build_exe": {
            "build_exe": BUILDDIR,
            "includes": [],
            "excludes": ["tkinter", "numpy", "matplotlib", "PIL"],
            "packages": [],
            "replace_paths": [("*", "")],
            "path": ["src"] + sys.path,
            "optimize": 1,  # keep docstrings!
            "include_files": pkginfo.find_pkg_data_files(PKG_DATA_MAP),
            "zip_include_packages": ["*"],
            "zip_exclude_packages": [],
            "include_msvcr": False,
            "silent": True,
        },
    },
    "executables": [
        Executable(
            script=Path(SRCDIR, "__main__.py"),
            init_script="console",
            base="gui",
            target_name=NAME,
            icon=Path(SRCDIR, "resources", "app.ico"),
        ),
    ],
}
setup(**setup_args)

# Post processing: Build html documentation and the windows installer.
print()
post_process()
