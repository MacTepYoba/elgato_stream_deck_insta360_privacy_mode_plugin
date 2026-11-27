@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHON_CMD="
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=py -3"
if not defined PYTHON_CMD (
    python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD goto :fail
set "VENV_PY=%~dp0.build-venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    %PYTHON_CMD% -m venv "%~dp0.build-venv"
    if errorlevel 1 goto :fail
)
"%VENV_PY%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    "%VENV_PY%" -m pip install --upgrade pyinstaller
    if errorlevel 1 goto :fail
)
for %%A in (Insta360Toggle Insta360CLI) do (
    if /i "%%A"=="Insta360Toggle" (
        "%VENV_PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --icon "%~dp0app.ico" --name %%A --distpath "%~dp0..\dist" --workpath "%~dp0build" --specpath "%~dp0build" "%~dp0insta360_cli.py"
    ) else (
        "%VENV_PY%" -m PyInstaller --noconfirm --clean --onefile --console --icon "%~dp0app.ico" --name %%A --distpath "%~dp0..\dist" --workpath "%~dp0build" --specpath "%~dp0build" "%~dp0insta360_cli.py"
    )
    if errorlevel 1 goto :fail
    if not exist "%~dp0..\dist\%%A.exe" goto :fail
)
if not exist "%~dp0..\dist\config.ini" (
    copy "%~dp0config.ini" "%~dp0..\dist\config.ini" >nul
    if errorlevel 1 goto :fail
)
echo Build complete. EXE files are in dist.
if /i not "%~1"=="--no-pause" pause
exit /b 0
:fail
echo Build failed. Check Python and build output.
if /i not "%~1"=="--no-pause" pause
exit /b 1
