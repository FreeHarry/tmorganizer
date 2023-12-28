#=============================================================================#
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
#=============================================================================#

"""
The setup_nt module for this project. It uses cx_freeze for building the
package with the ms-windows executable in it.

See:
https://cx-freeze.readthedocs.io/en/latest/index.html
"""

import os
import subprocess

from cx_Freeze import setup, Executable

import ablib
import ablib.pkginfo

from tmorganizer import PKG_INFO

HERE = os.path.abspath(os.path.dirname(__file__))
FOP_DIR = os.path.expandvars(os.path.join("%ProgramFiles(x86)%", "fop"))
INNO_SETUP_EXE = os.path.expandvars(
    os.path.join("%ProgramFiles(x86)%", "Inno Setup 6", "iscc.exe"))
PKG_DATA_MAP = {
    "": [
        "include CHANGELOG.md LICENSE.txt",
    ],
    PKG_INFO["name"]: [
        "recursive-include config *",
        "recursive-include doc *",
        "recursive-include locale *.mo",
        "recursive-include resources *",
        "recursive-include templates *",
    ],
    (FOP_DIR, "fop"): [
        "global-include *",
        "prune examples",
    ]
}

#=============================================================================#

# Build setup
setup_args = {
    "name": PKG_INFO["name"],
    "version": 0,
    "author": PKG_INFO["author"],
    "options": {
        "build_exe": {
            "build_exe": "build",
            "includes": [],
            "excludes": ["tkinter"],
            "packages": [],
            "replace_paths": [("*", "")],
            "path": [],
            "optimize": 1,  # keep docstrings!
            "include_files": ablib.pkginfo.find_pkg_data_files(PKG_DATA_MAP),
            "zip_include_packages": ["*"],
            "zip_exclude_packages": [],
            "include_msvcr": True,
            "bin_path_excludes": [os.path.join("C:\\", "Program Files")],
            "silent": True,
        },
    },
    "executables": [
        Executable(
            script=os.path.join(PKG_INFO["name"], "launcher.py"),
            initScript="Console",
            base='Win32GUI',
            targetName="{}.exe".format(PKG_INFO["name"]),
            icon=os.path.join(PKG_INFO["name"], "resources", "app.ico"),
            copyright="{copyright}".format(**PKG_INFO),
            trademarks=PKG_INFO["trademarks"],
        ),
    ],
}
setup(**setup_args)

# Build windows installer with 'Inno Setup'
print("** Build the installer ...")
argv = [INNO_SETUP_EXE, os.path.join(HERE, "setup.iss")]
subprocess.run(argv)
