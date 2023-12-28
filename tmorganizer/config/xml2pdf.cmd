@echo off
title Convert XML to PDF with FOP
REM ***************************************************************************
REM Get three parameter while calling:                                        *
REM  parameter %1 = xml file                                                  *
REM  parameter %2 = xsl file                                                  *
REM  parameter %3 = pdf file                                                  *
REM  parameter %4 = language                                                  *
REM                                                                           *
REM You can use the variable %KEEPXML%=TRUE on your start script for avoid    *
REM removing the xml file after processing!                                   *
REM ***************************************************************************

rem Set variables to this script
cd /d %~dp0
set XMLFILE=%~1
set XSLFILE=%~2
set PDFFILE=%~3
set LANGUAGE=%~4
set FOPDIRLOCAL=..\fop
set FOPDIRGLOBAL=%ProgramFiles(x86)%\fop
set CFGFILE=config_fop.xml
set PATH=%FOPDIRLOCAL%;%FOPDIRGLOBAL%;%PATH%

rem Convert from XML to PDF with FOP converter
cmd /s /c (fop -c "%CFGFILE%" -xml "%XMLFILE%" -xsl "%XSLFILE%" -pdf "%PDFFILE%" -param "lang" "%LANGUAGE%")

rem Open PDF
if exist "%PDFFILE%" (start "Open pdf" "%PDFFILE%")
if /I not "%KEEPXML%"=="TRUE" (if exist "%XMLFILE%" (del /q "%XMLFILE%"))

rem Exit this script
echo Finish!