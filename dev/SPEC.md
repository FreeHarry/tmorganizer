# Spec

## Purpose

- Desktop app (wxPython) to schedule and administer congregation meetings
  and their student assignments. (proposed)
- Users: whoever plans the assignments; works offline. (proposed)

## Modules

- `__main__` / `launcher`: entry point `tmorganizer`; starts `ui.mainwin`.
- `conf`: constants, option defaults, active project `conf.p`.
- `i18n`, `imglib`: translations; icons and bitmap bundles.
- `core.units`: nodes (`MNode` meeting, `FNode` section, `JNode` part) and
  `Student`.
- `core.sets`: collections of meetings, students, models, blockers.
- `core.agents`: `Allocator`, links a student to a node.
- `core.project`: project file (`.tmo`, zipped pickle), versions, upgrades.
- `parsing`: epub workbooks → meeting nodes (`models_2016`, `models_2024`).
- `printing`: XML + XSL-FO (Saxon, FOP) or Jinja templates → PDF.
- `mailing`: e-mail notifications via SMTP; password in keyring.
- `utils`: helpers (`ubase`), file import/export, variable replacer,
  threads, Windows auto-update.
- `ui`: main window, panels, lists, trees, drag and drop, dialogs, managers;
  only `ui` imports `wx` at module level.

## Data flow

- Epub → `parsing` → `MNode`s → `core.sets` in `conf.p` → saved `.tmo`.
- Student list or tree drag → `Allocator` → `AllocDialog` → node names.
- Nodes → `printing` → PDF; nodes → `mailing` → SMTP and iCalendar.
- Contacts (CSV, vCard) → `utils.fileio` → students.

## Decisions

- Project file stays a zipped pickle for backward compatibility. (proposed)
- Meeting model keys are user names (str); built-in types are ints.
  (proposed)
- Printing tools (Saxon-HE, FOP) are bundled, fetched by
  `dev/fetch_assets.py`. (proposed)
- Tests run headless (Xvfb), fake modal dialogs and block writes outside
  temp dirs. (proposed)
