@echo off
rem run.bat - Windows par is project ko chalane ka ek hi tareeka (prime directive P8).
rem   run.bat              arrow-key menu       run.bat run | test | diagnose | repair | ports | logs
rem   run.bat --rebuild    pehle .venv mitao aur dobara banao
rem   flags --plain (bina colour)  --yes (kabhi kuch mat poochho)
rem Yeh file sirf Python dhoondhti hai aur .venv banati hai; baaki sab launcher.py karta hai.
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PY_MIN=3.12"
set "VPY=.venv\Scripts\python.exe"

echo %* | findstr /i /c:"--rebuild" >nul && if exist ".venv" (
  echo   [HEAL] --rebuild: removing .venv
  rmdir /s /q ".venv"
)

if exist "%VPY%" (
  "%VPY%" -c "import sys; sys.exit(0 if sys.version_info >= tuple(map(int, '%PY_MIN%'.split('.'))) else 1)" >nul 2>&1
  if errorlevel 1 (
    echo   [HEAL] .venv is stale or from another machine - rebuilding it
    rmdir /s /q ".venv"
  )
)

if exist "%VPY%" goto launch

call :find
if not defined PY call :offer_python %*
if not defined PY (
  echo.
  echo   [FAIL] Python %PY_MIN%+ was not found.
  echo   How to fix:
  echo     1. Install Python %PY_MIN%+ from https://www.python.org/downloads/
  echo        or run:  winget install --id Python.Python.3.12 --scope user
  echo     2. Tick "Add python.exe to PATH" in the installer.
  echo     3. Open a new terminal and run run.bat again.
  echo.
  pause
  exit /b 1
)
echo   [HEAL] creating .venv with %PY%
%PY% -m venv .venv
if errorlevel 1 (
  echo   [FAIL] could not create .venv. Try:  %PY% -m venv .venv
  pause
  exit /b 1
)

:launch
"%VPY%" launcher.py %*
exit /b %ERRORLEVEL%

:find
set "PY="
call :try python
if not defined PY call :try py -3
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if not defined PY call :try "%%D\python.exe"
exit /b 0

:offer_python
rem Python hi nahi hai: winget se sirf current user ke liye install, pehle poochh kar.
rem --yes (agent/CI) mode mein kabhi install nahi; input na ho to bhi nahi.
echo %* | findstr /i /c:"--yes" >nul && exit /b 0
where winget >nul 2>&1 || exit /b 0
echo   [HEAL] Python %PY_MIN%+ was not found on this computer.
choice /c YN /m "  Install Python 3.12 now for your user account with winget"
if not "%ERRORLEVEL%"=="1" exit /b 0
winget install --id Python.Python.3.12 --exact --scope user
call :find
exit /b 0

:try
rem Interpreter tabhi lo jab woh chale aur PY_MIN poora kare (isse Microsoft Store wala stub reject ho jaata hai).
%* -c "import sys; sys.exit(0 if sys.version_info >= tuple(map(int, '%PY_MIN%'.split('.'))) else 1)" >nul 2>&1 && set "PY=%*"
exit /b 0
