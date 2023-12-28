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
- Are there no png-files with 'Warning: iCCP: known incorrect sRGB profile'?
- Are there any enabled print/debug messages? Switch it off.
- Is flag 'DEBUG' in 'parsing.py' off?
- Is the following up to date?
  - Version info and release date
  - Copyright info
  - Handling of new/updated settings in options-file
  - Translation files (locale, schemes, messages.xml)
  - Help files (.chm)
  - Inno-Setup install script (.iss)
  - web/sitemap.xml
- Is the version string correct?
  - web/home.html
  - web/history.html
  - web/download.html
  - web/builds/latestversion

## Install
- 
