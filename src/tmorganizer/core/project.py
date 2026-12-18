# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Stores the project depended objects for usage in this package. A project itself
is the highest data object which will contain all project relevant data and can
be saved as a physical file.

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
- Version info now avaiblable as string info in a separate zfile object.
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

import datetime
import fnmatch
import io
import logging
import os
import pickle
import time
import zipfile
from collections import namedtuple
from pathlib import Path

import wx

from tmorganizer import PKG_INFO, conf
from tmorganizer.core import sets, units
from tmorganizer.parsing import epubparser
from tmorganizer.utils import ubase

if os.name == "nt":
    import win32file


logger = logging.getLogger(__name__)

DATA_VERSION = (1, 12, 1)
PICKLE_PROTOCOL = 5
_Revision = namedtuple("Revision", ["date", "appid", "user"])

# ============================================================================ #


class ProjectDatabaseError(Exception):
    """Represents an project database error"""

    pass


class Project:
    def __init__(self, fname=None, show_err_msg=False):
        """
        Associate all data objects to one. Allows to save and load all data in
        and from a file.
        fname = the filename path
        show_err_msg = if True, shows an error message dialog when open, read
                       or write processes are failed
        """
        self.show_err_msg = show_err_msg
        self.progress_func = lambda value: None
        self.access_file_templ = ".{}.{}.access"

        self.set_fname(fname)  # initialize the file name
        self.flush()  # set all to defaults

        self.__is_open = False
        self.__is_read = False

    def __reset_initdata(self):
        """Reset initialization data to defaults"""
        self.version = DATA_VERSION
        self.revision = _Revision("", "", "")
        self.attributes = {
            r"elem_number": 0,
            r"cur_mimp_tvalues": {},  # like {mtyp:(weekday, time, length)}
        }
        self.properties = {
            r"congregation": "",
            r"description": "",
            r"notes": "",
            r"categories": Categories(),
            r"studies": Studies(),
            r"topics": Topics(),
        }
        self.mmodels = sets.MeetingModels()
        self.mblocker = sets.MeetingBlocker()

    def __reset_data(self):
        """Reset data to defaults"""
        self.students = sets.Students()
        self.meetings = sets.Meetings()

    def __show_err_msg(self, err, title):
        """
        Show's an error message.
        err = the error description
        title = the error caption
        """
        msgdlg = wx.MessageDialog(None, str(err), title, wx.OK | wx.ICON_ERROR)
        msgdlg.ShowModal()

    def __get_project_info(self, mode, duration):
        """Returns a project info message string"""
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
            "{} {} meetings, {} students, {} sgroups, {} atypes, "
            "{} asstypes, {} study tables, {} topic categories, {} mmodels, "
            "{} mblocker, in {:.3f} sec"
        ).format(
            mode,
            meetings,
            students,
            sgroups,
            atypes,
            asstypes,
            studytables,
            topic_categories,
            mmodels,
            mblocker,
            duration,
        )
        return msg

    def __verify_version_updates(self, data, typ=None):
        """
        Check version at data loading. Do necessary conversions to the newest
        version and return the actualized object.
        data = any object data
        typ = a string that can be used to designate a special type of data
        """
        if self.version < (1, 4, 0):
            if typ == "properties":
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
        if self.version < (1, 5, 0):
            if isinstance(data, units.Student) and "active" in data.__dict__:
                # Rename student attribute 'active' to 'mode'
                is_active = data.__dict__.pop("active", True)
                if is_active:
                    data.mode = 1  # means mode 'active'
                else:
                    data.mode = 2  # means mode 'passive'
        if self.version < (1, 6, 0):
            if isinstance(data, units.Student):
                # Add new attribute 'nstudy' for prioritizing the next study
                data.__dict__.setdefault("nstudy", None)
        if self.version < (1, 7, 0):
            if typ == "properties":
                # Remove/update the following attributes
                data["categories"].__dict__.pop("atype_rel", None)
                data["categories"].__dict__.pop("studycat_rel", None)
                upd_sgroups = dict((g, 1) for g in conf.STUDENT_GROUPS)
                upd_sgroups[_("Chairman")] = 1
                upd_sgroups[_("Prayer")] = 1
                upd_sgroups[_("Reader")] = 1
                upd_sgroups[_("Assistant")] = 1
                upd_sgroups.update(data["categories"].sgroups)
                setattr(data["categories"], "sgroups", upd_sgroups)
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
                data.absences = dict(
                    ((d[0].date(), d[0].date()), c)
                    for d, c in data.absences.items()
                )
            elif isinstance(data, units.MNode) or typ == "mmodels":
                # Structure changes because of new study settings, adding
                # of new name attributes and changes on some other points.
                if typ != "mmodels":
                    data.assistants = dict((a, 1) for a in data.assistants)
                    if data.typ == 13:
                        data.typ = 0
                    if data.get_mtyp() == 1:
                        index = data.get_index()
                        if index and index != (2, 2) and index[0] != 3:
                            for a in data.assistants:
                                data.assistants[a] = 2
                    if data.block:
                        block_id = (data.mtyp, data.dt.date(), data.dt.date())
                        self.mblocker.blockers[block_id] = data.block
                    delattr(data, "block")

                switch_date = datetime.datetime(2019, 1, 7)
                for subdata in data:
                    subdata.assistants = dict(
                        (a, 1) for a in subdata.assistants
                    )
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
                            setattr(subdata, "study_src", "")
                        elif subdata.get_dt() >= switch_date:
                            setattr(subdata, "study_src", "th")
                        else:
                            setattr(subdata, "study_src", "be")
                    elif isinstance(subdata, units.MNode):
                        delattr(subdata, "block")
        if self.version < (1, 8, 0):
            if isinstance(data, units.MNode) or typ == "mmodels":
                # Try to correct the right type for all existing assignments
                lang = conf.opt["print/language"]
                lang = epubparser.LANGUAGE_SYNONYMS.get(lang, lang)
                treemodel_cls = epubparser.REGISTERED_TP_MODELS_2016.get(lang)
                if treemodel_cls is not None:
                    treemodel = treemodel_cls()
                    if typ != "mmodels":
                        if data.get_mtyp() == 1:
                            treemodel.determine_atype(data)
                # Correct wrong meeting model mtyp
                if typ == "mmodels":
                    for name, mnode in data.models.items():
                        mnode.mtyp = name
        if self.version < (1, 11, 0):
            if isinstance(data, units.MNode) or typ == "mmodels":
                # Add new attribute 'study_point' to every JNode.
                for subdata in data:
                    if isinstance(subdata, units.JNode):
                        setattr(subdata, "study_point", 0)
        if self.version < (1, 12, 0):
            if isinstance(data, units.Student):
                # Add new attribute 'extern' for differ between intern and
                # extern students, as well as attribute `congregation`.
                data.extern = False
                data.congregation = ""
        if self.version < (1, 12, 1):
            if isinstance(data, units.MNode):
                # Add new attribute 'title_id' to every JNode.
                setattr(data, "title_id", 0)
                for subdata in data:
                    if isinstance(subdata, units.Node):
                        setattr(subdata, "title_id", 0)
            elif typ == "mmodels":
                # Do the same for all meetings in meeting models.
                for name, mnode in data.models.items():
                    self.__verify_version_updates(mnode)

        return data

    # ========== #

    def open(self):
        """
        Open a tmodata project and read the initialization data if the project
        file already exist; return True if it was successful.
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

    def read(self, funcs=None):
        """
        Load data from file; return True if it was successful. If the object
        is not already opened, open it first.
        funcs = load functions; ifNone all become loading
                You can give one or more of the self.read_* functions.
        """
        # Check if object is in open state
        if not self.__is_open:
            if not self.open():
                return

        try:
            tstart = time.perf_counter()
            if not self.fname or not zipfile.is_zipfile(self.fname):
                return

            self.__reset_data()

            if not funcs:
                funcs = (self.read_students, self.read_meetings)
            elif not isinstance(funcs, (list, tuple)):
                funcs = (funcs,)

            with zipfile.ZipFile(self.fname, "r") as zfile_obj:
                # Read data
                for readfunc in funcs:
                    readfunc(zfile_obj)

            # Simple status output
            duration = time.perf_counter() - tstart
            logger.info(self.__get_project_info("Read", duration))

            self.__is_read = True
            return True

        except Exception as err:
            if self.show_err_msg:
                self.__show_err_msg(err, _("Project reading error"))

    def save(self, fname=None):
        """
        Save all data to file; return True if it was successful.
        fname = the filename path; ifNone, already set fname will be taken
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

    def flush(self):
        """Flush all internal buffers to default"""
        self.__reset_initdata()
        self.__reset_data()

    # ========== #

    def list_access_files(self):
        """
        Return a list of all current access files linked to the current
        project.
        """
        if not self.fname:
            return
        fpath = Path(self.fname)
        pattern = self.access_file_templ.format(fpath.name, "*")
        # Sorting to appid; is randomly
        return sorted(str(p) for p in fpath.parent.glob(pattern))

    def get_access_info(self, exclude_self=False):
        """
        Return a dict which contains the access info, that having currently
        access to the project, related to its access file path.
        exclude_self = if True, the access info linked to this instance is
                       excluded
        """
        if not self.fname:
            return
        access = {}
        for path in self.list_access_files():
            if exclude_self and self.access_file.lower() == path.lower():
                continue
            try:
                with Path(path).open(encoding="utf-8") as f:
                    date = f.readline().strip()
                    appid = f.readline().strip()
                    user = f.readline().strip()
                    access[path] = _Revision(date, appid, user)
            except Exception as err:
                logger.error("AccessFileReadError: {}".format(err))
        return access

    def lock(self, upd_mode=0, attempts=10, interval=0.1):
        """
        Lock the current project for the current appid and user. It
        creates the access file.
        upd_mode = 0: Create a new access file
                   1: Create a new access file only if it doesn't exist
                   2: Update id and user only for an existing access file
        """
        if not self.fname:
            return
        elif upd_mode == 1 and Path(self.access_file).exists():
            return

        # Purge existing, obsolete access files
        self.purge(appid_pattern=ubase.get_appid())

        # Try to write the accessfile with the given number of attempts
        for i in range(attempts):
            try:
                mode = "w"
                if Path(self.access_file).exists():
                    # On windows, mode 'w' doesn't works with existing
                    # hidden files!
                    mode = "r+"
                elif upd_mode == 2:
                    return

                with Path(self.access_file).open(mode, encoding="utf-8") as f:
                    f.truncate(0)
                    f.write(self.get_new_revision(True))
                if os.name == "nt":
                    win32file.SetFileAttributesW(self.access_file, 2)
                return True
            except Exception as err:
                logger.error("AccessFileWriteError: {}".format(err))
                time.sleep(interval)

    def unlock(self):
        """Unlock the current project (it removes the access file)"""
        if not self.fname:
            return
        ubase.remove_path(self.access_file)

    def purge(self, appid_pattern=None, user_pattern=None, exclude_self=True):
        """
        Purge all access files dependent to the given conditions and releated
        to the current project.
        appid_pattern = glob style pattern for the appid you wish to purge
        user_pattern = glob style pattern for the user you wish to purge
        exclude_self = if True, the access info linked to this instance is
                       excluded
        """
        if not self.fname:
            return
        for path, info in self.get_access_info(exclude_self).items():
            if (
                appid_pattern
                and fnmatch.fnmatch(info.appid, appid_pattern)
                or user_pattern
                and fnmatch.fnmatch(info.user, user_pattern)
            ):
                ubase.remove_path(path)

    # ========== #

    def read_object(self, zfile_obj, typ):
        """
        Common zipfile reader.
        zfile_obj = the open zipfile.ZipFile instance
        typ = one of available types => "students" or "meetings"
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
        subdata.update_core_buffers()  # set order and create quick access buffers
        pobj_stream.close()

    def read_students(self, zfile_obj):
        """
        Read students from zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        self.read_object(zfile_obj, "students")

    def read_meetings(self, zfile_obj):
        """
        Read meetings from zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        self.read_object(zfile_obj, "meetings")

    def read_initdata(self, zfile_obj):
        """
        Read initialization data from zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        # First read the database version
        try:
            zinfo = zfile_obj.getinfo("version")
            bytstr = zfile_obj.read(zinfo)
            self.version = tuple(map(int, bytstr.decode().split(".")))
        except KeyError:
            # This message appears if the version info can't be read as
            # zipfile object. Normally it indicates a db-version < 1.3
            raise ProjectDatabaseError(
                "The database version seems to be "
                "outdated or corrupted.\nIn important cases, please contact "
                "the author of {app} for support!".format(app=PKG_INFO["title"])
            )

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
            self.revision = _Revision(*bytstr.decode().split("\n"))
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

    def write(self, zfile_obj, typ):
        """
        Common zipfile writer. Return the number of written elements.
        zfile_obj = the open zipfile.ZipFile instance
        typ = one of available types => "students" or "meetings"
        """
        pobj_stream = io.BytesIO()
        subdata = getattr(self, typ)
        for obj in subdata:
            pickle.dump(obj, pobj_stream, PICKLE_PROTOCOL)
            self.progress_func(1)

        zfile_obj.writestr(typ, pobj_stream.getvalue())
        pobj_stream.close()
        return len(subdata)

    def write_students(self, zfile_obj):
        """
        Write students to zipfile and return the number of written students.
        zfile_obj = the open zipfile.ZipFile instance
        """
        return self.write(zfile_obj, "students")

    def write_meetings(self, zfile_obj):
        """
        Write meetings to zipfile and return the number of written meetings.
        zfile_obj = the open zipfile.ZipFile instance
        """
        return self.write(zfile_obj, "meetings")

    def write_version(self, zfile_obj):
        """
        Write version info to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        bytstr = self.get_version(True).encode()
        zfile_obj.writestr("version", bytstr)

    def write_revision(self, zfile_obj):
        """
        Write revision info to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        self.revision = self.get_new_revision()  # update current state!
        bytstr = self.get_revision(True).encode()
        zfile_obj.writestr("revision", bytstr)

    def write_attributes(self, zfile_obj):
        """
        Write attributes to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        pobj = pickle.dumps(self.attributes, PICKLE_PROTOCOL)
        zfile_obj.writestr("attributes", pobj)

    def write_properties(self, zfile_obj):
        """
        Write properties to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        pobj = pickle.dumps(self.properties, PICKLE_PROTOCOL)
        zfile_obj.writestr("properties", pobj)

    def write_mmodels(self, zfile_obj):
        """
        Write mmodels to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        pobj = pickle.dumps(self.mmodels, PICKLE_PROTOCOL)
        zfile_obj.writestr("mmodels", pobj)

    def write_mblocker(self, zfile_obj):
        """
        Write mblocker to zipfile.
        zfile_obj = the open zipfile.ZipFile instance
        """
        pobj = pickle.dumps(self.mblocker, PICKLE_PROTOCOL)
        zfile_obj.writestr("mblocker", pobj)

    # ========== #

    def set_progress_func(self, func):
        """
        Set progress function for reading and writing zipfile.
        func = function that takes one arg, the current progress value
        """
        self.progress_func = func

    def set_fname(self, fname):
        """Set filename path and update dependent attributes"""
        if not fname:
            self.fname = self.access_file = None
            return
        elif hasattr(self, "fname"):
            if self.fname and self.fname.lower() == fname.lower():
                return

        # Kept as str; not resolve(): it would map network drives to UNC
        self.fname = os.path.normpath(Path(fname).absolute())
        uuid = ubase.get_uuid().hex
        fpath = Path(self.fname)
        self.access_file = str(
            fpath.with_name(self.access_file_templ.format(fpath.name, uuid))
        )

    def set_students(self, students):
        """Set students"""
        self.students = students

    def set_meetings(self, meetings):
        """Set meetings"""
        self.meetings = meetings

    def set_properties(self, properties):
        """Set properties"""
        self.properties = properties

    def get_students(self):
        """Return students"""
        return self.students

    def get_meetings(self):
        """Return meetings"""
        return self.meetings

    def get_properties(self):
        """Return properties"""
        return self.properties

    def get_attributes(self):
        """Return attributes"""
        return self.attributes

    def get_version(self, as_string=False):
        """Return database version"""
        if as_string:
            return ".".join(map(str, self.version))
        return self.version

    def get_revision(self, as_string=False):
        """Return the database current (last written) revision info"""
        if as_string:
            return "\n".join(self.revision)
        return self.revision

    def get_new_revision(self, as_string=False):
        """Return a new revision info for the database"""
        date = datetime.datetime.today().isoformat()
        appid = ubase.get_appid()
        user = ubase.get_user()
        revision = _Revision(date, appid, user)
        if as_string:
            return "\n".join(revision)
        return revision

    def get_elem_num(self):
        """Returns the current element number"""
        if not self.__is_read:
            return self.attributes.get("elem_number", 0)
        return sum(map(len, (self.students, self.meetings)))

    def get_unique_attr(self, as_dict=False):
        """
        Return a list of tuples like [(unique attr name, value), ..] in
        dependence to this project.
        Each unique attr name starts with 'p_'!
        as_dict = if True, returns it as a ordered dict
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
SAVE_OBJECTS = set(
    [
        "__main__",
        "tmodata",  # <= deprecated from db version 1.7.0; remove it in future release!
        "tmorganizer.core.units",
        "tmorganizer.core.sets",
        "tmorganizer.core.project",
        ("__builtin__", "object"),
        ("__builtin__", "set"),
        ("copy_reg", "_reconstructor"),
        ("datetime", "datetime"),
        ("datetime", "date"),
    ]
)


