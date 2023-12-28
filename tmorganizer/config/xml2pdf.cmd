:: Author and Copyright © 2016-2020 Harald Hanöfner
:: MIT License
::
:: Needs following parameters while calling:
::  %1 = xml-file
::  %2 = xsl-file
::  %3 = pdf-file
::  %4 = language
::
:: You can use the variable %KEEPXML%=TRUE on your start script for avoid
:: removing the xml-file after processing!

@echo off
chcp 65001 >nul
title Convert XML to PDF with FOP

cd /d %~dp0

:: Set variables to this script
set XMLFILE=%~1
set XSLFILE=%~2
set PDFFILE=%~3
set LANGUAGE=%~4
set FOP=fop
set FOPDIRLOCAL=..\%FOP%
set FOPDIRGLOBAL=%ProgramFiles(x86)%\%FOP%
set CFGFILE=config_fop.xml
set PATH=%FOPDIRLOCAL%;%FOPDIRGLOBAL%;%PATH%

:: Convert from XML to PDF with FOP converter
cmd /s /c " %FOP% -c "%CFGFILE%" -xml "%XMLFILE%" -xsl "%XSLFILE%" -pdf "%PDFFILE%" -param "lang" "%LANGUAGE%" "

:: Open PDF and remove XML file
if exist "%PDFFILE%" (start "Open pdf" "%PDFFILE%")

:: Remove XML, except it is switched off
if /I not "%KEEPXML%"=="TRUE" (if exist "%XMLFILE%" (del /q "%XMLFILE%"))

:: The end
echo Finish!
