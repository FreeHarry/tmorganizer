# Tests
#
# 1. Change working directory to the parent of folder 'tests'
# 2. Just call: ``python -m unittest``
#
# Form more info see ...
# https://docs.python.org/3/library/unittest.html#command-line-interface
#

import sys
from pathlib import Path

# Add the base directory of the package to `sys.path` so we can import it.
pkg_base_dir = str(Path(__file__).parent.parent / "src")
if pkg_base_dir not in sys.path:
    sys.path.insert(0, str(pkg_base_dir))
