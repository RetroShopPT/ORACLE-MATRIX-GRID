@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python install_model.py
) else (
  py -3 install_model.py
)
pause
