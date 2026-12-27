@echo off
setlocal
set "VENV=%USERPROFILE%\.camera-celular"
set "REQ=%~dp0requirements.txt"
fc /b "%REQ%" "%VENV%\instalado.txt" >nul 2>&1
if errorlevel 1 (
  echo Preparando as bibliotecas, aguarde...
  if not exist "%VENV%\Scripts\python.exe" py -3 -m venv "%VENV%" || goto erro
  "%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r "%REQ%" || goto erro
  copy /y "%REQ%" "%VENV%\instalado.txt" >nul
)
start "" "%VENV%\Scripts\pythonw.exe" "%~dp0camera_celular.py"
exit /b 0
:erro
echo Algo deu errado na preparacao. Veja a mensagem acima.
pause
exit /b 1