class RestrictedUnpickler(pickle.Unpickler):
    """
    The application restricted pickle.Unpickler. It avoids security holes
    in the case of potential maleficent code that can exist at default
    unpickling.
    """

    def find_class(self, module, name):
        """Overrides the default for controlling what specifically are loaded"""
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
            "global '{}.{}' is forbidden".format(module, name)
        )


def restricted_load(stream):
    """Like pickle.load, but restricted to specific objects"""
    return RestrictedUnpickler(stream).load()


def restricted_loads(s):
    """Like pickle.loads, but restricted to specific objects"""
    return RestrictedUnpickler(io.BytesIO(s)).load()


# ============================================================================ #


class Categories:
    def __init__(self):
        """
        Stores student groups, assignment types and assistants types.
        """
        self.__setstate__({})  # initialize defaults

    # ========== #

    def __setstate__(self, state):
        """
        Update category buffers with defaults upon unpickling/initializing and
        ensure to have the necessary buffers available.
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

    def get_active_sgroups(self):
        """Return the current active student groups"""
        return dict((g, v) for g, v in self.sgroups.items() if v)

    def get_active_atypes(self):
        """Return the current active assignment types"""
        return dict((t, v) for t, v in self.atypes.items() if v)

    def get_active_asstypes(self):
        """Return the current active assistant types"""
        return dict((t, v) for t, v in self.asstypes.items() if v)


class Studies(dict):
    def __init__(self, *args, **kwargs):
        """
        Stores the study units/lections for different sources.
        """
        super().__init__(*args, **kwargs)
        self.__setstate__(self)  # initialize defaults

    # ========== #

    def __getstate__(self):
        """
        Return the object which should be pickled upon unpickling as the
        contents for the instance.

        We need using '__getstate__', since by default it will return 'None' for
        'dict' classes and then '__setstate__' would not be called.
        """
        return self

    def __setstate__(self, state):
        """Update study sources with defaults upon unpickling"""
        for study_src in conf.STUDY_SOURCES:
            if study_src not in state:
                state[study_src] = []
        self.update(state)


class Topics(dict):
    def __init__(self, *args, **kwargs):
        """
        Stores the user defined topics by its category.
        """
        super().__init__(*args, **kwargs)

    # ========== #

    def __getstate__(self):
        """
        Return the object which should be pickled upon unpickling as the
        contents for the instance.

        We need using '__getstate__', since by default it will return 'None' for
        'dict' classes and then '__setstate__' would not be called.
        """
        return self
