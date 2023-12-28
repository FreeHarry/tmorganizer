#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
A simplifier for epub flies. It can be used for reducing the file size of epub
files during squeezing/eliminating unnecessary stuff.
"""

import io
import fnmatch
import zipfile


class EpubSimplifier:
    def __init__(self, fname):
        """
        Allows to simplify an epub file.
        fname = the filename of the epub file
        """
        self.fname = fname

    def squeeze(self, path_pattern=[]):
        """
        It squeezes the epub file, means it will remove all paths matching the
        given path pattern list.
        """
        exclude = set()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zout:
            with zipfile.ZipFile(self.fname, "r") as zin:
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
            with open(self.fname, "wb") as f_new:
                f_new.write(buffer.read())
        buffer.close()
