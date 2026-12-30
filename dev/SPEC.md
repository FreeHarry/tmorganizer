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
- `i18n`: installed languages and their names, gettext domain of templates,
  error texts for log and user.
- `templating`: Jinja environment per language; renders schemes, texts and print
  templates; reads the purpose of the latter.
- `core.units`: nodes (`MNode` meeting, `FNode` section, `JNode` part) and
  `Student`.
- `core.sets`: collections of meetings, students, models, blockers.
- `core.mmodelfile`: meeting models as JSON files, to share them and to supply
  some with the app (`resources/mmodels`).
- `core.agents`: `Allocator`, links a student to a node.
- `core.project`: project file (`.tmo`, zipped pickle), versions, upgrades.
- `parsing`: epub workbooks → meeting nodes (`tpmodels_2016`, `tpmodels_2024`).
- `printing`: Jinja templates (`templates/print/`) → html → PDF by WeasyPrint,
  which runs as a subprocess.
- `mailing`: e-mail notifications via SMTP over SSL; password in keyring.
- `utils`: helpers (`ubase`), file import/export, keyring and permissions
  (`admin`), update check (`asynchro`), Windows auto-update.
- `ui`: main window, panels, lists, trees, drag and drop, dialogs, managers,
  `panels.nodepanel` (node commands shared by schedule and model editor),
  icons (`ui.imglib`, an `ImageLibrary` of `resources/images`); holds the
  visible wx parts, except some message and file dialogs in `core.project`,
  `printing` and `mailing`.

## Data flow

- Epub → `parsing` → `MNode`s → `core.sets` in `conf.p` → saved `.tmo`.
- Model file ↔ `core.mmodelfile` ↔ meeting models in `conf.p`.
- Student list or tree drag → `Allocator` → `AllocDialog` → node names.
- Nodes → `printing` → PDF; nodes → `mailing` → SMTP and iCalendar.
- Contacts (CSV, vCard) → `utils.fileio` → students.
- Project → `utils.fileio` → CSV files for NW Scheduler.
- GitHub releases → `utils.asynchro` → `utils.auto_update` → installer.
- `docs/` → `dev/scripts/build_site.py` → `docs/build/site` (en, de) → GitHub
  Pages (on version tags) and the Windows build (`dev/scripts/build_dist.py`).

## Decisions

- Project file stays a zipped pickle for backward compatibility; a restricted
  unpickler loads it.
- Code names a meeting model `mmodel`, a tree parser model `tpmodel` and a wx
  data model `dvmodel`.
- Meeting model keys are user names (str); built-in types are ints. A copied
  model keeps the type of its original.
- Model files are JSON, not pickle, as those of others can't be trusted.
- Texts in model files are plain; an optional table `translations` in the header
  translates them by text and language. Supplied models are written in English
  and translated into all languages of the app; exports have no table.
- A project keeps the name of a supplied model in one language, so print
  templates accept all of them.
- Print templates state their target and meeting types in the file; without,
  they suit everything.
- WeasyPrint is a dependency; Windows uses its bundled program instead.
- Models of other users are not translated automatically, as the app works
  offline; the model editor is enough.
- Print templates can't load files from the network.
- Tests run headless (Xvfb), fake modal dialogs and block writes outside
  temp dirs.
- The website is the manual; the app bundles a snapshot of it and opens the
  website only if the snapshot is missing.
- Releases and installers are on GitHub.
