@echo off
cd /d "%~dp0"
echo AMS staging migration assistant
python migration_assistant.py
echo.
pause
