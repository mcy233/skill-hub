@echo off
cd /d "D:\work\game\html\skill-hub"
set PORT=3400
set PYTHON=D:\softapp\anaconda\python.exe
chcp 65001 >nul 2>&1
echo ========================================
echo  Skill Hub Server
echo  Port: 3400  URL: http://localhost:3400
echo  Stop: Ctrl+C or close this window
echo ========================================
echo.
"C:\Users\admin\.workbuddy\binaries\node\versions\22.22.2\node.exe" server.mjs
if errorlevel 1 (
  echo.
  echo [ERROR] node server.mjs exited with code %errorlevel%
  echo Press any key to close...
  pause >nul
)
