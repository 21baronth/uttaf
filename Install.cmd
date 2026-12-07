@echo off
setlocal
title Baron's Under the Tweaks and Fixes
set "BUILDER=%~dp0Build_Barons_Under_The_Tweaks_And_Fixes.py"
set "PYTHON="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if not errorlevel 1 set "PYTHON=py -3"
if defined PYTHON goto install
python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if not errorlevel 1 set "PYTHON=python"
if defined PYTHON goto install
echo Python 3.9 or newer is required to build the PAK.
pause
exit /b 1

:install
if "%~1"=="" (
    %PYTHON% "%BUILDER%" --install
) else (
    %PYTHON% "%BUILDER%" --install --game "%~1"
)
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
