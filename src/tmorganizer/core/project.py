# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""Stores the project: the top data object, saved as one project file.

Project database version history:
---------------------------------

1.0.0
- Start version

1.1.0
- Add student attributes 'male' and 'female'.

1.2.0
- Add node attributes 'length' and 'gap'.
- Add student attribute 'afname' attributes.
- Extend the dict values of option 'cur_mimp_tvalues' to 4 values.

1.3.0
- Use py3 and newest pickle protocol.
- Version info now available as string info in a separate zfile object.
- Add student attribute 'absences'.

1.4.0
- Remove support of database version < 1.3.0 because of compatibility and
security reasons.
- Separate the attribute 'relations' in categories into two attributes
'atype_rel' and 'studycat_rel' for a better distinction.

1.5.0
- Add revision info.
- Rename student attribute 'active' to 'mode'.

1.6.0
- Add student attribute 'nstudy'.

1.7.0
- Version info is now checked before all other loading calls.
- Rename the module 'tmodata' to 'core' and reorganize it to submodules.
- Rename the class MModels to MeetingModels.
- Make adaptions to support LMM changes for 2019.
- Remove attributes 'atype_rel' and 'studycat_rel' from categories.
- Remove student attributes 'smode', 'lstudies', 'nstudy' and 'estudies'.
- Change datetime to date objects in student attribute 'absences'.
- Remove node attributes 'sdone' and 'edone'.
- Remove assignment type 0 ('Other').
- Remove 'Chairman', 'Prayer', 'Reader' and 'Assistant' from student default
groups.
- Change the assistant type outside of teaching assignments to 'Reader'.
- Add node attribute 'study_src' for JNode.
- Add attribute 'studies' to project properties.
- Change the type of node attribute 'assistants' from set to dict.
- Move study parts in assignment scheme to the node study. This must be done
manually at re-import the affected meetings again if they were already
imported before switching to this data version.
- Add mblockers to initdata.
- Move the message from node attribute 'block' to mblockers.

1.8.0
- Try to correct the right type for all existing assignments.
- Correct wrong meeting model attribute 'mtyp'.

1.9.0
- Use newest pickle protocol (protocol 5; introduced with python 3.8).

1.10.0
- Support having meetings at the same date and time, if type is different.

1.11.0
- Add node attribute 'study_point' for JNode.

1.12.0
- Add attribute 'topics' to project properties.
- Add student attributes 'extern' and 'congregation'.

1.12.1
- Add node attribute 'title_id' for all *Node classes.
"""

from __future__ import annotations

import ctypes
import datetime
import fnmatch
import io
import logging
import os
import pickle
import sys
import time
import zipfile
from pathlib import Path
from typing import IO, TYPE_CHECKING, Literal, NamedTuple, TypedDict, overload

import wx

from tmorganizer import PKG_INFO, conf
from tmorganizer.core import sets, units
from tmorganizer.parsing import epubparser
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    type ReadFunc = Callable[[zipfile.ZipFile], None]

logger = logging.getLogger(__name__)

DATA_VERSION = (1, 12, 1)
PICKLE_PROTOCOL = 5
FILE_ATTRIBUTE_HIDDEN = 2

# ============================================================================ #


class ProjectDatabaseError(Exception):
    """Represents an project database error."""

    pass


# ============================================================================ #
# Data records


class Revision(NamedTuple):
    """Who wrote the project last, and when."""

    date: str
    appid: str
    user: str


class Attributes(TypedDict):
    """Internal project attributes."""

    elem_number: int
    cur_mimp_tvalues: dict  # like {mtyp: (weekday, time, length)}


class Properties(TypedDict):
    """User-editable project properties."""

    congregation: str
    description: str
    notes: str
    categories: Categories
    studies: Studies
    topics: Topics


def hide_file(path: str) -> None:
    """Set the hidden attribute of *path* on Windows; no-op elsewhere."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetFileAttributesW(path, FILE_ATTRIBUTE_HIDDEN)


# ============================================================================ #
# Project


