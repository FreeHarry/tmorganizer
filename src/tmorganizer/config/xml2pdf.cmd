:: Author and Copyright © 2016-2023 Harald Hanöfner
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

:: Change the current directory to the directory of this script. This ensures to
:: use the script even if it is running from an UNC-path. We will reset the
:: current directory at program end with 'popd' command.
pushd %~dp0

:: Set variables to this script
set XMLFILE=%~1
set XSLFILE=%~2
set PDFFILE=%~3
set LANGUAGE=%~4
set FOP=fop
set FOP_DIR_LOCAL=..\bin\fop
set FOP_DIR_GLOBAL=%ProgramFiles(x86)%\fop
set SAXON_DIR="..\bin\saxon-he"
set CFGFILE=config_fop.xml
set PATH=%FOP_DIR_LOCAL%;%FOP_DIR_GLOBAL%;%PATH%

:: We will add the CLASSPATH to the SAXON processor via the
:: FOP_HYPHENATION_PATH, because the content of this environment variable is
:: added to the CLASSPATH via the command line option '-cp' in fop-starter for
:: windows.
::
:: Saxon-HE can be downloaded from https://github.com/Saxonica/Saxon-HE. We need
:: the 'SaxonHE<VERSION>J.zip', which have to unpack to './bin/saxon-he'.
set FOP_HYPHENATION_PATH=%SAXON_DIR%\*

:: Set the transformer factory to the SAXON processor.
set JAVA_TOOL_OPTIONS="-Djavax.xml.transform.TransformerFactory=net.sf.saxon.TransformerFactoryImpl"

:: Convert from XML to PDF with FOP converter
cmd /s /c " %FOP% -c "%CFGFILE%" -xml "%XMLFILE%" -xsl "%XSLFILE%" -pdf "%PDFFILE%" -param "lang" "%LANGUAGE%" "

:: Open PDF and remove XML file
if exist "%PDFFILE%" (start "Open pdf" "%PDFFILE%")

:: Remove XML, except it is switched off
if /I not "%KEEPXML%"=="TRUE" (if exist "%XMLFILE%" (del /q "%XMLFILE%"))

:: The end
popd
echo Finish!
