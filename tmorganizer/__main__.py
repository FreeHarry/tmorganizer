#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Starts the launcher when the package is run directly (as the main program).
"""

import sys
import os

# Add the base directory of the package to `sys.path` so we can import it
# more tolerant
pkg_base_dir = os.path.dirname(os.path.dirname(__file__))
if pkg_base_dir not in sys.path:
    sys.path.insert(0, pkg_base_dir)

from tmorganizer import launcher
