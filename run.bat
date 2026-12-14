@echo off
setlocal
cd /d "%~dp0"

set "PY=python"
where python >nul 2>nul
if errorlevel 1 set "PY=py -3"

%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo.
    echo This Python does not include tkinter, which is part of the standard library.
    echo Reinstall Python from python.org and leave the default options ticked.
    echo.
    pause
    exit /b 1
)

%PY% main.py
if errorlevel 1 pause
