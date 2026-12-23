********
Settings
********

In the Settings the user can set specific adjustments for the TMOrganizer. The
possible options are described in the following.

General
=======

Check automatically for updates
-------------------------------

At application start the TMOrganizer checks for updates on GitHub, at most once
a day. As long as a new version isn't installed, it checks and reports it at
each program start.

Open last project at application start
--------------------------------------

The last opened project at application end is reloaded automatically at the next
application start.

Go to current week at opening a project
---------------------------------------

If a project is opened, the TMOrganizer will jump automatically to the nearest
meeting within the current week and select it. Otherwise the first meeting of
the active year is selected.

Enable advanced scrolling
-------------------------

Enable the scrolling by hovering the mouse over the views that are not currently
in focus. This is very helpful, as you don't have to click into other views,
when scrolling. On Windows 10 this is normally already integrated by default and
so you can switch off this option.

| ---

.. _write_perm_check:

Check write permissions in cloud folders
----------------------------------------

This function enables the checking of write permissions in cloud folders and
prevents multiple users from editing the same file at the same time. If you have
a specific TMO-Project within a synchronized cloud folder and another user had
opened it already, this file is locked for editing for all other users. They
will get only read permissions in this case.

Ensure the following conditions in order to work properly with this function:

#. An existing and working internet connection.
#. The cloud application (e.g. DropBox, GoogleDrive, OneDrive ...) is running on
   the client.
#. The synchronization of the cloud folder by the cloud application is active.
#. The cloud folder, which will be synchronized from the cloud application and
   which contains the shared TMO-Project, is registered in the text field
   `cloudfilter`.

Note: The function is not an absolute protection against data loss due to
simultaneously editing the same file, but it considerable minimizes this risk.
For that it is important for each editor of the TMO-Project, to ensure the
conditions above, if collaborating within a cloud folder!

.. _cloudfilter:

Filter
^^^^^^

In this text field you have to registered the used cloud folder. Otherwise the
checking of this folder (and the TMO-Project in it) is categorically inactive.

If you want to register a folder you can either enter the whole path or you can
use `wildcards` (``*`` and ``?``) to specify the folder. In the case of the
latter, the asterisk sign (``*``) stands for zero or more characters and the
question mark (``?``) for one single character. For instance, if the cloud
folder correlates to the path ``C:\Users\...\Dropbox\TMOrganizer`` it is
sufficient to enter ``*Dropbox*`` in the text field. Then, if there a
TMO-Project in this folder and it is opened, the checking of write permissions
is active for this project.

Optionally you can also define an cloud application filter after the path
filter. It will check if an application which does match the filter, is running
as a process. You must separate the path filter from the cloud application
filter, with a vertical bar (``|``).

See these examples::

  *Dropbox*
  *Dropbox*|dropbox*

It is possible to enter different filters, each one by a new line.

Localization/Language
---------------------

In the TMOrganizer you can set the language for the User interface and the Print
templates separately.

User interface
^^^^^^^^^^^^^^

Choose the language for the User interface. A selection menu shows all currently
available languages. For initializing a new language, the TMOrganizer has to
restart automatically.

Print templates
^^^^^^^^^^^^^^^

Sets the language for the `Print templates </pages/configuration/printing>`. A
selection menu shows all currently available languages.

Theme
-----

Sets the colours of the application: ``System`` follows the operating system,
``Light`` and ``Dark`` are fixed. A change takes effect after a restart.

Display
=======

Hide the title of meeting nodes
-------------------------------

Hides the title of all meeting nodes. Only the current date and the type of the
meeting is shown.

Time indication in the title of all assignment nodes
----------------------------------------------------

Indicates the exact time of all assignments within the title of all nodes. If
inactive, you will see the time only in the top node (the meeting node itself).

Show the title-id in all nodes if available
-------------------------------------------

If the title of an assignment was set via the Topic catalogue, the title-id is
stored in the assignment too. The option here controls, whether the title-id is
shown or hidden within the title of all assignment.

Details at student or assignment drag and drop
----------------------------------------------

Shows additional details in the info-box at the cursor during the drag-and-drop
process (e.g. the student group, the kind of the allocation and the student
allocation note).

