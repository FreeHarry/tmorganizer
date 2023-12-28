#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
This script does all manually work for building the TMOrganizer installer
automatically in one step.

Check before installing:

* Are there no PNG-Files with 'Warnung: iCCP: known incorrect sRGB profile'?

* Are there any unusable print/debug messages?

* Is flag 'DEBUG' in 'parsing.py' off?

* Is flag 'IS_BETA' in 'tmoglob.py' off?

* Up to date?
  - Version date
  - Copyright info
  - Translation files (locale\*, scheme\*, messages.xml)
  - Help files (.chm)

* Is the version string correct?
  - tmogui.py (header and method self.loadOptions)
  - helpfiles/changelog.html
  - web/changelog.html
  - web/download.html
  - web/home.html
  - web/builds/latestversion

"""

import os
import sys
import subprocess
import shutil
import zipfile
import atexit


from tmorganizer import PKG_INFO

HERE = os.path.abspath(os.path.dirname(__file__))

# Global variables
appdir = os.path.join(HERE, "..")
builddir = os.path.join(HERE, "build")
backupdir = os.path.expandvars(r"%USERPROFILE%\Google Drive\Apps\TMOrganizer")
fopdir = os.path.expandvars(r"%ProgramFiles(x86)%\fop")
innosetup = os.path.expandvars(r"%ProgramFiles(x86)%\Inno Setup 5\iscc.exe")



def build_package():
    """Builds the TMOrganizer package"""
    print("** Remove existing build dir ...")
    os.chdir(HERE)
    if os.path.exists(builddir):
        shutil.rmtree(builddir)

    print("** Run 'setup_nt.py' ...")
    os.chdir(HERE)
    ret = subprocess.run(["py.exe", os.path.join(HERE, r"setup_nt.py"), "build"])

    return

    print("** Copy fop to build dir ...")
    os.chdir(HERE)
    shutil.copytree(fopdir, os.path.join(builddir, r"fop"),
                    ignore=shutil.ignore_patterns('examples'))
    print("Done!\n")

    print("** Compile package with InnoSetup ...")
    os.chdir(HERE)
    ret = subprocess.run([innosetup, r"tmorganizer.iss"])
    if ret.returncode:
        return
    print("Done!\n")

    print("** Move .exe to backup folder ...")
    os.chdir(HERE)
    appname = r"tmorganizer-{}.exe".format(PKG_INFO["version"])
    if os.path.exists(os.path.join(backupdir, appname)):
        os.remove(os.path.join(backupdir, appname))
    shutil.move(appname, backupdir)
    print("Done!\n")

    print("** Remove 'build' dir ...")
    os.chdir(HERE)
    if os.path.exists(builddir):
        shutil.rmtree(builddir)
    print("Done!\n")

    print("** Build source zipfile in backup folder ...")
    os.chdir(HERE)
    sourcename = r"tmorganizer-{}".format(PKG_INFO["version"])
    shutil.make_archive(os.path.join(backupdir, "source", sourcename),
                        "zip", appdir)
    print("Done!\n")

    # Write version string to web folder
    with open(os.path.join(HERE, "web", "builds", "latestversion"), "w") as f:
        f.write(PKG_INFO["version"])


#=============================================================================#

if __name__ == "__main__":
    # atexit.register(input, "\nPress enter to exit ... ")
    # result = input("Start packaging? [Y|N]")
    # if result.strip().lower() == "y":
    #     build_package()

    build_package()


