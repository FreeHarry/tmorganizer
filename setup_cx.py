# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        setup_cx.py
Author:      Hanöfner Harald
Created:     31.03.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Freezing into an executable package with cx_Freeze.

"""

import sys, os
from cx_Freeze import setup, Executable

from tmogui import __version__, __author__

#=============================================================================#

# set target path
targetDir = os.path.abspath(r"install\build")
#targetDir = r"build"

# set build command
args = sys.argv
args.append("build_exe")

# set includes, excludes ...
includes = []
excludes = []
packages = []
path = []
zip_include_packages = ["*"]
zip_exclude_packages = []

# set application depended files
include_files = [
    (r"app.ico", r"app.ico"),
    (r"app-file.ico", r"app-file.ico"),
    (r"update.ico", r"update.ico"),
    (r"locale\de\LC_MESSAGES\TMOrganizer.mo",
        r"locale\de\LC_MESSAGES\TMOrganizer.mo"),
    (r"help", r"help"),
    (r"templates", r"templates"),
    (r"config\schemes", r"config\schemes"),
    (r"config\config_fop.xml", r"config\config_fop.xml"),
    (r"config\FreeMono.ttf", r"config\FreeMono.ttf"),
    (r"config\FreeMono.xml", r"config\FreeMono.xml"),
    (r"config\xml2pdf.cmd", r"config\xml2pdf.cmd"),
    (r"config\license.txt", r"config\license.txt"),
    #(r"..\..\misc\redist-ucrt\DLLs\x86", "."),
    #os.path.join(os.path.dirname(sys.executable), "vcruntime140.dll"),
    ]

# set options
options = {
    "build_exe": {
        "build_exe": targetDir,
        "includes": includes,
        "excludes": excludes,
        "packages": packages,
        "path": path,
        "optimize": 1,  # keep docstrings!
        "include_files": include_files,
        "zip_include_packages": zip_include_packages,
        "zip_exclude_packages": zip_exclude_packages,
        #"include_msvcr": True,
        "silent": True,
        },
    }

# set executables
executable_1 = Executable(
    script = r"tmogui.py",
    targetName = "TMOrganizer.exe",
    base = 'Win32GUI',
    icon = 'app.ico',
    copyright = "(C) {}".format(__author__),
    trademarks = "",
    initScript = os.path.abspath(r"..\..\lib\hhCxFreezeBootInit.py"),
    )

# run the setup
setup(
    version = __version__,
    name = "TMOrganizer",
    author = __author__,
    options = options,
    executables = [executable_1],
    )

#=============================================================================#
# do final things                                                             #
#=============================================================================#

# write version string to web folder
with open(os.path.abspath(r"web\builds\latestversion"), "w") as f:
    f.write(__version__)

# create empty folders
for folder in [r"config", r"backup"]:
    folder = os.path.join(targetDir, folder)
    if not os.path.exists(folder):
        os.makedirs(folder)


print("Finish!")
