*******
Toolbar
*******

The Toolbar opens a direct access to some important tools and tasks of
TMOrganizer. It offers also a convenient search engine for finding objects
quickly within the Meeting tree of the `/pages/elements/mainview`.

New
===

Opens a new project. An already opened project will be closed during this
process - including a user query for potential changes.

Open
====

Opens an already existing project from a data storage device with a
file-open-dialog.

Save
====

Saves the opened project and its changes to its current data storage device
path. The file extension (``.tmo``) is added automatically.

Close
=====

Closes the current project and asks to save changes - if there are any.

Print
=====

Prints the selected objects. For the representation
`Print templates </pages/configuration/printing>` are used, which you can 
choose in the opening Print dialog. For a detailed description go to the
paragraph `print_dlg`.

Project info
============

Shows a detailed summary about the current project and its contents.

Project properties
==================

Opens the Project properties, where you can view and edit the global project
information. These data are stored together with the current opened project. For
a detailed description go to the paragraph `properties`.

Settings
========

Opens the TMOrganizer `/pages/configuration/settings`.

Show details
============

Shows an additional window on the `/pages/elements/mainview`, containing
details to the current selection from one of the current active views. For
instance, if you select an object within the Meeting tree, the details to exact
this selection will be shown. Respective the same happens for a selection in one
of the other views of the Main view.

Send pending notifications
==========================

Opens a dialog for sending current pending notifications. With it you can select
the students you want to notify and send them an email-notification about their
assignments. The notifications are only sent to the selected students.

For a detailed description see page `/pages/configuration/mailing`.

Fold/unfold tree
================

According to its current state the nodes in the Meeting tree enfold or unfold in
the following cycle:

-  Fold the tree completely.
-  Unfold the tree completely.
-  Unfold the tree according to the options on tab ``Display`` in the
   `/pages/configuration/settings`.

Select the current week
=======================

Jump to the nearest meeting within the current week in the activated year.

Further options are:

.. list-table::
   :widths: auto

   * - Select until end
     - All nodes from the current selection until the end of the tree.
   * - Select all open weeks
     - All nodes from the current week until the end of the tree.
   * - Select all open, occupied weeks
     - All occupied nodes (nodes with at least one assigned name) from the
       current week until the end of the tree.

Current year
============

Select the desired year in the `/pages/elements/mainview` - if exist. The
permitted range are the years from 2016 to 2099.

Meeting selector
================

Select the meetings by its classification. A classification corresponds to the
meetings founded on `Meeting templates <meetings>` according to which they were
created. If nothing is selected here, all meetings will be show in the
`meeting_tree`.

.. _search_engine:

Search
======

The engine offers searching of objects within the Meeting tree in the
`/pages/elements/mainview`. The number of matches and the position of the
current reference appears to the right of the search field.

How works searching?
--------------------

Write your search text in the input field and choose the search options and
search columns. The filter engine checks the pattern against the combined value,
which is built out of the cell objects content, related to the selected columns.

The input field works with `wildcards`, too. The asterisk sign (``*``) matches
zero or more characters and the question mark (``?``) matches one single
character. E.g. would you like to search for a family name only, then type:
``Familyname*``.

Furthermore, with a vertical bar (``|``) you can separate several text and
search for it at once. Each text will be treated isolated. For instance, the
following search text cause an investigation of two different family
names: ``Familyname1*|Familyname2*``.

After pressing the Enter key or clicking one of the buttons right next to the
search field, executes the search process.

Search options
--------------

.. list-table::
   :widths: auto

   * - Select in all
     - Does searching in all meetings.
   * - Select in open
     - Does searching only in open meetings.
   * - Select until end
     - Does searching from the current selected meeting until the end.

The remaining options should be self-evident.

Jump to matches
---------------

Mark all matches
^^^^^^^^^^^^^^^^

Click on the pencil button close to the search input field. Each row in the
Meeting tree, with at least one match, is selected. You get the same result, if
you press the Enter key inside the search input field. The number of currently
found matches in the Meeting tree is displayed at the end of the toolbar.

Previous match
^^^^^^^^^^^^^^

Click on the left arrow button close to the search input field. The pointer will
jump to the previous match and the row is selected.

Next match
^^^^^^^^^^

Click on the right arrow button close to the search input field. The pointer
will jump to the next match and the row is selected.

Current user
============

This function allows you to set a project-independent user name. The name is
used on printings, at email-notification and during the checking of write
permissions. The name will be saved in the settings in the user directory.

Write permissions
=================

Shows the current write permissions for the opened TMO-Project. If you click on
the button a dialog is opened, that indicates the status and further info to the
current permissions. It is also possible here to retry the checking by hand.

When the write permissions check is running it is automatically locked to save
the file. See also the option `write_perm_check` in the Settings if you want to
adjust the permission check.

Symbols
-------

.. list-table::
   :widths: auto

   * - |write-refresh.png|
     - The permission check is currently running (it needs max. 20 seconds).
   * - |write-off.png|
     - You have only read permissions.
   * - |write-on.png|
     - You have write permissions and can modify the project.
