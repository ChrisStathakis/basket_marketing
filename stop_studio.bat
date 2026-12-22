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
  popd
  if not defined STUDIO_NO_PAUSE pause
  exit /b 1
)
if not exist "tools\stop_studio.py" (
  echo [ERROR] Shutdown helper tools\stop_studio.py is missing from this workspace.
  popd
  if not defined STUDIO_NO_PAUSE pause
  exit /b 1
)
"%PY%" "tools\stop_studio.py" %*
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" (
  echo.
  echo [ERROR] Studio did not stop cleanly. Review the actionable message above; no unrelated application was touched.
  if not defined STUDIO_NO_PAUSE pause
)
exit /b %RC%
