@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo =============================================
echo Warframe Tournament - Windows EXE Builder
echo =============================================

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [ERROR] Python was not found.
        echo Install Python 3.11 or later on this build PC, then run this file again.
        echo The finished program will NOT require Python to be installed.
        pause
        exit /b 1
    )
    set "PY=python"
)

echo [1/5] Installing build dependencies...
%PY% -m pip install --upgrade pip
if errorlevel 1 goto :error
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error

echo [2/5] Preparing folders...
if not exist images mkdir images
if not exist saves mkdir saves
if not exist data mkdir data

echo [3/5] Building EXE...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
%PY% -m PyInstaller --noconfirm --clean --windowed --onedir --name WarframeTournament app.py
if errorlevel 1 goto :error

echo [4/5] Creating writable data folders beside the EXE...
if not exist "dist\WarframeTournament\data" mkdir "dist\WarframeTournament\data"
if not exist "dist\WarframeTournament\images" mkdir "dist\WarframeTournament\images"
if not exist "dist\WarframeTournament\saves" mkdir "dist\WarframeTournament\saves"
copy /y README.md "dist\WarframeTournament\README.md" >nul

echo [5/5] Creating portable ZIP...
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Test-Path 'dist\WarframeTournament_Windows.zip') { Remove-Item 'dist\WarframeTournament_Windows.zip' -Force }; Compress-Archive -Path 'dist\WarframeTournament\*' -DestinationPath 'dist\WarframeTournament_Windows.zip' -Force"
if errorlevel 1 goto :error

echo.
echo BUILD SUCCESSFUL
echo EXE: %CD%\dist\WarframeTournament\WarframeTournament.exe
echo ZIP: %CD%\dist\WarframeTournament_Windows.zip
echo Copy the entire WarframeTournament folder or distribute the ZIP.
echo The target PC does not need Python installed.
pause
exit /b 0

:error
echo.
echo BUILD FAILED. Read the error message above.
pause
exit /b 1
