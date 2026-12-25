#!/usr/bin/env bash
# Traffic Anomaly Detector - start for macOS and Linux.
# The program is Python standard library only (tkinter + csv + math),
# so there is nothing to install: this just checks Python and tkinter
# and opens the window.
set -u
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "Python 3 is not installed. Install python3 (and python3-tk) and run this again."
    exit 1
fi

if ! "$PY" -c "import tkinter" >/dev/null 2>&1; then
    echo "This Python does not include tkinter, which the window needs."
    echo "Debian/Ubuntu: sudo apt install python3-tk"
    echo "Fedora:        sudo dnf install python3-tkinter"
    echo "macOS:         install Python from python.org, which includes tkinter."
    exit 1
fi

exec "$PY" main.py
