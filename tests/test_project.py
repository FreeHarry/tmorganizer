"""Tests for the project file: reading, writing, upgrades and access files."""

import datetime
import io
import os
import pickle
import zipfile
from collections.abc import Iterable
from pathlib import Path
from typing import cast

import pytest

from tests import factory
from tests.conftest import Modals
from tmorganizer import conf
from tmorganizer.core import project, sets, units

SAMPLES = Path(__file__).parents[1] / "dev" / "samples"
ERROR_CASES = SAMPLES / "error-test-cases"

# ============================================================================ #
# Open, read and save


def test_save_and_read_round_trip(proj: project.Project) -> None:
    assert proj.get_version() == project.DATA_VERSION
    assert proj.get_version(as_string=True) == "1.12.1"
    assert len(proj.get_students()) == len(factory.STUDENTS)
    assert len(proj.get_meetings()) == factory.WEEKS + 1
    assert proj.get_properties()["congregation"] == "Example Congregation"
    assert proj.get_attributes()["elem_number"] == len(proj.get_students()) + (
        len(proj.get_meetings())
    )
    assert proj.get_elem_num() == proj.get_attributes()["elem_number"]
    assert proj.mblocker.get_blocker(
        factory.LMM,
        (
            factory.FIRST_MEETING
            + datetime.timedelta(weeks=factory.BLOCKED_WEEK)
        ).date(),
    )
    assert proj.get_revision().user == "Unknown"
    assert proj.get_revision(as_string=True).count("\n") == 2


def test_elem_num_before_read(proj: project.Project) -> None:
    fresh = project.Project(proj.fname)
    fresh.open()
    assert fresh.get_elem_num() == proj.get_elem_num()


def test_read_selected_parts(proj: project.Project) -> None:
    fresh = project.Project(proj.fname)
    assert fresh.read(fresh.read_students)
    assert len(fresh.students) == len(factory.STUDENTS)
    assert not len(fresh.meetings)
    assert fresh.read([fresh.read_meetings])
    assert len(fresh.meetings) == factory.WEEKS + 1


def test_progress_function_counts_elements(proj: project.Project) -> None:
    counted = []
    fresh = project.Project(proj.fname)
    fresh.set_progress_func(counted.append)
    fresh.read()
    assert len(counted) == proj.get_elem_num()


def test_open_without_file() -> None:
    p = project.Project()
    assert p.open()
    assert p.read() is None
    assert p.save() is None
    assert p.list_access_files() is None
    assert p.get_access_info() is None
    assert p.lock() is None
    assert p.purge() is None
    p.unlock()


def test_save_without_file_shows_error(modals: Modals) -> None:
    p = project.Project(show_err_msg=True)
    assert p.save() is None
    assert modals.titles() == ["Project writing error: No file given"]


def test_save_as_other_file(proj: project.Project, tmp_path: Path) -> None:
    other = tmp_path / "other.tmo"
    assert proj.save(str(other))
    assert zipfile.is_zipfile(other)


