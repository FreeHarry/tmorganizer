#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Adminstration for permission messages and file-based password storing.
"""

import os
import tempfile
import hashlib
import base64

from tmorganizer.utils import basic


class PwdFile:
    def __init__(self, name):
        """
        This class is for loading/storing a password in a file located in the
        local temp directory. The password is stored encrypted.
        name = the path of the current password file; the name changed
               automatically at setting a new password inside.
        """
        user, pc = basic.get_pc_user(), os.environ.get("COMPUTERNAME", "NoName")
        self.salt = hashlib.sha256((user+pc).encode("utf-8")).hexdigest()
        if isinstance(name, str):
            self.name = name  # this will be removed in a future release!
        else:
            self.name = self.__decrypt_string(name)

    def __encrypt_string(self, string):
        """Encrypt the given string and return it as bytes"""
        enc_b = (string + self.salt).encode("utf-8")
        enc_b = base64.b64encode(enc_b)[::-1].hex()
        enc_b_hash = hashlib.sha256(enc_b.encode()).hexdigest()
        return (enc_b_hash[:32] + enc_b + enc_b_hash[32:]).encode()

    def __decrypt_string(self, byt):
        """Decrypt the given bytes and return it as string"""
        dec_b = base64.b64decode(b"".fromhex(byt[32:-32].decode())[::-1])
        return dec_b.decode("utf-8")[:-len(self.salt)]

    def get_pwd(self):
        """Returns the password from the file"""
        pwd = ""
        if self.name and os.path.exists(self.name):
            try:
                with open(self.name, "rb") as f:
                    pwd = self.__decrypt_string(f.read())
            except Exception:
                pwd = ""
        return pwd

    def set_pwd(self, pwd):
        """
        Sets the password to a file in the local temp directory and returns
        the new file name.
        """
        if self.name:
            basic.remove_path(self.name)
            self.name = ""

        if pwd:
            with tempfile.NamedTemporaryFile("wb", delete=False) as f:
                f.write(self.__encrypt_string(pwd))
                self.name = f.name
        return self.__encrypt_string(self.name)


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
