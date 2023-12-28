#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
The setup_nt module for this project. It uses cx_freeze for building the
package with the ms-windows executable in it.

See:
https://cx-freeze.readthedocs.io/en/latest/index.html
"""

import os
import sys
import glob

from cx_Freeze import setup, Executable

import aclib
from tmorganizer import PKG_INFO

HERE = os.path.abspath(os.path.dirname(__file__))

#=============================================================================#
# Define package data files


def get_include_files(data):
    files = []
    for pkg_name, patternlist in data.items():
        root = os.path.abspath(pkg_name)
        for pattern in patternlist:
            for path in glob.glob(os.path.join(root, pattern), recursive=True):
                subroot = os.path.relpath(path, start=root)
                files.append((path, subroot))
    return files


PKG_DATA = {
    "": [
        "CHANGELOG.md",
        "LICENSE.txt",
    ],
    PKG_INFO["name"]: [
        os.path.join("config", "**"),
        os.path.join("doc", "**"),
        os.path.join("locale", "**", "*.mo"),
        os.path.join("resources", "**"),
        os.path.join("templates", "**"),
    ],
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
            "excludes": [],
            "packages": [],
            "replace_paths": [("*", "")],
            "path": [],
            "optimize": 1,  # keep docstrings!
            "include_files": get_include_files(PKG_DATA),
            "zip_include_packages": ["*"],
            "zip_exclude_packages": [],
            "include_msvcr": True,
            "silent": True,
        },
    },
    "executables": [
        Executable(
            script=os.path.join(PKG_INFO["name"], "launcher.py"),
            initScript=os.path.join(os.path.dirname(
                aclib.__file__), "cxfreezeboot.py"),
            base='Win32GUI',
            targetName="{}.exe".format(PKG_INFO["name"]),
            icon=os.path.join(PKG_INFO["name"], "resources", "app.ico"),
            copyright="{copyright} {author}".format(**PKG_INFO),
            trademarks=PKG_INFO["trademarks"],
        ),
    ],
}
setup(**setup_args)
