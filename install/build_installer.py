# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        build_installer.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    02.06.2017
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
This script does all manually work for building the TMOrganizer installer
automatically in one step.

"""

import os
import sys
import subprocess
import shutil
import zipfile
import atexit

# global variables
curdir = os.path.dirname(os.path.realpath(sys.argv[0]))
appdir = os.path.join(curdir, "..")
builddir = os.path.join(curdir, "build")
backupdir = os.path.expandvars(r"%USERPROFILE%\Google Drive\Apps\TMOrganizer")
fopdir = os.path.expandvars(r"%ProgramFiles(x86)%\fop")
innosetup = os.path.expandvars(r"%ProgramFiles(x86)%\Inno Setup 5\iscc.exe")

def get_version_str():
    """Return the TMOrganizer version string"""
    with open(os.path.join(appdir, r"web\builds\latestversion"), "r") as f:
        version, *info = f.read().strip().split(":", 1)
    return version

def build_package():
    """Builds the TMOrganizer package"""
    print("** Remove existing 'build' dir ...")
    os.chdir(curdir)
    if os.path.exists(builddir):
        shutil.rmtree(builddir)
    print("Done!\n")

    print("** Generate CHM-help archives ...")
    os.chdir(os.path.join(appdir, r"helpfiles"))
    ret = subprocess.run([os.path.join(appdir, r"helpfiles\build_chm.bat")])
    print("Done!\n")

    print("** Run 'setup_cx.py' ...")
    os.chdir(appdir)
    ret = subprocess.run(["py.exe", os.path.join(appdir, r"setup_cx.py")])
    version  = get_version_str()  # version is written within setup script!
    print("Done for version {}!\n".format(version))

    print("** Copy fop to build dir ...")
    os.chdir(curdir)
    shutil.copytree(fopdir, os.path.join(builddir, r"fop"),
        ignore=shutil.ignore_patterns('examples'))
    print("Done!\n")

    print("** Compile package with InnoSetup ...")
    os.chdir(curdir)
    ret = subprocess.run([innosetup, r"tmorganizer.iss"])
    if ret.returncode:
        return
    print("Done!\n")

    print("** Move .exe to backup folder ...")
    os.chdir(curdir)
    appname = r"tmorganizer-{}.exe".format(version)
    if os.path.exists(os.path.join(backupdir, appname)):
        os.remove(os.path.join(backupdir, appname))
    shutil.move(appname, backupdir)
    print("Done!\n")

    print("** Remove 'build' dir ...")
    os.chdir(curdir)
    if os.path.exists(builddir):
        shutil.rmtree(builddir)
    print("Done!\n")

    print("** Build source zipfile in backup folder ...")
    os.chdir(curdir)
    sourcename = r"tmorganizer-{}".format(version)
    shutil.make_archive(os.path.join(backupdir, "source", sourcename),
        "zip", appdir)
    print("Done!\n")


#=============================================================================#

if __name__ == "__main__":
    atexit.register(input, "\nPress enter to exit ... ")
    result = input("Start packaging? [Y|N]")
    if result.strip().lower() == "y":
        build_package()
