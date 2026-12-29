"""Shared fixtures: isolated config, one wx.App and scripted modal dialogs."""

import atexit
import logging
import os
import shutil
import sys
import tempfile
import threading
import time
import traceback
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from types import TracebackType
from typing import Any, cast

# The app writes below home, config and temp dirs, partly at import time;
# point them all to a throwaway root before anything imports the app.
# Resolved, as the temp dir may be a link or a short name on Windows.
ROOT = Path(tempfile.mkdtemp(prefix="tmo-tests-")).resolve()
for _var in (
    "HOME",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_STATE_HOME",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
):
    (ROOT / _var.lower()).mkdir()
    os.environ[_var] = str(ROOT / _var.lower())
(ROOT / "tmp").mkdir()
tempfile.tempdir = str(ROOT / "tmp")
atexit.register(shutil.rmtree, ROOT, ignore_errors=True)

# ============================================================================ #
# Write guard: while a test runs, block writes, moves and deletes outside the
# allowed dirs. A test once deleted the repo through an empty path.

REPO = Path(__file__).parent.parent.absolute()
WRITABLE = [ROOT, REPO / "tests" / "cache", REPO / ".hypothesis"]
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
GUARD = {"on": False}
GUARD_VIOLATIONS: list[str] = []
ALLOWED_PROGRAMS: set[str] = set()  # see the fixture 'pdf_converter'
PROCESS_EVENTS = {"os.system", "os.exec", "os.posix_spawn", "os.spawn"}


def _writable(path: str | bytes | os.PathLike[str] | int) -> bool:
    if isinstance(path, int):
        return True  # a file descriptor; opened and checked before
    if Path(os.fsdecode(path)) == Path(os.devnull):
        return True
    full = Path(os.path.abspath(os.fsdecode(path)))  # noqa: PTH100 - no I/O
    if full.parent.name == "__pycache__" and ".pyc" in full.name:
        return True  # bytecode cache of an import
    return any(full.is_relative_to(root) for root in WRITABLE)


def _targets(event: str, args: tuple[Any, ...]) -> list[Any]:
    """Return the paths an audit event writes to, moves or deletes."""
    if event == "open":
        path, mode, flags = args
        writes = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
            isinstance(flags, int) and flags & WRITE_FLAGS
        )
        return [path] if writes and path is not None else []
    if event in {"os.remove", "os.rmdir", "shutil.rmtree", "os.truncate"}:
        dir_fd = args[1] if event != "os.truncate" else None
        return [args[0]] if dir_fd in {None, -1} else []
    if event == "os.rename":
        src, dst, src_fd, dst_fd = args
        return [
            p for p, fd in ((src, src_fd), (dst, dst_fd)) if fd in {None, -1}
        ]
    if event in {"shutil.move", "os.link", "os.symlink"}:
        return [args[0], args[1]] if event == "shutil.move" else [args[1]]
    return []


def _get_program(command: str | Sequence[object]) -> object:
    """Return the program of a command; Windows reports a string."""
    if not isinstance(command, str):
        return command[0]
    if command.startswith('"'):
        return command[1:].partition('"')[0]
    return command.partition(" ")[0]


def _launches(event: str, args: tuple[Any, ...]) -> list[Any]:
    """Return the programs an audit event starts, except temp ones."""
    if event == "subprocess.Popen":
        program = args[0] or _get_program(args[1])
    elif event in PROCESS_EVENTS or event == "os.startfile":
        program = args[0]
    else:
        return []
    if program in ALLOWED_PROGRAMS:
        return []
    if (
        isinstance(program, (str, bytes, os.PathLike))
        and Path(os.fsdecode(program)).is_absolute()
        and _writable(program)
    ):
        return []  # a fake program written by a test
    return [program]


def _guard_hook(event: str, args: tuple[Any, ...]) -> None:
    if not GUARD["on"]:
        return
    for program in _launches(event, args):
        message = f"test may not start programs: {program!r}"
        GUARD_VIOLATIONS.append(message)
        raise PermissionError(message)
    for path in _targets(event, args):
        if not _writable(path):
            message = f"test may not {event} outside temp dirs: {path!r}"
            GUARD_VIOLATIONS.append(message)
            raise PermissionError(message)


sys.addaudithook(_guard_hook)

import keyring  # noqa: E402 - guard first
import keyring.backend  # noqa: E402 - guard first
import pytest  # noqa: E402 - guard first
import requests  # noqa: E402 - guard first
import wx  # noqa: E402 - guard first
from ablib.lrtscheduler import LrtScheduler  # noqa: E402 - guard first

