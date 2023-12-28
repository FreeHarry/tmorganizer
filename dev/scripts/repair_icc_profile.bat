@echo off
title Repair "Incorrect sRGB profile" warnings for png-files

REM set images root
set root=%~dp0\..\images - Copy\

REM set converter
set appdir=C:\Program Files\GraphicsMagick
set app=gm mogrify -strip -colorspace sRGB
set path=%appdir%;%path%

REM user query
set /p input=START converting [Y^|N]?
if /i not %input%==Y goto :eof

REM do repair sRGB profile
for /r "%root%" %%a in (*.png) do %app% "%%~a" & echo %%~nxa
pause
