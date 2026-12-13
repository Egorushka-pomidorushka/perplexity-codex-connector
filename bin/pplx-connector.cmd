@echo off
setlocal
set "PY=%~dp0..\bridge\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Missing bridge virtual environment. See docs/windows.md. 1>&2
  exit /b 1
)
"%PY%" -B "%~dp0..\pplx_connector.py" %*
exit /b %errorlevel%