class Project:
    def __init__(
        self, fname: str | None = None, show_err_msg: bool = False
    ) -> None:
        """Hold all project data; save it to and load it from one file.

        :param fname: the filename path.
        :param show_err_msg: if True, shows an error message dialog when open,
            read or write processes are failed.
        """
        self.show_err_msg = show_err_msg
        self.progress_func: Callable[[int], object] = lambda value: None
        self.access_file_templ = ".{}.{}.access"
        self.fname: str | None = None
        self.access_file: str | None = None

        self.set_fname(fname)  # initialize the file name
        self.flush()  # set all to defaults

        self.__is_open = False
        self.__is_read = False

    def __reset_initdata(self) -> None:
        """Reset initialization data to defaults."""
        self.version: tuple[int, ...] = DATA_VERSION
        self.revision = Revision("", "", "")
        self.attributes: Attributes = {
            r"elem_number": 0,
            r"cur_mimp_tvalues": {},
        }
        self.properties: Properties = {
            r"congregation": "",
            r"description": "",
            r"notes": "",
            r"categories": Categories(),
            r"studies": Studies(),
            r"topics": Topics(),
        }
        self.mmodels = sets.MeetingModels()
        self.mblocker = sets.MeetingBlocker()

    def __reset_data(self) -> None:
        """Reset data to defaults."""
        self.students = sets.Students()
        self.meetings = sets.Meetings()

    def __show_err_msg(self, err: Exception, title: str) -> None:
        """Show's an error message.

        :param err: the error description.
        :param title: the error caption.
        """
        msgdlg = wx.MessageDialog(None, str(err), title, wx.OK | wx.ICON_ERROR)
        msgdlg.ShowModal()

    def __get_project_info(self, mode: str, duration: float) -> str:
        """Returns a project info message string."""
        meetings = len(self.meetings)
        students = len(self.students)
        sgroups = len(self.properties["categories"].sgroups)
        atypes = len(self.properties["categories"].atypes)
        asstypes = len(self.properties["categories"].asstypes)
        studytables = len(self.properties["studies"])
        topic_categories = len(self.properties["topics"])
        mmodels = len(self.mmodels.models)
        mblocker = len(self.mblocker.blockers)
        msg = (
            f"{mode} {meetings} meetings, {students} students, "
            f"{sgroups} sgroups, {atypes} atypes, {asstypes} asstypes, "
            f"{studytables} study tables, "
            f"{topic_categories} topic categories, {mmodels} mmodels, "
            f"{mblocker} mblocker, in {duration:.3f} sec"
        )
        return msg

    def __verify_version_updates[T](self, data: T, typ: str | None = None) -> T:
        """Upgrade loaded data to the current version and return it.

        :param data: any object data.
        :param typ: a string that can be used to designate a special type of
            data.
        """
        if (
            self.version < (1, 4, 0)
            and typ == "properties"
            and isinstance(data, dict)
        ):
            # Separate the attribute 'relations' into the two attributes
            # 'atype_rel' and 'studycat_rel' for a better distinction
            # (Skip it, if the database has already the new structure.)
            categories = data["categories"]
            relations = categories.__dict__.pop("relations", None)
            if relations is not None:
                atype_rel = categories.atype_rel = {}
                studycat_rel = categories.studycat_rel = {}
                for key, value in relations.items():
                    if isinstance(key, tuple):
                        atype_rel[key] = value
                    else:
                        studycat_rel[key] = value
        if (
            self.version < (1, 5, 0)
            and isinstance(data, units.Student)
            and "active" in data.__dict__
        ):
            # Rename student attribute 'active' to 'mode'
            is_active = data.__dict__.pop("active", True)
            if is_active:
                data.mode = 1  # means mode 'active'
            else:
                data.mode = 2  # means mode 'passive'
        if self.version < (1, 6, 0) and isinstance(data, units.Student):
            # Add new attribute 'nstudy' for prioritizing the next study
            data.__dict__.setdefault("nstudy", None)
        if self.version < (1, 7, 0):
            if typ == "properties" and isinstance(data, dict):
                # Remove/update the following attributes
                data["categories"].__dict__.pop("atype_rel", None)
                data["categories"].__dict__.pop("studycat_rel", None)
                upd_sgroups: dict[int | str, int] = dict.fromkeys(
                    conf.STUDENT_GROUPS, 1
                )
                upd_sgroups[_("Chairman")] = 1
                upd_sgroups[_("Prayer")] = 1
                upd_sgroups[_("Reader")] = 1
                upd_sgroups[_("Assistant")] = 1
                upd_sgroups.update(data["categories"].sgroups)
                data["categories"].sgroups = upd_sgroups
            elif isinstance(data, units.Student):
                # Remove/update the following attributes
                for attr in ("smode", "lstudies", "nstudy", "estudies"):
                    data.__dict__.pop(attr, None)
                if 7 in data.groups:
                    data.groups.discard(7)
                    data.groups.add(_("Assistant"))
                if 8 in data.groups:
                    data.groups.discard(8)
                    data.groups.add(_("Reader"))
                if 9 in data.groups:
                    data.groups.discard(9)
                    data.groups.add(_("Chairman"))
                if 10 in data.groups:
                    data.groups.discard(10)
                    data.groups.add(_("Prayer"))
                data.absences = {
                    (d[0].date(), d[0].date()): c
                    for d, c in data.absences.items()
                }
            elif isinstance(data, units.MNode | sets.MeetingModels):
                # Structure changes because of new study settings, adding
                # of new name attributes and changes on some other points.
                if isinstance(data, units.MNode):
                    data.assistants = dict.fromkeys(data.assistants, 1)
                    if data.typ == 13:
                        data.typ = 0
                    if data.get_mtyp() == 1:
                        index = data.get_index()
                        if index and index != (2, 2) and index[0] != 3:
                            for a in data.assistants:
                                data.assistants[a] = 2
                    block = getattr(data, "block", None)
                    if block:
                        block_id = (data.mtyp, data.dt.date(), data.dt.date())
                        self.mblocker.blockers[block_id] = block
                    delattr(data, "block")

                switch_date = datetime.datetime(2019, 1, 7)
                for subdata in data:
                    subdata.assistants = dict.fromkeys(subdata.assistants, 1)
                    if subdata.typ == 13:
                        subdata.typ = 0
                    if subdata.get_mtyp() == 1:
                        index = subdata.get_index()
                        if index and index != (2, 2) and index[0] != 3:
                            for a in subdata.assistants:
                                subdata.assistants[a] = 2
                    if isinstance(subdata, units.JNode):
                        delattr(subdata, "sdone")
                        delattr(subdata, "edone")
                        if not subdata.study:
                            subdata.study_src = ""
                        elif subdata.get_dt() >= switch_date:
                            subdata.study_src = "th"
                        else:
                            subdata.study_src = "be"
                    elif isinstance(subdata, units.MNode):
                        delattr(subdata, "block")
        if self.version < (1, 8, 0) and isinstance(
            data, units.MNode | sets.MeetingModels
        ):
            # Try to correct the right type for all existing assignments
            lang = conf.opt["print/language"]
            lang = epubparser.LANGUAGE_SYNONYMS.get(lang, lang)
            treemodel_cls = epubparser.REGISTERED_TP_MODELS_2016.get(lang)
            if (
                treemodel_cls is not None
                and isinstance(data, units.MNode)
                and data.get_mtyp() == 1
            ):
                treemodel_cls().determine_atype(data)
            # Correct wrong meeting model mtyp
            if isinstance(data, sets.MeetingModels):
                for name, mnode in data.models.items():
                    mnode.mtyp = name
        if self.version < (1, 11, 0) and isinstance(
            data, units.MNode | sets.MeetingModels
        ):
            # Add new attribute 'study_point' to every JNode.
            for subdata in data:
                if isinstance(subdata, units.JNode):
                    subdata.study_point = 0
        if self.version < (1, 12, 0) and isinstance(data, units.Student):
            # Add new attribute 'extern' for differ between intern and
            # extern students, as well as attribute `congregation`.
            data.extern = False
            data.congregation = ""
        if self.version < (1, 12, 1):
            if isinstance(data, units.MNode):
                # Add new attribute 'title_id' to every JNode.
                data.title_id = 0
                for subdata in data:
                    if isinstance(subdata, units.Node):
                        subdata.title_id = 0
            elif isinstance(data, sets.MeetingModels):
                # Do the same for all meetings in meeting models; recursing
                # would repeat all older upgrade steps on them.
                for node in data:
                    node.title_id = 0

        return data

    # ========== #

    def open(self) -> bool:
        """Open the project and read its init data; return True on success.

        Without a file name the project is open, but nothing is read.
        """
        try:
            if self.fname:
                if zipfile.is_zipfile(self.fname):
                    # Read initialization data from existing zipfile
                    with zipfile.ZipFile(self.fname, "r") as zfile_obj:
                        self.read_initdata(zfile_obj)
                else:
                    raise ProjectDatabaseError("Invalid database file!")

            # Open flag is also set when no filename was given. This allows to
            # work with a file that wouldn't still saved.
            self.__is_open = True
            return True

        except Exception as err:
            if self.show_err_msg:
                self.__show_err_msg(err, _("Project opening error"))
            else:
                raise err

        return False

    def read(
        self, funcs: ReadFunc | Sequence[ReadFunc] | None = None
    ) -> bool | None:
        """Load data from file, opening it first; return True on success.

        :param funcs: one or more of the self.read_* functions; if None, all
            are read.
        """
        # Check if object is in open state
        if not self.__is_open and not self.open():
            return None

        try:
            tstart = time.perf_counter()
            if not self.fname or not zipfile.is_zipfile(self.fname):
                return None

            self.__reset_data()

            if not funcs:
                readfuncs = (self.read_students, self.read_meetings)
            elif callable(funcs):
                readfuncs = (funcs,)
            else:
                readfuncs = funcs

            with zipfile.ZipFile(self.fname, "r") as zfile_obj:
                # Read data
                for readfunc in readfuncs:
                    readfunc(zfile_obj)

            # Simple status output
            duration = time.perf_counter() - tstart
            logger.info(self.__get_project_info("Read", duration))

            self.__is_read = True
            return True

        except Exception as err:
            if self.show_err_msg:
                self.__show_err_msg(err, _("Project reading error"))
        return None

    def save(self, fname: str | None = None) -> bool | None:
        """Save all data to file; return True if it was successful.

        :param fname: the filename path; ifNone, already set fname will be
            taken.
        """
        try:
            tstart = time.perf_counter()
            if fname is None:
                if self.fname:
                    fname = self.fname
                else:
                    raise FileNotFoundError("No file given")

            # Write data
            elem_num = 0
            with zipfile.ZipFile(fname, "w", zipfile.ZIP_DEFLATED) as zfile_obj:
                for writefunc in (self.write_students, self.write_meetings):
                    elem_num += writefunc(zfile_obj)

                # Reset version info and element number
                self.version = DATA_VERSION
                self.attributes[r"elem_number"] = elem_num

                # Write additionally data
                self.write_version(zfile_obj)
                self.write_revision(zfile_obj)
                self.write_attributes(zfile_obj)
                self.write_properties(zfile_obj)
                self.write_mmodels(zfile_obj)
                self.write_mblocker(zfile_obj)

            # Simple status output
            duration = time.perf_counter() - tstart
            logger.info(self.__get_project_info("Saved", duration))

            return True

        except Exception as err:
            if self.show_err_msg:
                self.__show_err_msg(err, _("Project writing error"))
        return None

    def flush(self) -> None:
        """Flush all internal buffers to default."""
        self.__reset_initdata()
        self.__reset_data()

    # ========== #

    def list_access_files(self) -> list[str] | None:
        """Return the paths of all access files of the project."""
        if not self.fname:
            return None
        fpath = Path(self.fname)
        pattern = self.access_file_templ.format(fpath.name, "*")
        # Sorting to appid; is randomly
        return sorted(str(p) for p in fpath.parent.glob(pattern))

    def get_access_info(
        self, exclude_self: bool = False
    ) -> dict[str, Revision] | None:
        """Return the revision of each current access file by its path.

        :param exclude_self: if True, the access info linked to this instance is
            excluded.
        """
        if not self.fname:
            return None
        access = {}
        own = (self.access_file or "").lower()
        for path in self.list_access_files() or []:
            if exclude_self and own == path.lower():
                continue
            try:
                with Path(path).open(encoding="utf-8") as f:
                    date = f.readline().strip()
                    appid = f.readline().strip()
                    user = f.readline().strip()
                    access[path] = Revision(date, appid, user)
            except Exception as err:
                logger.error("AccessFileReadError: %s", err)
        return access

    def lock(
        self, upd_mode: int = 0, attempts: int = 10, interval: float = 0.1
    ) -> bool | None:
        """Lock the project for this appid and user with an access file.

        :param upd_mode: 0: create a new access file; 1: create it only if it
            doesn't exist; 2: only update id and user of an existing one.
        """
        access_file = self.access_file
        if (
            not self.fname
            or access_file is None
            or (upd_mode == 1 and Path(access_file).exists())
        ):
            return None

        # Purge existing, obsolete access files
        self.purge(appid_pattern=ubase.get_appid())

        # Try to write the accessfile with the given number of attempts
        for _i in range(attempts):
            try:
                mode = "w"
                if Path(access_file).exists():
                    # On windows, mode 'w' doesn't works with existing
                    # hidden files!
                    mode = "r+"
                elif upd_mode == 2:
                    return None

                with Path(access_file).open(mode, encoding="utf-8") as f:
                    f.truncate(0)
                    f.write(self.get_new_revision(True))
                hide_file(access_file)
                return True
            except Exception as err:
                logger.error("AccessFileWriteError: %s", err)
                time.sleep(interval)
        return None

    def unlock(self) -> None:
        """Unlock the current project (it removes the access file)."""
        if not self.fname or not self.access_file:
            return
        ubase.remove_path(self.access_file)

    def purge(
        self,
        appid_pattern: str | None = None,
        user_pattern: str | None = None,
        exclude_self: bool = True,
    ) -> None:
        """Purge the project's access files that match the given patterns.

        :param appid_pattern: glob style pattern for the appid you wish to
            purge.
        :param user_pattern: glob style pattern for the user you wish to purge.
        :param exclude_self: if True, the access info linked to this instance is
            excluded.
        """
        if not self.fname:
            return
        for path, info in (self.get_access_info(exclude_self) or {}).items():
            if (
                appid_pattern and fnmatch.fnmatch(info.appid, appid_pattern)
            ) or (user_pattern and fnmatch.fnmatch(info.user, user_pattern)):
                ubase.remove_path(path)

    # ========== #

    def read_object(self, zfile_obj: zipfile.ZipFile, typ: str) -> None:
        """Common zipfile reader.

        :param zfile_obj: the open zipfile.ZipFile instance.
        :param typ: "students" or "meetings".
        """
        pobj = zfile_obj.read(typ)
        pobj_stream = io.BytesIO(pobj)
        subdata = getattr(self, typ)  # for types see self.__reset_data
        while True:
            try:
                verified_pobj = self.__verify_version_updates(
                    restricted_load(pobj_stream), typ
                )
                subdata.set(verified_pobj)
                self.progress_func(1)
            except EOFError:
                break
        subdata.update_core_buffers()  # set order, create quick access buffers
        pobj_stream.close()

    def read_students(self, zfile_obj: zipfile.ZipFile) -> None:
        """Read students from zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        self.read_object(zfile_obj, "students")

    def read_meetings(self, zfile_obj: zipfile.ZipFile) -> None:
        """Read meetings from zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        self.read_object(zfile_obj, "meetings")

    def read_initdata(self, zfile_obj: zipfile.ZipFile) -> None:
        """Read initialization data from zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        # First read the database version
        try:
            zinfo = zfile_obj.getinfo("version")
            bytstr = zfile_obj.read(zinfo)
            self.version = tuple(map(int, bytstr.decode().split(".")))
        except KeyError as err:
            # This message appears if the version info can't be read as
            # zipfile object. Normally it indicates a db-version < 1.3
            raise ProjectDatabaseError(
                "The database version seems to be "
                "outdated or corrupted.\nIn important cases, please contact "
                "the author of {app} for support!".format(app=PKG_INFO["title"])
            ) from err

        # Check if opened database can be read with this application version
        if self.version > DATA_VERSION:
            raise ProjectDatabaseError(
                "Database version is newer than "
                "application version.\nPlease update to the latest "
                "{app} version!".format(app=PKG_INFO["title"])
            )

        # Second read the database revision info
        try:
            zinfo = zfile_obj.getinfo("revision")
            bytstr = zfile_obj.read(zinfo)
            self.revision = Revision(*bytstr.decode().split("\n"))
        except KeyError:
            pass  # revision is empty for db-version < 1.5

        # Third read project initialization data
        for typ in ("attributes", "properties", "mmodels", "mblocker"):
            current_pobj = getattr(self, typ)
            try:
                pobj = zfile_obj.read(typ)
                verified_pobj = self.__verify_version_updates(
                    restricted_loads(pobj), typ
                )
                setattr(self, typ, verified_pobj)

                # Do immediately updating new keys in dictionary parts of
                # initialization data
                if isinstance(verified_pobj, dict):
                    for key in current_pobj:
                        if key not in verified_pobj:
                            verified_pobj[key] = current_pobj[key]
            except KeyError:
                setattr(self, typ, current_pobj)

    def write(self, zfile_obj: zipfile.ZipFile, typ: str) -> int:
        """Common zipfile writer. Return the number of written elements.

        :param zfile_obj: the open zipfile.ZipFile instance.
        :param typ: "students" or "meetings".
        """
        pobj_stream = io.BytesIO()
        subdata = getattr(self, typ)
        for obj in subdata:
            pickle.dump(obj, pobj_stream, PICKLE_PROTOCOL)
            self.progress_func(1)

        zfile_obj.writestr(typ, pobj_stream.getvalue())
        pobj_stream.close()
        return len(subdata)

    def write_students(self, zfile_obj: zipfile.ZipFile) -> int:
        """Write students to zipfile and return the number of written students.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        return self.write(zfile_obj, "students")

    def write_meetings(self, zfile_obj: zipfile.ZipFile) -> int:
        """Write meetings to zipfile and return the number of written meetings.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        return self.write(zfile_obj, "meetings")

    def write_version(self, zfile_obj: zipfile.ZipFile) -> None:
        """Write version info to zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        bytstr = self.get_version(True).encode()
        zfile_obj.writestr("version", bytstr)

    def write_revision(self, zfile_obj: zipfile.ZipFile) -> None:
        """Write revision info to zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        self.revision = self.get_new_revision()  # update current state!
        bytstr = self.get_revision(True).encode()
        zfile_obj.writestr("revision", bytstr)

    def write_attributes(self, zfile_obj: zipfile.ZipFile) -> None:
        """Write attributes to zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        pobj = pickle.dumps(self.attributes, PICKLE_PROTOCOL)
        zfile_obj.writestr("attributes", pobj)

    def write_properties(self, zfile_obj: zipfile.ZipFile) -> None:
        """Write properties to zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        pobj = pickle.dumps(self.properties, PICKLE_PROTOCOL)
        zfile_obj.writestr("properties", pobj)

    def write_mmodels(self, zfile_obj: zipfile.ZipFile) -> None:
        """Write mmodels to zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        pobj = pickle.dumps(self.mmodels, PICKLE_PROTOCOL)
        zfile_obj.writestr("mmodels", pobj)

    def write_mblocker(self, zfile_obj: zipfile.ZipFile) -> None:
        """Write mblocker to zipfile.

        :param zfile_obj: the open zipfile.ZipFile instance.
        """
        pobj = pickle.dumps(self.mblocker, PICKLE_PROTOCOL)
        zfile_obj.writestr("mblocker", pobj)

    # ========== #

    def set_progress_func(self, func: Callable[[int], object]) -> None:
        """Set progress function for reading and writing zipfile.

        :param func: function that takes one arg, the current progress value.
        """
        self.progress_func = func

    def set_fname(self, fname: str | None) -> None:
        """Set filename path and update dependent attributes."""
        if not fname:
            self.fname = self.access_file = None
            return
        if self.fname and self.fname.lower() == fname.lower():
            return

        # Kept as str; not resolve(): it would map network drives to UNC
        self.fname = os.path.normpath(Path(fname).absolute())
        uuid = ubase.get_uuid().hex
        fpath = Path(self.fname)
        self.access_file = str(
            fpath.with_name(self.access_file_templ.format(fpath.name, uuid))
        )

    def set_students(self, students: sets.Students) -> None:
        """Set students."""
        self.students = students

    def set_meetings(self, meetings: sets.Meetings) -> None:
        """Set meetings."""
        self.meetings = meetings

    def set_properties(self, properties: Properties) -> None:
        """Set properties."""
        self.properties = properties

    def get_students(self) -> sets.Students:
        """Return students."""
        return self.students

    def get_meetings(self) -> sets.Meetings:
        """Return meetings."""
        return self.meetings

    def get_properties(self) -> Properties:
        """Return properties."""
        return self.properties

    def get_attributes(self) -> Attributes:
        """Return attributes."""
        return self.attributes

    @overload
    def get_version(self, as_string: Literal[True]) -> str: ...

    @overload
    def get_version(self, as_string: Literal[False] = False) -> tuple: ...

    def get_version(self, as_string: bool = False) -> str | tuple:
        """Return database version."""
        if as_string:
            return ".".join(map(str, self.version))
        return self.version

    @overload
    def get_revision(self, as_string: Literal[True]) -> str: ...

    @overload
    def get_revision(self, as_string: Literal[False] = False) -> Revision: ...

    def get_revision(self, as_string: bool = False) -> str | Revision:
        """Return the database current (last written) revision info."""
        if as_string:
            return "\n".join(self.revision)
        return self.revision

    @overload
    def get_new_revision(self, as_string: Literal[True]) -> str: ...

    @overload
    def get_new_revision(
        self, as_string: Literal[False] = False
    ) -> Revision: ...

    def get_new_revision(self, as_string: bool = False) -> str | Revision:
        """Return a new revision info for the database."""
        date = datetime.datetime.today().isoformat()
        appid = ubase.get_appid()
        user = ubase.get_user()
        revision = Revision(date, appid, user)
        if as_string:
            return "\n".join(revision)
        return revision

    def get_elem_num(self) -> int:
        """Returns the current element number."""
        if not self.__is_read:
            return self.attributes.get("elem_number", 0)
        return sum(map(len, (self.students, self.meetings)))

    @overload
    def get_unique_attr(self, as_dict: Literal[True]) -> dict[str, str]: ...

    @overload
    def get_unique_attr(
        self, as_dict: Literal[False] = False
    ) -> list[tuple[str, str]]: ...

    def get_unique_attr(
        self, as_dict: bool = False
    ) -> dict[str, str] | list[tuple[str, str]]:
        """Return the project's unique attributes as (name, value) pairs.

        Each unique attribute name starts with 'p_'.

        :param as_dict: if True, returns it as a ordered dict.
        """
        dt = datetime.datetime.today()
        unique_attr = [
            (r"p_version", conf.opt["version"]),
            (r"p_db_version", self.get_version(True)),
            (r"p_appid", ubase.get_appid()),
            (r"p_lang", conf.transl.language),
            (r"p_lang_templates", conf.opt["print/language"]),
            (r"p_cdt_iso", str(dt.isoformat())),
            (r"p_cdt_str", ubase.uts(dt, conf.DT_FORM_MEETING)),
            (r"p_cdate_str", ubase.uts(dt, conf.DATE_FORM_STD)),
            (r"p_ctime_str", ubase.uts(dt, conf.TIME_FORM_STD)),
            (r"p_congregation", self.properties.get(r"congregation", "")),
            (r"p_description", self.properties.get(r"description", "")),
            (r"p_notes", self.properties.get(r"notes", "")),
            (r"p_cuser", ubase.get_user()),
        ]

        if as_dict:
            return dict(unique_attr)
        return unique_attr


