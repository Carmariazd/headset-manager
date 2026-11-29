@echo off
chcp 65001 >nul
cd /d "%~dp0"
"%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -m pip install --quiet pyinstaller
"%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -X utf8 build.py
pause
