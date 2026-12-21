# Yukari for Windows 10 and 11

Extract the entire ZIP to a writable folder. Open **Start Yukari.cmd**.
The launcher uses Python 3.10 or newer with Tcl/Tk and pip. Python 3.12
from python.org is a suitable choice. If Python is missing, the launcher
opens its download page. After installing Python, run the launcher again.

The launcher creates a virtual environment under
%LOCALAPPDATA%\Yukari\venv-016 and installs Pillow from PyPI. The first
setup needs internet. Normal play works offline.

## Desktop companion

- Drag her to move her. Right-click her to reopen the panel. You can hide
  the panel and keep the pet on screen. Use **Quit Yukari** to exit.
- Move the pointer on her hair for three seconds without clicking. A pink
  ring shows the gesture. She pauses while you rub her head.
- Click **Ask question** for two answer choices. Repeated pokes prompt a
  choice to apologize or give her space.
- **War Thunder** has a direct connection button. Enter your exact
  game nickname if you want personal reactions to supported kill-feed rows.
  The nickname lasts for this run. Try **Lively** for more frequent comments.
- The Windows edition uses the local HUD, objectives and vehicle readings.
  It can point on a scouting report. Linux also supports visible minimap
  dots and OCR from screen sharing. Windows uses no capture, OCR or hooks.
- The floating pet uses a topmost colour-keyed window on the primary display.
  Try borderless mode if a fullscreen game hides it.

The journal is in memory. Aggregate interaction counts are stored at
%APPDATA%\desktop-goblin\field-notebook.json. Delete the extracted folder
and the virtual environment above to remove the app. No service is installed.

## Optional standalone EXE

On Windows, run **Build EXE.cmd** to install PyInstaller into the private
environment and build dist\Yukari.exe. The builder checks the packaged art
and briefly opens the app to test a question and answer. You may instead run
**Build Yukari for Windows** in GitHub Actions on a repository containing
the workflow on its default branch. The build is unsigned.

The cross-platform tests were run on Linux. Native Windows setup, the
desktop window, and a live match still need verification on a Windows machine.
