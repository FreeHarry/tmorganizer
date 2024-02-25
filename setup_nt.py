# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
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

import ablib.pkginfo
from cx_Freeze import Executable, setup

HERE = Path(__file__).resolve().parent
NAME = "tmorganizer"
BUILDDIR = HERE / "build"
SRCDIR = Path("src", NAME)
INNO_SETUP_EXE = "iscc.exe"
FOP_DIR = Path(os.path.expandvars("%ProgramFiles(x86)%"), "fop")

PKG_DATA_MAP = {
    "": [
        "include CHANGELOG.md LICENSE.txt",
    ],
    SRCDIR: [
        "recursive-include bin *",
        "recursive-include config *",
        "recursive-include doc *",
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


def post_process():
    """Do some necessary post operations."""
    docdir = HERE / "doc"

    print("** Build html documentation...")
    argv = ["builddoc", docdir / "make.py"]
    subprocess.run(argv + ["clean"])  # Ensure a clean build
    subprocess.run(argv + ["auto"])
    print()

    print("** Copy html documentation to installers build dir...")
    for html_path in Path(docdir / "build").glob("html*"):
        dst = BUILDDIR / "doc" / html_path.name
        shutil.copytree(html_path, dst, dirs_exist_ok=True)
    print("Done")
    print()

    print("** Build the Windows installer with 'Inno Setup'...")
    if shutil.which(INNO_SETUP_EXE):
        argv = [INNO_SETUP_EXE, HERE / "setup.iss"]
        subprocess.run(argv)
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
            "include_files": ablib.pkginfo.find_pkg_data_files(PKG_DATA_MAP),
            "zip_include_packages": ["*"],
            "zip_exclude_packages": [],
            "include_msvcr": False,
            "silent": True,
        },
    },
    "executables": [
        Executable(
            script=Path(SRCDIR, "__main__.py"),
            init_script="Console",
            base="Win32GUI",
            target_name=NAME,
            icon=Path(SRCDIR, "resources", "app.ico"),
        ),
    ],
}
setup(**setup_args)

# Post processing: Build the windows installer.
print()
post_process()
