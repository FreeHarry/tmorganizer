*******
Menubar
*******

The Menubar offers a fast and clearly arranged access to many important
functions of the TMOrganizer.

File
====

New
---

Opens a new project. An already opened project will be closed during this
process - including a user query for potential changes.

Open
----

Opens an already existing project from a data storage device with a
file-open-dialog.

Close
-----

Closes the current project and asks to save changes - if there are any.

Save
----

Saves the opened project and its changes to its current data storage device
path. The file extension (``.tmo``) is added automatically.

Save as
-------

Allows to save the opened project on a specific data storage device path. It
shows a file-save-dialog, and you can give it a new name and path. The file
extension (``.tmo``) is added automatically.

.. _print_dlg:

Print
-----

Prints the selected objects. For the representation 
`Print templates </pages/configuration/printing>` are used, which you can
choose in the opening Print dialog.

.. list-table::
   :widths: 15 85

   * - Print
     - Opens the Print dialog for selecting a print template. Here you can
       select the print template and it is possible to define a specific output
       path (right mouse click on the template). With the filter line you can
       determine, whether whole meetings or only single nodes (in accordance
       with the selection) to be printed with the chosen Print template. It is
       also supported to narrow down the printed assignment types. After it the
       printing starts.
   * - Print range
     - Allows to limit the print range by selecting a start and end date. If you
       haven't selected any object yet, this option will automatically be
       executed. Afterwards the same happens as in option 1.

Project info
------------

Shows a detailed summary about the current project and its contents.

.. _properties:

Project properties
------------------

Opens the Project properties. Here you can view and edit the global project
information. The data or information is stored together with the current opened
project.

General
^^^^^^^

Set general information about the current TMO-Project.

Categories
^^^^^^^^^^

This tab contains the student groups, assignment types and assistant types (for
a brief description see below). Some defaults exist already; identifiable by the
defaults-marker. You can't remove or edit them, but you have the possibility to
create your own. When you edit or remove some of its self-created groups or
types all corresponding data is updated as well.

By removing the check mark you can switch off a group or type if you don't
want to use it currently. The group or type will be hidden in all
corresponding dialogs and windows. Of course you can switch it on at any time.

Student groups
""""""""""""""

Defines the groups you can allocate to a student in the
`/pages/administration/students`. This will make the allocation process later on
easier, because you can filter groups in the student list of the
`/pages/elements/mainview`.

Assignment types
""""""""""""""""

Defines the types you can set when allocating assignments. It makes it possible
to categorize the assignments. It is convenient for many operations later in the
process, e.g. filtering within the Student list of the
`/pages/elements/mainview` or when printing.

Assistant types
"""""""""""""""

Defines the types you can set for an assistant. It is also possible to filter
for it in the Student list of the `/pages/elements/mainview`.

Studies
^^^^^^^

Here you can record the titles/themes of the single studies in dependency to its
source. Define one study per line. These will be used later in the program or at
printing. If you let all empty it will be operated just with the numbers of the
studies.

Tip: Copy/Paste the studies from the browser to the TMOrganizer. Go to the
appropriate publication in the Watchtower-Online-Library and open its contents.
Mark all lines which including studies and copy them. Back in the TMOrganizer,
paste all. Afterwards click on the button ``Tidy up and trim pasted studies``
and everything unnecessary is eliminated.

Topics
^^^^^^

This allows you to build a topic catalogue. You can define default topics by
categories, which will be available later on when you create or edit
assignments.

Topic categories can be added, renamed or deleted - just as you need them. After
adding a category, define one topic per line in the text field below.

The button ``Tidy up and trim pasted topics`` can be used to eliminated bad
formatting after pasting something from the clipboard. It will remove empty
lines, leading numbers and blanks before and after a topic.

Notes
^^^^^

Additionally notes for the current TMO-Project. Set the check mark in the option
below the text field if you want to see your notes when opening this project.

Exit
----

Exits and closes the program completely. If you have any unsaved changes you
will be asked to save before closing.

.. _meetings:

Meetings
========

Blockers
--------

Opens the `/pages/administration/blockers`.

Models
------

Opens the Meeting model manager, with it you can manage already saved meeting
templates of the `meeting_tree`.

A new template creates a meeting type of the same name. If you rename the
template, the type is renamed in all meetings and blockers as well. A copy keeps
the meeting type of its original. If you delete the last template of a type, its
meetings lose the type and its blockers are deleted.

You can share meeting templates as files: ``Export`` saves each selected one to
its own file, without names of students and comments. ``Import`` adds templates
from files or a supplied one: Duty Roster, Memorial or Weekend Meeting.

Supplied templates are added in the language of the app; those from files
usually keep the language of their author. To translate one, rename it and edit
its nodes.

To share a template in several languages, open its file in a text editor and add
``translations`` before ``parts``:

.. code-block:: json

   {
     "format": "tmorganizer-meeting-model",
     "version": 1,
     "name": "Duty Roster",
     "translations": {
       "Duty Roster": {"de": "Dienstplan", "tr": "Görev çizelgesi"},
       "Service": {"tr": "Hizmet"}
     },
     "parts": [
       {"title": "Audio", "assignment_type": "Service"},
       {"title": "Video", "assignment_type": "Service"}
     ]
   }

- Each text of the file is listed once, exactly as it is written there. Its
  translations apply wherever it occurs as name, title, scheme or type.
- The languages are ``en``, ``de``, ``pt_PT`` and ``tr``.
- ``Import`` uses the language of the app. A text without a translation stays as
  it is.

To modify a meeting template, double-click it. In its own tree you can edit,
add, move, duplicate and delete the nodes with the buttons or, as in the
`meeting_tree`, with the context menu and the `shortcuts`. The changes are saved
with ``Ok``.

