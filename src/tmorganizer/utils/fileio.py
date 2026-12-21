"""Functionality to import/export specific files."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import TYPE_CHECKING

import ablib.vcard

from tmorganizer import conf
from tmorganizer.ui.dialogs.studentimportdlg import STATE_IGNORE, StudentImpData

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from tmorganizer.core.sets import Students
    from tmorganizer.core.units import MNode, Node, NodeIndex, Student

# ============================================================================ #
# Import


def read_csv(
    path: str | Path, row_visitor: Callable[[dict[str, str]], list[str] | None]
) -> list[list[str]]:
    """Return the processed rows of a csv file as a two-dimensional list.

    ``row_visitor`` takes a row and returns its processed cells, or `None` to
    skip the row.
    """
    rows = []
    with Path(path).open(newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile, delimiter=",", restval="")
        for row in reader:
            cells = row_visitor(row)
            if cells is not None:
                rows.append(cells)
    return rows


def read_google_csv_contacts(*paths: str | Path) -> list[StudentImpData]:
    """Read and return student data from from Google Csv-contact files."""

    def row_visitor(row: dict[str, str]) -> list[str] | None:
        phoneno = []
        email = []
        for key, value in row.items():
            if key is None:
                # Ignore cells not matching the fields of first row.
                continue
            value = value.strip()
            if not value or not key.endswith("Value"):
                continue
            if key.startswith("Phone"):
                # Values may exist separated by ' ::: '
                phoneno.extend(value.split(" ::: "))
            elif key.startswith("E-mail"):
                # Values may exist separated by ' ::: '
                email.extend(value.split(" ::: "))

        if "Family Name" in row and "Given Name" in row:
            familyname = row.get("Family Name", "")
            firstname = row.get("Given Name", "")
        else:
            familyname = row.get("Last Name", "")
            firstname = row.get("First Name", "")
        cells = [familyname, firstname, ", ".join(phoneno), ", ".join(email)]
        if not (cells[0] or cells[1]):
            # Ignore empty students.
            return
        return cells

    studentdata = []
    for path in paths:
        for cells in read_csv(path, row_visitor):
            studentdata.append(StudentImpData((c, STATE_IGNORE) for c in cells))

    return studentdata


def read_outlook_csv_contacts(*paths: str | Path) -> list[StudentImpData]:
    """Read and return student data from from Outlook Csv-contact files."""

    def row_visitor(row: dict[str, str]) -> list[str] | None:
        phoneno = []
        email = []
        for key, value in row.items():
            if key is None:
                # Ignore cells not matching the fields of first row.
                continue
            value = value.strip()
            if not value:
                continue
            if key.endswith("Phone"):
                phoneno.append(value)
            elif key == "Notes":
                # Sometimes phone numbers and email addresses are stored within
                # the 'Notes' field.
                for line in value.splitlines():
                    k, _s, v = line.partition(":")
                    v = v.strip()
                    if not v:
                        continue
                    elif "Phone" in k:
                        phoneno.append(v)
                    elif "E-mail Address" in k:
                        email.append(v)
            elif key.startswith("E-mail"):
                email.append(value)

        familyname = row.get("Last Name", "")
        firstname = row.get("First Name", "")
        cells = [familyname, firstname, ", ".join(phoneno), ", ".join(email)]
        if not (cells[0] or cells[1]):
            # Ignore empty students.
            return
        return cells

    studentdata = []
    for path in paths:
        for cells in read_csv(path, row_visitor):
            studentdata.append(StudentImpData((c, STATE_IGNORE) for c in cells))

    return studentdata


def read_vcard_contacts(*paths: str | Path) -> list[StudentImpData]:
    """Read and return student data from from vCard-contact files."""
    studentdata = []
    vcardreader = ablib.vcard.LimitedVcardReader()
    vcardreader.read_vcard_files(paths)
    for vcard in vcardreader.get_vcards():
        cells = [
            vcard.get_name()[0],
            vcard.get_name()[1],
            vcard.get_phone_str(sep=", "),
            vcard.get_email_str(sep=", "),
        ]
        if not (cells[0] or cells[1]):
            # Ignore empty students.
            continue
        studentdata.append(StudentImpData((c, STATE_IGNORE) for c in cells))

    return studentdata


# ============================================================================ #
# Export


def write_nwscheduler_csv_persons(
    path: Path, students: Iterable[Student]
) -> None:
    """Write ``students`` to a csv-file for importing in NwScheduler."""
    # We only set field, that we are really use here.
    fieldnames = [
        "FirstName",
        "LastName",
        "Email",
        "Email2",
        "PhoneHome",
        "Gender",
        "CustomInformation",
        "Notes",
        "Privilege",
        "CLMStudent",
        "UseForChairman",
        "UseForAuxiliaryCounselor",
        "UseForPrayers",
        "UseForTreasuresTalk",
        "UseForTreasuresGems",
        "UseForTreasuresBR",
        "UseForApplyIC",
        "UseForApplyRV",
        "UseForApplyBS",
        "UseForApplyExplaining",
        "UseForApplyStudentTalk",
        "UseForApplyAssistant",
        "UseForLivingParts",
        "UseForCBS",
        "UseForCBSReader",
        "UseForWeekendChairman",
        "UseForWatchtowerReader",
        "UseForCustomPublicTalksLocal1",
        "UseForCustomPublicTalksLocal2",
        "UseForConductFSGroups",
        "UseForFSPrayers",
        "UseForDuty1",
        "UseForDuty2",
        "UseForDuty3",
    ]

    def get_row(student: Student) -> dict[str, str]:
        """Return data row for a specific student."""
        row = {}
        row["FirstName"] = student.name[1]
        row["LastName"] = student.name[0]
        mailto_addresses = list(map(str.strip, student.mailto.split(",")))
        row["Email"] = mailto_addresses[0]
        row["Email2"] = ", ".join(mailto_addresses[1:])
        row["PhoneHome"] = student.phone_no
        row["Gender"] = "Male" if student.male else "Female"
        row["CustomInformation"] = student.comment
        row["Notes"] = student.amsg
        #
        if student.mode == 1:
            row["CLMStudent"] = "TRUE"
        if 1 in student.groups:
            row["Privilege"] = "Elder"
            row["UseForTreasuresTalk"] = "TRUE"
            row["UseForTreasuresGems"] = "TRUE"
            row["UseForLivingParts"] = "TRUE"
            row["UseForCBS"] = "TRUE"
            row["UseForConductFSGroups"] = "TRUE"
        elif 2 in student.groups:
            row["Privilege"] = "MS"
            row["UseForTreasuresTalk"] = "TRUE"
            row["UseForTreasuresGems"] = "TRUE"
            row["UseForLivingParts"] = "TRUE"
            row["UseForConductFSGroups"] = "TRUE"
        elif 5 in student.groups or 6 in student.groups:
            row["Privilege"] = "UBP"
        #
        sgroups_str = student.get_groups_str_list()
        if "Vorsitz LDZ" in sgroups_str:
            row["UseForChairman"] = "TRUE"
            row["UseForAuxiliaryCounselor"] = "TRUE"
        if "Gebet" in sgroups_str:
            row["UseForPrayers"] = "TRUE"
            row["UseForFSPrayers"] = "TRUE"
            row["UseForCustomPublicTalksLocal1"] = "TRUE"
            row["UseForCustomPublicTalksLocal2"] = "TRUE"
        if "Leser" in sgroups_str:
            row["UseForCBSReader"] = "TRUE"
            row["UseForWatchtowerReader"] = "TRUE"
        if "Vorsitz ÖV" in sgroups_str:
            row["UseForWeekendChairman"] = "TRUE"
        if "Bibellesung" in sgroups_str:
            row["UseForTreasuresBR"] = "TRUE"
        if "Erstbesuch" in sgroups_str:
            row["UseForApplyIC"] = "TRUE"
            row["UseForApplyExplaining"] = "TRUE"
        if "Rückbesuch" in sgroups_str:
            row["UseForApplyRV"] = "TRUE"
            row["UseForApplyExplaining"] = "TRUE"
        if "Bibelstudium" in sgroups_str:
            row["UseForApplyBS"] = "TRUE"
            row["UseForApplyExplaining"] = "TRUE"
        if "Kurzvortrag" in sgroups_str:
            row["UseForApplyStudentTalk"] = "TRUE"
        if "Assistent" in sgroups_str:
            row["UseForApplyAssistant"] = "TRUE"
        if "Saalordner" in sgroups_str:
            row["UseForDuty1"] = "TRUE"
        if "Eingangsordner" in sgroups_str:
            row["UseForDuty2"] = "TRUE"
        if "Tonregie" in sgroups_str:
            row["UseForDuty3"] = "TRUE"
        return row

    # Write csv-file.
    with Path(path).open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for student in students:
            writer.writerow(get_row(student))


def write_nwscheduler_csv_public_talk_schedule(
    path: Path, nodes: Iterable[Node]
) -> None:
    """Write ``nodes`` to a csv-file for importing in NwScheduler."""
    # We only set field, that we are really use here.
    fieldnames = [
        "Date",
        "Congregation",
        "PublicSpeaker",
        "OutlineNumber",
        "OutlineName",
        "Confirmed",
    ]

    def get_row(node: Node) -> dict[str, str]:
        """Return data row for a specific node."""
        row = {}
        if node.typ != 3 or node.is_empty():
            return row

        student = node.get_student()
        row["Date"] = node.get_dt().strftime("%d/%m/%Y")
        row["Congregation"] = student.congregation or "UNDEFINIERT"
        row["PublicSpeaker"] = f"{node.name[1]} {node.name[0]}"
        row["OutlineNumber"] = str(node.title_id or "")
        row["OutlineName"] = node.title
        row["Confirmed"] = "TRUE"
        return row

    # Write csv-file.
    with Path(path).open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for node in nodes:
            if node.get_mtyp() == 1:
                # Skip all meetings that are of type LMM
                continue
            row = get_row(node)
            if not row:
                continue
            writer.writerow(row)


def write_nwscheduler_csv_public_speakers(
    path: Path, nodes: Iterable[Node], students: Students, category: str
) -> None:
    """Write the speakers to a csv-file for importing in NwScheduler."""
    # We only set field, that we are really use here.
    fieldnames = [
        "Congregation",
        "FirstName",
        "LastName",
        "Privilege",
        "PhoneHome",
        "Email",
        "PublicTalksCanGive",
        "PublicNotes",
    ]

    # Collect public talks by student.
    talks_by_student = {}
    topics = conf.get_active_project().properties["topics"].get(category, [])
    # Topic ids count from 1, as in the topic catalog; 0 means none
    topics_map = {topic: idn for idn, topic in enumerate(topics, 1)}
    for node in nodes:
        if not node.title or node.is_empty():
            continue
        student = node.get_student()
        title_id = node.title_id or topics_map.get(node.title)
        if title_id:
            title_ids = talks_by_student.setdefault(student, [])
            if title_id not in title_ids:
                title_ids.append(title_id)

    def get_row(student: Student) -> dict[str, str]:
        """Return data row for a specific student."""
        row = {}
        row["Congregation"] = student.congregation or "UNDEFINIERT"
        row["FirstName"] = student.name[1]
        row["LastName"] = student.name[0]
        row["PhoneHome"] = student.phone_no
        row["Email"] = student.mailto
        talks = map(str, talks_by_student.get(student, []))
        row["PublicTalksCanGive"] = ",".join(talks)
        row["PublicNotes"] = ""

        if 1 in student.groups:
            row["Privilege"] = "E"
        elif 2 in student.groups:
            row["Privilege"] = "MS"
        return row

    # Write csv-file.
    with Path(path).open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for student in students:
            if not student.male:
                continue
            row = get_row(student)
            if student.extern or row["PublicTalksCanGive"]:
                writer.writerow(row)


def write_nwscheduler_csv_lmm_schedule(
    path: Path, mnodes: Iterable[MNode]
) -> None:
    """Write ``mnodes`` to a csv-file for importing in NwScheduler."""
    # We only set field, that we are really use here.
    fieldnames = [
        "Date",
        "Person",
        "PartType",
        "Assignment",
        "School",
    ]

    def get_rows(nindex: NodeIndex, node: Node) -> list[dict[str, str]]:
        """Return data rows for a specific node."""
        rows = []
        if node.is_empty():
            return rows

        # Detect part types for the node.
        part_types = []
        if nindex == ():
            part_types = ["Chairman"]
        elif nindex == (2, 0):
            part_types = ["TreasuresTalk"]
        elif nindex == (2, 1):
            part_types = ["SpiritualGems"]
        elif nindex == (2, 2):
            part_types = ["BibleReading"]
        #
        elif nindex == (3, 0):
            part_types = ["Apply1", "Apply1Assistant"]
        elif nindex == (3, 1):
            part_types = ["Apply2", "Apply2Assistant"]
        elif nindex == (3, 2):
            part_types = ["Apply3", "Apply3Assistant"]
        elif nindex == (3, 3):
            part_types = ["Apply4", "Apply4Assistant"]
        #
        elif nindex == (4, 1):
            part_types = ["Living1"]
        elif nindex == (4, 2):
            part_types = ["Living2"]
        elif nindex == (4, 3):
            part_types = ["Living3"]
        elif nindex == (4, 4):
            part_types = ["Living4"]
        elif nindex == (4, 5):
            part_types = ["Living5"]
        elif nindex == (4, 6):
            part_types = ["Living6"]

        for part_type in part_types:
            if part_type.endswith("Assistant"):
                if node.assistants:
                    name = next(iter(node.assistants))
                    person = f"{name[1]} {name[0]}"
                else:
                    continue
                assignment = f"Partner: {node.title}"
            else:
                person = f"{node.name[1]} {node.name[0]}"
                assignment = node.title
                if part_type.startswith("Living"):
                    if "Versammlungsbibelstudium" in assignment:
                        part_type = "CBS"
                elif part_type.startswith("Chairman"):
                    assignment = "Vorsitzender"

            row = {}
            row["Date"] = node.get_dt().strftime("%d/%m/%Y")
            row["Person"] = person
            row["PartType"] = part_type
            row["Assignment"] = assignment
            row["School"] = "1"
            rows.append(row)
        return rows

    # Write csv-file.
    with Path(path).open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for mnode in mnodes:
            if mnode.get_mtyp() != 1:
                # Skip all meetings that are not of type LMM
                continue

            for nindex, node in mnode.iter_all2(include_self=True):
                rows = get_rows(nindex, node)
                if not rows:
                    continue
                for row in rows:
                    writer.writerow(row)
