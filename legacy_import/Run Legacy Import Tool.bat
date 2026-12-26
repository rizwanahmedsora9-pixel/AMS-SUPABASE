@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem One-click launcher for the AMS legacy import tool (step 1: inspect).
rem Uses py -3 when available (python.org installer), else python, else python3.

py -3 --version >nul 2>nul
if not errorlevel 1 (
    py -3 "%~dp0ams_legacy_import.py" %*
    goto done
)

python --version >nul 2>nul
if not errorlevel 1 (
    python "%~dp0ams_legacy_import.py" %*
    goto done
)

python3 --version >nul 2>nul
if not errorlevel 1 (
    python3 "%~dp0ams_legacy_import.py" %*
    goto done
)

echo.
echo Python 3 was not found on this PC.
echo.
echo Install it from https://www.python.org/downloads/windows/
echo During setup, tick "Add python.exe to PATH", then run this file again.
echo.
pause
exit /b 1

:done
if errorlevel 1 (
    echo.
    echo The tool stopped with an error. The message above explains why.
    pause
)
