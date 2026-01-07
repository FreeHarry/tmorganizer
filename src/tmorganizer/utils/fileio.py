# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Functionality to import/export specific files.
"""

import csv

import ablib.vcard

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
