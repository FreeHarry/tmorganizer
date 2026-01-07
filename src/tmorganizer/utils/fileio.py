# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Functionality to import/export specific files.
"""

import csv

import ablib.vcard

from tmorganizer import conf
from tmorganizer.ui.dialogs.studentimportdlg import COLOR_IGNORE, StudentImpData

# ============================================================================ #


def read_csv(path, row_visitor):
    """Read the given `` csv-file``. The ``row_visitor`` is a function taking a
    single row and returning a list of processed cells. Rows can be skipped when
    returning `None` within the function.

    Return a two-dimensional list of processed rows.
    """
    rows = []
    with open(path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile, delimiter=",", restval="")
        for row in reader:
            cells = row_visitor(row)
            if cells is not None:
                rows.append(cells)
    return rows


def read_google_csv_contacts(*paths):
    """Read and return student data from from Google Csv-contact files."""

    def row_visitor(row):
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
            studentdata.append(StudentImpData((c, COLOR_IGNORE) for c in cells))

    return studentdata


def read_outlook_csv_contacts(*paths):
    """Read and return student data from from Outlook Csv-contact files."""

    def row_visitor(row):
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
                    k, s, v = line.partition(":")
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
            studentdata.append(StudentImpData((c, COLOR_IGNORE) for c in cells))

    return studentdata


def read_vcard_contacts(*paths):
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
        studentdata.append(StudentImpData((c, COLOR_IGNORE) for c in cells))

    return studentdata


# ============================================================================ #


def write_nwscheduler_csv_persons(path, students):
    """Write the data of the given ``students`` to a csv-file on ``path``, ready
    to import in NwScheduler.
    """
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

    def get_data(student):
        """Return data row for a specific student."""
        data = {}
        data["FirstName"] = student.name[1]
        data["LastName"] = student.name[0]
        mailto_addresses = student.mailto.split(",", 1)
        data["Email"] = mailto_addresses[0]
        if len(mailto_addresses) > 1:
            data["Email2"] = mailto_addresses[1]
        data["PhoneHome"] = student.phone_no
        data["Gender"] = "Male" if student.male else "Female"
        data["CustomInformation"] = student.comment
        data["Notes"] = student.amsg
        #
        if student.mode == 1:
            data["CLMStudent"] = "TRUE"
        if 1 in student.groups:
            data["Privilege"] = "Elder"
            data["UseForTreasuresTalk"] = "TRUE"
            data["UseForTreasuresGems"] = "TRUE"
            data["UseForLivingParts"] = "TRUE"
            data["UseForCBS"] = "TRUE"
            data["UseForConductFSGroups"] = "TRUE"
        elif 2 in student.groups:
            data["Privilege"] = "MS"
            data["UseForTreasuresTalk"] = "TRUE"
            data["UseForTreasuresGems"] = "TRUE"
            data["UseForLivingParts"] = "TRUE"
            data["UseForConductFSGroups"] = "TRUE"
        elif 5 in student.groups or 6 in student.groups:
            data["Privilege"] = "UBP"
        #
        sgroups_str = student.get_groups_str_list()
        if "Vorsitz LDZ" in sgroups_str:
            data["UseForChairman"] = "TRUE"
            data["UseForAuxiliaryCounselor"] = "TRUE"
        if "Gebet" in sgroups_str:
            data["UseForPrayers"] = "TRUE"
            data["UseForFSPrayers"] = "TRUE"
            data["UseForCustomPublicTalksLocal1"] = "TRUE"
            data["UseForCustomPublicTalksLocal2"] = "TRUE"
        if "Leser" in sgroups_str:
            data["UseForCBSReader"] = "TRUE"
            data["UseForWatchtowerReader"] = "TRUE"
        if "Vorsitz ÖV" in sgroups_str:
            data["UseForWeekendChairman"] = "TRUE"
        if "Bibellesung" in sgroups_str:
            data["UseForTreasuresBR"] = "TRUE"
        if "Erstbesuch" in sgroups_str:
            data["UseForApplyIC"] = "TRUE"
            data["UseForApplyExplaining"] = "TRUE"
        if "Rückbesuch" in sgroups_str:
            data["UseForApplyRV"] = "TRUE"
            data["UseForApplyExplaining"] = "TRUE"
        if "Bibelstudium" in sgroups_str:
            data["UseForApplyBS"] = "TRUE"
            data["UseForApplyExplaining"] = "TRUE"
        if "Kurzvortrag" in sgroups_str:
            data["UseForApplyStudentTalk"] = "TRUE"
        if "Assistent" in sgroups_str:
            data["UseForApplyAssistant"] = "TRUE"
        if "Saalordner" in sgroups_str:
            data["UseForDuty1"] = "TRUE"
        if "Eingangsordner" in sgroups_str:
            data["UseForDuty2"] = "TRUE"
        if "Tonregie" in sgroups_str:
            data["UseForDuty3"] = "TRUE"
        return data

    # Write csv-file.
    with open(path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for student in students:
            writer.writerow(get_data(student))


def write_nwscheduler_csv_public_talk_schedule(path, nodes):
    """Write the data of the given ``nodes`` to a csv-file on ``path``, ready
    to import in NwScheduler.
    """
    # We only set field, that we are really use here.
    fieldnames = [
        "Date",
        "Congregation",
        "PublicSpeaker",
        "OutlineNumber",
        "OutlineName",
        "Confirmed",
    ]

    def get_data(node):
        """Return data row for a specific node."""
        data = {}
        if node.typ != 3 or node.is_empty():
            return data

        student = node.get_student()
        data["Date"] = node.get_dt().strftime("%d/%m/%Y")
        data["Congregation"] = student.congregation or "UNDEFINIERT"
        data["PublicSpeaker"] = "{} {}".format(node.name[1], node.name[0])
        data["OutlineNumber"] = str(node.title_id or "")
        data["OutlineName"] = node.title
        data["Confirmed"] = "TRUE"
        return data

    # Write csv-file.
    with open(path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for node in nodes:
            data = get_data(node)
            if not data:
                continue
            writer.writerow(data)


def write_nwscheduler_csv_public_speakers(path, nodes, students, category):
    """Write the data of the given ``*args`` to a csv-file on ``path``, ready
    to import in NwScheduler.
    """
    # We only set field, that we are really use here.
    fieldnames = [
        "Congregation",
        "FirstName",
        "LastName",
        "Privilege",
        "PhoneHome",
        "Email",
        "PublicTalksCanGive",
    ]

    # Collect public talks by student.
    talks_by_student = {}
    topics = conf.p.properties["topics"].get(category, [])
    topics_map = dict((topic, idn) for idn, topic in enumerate(topics))
    for node in nodes:
        if not node.title or node.is_empty():
            continue
        student = node.get_student()
        if node.title_id:
            title_id = node.title_id
        else:
            title_id = topics_map.get(node.title)
        if title_id:
            title_ids = talks_by_student.setdefault(student, [])
            if title_id not in title_ids:
                title_ids.append(title_id)

    def get_data(student):
        """Return data row for a specific student."""
        data = {}
        data["Congregation"] = student.congregation or "UNDEFINIERT"
        data["FirstName"] = student.name[1]
        data["LastName"] = student.name[0]
        data["PhoneHome"] = student.phone_no
        data["Email"] = student.mailto
        talks = map(str, talks_by_student.get(student, []))
        data["PublicTalksCanGive"] = ",".join(talks)

        if 1 in student.groups:
            data["Privilege"] = "Elder"
        elif 2 in student.groups:
            data["Privilege"] = "MS"
        return data

    # Write csv-file.
    with open(path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for student in students:
            if not student.male:
                continue
            data = get_data(student)
            if student.extern or data["PublicTalksCanGive"]:
                writer.writerow(data)
