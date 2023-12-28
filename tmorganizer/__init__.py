# ============================================================================ #
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Initialize this package/project.

Do not import nonnative modules/packages here. Otherwise you cannot retrieve
package information without installing these before.
"""

import os
import sys

if hasattr(sys, "frozen"):
    INITFILE = os.path.abspath(sys.executable)
    INITDIR = os.path.dirname(INITFILE)
    PKGDIR = INITDIR
else:
    INITFILE = os.path.abspath(__file__)
    INITDIR = os.path.dirname(INITFILE)
    PKGDIR = os.path.dirname(INITDIR)

PKG_INFO = dict(
    name="tmorganizer",
    title="TMOrganizer",
    description="Organizer for theocratic meetings of Jehovah's Witnesses.",
    version="2.4",
    date="2020-09-16",
    author="Harald Hanöfner",
    maintainer="Harald Hanöfner",
    copyright="Copyright © 2016-2020 Harald Hanöfner",
    license="MIT License",
    author_email="support@tmorganizer.4hy.de",
    url="https://www.tmorganizer.4hy.de",
    brand="HCodeXX",
    trademarks="",
    keywords="theocratic ministry jw meeting",
    python_requires=">=3.6",
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Operating System :: Microsoft :: Windows",
        "Intended Audience :: End Users/Desktop",
        "Topic :: Utilities",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.6",
    ],
    initfile=INITFILE,
    initdir=INITDIR,
    pkgdir=PKGDIR,
)
