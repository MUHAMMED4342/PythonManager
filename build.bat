@echo off
setlocal
cd /d "%~dp0"
set MODE=onefile
if /i "%~1"=="folder" set MODE=onedir

set PY=
py -3.11 -c "import sys" >nul 2>&1 && set PY=py -3.11
if not defined PY (
    py -3 -c "import sys" >nul 2>&1 && set PY=py -3
)
if not defined PY (
    python -c "import sys" >nul 2>&1 && set PY=python
)
if not defined PY (
    echo Python was not found. Please install Python 3.11 and try again.
    pause
    exit /b 1
)
echo Using Python: %PY%

%PY% -m pip install --upgrade pip
if errorlevel 1 goto error
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto error

if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

if "%MODE%"=="onefile" (set FLAG=--onefile) else (set FLAG=--onedir)

%PY% -m PyInstaller --noconfirm --clean %FLAG% --windowed --name PythonManager --collect-all accessible_output2 --collect-all libloader --collect-all platform_utils --collect-submodules core --collect-submodules interface --collect-submodules accessibility main.py
if errorlevel 1 goto error

if "%MODE%"=="onefile" (set EXE=dist\PythonManager.exe) else (set EXE=dist\PythonManager\PythonManager.exe)
if not exist "%EXE%" goto error

echo.
echo Build completed: %EXE%
echo Settings and history files are written to the data folder next to the EXE file.
pause
exit /b 0

:error
echo.
echo An error occurred during the build.
pause
exit /b 1
