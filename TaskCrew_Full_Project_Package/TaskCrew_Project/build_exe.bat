@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE=python"
if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
)

echo [1/3] Generating Task Crew Windows icon...
"%PYTHON_EXE%" build_icon.py
if not %ERRORLEVEL%==0 (
    echo [ERROR] Failed to generate icon.
    pause
    exit /b 1
)

echo [2/3] Building standalone Windows executable via PyInstaller...
"%PYTHON_EXE%" -m PyInstaller --clean --noconfirm taskcrew.spec
if not %ERRORLEVEL%==0 (
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)

echo [3/3] Build complete!
echo Executable location: %~dp0dist\TaskCrew.exe
endlocal
