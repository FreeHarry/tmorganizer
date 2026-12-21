"""Launch this project."""

import ablib.ui.restart

from tmorganizer.ui import mainwin

# ============================================================================ #
# Launcher


class Launcher:
    """Create the application with its main window."""

    def __init__(self) -> None:
        self.app = mainwin.BaseApp(redirect=False)
        self.frame = self.app.GetTopWindow()

    # ========== #

    def run(self) -> None:
        """Run the main loop; restart it if the application asks for it."""
        if self.frame:
            ablib.ui.restart.main_loop(self.app)  # restarts, if requested


# ============================================================================ #
# Entry point

launcher = None


def launch() -> None:
    """Start the application."""
    global launcher
    launcher = Launcher()
    launcher.run()