Family name first (before the first name)
-----------------------------------------

If activated, the family name will be displayed first and the first name
following it. Otherwise the format is vice versa.

This option will have an effect everywhere in the application where names are
displayed, including when printing.

| ---

Fold blocked meetings
---------------------

Blocked meetings will be folded automatically in the Meeting tree.

Fold expired meetings, after [...] days
---------------------------------------

Expired meetings will be folded automatically in the Meeting tree after the
chosen days.

| ---

Scope extension: [...] days, before and after the activated year
----------------------------------------------------------------

Here you can define the number of days, that should be shown additionally before
and after the selected year. This allows a better overview, especially if you
working between two adjacent years; you must not constantly switch from the
current year to the previous/next year. Also some other functions like printing
between two years is much more easier.

Printing
========

.. _template_root:

User templates
--------------

That is the search folder for `User templates <default_templ>`. Relative paths
refer to the `user_dir`.

When you create new User templates they have to be located in this folder or a
subfolder of it. The subfolder technique might be convenient for grouping your
templates. Then they can be selected in the Printing dialog.

The `Default templates <default_templ>` always located in the folder
``.\templates`` of the application directory. They shouldn't be modified!

Converter
---------

Defines the path for calling the PDF-converter. The default is
``.\xml2pdf.cmd``. It starts a script that executes the FOP (see 
`here <using_xslfo>`). You find it in the folder
``.\config`` of the application directory. Relative paths refer either to the
`user_dir` or to the application directory - in
this order.

The TMOrganizer is calling the converter with exactly four parameters:

.. list-table::
   :widths: auto

   * - Parameter |~| 1
     - Path of the xml-file (contains the printing data).
   * - Parameter |~| 2
     - Path of the xsl-file (the chosen print template).
   * - Parameter |~| 3
     - Path of the pdf-output (the generating pdf-file).
   * - Parameter |~| 4
     - The currently chosen template language (as language code, e.g. ``en`` for
       English or ``de`` for German).

These parameters can be used in the converter.

Ignore foreground and background colours
----------------------------------------

If active, the colour definitions (foreground colour, background colour and border
colour) within the `Print templates </pages/configuration/printing>` are ignored.
This option is also temporary available in the `Print dialog <print_dlg>` and
only takes effect for the current printout.

Open 'Save as' dialog before printing
-------------------------------------

If active, you will see a file-save-dialog before the pdf output starts and you
can set a specific location for the pdf-file. Otherwise the output is going
directly to the output path (configurable in Print dialog) or if this path
wasn't defined, to the temp-directory of the operating system. In any case the
pdf-file will be opened afterwards.

This option is also temporary available in the `Print dialog <print_dlg>` and
only takes effect for the current printout.

Show status while printing
--------------------------

Shows a status display informing you about the printing process. It also helps
when testing new Print templates, because you can retrace errors much easier.

If this option is off, the printing process runs in silent mode.

Close status automatically if the window loose the focus
--------------------------------------------------------

Closes the status display automatically if the window loose its focus.

.. _warnings:

Warnings
========

Warnings give the user a feedback over potential conflicts 
`at allocating students <do_allocate>` per drag-and-drop within
the `/pages/elements/mainview`. For instance, if you are unintentional 
allocating a student in quick succession. The warnings will be shown in the
`warn_list`. You can control which warnings are
active with the following conditions.

Name exist as student within the warning period
-----------------------------------------------

Shows a warning, if there is already an existing allocation of the complete name
within the warning period. This warning helps to avoid allocations of the same
student in quick succession.

Name exist as assistant within the warning period
-------------------------------------------------

Shows a warning, if there is already an existing allocation of the complete name
as assistant within the warning period. This warning helps to avoid allocations
of the same student in quick succession.

Family name exist as student at same day
----------------------------------------

Shows a warning, if there is already an existing allocation of the family name
on the same day.

Family name exist as assistant at same day
------------------------------------------

Shows a warning, if there is already an existing allocation of the family name
as assistant on the same day.

Allocation note for student
---------------------------

Shows a warning, if the name has an existing allocation note and it will be
allocated as student. This helps to verify the allocation once again with
respect to the allocation note.

Allocation note for assistant
-----------------------------

