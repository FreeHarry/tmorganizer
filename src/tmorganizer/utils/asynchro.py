# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Some threading classes for asynchronous processes.
"""

# Import encoding now, to avoid implicit import later.
# Implicit import within threads may cause LookupError when standard library
# is in a ZIP, such as in Embedded Python.
import encodings.idna  # noqa: F401
import threading
import urllib.request

from tmorganizer import conf


class MonitorThread(threading.Thread):
    def __init__(self, target, name=None, args=(), kwargs={}):
        """Monitoring class for running the given target in background"""
        self.terminated = False
        self.stop = threading.Event()
        self.release()  # Start with no blocking
        super().__init__(target=target, name=name, args=args, kwargs=kwargs)

    def wait(self, timeout=None):
        """
        Block until another thread calls release() or until the optional timeout
        occurs. It always returns True, except a timeout occurs. The release
        flag is cleared before returning.
        """
        if self.terminated:
            return True
        result = self.stop.wait(timeout=timeout)
        self.stop.clear()
        return result

    def release(self):
        """Release the current blocking"""
        self.stop.set()

    def terminate(self):
        """
        Terminates the thread and unlock all blockings. The flag 'terminated'
        is set to True.
        """
        self.terminated = True
        self.stop.set()


class UpdaterThread(MonitorThread):
    def __init__(self):
        """This class is used for running the update check in background"""
        self.upd_version = None
        self.upd_info = None
        self.upd_err = None
        super().__init__(target=None)

    def run(self):
        """Do checking the version from website"""
        for i in range(5):
            try:
                f = urllib.request.urlopen(conf.WEB_VERSION_CHECK_URL)
                version, *info = (
                    (f.read().strip()).decode("utf-8").split(":", 1)
                )
                self.upd_version = version
                if info:
                    self.upd_info = info[0]
                break
            except Exception as err:
                # On error, try it 4 times again, before finally canceling
                self.upd_err = err
                self.wait(0.2)
