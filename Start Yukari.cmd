@echo off
setlocal
cd /d "%~dp0"
set "ENV=%LOCALAPPDATA%\Yukari\venv-016"
if exist "%ENV%\Scripts\pythonw.exe" goto dependencies
echo Setting up Yukari in your user profile...
py -3 -c "import sys,tkinter; assert sys.version_info >= (3,10)" >nul 2>nul
if not errorlevel 1 (
  py -3 -m venv "%ENV%"
  if errorlevel 1 goto failed
  goto dependencies
)
python -c "import sys,tkinter; assert sys.version_info >= (3,10)" >nul 2>nul
if not errorlevel 1 (
  python -m venv "%ENV%"
  if errorlevel 1 goto failed
  goto dependencies
)
echo Install Python 3.12 for Windows with Tcl/Tk, pip and the Python launcher.
echo After setup, double-click Start Yukari again.
start "" "https://www.python.org/downloads/windows/"
pause
exit /b 1
:dependencies
"%ENV%\Scripts\python.exe" -c "import tkinter,PIL.ImageTk,PIL.Image; assert hasattr(PIL.Image,'Resampling')" >nul 2>nul
if errorlevel 1 (
  echo Installing Pillow from PyPI into Yukari's private environment...
  "%ENV%\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements-windows.txt
  if errorlevel 1 goto failed
)
if /I "%~1"=="--setup-only" exit /b 0
start "Yukari" "%ENV%\Scripts\pythonw.exe" "%~dp0windows_pet.py"
exit /b 0
:failed
echo Setup failed. Check your internet connection and your Python installation.
pause
exit /b 1
