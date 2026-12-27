@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE="
set "PYTHONW_EXE="

if exist ".venv\Scripts\pythonw.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
    set "PYTHONW_EXE=.venv\Scripts\pythonw.exe"
) else if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
    set "PYTHONW_EXE=.venv\Scripts\python.exe"
) else (
    where pythonw >nul 2>&1
    if %ERRORLEVEL%==0 (
        set "PYTHONW_EXE=pythonw"
    )
    where python >nul 2>&1
    if %ERRORLEVEL%==0 (
        set "PYTHON_EXE=python"
    )
)

if "%PYTHON_EXE%"=="" (
    if exist "%~dp0dist\TaskCrew.exe" (
        start "" "%~dp0dist\TaskCrew.exe"
        exit /b 0
    )
    echo [ERROR] Python is not installed or not in PATH, and dist\TaskCrew.exe was not found.
    pause
    exit /b 1
)

"%PYTHON_EXE%" -c "import PySide6, PIL" >nul 2>&1
if not %ERRORLEVEL%==0 (
    echo Installing required dependencies from requirements.txt...
    "%PYTHON_EXE%" -m pip install -r requirements.txt
    if not %ERRORLEVEL%==0 (
        if exist "%~dp0dist\TaskCrew.exe" (
            start "" "%~dp0dist\TaskCrew.exe"
            exit /b 0
        )
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

if "%PYTHONW_EXE%"=="" (
    start "" "%PYTHON_EXE%" "%~dp0main.py"
) else (
    start "" "%PYTHONW_EXE%" "%~dp0main.py"
)
endlocal
