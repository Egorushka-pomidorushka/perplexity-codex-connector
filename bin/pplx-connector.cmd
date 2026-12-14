@echo off
setlocal
set "PY=%~dp0..\bridge\.venv\Scripts\python.exe"
if exist "%PY%" (
  "%PY%" -B "%~dp0..\pplx_connector.py" %*
) else (
  py -3 -B "%~dp0..\pplx_connector.py" %*
)
exit /b %errorlevel%
