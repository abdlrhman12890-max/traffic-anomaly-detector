@echo off
setlocal
cd /d "%~dp0"

set "INDEX=https://pypi.org/simple"

set "PY=python"
where python >nul 2>nul
if errorlevel 1 set "PY=py -3"

%PY% -c "import sys" >nul 2>nul
if errorlevel 1 (
    echo.
    echo Python was not found on PATH.
    echo Install Python 3.10 or newer and tick "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
)

%PY% -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo.
    echo PySide6 is missing - installing PySide6 6.12.1 ...
    echo.
    %PY% -m pip install "PySide6==6.12.1" --index-url %INDEX% --only-binary=:all:
    if errorlevel 1 goto failed
)

%PY% -c "import numpy" >nul 2>nul
if errorlevel 1 (
    echo.
    echo numpy is missing - installing numpy ...
    echo.
    %PY% -m pip install "numpy>=2.0" --index-url %INDEX% --only-binary=:all:
    if errorlevel 1 goto failed
)

%PY% -c "import matplotlib" >nul 2>nul
if errorlevel 1 (
    echo.
    echo matplotlib is missing - installing matplotlib ...
    echo.
    %PY% -m pip install "matplotlib>=3.9" --index-url %INDEX% --only-binary=:all:
    if errorlevel 1 goto failed
)

%PY% main.py
if errorlevel 1 pause
exit /b 0

:failed
echo.
echo ------------------------------------------------------------------
echo The install above failed. The output above is the real reason.
echo Photograph it or copy the text and send it on.
echo ------------------------------------------------------------------
echo.
pause
exit /b 1
