# Todo
If you have any suggestions or comments, feel free to contact me per mail.

## Roadmap
- Move to python 3.8 and change to pickle format 5. Raise an error message if an
  old TMOrganizer version will load such a file (increase the database version).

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
- Undo/redo: Currently not really needed especially in accordance to its
  implementation effort.

## Other notes
- Remove temporary code from `core.project.RestrictedUnpickler` at next major
  release.
