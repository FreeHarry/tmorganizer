# ============================================================================ #
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Starts the launcher when the package is run directly (as the main program).

Exemplarily you can run this package as ...::

    $ python grandparentdir/parentdir
    $ python parentdir/__main__.py
    $ python parentdir
    $ python -m parentdir
"""

import os
import sys

import ablib.logkit

# Add the base directory of the package to `sys.path` so we can import it
# more tolerant
if not hasattr(sys, "frozen"):
    pkg_base_dir = os.path.dirname(os.path.dirname(__file__))
    if pkg_base_dir not in sys.path:
        sys.path.insert(0, pkg_base_dir)

# In the case sys.stderr is not existing we will redirect all to a logfile at
# the earliest point of this application run.
if not sys.stderr:
    ablib.logkit.init_sys_stderr_redirecting()

from tmorganizer import launcher  # isort:skip

launcher.launch()