Add new meetings
----------------

Facilitates the adding of new meetings based on meeting templates. It opens the
Meeting generator where you can define exactly (with the criteria ``Start``,
``Pattern`` and ``End``), when and how often the new meetings should be added to
the `meeting_tree`.

Meeting templates do offer a fast and efficient possibility to create new,
user-defined meetings.

Import LM-Meetings from .epub
-----------------------------

Enables the import of Live-And-Ministry-Meetings from epub-files at
`jw.org <https://www.jw.org>`_. The epub-files are analyzed with the
TMOrganizer meeting parser. It will extract and transform all relevant
information like date, title, theme, source, study ... and import it into the
current TMO-Project.

Auto detect language
^^^^^^^^^^^^^^^^^^^^

Tries to detect the language from the epub-files itself. If a parser exists for
the detected language the meetings are imported into the current TMO-Project.

Languages
^^^^^^^^^

All available and implemented parser languages will be listed in a submenu. If
you encounter a problem with the auto-detect option above, you can also try to
restart the import of an epub-file with the pre-specified language import from
this menu.

Would you like to import an epub-file and its language, isn't currently
supported in the TMOrganizer, please feel free to contact me, the author. I will
do my best to add an appropriate parser and implement your desired language.

Import process
^^^^^^^^^^^^^^

After the language selection, a file-open-dialog is shown. Select the desired
epub-files. Afterwards you will see the Meeting Import dialog. Here you have to
check - and potentially adapt - the following important options: Week day, time
and the lengths for song/prayer and counsel. Only the selected objects are
imported. Be aware of the import status before you start importing (see below).

During the import the parser will try to determine the best fitting type for
each assignment. It is based on the specific language of the epub file, the
assignment position inside the node structure and the assignment content.

When finishing the import the meetings appear in the Meeting tree of the
`/pages/elements/mainview`.

The following import status are possible:

.. list-table::
   :widths: auto

   * - New
     - The meeting is new and doesn't exist in the current project.
   * - Existing
     - The meeting exists already. When importing, then title, scheme and length
       are updated.
   * - Existing, unequal
     - The meeting exists already, but has a different node structure. In this
       case the import isn't permitted.

If you encounter any problems at importing, please feel free to send me, the
author, an email that explains the problem. Describe the error and the causal
chain (e.g. the chosen language, the epub-file, etc.) as best as you can. That
will help me to eliminate the error.

Assignments
===========

Manage
------

Opens the `/pages/administration/assignments`.

Topic catalogue
---------------

This will open the Topic catalogue, which shows how often each default topic was
already allocated in the past (determined by the title and title-id). The
allocations can be restricted by meeting context and topic category. The search
field filters the topics.

For managing the default topics please see the `properties`.

Students
========

Manage
------

Opens the `/pages/administration/students`.

Absences
--------

Opens the `/pages/administration/absences`.

Import from other project
-------------------------

Shows a file-open-dialog for selecting another project. The students from this
project will be imported. During the import a user query is shown, whether the
process should be started or not. Existing students are overwritten after an
affirmation.

View
====

Layout 1-7
----------

Switch between different layouts for the `/pages/elements/mainview`. The
Meeting tree, the Student list and the Assignments/Details will be arranged
accordingly to each other.

Layout free configurable
------------------------

Allows to make the layout free configurable. You can move the single
views/panels by clicking left mouse key on the caption.

Show details
------------

Shows an additional window in the `/pages/elements/mainview`, containing
details to the current selection from one of the current active views. For
instance, if you select an object within the Meeting tree, the details to
exactly this selection will be shown. The same will happen for a selection in
one of the other views of the Main view.

Show grid style
---------------

Shows the Meeting tree and all other list controls with grid styling (horizontal
and vertical lines between rows and columns).

Show zebra style
----------------

Shows the rows within the Meeting tree and all other list controls in a zebra
like styling. That is an alternating colour between white and light grey. The
advantage can be a better visualization.

Extras
======

Settings
--------

Opens the TMOrganizer `/pages/configuration/settings`.

Export NWScheduler Csv-files
----------------------------

Exports the project into a folder of your choice, as Csv-files for the import in
`NW Scheduler
<https://nwscheduler.com/how-to/getting-started/import-from-csv>`_: all intern
students, the schedule of the public talks, the public speakers of each topic
category and the schedule of the Live-And-Ministry-Meetings.

Info
====

Help
----

Opens the user manual of your version in the webbrowser. It also works offline.

Changelog
---------

Shows the complete changelog of TMOrganizer in the webbrowser.

.. _user_dir:

User directory
--------------

Opens the user directory of the TMOrganizer in the file manager of the operating
system. Into this directory the user-specific files are saved, e.g. the
`/pages/configuration/settings` and self-made
`Print templates </pages/configuration/printing>`.

Application directory
---------------------

Opens the application directory of the TMOrganizer in the file manager of the
operating system. Do not change anything here. It is just for informational
purpose.

Homepage
--------

Opens the Homepage of the TMOrganizer in the current browser of the operating
system. It contains the manual of the newest version.

.. _check_updates:

Check for updates
-----------------

Checks on GitHub for a new version of the TMOrganizer. It can be downloaded as
described in `/pages/download`. It is recommended to always work with the newest
version.

For MS-Windows there is also an Auto-update function integrated, which
simplifies the update process.

Jw.org
------

Opens the website `jw.org <https://www.jw.org>`_ in the current browser of the
operating system.

About TMOrganizer
-----------------

Shows the current version number, the author, the licence and some other
important information about the TMOrganizer.