def test_failed_save_keeps_old_file(
    proj: project.Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    fname = factory.present(proj.fname)
    before = Path(fname).read_bytes()

    def fail(zfile_obj: zipfile.ZipFile) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(proj, "write_mblocker", fail)
    assert proj.save() is None
    assert Path(fname).read_bytes() == before
    assert sorted(p.name for p in Path(fname).parent.iterdir()) == [
        Path(fname).name
    ]


def test_invalid_file_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.tmo"
    path.write_text("no zip", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid"):
        project.Project(str(path)).open()


def test_invalid_file_shows_error(tmp_path: Path, modals: Modals) -> None:
    path = tmp_path / "bad.tmo"
    path.write_text("no zip", encoding="utf-8")
    p = project.Project(str(path), show_err_msg=True)
    assert p.read() is None
    assert modals.titles() == ["Project opening error: Invalid database file!"]


def test_future_version_is_refused() -> None:
    p = project.Project(str(ERROR_CASES / "test-future-version.tmo"))
    with pytest.raises(ValueError, match="newer"):
        p.open()


def test_missing_version_is_refused() -> None:
    p = project.Project(str(ERROR_CASES / "test-without-version.tmo"))
    with pytest.raises(ValueError, match="outdated"):
        p.open()


def test_broken_data_shows_and_logs_read_error(
    tmp_path: Path,
    modals: Modals,
    proj: project.Project,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / "broken.tmo"
    with (
        zipfile.ZipFile(factory.present(proj.fname)) as src,
        zipfile.ZipFile(path, "w") as dst,
    ):
        for name in src.namelist():
            data = b"garbage" if name == "students" else src.read(name)
            dst.writestr(name, data)
    p = project.Project(str(path), show_err_msg=True)
    assert p.read() is None
    assert modals.titles()[0].startswith("Project reading error")
    assert "Project reading error" in caplog.text
    assert "Traceback" in caplog.text


def test_missing_init_data_keeps_defaults(
    tmp_path: Path, proj: project.Project
) -> None:
    path = tmp_path / "partial.tmo"
    with (
        zipfile.ZipFile(factory.present(proj.fname)) as src,
        zipfile.ZipFile(path, "w") as dst,
    ):
        for name in src.namelist():
            if name not in ("mblocker", "revision"):
                dst.writestr(name, src.read(name))
    p = project.Project(str(path))
    assert p.read()
    assert p.mblocker.blockers == {}
    assert p.get_revision() == ("", "", "")


def test_new_property_keys_are_added(tmp_path: Path) -> None:
    p = project.Project(str(tmp_path / "a.tmo"))
    cast("dict[str, object]", p.properties).pop("topics")
    p.save()
    fresh = project.Project(str(tmp_path / "a.tmo"))
    fresh.open()
    assert fresh.properties["topics"] == {}


def test_old_version_is_upgraded() -> None:
    p = project.Project(str(ERROR_CASES / "test-old-version.tmo"))
    assert p.read()
    assert p.get_version() == (1, 3, 0)
    student = next(iter(p.students))
    assert student.extern is False
    assert student.congregation == ""
    assert student.mode in (1, 2, 3)
    assert all(isinstance(d, tuple) for d in student.absences)
    meeting = p.meetings.sorted()[0]
    assert meeting.title_id == 0
    assert isinstance(meeting.assistants, dict)
    jnodes = [n for n in meeting if isinstance(n, units.JNode)]
    assert all(hasattr(n, "study_point") for n in jnodes)
    assert all(not hasattr(n, "sdone") for n in jnodes)
    assert "Chairman" in p.properties["categories"].sgroups


def test_sample_project_reads() -> None:
    p = project.Project(str(SAMPLES / "web-snapshot-example.tmo"))
    assert p.read()
    assert len(p.meetings) == 86


# ============================================================================ #
# Upgrade steps on synthetic data


def write_old(
    path: Path,
    version: str,
    students: list[units.Student],
    meetings: list[units.MNode],
    properties: dict[str, object] | None = None,
    mmodels: object = None,
) -> None:
    """Write a project file in an old data version."""

    def dump(objs: Iterable[object]) -> bytes:
        stream = io.BytesIO()
        for obj in objs:
            pickle.dump(obj, stream)
        return stream.getvalue()

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("version", version)
        zf.writestr("students", dump(students))
        zf.writestr("meetings", dump(meetings))
        if properties is not None:
            zf.writestr("properties", pickle.dumps(properties))
        if mmodels is not None:
            zf.writestr("mmodels", pickle.dumps(mmodels))


def old_meeting() -> units.MNode:
    """Return a meeting with the attributes of data version 1.6."""
    m = factory.make_meeting(datetime.datetime(2018, 12, 10, 19))
    m.mtyp = 1
    # Legacy attributes and types go raw into the state, as old pickles had
    m.__dict__.update(block="Assembly", assistants=set())
    for node in m:
        node.__dict__["assistants"] = {("x", "")} if node.pos == 0 else set()
        node.__dict__.pop("study_point", None)
        node.__dict__.pop("title_id", None)
        if isinstance(node, units.JNode):
            node.__dict__.update(sdone=None, edone=None)
        else:
            node.__dict__["block"] = ""
    list(m)[2].typ = 13
    m.typ = 13
    return m


def test_upgrade_from_1_3(tmp_path: Path) -> None:
    student = units.Student(("a", "b"))
    student.__dict__["active"] = False
    for attr in ("mode", "extern", "congregation"):
        delattr(student, attr)
    student.__dict__["smode"] = 1
    student.groups = {7, 8, 9, 10}
    student.absences = {
        (datetime.datetime(2018, 1, 1), datetime.datetime(2018, 1, 2)): "x"
    }
    categories = project.Categories()
    categories.__dict__["relations"] = {(1, 2): 1, "study": 2}
    models = sets.MeetingModels()
    models.models["old"] = old_meeting()
    path = tmp_path / "old.tmo"
    write_old(
        path,
        "1.3.0",
        [student],
        [old_meeting()],
        {"categories": categories},
        models,
    )

    p = project.Project(str(path))
    assert p.read()
    s = factory.present(p.students.get(("a", "b")))
    assert s.mode == 2
    assert s.groups == {"Assistant", "Reader", "Chairman", "Prayer"}
    assert s.absences == {
        (datetime.date(2018, 1, 1), datetime.date(2018, 1, 2)): "x"
    }
    assert not hasattr(s, "smode")
    m = factory.kind(p.meetings.sorted()[0], units.MNode)
    assert m.typ != 13
    assert not hasattr(m, "block")
    assert p.mblocker.blockers[(1, m.dt.date(), m.dt.date())] == "Assembly"
    nodes = list(m)
    # Assistants outside the ministry part become readers
    assert nodes[0].assistants == {("x", ""): 2}
    assert nodes[2].typ != 13
    # Studies before 2019 came from the old school book
    assert factory.kind(nodes[6], units.JNode).study_src == "be"
    assert p.mmodels.models["old"].mtyp == "old"
    assert "atype_rel" not in p.properties["categories"].__dict__


def test_upgrade_without_legacy_attributes(tmp_path: Path) -> None:
    m = old_meeting()
    for node in m.iter_all(include_self=True):
        for attr in ("block", "sdone", "edone"):
            node.__dict__.pop(attr, None)
    path = tmp_path / "old.tmo"
    write_old(path, "1.6.0", [], [m])
    p = project.Project(str(path))
    assert p.read()
    assert len(p.meetings) == 1
    assert not p.mblocker.blockers


def test_upgrade_assigns_study_sources(tmp_path: Path) -> None:
    m = old_meeting()
    m.dt = datetime.datetime(2018, 12, 3, 19)
    for node in m:
        if isinstance(node, units.JNode):
            node.study = 3 if node.pos == 1 else 0
    later = old_meeting()
    later.dt = datetime.datetime(2019, 1, 7, 19)
    for node in later:
        if isinstance(node, units.JNode):
            node.study = 3
    path = tmp_path / "old.tmo"
    write_old(path, "1.6.0", [], [m, later])
    p = project.Project(str(path))
    assert p.read()
    first, second = p.meetings.sorted()
    assert {n.study_src for n in first if isinstance(n, units.JNode)} == {
        "",
        "be",
    }
    assert {n.study_src for n in second if isinstance(n, units.JNode)} == {"th"}


def test_upgrade_from_1_4_renames_active(tmp_path: Path) -> None:
    student = units.Student(("a", "b"))
    student.__dict__["active"] = True
    path = tmp_path / "old.tmo"
    write_old(path, "1.4.0", [student], [])
    p = project.Project(str(path))
    assert p.read()
    assert factory.present(p.students.get(("a", "b"))).mode == 1


# ============================================================================ #
# Access files


def test_lock_creates_access_file(proj: project.Project) -> None:
    conf.opt["user"] = "Ruth"
    assert proj.lock()
    assert Path(factory.present(proj.access_file)).exists()
    info = factory.present(proj.get_access_info())
    assert [i.user for i in info.values()] == ["Ruth"]
    assert proj.get_access_info(exclude_self=True) == {}
    assert proj.lock(upd_mode=1) is None
    assert proj.lock(upd_mode=2)
    proj.unlock()
    assert not proj.list_access_files()
    assert proj.lock(upd_mode=2) is None


def test_lock_retries_and_gives_up(
    proj: project.Project,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("locked")

    monkeypatch.setattr(Path, "open", fail)
    assert proj.lock(attempts=2, interval=0) is None
    assert caplog.text.count("AccessFileWriteError") == 2


def test_access_files_of_name_with_brackets(tmp_path: Path) -> None:
    p = project.Project(str(tmp_path / "Plan [2026].tmo"))
    name = p.access_file_templ.format("Plan [2026].tmo", "app-1")
    (tmp_path / name).write_text("2026\napp-1\nRuth\n", encoding="utf-8")
    assert len(factory.present(p.list_access_files())) == 1


def test_purge_by_patterns(proj: project.Project) -> None:
    folder = Path(factory.present(proj.fname)).parent
    for appid, user in (("app-1", "Ruth"), ("app-2", "Ezra")):
        path = folder / proj.access_file_templ.format("sample.tmo", appid)
        path.write_text(f"2026\n{appid}\n{user}\n", encoding="utf-8")
    assert len(factory.present(proj.get_access_info())) == 2
    proj.purge(user_pattern="Ez*")
    info = factory.present(proj.get_access_info())
    assert [i.user for i in info.values()] == ["Ruth"]
    proj.purge(appid_pattern="app-*")
    assert proj.get_access_info() == {}


def test_unreadable_access_file_is_logged(
    proj: project.Project, caplog: pytest.LogCaptureFixture
) -> None:
    folder = Path(factory.present(proj.fname)).parent
    (folder / proj.access_file_templ.format("sample.tmo", "x")).mkdir()
    assert proj.get_access_info() == {}
    assert "AccessFileReadError" in caplog.text


def test_set_fname_keeps_access_file_for_same_name(
    proj: project.Project,
) -> None:
    access, fname = proj.access_file, factory.present(proj.fname)
    proj.set_fname(fname)
    assert proj.access_file == access
    # Another case is another file, except on Windows
    proj.set_fname(fname.upper())
    is_same = os.path.normcase(fname.upper()) == os.path.normcase(fname)
    assert (proj.access_file == access) is is_same
    proj.set_fname(None)
    assert proj.fname is None
    proj.set_fname("x.tmo")
    assert proj.fname == os.path.normpath(Path("x.tmo").absolute())


# ============================================================================ #
# Setters, attributes and pickling


def test_setters(proj: project.Project) -> None:
    students, meetings = sets.Students(), sets.Meetings()
    proj.set_students(students)
    proj.set_meetings(meetings)
    proj.set_properties(cast("project.Properties", {"a": 1}))
    assert proj.get_students() is students
    assert proj.get_meetings() is meetings
    assert proj.get_properties() == {"a": 1}
    proj.flush()
    assert not len(proj.students)


def test_unique_attributes(proj: project.Project) -> None:
    attrs = proj.get_unique_attr(as_dict=True)
    assert attrs["p_congregation"] == "Example Congregation"
    assert attrs["p_db_version"] == "1.12.1"
    assert proj.get_unique_attr()[0][0] == "p_version"


def test_new_revision(proj: project.Project) -> None:
    conf.opt["user"] = "Ruth"
    assert proj.get_new_revision().user == "Ruth"
    assert proj.get_new_revision(as_string=True).endswith("Ruth")


def test_restricted_unpickler_refuses_foreign_globals() -> None:
    with pytest.raises(pickle.UnpicklingError, match="forbidden"):
        project.restricted_loads(pickle.dumps(os.getcwd))


@pytest.mark.parametrize("name", [b"os.getpid", b"restricted_loads"])
def test_restricted_unpickler_refuses_non_classes(name: bytes) -> None:
    # Protocol 4: push module and name, get the global, call it
    module = b"tmorganizer.core.project"
    data = b"\x80\x04"
    for text in (module, name):
        data += b"\x8c" + bytes([len(text)]) + text
    with pytest.raises(pickle.UnpicklingError, match="forbidden"):
        project.restricted_loads(data + b"\x93)R.")


def test_restricted_unpickler_maps_legacy_module() -> None:
    # Protocol 0 names globals as plain text lines, safe to rewrite
    data = pickle.dumps(units.Student(("a", "b")), 0)
    legacy = data.replace(b"tmorganizer.core.units", b"tmodata")
    student = factory.kind(project.restricted_loads(legacy), units.Student)
    assert student.name == ("a", "b")
    for name, cls in (
        (b"MModels", sets.MeetingModels),
        (b"Categories", project.Categories),
    ):
        raw = pickle.dumps(cls(), 0).replace(
            f"{cls.__module__}\n{cls.__name__}\n".encode(),
            b"tmodata\n" + name + b"\n",
        )
        assert isinstance(project.restricted_loads(raw), cls)


def test_categories_merge_defaults() -> None:
    cats = project.Categories()
    cats.__setstate__({"sgroups": {1: False, "Own": True, 99: True}})
    assert cats.sgroups[1] is False
    assert cats.sgroups["Own"] is True
    assert 99 not in cats.sgroups
    assert 1 not in cats.get_active_sgroups()
    assert cats.get_active_atypes() == cats.atypes
    assert cats.get_active_asstypes() == cats.asstypes


def test_studies_and_topics_pickle() -> None:
    studies = project.Studies({"th": ["x"]})
    assert set(studies) == set(conf.STUDY_SOURCES)
    copy = project.restricted_loads(pickle.dumps(studies))
    assert factory.kind(copy, project.Studies)["th"] == ["x"]
    topics = project.Topics({"a": ["b"]})
    assert project.restricted_loads(pickle.dumps(topics)) == {"a": ["b"]}
