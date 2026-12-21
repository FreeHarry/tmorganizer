"""Tests for contact imports and the NW Scheduler csv exports."""

import csv
from pathlib import Path

from tests import factory
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs.studentimportdlg import (
    STATE_IGNORE,
    StudentImpData,
)
from tmorganizer.utils import fileio

# ============================================================================ #
# Helpers


def write(path: Path, text: str) -> Path:
    """Write ``text`` to ``path`` and return the path."""
    path.write_text(text, encoding="utf-8")
    return path


def values(data: list[StudentImpData]) -> list[list[str]]:
    """Return the cell values of imported student data."""
    return [[value for value, _state in row] for row in data]


def read_rows(path: Path) -> list[dict[str, str]]:
    """Return the rows of a written csv file."""
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ============================================================================ #
# Imports


def test_read_csv_skips_rows(tmp_path: Path) -> None:
    path = write(tmp_path / "a.csv", "A,B\n1,2\nskip,3\n")
    rows = fileio.read_csv(
        path, lambda r: None if r["A"] == "skip" else [r["B"]]
    )
    assert rows == [["2"]]


def test_google_contacts(tmp_path: Path) -> None:
    path = write(
        tmp_path / "google.csv",
        "Given Name,Family Name,Phone 1 - Value,E-mail 1 - Value,"
        "E-mail 1 - Type\n"
        "Anna,Alder,+1 ::: +2,a@example.org,home\n"
        ",,,,\n"
        "Carl,Cedar,,c@example.org,,extra\n",
    )
    data = fileio.read_google_csv_contacts(path)
    assert values(data) == [
        ["Alder", "Anna", "+1, +2", "a@example.org"],
        ["Cedar", "Carl", "", "c@example.org"],
    ]
    assert data[0][0][1] == STATE_IGNORE


def test_google_contacts_old_format(tmp_path: Path) -> None:
    path = write(tmp_path / "google.csv", "First Name,Last Name\nAnna,Alder\n")
    assert values(fileio.read_google_csv_contacts(path)) == [
        ["Alder", "Anna", "", ""]
    ]


def test_outlook_contacts(tmp_path: Path) -> None:
    path = write(
        tmp_path / "outlook.csv",
        "First Name,Last Name,Mobile Phone,E-mail Address,Notes\n"
        'Anna,Alder,+1,a@example.org,"Home Phone: +2\nE-mail Address: b@x\n'
        'Other: \nRandom: y"\n'
        ",,,,\n"
        "Carl,Cedar,,,,extra\n",
    )
    assert values(fileio.read_outlook_csv_contacts(path)) == [
        ["Alder", "Anna", "+1, +2", "a@example.org, b@x"],
        ["Cedar", "Carl", "", ""],
    ]


def test_vcard_contacts(tmp_path: Path) -> None:
    path = write(
        tmp_path / "a.vcf",
        "BEGIN:VCARD\nVERSION:3.0\nN:Alder;Anna;;;\nFN:Anna Alder\n"
        "TEL;TYPE=CELL:+1\nEMAIL:a@example.org\nEND:VCARD\n"
        "BEGIN:VCARD\nVERSION:3.0\nN:;;;;\nFN:\nEND:VCARD\n",
    )
    assert values(fileio.read_vcard_contacts(path)) == [
        ["Alder", "Anna", "+1", "a@example.org"]
    ]


# ============================================================================ #
# Exports


def test_persons_export(tmp_path: Path) -> None:
    students = factory.make_students()
    students[0].mailto = "a@example.org, b@example.org"
    students[0].groups.update({"Vorsitz LDZ", "Gebet", "Leser", "Vorsitz ÖV"})
    students[2].groups.update({"Bibellesung", "Erstbesuch", "Rückbesuch"})
    students[4].groups.update(
        {"Bibelstudium", "Kurzvortrag", "Assistent", "Saalordner"}
    )
    students[5].groups.update({"Eingangsordner", "Tonregie"})
    path = tmp_path / "persons.csv"
    fileio.write_nwscheduler_csv_persons(path, students)
    rows = {r["LastName"] + r["FirstName"]: r for r in read_rows(path)}
    anton = rows["AlderAnton"]
    assert anton["Privilege"] == "Elder"
    assert anton["Email2"] == "b@example.org"
    assert anton["UseForWeekendChairman"] == "TRUE"
    assert rows["CedarCarl"]["Privilege"] == "MS"
    assert rows["CedarCarl"]["UseForApplyRV"] == "TRUE"
    assert rows["ElmEmil"]["Privilege"] == "UBP"
    assert rows["ElmEmil"]["CLMStudent"] == ""
    assert rows["FirFrida"]["UseForDuty3"] == "TRUE"
    assert rows["BirchBerta"]["Gender"] == "Female"


