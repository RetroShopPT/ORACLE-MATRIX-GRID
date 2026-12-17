@echo off
setlocal
cd /d "%~dp0"
echo ORACLE MATRIX GRID - Auditoria Windows 1.2 (Python)
echo Nao necessita PowerShell, instalacao ou administrador.
choice /C 12 /N /M "Seleciona [1] Windows-01 ou [2] Windows-02: "
if errorlevel 255 goto done
if errorlevel 2 goto second
if errorlevel 1 goto first
goto done
:first
set "NODE=Windows-01"
goto run
:second
set "NODE=Windows-02"
:run
where py >nul 2>nul
if errorlevel 1 (
  python windows_audit.py --node %NODE%
) else (
  py -3 windows_audit.py --node %NODE%
)
:done
pause
