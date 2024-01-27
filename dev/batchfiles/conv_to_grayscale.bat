:: Author and Copyright © 2011-2024 Harald Hanöfner
:: MIT License
::
:: Convert png-files to grayscale.

@echo off
chcp 65001 >nul
title Convert png-files to grayscale

REM set images root
set root=%~dp0\..\images - Copy\

REM set converter
set appdir=C:\Program Files\GraphicsMagick
set app=gm mogrify -modulate 100,0
set path=%appdir%;%path%

REM user query
set /p input=START converting [Y^|N]?
if /i not %input%==Y goto :eof

REM do grayscale
for /r "%root%" %%a in (*.png) do %app% "%%~a" & echo %%~nxa
pause
