@echo off
setlocal
cd /d "%~dp0"
set MODE=onefile
if /i "%~1"=="klasor" set MODE=onedir

set PY=
py -3.11 -c "import sys" >nul 2>&1 && set PY=py -3.11
if not defined PY (
    py -3 -c "import sys" >nul 2>&1 && set PY=py -3
)
if not defined PY (
    python -c "import sys" >nul 2>&1 && set PY=python
)
if not defined PY (
    echo Python bulunamadi. Python 3.11 kurup tekrar deneyin.
    pause
    exit /b 1
)
echo Kullanilan Python: %PY%

%PY% -m pip install --upgrade pip
if errorlevel 1 goto hata
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto hata

if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

if "%MODE%"=="onefile" (set FLAG=--onefile) else (set FLAG=--onedir)

%PY% -m PyInstaller --noconfirm --clean %FLAG% --windowed --name PythonManager --collect-all accessible_output2 --collect-all libloader --collect-all platform_utils --collect-submodules core --collect-submodules interface --collect-submodules accessibility main.py
if errorlevel 1 goto hata

if "%MODE%"=="onefile" (set EXE=dist\PythonManager.exe) else (set EXE=dist\PythonManager\PythonManager.exe)
if not exist "%EXE%" goto hata

echo.
echo Derleme tamamlandi: %EXE%
echo Ayar ve gecmis dosyalari EXE dosyasinin yanindaki data klasorune yazilir.
pause
exit /b 0

:hata
echo.
echo Derleme sirasinda bir hata olustu.
pause
exit /b 1
