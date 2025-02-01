# ============================================================================ #
# Author and Copyright © 2016-2024 Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Performs auto update the TMOrganizer binary application on MS-Windows.
"""

import logging
import os
import subprocess
import tempfile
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


def run_update_script(dest_dir, installer_path):
    """
    Run the MS-Windows installer on given ``installer_path`` via the shell
    update-script written to ``dest_dir``.
    """
    # Write the update-script
    update_script = Path(dest_dir, "update.cmd")
    with open(update_script, mode="w", encoding=CMD_SCRIPT_ENCODING) as fobj:
        content = CMD_SCRIPT.format(
            app=PKG_INFO["title"], installer=installer_path
        ).lstrip()
        fobj.write(content)

    # Initialize the update process via MS cmd.exe (minimized).
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
    cmd_exe = os.environ.get("ComSpec", None)
    if not cmd_exe:
        raise UpdateError("%ComSpec% not found!")
    command = f'"{cmd_exe}" /C START "" /MIN "{cmd_exe}" /C "{update_script}"'
    logger.info("Run auto-update script: %s", command)
    subprocess.Popen(command, creationflags=creationflags)


def download_app(dest_dir, version):
    """
    Download the specific ``version`` of the installer to the given directory
    ``dest_dir`` and return the path of the downloaded installer.
    """
    url = conf.WEB_DOWNLOAD_PATTERN.format(version=version)
    name = Path(url).name
    installer_path = Path(dest_dir, name)

    # Do download
    logger.info("Download '%s' into '%s'", url, installer_path)
    response = requests.get(url, stream=True)
    with open(installer_path, mode="wb") as file:
        for chunk in response.iter_content(chunk_size=10 * 1024):
            file.write(chunk)

    # Check installer
    ok = True
    with open(installer_path, "rb") as fobj:
        # We expect the correct file signature and a size larger than 10 MB.
        file_sig = fobj.read(2)
        size = fobj.seek(0, os.SEEK_END)
        ok = file_sig == b"MZ" and size > 10**7
    if not ok:
        raise UpdateError("Application could't be downloaded correctly!")

    return installer_path


def do_update(version, dest_dir=None):
    """
    Download the application according the given ``version`` to the given
    ``dest_dir``. Return the update function, which can be called later (without
    arguments).
    """
    if dest_dir is None:
        dest_dir = tempfile.mkdtemp(prefix=f"{PKG_INFO['name']}_")
        # dest_dir = Path("~/Downloads").expanduser()
    installer_path = download_app(dest_dir, version)
    return lambda: run_update_script(dest_dir, installer_path)