Shows a warning, if the name has an existing allocation note and it will be
allocated as assistant. This helps to verify the allocation once again with
respect to the allocation note.

| ---

When swapping assignments
-------------------------

Warnings will be shown also at swapping assignments.

For already allocated names
---------------------------

At the time of allocating assignments, it will show warnings also for names that
have already been allocated. This applies only for new allocations and not when
you moving or swapping assignments.

In the Assignment-Edit-Dialog
-----------------------------

Warnings will be shown also at allocating or modifying with the
Assignment-Edit-Dialog.

| ---

Ignore allocation notes at new-allocating
-----------------------------------------

An allocation note normally will be permanently visible at the new-allocation
within the Allocation dialog. Use this option to avoid any further display of
the allocation note within the Warning list.

| ---

Warning period: [...] days, before and after allocation
-------------------------------------------------------

Here you can set the range of warning period. It will be defined as a number of
days before and after the allocation point. It is recommended to use a realistic
value. Otherwise you will get too many or too view warnings.

.. _email:

Email
=====

Below this tab you can set the options for the `/pages/configuration/mailing`.

My e-mail account
-----------------

.. list-table::
   :widths: 15 85

   * - Your name
     - The owner of the e-mail account; appears as sender name in the e-mail.
   * - E-Mail address
     - The email address.
   * - SMTP-Server
     - The Outgoing SMTP-server of the e-mail account.
   * - Port
     - The port of the server for SSL/TLS connections, usually ``465``.
   * - Password
     - The password. It is stored in the password store of the operating system,
       e.g. the Windows Credential Manager. If you leave it empty, you have to
       enter it in the notification dialog once per program start.

.. _check_period:

Check period for pending notifications
--------------------------------------

Defines the check period for pending notifications, given as a number of days.
The start point of search is always the current date. Pending notifications can
be retrieved and sent through the notification button in the
`/pages/elements/toolbar`.

Signalize pending notifications in the toolbar
----------------------------------------------

If active, then you will see the notification button in the
`/pages/elements/toolbar` is blinking as soon as there are new pending
notifications within the check period.

Attach an iCalendar (.ics) information
------------------------------------------

It attaches an iCalendar-file (``.ics``) to the outgoing e-mail notifications.
This file contains a calendar entry for the specified assignment. Later, the
recipient can add or import this in its desired calendar.

Edit message
------------

Opens a dialog for the definition and formatting of the email subject and
message. You must define the text as html-code - according to its rules. If you
prefer to create/edit the html-code in your desired text editor, then you can
operate with copy/paste out and into the intern dialog editor.

The button ``Set defaults`` resets to the default message.

Variables
^^^^^^^^^

Within the e-mail-message the use of variables is supported. You can use the
same variables as in the `XSL-FO Print templates <print_vars>`. Thus,
the TMOrganizer knows what is a variable and what not, you have to designate the
variables with a preceding dollar sign (``$``). Examples: ``$n_mdate_str``,
``$n_name``, ``$p_congregation``, ``$n_study_id``.

One variable is additionally available here: ``$globalcomment``. It contains the
global comment applicable for the `notify_dlg`.

The variables will have to be only inside the html ``<body>`` element and
outside of html markup tags (all what is within ``<>``). Otherwise they are
ignored as variables!

Tip: Please inspect the default message - it makes the use clearer.

Preview
^^^^^^^

This button opens the current html-code in the default browser of the operating
system. So you can check your code with this preview.

Show report
-----------

Opens the e-mail report. It might be helpful for logging or debugging.

Backup
======

Backup directories
------------------

Set one or more backup paths in the text box. Each single line represents a new
backup path. You can use also relative paths; they refer to the 
`user_dir`. If you set no backup path, no backup
will be created.

The backup is created each time before opening a project and the whole source
path is emulated inside a single backup subdirectory into the backup root. It
will be created only if the file date has changed.

Maximum backups per file
------------------------

Here you can regulate how many backups should be stored. Older backups are
removed automatically.

Create backup also at closing
-----------------------------

Normally a backup is created only before opening a project. But if you want to
do the same after closing a project, you have to activate this option, too.
Since changes are saved when closing, a backup when opening it logically omitted
in almost all cases.
