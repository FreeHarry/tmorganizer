@echo off
title install to google drive folder

rem set path
set curdir=%~dp0
set fop=C:\Program Files (x86)\fop
set installdir=%USERPROFILE%\Google Drive\TMOrganizer
set builddir=%curdir%\build

rem copy fop to build
echo Copy fop to build dir ...
robocopy "%fop%" "%builddir%\fop" /v /e /xd "%fop%\examples" "%fop%\docs" "%fop%\javadocs"
echo.
echo.

rem install on google drive folder
echo Install on google drive folder ...
xcopy %builddir% "%installdir%" /y /d /e /i /q
echo.
echo.

rem delete build dir
rd /s  %builddir%
echo.

pause