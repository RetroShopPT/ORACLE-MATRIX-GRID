@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python studio.py
) else (
  py -3 studio.py
)
if errorlevel 1 (
  echo A aplicacao exige Python 3.10+ com Tcl/Tk.
  pause
)
