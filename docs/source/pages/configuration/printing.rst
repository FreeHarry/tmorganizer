****************************
Printing and Print templates
****************************

The TMOrganizer offers the potential of
`XSL-FO <https://en.wikipedia.org/wiki/XSL_Formatting_Objects>`_ (Extensible
Stylesheet Language - Formatting Objects) for printing. XSL-FO is a
`XML <https://en.wikipedia.org/wiki/XML>`_-application describes how text,
images, lines and other graphical elements have to be arranged on a page.

For the XSL-FO-Stylesheet language you will find much more material and
instructions on the web. Therefore this manual will not give a detailed guidance
about programming XSL-FO-Stylesheets, but a brief introduction as to how the
TMOrganizer operates with it giving you an impressive and extensive print
functionality. Somebody already having adequate skills (or wants to develop any)
will find sufficient information for using and creating XSL-FO-Stylesheets as
Print templates.

All other users can use the `Default templates <default_templ>` of the
TMOrganizer - without having to study the details laid out here.

.. _using_xslfo:

Using a XSL-FO-Stylesheet as template
=====================================

Way of working
--------------

The TMOrganizer creates, based on the selected objects from the user, a
temporary `xml-file <https://en.wikipedia.org/wiki/XML>`_ within the system
temp-directory. This contains all the data in the XML-format. After it, this
file is given to the external converter
`FOP <https://xmlgraphics.apache.org/fop/>`_ (Formatting Objects Processor).
That is a `Java <https://java.com/>`_ application and a part of the Apache
Software Foundation, that can generate various output formats based on
XSL-FO-Stylesheets. The package is Open Source and Licensed under the
`Apache License, Version 2.0 <https://xmlgraphics.apache.org/fop/license.html>`_.
The FOP converter is located in the subfolder ``.\bin\fop``, referring to the
application directory of the TMOrganizer. For running it, Java have to be
installed.

With the FOP converter all given XML-data now will be formed according to the
`XSL-FO-Stylesheets <https://en.wikipedia.org/wiki/XSL_Formatting_Objects>`_
into a
`PDF-document <https://en.wikipedia.org/wiki/Portable_Document_Format>`_.
Thereafter the PDF-document can be opened and printed (a PDF-reader have to be
installed and registered before). At printing it is recommend to deactivate
additional margin and scaling options for the page sizing - if supported in your
print application. This guarantees the correct realization of the margin
settings defined in the XSL-FO-Stylesheets.

Self-created XSL-FO-Stylesheets have to be located in the folder for User
templates (see in the `Settings <template_root>`). After
it, you can choose it in the `Print dialog <print_dlg>`.

Tip: You can save the xml-file also directly to a desired path. Furthermore it
is possible to do the same with the generated PDF-document. See the
`/pages/configuration/settings`, below the tab ``Printing`` for more details.

.. _default_templ:

Default templates and User templates
------------------------------------

There are some supplied Default templates in the TMOrganizer, but you can also
create and use your own User-specific templates (see in the
`Settings <template_root>`). The separation between Default
and User templates enables an exact splitting to each other and helps to avoid
the overwriting of User templates at updating the TMOrganizer.

If you need or want to integrate an additional Default template, please let me,
the author, know. Perhaps I will add it if your proposal makes sense and would
work out well within TMOrganizer.

Available Default templates
^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. csv-table::
   :header: "Name", "Description and usage"
   :file: ../../data/printing-templates.csv
   :widths: auto

Using of variables in the XSL-FO-Stylesheets
--------------------------------------------

Variables can be used according to the outputted XML-structure. For that,
necessarily certain XSL-FO expertise are required. In the following you will
find a brief overview to the XML-structure.

.. code-block:: xml

  <tmodata xmlns="http://4hy.de/tmorganizer/printing">
    <project>
      <!-- Project-specific output -->
      <!-- ... -->
    </project>
    <students>
      <!-- Student-specific output -->
      <!-- ... -->
      <student>
        <!-- Single students -->
        <!-- ... -->
      </student>
    </students>
    <meetings>
      <!-- Meeting-specific output -->
      <!-- ... -->
      <node selected="1" typ="MNode">
        <!-- Assignment-And-Folder-specific output -->
        <!-- Attribute 'typ': MNode (Meeting), FNode (Folder) or JNode (Job) -->
        <!-- Attribute 'selected': 1 if selected at printing, else 0 -->
        <!-- Here are many nested levels possible ... -->
        <!-- ... -->
      </node>
    </meetings>
  </tmodata>

.. _print_vars:

Variables
=========

In the following you will find all variables listed, that are available in the
TMOrganizer. You have to use the variables in the
`XSL-FO-Stylesheets <https://en.wikipedia.org/wiki/XSL_Formatting_Objects>`_
according to the conditions of the XML-structure above. The variables are also
applicable within the definition of the `/pages/configuration/mailing`.

Project-specific variables
--------------------------

.. csv-table::
   :header: "Name", "Description and usage"
   :file: ../../data/printing-variables-project.csv
   :widths: auto

Student-specific variables
--------------------------

.. csv-table::
   :header: "Name", "Description and usage"
   :file: ../../data/printing-variables-students.csv
   :widths: auto

Variables for meeting nodes, folder nodes and assignment nodes
--------------------------------------------------------------

.. csv-table::
   :header: "Name", "Description and usage"
   :file: ../../data/printing-variables-remain.csv
   :widths: auto
