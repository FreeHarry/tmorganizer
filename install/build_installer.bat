@echo off
title Build installation package

rem set path
set curdir=%~dp0
set fop=C:\Program Files (x86)\fop
set innosetup=C:\Program Files (x86)\Inno Setup 5\iscc.exe
set webdir=%USERPROFILE%\Google Drive\Apps\TMOrganizer
set builddir=%curdir%\build

rem check existence of 'build' dir
if exist "build" goto doit
echo ** Run 'setup_cx.py' ...
cd /d ..
py.exe setup_cx.py
cd /d install
echo.
echo.

rem copy fop to build
:doit
echo ** Copy fop to build dir ...
robocopy "%fop%" "%builddir%\fop" /v /e /xd "%fop%\examples" "%fop%\docs" "%fop%\javadocs"
echo.
echo.

rem compile packages
"%innosetup%" "%curdir%\tmorganizer.iss"
if errorlevel 1 (pause & goto end)

rem move .exe files to web folder
echo.
echo.
echo ** Move exe to web folder ...
move /Y "tmorganizer*.exe"  "%webdir%\"
echo.

rem delete build dir
echo.
echo.
rd /s  %builddir%
echo.

:end