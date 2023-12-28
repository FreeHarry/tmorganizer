#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Build the chm-archives.
"""

import os
import subprocess

CWD = os.getcwd()
HERE = os.path.abspath(os.path.dirname(__file__))
HHC_EXE = os.path.expandvars(
    os.path.join("%ProgramFiles(x86)%", "HTML Help Workshop", "hhc.exe"))

# Build the chm-archives
try:
    os.chdir(HERE)
    for name in ["TMOrganizer-en.hhp", "TMOrganizer-de.hhp"]:
        argv = [HHC_EXE, os.path.join(HERE, name)]
        subprocess.run(argv)
finally:
    os.chdir(CWD)
