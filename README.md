# TMOrganizer

The TMOrganizer (Theocratic Meeting Organizer) is a private, autonomic
software project that facilitates the scheduling and administration of
theocratic meetings of Jehovah's Witnesses.

## Links

- Website on https://www.tmorganizer.4hy.de

## Changelog

Most recent changes are listed in the [Changelog](CHANGELOG.md).

Please examine the changes before updating to a new release. Maybe there are
incompatible changes mentioned, which you should keep in mind when upgrading to
a new release.

The changelog is also included within the distribution packages and you can view
it within the documentation of the tool.

## Installing

### Executable

Just unzip the `*winnt.zip` package to a desired location and work directly with
the executable in it.

### Windows installer

Copy the installer executable `*setup-x64.exe` to a local folder on your client
(if not already there), run the installer and follow the instructions.

The installer will also create shortcuts in the Windows Startmenu and on the
Desktop by default.

## Development

Before starting development, checkout the source code from the git-repo and
create your own dev-branch. Ensure to fulfil the needed
[requirements](#requirements) to develop TMOrganizer.

### Requirements

- Python version
  - Python >= 3.13.4
- Python package dependencies
  - Look into the included `pyproject.toml` file.
- External software for the build process
  - [Inno Setup](https://jrsoftware.org/isinfo.php) - a free installer for
    Windows programs.

### Using uv

It is possible to use [uv](https://github.com/astral-sh/uv) when developing this
project. It is fast, save and convenient, since it includes: Automatic
environment and dependency management, Python version management, deterministic
lockfiles and more. Just clone the repo, and then directly use `uv run
[COMMAND]` for developing and testing.

**Note:** Not all of this project's workflow has been adapted to uv yet (e.g.,
building the distributions). Some parts of this README still reflect the
original pip workflow. When using uv, you're responsible for identifying and
adjusting these parts yourself and to ensure it is installed beforehand.

### Project metadata and versioning

All project metadata, including the version specifier, must be defined in the
[pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/)
file, located in the project root.

The project adheres to the [version scheme](https://packaging.python.org/en/latest/specifications/version-specifiers/)
used for Python software distributions. See some example below:

```
1.0.dev0
1.0a1
1.0b2
1.0rc1
1.0
1.0.post1
1.0.1
```

When releasing a new version, the version specifier must be updated in the
`pyproject.toml`, as well as in the corresponding release notes of the
`CHANGELOG.MD`.

**Note:** When you changed anything in the `pyproject.toml` and you have
installed the project in development mode, you have to perform a
re-installation.

```bash
python -m pip install --editable . --group dev
```

This ensures to have all metadata and dependencies up-to-date during
development.

### Development Mode

The development mode allows you to implement and test changes iteratively,
before cutting a release and preparing a distribution archive. For more infos
see here in the [setuptools documentation](https://setuptools.pypa.io/en/latest/userguide/development_mode.html).

Follow the steps below to ensure the development environment.

```bash
# Change the directory into the TMOrganizer project on your client.
cd tmorganizer

# Create a virtual python environment in subdirectory '.venv'. Use the option
# '--clear' if you want to delete the contents of the environment directory,
# before environment creation.
python -m venv [--clear] .venv

# Activate the virtual environment.
# Linux
source .venv/bin/activate
# Windows
.venv/Scripts/activate

# Install or upgrade all necessary dependencies and enable development mode.
python -m pip install --editable . --upgrade --group dev

# Now you can develop, test and run the tool as you need.
python -m tmorganizer

# After finishing everything, deactivate the virtual environment.
deactivate
```

### Code Styling

The coding style should be in line with the following standards:

- [pep8](https://peps.python.org/pep-0008/)
- [ruff](https://pypi.org/project/ruff/)

The utility `ruff` is helping you to have well formatted python code. The
default settings for it are stored within the `pyproject.toml`. If you are in
[Development Mode](#development-mode) as described above and your current
working directory is pointing to the TMOrganizer directory, just run:

```bash
ruff check . --fix
ruff format .

# Or both at once ...
echo "[LINT]" && ruff check . --fix; echo "[FORMAT]" && ruff format .
```

### Metadata

List of files, which currently contain metadata definitions:
- `**/*.py`: Author, Copyright
- `CHANGELOG.md`: Version info, Release date
- `pyproject.toml`: General Project info
- `setup.iss`: Project name, Executable name, Version info¹, Author, License
  file
- `setup_nt.py`: Project name
- `docs/source/conf.py`: Project name, Copyright, Author, Version info¹
- `docs/source/locale/de/**/*.po`: Project name, Version info, Others
- `src/tmorganizer/__init__.py`: Version info, Project name and info
- `src/tmorganizer/config/schemes/*/about_info.html`: Copyright, Author
- `src/tmorganizer/locale/de/LC_MESSAGES/**/*.po`: Project name, Other
- `web/**/*.html`: Version info, Release date, Paths, Copyright, Author
- `web/builds/latestversion`: Version info

¹Definition is using up-to-date info during the build process.

### Before start building check the following...

- Are all dependencies up to date?
- Are there no png-files with `Warning: iCCP: known incorrect sRGB profile`?
- Are there any enabled print/debug messages? Switch it off.
- Is flag `DEBUG` in `parsing.py` off?
- Is the following up to date?
  - Version info and Release date
  - Copyright info
  - `pyproject.toml` (Project info, List of dependencies, ...)
  - Handling of new/updated settings in options-file
  - Translation files (`locale`, `schemes`, `messages.xml`)
  - Documentation (`html`-files)
  - Inno-Setup install script (`.iss`)
  - `web/sitemap.xml`
  - `web/images/screenshot*.png`
- Is the version string correct?
  - `web/home.html`
  - `web/history.html`
  - `web/download.html`
  - `web/builds/latestversion`

## Automated Build

Build all distribution packages collectively and automated in one single step.
That is the ...
- Documentation,
- Source- and Wheel packages,
- Windows executable package,
- and Windows installer.

The result will be a distribution collection, which encapsulates the different
packages into a single versioned folder (named as `tmorganizer-$VERSION`).

For building the Windows installer you need
[Inno Setup](https://jrsoftware.org/isinfo.php) installed before. It can be
downloaded from its homepage. If not installed, building the Windows installer
will be skipped.

Before start, ensure the [version](#project-metadata-and-versioning) is
correctly specified, especially if you want to publish the distribution
collection later.

After all is prepared, run the automated build with this command:

```bash
cd tmorganizer
buildpkg [$OUTPUT_PATH]
```

The builder script `buildpkg` from the package `ablib`, will build the
distribution collection into the specified `OUTPUT_PATH`, which is by default
the directory `dist-pkg` of the project root. It also generates the
[documentation](#build-documentation) and includes it in the resulting packages
for Windows.

Finally you will have it structured within the `OUTPUT_PATH` as following:
- `tmorganizer-$VERSION`
  - `docs`
  - `winnt`
  - `ablib-<version>-py3-none-any.whl`
  - `ablib-<version>.tar.gz`
  - `tmorganizer-<version>.tar.gz`
  - `tmorganizer-<version>-docs.zip`
  - `tmorganizer-<version>-py3-none-any.whl`
  - `tmorganizer-<version>-setup-x64.exe`
  - `tmorganizer-<version>-winnt.zip`

This structure is reflecting the different distribution packages within its
distribution collection. The `docs` and `winnt` packages are also available as
duplicates in unpacked folders.

## Manual Build

The above approach is recommended, but you can also generate the different
distribution packages and the documentation without the builder script -
explicit and separated.

Before executing the commands you have to enter inside the package via the
command line.

```bash
cd tmorganizer
```

### Build Windows executable package and Windows installer

```bash
python setup_nt.py build
```

The Windows executable package will be generated in the directory `build` and
the installer in the directory `build-setup-x64`.

Within this process the [documentation](#build-documentation) is automatically
generated and will be included in the target packages.

For building the Windows installer you also need
[Inno Setup](https://jrsoftware.org/isinfo.php) installed. Otherwise you will
only get the Windows executable package.

### Build Source- and Wheel packages

```bash
python -m build
```

The source and wheel package will be generated in the directory `dist`. After it
the intermediate directory `*.egg-info` will appear inside the package.

### Build Documentation

The documentation is written in
[reStructuredText](https://www.sphinx-doc.org/en/master/usage/restructuredtext/index.html)
and [sphinx](https://www.sphinx-doc.org/en/master/index.html) is used for
generate it.

Running one of the commands below, is generating a specific part of the html
documentation into the sub directory `build`, next to the `make.py`.

```bash
builddoc docs/make.py gettext
builddoc docs/make.py html
builddoc docs/make.py auto
```

With the following command you can clean the `build` directory of the html
documentation again.

```bash
builddoc docs/make.py clean
```

The generation of the documentation is already included in the build process of
the Windows packages and will be added into these packages.

## Translation guideline

This guideline give you some short practical rules for the translation process.
There are different categories of files to translate. For each category you will
find here a step by step list to translate these files.

First ensure you have `Poedit` downloaded from https://poedit.net and it is
installed on your client.

### User interface

1. Open the files `src/tmorganizer/locale/**/TMOrganizer.po` with `Poedit`.
2. Check/Set properties via the menu item `Catalogue/Properties...`.
3. Start translating and don't forget saving.

### Documentation

1. Run `builddoc docs/make.py gettext`.
2. Open each `source/locale/**/*.po` file that was modified.
3. Start translating and don't forget saving.

### Print templates

1. Open the file `messages.xml` in your desired text/xml editor.
2. Translate the text inside the specific lines for your language in
   consideration of the line length and line breaks of the source language.

### Schemes

1. Open the html template files one by one with your desired TEXT/WYSIWYG
   editor.
2. Translate the content text in consideration of the line length and line
   breaks of the source language.

### Important hints

- Never translate words with a leading dollar sign `$`, percent sign `%` or
  words inside curly brackets `{}`. These are variables!
- Use line breaks at the same position and with the same quantity as in the
  source language.
- Consider the text length of the source language as well as possible.

## Licence

[MIT](LICENSE.txt) © Harald Hanöfner

Bundled third-party software has its own licence:

- Apache FOP: Apache License 2.0
- Saxon-HE: Mozilla Public License 2.0
- Microsoft Visual C++ Redistributable: Microsoft licence terms
- GNU FreeFont (`FreeMono.ttf`): GPL 3 or later, with font exception

---

In case you have any questions, feel free to contact me (Harald Hanöfner).