# Created in pytest_configure, once pytest-xvfb has set DISPLAY
APPS: list[wx.App] = []

from tests import factory  # noqa: E402 - guard first
from tmorganizer import conf, printing  # noqa: E402 - guard first
from tmorganizer.core import project  # noqa: E402 - guard first
from tmorganizer.ui import mainwin  # noqa: E402 - guard first

conf.opt["general/autoUpdCheck"] = False
conf.opt["general/openLastFile"] = False

MODAL_CLASSES = (
    wx.Dialog,
    wx.MessageDialog,
    wx.RichMessageDialog,
    wx.FileDialog,
    wx.DirDialog,
)
Answer = int | Callable[..., int]


class MemoryKeyring(keyring.backend.KeyringBackend):
    """Keyring that keeps passwords in memory instead of the user's one."""

    priority = 1

    def __init__(self) -> None:
        super().__init__()
        self.store: dict[tuple[str, str], str] = {}

    # ========== #

    def get_password(self, service: str, username: str) -> str | None:
        """Return the stored password or `None`."""
        return self.store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        """Store the password."""
        self.store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        """Delete the password."""
        self.store.pop((service, username), None)


class Modals:
    """Script of answers for modal dialogs and popup menus; it never blocks.

    Each answer is a return code or a callable that gets the dialog, may fill it
    in and returns the code. Without a scripted answer a dialog returns
    'default'.
    """

    def __init__(self) -> None:
        self.answers: deque[Answer] = deque()
        self.paths: deque[Path] = deque()
        self.shown: list[wx.Dialog] = []
        self.texts: list[str] = []
        self.ended: list[int] = []
        self.menus: list[list[str]] = []
        self.menu_picks: deque[str] = deque()
        self.default = wx.ID_CANCEL

    # ========== #

    def push(self, *answers: Answer) -> None:
        """Queue answers for the next dialogs, in order."""
        self.answers.extend(answers)

    def choose(self, *paths: Path) -> None:
        """Queue OK answers for file or dir dialogs, returning ``paths``."""
        for path in paths:
            if not Path(path).is_absolute():
                msg = f"dialog paths must be absolute: {path!r}"
                raise ValueError(msg)
            self.paths.append(Path(path))
            self.answers.append(wx.ID_OK)

    def next_path(self, dlg: wx.Dialog) -> str:
        """Stand in for :meth:`wx.FileDialog.GetPath` and that of dir dialogs.

        Raise :exc:`AssertionError` if no path is queued; never return "".
        """
        if not self.paths:
            msg = f"unscripted path of dialog {dlg.GetTitle()!r}"
            raise AssertionError(msg)
        return str(self.paths.popleft())

    def pick(self, *labels: str) -> None:
        """Queue menu item labels to choose in the next popup menus."""
        self.menu_picks.extend(labels)

    def show_modal(self, dlg: wx.Dialog) -> int:
        """Stand in for :meth:`wx.Dialog.ShowModal`."""
        self.shown.append(dlg)
        text = dlg.GetTitle()
        if isinstance(dlg, wx.MessageDialog | wx.RichMessageDialog):
            text = f"{text}: {dlg.GetMessage()}"
        self.texts.append(text)
        answer = self.answers.popleft() if self.answers else self.default
        return answer if isinstance(answer, int) else answer(dlg)

    def popup_menu(self, win: wx.Window, menu: wx.Menu, *_args: object) -> bool:
        """Stand in for :meth:`wx.Window.PopupMenu`; fire a queued item."""
        self.menus.append([i.GetItemLabelText() for i in menu.GetMenuItems()])
        if self.menu_picks:
            label = self.menu_picks.popleft()
            item = find_menu_item(menu, label)
            evt = wx.CommandEvent(wx.wxEVT_MENU, item.GetId())
            evt.SetEventObject(win)
            win.GetEventHandler().ProcessEvent(evt)
        return True

    def titles(self) -> list[str]:
        """Return the titles, with messages, of all shown dialogs."""
        return self.texts


