===============================================================================
Before building installer, check the following...
===============================================================================


* Are there no PNG-Files with 'Warnung: iCCP: known incorrect sRGB profile'?

* Are there any unusable print/debug messages?

* Is flag 'DEBUG' in 'tmoparse.py' off?

* Is flag 'IS_BETA' in 'tmoglob.py' off?

* Up to date?
  - Version date
  - Copyright info
  - Translation files (locale\*, scheme\*, messages.xml)
  - Help files (.chm)

* Is the version string correct?
  - tmogui.py (header and method self.loadOptions)
  - helpfiles/changelog.html
  - web/changelog.html
  - web/download.html
  - web/home.html
  - web/builds/latestversion


===============================================================================
