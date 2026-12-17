@echo off
setlocal
cd /d "%~dp0"
echo MATRIX GRID M2 - staged synthetic worker, Python 3.10+ required.
echo Use the documented worker command with authorized node key, CA certificate,
echo Tailscale IPv4 and local scratch folder. This launcher only prints help.
where py >nul 2>nul
if errorlevel 1 (
  python grid_agent.py worker --help
) else (
  py -3 grid_agent.py worker --help
)
pause
