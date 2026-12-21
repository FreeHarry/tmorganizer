"""Permission messages and password storage in the keyring."""

import base64
import hashlib
import os
from pathlib import Path

import keyring
from keyring.errors import KeyringError

from tmorganizer import conf
from tmorganizer.utils import ubase

KEYRING_SERVICE = "TMOrganizer"


# ============================================================================ #
# Password store and permissions


class PwdStore:
    """Load and store a password in the keyring of the operating system.

    E.g. the Windows Credential Locker or the Secret Service on Linux.
    """

    def __init__(self, account: str, legacy_file: bytes | str = "") -> None:
        """Set the account and an optional old password file.

        :param account: The account name the password belongs to (e.g. the
            address).
        :param legacy_file: The encoded path of an old password file; its
            password is moved once into the keyring and the file is deleted.
        """
        self.account = account or "default"
        self.legacy_file = legacy_file

    # ========== #

    def __migrate_legacy_file(self) -> str:
        """Move the password of an old password file into the keyring."""
        pwd = ""
        try:
            user = ubase.get_pc_user()
            pc = os.environ.get("COMPUTERNAME", "NoName")
            salt = hashlib.sha256((user + pc).encode("utf-8")).hexdigest()

            def decode(byt: bytes) -> str:
                dec_b = base64.b64decode(
                    b"".fromhex(byt[32:-32].decode())[::-1]
                )
                return dec_b.decode("utf-8")[: -len(salt)]

            name = self.legacy_file
            if not isinstance(name, str):
                name = decode(name)
            if name and Path(name).exists():
                pwd = decode(Path(name).read_bytes())
                if self.set_pwd(pwd):
                    ubase.remove_path(name)
                    conf.opt["email/pwdFile"] = ""
        except (OSError, ValueError):
            pwd = ""
        return pwd

    # ========== #

    def get_pwd(self) -> str:
        """Return the password or an empty string."""
        try:
            pwd = keyring.get_password(KEYRING_SERVICE, self.account) or ""
        except KeyringError:
            pwd = ""
        if not pwd and self.legacy_file:
            pwd = self.__migrate_legacy_file()
        return pwd

    def set_pwd(self, pwd: str) -> bool:
        """Set or (if empty) deletes the password; returns True on success."""
        try:
            if pwd:
                keyring.set_password(KEYRING_SERVICE, self.account, pwd)
            elif keyring.get_password(KEYRING_SERVICE, self.account):
                keyring.delete_password(KEYRING_SERVICE, self.account)
        except KeyringError:
            return False
        return True


class Permissions:
    """The current write permission and its info message."""

    def __init__(self, write: bool = False, msg: str | None = None) -> None:
        """Set the initial permission state.

        :param write: The write permission flag; True or False.
        :param msg: A message to the current permissions.
        """
        self.update(write, msg)

    # ========== #

    def update(
        self,
        write: bool = False,
        msg: str | None = None,
        in_progress: bool = False,
    ) -> None:
        """Update the write permission, the info message and in_progress."""
        if write and msg is None:
            msg = _("You have write permissions!")
        elif msg is None:
            msg = _("The write permission check is still running ...")
        self.write = write
        self.msg = msg
        self.in_progress = in_progress

    def add_msg(self, *messages: str) -> None:
        """Append ``messages`` to the info message."""
        for msg in messages:
            self.msg += msg
