@echo off
REM ==========================================================================
REM  Bitwarden Organizer - Windows build script
REM  Produces:  dist\BitwardenOrganizer.exe            (one-file, final)
REM             dist\onedir\BitwardenOrganizer\        (one-folder, validation)
REM  Requires:  Python 3.11+ on PATH
REM  Note: the EXE is a GUI app, so "start /wait" is used to get its exit code.
REM ==========================================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

if not exist .venv (
    python -m venv .venv || goto :error
)
call .venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip || goto :error
pip install -r requirements-dev.txt || goto :error

echo.
echo === Lint ===
ruff check . || goto :error

echo.
echo === Tests ===
set QT_QPA_PLATFORM=offscreen
pytest -q || goto :error
set QT_QPA_PLATFORM=

echo.
echo === One-folder validation build ===
set BWO_BUILD_MODE=onedir
pyinstaller --noconfirm --clean --distpath dist\onedir --workpath build\onedir BitwardenOrganizer.spec || goto :error
start "" /wait dist\onedir\BitwardenOrganizer\BitwardenOrganizer.exe --self-test --report build\selftest-onedir.json
if errorlevel 1 goto :error

echo.
echo === One-file distribution build ===
set BWO_BUILD_MODE=onefile
pyinstaller --noconfirm --clean --distpath dist --workpath build\onefile BitwardenOrganizer.spec || goto :error
start "" /wait dist\BitwardenOrganizer.exe --self-test --report build\selftest-onefile.json
if errorlevel 1 goto :error

echo.
echo Build OK: dist\BitwardenOrganizer.exe
exit /b 0

:error
echo.
echo BUILD FAILED (errorlevel %errorlevel%)
exit /b 1
