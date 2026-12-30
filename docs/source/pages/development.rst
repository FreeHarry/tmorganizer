***********
Development
***********

This page is for developers and translators. The `readme
<https://github.com/FreeHarry/tmorganizer#development>`_ explains the setup, the
quality gate and the project layout.

.. _translating:

Translating
===========

Install `Poedit <https://poedit.net>`_ for the ``.po`` files.

.. list-table::
   :header-rows: 1
   :widths: auto

   * - Part
     - Files
   * - User interface
     - ``src/tmorganizer/locale/<language>/LC_MESSAGES/tmorganizer.po``
   * - Print templates, messages and information texts
     - ``src/tmorganizer/locale/<language>/LC_MESSAGES/templates.po``
   * - Supplied meeting models
     - ``src/tmorganizer/resources/mmodels/*.json``, table ``translations``
   * - Manual and website
     - ``docs/source/locale/<language>/LC_MESSAGES/``

- Never translate variables: words with a leading ``%`` and words in curly
  brackets ``{}``.
- Keep line breaks and the approximate length of the source text.
- Poedit can be used at any time. It updates ``tmorganizer.po`` from the source
  code and ``templates.po`` from the file ``templates.pot``.

After changing English texts, run ``uv run dev/scripts/update_po.py``. It updates
and compiles the ``.po`` files of all parts:

- New texts are untranslated and shown in English.
- Changed texts keep their old translation as a suggestion, which Poedit marks
  as "needs work". They are shown in English until you confirm it.
- Removed texts are deleted; the manual keeps them as unused entries.

Then translate the texts and run it again. The quality gate requires that all
texts of the application and the manual are translated.

Documentation and website
=========================

The website is this manual. It is written in `reStructuredText
<https://www.sphinx-doc.org/en/master/usage/restructuredtext/index.html>`_ and
built with `Sphinx <https://www.sphinx-doc.org/>`_:

.. code-block:: bash

   # Into docs/build/site
   uv run dev/scripts/build_site.py

After changing the English text, update the translation, see `translating`.

The workflow ``docs.yml`` publishes the website with each version tag. It can
also be started by hand on GitHub. In both cases, it runs all tests first. The
Windows build includes a copy of the website as the manual of the program.

Building
========

.. code-block:: bash

   uv run dev/scripts/build_dist.py

It builds the source package, the wheel and a zip file of the website into
``dist/tmorganizer-<version>``; ``--help`` lists flags for single steps. On
Windows, it also builds the executable with
`cx_Freeze <https://cx-freeze.readthedocs.io/>`_ and the installer with
`Inno Setup <https://jrsoftware.org/isinfo.php>`_ 6.3 or later. Third-party files
are downloaded by ``dev/scripts/fetch_assets.py``.

The workflow ``ci.yml`` runs the quality gate on Linux and Windows, builds the
installer and tests it with ``dev/scripts/test_installer.py``. It runs for pull
requests, before the website is published, nightly and by hand
(``gh workflow run ci.yml``), but not with each push. The workflow
``nightly.yml`` tests a new commit up to three times, until it passes.

Releasing
=========

The version is defined only in ``pyproject.toml`` and follows the `Python version
specifiers
<https://packaging.python.org/en/latest/specifications/version-specifiers/>`_.

#. Check that the screenshot is up to date.
#. Bump the version, complete ``CHANGELOG.md`` and its translation, run the
   quality gate, commit and create the annotated tag ``v<version>``. The Claude
   skill ``release`` does this.
#. Push the tag. This runs all tests and publishes the website if they pass.
#. Build the packages on Windows and test the installer.
#. Create the GitHub release for the tag together with the installer and the zip
   file. The TMOrganizer offers the update as soon as the release exists, so
   never create it without the installer.

Versions up to 2.7.4 look for updates on the old website. To reach them, upload
the installer to ``builds/`` there, renamed to
``tmorganizer-<version>-setup-x64.exe``, and set the version in
``builds/latestversion``.
