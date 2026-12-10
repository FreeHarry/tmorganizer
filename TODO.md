# Todo

If you have any suggestions or comments, feel free to contact me per mail.

## Roadmap

- Rewrite print functionality with jinja2 templates and html/pdf output.
- Fill Epilog/Prolog automatically with chairman in Print templates.
- Add a consistency check for already allocated assignments. The resulting
  message could be: `No obvious problems found.`
- Separated language selection also for schemes and notification messages.
- Make templates and schemes translatable with gettext, po/mo-files and Poedit.
- Show autocomplete list when typing on name field inside the Name-Edit-Dialog.
  - See https://wxpython.org/Phoenix/docs/html/wx.TextEntry.html#wx.TextEntry.AutoComplete
- Find and replace in Assignment manager.
- Wait for Dropbox sync at closing the tmo-project; show info-message to user.

## Potential features or ideas

- Add a reminder function for important, upcoming events.
- Allow dynamical time points (weekly, monthly, ...) in Absences.
- Support flexible, user-configurable node parameters with respect to the
  meeting type. This would also require the possibility of show/hide columns in
  the Meeting tree and Node list.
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

## Rejected features

- Undo/redo: Currently not really needed, especially in accordance to its
  implementation effort.

## Other notes

- Remove temporary code from `core.project.RestrictedUnpickler` at next major
  release.
