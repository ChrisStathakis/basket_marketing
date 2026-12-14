@echo off
setlocal EnableExtensions
set "STUDIO_ROOT=%~dp0"
pushd "%STUDIO_ROOT%" >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Could not open the Studio workspace folder: %STUDIO_ROOT%
  exit /b 1
)
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo [ERROR] Studio is not installed in this workspace: .venv\Scripts\python.exe was not found.
  echo Run install_studio.bat first. Normal startup never reinstalls packages.
  popd
  if not defined STUDIO_NO_PAUSE pause
  exit /b 1
)
if not exist "tools\start_studio.py" (
  echo [ERROR] Startup helper tools\start_studio.py is missing from this workspace.
  popd
  if not defined STUDIO_NO_PAUSE pause
  exit /b 1
)
"%PY%" "tools\start_studio.py" %*
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" (
  echo.
  echo [ERROR] Studio did not start. Review the actionable message above.
  if not defined STUDIO_NO_PAUSE pause
)
exit /b %RC%
