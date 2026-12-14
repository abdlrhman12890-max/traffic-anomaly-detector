@echo off
setlocal
cd /d "%~dp0"

set "PY=python"
where py >nul 2>nul
if %errorlevel%==0 set "PY=py -3"

%PY% -c "import PySide6, numpy, matplotlib" >nul 2>nul
if errorlevel 1 (
    echo.
    echo First run: installing the packages this project needs...
    echo.
    %PY% -m pip install --upgrade pip
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Installation failed. Make sure Python 3.9+ is installed and the internet is on.
        pause
        exit /b 1
    )
)

%PY% main.py
if errorlevel 1 pause
