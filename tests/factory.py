"""Build a small fictional project and fake programs for tests."""

import datetime
import os
import sys
from pathlib import Path

from tmorganizer.core import project, units

LMM = 1
FIRST_MEETING = datetime.datetime(2026, 11, 2, 19, 0)
WEEKS = 12
BLOCKED_WEEK = 5
WEEKEND = "Weekend Meeting"
MODEL = "Midweek"  # models get user names, never type ids

STUDENTS = [
    # name, groups, male, mode, extern
    (("Alder", "Anton"), {1, 3}, True, 1, False),
    (("Birch", "Berta"), {4}, False, 1, False),
    (("Cedar", "Carl"), {2, 3}, True, 1, False),
    (("Dogwood", "Dora"), {4, "Readers"}, False, 1, False),
    (("Elm", "Emil"), {5}, True, 2, False),
    (("Fir", "Frida"), {6}, False, 3, False),
    (("Gum", "Gustav"), {3}, True, 1, True),
    (("Alder", "Anna"), {4}, False, 1, False),
]
TOPICS = {"Public talks": ["Hope for everyone", "Joy in giving", "Peace"]}


# ============================================================================ #
# Helpers


def present[T](value: T | None) -> T:
    """Return ``value``; fail the test if it is `None`."""
    assert value is not None
    return value


def kind[T](value: object, cls: type[T]) -> T:
    """Return ``value``; fail the test if it is no ``cls``."""
    assert isinstance(value, cls)
    return value


def write_program(path: Path, source: str) -> Path:
    """Write a program that runs the Python ``source``; return its path.

    The code is in ``path`` with the suffix ``.py``.
    """
    code = path.with_suffix(".py")
    code.write_text(source, encoding="utf-8")
    # -S: no site-packages, whose coverage hook could print something
    command = f'"{sys.executable}" -I -S "{code}"'
    if os.name == "nt":
        path = path.with_suffix(".bat")
        path.write_text(f"@{command} %*\n", encoding="utf-8")
    else:
        path.write_text(f'#!/bin/sh\nexec {command} "$@"\n', encoding="utf-8")
        path.chmod(0o755)
    return path


def make_students() -> list[units.Student]:
    """Return the fictional students."""
    students = []
    for name, groups, male, mode, extern in STUDENTS:
        s = units.Student(name, "+00 000", f"{name[1].lower()}@example.org")
        s.groups = set(groups)
        s.male, s.female = male, not male
        s.mode = mode
        s.extern = extern
        if extern:
            s.congregation = "Example North"
        students.append(s)
    students[1].afname = "B."
    students[2].aprio = 50
    students[3].aprio = -50
    students[3].amsg = "Prefers short parts"
    students[0].absences = {
        (datetime.date(2026, 11, 16), datetime.date(2026, 11, 22)): "Trip",
        (datetime.date(2025, 1, 1), datetime.date(2025, 1, 1)): "Old",
    }
    return students


def make_meeting(dt: datetime.datetime) -> units.MNode:
    """Return a Life and Ministry meeting at ``dt`` without names."""
    m = units.MNode(dt, title="Isaiah 1-2", length="5 min.")
    m.mtyp = LMM
    m.add_child(units.JNode("Song 1 and Prayer", length="5 min."))
    m.children[0].typ = 1
    m.add_child(units.JNode("Opening Comments", length="1 min."))
    m.children[1].typ = 2

    treasures = units.FNode("TREASURES FROM THE WORD")
    m.add_child(treasures)
    talk = units.JNode("Keep on the watch", scheme="Talk.", length="10 min.")
    talk.typ = 6
    treasures.add_child(talk)
    reading = units.JNode("Bible Reading", length="4 min.")
    reading.typ = 9
    reading.study_src, reading.study = "th", 5
    treasures.add_child(reading)

    ministry = units.FNode("APPLY YOURSELF TO THE FIELD MINISTRY")
    m.add_child(ministry)
    for title, study in (("Starting a Conversation", 1), ("Following Up", 3)):
        node = units.JNode(title, scheme="Demonstration.", length="3 min.")
        node.typ = 16
        node.study_src, node.study, node.study_point = "lmd", study, 2
        ministry.add_child(node)

    living = units.FNode("LIVING AS CHRISTIANS")
    m.add_child(living)
    study = units.JNode("Congregation Bible Study", length="30 min.")
    study.typ = 5
    living.add_child(study)
    m.add_child(units.JNode("Concluding Comments", length="3 min."))
    return m


def make_meetings() -> list[units.MNode]:
    """Return the weekly meetings, partly allocated."""
    meetings = []
    for week in range(WEEKS):
        m = make_meeting(FIRST_MEETING + datetime.timedelta(weeks=week))
        meetings.append(m)
        if week % 2:
            continue
        nodes = list(m)
        nodes[0].name = ("Alder", "Anton")
        nodes[3].name = ("Cedar", "Carl")
        nodes[4].name = ("Gum", "Gustav")
        conversation = kind(nodes[6], units.JNode)
        conversation.name = ("Birch", "Berta")
        conversation.assistants = {("Dogwood", "Dora"): 1}
        conversation.notified = [FIRST_MEETING - datetime.timedelta(days=3)]
        dup = present(conversation.build_duplicate())
        dup.name = ("Alder", "Anna")
        dup.assistants = {("Birch", "Berta"): 2}
        nodes[7].comment = "Use the brochure"
    weekend = units.MNode(FIRST_MEETING + datetime.timedelta(days=5))
    weekend.mtyp = WEEKEND
    weekend.add_child(units.JNode("Public talk", length="30 min."))
    weekend.children[0].typ = 3
    weekend.children[0].title_id = 2
    weekend.children[0].name = ("Gum", "Gustav")
    meetings.append(weekend)
    return meetings


def build_project(path: Path) -> project.Project:
    """Return the sample project, saved to ``path`` and read back."""
    p = project.Project(str(path))
    for s in make_students():
        p.students.set(s)
    for m in make_meetings():
        p.meetings.set(m)
    p.meetings.update_core_buffers()
    p.properties["congregation"] = "Example Congregation"
    p.properties["description"] = "Fictional test data"
    p.properties["notes"] = "Remember the circuit visit"
    p.properties["topics"].update(TOPICS)
    p.properties["studies"]["th"] = [f"Lesson {i}" for i in range(1, 21)]
    p.properties["categories"].sgroups["Readers"] = 1
    p.properties["categories"].atypes["Interview"] = 1
    model = make_meeting(FIRST_MEETING)
    model.mtyp = MODEL
    p.mmodels.models[MODEL] = model
    blocked = FIRST_MEETING.date() + datetime.timedelta(weeks=BLOCKED_WEEK)
    p.mblocker.blockers[(LMM, blocked, blocked)] = "Circuit assembly"
    p.mblocker.update_core_buffers()
    p.save()
    reread = project.Project(str(path))
    reread.read()
    return reread
