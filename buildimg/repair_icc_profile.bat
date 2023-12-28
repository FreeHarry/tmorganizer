@echo off
title Repair "Incorrect sRGB profile" warnings for png-files

REM set images root
set root=%~dp0\images\

REM set converter
set appdir=C:\Program Files\ImageMagick
set app=mogrify -strip -colorspace sRGB
set path=%appdir%;%path%

REM do repair
for /r "%root%" %%a in (*.png) do %app% "%%~a" & echo %%~nxa
pause

