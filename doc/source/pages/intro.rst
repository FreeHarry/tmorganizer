************
Introduction
************

The TMOrganizer (Theocratic Meeting Organizer) is a private, autonomic software
project that facilitates the scheduling and administration of theocratic
meetings of Jehovah's Witnesses.

Privacy Law and Data handling
=============================

Since the TMOrganizer saves individual-related data you have to consider all,
according to your countries national laws in connection with the information and
data handling acts/laws (name, phone number, email, etc) and privacy laws. The
software nor the author will take responsibility for any illegal handling of
data/privacy issues that counteract (whether willful, unintentional or out of
ignorance) your countries national laws.

Adequate care should also be taken with any saved data files of TMOrganizer. If
your countries laws allow you to save files online (e.g. Cloud) ensure
sufficient encryption and protection.

Highlights
==========

-  Organization and administration of meetings.
-  Import Live-And-Ministry-Meetings of epub-files from jw.org.
-  Meeting templates
-  Easy creation of various new meeting forms within any desired pattern.
-  Support of several class rooms.
-  Add, copy, cut and insert within the Meeting tree.
-  Clear and transparent tree structure for easy navigation.
-  Exact time control through import and setting of assignment length and
   buffer.
-  User-controlled allocation using drag-and-drop.
-  Multi-Allocating of students.
-  Simultaneous editing of any number of assignments or students.
-  Assignment instructions at allocation.
-  Warning list for showing potential conflicts while allocating.
-  Assignment manager with a history and an extensive search engine.
-  Student manager
-  Absence manager
-  Address import from vCard-files.
-  E-Mail notification with reminder.
-  Adaptable print functionality with/and XSL-FO-templates.
-  Each project data is saved into a compact and compressed single file.
-  Control of write permissions when working in cloud folders.
-  Backup functionality for data backup.
-  and some more ...

How does the TMOrganizer work?
==============================

The TMOrganizer saves all necessary data in one single file - called TMO-Project
(file extension ``.tmo``). It includes the `Meetings </pages/elements/mainview>`,
the `Students </pages/administration/students>`, 
the `Assignments </pages/administration/assignments>` and global
information about the congregation. Student absences are coordinated in the
`/pages/administration/absences`. Appropriate tools allow a transparent
organization and administration. The `/pages/elements/menubar`, the
`/pages/elements/toolbar` and corresponding context menus help you to process
and interlink data.

The `/pages/elements/mainview` represent the 
`meeting_tree` - the complete structure of all
meetings within the current TMO-Project. The meetings are split into single
years. From the Main view you can execute various important operations, e.g.
allocating, printing, searching and more.

How do I create and edit a TMO-Project?
=======================================

#. Be smiling! |smiley.png|
#. Click on ``File/New`` in the `/pages/elements/menubar`. A new TMO-Project is
   opened.
#. Afterwards click ``File/Save``. It opens a file dialog. Choose your desired
   destination path and give the TMO-Project a proper name, e.g. the name of the
   congregation. After saving the TMO-Project it will now exist physically on
   the chosen data storage device.
#. Next go to ``File/Project properties`` in the Menubar. In this dialog you can
   set global information about the TMO-Project, e.g. the name of the
   congregation.
#. In the `properties` (tab ``Categories``)
   you can define additional groups and types; some already exist by default.
#. Insert the correct study descriptions on the tab ``Studies``.
#. Now register the students in the `/pages/administration/students` and set
   all necessary options for each student. Students can also be imported from
   another project or from vCard-files.
#. Change to the menu ``Meetings`` in the `/pages/elements/menubar` to import the
   Live-And-Ministry-Meetings (before starting the import download the source
   data as epub-files from `jw.org <https://www.jw.org>`_). After the import is
   complete the meetings will appear under the `meeting_tree`.
#. Now you can start `do_allocate` in
   the `/pages/elements/mainview` by drag-and-drop from the Student list into
   the `meeting_tree`. That opens the Allocation
   dialog. With it you can set certain options with respect to the assignment
   and the student. Afterwards it is also possible to move or swap already set
   assignments within the Meeting tree itself.
#. When you finished all upcoming assignments you can print with the associated
   functions from the `/pages/elements/menubar` or `/pages/elements/toolbar`.
   Existing `Default templates <default_templ>` are available for
   general tasks or you can create your own `User templates <default_templ>`.
#. Extend the TMOrganizer with your self-created meeting templates just as you
   like and use those the same way as explained above.
#. Don't forget to save changes of the TMO-Project before/while closing!

The TMOrganizer facilitates additional more specific tasks. Also the program
behavior can be configured in the `/pages/configuration/settings`. You will
find a more complete guide in the following user manual.

Website
=======

The website is available at the following URL:
`<https://www.tmorganizer.4hy.de/en>`_

System requirements
===================

Recommended Minimum System Requirements:

- A computer or anything similar :-)
- Windows 7/8/8.1/10 with 64-Bit architecture or Linux via 
  `Wine <https://www.winehq.org/>`_.

Programs/Packages for the Printing functionality:

-  `Java <https://java.com/>`_ for using
   `Fop <https://xmlgraphics.apache.org/fop/>`_ and
   `Saxon-HE <https://www.saxonica.com/>`_ (Fop and Saxon-HE packages are
   included in the TMOrganizer Installation).
-  A PDF-Reader, linked with the file extension ``.pdf``, for viewing
   PDF-Documents (e.g. `Adobe Reader <https://get.adobe.com/reader/>`_).
