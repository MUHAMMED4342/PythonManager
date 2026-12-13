Python Manager

A Python management center for Windows. It uses Python 3.11, wxPython and accessible_output2. It is designed to be used with NVDA.

Running
pip install -r requirements.txt
python main.py

Building the EXE
Double-click build.bat. A single-file EXE is created at dist\PythonManager.exe. To build as a folder instead, run build.bat folder.
Settings, history and the error log are written to the data folder next to the EXE file. If that folder is not writable, %APPDATA%\PythonManager is used.

Keyboard
Ctrl+1 through Ctrl+9, Ctrl+0, Ctrl+Shift+1 and Ctrl+Shift+2 switch between sections. F6 moves between the section list and the content. F5 refreshes. Ctrl+Y selects the interpreter. F1 shows all shortcuts.

Structure
core: business logic (process management, pip, venv, PyInstaller, cleanup, dependencies, projects)
interface: wxPython pages
accessibility: screen reader speech

Limitations
PyPI search works by exact package name only, because pip search has been removed.
There is no removal or automatic switching of Python versions; only the active interpreter is selected.
There is no disabling of packages in pip; environment-based management is used instead.
