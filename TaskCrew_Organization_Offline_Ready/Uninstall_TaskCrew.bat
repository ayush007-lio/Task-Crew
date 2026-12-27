@echo off
setlocal
echo ==============================================================
echo   TASK CREW - Offline Uninstaller
echo ==============================================================
echo.

set "INSTALL_DIR=%LOCALAPPDATA%\Programs\TaskCrew"
set "START_MENU_LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Task Crew.lnk"

echo Stopping any running Task Crew process...
taskkill /IM TaskCrew.exe /F >nul 2>&1

if exist "%INSTALL_DIR%" (
    rmdir /S /Q "%INSTALL_DIR%"
    echo Removed application folder: %INSTALL_DIR%
)

if exist "%START_MENU_LNK%" del /F /Q "%START_MENU_LNK%"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$desk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Task Crew.lnk'; " ^
  "if (Test-Path $desk) { Remove-Item $desk -Force }"

echo Removed Desktop and Start Menu shortcuts.
echo.
set /p WIPE_DATA="Also delete saved tasks, logos, and database in %LOCALAPPDATA%\TaskCrew? (Y/N): "
if /I "%WIPE_DATA%"=="Y" (
    if exist "%LOCALAPPDATA%\TaskCrew" (
        rmdir /S /Q "%LOCALAPPDATA%\TaskCrew"
        echo Deleted local Task Crew data folder.
    )
) else (
    echo Preserved local Task Crew data folder: %LOCALAPPDATA%\TaskCrew
)
echo.
echo Uninstall complete.
pause
endlocal
