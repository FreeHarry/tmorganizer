# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Launch this project.
"""

from tmorganizer.ui import mainwin


class Launcher:
    def __init__(self):
        self.app = mainwin.BaseApp(redirect=False)
        self.frame = self.app.GetTopWindow()

    def run(self):
        if self.frame:
            self.app.MainLoop()


# ============================================================================ #

launcher = None


def launch():
    global launcher
    launcher = Launcher()
    launcher.run()
