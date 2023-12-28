# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        build_imgpy.py
Author:      Hanöfner Harald
Created:     04.11.2015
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


# collect images from subroot and create image db
pinfo = hhPinfo.Info(imagedir, fp="*.png")
hhBuildImgPy.build_image_db(list(pinfo.files), imagedir, outputfile, False)

