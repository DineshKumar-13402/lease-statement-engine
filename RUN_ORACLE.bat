@echo off
rem Double-click after RUN_ALL.bat. Loads real Oracle, and builds the statements there.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Run RUN_ALL.bat first.
  goto failed
)
.venv\Scripts\python tools\setup_oracle.py || goto failed
pause
exit /b 0
:failed
echo.
echo Something failed. See the text above.
pause
exit /b 1
