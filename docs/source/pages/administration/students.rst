***************
Student manager
***************

The Student Manager provides the capability for managing and organizing all
students acting in a congregation and its meetings. Each student can have
specific attributes, necessary for various functions and operations within the
TMOrganizer.

Student list
============

This list shows all registered students within the opened TMO-Project. It
provides an overview of the given attributes of each student. Buttons above the
list and a context menu help you to import, add, edit and delete students, etc.

Filter
------

With the filter engine you can search for specific students or attributes. The
search reacts instantly when inputting. The rules are the same as for the 
`Toolbar search engine <search_engine>`.

The buttons to the right of the search field allow further filtering.

.. list-table::
   :widths: auto

   * - |sel-columns.svg|
     - Opens a dialog where you can choose specific filter columns.
   * - |global.svg| \| |intern.svg| \| |extern.svg|
     - Does filter the student scope (All|Intern|Extern).
   * - |show-hidden.svg| \| |hide-hidden.svg|
     - Show or hide passive students.

Context menu
------------

Over the context menu (right-mouse-click on a student selection) are diverse
operations available and they are normally self-explanatory. For instance, you
can print a list with the data of the selected students. This might be helpful
for checking the data together with a student. ``Print...`` offers the template
``Students A4`` and your `User templates <own_templates>`. Without a selection,
all listed students are printed.

Symbolism and colours
---------------------

The following symbols and colours are used to provide a better overview and
visualization in the Student manager.

Symbols
^^^^^^^

.. list-table::
   :widths: auto

   * - |student-male.svg|
     - Student male
   * - |student-female.svg|
     - Student female
   * - |student.svg|
     - Student undefined
   * - |student-passive.svg|
     - Student passive
   * - |student-archive.svg|
     - Student archived

Colours
^^^^^^^

.. list-table::
   :widths: auto

   * - Grey
     - Student is passive or archived.
   * - Black
     - Student is complete and appears in the Student list of the Main view.

Details
=======

It shows detailed information according to the currently selected student.

Import
======

With the import utility you can efficiently add or update the address data of
the students. The import works with Google and Outlook Csv-Files (``.csv``) as
well as vCard-files (``.vcf``). These formats are widely used for the address
data exchange.

After the file selection you will see the Import dialog. Here you can choose
exactly, which data you want to import and in which way (import mode, e.g.
new-adding, updating, ...). Modifying is possible, too. A click with the
right-mouse-button on a column header will resize the column to the length of
its longest item. Doing the same at the top left corner will resize all columns.

When pressing the keyboard shortcut ``F5`` previous changes will be reset and
the vCard-files are reloaded.

With the buttons below the spreadsheet you can set the import mode for the
selected data. It is possible to set different import modes for different data
and the confirmed state will be visible by different colours. Column selection,
row selection and multi selection is supported. After finishing the import
marking you can start the import.

The meaning of the discrete import modes and some other details you will find in
the next paragraphs.

Allocate
--------

Allocates the value new if blank. Existing, non-blank values remain unchanged.

Replace
-------

Replaces the old value with the new value - in any case.

Combine
-------

Combines the old value with the new value.

Ignore
------

Ignores the value. It will not allocate, replace or combine.

Field modification
------------------

Modifying of fields is possible. You can edit, complete or delete the values.
After modifying a value it will be visible in blue foreground colour.

What happens at importing?
--------------------------

First, the complete name is checked (family and first name). Complete names that
are marked with the import mode ``Ignore`` will not be imported. But if there is
only one single part of a name in ignoring mode, the remaining part will be
checked to the existing names and according to its import mode. Within the
columns ``Name`` and ``First name`` `wildcards` are allowed (``*`` and ``?``).

Second, after the name checking, all values are imported according to its import
mode. To names that don't exist in the Student list, you will asked for an
explicit affirmation, whether you want to import it or not.

Edit students
=============

With the Student-Edit-Dialog you can edit students right away. It opens with a
double-mouse-click on the object or over the corresponding context menu
operation. It is possible to edit several students at once. Doing so, unequal
entries become obvious with the marker ``...`` and a different background colour.

You will find more information in the following paragraphs.

Student
-------

Name and gender are obligatory. Otherwise an allocation to an assignment is
impossible. All other values are optionally.

Phone number and Email
^^^^^^^^^^^^^^^^^^^^^^

These fields can contain more than one value, e.g. two email addresses. Multiple
values have to be separated with a comma. In the case of email addresses a
`/pages/configuration/mailing` will be sent to all
addresses.

Abbreviation of the first name
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Here you can enter an abbreviation of the first name. If it already exist for
the same family name the foreground colour changes from black to red. In this
case you would have two equal abbreviated names (family name + abbreviation). It
is recommended to avoid this.

The abbreviation might also be generated automatically using the button to the
right of the input field or over the context menu. The automatic allocation,
chooses the not yet allocated, shortest possible abbreviation of the name. Of
course, you can adapt it manually afterwards.

Abbreviations are helpful at printing if you want to save space. After you set
abbreviations for names, they will be chosen in the original 
`Print templates <default_templ>` by default.

Comment
^^^^^^^

Additionally notes to the student.

Groups
------

With groups you can categorize students. This can be very helpful at later
allocating of assignments. In the Student List of the 
`/pages/elements/mainview` you can filter to these groups.

The most important groups already exist by default. You can add several other
groups manually. Open the `properties` and
see the tab ``Categories``. There it is possible to edit or delete groups.

For each student, you can select the corresponding groups individually. The
number of groups a student can belong to is unlimited. Be aware, categorizing
into groups should make the process easier not more complicate. Too many
groups as well as contradictory correlations make little sense.

Allocation
----------

Student mode
^^^^^^^^^^^^

Allows you to control the activity state and the allocation priority. If a
student is currently not active and does not want to be allocated for an
indefinite period, it can be marked as ``Passive``. Correspondingly it will be
distinguished in the Student list and you can show or hide it.

If you set a student to the mode ``Archived`` it will no longer appear in any
selection list and you cannot allocate this student.

The allocation priority affects the allocation order in the Student List of the
`/pages/elements/mainview`, in particular within the column ``Next allocation``.
The priority ranges from ``-300%`` (least often) to ``+300%`` (most often). For
instance, ``+100%`` shortens the allocation cycle to about half of the standard,
less if there are many students.

Allocation note
^^^^^^^^^^^^^^^

If an allocation note has been attached to a student, it will be shown during
the allocation process. It could be any important information that should be
visible at allocating. See also the explanations to the
`allocation process <alloc_process>`. 
