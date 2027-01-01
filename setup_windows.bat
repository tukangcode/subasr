@echo off
cd /d "%~dp0"
python -m subasr setup %*
if errorlevel 1 (
  pause
  exit /b 1
)
pause
