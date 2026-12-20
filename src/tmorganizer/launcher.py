# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Launch this project."""

import ablib.ui.restart

from tmorganizer.ui import mainwin


class Launcher:
    def __init__(self) -> None:
        self.app = mainwin.BaseApp(redirect=False)
        self.frame = self.app.GetTopWindow()

    def run(self) -> None:
        if self.frame:
            ablib.ui.restart.main_loop(self.app)  # restarts, if requested


# ============================================================================ #

launcher = None


def launch() -> None:
    global launcher
    launcher = Launcher()
    launcher.run()
