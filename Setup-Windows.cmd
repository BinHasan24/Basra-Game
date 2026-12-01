@echo off
rem Installs Basra on Windows: a virtual environment in .venv with the game in it.
rem Needs Python 3.14 from python.org (the "py" launcher). Run it once, by double-click.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.14 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto failed
echo.
echo Basra is ready. Start it from this folder with:
echo     .venv\Scripts\python -m basra
pause
exit /b 0
:failed
echo Setup failed. Check that Python 3.14 is installed and the computer is online.
pause
exit /b 1
