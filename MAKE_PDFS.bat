@echo off
rem Double-click after RUN_ALL.bat. Builds the real documents with BI Publisher Desktop's own libraries.
setlocal
cd /d "%~dp0"
set "JDK=C:\Program Files\Java\jdk1.8.0_513"
set "LIB="
for %%R in ("C:\Program Files\Oracle" "C:\Program Files (x86)\Oracle") do (
  if exist "%%~R" for /f "delims=" %%F in ('dir /s /b "%%~R\xdocore.jar" 2^>nul') do set "LIB=%%~dpF"
)
if not defined LIB (
  echo xdocore.jar was not found. Is BI Publisher Desktop installed?
  goto failed
)
echo Using %LIB%
echo Lines that say "Log Level is changed" are normal.
if not exist out\classes mkdir out\classes
"%JDK%\bin\javac" -cp "%LIB%*" -d out\classes tools\Render.java || goto failed
set "RUN="%JDK%\bin\java" -cp "%LIB%*;out\classes" Render"

echo.
echo Lease statements, one PDF per lease
%RUN% template\lease_statement.rtf out\xml\split out\documents\statements PDF || goto failed
echo Three of them in French, in one file
%RUN% template\lease_statement.rtf out\xml\statements_fr.xml out\documents PDF fr-FR || goto failed
start "" out\documents
echo.
echo DONE.
pause
exit /b 0
:failed
echo.
echo Something failed. See the text above.
pause
exit /b 1
