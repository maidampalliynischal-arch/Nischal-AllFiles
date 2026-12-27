@echo off
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python web_server.py
) else (
  py -3 web_server.py
)
if errorlevel 1 pause