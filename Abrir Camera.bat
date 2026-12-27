@echo off
setlocal
set "VENV=%USERPROFILE%\.camera-celular"
if not exist "%VENV%\pronto.txt" (
  echo Preparando pela primeira vez, aguarde...
  py -3 -m venv "%VENV%" || goto erro
  "%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: av==19.1.0 numpy==2.5.5 opencv-python-headless==5.1.0.95 pyvirtualcam==0.15.0 || goto erro
  echo ok> "%VENV%\pronto.txt"
)
start "" "%VENV%\Scripts\pythonw.exe" "%~dp0camera_celular.py"
exit /b 0
:erro
echo Algo deu errado na preparacao. Veja a mensagem acima.
pause
exit /b 1
