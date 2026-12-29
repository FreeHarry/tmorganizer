"""Run the launcher when the package is started directly.

..  code-block:: shell

    $ uv run tmorganizer
    $ uv run -m tmorganizer
"""

# Python loads this codec at the first connection; within a thread this may
# raise a LookupError if the standard library is in a ZIP (frozen app).
import encodings.idna  # noqa: F401 - loaded before any thread
import sys

import ablib.logkit

# If sys.stderr doesn't exist, redirect all to a logfile at
# the earliest point of the application run.
if not sys.stderr:
    ablib.logkit.init_sys_stderr_redirecting()

# We must have the following import exactly at this point.
from tmorganizer.launcher import launch  # isort: skip

if __name__ == "__main__":
    launch()
