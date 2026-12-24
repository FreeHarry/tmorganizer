"""Entry point to run the package as a program.

You can do this by ...

..  code-block:: shell

    # Ensure you stay at the correct working directory.

    $ python ./pkgdir/src/pkgname
    $ python ./pkgname/__main__.py
    $ python ./pkgname
    $ python -m pkgname
"""

# Python loads this codec at the first connection; within a thread this may
# raise a LookupError if the standard library is in a ZIP (frozen app).
import encodings.idna  # noqa: F401 - loaded before any thread
import sys
from pathlib import Path

import ablib.logkit

# Add the base directory of the package to `sys.path` so we can import it
# more tolerant.
if not hasattr(sys, "frozen"):
    pkg_base_dir = str(Path(__file__).parent.parent)
    if pkg_base_dir not in sys.path:
        sys.path.insert(0, pkg_base_dir)

# If sys.stderr doesn't exist, redirect all to a logfile at
# the earliest point of the application run.
if not sys.stderr:
    ablib.logkit.init_sys_stderr_redirecting()

# We must have the following import exactly at this point.
from tmorganizer.launcher import launch  # isort: skip

if __name__ == "__main__":
    launch()
