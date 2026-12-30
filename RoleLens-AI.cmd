@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=%CD%\.venv\Scripts\python.exe"
if not defined PY for /d %%D in ("%ProgramFiles%\WindowsApps\OpenAI.CodexPrimaryRuntime.*_x64__3k8sg7r9htsxt") do if exist "%%~fD\dependencies\python\python.exe" set "PY=%%~fD\dependencies\python\python.exe"
if not defined PY set "PY=python.exe"
"%PY%" -X utf8 local_ai.py %*
if errorlevel 1 (
  echo.
  echo RoleLens did not start. Read the message above. Reopen this file to retry.
  if not defined CI pause
  exit /b 1
)
endlocal
