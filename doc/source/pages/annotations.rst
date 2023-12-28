***********
Annotations
***********

This page contains some additional explanations and specifications to this
manual.

.. _wildcards:

Wildcards
=========

Wildcards are placeholders. They are used to replace or represent one or more
characters and simplify e.g. search engines. The table below shows the Unix
shell-style wildcards supported within the TMOrganizer.

+------------+-----------------------------------+
|  Wildcard  |            Description            |
+============+===================================+
| ``*``      | Matches everything.               |
+------------+-----------------------------------+
| ``?``      | Matches any single character.     |
+------------+-----------------------------------+
| ``[seq]``  | Matches any character in seq.     |
+------------+-----------------------------------+
| ``[!seq]`` | Matches any character not in seq. |
+------------+-----------------------------------+

The TMOrganizer additional supports the use of multiple wildcard pattern one
after another. You can separate them with a vertical bar (``|``) and each
pattern will be treated isolated (e.g. ``pattern-1|pattern-2``).

.. _regex:

Regular expressions
===================

Regular expressions opens are powerful kind of search. The TMOrganizer use the
syntax of the programming language ``Python``. Within a regular expression some
specific characters are metacharacters with a special meaning (e.g. ``| ? + - *
^ \ $``). The meta-quality can be nullified with a preceding backslash (``\``).
All other characters are literal.

The following table shows a brief abstract of some important metacharacters
within a regular expressions and its description.

.. csv-table::
   :header: "Metacharacter", "Description"
   :file: ../data/regex-chars.csv
   :widths: auto

For further details and information see also `Python Regular Expression Syntax
<https://docs.python.org/3/library/re.html#regular-expression-syntax>`_.

.. _shortcuts:

Keyboard shortcuts
==================

.. csv-table::
   :header: "Shortcut", "Description"
   :file: ../data/shortcuts.csv
   :widths: auto
