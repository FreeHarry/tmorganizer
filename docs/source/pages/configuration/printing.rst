****************************
Printing and Print templates
****************************

The TMOrganizer prints with templates. A template is a web page (HTML and CSS)
with variables, which becomes a PDF file. You can use the supplied
`Default templates <default_templ>` without knowing the details described here.

.. _print_process:

How printing works
==================

#. The TMOrganizer fills the template with the data of the project. The language
   of the templates is `Jinja <https://jinja.palletsprojects.com/>`_.
#. `WeasyPrint <https://weasyprint.org/>`_ converts the resulting page into a PDF
   file. It is included in the installation.
#. Your PDF reader opens the file. If it offers options for scaling or additional
   margins, switch them off when printing on paper; the template already defines
   the margins.

If something fails, a message shows the reason and an existing PDF file is kept.
The options are described in the `/pages/configuration/settings`, tab
``Printing``.

.. _default_templ:

Default templates and User templates
====================================

There are some supplied Default templates in the TMOrganizer, but you can also
create and use your own User-specific templates (see in the
`Settings <template_root>`). The separation between Default
and User templates enables an exact splitting to each other and helps to avoid
the overwriting of User templates at updating the TMOrganizer.

If you need or want to integrate an additional Default template, please let me,
the author, know. Perhaps I will add it if your proposal makes sense and would
work out well within TMOrganizer.

Only the templates that fit the selected meetings or students are offered. If
meetings of different types are selected, a template prints only those it is made
for.

Available Default templates
---------------------------

.. csv-table::
   :header: "Name", "Description and usage"
   :file: ../../data/printing-templates.csv
   :widths: auto

.. _own_templates:

Creating own templates
======================

Save your template with the extension ``.html.jinja`` in the folder for
`User templates <template_root>`. After it, you can choose it in the
`Print dialog <print_dlg>`. Files that start with ``_`` or ``base.`` are not
offered there.

This template prints the names of all selected assignments:

.. code-block:: html+jinja

   {% extends "base.html.jinja" %}
   {% block title %}My list{% endblock %}
   {% block content %}
     {% for meeting in meetings %}
       <h2>{{ meeting.n_mdt_iso|localdate }}</h2>
       {% for node in meeting.iter_all() if node.selected %}
         <p>{{ node.n_title }}: {{ node.n_name }}</p>
       {% endfor %}
     {% endfor %}
   {% endblock %}

- ``base.html.jinja`` supplies the page with header and footer. You can also
  extend or include any other Default template, or write a complete page without
  them.
- Style sheets and images can be used if they are located beside your template or
  in a subfolder. Files from the internet are not loaded.
- A file of the same name beside your template replaces the one of the Default
  templates, e.g. ``style.css``.
- Unknown variables stay visible in the printout, e.g. ``{{ n_nme }}``.

.. _template_markers:

Purpose of a template
---------------------

These lines at the beginning of the file define when the template is offered:

.. code-block:: html+jinja

   {% set template_for = "meetings" %}
   {% set meeting_types = [1, "Memorial"] %}

- ``template_for`` is ``"meetings"`` or ``"students"`` (Student manager). Without
  it, the template is offered for both.
- ``meeting_types`` lists the types of meetings it prints: ``1`` for Life and
  Ministry Meeting, others by their name. ``"Weekend Meeting"`` stands for this
  name in all languages of the app. Without it, the template prints all types.
- A template that extends another one needs its own lines.

Templates for versions before 2.8 (``.xsl``) don't work any more and have to be
created anew.

Available data
--------------

.. list-table::
   :widths: auto

   * - ``project``
     - The project with its `variables <print_vars>`, e.g.
       ``{{ project.p_congregation }}``.
   * - ``meetings``
     - The meetings with the selected assignments; empty when printing from the
       Student manager.
   * - ``students``
     - The students who are assigned in these meetings. From the Student
       manager: all students; ``selected`` marks those to print.
   * - ``language``
     - Language of the Print templates, e.g. ``en``.

Meetings contain folders and assignments, which can contain further ones. Each of
them offers in addition to its variables:

.. list-table::
   :widths: auto

   * - ``selected``
     - Whether it is selected for printing.
   * - ``kind``
     - ``MNode`` (meeting), ``FNode`` (folder) or ``JNode`` (assignment).
   * - ``level``
     - Nesting level; 0 for a meeting.
   * - ``iter_all()``
     - All folders and assignments below, on any level. A loop over the meeting or
       folder itself returns only the next level.

The filter ``localdate`` writes a date with its weekday in the language of the
Print templates.

.. _print_vars:

Variables
=========

These variables are available in Print templates and in the message of the
`/pages/configuration/mailing`.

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
