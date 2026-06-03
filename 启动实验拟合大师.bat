@echo off
setlocal
cd /d "%~dp0"

set "MAIN_PY=%~dp0main.py"
set "PYTHONW_EXE="
set "PYTHON_EXE="
set "APP_EXE="

for %%I in ("%~dp0dist\*.exe") do (
    if exist "%%~fI" (
        set "APP_EXE=%%~fI"
        goto launch_exe
    )
)

if defined FITMASTER_PYTHONW if exist "%FITMASTER_PYTHONW%" set "PYTHONW_EXE=%FITMASTER_PYTHONW%"
if defined FITMASTER_PYTHON if exist "%FITMASTER_PYTHON%" set "PYTHON_EXE=%FITMASTER_PYTHON%"

if not defined PYTHONW_EXE if exist "%LocalAppData%\Programs\Python\Python311\pythonw.exe" set "PYTHONW_EXE=%LocalAppData%\Programs\Python\Python311\pythonw.exe"
if not defined PYTHON_EXE if exist "%LocalAppData%\Programs\Python\Python311\python.exe" set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python311\python.exe"

if not defined PYTHONW_EXE (
    for /f "delims=" %%D in ('dir /b /ad /o-n "%LocalAppData%\Programs\Python\Python3*" 2^>nul') do (
        if not defined PYTHONW_EXE if exist "%LocalAppData%\Programs\Python\%%D\pythonw.exe" set "PYTHONW_EXE=%LocalAppData%\Programs\Python\%%D\pythonw.exe"
    )
)

if not defined PYTHON_EXE (
    for /f "delims=" %%D in ('dir /b /ad /o-n "%LocalAppData%\Programs\Python\Python3*" 2^>nul') do (
        if not defined PYTHON_EXE if exist "%LocalAppData%\Programs\Python\%%D\python.exe" set "PYTHON_EXE=%LocalAppData%\Programs\Python\%%D\python.exe"
    )
)

if defined PYTHONW_EXE goto launch_pythonw
if defined PYTHON_EXE goto launch_python

where pythonw >nul 2>nul
if not errorlevel 1 goto launch_path_pythonw

where python >nul 2>nul
if not errorlevel 1 goto launch_path_python

echo No usable Python executable was found.
echo The launcher skips pyw/py because Windows Python Launcher records may point to stale paths.
echo Check LocalAppData\Programs\Python or set FITMASTER_PYTHONW / FITMASTER_PYTHON.
pause
exit /b 1

:launch_exe
start "" "%APP_EXE%"
exit /b 0

:launch_pythonw
"%PYTHONW_EXE%" "%MAIN_PY%"
exit /b 0

:launch_python
"%PYTHON_EXE%" "%MAIN_PY%"
if errorlevel 1 (
    echo Launch failed. Check Python or main.py.
    pause
)
exit /b %errorlevel%

:launch_path_pythonw
pythonw "%MAIN_PY%"
exit /b 0

:launch_path_python
python "%MAIN_PY%"
if errorlevel 1 (
    echo Launch failed. Check Python or main.py.
    pause
)
exit /b %errorlevel%
