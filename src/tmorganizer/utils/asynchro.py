"""Some threading classes for asynchronous processes."""

# Import encoding now, to avoid implicit import later.
# Implicit import within threads may cause LookupError when standard library
# is in a ZIP, such as in Embedded Python.
import encodings.idna  # noqa: F401
import threading
from collections.abc import Callable

import requests

from tmorganizer import conf

# ============================================================================ #
# Threads


class MonitorThread(threading.Thread):
    """A thread for background work that can block, release and stop."""

    def __init__(
        self,
        target: Callable[..., object] | None,
        name: str | None = None,
        args: tuple[object, ...] = (),
        kwargs: dict[str, object] | None = None,
    ) -> None:
        """Prepare the thread to run ``target``; nothing blocks at first."""
        if kwargs is None:
            kwargs = {}
        self.terminated = False
        self.stop = threading.Event()
        self.release()  # Start with no blocking
        super().__init__(target=target, name=name, args=args, kwargs=kwargs)

    # ========== #

    def wait(self, timeout: float | None = None) -> bool:
        """Block until release() is called; return `False` on a timeout.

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
        """Terminate the thread and unblock all waits.

        This sets :attr:`terminated`.
        """
        self.terminated = True
        self.stop.set()


class UpdaterThread(MonitorThread):
    """Check GitHub for the latest release in the background."""

    def __init__(self) -> None:
        self.upd_version: str | None = None
        self.upd_err: Exception | None = None
        super().__init__(target=None)

    # ========== #

    def run(self) -> None:
        """Fetch the latest version; retry on errors."""
        for _i in range(5):
            try:
                response = requests.get(
                    conf.WEB_VERSION_CHECK_URL, timeout=conf.WEB_TIMEOUT
                )
                response.raise_for_status()
                tag = response.json()["tag_name"]
                self.upd_version = tag.removeprefix("v")
                self.upd_err = None  # a retry succeeded
                break
            except requests.RequestException as err:
                # On error, try it 4 more times, before finally cancelling
                self.upd_err = err
                self.wait(0.2)
