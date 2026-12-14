@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "STUDIO_ROOT=%~dp0"
pushd "%STUDIO_ROOT%" >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Could not open the Studio workspace folder: %STUDIO_ROOT%
  exit /b 1
)
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  set "BOOT_PY="
  py -3.12 -c "import sys" >nul 2>&1
  if not errorlevel 1 set "BOOT_PY=py -3.12"
  if not defined BOOT_PY (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
    if not errorlevel 1 set "BOOT_PY=py -3"
  )
  if not defined BOOT_PY (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
    if not errorlevel 1 set "BOOT_PY=python"
  )
  if not defined BOOT_PY (
    echo [ERROR] Python 3.12 ^(or 3.11+^) was not found on PATH.
    echo Install Python 3.12 from https://www.python.org/downloads/ ^(check "Add python.exe to PATH"^), reopen the terminal and rerun install_studio.bat.
    popd
    if not defined STUDIO_NO_PAUSE pause
    exit /b 1
  )
  echo [setup] Creating isolated Python environment .venv ...
  !BOOT_PY! -m venv ".venv"
  if errorlevel 1 (
    echo [ERROR] Could not create the isolated .venv environment. Check Python installation and permissions, then retry.
    popd
    if not defined STUDIO_NO_PAUSE pause
    exit /b 1
  )
)
if not exist "%PY%" (
  echo [ERROR] The isolated Python environment is incomplete: %PY% was not found.
  echo Delete the .venv folder manually and rerun install_studio.bat.
  popd
  if not defined STUDIO_NO_PAUSE pause
  exit /b 1
)
"%PY%" "tools\install_studio.py" %*
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" (
  echo.
  echo [ERROR] Installation did not complete. Review the message above; existing projects and data were not deleted.
  if not defined STUDIO_NO_PAUSE pause
)
exit /b %RC%
