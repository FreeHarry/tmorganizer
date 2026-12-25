"""Shrinking of epub files by removing unneeded files."""

import fnmatch
import io
import zipfile
from pathlib import Path

# ============================================================================ #
# Simplifier


class EpubSimplifier:
    """Tool that removes unneeded files from an epub file."""

    def __init__(self, fname: Path) -> None:
        """Work on the epub file ``fname``."""
        self.fname = fname

    # ========== #

    def squeeze(self, path_pattern: list[str] | None = None) -> None:
        """Remove all paths matching one of the glob patterns from the file."""
        if path_pattern is None:
            path_pattern = []
        exclude = set()
        buffer = io.BytesIO()
        with (
            zipfile.ZipFile(buffer, "w") as zout,
            zipfile.ZipFile(self.fname, "r") as zin,
        ):
            for zinfo in zin.infolist():
                for p in path_pattern:
                    if fnmatch.fnmatch(zinfo.filename, p):
                        exclude.add(zinfo.filename)
                        break
            for zinfo in zin.infolist():
                if zinfo.filename not in exclude:
                    zout.writestr(zinfo, zin.read(zinfo.filename))

        # Write the reduced file back to path, but only when necessary
        if exclude:
            buffer.seek(0)
            Path(self.fname).write_bytes(buffer.read())
        buffer.close()
