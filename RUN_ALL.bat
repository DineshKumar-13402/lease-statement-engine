@echo off
rem Double-click. Downloads the public lease files, checks and loads them, and builds the report data.
rem Safe to run again: finished downloads are skipped.
setlocal
cd /d "%~dp0"
echo.
echo STEP 1 OF 4  Preparing Python
if not exist .venv\Scripts\python.exe python -m venv .venv || goto failed
.venv\Scripts\python -m pip install -q -r requirements.txt || goto failed
set "PY=.venv\Scripts\python"

echo.
echo STEP 2 OF 4  Downloading two public files from the US regulator, sec.gov
if exist data\bmw_2026_09\done.txt goto have_data
if not exist data mkdir data
echo The SEC asks every script to say who is downloading.
echo Your email is sent only to sec.gov, with each request.
set /p "EMAIL=Type your email and press Enter: "
if "%EMAIL%"=="" goto failed
set "BASE=https://www.sec.gov/Archives/edgar/data"
call :get bmw_2026_10        "%BASE%/2119372/000092963826004605/0000929638-26-004605.zip" || goto failed
call :get bmw_2026_09        "%BASE%/2119372/000092963826004209/0000929638-26-004209.zip" || goto failed
:have_data

echo.
echo STEP 3 OF 4  Reading every lease
%PY% tools\load_filings.py || goto failed

echo.
echo STEP 4 OF 4  Building the report data
%PY% tools\build_template.py || goto failed
%PY% tools\run_report.py --limit 1000 --split || goto failed
%PY% tools\run_report.py --limit 3 --lang FR || goto failed

echo.
echo DONE. Next: MAKE_PDFS.bat, then RUN_ORACLE.bat
pause
exit /b 0

:get
if exist "data\%~1\done.txt" (
  echo %~1 is already there
  exit /b 0
)
echo Downloading %~1 ...
curl.exe -fL --retry 3 --retry-delay 5 -A "Student lease reporting project %EMAIL%" -o "data\%~1.zip" "%~2" || exit /b 1
if not exist "data\%~1" mkdir "data\%~1"
tar.exe -xf "data\%~1.zip" -C "data\%~1" || exit /b 1
del "data\%~1.zip"
echo %~2> "data\%~1\done.txt"
timeout /t 2 /nobreak >nul
exit /b 0

:failed
echo.
echo Something failed. See the text above.
pause
exit /b 1