def test_public_talk_schedule_export(
    tmp_path: Path, proj: project.Project
) -> None:
    path = tmp_path / "talks.csv"
    empty_talk = units.JNode("Talk")
    empty_talk.typ = 3
    weekend = proj.meetings.get2year(2026, meeting_types=[factory.WEEKEND])[0]
    weekend.add_child(empty_talk)
    nodes = proj.meetings.sorted(subnodes=True)
    fileio.write_nwscheduler_csv_public_talk_schedule(path, nodes)
    assert read_rows(path) == [
        {
            "Date": "07/11/2026",
            "Congregation": "Example North",
            "PublicSpeaker": "Gustav Gum",
            "OutlineNumber": "2",
            "OutlineName": "Public talk",
            "Confirmed": "TRUE",
        }
    ]


def test_public_speakers_export(tmp_path: Path, proj: project.Project) -> None:
    weekend = proj.meetings.get2year(2026, meeting_types=[factory.WEEKEND])[0]
    talk = units.JNode("Joy in giving", name=("Alder", "Anton"))
    weekend.add_child(talk)
    weekend.add_child(units.JNode("Unknown talk", name=("Alder", "Anton")))
    weekend.add_child(units.JNode(""))
    nodes = list(weekend)
    path = tmp_path / "speakers.csv"
    fileio.write_nwscheduler_csv_public_speakers(
        path, nodes, proj.students, "Public talks"
    )
    rows = {r["LastName"]: r for r in read_rows(path)}
    assert set(rows) == {"Alder", "Gum"}
    assert rows["Alder"]["PublicTalksCanGive"] == "2"
    assert rows["Alder"]["Privilege"] == "E"
    assert rows["Gum"]["PublicTalksCanGive"] == "2"
    assert rows["Gum"]["Congregation"] == "Example North"


def test_public_speakers_privilege_ms(
    tmp_path: Path, proj: project.Project
) -> None:
    node = units.JNode("Peace", name=("Cedar", "Carl"))
    path = tmp_path / "speakers.csv"
    fileio.write_nwscheduler_csv_public_speakers(
        path, [node], proj.students, "Public talks"
    )
    row = next(r for r in read_rows(path) if r["LastName"] == "Cedar")
    assert row["Privilege"] == "MS"
    assert row["PublicTalksCanGive"] == "3"


def test_public_speakers_first_topic_counts(
    tmp_path: Path, proj: project.Project
) -> None:
    node = units.JNode("Hope for everyone", name=("Cedar", "Carl"))
    path = tmp_path / "speakers.csv"
    fileio.write_nwscheduler_csv_public_speakers(
        path, [node], proj.students, "Public talks"
    )
    row = next(r for r in read_rows(path) if r["LastName"] == "Cedar")
    assert row["PublicTalksCanGive"] == "1"


def test_lmm_schedule_export(tmp_path: Path, proj: project.Project) -> None:
    mnodes = proj.meetings.sorted()[:2]
    first = mnodes[0]
    first.name = ("Alder", "Anton")
    first.children[4].children[0].title = "Versammlungsbibelstudium"
    first.children[4].add_child(
        units.JNode("Versammlungsbibelstudium", name=("Cedar", "Carl"))
    )
    first.children[3].children[1].name = ("Elm", "Emil")
    for pos in range(2, 7):
        first.children[4].add_child(units.JNode(f"L{pos}", name=("x", "y")))
    for pos in range(2, 4):
        first.children[3].add_child(units.JNode(f"A{pos}", name=("x", "y")))
    first.children[2].add_child(units.JNode("Reading", name=("x", "y")))
    path = tmp_path / "lmm.csv"
    fileio.write_nwscheduler_csv_lmm_schedule(path, mnodes)
    rows = read_rows(path)
    types = [r["PartType"] for r in rows]
    assert types[0] == "Chairman"
    assert rows[0]["Assignment"] == "Vorsitzender"
    assert "TreasuresTalk" in types
    assert "SpiritualGems" in types
    assert "BibleReading" in types
    assert "Apply1Assistant" in types
    assert "Apply2Assistant" not in types
    assert "CBS" in types
    assert {"Living2", "Living6", "Apply3", "Apply4"} <= set(types)
    partner = next(r for r in rows if r["PartType"] == "Apply1Assistant")
    assert partner["Person"] == "Dora Dogwood"
    assert partner["Assignment"].startswith("Partner: ")
