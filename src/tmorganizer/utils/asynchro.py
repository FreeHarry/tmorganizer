# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Some threading classes for asynchronous processes."""

# Import encoding now, to avoid implicit import later.
# Implicit import within threads may cause LookupError when standard library
# is in a ZIP, such as in Embedded Python.
import encodings.idna  # noqa: F401
import threading
from collections.abc import Callable

import requests

from tmorganizer import conf


class MonitorThread(threading.Thread):
    def __init__(
        self,
        target: Callable[..., object] | None,
        name: str | None = None,
        args: tuple = (),
        kwargs: dict | None = None,
    ) -> None:
        """Monitoring class for running the given target in background."""
        if kwargs is None:
            kwargs = {}
        self.terminated = False
        self.stop = threading.Event()
        self.release()  # Start with no blocking
        super().__init__(target=target, name=name, args=args, kwargs=kwargs)

    def wait(self, timeout: float | None = None) -> bool:
        """Block until release() is called; return False on a timeout.

        The release flag is cleared before returning.
        """
        if self.terminated:
            return True
        result = self.stop.wait(timeout=timeout)
        self.stop.clear()
        return result

    def release(self) -> None:
        """Release the current blocking."""
        self.stop.set()

    def terminate(self) -> None:
        """Terminate the thread, unblock all waits and set 'terminated'."""
        self.terminated = True
        self.stop.set()


class UpdaterThread(MonitorThread):
    def __init__(self) -> None:
        """This class is used for running the update check in background."""
        self.upd_version: str | None = None
        self.upd_info: str | None = None
        self.upd_err: Exception | None = None
        super().__init__(target=None)

    def run(self) -> None:
        """Do checking the version from website."""
        for _i in range(5):
            try:
                response = requests.get(
                    conf.WEB_VERSION_CHECK_URL, timeout=conf.WEB_TIMEOUT
                )
                version, *info = response.text.strip().split(":", 1)
                self.upd_version = version
                if info:
                    self.upd_info = info[0]
                break
            except Exception as err:
                # On error, try it 4 times again, before finally canceling
                self.upd_err = err
                self.wait(0.2)
