#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Grabs all the used images from this package and build a python file that
contains it embedded.
"""

import os
import aclib.buildimglib
import aclib.ospath


# Set cwd to script dir
os.chdir(os.path.abspath(os.path.dirname(__file__)))

imagedir = os.path.abspath("images")
outputfile = os.path.abspath(os.path.join("..", "tmorganizer", "imglib.py"))

# Collect images from subroot and create image db
pinfo = aclib.ospath.Info(imagedir, fp="*.png", subdir=False)
aclib.buildimglib.build_image_db(
    sorted(pinfo.files), imagedir, outputfile, False)
