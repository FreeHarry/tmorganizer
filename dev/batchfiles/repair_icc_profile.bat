:: Author and Copyright © 2011-2020 Harald Hanöfner
:: MIT License
::
:: Repair incorrect sRGB profile warnings for png-files.

@echo off
chcp 65001 >nul
title Repair incorrect sRGB profile warnings for png-files

:: Set images root
set root=%~dp0\..\images - Copy\

:: Set converter
set appdir=C:\Program Files\GraphicsMagick
set app=gm mogrify -strip -colorspace sRGB
set path=%appdir%;%path%

:: User query
set /p input=START converting [Y^|N]?
if /i not %input%==Y goto :eof

:: Do repair sRGB profile
for /r "%root%" %%a in (*.png) do %app% "%%~a" & echo %%~nxa
pause
