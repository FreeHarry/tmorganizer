"""Test the installer built by :code:`build_dist.py`, on Windows in CI only.

Installs the app, opens a project with it, creates a PDF and uninstalls it.
It writes the options of the current user, so it refuses to run elsewhere.

Usage: uv run dev/scripts/test_installer.py
"""

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
from collections.abc import Callable
from pathlib import Path

from tmorganizer import PKG_INFO

ROOT = Path(__file__).resolve().parent.parent.parent
NAME, TITLE = PKG_INFO["name"], PKG_INFO["title"]
SILENT = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
INSTALLED_FILES = (
    f"{NAME}.exe",
    "bin/weasyprint/weasyprint.exe",
    "resources/mmodels/weekend.json",
    f"locale/de/LC_MESSAGES/{NAME}.mo",
    "docs/en/index.html",
    "docs/de/index.html",
)
WM_CLOSE = 0x0010

# ============================================================================ #
# Helpers


def check(condition: object, message: str) -> None:
    """Print ``message``; raise :exc:`RuntimeError` if the check fails."""
    if not condition:
        raise RuntimeError(f"Check failed: {message}")
    print(f"ok: {message}", flush=True)


def run(program: Path, *args: str | Path, timeout: int = 600) -> int:
    """Run ``program``; return its exit code."""
    return subprocess.run(
        [program, *args], timeout=timeout, check=False
    ).returncode


def wait_for(condition: Callable[[], object], timeout: int = 60) -> bool:
    """Return `False` if ``condition()`` stays false for ``timeout`` seconds."""
    end = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > end:
            return False
        time.sleep(0.5)
    return True


def print_log(path: Path) -> None:
    """Print the last lines of a log file, if it exists."""
    if path.exists():
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        print("\n".join([f"--- {path.name}", *lines[-50:]]), flush=True)


# ============================================================================ #
# Steps


def install(app: Path, temp: Path) -> None:
    """Install the app silently and check its files."""
    folder = ROOT / "dist" / f"{NAME}-{PKG_INFO['version']}"
    installers = list(folder.glob("*-win-installer.exe"))
    check(len(installers) == 1, "one installer was built")
    log = temp / "setup.log"
    code = run(installers[0], *SILENT, f"/LOG={log}")
    if code:
        print_log(log)
    check(code == 0, "the installer ends without error")
    for name in INSTALLED_FILES:
        check((app / name).is_file(), f"{name} is installed")
    command = winreg.QueryValue(
        winreg.HKEY_CLASSES_ROOT, rf"{TITLE}.tmofile\shell\open\command"
    )
    check(command == f'"{app / NAME}.exe" "%1"', "the app opens .tmo files")


def open_project(app: Path, temp: Path, options: Path) -> None:
    """Open a project with the installed app and close the window."""
    # The update check could show a dialog, which blocks the app
    options.parent.mkdir(parents=True, exist_ok=True)
    options.write_text("general/autoUpdCheck=false\n", encoding="utf-8")
    path = temp / "sample.tmo"
    shutil.copy(ROOT / "dev" / "samples" / "web-snapshot-example.tmo", path)
    log = temp / "app.log"
    user32 = ctypes.windll.user32

    def find_window() -> int:
        return user32.FindWindowW(None, f"{TITLE} [{path}]")

    app_proc = subprocess.Popen(
        [app / f"{NAME}.exe", path], env=os.environ | {"ERRORLOGFILE": str(log)}
    )
    try:
        wait_for(lambda: find_window() or app_proc.poll() is not None)
        if not find_window():
            subprocess.run(["tasklist", "/V", "/FI", f"PID eq {app_proc.pid}"])
        check(find_window(), "the app opens the project")
        time.sleep(5)  # let the project load
        user32.PostMessageW(find_window(), WM_CLOSE, 0, 0)
        code = app_proc.wait(timeout=30)
        check(code == 0, "the app closes without error")
    finally:
        app_proc.kill()
        print_log(log)
    errors = log.exists() and "Traceback" in log.read_text(encoding="utf-8")
    check(not errors, "the app logs no exception")


def create_pdf(app: Path, temp: Path) -> None:
    """Create a PDF with the installed converter."""
    html, pdf = temp / "in.html", temp / "out.pdf"
    html.write_text("<p>Test</p>", encoding="utf-8")
    code = run(app / "bin" / "weasyprint" / "weasyprint.exe", html, pdf)
    check(
        code == 0 and pdf.read_bytes().startswith(b"%PDF"), "a PDF is created"
    )


def uninstall(app: Path, options: Path) -> None:
    """Uninstall the app and check that only the options are left."""
    code = run(app / "unins000.exe", *SILENT)
    check(code == 0, "the uninstaller ends without error")
    # The uninstaller goes on in a copy of itself
    gone = wait_for(lambda: not (app / f"{NAME}.exe").exists())
    check(gone, "the app is uninstalled")
    check(options.exists(), "the user's options are kept")


def main() -> int:
    """Run all steps; return the exit code."""
    if not os.getenv("CI"):
        print("This test runs only in CI.", file=sys.stderr)
        return 2
    app = Path(os.environ["PROGRAMFILES"], TITLE)
    options = Path(
        os.environ["APPDATA"], PKG_INFO["brand"], NAME, "options.cfg"
    )
    with tempfile.TemporaryDirectory(
        dir=os.getenv("RUNNER_TEMP"), ignore_cleanup_errors=True
    ) as tempdir:
        temp = Path(tempdir)
        install(app, temp)
        open_project(app, temp, options)
        create_pdf(app, temp)
        uninstall(app, options)
    return 0


# ============================================================================ #
# Entry point

if __name__ == "__main__":
    sys.exit(main())
