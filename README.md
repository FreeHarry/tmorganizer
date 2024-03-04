# TMOrganizer

The TMOrganizer (Theocratic Meeting Organizer) is a private, autonomic
software project that facilitates the scheduling and administration of
theocratic meetings of Jehovah's Witnesses.

## Links

- [Website](https://www.tmorganizer.4hy.de)

## Changelog

Most recent changes are listed in the [Changelog](changelog.md).

Please examine the changes before updating to a new release. Maybe there are
incompatible changes mentioned, which you should keep in mind when upgrading to
a new release.

The changelog is also included within the distribution packages and you can view
it within the documentation of the tool.

## Installing

### Executable

Just copy/rename the `winnt` package to a desired location and work directly
with the executable in it.

### Windows installer

Copy the installer executable from inside the folder `winnt-setup-x64` to a
local folder on your client (if not already there), run the installer and follow
the instructions. After that you can use the tool as any other cli-tool.

The installer will also create a folder in the Windows Startmenu and on the
Desktop. Inside are the shortcuts to the documentation and quick-starters for
each tool.

### Python, pip and virtual environment

To use the tool with an installed Python version just open a command line and
follow instructions below to install the already generated
[Source- or Wheel package](#build-source--and-wheel-packages). Ensure to have
the needed [requirements](#requirements) fulfilled.

``` bash
# Create a new folder (e.g `.pyvenv`) where you want to generate the virtual
# python environment, and enter to it. You can create it at any location you
# want.
cd ~
md .pyvenv
cd .pyvenv

# Create the virtual environment, e.g. named as `tmorganizer`.
python -m venv tmorganizer

# Activate the virtual environment.
tmorganizer/bin/activate

# On Windows, activating is different.
tmorganizer/Scripts/activate

# Install the `tmorganizer` package with `pip` inside the virtual environment.
python -m pip install tmorganizer --find-links $PACKAGE_FILE

# You can now work with the tool ...
tmorganizer --help

# or alternatively with this command.
python -m tmorganizer --help

# After finishing everything, deactivate the virtual environment.
deactivate
```

## Development

Before starting development, checkout the source code from the git-repo and
create your own dev-branch. Ensure to fullfil the needed
[requirements](#requirements) to develop TMOrganizer.

### Requirements

Python version:
- Python >= 3.11

# Own packages in editable mode
-e "${HH_PYTHON_PROJECTS}/var/ablib"
Python packages for running TMOrganizer:
- Python packages: `ablib, psutil, pywin32, wxPython`

Python packages for the development and build process:
- In general: `build, pip, setuptools, cx_Freeze`
- For building the documentation: `sphinx, sphinx-intl, myst-parser`
- Code linting and formatting: `ruff`

External software for the build process:
- [Inno Setup](https://jrsoftware.org/isinfo.php) - a free installer for
  Windows programs.

You can install each python package with `pip` as usual from [PyPI](https://pypi.org).
It is recommended to do this within a virtual python environment.

**Tip:** There is a file `.dev/requirements.txt`, which lists all necessary
python packages for installing it with `pip`. Follow the instructions below
[Development Mode](#development-mode). This will help you to prepare everything
for development TMOrganizer.

### Development Mode

The development mode allows you to implement and test changes iteratively,
before cutting a release and preparing a distribution archive. For more infos
see here in the [setuptools documentation](https://setuptools.pypa.io/en/latest/userguide/development_mode.html).

Follow the steps below to ensure the development environment.

``` bash
# Change the directory into the TMOrganizer project on your client.
cd tmorganizer

# Create a virtual python environment in subdirectory '.venv'. Use the option
# '--clear' if you want to delete the contents of the environment directory,
# before environment creation.
python -m venv [--clear] .venv

# Activate the virtual environment.
.venv/bin/activate

# On Windows, activating is different.
.venv/Scripts/activate

# Install and upgrade all necessary requirements.
python -m pip install --upgrade -r dev/requirements.txt

# Install TMOrganizer in development mode.
pip install --editable .

# Now you have access and you can test the behavior of TMOrganizer corresponding
# to your current development state.
tmorganizer --help

# or alternatively with this command.
python -m tmorganizer --help
```

### Code Styling

The coding style should be in line with the following standards:

- [pep8](https://peps.python.org/pep-0008/)
- [ruff](https://pypi.org/project/ruff/)

The utility `ruff` is helping you to have well formatted python code. The
default settings for it are stored within the `pyproject.toml`. If you are in
[Development Mode](#development-mode) as described above and your current
working directory is pointing to the TMOrganizer directory, just run:

``` bash
ruff check . --fix
ruff format .

# Or both at once ...
echo "[LINT]" && ruff check . --fix; echo "[FORMAT]" && ruff format .
```

### Programming hints

- When working with file paths, use module `pathlib` in favour of module
  `os.path` whenever possible.
- Use pure python libraries wherever possible. Only use other libraries (e.g
  from [PyPI](https://pypi.org)) if really necessary and useful.

### Versioning

The versioning of TMOrganizer must be specified only at one single location,
which is python source file `.\src\tmorganizer\__init__.py` of the repo.

``` python
VERSION = "x.x.x"
```

The versioning format adheres to [PEP 440](https://peps.python.org/pep-0440/).

### Metadata

List of files, which currently contain metadata definitions:
- CHANGELOG.md: Version info, Release date
- src\tmorganizer\__init__.py: Version info, Project name, Package info
- pyproject.toml: General and overall Project info
- setup_nt.py: Project name
- setup.iss: Project name, Executable name, Version info, Author, License file
- doc\source\conf.py: Project name, Copyright, Author, Version info
- src\tmorganizer\config\schemes\*\about_info.html: Copyright, Author
- web\builds\latestversion: Version info
- web\**\*.html: Version info, Release date, Executable paths, Copyright, Author
- *.*: Author, Copyright

### Before start building check the following...

- Are all dependencies up to date?
- Are there no png-files with 'Warning: iCCP: known incorrect sRGB profile'?
- Are there any enabled print/debug messages? Switch it off.
- Is flag 'DEBUG' in 'parsing.py' off?
- Is the following up to date?
  - Version info and Release date
  - Copyright info
  - pyproject.toml (Project info, List of dependencies, ...)
  - Handling of new/updated settings in options-file
  - Translation files (locale, schemes, messages.xml)
  - Documentation (html-files)
  - Inno-Setup install script (.iss)
  - web/sitemap.xml
  - web/images/screenshot*.png
- Is the version string correct?
  - web/home.html
  - web/history.html
  - web/download.html
  - web/builds/latestversion

## Automatized Build

Build all distribution packages collectively and automatized in one single step.
That is the ...
- Documentation,
- Source- and Wheel packages,
- Windows executable package,
- and Windows installer.

The result will be a distribution collection, which encapsulates the different
packages into a single versioned folder (named as `tmorganizer-$VERSION`).

For building the Windows installer you need
[Inno Setup](https://jrsoftware.org/isinfo.php) installed before. It can be
downloaded from its homepage. If it is not installed, building the Windows
installer will be skipped.

Before start, ensure the [version](#versioning) is correctly specified,
especially iy you want to publish the distribution collection later.

After all is prepared, run the automatized build with this command:

``` bash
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
  - `./doc`
  - `./source`
  - `./winnt`
  - `./winnt-setup-x64`

This structure is reflecting the different distribution packages within its
distribution collection.

## Manual Build

The above approach is recommended, but you can also generate the different
distribution packages and the documentation without the builder script -
explicit and separated.

Before executing the commands you have to enter inside the package via the
command line.

``` bash
cd tmorganizer
```

### Build Windows executable package and Windows installer

``` bash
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

``` bash
python -m build
```

The source and wheel package will be generated in the directory `dist`. After it
the intermediate directory `*.egg-info` will appear inside the package.

### Build Documentation

The documentation is written in
[reStructuredText](https://www.sphinx-doc.org/en/master/usage/restructuredtext/index.html)
and [sphinx](https://www.sphinx-doc.org/en/master/index.html) is used for
generate it.

Running one of the commands below is generating a specific part of the html
documentation into the sub directory ``build`` next to the ``make.py``.

``` bash
builddoc gettext
builddoc auto
builddoc html
```

With the following command you can clean the ``build`` directory of the html
documentation again.

``` bash
builddoc clean
```

The generation of the documentation is already included in the build process of
the Windows packages and will be added into these packages.

## Translation guideline

This guideline give you some short practical rules for the translation process.
There are three different categories of files to translate: User interface,
print templates and schemes. For each category you will find here a step by
step list to translate these files.

Please consider especially the important hints at the end of this document!

If you finish the process send the translated files back to the author. He
will integrate it to the TMOrganizer project. Thank you very much!

Currently, this guideline isn't in a finish state and can be incomplete in
some details. In case of obscurities ask/mail the author.

### User interface

1. Download Poedit from https://poedit.net/ and install it.
2. Open the file "TMOrganizer.po" with Poedit
3. Check/Set file properties via the menu item "Catalogue/Properties..."
4. Start translating and don't forget saving :-)

### Print templates

1. Open the file "messages.xml" in your desired text/xml editor
2. Translate the text inside the specific lines for your language in
   consideration of the line length and line breaks of the source language

### Schemes

1. Open the html template files one by one with your desired text/wysiwyg editor
2. Translate the content text in consideration of the line length and line
   breaks of the source language

### Important hints

* Never translate words with a leading dollar sign '$', percent sign '%' or
  words inside curly brackets '{}'. These are variables!
* Use line breaks at the same position and with the same quantity as in the
  source language
* Consider the text length of the source language as well as possible
* And don't forget: You can do it ;-)

---

In case you have any questions, feel free to contact me (Harald Hanöfner).
