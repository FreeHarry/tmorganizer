******************
Assignment manager
******************

The Assignment manager shows all assignments of the whole project. There you can
edit, print and delete assignments. The integrated filter engine allows you to
filter specific assignments efficiently. After closing the manager, all
modifications will take effect within the Meeting tree of the `/pages/elements/mainview`.

Assignment list
===============

The Assignment list shows all assignments of the whole project. The single
columns separate the information of each assignment. You can click on a column
header to sort the values within. Over the context menu (right-mouse-click on a
node selection) are diverse operations available and they are normally
self-explanatory. But note, that not all operations are enabled for each node
selection and/or multi selection.

Symbolism and colours
---------------------

The following symbols and colours are used throughout all lists representing
assignments. They give the user a better overview and visualization.

Symbols
^^^^^^^

.. list-table::
   :widths: auto

   * - |mnode.png|
     - Meeting node
   * - |node.png|
     - Folder node
   * - |jnode-std.png|
     - Assignment node
   * - |jnode-room1.png|
     - Assignment node; duplicated for an additional room (maximum 3 are
       permitted).
   * - |link-symbol.png|
     - Shortcut; combined with one of the symbols above, for identifying an
       allocation as assistant.
   * - |block-symbol.png|
     - Blocker; combined with one of the symbols above. The current meeting is
       locked with a `blocker </pages/administration/blockers>`.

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

Assignment-Edit-Dialog
======================

Go to the corresponding description in the `Main view <assign_edit_dlg>`.

Meeting context
===============

Select the context of displayed meetings and show them based on whose meeting
type in the Assignment list. The types correspond to the meetings founded in
`Meeting templates <meetings>`. There you can create meetings as you need them.

Filter engine
=============

Although the filter engine is very similar to the search engine within the
`/pages/elements/toolbar`, there is one significant difference: The support of
`Regular expressions <regex>`. These options are configurable by the user.
The engine reacts instantly, while inputting. Note the following details.

Default
-------

By default, the filter engine supports `wildcards`. The asterisk sign (``*``)
matches zero or more characters and the question mark (``?``) matches a single
character. In the filter menu you can choose whether you want to ignore
upper/lower case or not. The filter engine checks the pattern against the
combined value, which is built out of the cell objects content, related to the
selected columns.

Furthermore, with a vertical bar (``|``) you can separate several texts and
filter for it at once. Then, each text will be treated separately.

Filter menu
-----------

The filter menu provides some additional options. For instance, you can choose
one of the default filter ranges (e.g. weekly or yearly). The filter range is
active, as long as you select another one.

With the option ``Show empty assignments`` you can control whether empty
assignments are shown or hidden. Apart from using regular expressions (explained
in the next paragraph) all other options should be self explanatory.

Regular expressions
-------------------

Please see `Regular expressions <regex>`.
