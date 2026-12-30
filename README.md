# TMOrganizer

TMOrganizer (The Meeting Organizer) is a desktop application for planning and
managing congregation meetings and student assignments. It combines scheduling,
student management, printing and e-mail notifications in one program and keeps
all data in a local project file.

TMOrganizer is an independent project, free and open source.

![Main window](docs/source/images/screenshot.png)

## Documentation

Everything you need to use the program is in the manual:

- [English](https://freeharry.github.io/tmorganizer/en/)
- [Deutsch](https://freeharry.github.io/tmorganizer/de/)

## Features

- Import meetings from epub files.
- Create further meetings from supplied or your own meeting models.
- Allocate students by drag and drop, with warnings about conflicts.
- Manage students, absences and assignments with their history.
- Print programmes and assignment sheets as PDF, or notify by e-mail.
- Keep all data in one local project file, with automatic backups.

## Installation

Download the installer for Windows 10 or later from the
[latest release](https://github.com/FreeHarry/tmorganizer/releases/latest) and
run it. Details and system requirements:
[Download and installation](https://freeharry.github.io/tmorganizer/en/pages/download.html).

## Support

Report errors and ideas as an
[issue](https://github.com/FreeHarry/tmorganizer/issues) or by e-mail to
support@tmorganizer.4hy.de. Issues are public: never attach project files or
other personal data.

## Development

Requirements: Python >= 3.13.4, [uv](https://docs.astral.sh/uv/) and git. uv
fetches the author's library [ablib](https://github.com/FreeHarry/ablib) from its
GitHub release.

```bash
git clone https://github.com/FreeHarry/tmorganizer
cd tmorganizer
uv sync
git config core.hooksPath dev/githooks   # run the gate before each commit
uv run tmorganizer
```

| Task | Command |
|---|---|
| Quality gate (format, lint, docstrings, types, translations, tests) | `uv run dev/scripts/check.py` |
| Apply format and lint fixes, update the translation files | `uv run dev/scripts/check.py --fix` |
| Single test | `uv run pytest tests/test_x.py::test_y` |
| Fetch the files for the Windows build | `uv run dev/scripts/fetch_assets.py` |
| Update the translations (app, templates, manual) | `uv run dev/scripts/update_po.py` |
| Build the documentation (website and manual) | `uv run dev/scripts/build_site.py` |
| Build all packages into `dist/` (`--help` lists single steps) | `uv run dev/scripts/build_dist.py` |

Building, translating and releasing are described on the page
[Development](https://freeharry.github.io/tmorganizer/en/pages/development.html).

## Project organization

| Path | Purpose |
|---|---|
| `src/tmorganizer/` | Application |
| `tests/` | pytest tests |
| `docs/` | Documentation, also the website |
| `dev/` | [Code style](dev/STYLE.md), [spec](dev/SPEC.md), hooks |
| `dev/scripts/` | Quality gate, build and translation scripts |
| `.claude/`, `CLAUDE.md` | Rules and skills for Claude Code |
| `.github/` | Workflows: quality gate on Linux and Windows, installer test, website |

- Development happens on `main`; each version gets an annotated tag `v*`.
- The quality gate must pass before each commit.
- User-visible changes are listed in the [changelog](CHANGELOG.md), plans in
  [TODO.md](TODO.md).
- Metadata and the version live only in `pyproject.toml`.

## Licence

[MIT](LICENSE.txt) © Harald Hanöfner

Bundled third-party software has its own licence:

- WeasyPrint: BSD 3-Clause; its Windows version also contains Python and
  libraries like Pango and GLib under their own licences
- Microsoft Visual C++ Redistributable: Microsoft licence terms
