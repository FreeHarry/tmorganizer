# TMOrganizer

The TMOrganizer (Theocratic Meeting Organizer) is a private, autonomic
software project that facilitates the scheduling and administration of
theocratic meetings of Jehovah’s Witnesses.

## Translation guideline

This guideline give you some short practical rules for the translation process. 
There are three different categories of files to translate: User interface, 
print templates and schemes. For each category you will find here a step by 
step list to translate these files.

Please consider especially the important hints at the end of this document!

If you finish the process send the translated files back to the author. He 
will integrate it to the TMOrganizer project. Thank you very much!

Currently, this guideline isn't in a finish state and can be incomplete in 
some details. In case of obscurities ask/mail the author.

### User interface

1. Download Poedit from https://poedit.net/ and install it.
2. Open the file "TMOrganizer.po" with Poedit
3. Check/Set file properties via the menu item "Catalogue/Properties..."
4. Start translating and don't forget saving :-)

### Print templates

1. Open the file "messages.xml" in your desired text/xml editor
2. Translate the text inside the specific lines for your language in
   consideration of the line length and line breaks of the source language

### Schemes

1. Open the html template files one by one with your desired text/wysiwyg editor
2. Translate the content text in consideration of the line length and line
   breaks of the source language

### Important hints

* Never translate words with a leading dollar sign '$', percent sign '%' or 
  words inside curly brackets '{}'. These are variables!
* Use line breaks at the same position and with the same quantity as in the 
  source language
* Consider the text length of the source language as well as possible
* And don't forget: You can do it ;-)

## Building the windows installer

### Before start building check the following ...

- Are all dependencies up to date?
- Are there no png-files with 'Warning: iCCP: known incorrect sRGB profile'?
- Are there any enabled print/debug messages? Switch it off.
- Is flag 'DEBUG' in 'parsing.py' off?
- Is the following up to date?
  - Version info and Release date
  - Copyright info
  - pyproject.toml (Project info, List of dependencies, ...)
  - Handling of new/updated settings in options-file
  - Translation files (locale, schemes, messages.xml)
  - Documentation (html-files)
  - Inno-Setup install script (.iss)
  - web/sitemap.xml
  - web/images/screenshot*.png
- Is the version string correct?
  - web/home.html
  - web/history.html
  - web/download.html
  - web/builds/latestversion

### Metadata

List of files, which currently contain metadata definitions:
- CHANGELOG.md: Version info, Release date
- src\tmorganizer\__init__.py: Version info, Project name, Package info
- pyproject.toml: General and overall Project info
- setup_nt.py: Project name
- setup.iss: Project name, Executable name, Version info, Author, License file
- doc\source\conf.py: Project name, Copyright, Author, Version info
- src\tmorganizer\config\schemes\*\about_info.html: Copyright, Author
- web\builds\latestversion: Version info
- web\**\*.html: Version info, Release date, Executable paths, Copyright, Author
- *.*: Author, Copyright

## Install

- 
