@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -STA -File "%~dp0MatrixGrid-Audit.ps1"
if errorlevel 1 (
  echo.
  echo Audit failed or PowerShell is restricted by local policy.
  echo See README-PT.txt for approved alternatives.
  pause
)
