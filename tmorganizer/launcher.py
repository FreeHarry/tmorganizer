#=============================================================================#
# Author and Copyright © 2016-2020 Harald Hanöfner
# MIT License
#=============================================================================#

"""
Launch this project.
"""

import sys
import ablib.errlog

# Before all other we will redirecting all errors to a logfile if the file
# is frozen (a `cx_Freeze` specific attribute).
if hasattr(sys, "frozen"):
    ablib.errlog.init()

# Do import :mod:`conf` primary due to initializing the base configuration.
from tmorganizer import conf
from tmorganizer.ui import mainwin


class Launcher:

    def __init__(self):
        self.app = mainwin.BaseApp(redirect=False)
        self.frame = self.app.GetTopWindow()

    def run(self):
        if self.frame:
            self.app.MainLoop()


#=============================================================================#

launcher = Launcher()
launcher.run()
