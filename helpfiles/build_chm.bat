@echo off
title Build chm archives

rem set path
set curdir=%~dp0
set hhc=C:\Program Files (x86)\HTML Help Workshop\hhc.exe

"%hhc%" "TMOrganizer-de.hhp"
"%hhc%" "TMOrganizer-en.hhp"

pause