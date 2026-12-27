@echo off
setlocal
cd /d "%~dp0"

echo ==============================================================
echo   TASK CREW - Offline Organization Installer (No Python Needed)
echo ==============================================================
echo.

set "SRC_EXE="
if exist "%~dp0TaskCrew.exe" (
    set "SRC_EXE=%~dp0TaskCrew.exe"
) else if exist "%~dp0dist\TaskCrew.exe" (
    set "SRC_EXE=%~dp0dist\TaskCrew.exe"
)

if "%SRC_EXE%"=="" (
    echo [ERROR] TaskCrew.exe was not found in this folder or .\dist\
    echo Please ensure TaskCrew.exe is placed alongside Install_TaskCrew.bat.
    pause
    exit /b 1
)

set "INSTALL_DIR=%LOCALAPPDATA%\Programs\TaskCrew"
set "TARGET_EXE=%INSTALL_DIR%\TaskCrew.exe"
set "START_MENU_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs"

echo Stopping any currently running Task Crew / legacy TaskFlow instance...
taskkill /IM TaskCrew.exe /F >nul 2>&1
taskkill /IM TaskFlow.exe /F >nul 2>&1

echo [1/3] Creating local installation folder...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

echo [2/3] Copying standalone TaskCrew.exe (no Python or Internet required)...
copy /Y "%SRC_EXE%" "%TARGET_EXE%" >nul
if not %ERRORLEVEL%==0 (
    echo [ERROR] Could not copy TaskCrew.exe to %INSTALL_DIR%.
    echo If Task Crew is currently running, close it first and retry.
    pause
    exit /b 1
)

echo [3/3] Creating Desktop and Start Menu shortcuts ("Task Crew")...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desk = [Environment]::GetFolderPath('Desktop'); " ^
  "$s1 = $ws.CreateShortcut((Join-Path $desk 'Task Crew.lnk')); " ^
  "$s1.TargetPath = '%TARGET_EXE%'; $s1.WorkingDirectory = '%INSTALL_DIR%'; " ^
  "$s1.Description = 'TASK CREW - Smart Offline Desktop To-Do Manager'; $s1.Save(); " ^
  "$s2 = $ws.CreateShortcut('%START_MENU_DIR%\Task Crew.lnk'); " ^
  "$s2.TargetPath = '%TARGET_EXE%'; $s2.WorkingDirectory = '%INSTALL_DIR%'; " ^
  "$s2.Description = 'TASK CREW - Smart Offline Desktop To-Do Manager'; $s2.Save()"

echo.
echo [SUCCESS] TASK CREW has been installed/updated offline!
echo   Installed Path : %TARGET_EXE%
echo   Data Storage   : %LOCALAPPDATA%\TaskCrew
echo   Shortcuts      : Desktop ("Task Crew") and Start Menu
echo.
set /p LAUNCH_NOW="Launch TASK CREW now? (Y/N): "
if /I "%LAUNCH_NOW%"=="Y" (
    start "" "%TARGET_EXE%"
)
endlocal
