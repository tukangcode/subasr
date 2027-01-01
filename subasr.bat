@echo off
cd /d "%~dp0"
python -m subasr %*
if "%~1"=="" pause
