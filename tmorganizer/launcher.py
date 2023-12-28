#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Launch this project.
"""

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
