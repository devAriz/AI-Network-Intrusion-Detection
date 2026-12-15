@echo off
rem Starts the dashboard and its local prediction API in one step (Windows).
rem Double-click this file, or run  .\start_dashboard.cmd  in PowerShell from the project folder.
rem Extra options are passed on, for example:  .\start_dashboard.cmd --no-browser
rem It only reads files and serves http://127.0.0.1:8765 to this computer. Stop it with Ctrl+C.
setlocal
cd /d "%~dp0"

rem Use the project's Python 3.12 environment if there is one, then .venv, then Python 3.12.
set "PY="
if exist ".venv312\Scripts\python.exe" set "PY=.venv312\Scripts\python.exe"
if not defined PY if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY (
  py -3.12 -c "import sklearn" >nul 2>&1 && set "PY=py -3.12"
)
if not defined PY goto :no_python

rem The models need scikit-learn and joblib. Check before starting, so the message is clear.
%PY% -c "import sklearn, joblib" >nul 2>&1
if errorlevel 1 goto :no_packages

echo Starting the dashboard with %PY% ...
%PY% serve_dashboard.py %*
set "CODE=%ERRORLEVEL%"
rem Keep the window open after a problem, so a double-click shows the message.
if not "%CODE%"=="0" pause
exit /b %CODE%

:no_python
echo Could not find Python for this project.
echo Create the environment once (see documentation\INSTALLATION_GUIDE.md):
echo     py -3.12 -m venv .venv312
echo     .\.venv312\Scripts\python.exe -m pip install -r requirements.txt
pause
exit /b 1

:no_packages
echo %PY% is missing the project's packages (scikit-learn and joblib).
echo Install them once:
echo     %PY% -m pip install -r requirements.txt
pause
exit /b 1
