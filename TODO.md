# Todo
If you have any suggestions or comments, feel free to contact me per mail.

## Roadmap
- Rewrite print functionality with jinja2 templates and html/pdf output.
- Fill Epilog/Prolog automatically with chairman in Print templates.
- Check Auto-Col-Size function on linux.
- Add consistency check. No-Problem-Msg could be: `No obvious problems found.`
- Improve behavior if there are pending/incomplete events in the loop when they
  were called with `wx.CallAfter`. If we currently open the app and immediately
  close it again, we got errors when accessing objects from CallAfter-Callable's
  during the app is closing (after `self.Destory()`). Maybe a different approach
  is necessary. Maybe own CallAfter-Threads which we can close safely when
  finishing the app.
- Code refactoring
  - Use new `pathlib` instead of `os.path`.
  - Improve doc strings and add type hinting.
- Check if the generation of the documentation can be automatized/integrated in
  the main-build process.
- Add templates for `public talks` and for the `service schedule`.
- Separated language selection also for schemes and notification messages.
- Make templates and schemes translatable with gettext, po/mo-files and Poedit.
- Show autocomplete list when typing on name field inside the Name-Edit-Dialog.
  - See https://wxpython.org/Phoenix/docs/html/wx.TextEntry.html#wx.TextEntry.AutoComplete
- Adapt development and build process
  - Support relative environment `.venv`.
  - Auto-update Inno-setup version string.
  - Create overall `buildpkg` script?
  - Improve `README.md`.
  - Add `ablib` to `dist-pkg` when building the packages.
- Find and replace in Assignment manager.
- Auto-update
  - Download and install automatically.
  - Show changelog after update was successful.
- Check for cloud application in process tasks to avoid connecting inside cloud
  root if cloud app is not running or was crashed.
- Show the speaker's name of public talks in the Topic catalog.
- Allow setting topics at Assignment-Dialog.
- New template for Public talks.
  - Show the Telefon-Nr. of the speaker on the PDF print.
- Support multiple selection of Print templates while printing.
- Add Public talks for year 2025.

## Potential features or ideas
- Add a reminder function for important, upcoming events.
- Allow dynamical time points (weekly, monthly, ...) in Absences.
- Support flexible, user-configurable node parameters with respect to the
  meeting type. This would also require the possibility of show/hide columns in
  the Meeting tree and Node list.
- Meeting type selection in the Toolbar in addition to the year choice.
- Implement contact-import from csv-files.
- Allow parsing/import meetings directly from the text of the jw-website.
- Auto-Write html or pdf
  - Defined over template, range, output path (Sub-Dialog?)
  - Optional: At program closing
- Offer Tree model definition in an external text file.
- Implement a filter in UserImportDialog when importing contacts.
- Edit meetings in the Meeting manager directly.
- Allow to re-check (validate) warnings for already allocated assignments or
  absent students.
- Sortable groups and types.
- Add an automatic Epub-downloader for testing purpose.
- Show an quick info about the last common assignments on the counter inside the
  Allocation-Dialog.

## Rejected features
- Undo/redo: Currently not really needed, especially in accordance to its
  implementation effort.

## Other notes
- Remove temporary code from `core.project.RestrictedUnpickler` at next major
  release.
