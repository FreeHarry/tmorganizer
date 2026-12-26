*********
Main view
*********

The Main view shows the Meeting tree, the Student list, the Assignment list and
the Details view. Many functions from the `/pages/elements/toolbar` and the
`/pages/elements/menubar` are directly executed into the Main view. More
specifically, the general allocation and administration process is done in the
Main view.

The following describes the functions of the Main view.

.. _meeting_tree:

Meeting tree
============

The meeting tree shows all assignments within the year selected, via the
`/pages/elements/toolbar`. If there are no current meetings, the tree remains
empty.

In the context menu (right-mouse-click on a node selection) are many operations
are available which are usually self-explanatory. Note that not all operations
are enabled for each node selection and/or multi selection.

You can duplicate the assignments if you have more than one class room. The
TMOrganizer can manage up to 3 different classrooms.

Study and exercise can be checked or unchecked accordingly in each columns
check box.

Saving a complete meeting node as template for future meetings is also possible.
Click in the context menu on ``Save as meeting model`` and give it a unique name.
With the `Meeting manager <meetings>` you can later edit the saved template and
insert new meetings in regard to it.

Per drag-and-drop you can set or swap assignments. See below: `do_allocate`.

.. _mainview_symbolism:

Symbolism and colours
---------------------

The following symbols and colours are used throughout all lists representing
assignments. They give the user a better overview and visualization.

Symbols
^^^^^^^

.. list-table::
   :widths: auto

   * - |mnode.svg|
     - Meeting node
   * - |node.svg|
     - Folder node
   * - |jnode-std.svg|
     - Assignment node
   * - |jnode-room2.svg|
     - Assignment node; duplicated for an additional room (maximum 3 are
       permitted).
   * - |link-symbol.svg|
     - Shortcut; combined with one of the symbols above, for identifying an
       allocation as assistant.
   * - |block-symbol.svg|
     - Blocker; combined with one of the symbols above. The current meeting is
       locked within the `/pages/administration/blockers`.

Colours
^^^^^^^

.. list-table::
   :widths: auto

   * - Brown
     - Assignment folder
   * - Grey
     - The meeting, to which the assignment belongs, is locked.
   * - Blue
     - Assignment is in the future.
   * - Black
     - Assignment is finished.

Statusbar
---------

The Statusbar displays some basic information to the selected assignments within
the Meeting tree.

.. list-table::
   :widths: auto

   * - Field |~| 1
     - The ``title path`` of the current selection.
   * - Field |~| 2
     - The ``node id`` of the current selection. It is combined with the meeting
       type (root node) and the node path of the object (the path, ascending to
       the root node). Every part of the node path corresponds to the current
       node position within the parent node.
   * - Field |~| 3
     - Displays the current ``date and time``. 

Student list
============

The Student list shows all active students. They are sorted to its estimated
next allocation (column ``Next allocation``). You can allocate students to
assignments per drag-and-drop from the Student list to the Meeting tree.

Below the list you will find a filter engine (it follows the same rules as the
`Toolbar search engine <search_engine>`) and as the name implies, it
allows to filter the names in the list.

If you want to open a student in the `/pages/administration/students` directly
from the list, double click or open it through the context menu. There you can
also set a student as active or passive.

Advanced filter
---------------

Advanced filter enables a very specific selection in relation to groups, gender
and scope.

You can furthermore control which assignment and assistant types should be used
for calculating the next allocation. Both leads to more transparency and makes
allocating easier.

Filter student groups
^^^^^^^^^^^^^^^^^^^^^

Here you can filter students depending to the defined student groups. Using the
selection mode you can include, exclude or ignore students with respect to the
listed groups. Additionally there are two logical operators ``or`` and ``and``.
These influence the kind of combination of the selected groups. For managing
student groups please see the `properties`.

Filter assignment types
^^^^^^^^^^^^^^^^^^^^^^^

With it you can control the next allocation with respect to one or more specific
assignment types. Thus, after selection, you will see immediately, which
students could be used next for a specific assignment type. For managing
assignment types please see the `properties`.

Filter assistant types
^^^^^^^^^^^^^^^^^^^^^^

Same as above, but for assistant types.

Selection mode
^^^^^^^^^^^^^^

.. list-table::
   :widths: auto

   * - |box-include.svg|
     - The group or type is included.
   * - |box-exclude.svg|
     - The group or type is excluded.
   * - |box-empty.svg|
     - The group or type is ignored.

Pressing the ``CTRL`` key simultaneously while selecting one of the check boxes will
clear the mode at once.

Logical operators
^^^^^^^^^^^^^^^^^

.. list-table::
   :widths: auto

   * - |logical-or.svg|
     - The selected student groups are combined with the logical ``OR``.
   * - |logical-and.svg|
     - The selected student groups are combined with the logical ``AND``.

Additional options
^^^^^^^^^^^^^^^^^^

.. list-table::
   :widths: auto

   * - |global.svg| \| |intern.svg| \| |extern.svg|
     - Does filter the student scope (All|Intern|Extern).
   * - |group-male_female.svg| \| |student-male.svg| \| |student-female.svg|
     - Does filter the student gender (All|Male|Female).
   * - |show-hidden.svg| \| |hide-hidden.svg|
     - Show or hide passive students.
   * - |clear.svg|
     - Reset all filters.