class FakeProgressDialog:
    """Stand-in for wx.ProgressDialog; the native one crashes under tests."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        self.values: list[object] = []

    def __getattr__(self, name: str) -> Callable[..., None]:
        return lambda *args, **kwargs: None

    # ========== #

    def Update(  # noqa: N802 - mirrors the wx API
        self, value: int, msg: str = ""
    ) -> tuple[bool, bool]:
        """Record the value; never cancel."""
        self.values.append(value)
        return True, False

    def Pulse(self, msg: str = "") -> tuple[bool, bool]:  # noqa: N802 - mirrors the wx API
        """Never cancel."""
        return True, False


class Evt:
    """Stand-in for a wx event: each keyword is a getter's return value.

    Getters not given return `None`; 'Skip' and similar calls do nothing.
    """

    def __init__(self, **values: object) -> None:
        self.values = values
        self.skipped = False

    def __getattr__(self, name: str) -> Callable[..., object]:
        return lambda *args, **kwargs: self.values.get(name)

    # ========== #

    def Skip(self, skip: bool = True) -> None:  # noqa: N802 - mirrors the wx API
        """Record the skip."""
        self.skipped = skip


def fake[E: wx.Event](kind: type[E], **values: object) -> E:
    """Return an :class:`Evt`, typed as the event class ``kind``."""
    return cast("E", Evt(**values))


class StandInFrame(wx.Frame):
    """Top window standing in for the main window; records 'set_modify'."""

    def __init__(self) -> None:
        super().__init__(None)
        self.modified: list[bool] = []

    # ========== #

    def set_modify(self, state: bool = True) -> None:
        """Record the state."""
        self.modified.append(state)


def button_id(dlg: wx.Window, label: str) -> int:
    """Return the id of the button ``label``.

    Raise :exc:`LookupError` if there is none.
    """
    for child in dlg.GetChildren():
        if isinstance(child, wx.Button) and child.GetLabel() == label:
            return child.GetId()
    raise LookupError(label)


def find_menu_item(menu: wx.Menu, label: str) -> wx.MenuItem:
    """Return the item whose label starts with ``label``, submenus included.

    Raise :exc:`LookupError` if no item matches.
    """
    for item in menu.GetMenuItems():
        if item.GetItemLabelText().startswith(label):
            return item
        if item.GetSubMenu():
            try:
                return find_menu_item(item.GetSubMenu(), label)
            except LookupError:
                pass
    raise LookupError(label)


# ============================================================================ #
# Fixtures


@pytest.fixture(autouse=True)
def write_guard(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Run the test in a temp cwd with the write guard on."""
    base = tmp_path_factory.getbasetemp().absolute()
    if base not in WRITABLE:
        WRITABLE.append(base)
    cwd = tmp_path_factory.mktemp("cwd")
    monkeypatch.chdir(cwd)
    GUARD_VIOLATIONS.clear()
    GUARD["on"] = True
    try:
        yield
    finally:
        GUARD["on"] = False
    if GUARD_VIOLATIONS:
        pytest.fail("\n".join(GUARD_VIOLATIONS))


