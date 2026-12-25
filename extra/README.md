# Microsoft Visual C++ Redistributable package

These libraries are required by many applications built by using Microsoft C and
C++ tools (e.g. Python + wxPython applications). Usually we need the
`VC_redist.x64.exe` package.

- Overview: https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files
- Download: https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist
- See also: https://cx-freeze.readthedocs.io/en/latest/faq.html#microsoft-visual-c-redistributable-package

It is downloaded into this directory automatically when building the Windows
installer (`setup_nt.py`), or manually with
`python dev/scripts/fetch_assets.py vcredist`.