# ============================================================================ #

# A set of allowed objects in the form of module names or of tuples
# as (module, class/function name). Be very careful with what you allow
# to be unpickled!!!
SAVE_OBJECTS = {
    "__main__",
    "tmodata",  # deprecated from db version 1.7.0; remove in a future release
    "tmorganizer.core.units",
    "tmorganizer.core.sets",
    "tmorganizer.core.project",
    ("__builtin__", "object"),
    ("__builtin__", "set"),
    ("copy_reg", "_reconstructor"),
    ("datetime", "datetime"),
    ("datetime", "date"),
}


class RestrictedUnpickler(pickle.Unpickler):
    """An unpickler restricted to SAVE_OBJECTS against malicious data."""

    def find_class(self, module: str, name: str) -> object:
        """Load only the classes and modules allowed by SAVE_OBJECTS."""
        if module in SAVE_OBJECTS or (module, name) in SAVE_OBJECTS:
            # The following code piece is deprecated starting from
            # db version 1.7.0. It will be removed in one of the succeeding
            # versions.
            # =>
            if module == "tmodata":
                if name == "MModels":
                    module, name = "tmorganizer.core.sets", "MeetingModels"
                elif name == "Categories":
                    module = "tmorganizer.core.project"
                elif name in ("Student", "JNode", "FNode", "MNode"):
                    module = "tmorganizer.core.units"
            # <= end of temporary code piece
            return super().find_class(module, name)
        raise pickle.UnpicklingError(  # forbid all other
            f"global '{module}.{name}' is forbidden"
        )