Assignment list
===============

This list shows all assignments of the currently selected student - either in
the Student list or in the Meeting tree, depending on the active view. It gives
you a quick overview of the last assignments and help determine the next
allocation.

Assignments as assistants are labeled with a shortcut symbol on the list object.

Symbolism and colours
---------------------

See the analogical description `mainview_symbolism` above.

Details view
============

The Details view offers an overview of the currently selected objects in one of
the other views - the Student list, the Assignment list and the Meeting tree -
depending on chosen focus. It shows you more detailed information about the
selected objects and helps you allocate the next assignment.

.. _do_allocate:

Setting assignments
===================

There are four ways to allocate or swap students.

Ways to allocate
----------------

1. Allocating per drag-and-drop
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Simply drag the Student from the Student list to the Meeting tree. After
dropping the student, a special dialog is opened - the Allocation dialog. There
you can define some specific options to the assignment, the student and the
allocation.

The drag-and-drop functionality also allows a student exchange within the
Meeting tree. Simply drag an assignment to another. In the process you will have
the option what kind of data you want to swap.

2. Multi-Allocate
^^^^^^^^^^^^^^^^^

This function is available over the context menu of the Student list. With it
you can allocate manually or automatically a selection of students to a
selection of assignments. For that an Allocation dialog opens - similar to the
allocating per drag-and-drop.

For starting Multi-Allocate the following steps are required:

#. Mark the desired assignments in the Meeting tree.
#. Set a filter and/or a selection in the Student list for the students you want
   to allocate.
#. Start ``Multi-Allocate``. A dialog is opened. The menu next to the info
   button let you control the warning mode.
#. Do allocating with the arrow buttons or run the automatic. Student per
   student will allocated into the marked assignments. Absent students are
   skipped.

With the arrow buttons you can navigate through the selection in the Meeting
tree and/or allocate the students sequentially into the selected assignments.
`Student absences </pages/administration/absences>` are always observed.
Warnings will be considered in dependence to the chosen warning mode (available
via the menu next to the info button).

The automatic mode will do exactly the same as when you walk manually through
the objects. It enables the filling of all assignments at once.

.. _assign_edit_dlg:

3. Allocating or modifying with the Assignment-Edit-Dialog
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

With the Assignment-Edit-Dialog you can edit assignments right away. It opens
with a double-mouse-click on the object in the Meeting tree or over the
corresponding context menu operation. It is possible to edit several assignments
at once. Unmatched entries are highlighted by the marker ``...`` and a different
background colour.

In the dialog you will find the fields ``Length`` and ``Extra``. Together they
yield the total length of the assignment. It will be used for the calculation of
the exact assignment time. Inside the field ``Length`` it is possible to embrace
the length specification (in minutes) with additional text. If there is no
assignment length specification set, it will be shown as ``0``.

To choose a default topic as assignment title, just click on the button next to
the title field and open the Topic-Choice-Dialog. It shows a list of all topics
by category and indicates for each topic the number and the dates of all
previous allocations (restricted to the implicit meeting type and determined by
the title and title-id). Pressing ``Ok`` will apply the selected topic into the
assignment. For managing the default topics please see the `properties`.

4. Swap students in assignments
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Firstly select (with pressed ``CTRL`` key) the two assignments, whose students
should be swapped against each other. Afterwards start the operation ``Swap``
within the context menu of the Meeting tree (right-mouse-click on one of the
selected nodes).

You can also swap students via drag-and-drop. Please see to 
`point 1 <do_allocate>` for more info.

.. _alloc_process:

How works the allocation process?
---------------------------------

Additional information on the happenings while allocating and modifying and what
can be configured.

Type
^^^^

It is highly recommended to allocate the correct type for each assignment. The
type can be needful in the search engine, the Student list and at printing, e.g.
for filter assignments.

Mode
^^^^

Enables the allocation as student, as assistant or as additional assistant. Only
available in the Allocation dialog.

Counter
^^^^^^^

A counter right to the mode selection shows how often the current student and
the assistants already had a common allocation. Only available in the Allocation
dialog.

Student and assistants
^^^^^^^^^^^^^^^^^^^^^^

You can rework the student and assistants in the subordinated Edit-Dialog. This
dialog offers additional information to the allocation of student and
assistants.

Study
^^^^^

The study can be changed in the subordinated Edit-Dialog if required.

Allocation note
^^^^^^^^^^^^^^^

This field shows the allocation note for the student. You can even remove or
modify it here, e.g. if the note is already obsolete or no longer applicable.
Only available in the Allocation dialog.

Warnings
^^^^^^^^

Warnings while allocating are shown in the `warn_list` (see below).

.. _warn_list:

Warning list
------------

The Warning list shows warnings while allocating. That offers a certain control
over potential conflicts at allocating students. In the
`Settings <warnings>` you can determine which kinds of
warnings you need to consider.

The Warning list have a specific differentiation. Here is the symbolism:

.. list-table::
   :widths: auto

   * - |warn-period.svg|
     - Name is within the warning period.
   * - |warn-family.svg|
     - Family name is already allocated at the same day.
   * - |warn-absence.svg|
     - Student is absent.
   * - |alloc-hint.svg|
     - Allocation note for the student.
   * - |link-symbol.svg|
     - Link; combined with one of the symbols above, for identifying an
       allocation as assistant.
