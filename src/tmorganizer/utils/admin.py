# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Adminstration for permission messages and password storing in the keyring.
"""

import base64
import hashlib
import os

import keyring
from keyring.errors import KeyringError

from tmorganizer import conf
from tmorganizer.utils import ubase

KEYRING_SERVICE = "TMOrganizer"


class PwdStore:
    def __init__(self, account, legacy_file=""):
        """
        This class loads/stores a password in the keyring of the operating
        system (e.g. Windows Credential Locker, Secret Service on Linux).
        account = the account name the password belongs to (e.g. the address)
        legacy_file = the encoded path of an old password file; its password
                      is moved once into the keyring and the file is deleted
        """
        self.account = account or "default"
        self.legacy_file = legacy_file

    def get_pwd(self):
        """Returns the password or an empty string"""
        try:
            pwd = keyring.get_password(KEYRING_SERVICE, self.account) or ""
        except KeyringError:
            pwd = ""
        if not pwd and self.legacy_file:
            pwd = self.__migrate_legacy_file()
        return pwd

    def set_pwd(self, pwd):
        """Sets or (if empty) deletes the password; returns True on success"""
        try:
            if pwd:
                keyring.set_password(KEYRING_SERVICE, self.account, pwd)
            elif keyring.get_password(KEYRING_SERVICE, self.account):
                keyring.delete_password(KEYRING_SERVICE, self.account)
        except KeyringError:
            return False
        return True

    def __migrate_legacy_file(self):
        """Move the password of an old password file into the keyring"""
        pwd = ""
        try:
            user = ubase.get_pc_user()
            pc = os.environ.get("COMPUTERNAME", "NoName")
            salt = hashlib.sha256((user + pc).encode("utf-8")).hexdigest()

            def decode(byt):
                dec_b = base64.b64decode(
                    b"".fromhex(byt[32:-32].decode())[::-1]
                )
                return dec_b.decode("utf-8")[: -len(salt)]

            name = self.legacy_file
            if not isinstance(name, str):
                name = decode(name)
            if name and os.path.exists(name):
                with open(name, "rb") as f:
                    pwd = decode(f.read())
                if self.set_pwd(pwd):
                    ubase.remove_path(name)
                    conf.opt["email/pwdFile"] = ""
        except Exception:
            pwd = ""
        return pwd


class Permissions:
    def __init__(self, write=False, msg=None):
        """
        This class stores current permissions and dependent info messages.
        write = the write permission flag; True or False
        msg = a message to the current permissions
        """
        self.update(write, msg)

    def update(self, write=False, msg=None, in_progress=False):
        """
        Update the write permission flag, the info message and the
        in_progress flag.
        """
        if write and msg is None:
            msg = _("You have write permissions!")
        elif msg is None:
            msg = _("The write permission check is still running ...")
        self.write = write
        self.msg = msg
        self.in_progress = in_progress

    def add_msg(self, *messages):
        """Add additionally messages to the info message"""
        for msg in messages:
            self.msg += msg
