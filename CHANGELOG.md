# Changelog

All notable changes to TMOrganizer will be documented in this file.

## [Unreleased]

### Added
- Search field for filtering topics in the Topic catalogue.
- Data export into Csv-files, for importing them later in [NW Scheduler](https://nwscheduler.com/how-to/getting-started/import-from-csv).
- Print template 'Weekend Meeting A4'
  - Remove the speaker's phone number.
  - Add the speaker's congregation info.
- Language menu on each page of the documentation.
- User interface in Portuguese and Turkish.
- Edit meeting models directly in the model manager.
- Share meeting models as files; some common ones are supplied.
- Print templates define their purpose; only suitable ones are offered.

### Changed
- Website, downloads and update check moved to GitHub.
- More general description of the project: "The Meeting Organizer".
- Icons are SVG graphics now, also in the manual; sized by the system font.
- Window sizes and column widths follow the system font (dialog units).
- The details window is narrower when it is next to the assignment list.
- Colours follow the system theme (light or dark), also on Windows. A switched
  system theme is used after a restart.
- After a theme or language change (in the settings or the system) a message
  offers to restart now. It waits until no process is running and no dialog is
  open.
- New option to use the system, light or dark theme.
- Improve build process for the package and the documentation.
- Handle the version specifier and the development dependencies also within the
  `pyproject.toml` file.
- Documentation theme changed to [furo](https://pradyunsg.me/furo).
- Update documentation and add project logo.
- Rename `doc` to `docs`, to follow the python package guidelines.
- Adapt to Python 3.14.
- PDFs are created by WeasyPrint; Java is no longer needed for printing.
- The licence is MIT now, instead of the freeware licence.
- Icons and plain text replace special symbols; British spelling.
- Download VC_redist, WeasyPrint and test epub files if missing.
- More German texts in shared dialogs; ablib translates them now.
- E-mail texts use variables like '{{ n_name }}'; own texts are reset.
- The bundled manual equals the website, with a language menu on each page.
- Student manager: choose the print template, also from the own ones.
- Context menus show the print commands directly, without a submenu.
- Paste dialogs reopen with their values if the position isn't allowed.
- Error messages for users are translated.
- Packages never contain `.env`, `*.pem` or lock files.

### Removed
- 'Save as XML file', the converter setting and own '.xsl' print templates.
- Start with `python src/tmorganizer`; use `uv run tmorganizer`.

### Fixed
- Fix merging students of another project into the current one.
- Fix upgrading meeting models of projects older than version 1.12.1.
- Fix a crash when importing a workbook epub file without a title.
- Fix conflict warnings for kept names, if only new ones should be checked.
- Fix a crash when editing several parts with different studies.
- Keep the end date of absences when upgrading projects older than 1.7.
- Fix too small or clipped windows, dialogs, columns and fields on Linux.
- Fix an error on Linux when dragging a student onto an assignment.
- Show the details window while dragging on Linux. It is semi-transparent
  and follows the theme on all platforms.
- Dragging doesn't stop, if the mouse is moved fast into the drag window.
- The drag window shows, if the drop is allowed or blocked. The cursor stays
  unchanged.
- Fix a wxGTK assertion when selecting a meeting tree item.
- Cancel dragging on Linux, if the meeting tree was updated meanwhile.
- Don't call the GUI from the notify thread.
- Pane captions use readable text colours with light GTK themes.
- Drag and drop within the meeting tree works also on Linux (e.g. for swapping
  assignments).
- Fix the invisible text cursor in the Project properties on dark themes.
- Fix unreadable selected text in the Project properties and the mail format
  editor.
- Fixed an issue where changes to only the topic number were ignored in the
  Assignment-Edit-Dialog.
- Fix broken import of 'Google Csv-files' in Student manager.
- Fix opening of old databases (version < 1.7) that already have parts of a
  newer data structure.
- Fix sorting issue on list views.
- The password tooltip in the settings names the right storage place.
- Ctrl+P works in the managers; shortcuts without function aren't shown.
- Shortcuts and context menus open only once on Linux.
- Keeping the clipboard content at exit failed on Windows with
  'OleFlushClipboard'.
- Untranslated theme option in the settings.
- No error dialog at each start if the system locale of the language is missing.
- Add new meetings: 'Every' instead of 'All' in the pattern.
- Print status window can be closed when opened from a manager.
- Print dialog: wrong icon of the assignment types before a selection.
- A failed save no longer damages the project file.
- Fix a crash when upgrading old projects.
- Fix the topic numbering in the speaker export.
- Fix the update check failing again after a successful retry.
- Fix the year check when importing workbook epub files.
- Fix printing without the status window and with ignored colors.
- Failed e-mails are no longer marked as notified; fix the SMTP port.
- A new project closes the open one; multi-allocate with an empty list.
- The drag window marks students who are not in the student list.
- No empty 'Allocate new' entry when dropping on an unnamed assignment.
- Renamed or deleted meeting models keep no orphan blockers.
- The blocker overwrite query names the meeting type, not its number.
- Absences: keep comments of added students; 'Select all' applies.
- Topic search no longer marks a real topic as mixed value.
- Readers stay readers when allocated or replaced in the name editor.
- New assistant types in the project properties are active.
- Clearing a print output path removes it; close dialogs properly.
- Printing deletes no folders; saving asks to overwrite; errors keep old PDFs.
- Minor bugfixes and stability improvements.
- Project info: German window showed a wrong number of assistant types.
- 'Set defaults' in the mail format editor restores also the subject.
- Escape special characters in calendar entries (.ics) and fold long lines.
- Closing no longer discards the changes if saving failed.
- Save as: keep dots in the name; upper and lower case matter on Linux.
- Project files can't run foreign code; access check for names with '[ ]'.
- Import from another project shows reading errors.
- Portuguese workbooks: detect more studies and talks with the audience.
- Editing several blockers or absences on Linux no longer moves them to today.
- Weekly pattern for new meetings no longer skips the last week.
- Edit several assignments: keep assistant types, gaps and notifications.
- Settings keep numbers above 100, e.g. the warning period.
- Clearing the selected name removes the assistant, too.
- A changed allocation note alone can be saved.
- Deleting meeting models no longer loses meetings at the same time.
- Correct wording of some English messages.

## [2.7.4] - 2025-02-01

### Added
- Auto-update implemented for MS-Windows. It will automatically download and
  install the new version if needed.
- Change update check interval to once per day.

### Changed
- Processing of Print templates is done fully within a temporary directory,
  including generated PDF-Files.
- Upgrade to Apache FOP 2.10.
- Upgrade to Saxon-HE 12.5.

### Fixed
- Minor bugfixes and stability improvements.

## [2.7.3] - 2025-01-31

### Changed
- Improve build process for the package and the documentation.
- Use 'ruff' as linter and formatter.
- Some optimizations in consideration to Python >= 3.12.
- Upgrade to Python 3.13.1 and wxPython 4.2.2.
- Code refactoring.

### Fixed
- Multiline text overflow while printing with Print template 'LMM Agenda A4'.
- Assignment detection while parsing epub-files is overdetermined in rare
  situations.
- Invalid escape sequences in string literals in relation to a SyntaxWarning in
  Python >= 3.12.
- Decreasing the minutes in the input field 'Length' of the
  Assignment-Edit-Dialog does not work properly.
- Linter warnings.
- Minor bugfixes and stability improvements.

## [2.7.2] - 2024-04-06

### Added
- New default Print template 'Weekend Meeting A4'.
- Show a detailed list of assignment info per topic selection in the Topic
  catalog.
- Allow title change via default topics in the Allocation dialog.
- Add support for the import of student data out of 'Google Csv-files' and
  'Outlook Csv-files' in the Student manager.
- Improved check for write permissions in cloud folders. It is now possible to
  specify a cloud application filter to check whether the cloud process is
  running.

### Changed
- Improve development and build process. Update 'README.md'.
- Refined filter ranges in Assignment manager.

### Fixed
- Meeting context is not updated after a meeting model was saved via the Meeting
  tree.
- Wrong time representation in Print templates for some languages.
- SSL certificate verification failed at update check with the message: 'Unable
  to get local issuer certificate'.
- Minor bugfixes and stability improvements.

## [2.7.1] - 2024-02-25

### Added
- The title-id can be shown for assignments, if a title was assigned via the
  Topic catalog. This is configurable in the Settings.
- Add assignment attribute 'title_id'.
- New assignment-specific variable 'n_title_id' for printing.

### Changed
- Update project database to version 1.12.1.

### Fixed
- Minor bugfixes and stability improvements.

## [2.7] - 2024-02-19

### Added
- Topic catalog implemented (usable e.g. for public talks). It is manageable via
  the project properties. Defined topics are available when creating and editing
  assignments.
- Allocations of default topics are accessible via Menubar.
- Add student attributes 'congregation' and 'extern' to distinguish between
  intern and extern students (from another congregation).
- Allow to switch between intern and extern students within all relevant views
  and dialogs.
- Support adding new students directly from inside the Assignment-Edit-Dialog
  and Name-Edit-Dialog.
- Double click on the arrow between the dates in the Blocker-Edit-Dialog and
  Absence-Edit-Dialog will copy the start date to the end date field.
- Unspecific meeting type blocker is sensitive to all types of meetings.
- New student-specific variables 's_congregation', 's_extern' and 's_extern_str'
  for printing.
- Filter patterns are now verify the combined value of the cell objects content,
  related to the selected columns. This applies for all filter fields of the
  application.
- Meeting context selector in the Assignment manager.

### Changed
- Column 'Meeting' added into the Assignment manager and Assignment list.
- Upgrade to Python 3.11.7.
- Update project database to version 1.12.0.

### Fixed
- Unfilled columns for 'Counter' and 'Last date' within the Study-Edit-Dialog.
- Unexpected search when opening the search menu in the Main view.
- Filtering in Allocation list stops working, after reopen a project within the
  same session.
- Various optimizations and partial code refactoring.
- Minor bugfixes and stability improvements.

## [2.6] - 2023-12-17

### Added
- Support new L&M meeting workbook format for 2024 upwards.
- Enhanced the Epub-Parser.
- Extract the study point out of the LDM-Schedule and make it editable in the
  Study-Edit-Dialog.
- Manage the study names for the new publication 'lmd' in the project
  properties.
- Print templates adjusted.
- New node-specific variable 'n_study_point' and 'n_study_name' for printing.

### Changed
- Upgrade to Python 3.11.7.
- Update project database to version 1.11.0.

### Removed
- Outdated Print template "LMM Assignment sheet A6 (S-89 fill out)".

### Fixed
- Too big font size in some info dialogs.
- Minor bugfixes and stability improvements.

## [2.5] - 2023-10-30

### Added
- Meeting context selector in Main view.
- New checkbox 'Family name first (before the first name)' on the tab 'Display'
  of application settings.
- Failed Email-Notifications are listed by name at the end of the notification
  report.
- New context menu entry 'Copy assignments to clipboard' of the Meeting tree and
  the Assignment manager.

### Changed
- The default email password in the application settings is now stored in the
  user config directory instead of the temp-directory. If you use it, be aware
  to have a secure user profile on the machine where TMOrganizer is running.
- The counter of common assignments is now visible on all panels and dialogs
  when editing participants for assignments. The tooltip of the counter shows
  also the date of the last common assignment.
- Show all common assignments within the list of the Name-Edit-Dialog, instead
  of showing only the last one.
- Use Saxon-HE processor instead of outdated Xalan processor for internal XSLT
  transformations.
- Search bar in Main view is stretchable.
- Improved building process of distribution packages.
- Switch from 'wx.lib.agw.aui' to 'wx.aui' internally.
- Support having meetings at the same date and time, if type is different.
- The Installer contains now the Microsoft Visual C++ 2022 Redistributable
  Package.
- Partial code refactoring.
- Upgrade to Python 3.11.6 and wxPython 4.2.1.
- Update project database to version 1.10.0.

### Removed
- Html-Help manual in chm-format. The help manual is now provided as pure Html
  and is shown within the webbrowser.

### Fixed
- Invalid results when filtering the Student list of the Main view via the
  Advanced filter dialog.
- Uncorrected soft hyphens in epub files interrupt the text flow.
- Search menu on search control of the Main view is not shown correctly on
  Linux.
- Wrong selection on the selection dialog if all items are selected.
- Adding new meetings can accidentally overwrite existing meetings.
- Time control field shows sometimes incorrect results, depending on input
  behavior.
- Minor other bugfixes and stability improvements.

## [2.4] - 2020-09-16

### Added
- Report the version info of the TMOrganizer in the Project info window.
- Implement 'Yes to All' and 'No to All' confirmation buttons for already
  notified students in Email-Notifications.

### Changed
- The Print dialog will now remember all last selection combinations in an
  internal selection history.
- Improved identification of the numbering for conversation assignments on 'LMM
  Assignment sheets'.
- Extensive code refactoring.
- More consistent internal method and variable naming.
- Improve internal module and package documentation.
- Update project database to version 1.9.0.

### Fixed
- LM-Meeting import fails because of breaking tree model matching when parsing
  epub files. Miss-matching weeks now are rejected silently without an error.
- Saving a project isn't possible if cloud checking is enabled and if the path
  filter does not match the project path.
- Wrong position of the indicator 'Conductor/Reader' (e.g. in Ministry weeks)
  when printing via the Default Print templates.
- Other minor bugfixes and improvements.

## [2.3] - 2020-04-06

### Changed
- The website is now available via 'https'. Also the links within the
  TMOrganizer are changed to 'https'.
- Implement improved logging and debug mode internally.
- Help manual updated and optimized.

### Fixed
- Failing language detection when importing epub files if the internal language
  identifier in the epub file is wrong.
- LM-Meeting import fails because of a inadequate determination/recognition of
  single weeks in epub files.

## [2.2.post2] - 2019-08-03

### Fixed
- Unexceptional cancellation when sending email notifications due a bug in the
  programming language Python 3.7 itself.

## [2.2] - 2019-07-31

### Added
- New checkbox 'When swapping assignments' on the tab 'Warnings' of application
  settings.
- Printing 'LMM Assignment sheets': All assignment titles inside the section
  'Apply yourself to the field ministry' will be printed together with the
  positioning-id of the assignment.

### Changed
- Show a dialog instead a menu when swapping assignments and allow the user to
  select which assignment attributes she/he wants to exchange.
- Some checkboxes on the tab 'Warnings' of application settings were renamed.

### Removed
- Checkbox 'Show always a selection menu after drag and drop swapping' and 'Ask
  while swapping assignments' on the tab 'Display' of application settings.

### Fixed
- Wrong dialog page opened when auto-showing notes in the project properties at
  application start.
- Auto-including the study at assignment swapping without the possibility for
  excluding it.
- Confusing save status in the toolbar if no write permissions available.
- Other minor bugfixes and improvements.

## [2.1.1] - 2019-02-09

### Changed
- Allow importing meeting books if they have less meetings than weeks of the
  specific month. It can be necessary when the week of the Memorial is omitted.

## [2.1] - 2018-12-22

### Added
- When inserting new absences in the Absence list already selected names are
  taken as preset into the Edit-Dialog.
- Implement a new automatic for allocating the assignment type during the import
  of L&M meetings from epub files. It is based on the specific language of the
  epub file, the assignment position inside the node structure and the
  assignment content.
  When opening an project first time with this version the existing types of all
  assignments will be re-determined and updated according this automatic.
- New Print template 'LMM Assignment sheet A6 (S-89 fill out)'. It can be used
  to fill out the original form sheet S-89. To ensure that this works properly,
  it is important to have set the right assignment types.
- Three new standard assignment types: 'Prolog', 'Epilog', 'Song'.

### Changed
- Absent students are now permanently blocked for allocating.
- Output of study from Print template 'LMM Assignment sheet A6' removed. It
  follows now the convention from the original sheet.
- The installer does check if the system architecture is 64-bit. Otherwise it
  will cancel the installing process.
- The installer removes created registry entries properly during uninstall.
- Some gui enhancements.
- Update project database to version 1.8.0.

### Removed
- Checkbox 'Student absences' on the tab 'Warnings' of application settings.
  Student absences are now permanently blocked for allocating.

### Fixed
- Other minor bugfixes and improvements.

## [2.0] - 2018-12-12

This release will support also the changes of the Live-And-Ministry-Meetings for
the year 2019. Please note, that already imported meetings from year 2019 have
to be imported again.

### Added
- Support L&M meeting changes for 2019 and extracting the study from
  Live-And-Ministry-Meetings.
- New tab 'Studies' on the Properties dialog.
- New category for distinguish different types of assistants. Currently the
  types 'Standard' and 'Reader' are implemented by default.
- New manager for meeting blockers. It is possible to add blockers for meetings
  they do not already exist.
- Improved Multi-Allocate mode. It is now possible to switch between
  'Ignore/Respect/Show warnings'.
- When selecting a student in the Student manager detailed info is shown on a
  right side panel.
- The last selection priority in the Print dialog ('Single nodes' or 'Meetings')
  is saved per chosen print template.
- Additional print template for the assignment card that prints also
  the scheme info.
- New node-specific variables 'n_study_src', 'n_study_id' for printing.

### Changed
- Adaptions for supporting the L&M meeting changes for 2019.
- Redesign of the Assignment-Edit-Dialog for improving the accessibility and
  handling.
- Redesign of the tab 'Categories' on the Properties dialog.
- Redesign of the Advanced filter dialog for the Allocation list.
- Enhanced controlling of the selection of assistants in the Allocation dialog.
- Improved handling in Absence manager. Students of existing absences can now
  modified too.
- Quick-Allocate renamed to Multi-Allocate.
- Prevent to open closed folders in Meeting Tree while drag-and-drop operations
  in the meeting were blocked.
- Adaptation of Print templates to the LMM-changes.
- The node-specific variable for querying blockers at printing is now split
  into two variables 'n_mblocker' and 'n_mblocker_comment'.
- Various gui enhancements.
- Extensive code refactoring and improving.
- Starting from this version only 64-bit is supported.
- Update project database to version 1.7.0.

### Removed
- Side panel with Studies from Student manager.
- Automatic study allocation.
- Automatic assignment type allocation.
- Definition of Simple-Text-Messages for email-notifications.
- Standard assignment types 'Chairman', 'Prayer', 'Reader' and 'Assistant'. They
  are now non-default.
- Student-specific variables 's_smode', 's_smode_str', 's_lstudies' for
  printing.
- Node-specific variables 'n_sdone', 'n_edone' for printing.

### Fixed
- Fix bug 'unknown encoding: idna' while update check is running.
- Other minor bugfixes and improvements.

## [1.7.4] - 2017-12-03

### Added
- Default Print templates available in Turkish language.

### Changed
- The Print dialog is now enhanced with the line 'Filter'. With it you can
  determine, whether whole meetings or only single nodes (in accordance with
  the selection) to be printed with the chosen Print template.
- Optimizations at the Print templates and one new Print template 'UNI List A4'.

### Fixed
- Bugfixes and minor improvements.

## [1.7.3] - 2017-11-19

### Fixed
- Bugfixes and minor improvements.

## [1.7.2] - 2017-07-30

### Changed
- Before retrying the checking for write permissions, the project will be
  reloaded automatically.
- Better distinction between the status symbols while selecting studies
  (Normal, Locked, Open, Reserved).

### Fixed
- Minor bugfixes.

## [1.7.1] - 2017-07-23

### Changed
- In the Student manager it is now possible to reserve a specific study
  explicit for the next allocation.
- Update project database to version 1.6.0.

### Fixed
- Minor bugfixes.

## [1.7] - 2017-07-17

### Added
- New function for checking the write permissions when working inside a cloud
  folder.
  - You can activate the check in the settings. It prevents multiple users from
    editing the same file at the same time and considerable minimizes the
    risk of data loss. For further information see the user manual.
  - The current write permissions can be inquired over a new button in the
    Toolbar.
- It is now possible to set a project-independent user name available over
  the Toolbar. This name is used on printings, at email-notifications and
  during the checking of write permissions.
- New menu entry 'Info/User directory'. From now on all user-specific files are
  saved into this directory (and no longer into the application directory),
  e.g. the Settings and self-made Print templates.
- With the new operation 'Swap' within the context menu of the Meeting tree it
  is possible to swap the students of two selected assignments against each
  other. Swapping via drag-and-drop is still supported.

### Changed
- Enhanced differentiation of the student mode in the Student Manager: Active,
  Passive, Archived.
- Passive students can be shown or hidden in the Student list of the Main view.
- The option 'Allocations as assistant should be taken into account' in the
  Student list of the Main view was moved into the advanced filter and
  control options.
- The Print dialog enables to define optionally a specific output path for
  each Print template (right mouse click on the template).
- Enhancements in the Settings.
  - New option: 'General/Check write permissions in cloud folders'.
  - Changed option: 'Print/User templates'; relative paths now refer to the
    User directory.
  - Changed option: 'Print/Converter'; relative paths now refer to the User
    directory and the Application directory.
- The backup automatic (if activated) now generates only one single
  subdirectory instead to emulate the whole path into the backup root.
- An info to the last revision is saved into the TMO-Project.
- Improved fault tolerance and precision within the Epub-Parser.
- Update project database to version 1.5.0.

### Fixed
- Minor bugfixes and optimizations.

## [1.6] - 2017-05-30

### Added
- The correlation between the assignment type and the study category can be set
  explicit by a new dialog. It makes the allocation behavior transparent and
  controllable. This dialog is accessible over
  'Menu/Project properties/Categories/Study allocation settings'. At first time
  you start this version, it is recommended to check and maybe correct the
  default of this setting.

### Changed
- Information within the Statusbar are more clearly.
- Enhanced Update info dialog.
- The path for saving the email password in the local user directory is now
  encrypted as well.
- Improved display of the study; also for two class rooms (Default Print
  template 'LMM Agenda A4').
- Better structured option file format.
- Update project database to version 1.4.0.
- More exact differentiation between title and scheme within the Epub-Parser.

### Deprecated
- Because of compatibility and security reasons the database
  version < 1.3.0 is no longer supported.

### Fixed
- Some important bugfixes, optimizations and GUI enhancements.

## [1.5.2] - 2017-04-17

### Changed
- Default print templates
  - The name of the chairman is no more set to all unassigned name fields by
    default, but only for the first prayer ('LMM Program A4' and
    'LMM Agenda A4').
  - The study, if assigned, now appears always written out in full
    ('LMM Agenda A4').
- Improvement of the English user manual; many thanks to Jacqueline Hanöfner
  for the inspection and a lot of corrections.
- Upgrade to Apache FOP 2.2.

### Fixed
- Minor bugfixes and optimizations.

## [1.5.1] - 2017-03-15

### Changed
- Minor optimizations at the Epub-Parser and the translation catalogs (GUI
  and Print templates).

### Fixed
- Minor bugfixes.

## [1.5] - 2017-02-19

### Added
- Absence manager
- Quick-Allocate function.
- New option in settings: 'Warnings/Student absences'.
- The Installer contains now the Microsoft Visual C++ 2015 Redistributable
  Package.

### Changed
- Main view
  - Selection of search column possible and additional options in the search
    field.
  - The filter function in the Student list can now filter to the gender.
- Assignment manager
  - Selection of search column possible.
  - Filter can become inverted => 'Inverse'.
- Student manager
  - Changes in the field 'gender' can be done for lots of students at once.
  - Selection of search column possible.
  - Layout optimized.
- The Notification dialog shows now the email addresses.
- Enhancements in the project information.
- Default print template 'LMM Agenda A4': Font styling for 'Scheme' more
  readable.
- Update project database to version 1.3.0.
- Upgrade to Python 3 and wxPython 4.

### Fixed
- Various bugfixes, optimizations and improvements on the GUI and CORE.

## [1.4.4] - 2016-10-20

### Fixed
- Minor bugfixes.

## [1.4.3] - 2016-09-21

### Added
- Update check interruption and if applicable show of progress update.

### Changed
- The homepage and the user manual are now available in two languages: English
  and German.
- Improvements to the Live-And-Ministry-Meeting parser due to an inconsistency
  in the English epub-files.

### Fixed
- Some minor bugfixes and optimizations.

## [1.4] - 2016-09-01

### Added
- E-Mail notification: Assistants can be notified as 'Cc'.
- Copy text with CTRL+C in the Details View of the Main View.
- The project information is available over the toolbar; and it shows the
  number of nodes in the project.
- Enhancements in the Settings.
  - New option: 'Warnings/Allocation note for student'.
  - New option: 'Warnings/Allocation note for assistant'.
  - New option: 'Warnings/Ignore allocation notes at new-allocating'.
- Default Print templates available in Portuguese language (Region: Portugal).
- Import parser for Live-And-Ministry-Meetings in Portuguese language
  (Region: Portugal).

### Changed
- Support email address changed; see the website.
- E-Mail notification: Instead setting the meeting time in the *.ics-files, it
  sets now the exact assignment time.
- Enhancements at the warning management: More meaningful messages, clearer
  symbolism, display of allocation notes.
- Language differentiation between User interface and Print templates; you can
  choose the language for it separately.
- The menu entry 'Meetings/Import LM-Meetings from .epub' has been extended to
  a submenu.
- Some messages are reworked and improved.
- Enhanced tree parser; stability improvements.

### Removed
- Package for the USB-installation.

### Fixed
- Some minor bugfixes and enhancements.

## [1.3] - 2016-06-30

### Added
- New function in the Toolbar: 'Fold/unfold tree'.
- Name and assistant exchange in the Name-Edit-Dialog with one click.
- Support of abbreviations of the first name and duplicating of students in the
  Student manager.
- Additional selection menu at swapping assignments; configurable in the
  Settings.
- During the function 'Add new nodes' you can modify the title of the new node
  at once.
- Evaluation of the assignment length (length and buffer) implemented; can be
  modified in the Assignment-Edit-Dialog.
- The exact assignment time is now shown in the Meeting tree and the Assignment
  list.
- Additional fields for the length definition of song/prayer and counsel within
  the Import dialog.
- Enhancements in the Settings.
  - New option: 'General/Go to current week at opening a project'.
  - New option: 'Display/Show the exact time of assignments in the title of
    all nodes'.
  - New option: 'Display/Fold expired meetings, after ... days'.
  - New option: 'Display/Show always a selection menu after drag and drop
    swapping'.
  - The email password can now stored encrypted in the locale user directory.

### Changed
- Modified, simplified license for the TMOrganizer (callable in the
  installation routine).
- The function 'Go to current week' in the Toolbar has now an additional
  selection menu.
- More transparent design of the context menus.
- Enhanced student group and assignment type selection in the Student list of
  the Main view; supports now three modes.
- Enhancements in the Meeting generator; extended pattern are available.
- Combined the operations 'Clear' and 'Delete' in the Meeting tree and
  Assignment list into one single affirmation dialog.
- The design of the Print templates was equalized to the current templates
  on jw.org.
- Improved info window.
- Extended disclaimer in the Email notification.
- Enhancements at the Live-And-Ministry-Meeting parser.

### Removed
- Old, obsolete menu entry 'Import from old TMS-Project'.

### Fixed
- Many further bugfixes, enhancements and optimizations.

### Security
- Close a potential security hole at opening projects.

## [1.1.3] - 2016-03-06

### Changed
- Enhancements at auto-setting the next study when allocating with
  drag-and-drop.
- The LMM-Agenda now prints the study, if there is one.

### Fixed
- Minor bugfixes.

## [1.1.2] - 2016-02-25

### Added
- Own homepage for the TMOrganizer available; see in menu 'Info'.
- Manually and automatically check for updates of the TMOrganizer; configurable
  in the Settings.

### Fixed
- Minor bugfixes.

## [1.1.1] - 2016-02-21

### Changed
- The LMM-Assignment sheet now prints the assignment comment, if there is one.

### Fixed
- Bugfix in iCalendar-file (Email notifications).
- Fix two minor bugs at allocating.

## [1.1] - 2016-02-20

### Added
- Meeting manager implemented; with it you can manage and organize various
  meeting templates.
- Meeting generator implemented; available over the menu 'File' or the context
  menu of the Meeting tree.
- New operations in the Meeting tree: Add, Copy, Cut and Paste nodes.
- Project information available in the 'File' menu.
- Delete buttons in the name and study selection dialog; the delete key
  is also supported now.
- Additional field for the gender at editing students; it will no more deduced
  from the group definition.
- Import parser for Live-And-Ministry-Meetings in Turkish language.

### Changed
- Lock the study in the Allocation dialog if no name is active.
- Display a message if you try to open more than one instance.
- Tree parser models modified; now they are more tolerant and less error-prone.
- Improvements and corrections in the help.

### Fixed
- Some minor bugfixes and enhancements.

## [1.0] - 2016-02-08

Initial release. The birth.

---
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow the
[Python version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/).
