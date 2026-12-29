# Todo

If you have any suggestions or comments, feel free to contact me per mail.

## Roadmap

- Fill Epilog/Prolog automatically with chairman in Print templates.
- Add a consistency check for already allocated assignments. The resulting
  message could be: `No obvious problems found.`
- Separated language selection also for schemes and notification messages.
- Show autocomplete list when typing on name field inside the Name-Edit-Dialog.
  - See https://wxpython.org/Phoenix/docs/html/wx.TextEntry.html#wx.TextEntry.AutoComplete
- Find and replace in Assignment manager.
- Wait for Dropbox sync at closing the tmo-project; show info-message to user.
- Support macOS, once the repository is public (free Mac runners):
  - Add `macos-latest` to `ci.yml`, with `brew install pango` for WeasyPrint. If
    Python doesn't find `/opt/homebrew/lib`, set `DYLD_FALLBACK_LIBRARY_PATH`,
    also in `printing.get_converter`.
  - Drag and drop: `ScheduleTree.begin_drag` starts a blocking drag inside the
    native one; try `start_mouse_drag` as for GTK.
  - Menu bar: standard wx ids for Settings, About and Exit.
  - Check `Ctrl` (`Cmd` on macOS), function keys, `Delete` and the `.ico` icon.
  - Cloud check: add the process names of macOS to `general/cloudDirs`.
  - Look and drag and drop need a person with a Mac; CI can upload screenshots.
  - Run from source first; an `.app` needs signing and notarization.

## Potential features or ideas

- XML export of the selected data, independent of printing.
- Add a reminder function for important, upcoming events.
- Allow dynamical time points (weekly, monthly, ...) in Absences.
- Support flexible, user-configurable node parameters with respect to the
  meeting type. This would also require the possibility of show/hide columns in
  the Meeting tree and Node list.
- Allow parsing/import meetings directly from the text of the jw-website.
- Auto-Write html or pdf
  - Defined over template, range, output path (Sub-Dialog?)
  - Optional: At program closing
- Implement a filter in the import dialog of the Student manager.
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
