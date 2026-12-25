@echo off
rem Starts everything for the live demo, each in its own minimised window: the dashboard, the
rem detector and the practice server. Then it opens the Live Monitor page.
rem     .\start_live_demo.cmd              two laptops: watch the Wi-Fi adapter
rem     .\start_live_demo.cmd loopback     practise on this laptop alone
rem Add  no-browser  at the end to leave the browser closed.
rem A program that is already running is left alone. Stop each one with Ctrl+C in its window.
setlocal
cd /d "%~dp0"
set "PY=.venv312\Scripts\python.exe"
set "ADAPTER=Wi-Fi"
set "BROWSER=yes"

:options
if "%~1"=="" goto :checks
if /i "%~1"=="loopback" (
  set "ADAPTER=Loopback Pseudo-Interface 1"
) else if /i "%~1"=="no-browser" (
  set "BROWSER=no"
) else goto :usage
shift
goto :options

rem ---- Check everything first, so nothing is left half started.
:checks
if not exist "%PY%" goto :no_python
rem Windows sometimes blocks a library the first time it loads, so try twice.
%PY% -c "import sklearn, joblib, pandas, scapy" >nul 2>&1 || %PY% -c "import sklearn, joblib, pandas, scapy" >nul 2>&1
if errorlevel 1 goto :no_packages
if not exist "artifacts\live_v1\model.joblib" goto :no_model

rem live_detector.py --list prints one line for each adapter:  Wi-Fi  (192.168.43.10)
set "ADDRESS="
for /f "tokens=2 delims=()" %%a in ('%PY% live_detector.py --list 2^>nul ^| findstr /b /i /c:"%ADAPTER%  ("') do set "ADDRESS=%%a"
if not defined ADDRESS goto :no_adapter
rem Windows invents a 169.254 address when an adapter is not connected to anything.
if "%ADDRESS:~0,8%"=="169.254." goto :no_adapter

call :find_detector
if defined WATCHING if /i not "%WATCHING%"=="%ADAPTER%" goto :other_adapter

rem ---- Start what is not running yet.
call :listening 8765
if errorlevel 1 (
  echo Dashboard:        starting
  start "NIDS dashboard" /min cmd /k %PY% serve_dashboard.py --no-browser
) else echo Dashboard:        already running, left alone

call :listening 8900
if errorlevel 1 (
  echo Practice server:  starting
  start "NIDS practice server" /min cmd /k %PY% live_test_attacks.py serve
) else echo Practice server:  already running, left alone

if not defined WATCHING (
  echo Detector:         starting on %ADAPTER%
  start "NIDS detector" /min cmd /k %PY% live_detector.py --interface "%ADAPTER%"
) else echo Detector:         already running on %ADAPTER%, left alone

echo Waiting until all three are ready. This can take a minute ...
set /a TRIES=0
:wait
set "MISSING="
call :listening 8765
if errorlevel 1 set "MISSING=NIDS dashboard"
call :listening 8900
if errorlevel 1 set "MISSING=NIDS practice server"
call :find_detector
if not defined WATCHING set "MISSING=NIDS detector"
if not defined MISSING goto :ready
set /a TRIES+=1
if %TRIES% geq 40 goto :not_ready
ping -n 2 127.0.0.1 >nul
goto :wait

:ready
if "%BROWSER%"=="yes" start "" "http://127.0.0.1:8765/#/live"
echo.
echo Ready. The Live Monitor page is  http://127.0.0.1:8765/#/live
echo Wait until it says "Watching" or "No alert" before the first test.
if "%ADAPTER%"=="Wi-Fi" (
  echo On the other laptop:  py -3.12 live_test_attacks.py scan --target %ADDRESS%
) else echo In a new window:  .\.venv312\Scripts\python.exe live_test_attacks.py scan --target 127.0.0.1
echo To stop, open the three NIDS windows from the taskbar and press Ctrl+C in each.
pause
exit /b 0

rem ---- Small helpers.
:listening
rem Only look at the list of ports. Connecting would count as a visit to the practice server.
netstat -ano -p TCP | findstr /r /c:":%1 .*LISTENING" >nul
exit /b %ERRORLEVEL%

:find_detector
set "WATCHING="
for /f "delims=" %%a in ('%PY% live_records.py') do set "WATCHING=%%a"
exit /b 0

rem ---- Clear messages for everything that can go wrong.
:usage
echo ERROR: I do not know the option "%~1".
echo Use  .\start_live_demo.cmd  or  .\start_live_demo.cmd loopback
goto :failed

:no_python
echo ERROR: .venv312 is missing. See documentation\INSTALLATION_GUIDE.md.
goto :failed

:no_packages
echo ERROR: a Python package is missing. Install them once:
echo     .\.venv312\Scripts\python.exe -m pip install -r requirements.txt -r requirements-live.txt
goto :failed

:no_model
echo ERROR: the live model is missing (artifacts\live_v1\model.joblib).
echo It is not part of the student ZIP. live_train.py makes it from the dataset.
goto :failed

:no_adapter
echo ERROR: "%ADAPTER%" is not connected, or Npcap is not installed.
echo Connect to the hotspot first. These adapters were found:
%PY% live_detector.py --list
goto :failed

:other_adapter
echo ERROR: a detector is already running, but on "%WATCHING%" and not on "%ADAPTER%".
echo Stop it with Ctrl+C in its own window, then run this again. Nothing was started.
goto :failed

:not_ready
echo ERROR: "%MISSING%" did not start in time.
echo Open its window from the taskbar to read the message there.
goto :failed

:failed
pause
exit /b 1
