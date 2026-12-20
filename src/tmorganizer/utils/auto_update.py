# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Performs auto update the TMOrganizer binary application on MS-Windows."""

import logging
import os
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

import requests

from tmorganizer import PKG_INFO, conf

logger = logging.getLogger(__name__)

# The file encoding for the update-script.
CMD_SCRIPT_ENCODING = "utf-8"

# Definition of the MS-Windows shell update-script.
# This is a command line script using cmd.exe.
CMD_SCRIPT = """
@echo off
chcp 65001 >nul
title Update {app}

:: Define installer
set installer={installer}

:: Wait 2 seconds before start updating.
echo Wait for user response...
msg %username% /W "Update {app}. Please press OK to start the installation."
echo Wait a little bit to start the installer...
ping -n 2 127.0.0.1 >nul

:: Run the installer.
echo Run '%installer%'...
"%installer%"

:: Remove the installer afterwards.
echo Remove the installer again...
del /q "%installer%"

echo Finished!
"""

# ============================================================================ #


class UpdateError(Exception):
    pass


def run_update_script(dest_dir: Path, installer_path: Path) -> None:
    """Run the installer by an update script written to ``dest_dir``."""
    # Write the update-script
    update_script = Path(dest_dir, "update.cmd")
    with update_script.open(mode="w", encoding=CMD_SCRIPT_ENCODING) as fobj:
        content = CMD_SCRIPT.format(
            app=PKG_INFO["title"], installer=installer_path
        ).lstrip()
        fobj.write(content)

    # Initialize the update process via MS cmd.exe (minimized).
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
    cmd_exe = os.environ.get("COMSPEC", None)
    if not cmd_exe:
        raise UpdateError("%ComSpec% not found!")
    command = f'"{cmd_exe}" /C START "" /MIN "{cmd_exe}" /C "{update_script}"'
    logger.info("Run auto-update script: %s", command)
    # The command consists of the shell and our own update script only.
    subprocess.Popen(command, creationflags=creationflags)  # noqa: S603


def download_app(dest_dir: Path, version: str) -> Path:
    """Download the installer of ``version`` into ``dest_dir``; return it."""
    url = conf.WEB_DOWNLOAD_PATTERN.format(version=version)
    name = Path(url).name
    installer_path = Path(dest_dir, name)

    # Do download
    logger.info("Download '%s' into '%s'", url, installer_path)
    response = requests.get(url, stream=True, timeout=conf.WEB_TIMEOUT)
    with installer_path.open(mode="wb") as file:
        for chunk in response.iter_content(chunk_size=10 * 1024):
            file.write(chunk)

    # Check installer
    ok = True
    with installer_path.open("rb") as fobj:
        # We expect the correct file signature and a size larger than 10 MB.
        file_sig = fobj.read(2)
        size = fobj.seek(0, os.SEEK_END)
        ok = file_sig == b"MZ" and size > 10**7
    if not ok:
        raise UpdateError("Application couldn't be downloaded correctly!")

    return installer_path


def do_update(version: str, dest_dir: Path | None = None) -> Callable[[], None]:
    """Download the installer of ``version``; return the update function.

    The update function takes no arguments and can be called later.
    """
    if dest_dir is None:
        dest_dir = Path(tempfile.mkdtemp(prefix=f"{PKG_INFO['name']}_"))
    target = dest_dir
    installer_path = download_app(target, version)
    return lambda: run_update_script(target, installer_path)
