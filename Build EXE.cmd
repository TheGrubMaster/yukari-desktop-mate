@echo off
setlocal
cd /d "%~dp0"
call "Start Yukari.cmd" --setup-only
if errorlevel 1 exit /b 1
set "PY=%LOCALAPPDATA%\Yukari\venv-016\Scripts\python.exe"
"%PY%" -m pip install "pyinstaller>=6.12,<7"
if errorlevel 1 goto failed
"%PY%" build_windows.py
if errorlevel 1 goto failed
echo Built and checked dist\Yukari.exe
pause
exit /b 0
:failed
echo Could not build the executable. Check the error above.
pause
exit /b 1
