# Spec

## Purpose

- Desktop app (wxPython) to schedule and administer congregation meetings
  and their student assignments.
- Users: whoever plans the assignments; works offline, except for e-mail,
  update and cloud checks.

## Modules

- `__main__` / `launcher`: entry point `tmorganizer`; starts `ui.mainwin`.
- `conf`: constants, option defaults and upgrades, translation setup, active
  project `conf.p`.
- `i18n`: installed languages and their names, gettext domain of templates.
- `templating`: Jinja environment per language; renders schemes and texts.
- `core.units`: nodes (`MNode` meeting, `FNode` section, `JNode` part) and
  `Student`.
- `core.sets`: collections of meetings, students, models, blockers.
- `core.agents`: `Allocator`, links a student to a node.
- `core.project`: project file (`.tmo`, zipped pickle), versions, upgrades.
- `parsing`: epub workbooks → meeting nodes (`models_2016`, `models_2024`).
- `printing`: Jinja templates (`templates/print/`) → html → PDF by WeasyPrint,
  which runs as a subprocess.
- `mailing`: e-mail notifications via SMTP over SSL; password in keyring.
- `utils`: helpers (`ubase`), file import/export, keyring and permissions
  (`admin`), update check (`asynchro`), Windows auto-update.
- `ui`: main window, panels, lists, trees, drag and drop, dialogs, managers,
  `panels.nodepanel` (node commands shared by schedule and model editor),
  icons (`ui.imglib`, an `ImageLibrary` of `resources/images`); holds the
  visible wx parts, except some message and file dialogs in `core.project`,
  `printing`, `mailing` and `utils.ubase`.

## Data flow

- Epub → `parsing` → `MNode`s → `core.sets` in `conf.p` → saved `.tmo`.
- Student list or tree drag → `Allocator` → `AllocDialog` → node names.
- Nodes → `printing` → PDF; nodes → `mailing` → SMTP and iCalendar.
- Contacts (CSV, vCard) → `utils.fileio` → students.
- Project → `utils.fileio` → CSV files for NW Scheduler.
- GitHub releases → `utils.asynchro` → `utils.auto_update` → installer.
- `docs/` → `dev/scripts/build_site.py` → `docs/build/site` (en, de) → GitHub
  Pages (on version tags) and the Windows build (`setup_nt.py`).

## Decisions

- Project file stays a zipped pickle for backward compatibility; a restricted
  unpickler loads it.
- Meeting model keys are user names (str); built-in types are ints.
- WeasyPrint is a dependency; Windows uses its bundled program instead.
- Print templates can't load files from the network.
- Tests run headless (Xvfb), fake modal dialogs and block writes outside
  temp dirs.
- The website is the manual; the app bundles a snapshot of it and opens the
  website only if the snapshot is missing.
- Releases and installers are on GitHub.
