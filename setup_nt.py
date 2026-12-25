"""Build the Windows executable and installer with cx_Freeze.

See https://cx-freeze.readthedocs.io/en/latest/index.html
"""

import shutil
import subprocess
import sys
from pathlib import Path

import ablib
from ablib import pkginfo
from ablib.tools import buildpkg

# Windows-only dev dependency, absent on other platforms
from cx_Freeze import Executable, setup  # ty: ignore[import-not-found]

# Some constants
HERE = Path(__file__).resolve().parent
NAME = "tmorganizer"
BUILDDIR = HERE / "build"
SRCDIR = Path("src", NAME)
SCRIPTS = HERE / "dev" / "scripts"
SITE = HERE / "docs" / "build" / "site"
INNO_SETUP_EXE = "iscc.exe"
INNO_SETUP_SCRIPT = HERE / "setup.iss"
PKG_DATA_MAP: pkginfo.DataMap = {
    "": [
        "include CHANGELOG.md LICENSE.txt",
    ],
    SRCDIR: [
        "recursive-include bin/weasyprint *",
        "recursive-include locale *.mo",
        "include resources/*.ico",
        "recursive-include templates *",
    ],
    # The translations of ablib's own texts
    Path(ablib.__file__).parent: [
        "recursive-include locale *.mo",
    ],
}
# ImageLibrary looks for the icons beside the zipped code
PKG_ZIP_DATA_MAP: pkginfo.DataMap = {
    (Path(ablib.__file__).parent, "ablib"): [
        "recursive-include resources/images *",
    ],
    (SRCDIR, NAME): [
        "include resources/images/*.svg",
    ],
}

# ============================================================================ #
# Build steps


def post_process() -> None:
    """Add the manual; build the installer, if possible."""
    print("** Copy the manual...")
    shutil.copytree(SITE, BUILDDIR / "docs", dirs_exist_ok=True)

    print("** Build the Windows installer with 'Inno Setup'...")
    if shutil.which(INNO_SETUP_EXE):
        iss_duplicate = buildpkg.create_iss_duplicate(HERE, INNO_SETUP_SCRIPT)
        try:
            argv = [INNO_SETUP_EXE, iss_duplicate]
            subprocess.run(argv)  # noqa: S603 - Inno Setup, own script
        finally:
            iss_duplicate.unlink(missing_ok=True)
    else:
        print("Warning: Inno Setup is not on $PATH!")


# ============================================================================ #
# Build

# Download missing third-party files (VC_redist, WeasyPrint).
subprocess.run(  # noqa: S603 - own interpreter and script
    [sys.executable, str(SCRIPTS / "fetch_assets.py"), "all"],
    check=True,
)

# Build the website, which is also the manual.
subprocess.run(  # noqa: S603 - own interpreter and script
    [sys.executable, str(SCRIPTS / "build_site.py")],
    check=True,
)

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
            "path": ["src", *sys.path],
            "optimize": 1,  # keep docstrings!
            "include_files": pkginfo.find_pkg_data_files(PKG_DATA_MAP),
            "zip_includes": pkginfo.find_pkg_data_files(PKG_ZIP_DATA_MAP),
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

# Post processing: Add the manual and build the windows installer.
print()
post_process()
