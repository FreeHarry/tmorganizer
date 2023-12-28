@echo off
title install to usb stick

set /p usbdrive=Please, give me the drive:

rem set path
set curdir=%~dp0
set fop=C:\Program Files (x86)\fop
set installdir=%usbdrive%:\TMOrganizer
set builddir=%curdir%\build

rem copy fop to build
echo Copy fop to build dir ...
robocopy "%fop%" "%builddir%\fop" /v /e /xd "%fop%\examples" "%fop%\docs" "%fop%\javadocs"
echo.
echo.

rem install on usb stick
echo Install on usb stick ...
xcopy %builddir% "%installdir%" /y /d /s /i /q
echo.
echo.

rem delete build dir
rd /s  %builddir%
echo.

pause