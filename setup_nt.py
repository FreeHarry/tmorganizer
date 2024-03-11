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
import re
import shutil
import subprocess
import sys
import tempfile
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


def create_iss_duplicate():
    """Create and return a duplicate of the original iss-file. It updates
    some specific definitions while duplicating the file.
    """
    pinfo = buildpkg.read_pyproject_toml(HERE)
    regex = re.compile(
        '^#define +(?P<key>[a-zA-Z_]\w*) +"(?P<value>[^"]+)"', flags=re.M
    )
    repl_map = {
        "MyAppVersion": pinfo["project"]["version"],
        "MyAppSourceDir": str(BUILDDIR),
        "MyAppInstallerMarker": buildpkg.INSTALLER_MARKER,
    }

    def _replacer(matchobj):
        """Insert the correct value from the replace-map."""
        full = matchobj.group(0)
        key = matchobj.group("key")
        if key in repl_map:
            pos = matchobj.start(0)
            start, end = matchobj.span("value")
            full = full[: start - pos] + repl_map[key] + full[end - pos :]
        return full

    with tempfile.NamedTemporaryFile(
        "w+", encoding="utf-8-sig", dir=INNO_SETUP_SCRIPT.parent, delete=False
    ) as fobj:
        content = INNO_SETUP_SCRIPT.read_text(encoding="utf-8-sig")
        content = regex.sub(_replacer, content)
        fobj.write(content)
        return Path(fobj.name)


def post_process() -> None:
    """Do some necessary post operations."""
    print("** Copy html documentation to installers build dir...")
    docdir_dst = BUILDDIR / "doc"
    buildpkg.copy_doc(HERE, docdir_dst)
    print("Done")
    print()

    print("** Build the Windows installer with 'Inno Setup'...")
    if shutil.which(INNO_SETUP_EXE):
        iss_duplicate = create_iss_duplicate()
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
            init_script="Console",
            base="Win32GUI",
            target_name=NAME,
            icon=Path(SRCDIR, "resources", "app.ico"),
        ),
    ],
}
setup(**setup_args)

# Post processing: Build html documentation and the windows installer.
print()
post_process()
