# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        build_imgpy.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Grabs all the used images from this package and build a python file that
contains it embedded.

"""

import os
import hhBuildImgPy
import hhPinfo


# set roots, path, dirs ...
os.chdir(os.path.abspath(os.path.dirname(__file__)))

# sources
pathssource = r"%USERPROFILE%\Pictures\Icons\16x16"
zipfilepath = r"%USERPROFILE%\Eigene Dateien\Eigene Bilder\icons\open_icon_library-standard-0.11.zip"
ziproot = r"open_icon_library-standard\icons\png\16x16"
imagedir = os.path.abspath("images")
pydir = os.path.abspath(r"..")

# destinations
outputfile = os.path.abspath(r"..\tmoimg.py")

######

# searching pyfiles to images with filter
filter1 = hhBuildImgPy.Filter(r"tmoimg.bmp(", ")")
filter2 = hhBuildImgPy.Filter(r"tmoimg.num(", ")")
filter3 = hhBuildImgPy.Filter(r"getter(", ")")
filter4 = hhBuildImgPy.Filter(r"Column(", ")", 1)
imagenames = hhBuildImgPy.find_imgnames([pydir],
    [filter1.findall, filter2.findall, filter3.findall, filter4.findall],
    ".png")

# extract images from icon library
#hhBuildImgPy.extract_images_from_zipfile(imagenames, imagedir, zipfilepath, ziproot)

# extract images from source path
#hhBuildImgPy.extract_images_from_path(imagenames, imagedir, pathssource)

# collect images from subroot and create image db
pinfo = hhPinfo.Info(imagedir, fp="*.png")
hhBuildImgPy.build_image_db(list(pinfo.files), imagedir, outputfile, False)


#import glob

#total = set()
#include = set()
#exclude = set()

#for path in pinfo.files:
#    relpath = os.path.relpath(path, imagedir)
#    name = os.path.splitext(relpath)[0]
#    total.add(name)

#    for pypath in glob.glob(pydir+"\*.py"):
#        with open(pypath, "r", encoding="utf-8") as f:
#            buf = f.read()
#            if "'{}'".format(name) in buf or '"{}"'.format(name) in buf:
#                include.add(name)
#                print("{:30} => {}".format(name, pypath))


#exclude = total - include
#for name in sorted(exclude):
#    print(name)







