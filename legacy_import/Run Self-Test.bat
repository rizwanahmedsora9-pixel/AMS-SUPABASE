@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem Proves the tool works on this PC using a small built-in test database.
rem Your real data is not touched.

py -3 "%~dp0ams_legacy_import.py" --selftest 2>nul
if not errorlevel 1 goto done
python "%~dp0ams_legacy_import.py" --selftest

:done
echo.
pause
