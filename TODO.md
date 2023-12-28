# **Todo**
If you have any suggestions or comments, feel free to contact me per mail.

## Roadmap
- Automatically take selected names from the Absence list to the
  Absence-Edit-Dialog when adding new absences.
- Check displaying of absence warnings when allocating/editing etc. Is the
  current behavior properly? What is best default setting in the settings?
- Add a reminder function for important, upcoming events.
- Check removing the registry entries after uninstalling.

## Potential features or ideas
- Allow dynamically time points (weekly, monthly, ...) in Absences.
- Automatic setting of the allocation type based on the existing node
  information and node structure
- Support flexible, user-configurable node parameters with respect to the 
  meeting type. This would be also need the possibility of showing/hiding 
  columns in the the Meeting tree and Node list
- Meeting type selection in the Toolbar in addition to the year choice
- Implement contact-import from csv-files
- Allow parsing/import meetings directly from the text of the jw-website
- Auto-Write html or pdf
  - Defined over template, range, output path (Sub-Dialog?)
  - Optional: At program closing
- Offer Tree model definition in an external text file
- Implement a filter in UserImportDialog when importing contacts
- Edit meetings in the Meeting manager directly
- Allow to re-check (validate) warnings for already allocated assignments or#
  absent students
- Sortable groups and types
- Better error logging for mailing
- Implement/improve logging and debug mode 

## Rejected features
- Undo/redo: Currently not really needed especially in accordance to its
  implementation effort.

## Other notes
- Remove temporary code from `core.project.RestrictedUnpickler` at next major
  release.