def restricted_load(stream: IO[bytes]) -> units.MNode | units.Student:
    """Like pickle.load, but restricted to specific objects."""
    return RestrictedUnpickler(stream).load()


def restricted_loads(s: bytes) -> object:
    """Like pickle.loads, but restricted to specific objects."""
    return RestrictedUnpickler(io.BytesIO(s)).load()


# ============================================================================ #


class Categories:
    sgroups: dict[int | str, int]
    atypes: dict[int | str, int]
    asstypes: dict[int | str, int]

    def __init__(self) -> None:
        """Stores student groups, assignment types and assistants types."""
        self.__setstate__({})  # initialize defaults

    # ========== #

    def __setstate__(self, state: dict) -> None:
        """Ensure the category buffers exist and hold the defaults.

        Called on unpickling and on initializing.
        """
        for attr, typ, default in (
            ("sgroups", {}, conf.STUDENT_GROUPS),
            ("atypes", {}, conf.ASSIGNMENT_TYPES),
            ("asstypes", {}, conf.ASSISTANT_TYPES),
        ):
            # Ensure the buffer exist.
            if attr not in state:
                state[attr] = typ

            # Make a copy of old buffer and clear original buffer.
            old_buf = state[attr].copy()
            state[attr].clear()

            # Add all default values to original buffer and get state from old
            # buffer if possible.
            for value in default:
                state[attr][value] = old_buf.get(value, True)

            # Add all existing configurable values to original buffer.
            for value in old_buf:
                if not isinstance(value, int) and value not in state[attr]:
                    state[attr][value] = old_buf[value]

        self.__dict__.update(state)

    # ========== #

    def get_active_sgroups(self) -> dict:
        """Return the current active student groups."""
        return {g: v for g, v in self.sgroups.items() if v}

    def get_active_atypes(self) -> dict:
        """Return the current active assignment types."""
        return {t: v for t, v in self.atypes.items() if v}

    def get_active_asstypes(self) -> dict:
        """Return the current active assistant types."""
        return {t: v for t, v in self.asstypes.items() if v}


class Studies(dict[str, list[str]]):
    def __init__(self, *args: dict, **kwargs: list[str]) -> None:
        """Stores the study units/lections for different sources."""
        super().__init__(*args, **kwargs)
        self.__setstate__(self)  # initialize defaults

    # ========== #

    def __getstate__(self) -> Studies:
        """Return the object to pickle as the instance's contents.

        We need using '__getstate__', since by default it will return 'None' for
        'dict' classes and then '__setstate__' would not be called.
        """
        return self

    def __setstate__(self, state: Studies) -> None:
        """Update study sources with defaults upon unpickling."""
        for study_src in conf.STUDY_SOURCES:
            if study_src not in state:
                state[study_src] = []
        self.update(state)


class Topics(dict[str, list]):
    def __init__(self, *args: dict, **kwargs: list) -> None:
        """Stores the user defined topics by its category."""
        super().__init__(*args, **kwargs)

    # ========== #

    def __getstate__(self) -> Topics:
        """Return the object to pickle as the instance's contents.

        We need using '__getstate__', since by default it will return 'None' for
        'dict' classes and then '__setstate__' would not be called.
        """
        return self