@pytest.fixture(autouse=True)
def handler_errors(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """Fail the test on exceptions that wx handlers or threads only print."""
    errors: list[str] = []

    def record(
        exc_type: type[BaseException],
        exc: BaseException,
        tb: TracebackType | None,
    ) -> None:
        errors.append("".join(traceback.format_exception(exc_type, exc, tb)))

    monkeypatch.setattr(sys, "excepthook", record)
    monkeypatch.setattr(
        threading,
        "excepthook",
        lambda a: record(a.exc_type, a.exc_value, a.exc_traceback),
    )
    yield errors
    flush_events()
    if errors:
        pytest.fail("\n".join(errors))


@pytest.fixture(autouse=True)
def modals(monkeypatch: pytest.MonkeyPatch) -> Iterator[Modals]:
    """Script all modal dialogs and popup menus of a test."""
    script = Modals()
    for cls in (wx.FileDialog, wx.DirDialog):
        monkeypatch.setattr(cls, "GetPath", lambda d: script.next_path(d))
    monkeypatch.setattr(
        wx.FileDialog, "GetPaths", lambda d: [script.next_path(d)]
    )
    # Plain functions: as class attributes they get the window as self
    for cls in MODAL_CLASSES:
        monkeypatch.setattr(cls, "ShowModal", lambda d: script.show_modal(d))
    monkeypatch.setattr(
        wx.Dialog, "EndModal", lambda d, code: script.ended.append(code)
    )
    monkeypatch.setattr(
        wx.Window, "PopupMenu", lambda w, *a: script.popup_menu(w, *a)
    )
    monkeypatch.setattr(wx, "ProgressDialog", FakeProgressDialog)
    yield script
    stop_schedulers()
    for win in wx.GetTopLevelWindows():
        if not win.IsBeingDeleted():
            win.Destroy()
    flush_events()


def stop_schedulers() -> None:
    """Stop task scheduler threads of windows whose close was skipped."""
    schedulers: list[LrtScheduler] = [
        t for t in threading.enumerate() if isinstance(t, LrtScheduler)
    ]
    for scheduler in schedulers:
        scheduler.terminate()
    for _ in range(100):
        if not any(s.is_alive() for s in schedulers):
            return
        flush_events()  # a scheduler may wait for a wx.CallAfter task
        for scheduler in schedulers:
            scheduler.join(0.01)
    msg = "task scheduler threads did not stop"
    raise RuntimeError(msg)


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Block network, mail, browser and keyring access of the app."""
    opened: list[str] = []

    def no_network(*args: object, **kwargs: object) -> None:
        raise requests.ConnectionError("network disabled in tests")

    def no_smtp(*args: object, **kwargs: object) -> None:
        raise OSError("SMTP disabled in tests")

    monkeypatch.setattr(requests, "get", no_network)
    monkeypatch.setattr(requests.Session, "request", no_network)
    monkeypatch.setattr("smtplib.SMTP_SSL", no_smtp)
    monkeypatch.setattr("ablib.ospath.open_default_webbrowser", opened.append)
    monkeypatch.setattr("ablib.ospath.startfile", opened.append)
    keyring.set_keyring(MemoryKeyring())
    return opened


@pytest.fixture(autouse=True)
def fresh_options() -> Iterator[None]:
    """Restore the options and the active project after each test."""
    saved = dict(conf.opt)
    yield
    conf.opt.clear()
    conf.opt.update(saved)
    conf.set_activ_project(None)


@pytest.fixture
def proj(tmp_path: Path) -> project.Project:
    """Return the fictional sample project as active project, saved to disk."""
    p = factory.build_project(tmp_path / "sample.tmo")
    conf.set_activ_project(p)
    return p


@pytest.fixture
def pdf_converter() -> Iterator[list[str]]:
    """Return the command of the real converter; the test may start it."""
    try:
        command = printing.get_converter()
    except FileNotFoundError:
        pytest.skip("run dev/scripts/fetch_assets.py weasyprint")
    ALLOWED_PROGRAMS.add(command[0])
    yield command
    ALLOWED_PROGRAMS.clear()


@pytest.fixture
def frame() -> StandInFrame:
    """Return the top window, a stand-in for the main window.

    Dialogs call 'set_modify' on it; the calls are kept in 'modified'.
    """
    win = StandInFrame()
    win.Show()
    app().SetTopWindow(win)
    return win


@pytest.fixture
def mainframe(
    proj: project.Project, monkeypatch: pytest.MonkeyPatch, modals: Modals
) -> Iterator[mainwin.BaseFrame]:
    """Return the main window with the sample project opened."""
    monkeypatch.setattr(sys, "argv", ["tmorganizer"])
    fname = proj.fname
    conf.set_activ_project(None)
    win = mainwin.BaseFrame(None, "TMO")
    win.Show()
    app().SetTopWindow(win)
    flush_events()
    win.open_project_direct(factory.present(fname))
    flush_events()
    yield win
    win.set_modify(False)
    win.terminate_threads()
    flush_events()
    if win:
        win.close_window(None)
    flush_events()


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    """Start the app on the virtual display, unless ``--no-xvfb`` is given."""
    # GTK prefers Wayland over the X display set by pytest-xvfb
    if not config.getoption("no_xvfb"):
        os.environ.pop("WAYLAND_DISPLAY", None)
        os.environ["GDK_BACKEND"] = "x11"
    APPS.append(wx.App(False))


def app() -> wx.App:
    """Return the test app."""
    return APPS[0]


def pytest_unconfigure() -> None:
    """Drop the app's log handler; it writes to pytest's closed capture."""
    root = logging.getLogger()
    for handler in root.handlers[:]:
        if isinstance(handler, logging.StreamHandler):
            root.removeHandler(handler)


def flush_events() -> None:
    """Process pending events and CallAfter calls."""
    for _ in range(3):
        app().Yield(onlyIfNeeded=True)
        app().ProcessPendingEvents()


def wait_for(condition: Callable[[], object], timeout: float = 3) -> None:
    """Process events until ``condition()`` is true.

    Raise :exc:`AssertionError` if it stays false for ``timeout`` seconds.
    """
    end = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > end:
            msg = "condition not met in time"
            raise AssertionError(msg)
        flush_events()
        time.sleep(0.01)
