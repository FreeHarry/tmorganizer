#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Initialize this package/project.

Do not import nonnative modules/packages here. Otherwise you cannot retrieve
package information without installing these before.
"""

import sys
import os

PKG_INFO = dict(
    name="tmorganizer",
    label="TMOrganizer",
    title="TMOrganizer",
    description="Organizer for theocratic meetings of Jehovah's Witnesses.",
    version="2.2.post2",
    date="2019-08-03",
    author="Hanöfner Harald",
    maintainer="Hanöfner Harald",
    copyright="(C) 2016-2019",
    license="MIT License",
    author_email="support@tmorganizer.4hy.de",
    url="http=//www.tmorganizer.4hy.de",
    brand="HarryH-Software",
    trademarks="",
    keywords="theocratic ministry jw meeting",
    python_requires='>=3.6',
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Operating System :: Microsoft :: Windows",
        "Intended Audience :: End Users/Desktop",
        "Topic :: Utilities",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.6",
    ],
    initfile=os.path.abspath(hasattr(sys, "frozen") and
                             sys.executable or __file__),
    basepath=os.path.dirname(os.path.abspath(hasattr(sys, "frozen") and
                             sys.executable or os.path.dirname(__file__))),
)
