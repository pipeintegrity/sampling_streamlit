@echo off
rem Builds "dist\Sampling Statistics Explorer.exe" in a new virtual environment.
rem Double-click it, or run it from a terminal. Add nopause to skip the final key press.
setlocal
cd /d "%~dp0"
set "APP=Sampling Statistics Explorer.exe"
set "PYTHONHOME="
set "PYTHONPATH="

rem The environment goes in the temp folder, so a synced folder such as Google Drive
rem doesn't have to upload its thousands of files.
set "WORK=%TEMP%\SamplingStatisticsBuild"

echo.
echo [1/5] Looking for Python
set "PY=python"
%PY% -c "import tkinter, venv" >nul 2>&1
if not errorlevel 1 goto found
set "PY=py -3"
%PY% -c "import tkinter, venv" >nul 2>&1
if not errorlevel 1 goto found
set "PROBLEM=Python with tkinter was not found. Install it from python.org and keep the tcl/tk option ticked."
goto failed

:found
%PY% --version

echo.
echo [2/5] Creating a clean virtual environment
if exist "%WORK%" rmdir /s /q "%WORK%"
set "PROBLEM=The old build folder could not be removed: %WORK%"
if exist "%WORK%" goto failed
set "PROBLEM=The virtual environment could not be created."
%PY% -m venv "%WORK%\venv"
if errorlevel 1 goto failed
set "VPY=%WORK%\venv\Scripts\python.exe"

echo.
echo [3/5] Installing the packages
set "PROBLEM=The packages could not be installed. Check the internet connection."
"%VPY%" -m pip install --disable-pip-version-check --quiet -r requirements-desktop.txt pyinstaller
if errorlevel 1 goto failed
"%VPY%" -m pip list --disable-pip-version-check

echo.
echo [4/5] Building the .exe. This takes a minute or two.
set "PROBLEM=The old .exe could not be replaced. Close the app if it is open, then try again."
if exist "dist\%APP%" del /q "dist\%APP%"
if exist "dist\%APP%" goto failed
set "PROBLEM=PyInstaller could not build the .exe. See the messages above."
"%VPY%" -m PyInstaller --noconfirm --clean --log-level WARN --workpath "%WORK%\build" --distpath dist desktop_app.spec
if errorlevel 1 goto failed
if not exist "dist\%APP%" goto failed

echo.
echo [5/5] Opening every tool in the new .exe as a check
set "PROBLEM=The .exe was built, but the check failed. See the lines above."
start "" /wait "dist\%APP%" --self-test "%WORK%\self-test.txt"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" if exist "%WORK%\self-test.txt" findstr /b "FAILED" "%WORK%\self-test.txt"
if not "%RESULT%"=="0" goto failed
for /f %%n in ('find /c "ok  " ^< "%WORK%\self-test.txt"') do echo All %%n tools opened.

rmdir /s /q "%WORK%"
echo.
echo Done: "%CD%\dist\%APP%"
if /i not "%~1"=="nopause" pause
exit /b 0

:failed
echo.
echo BUILD FAILED: %PROBLEM%
if /i not "%~1"=="nopause" pause
exit /b 1
