# Todo
If you have any suggestions or comments, feel free to contact me per mail.

## Roadmap
- Rewrite print functionality with jinja2 templates and html/pdf output.
- Fill Epilog/Prolog automatically with chairman in Print templates.
- Check Auto-Col-Size function on linux.
- Add consistency check. No-Problem-Msg could be: 'No obvious problems found.'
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
- Add `.extern` attribute to `unit.Students`, to distinguish between intern and
  extern students.
- Scheme catalog support in project properties as a pre-selection for assignment
  scheme (e.g. for public talks). Preselected by meeting type.
- Node Manager
  - Check search pattern applied to whole line in node list, not limited by
    single fields.
  - Check selection of columns if all are selected, why selection is removed
    afterwards?
- Use a general name if no meeting is set (`mtyp=0`) on a `MNode`.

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
