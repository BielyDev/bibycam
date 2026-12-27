@echo off
setlocal
set "VENV=%USERPROFILE%\.bibycam"
set "OLD=%USERPROFILE%\.camera-celular"
set "REQ=%~dp0requirements.txt"
if not exist "%VENV%" if exist "%OLD%" move "%OLD%" "%VENV%" >nul 2>&1
fc /b "%REQ%" "%VENV%\installed.txt" >nul 2>&1
if errorlevel 1 (
  echo Preparing the libraries, please wait...
  if not exist "%VENV%\Scripts\python.exe" py -3 -m venv "%VENV%" || goto error
  "%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r "%REQ%" || goto error
  copy /y "%REQ%" "%VENV%\installed.txt" >nul
)
start "" "%VENV%\Scripts\pythonw.exe" "%~dp0scripts\bibycam.py"
exit /b 0
:error
echo Something went wrong while preparing. See the message above.
pause
exit /b 1
