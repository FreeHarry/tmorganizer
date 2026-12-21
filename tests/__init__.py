"""Test suite; puts 'src' on :data:`sys.path` so the package imports."""

import sys
from pathlib import Path

pkg_base_dir = str(Path(__file__).parent.parent / "src")
if pkg_base_dir not in sys.path:
    sys.path.insert(0, str(pkg_base_dir))
