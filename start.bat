@echo off
chcp 65001 >nul 2>&1
rem Switch to the directory of this script (portable, no hardcoded path)
cd /d "%~dp0"

rem Port: default 3000, override with PORT env var
if "%PORT%"=="" set PORT=3000

rem Python: default to python on PATH, override with PYTHON env var
if "%PYTHON%"=="" set PYTHON=python

echo ========================================
echo  Skill Hub Server
echo  Dir:  %CD%
echo  Port: %PORT%  URL: http://localhost:%PORT%
echo  Stop: Ctrl+C or close this window
echo ========================================
echo.

rem Check node is on PATH
where node >nul 2>&1
if errorlevel 1 (
  echo [ERROR] node not found. Please install Node.js 18+ and add it to PATH.
  echo Download: https://nodejs.org/
  pause >nul
  exit /b 1
)

node server.mjs
if errorlevel 1 (
  echo.
  echo [ERROR] node server.mjs exited with code %errorlevel%
  echo Press any key to close...
  pause >nul
)
