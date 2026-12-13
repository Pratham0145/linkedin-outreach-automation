@echo off
cd /d "%~dp0"
if not exist logs mkdir logs
".venv\Scripts\python.exe" main.py daily >> logs\scheduler.log 2>&1