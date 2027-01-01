@echo off
cd /d "%~dp0"
python -m subasr gui
if errorlevel 1 pause
